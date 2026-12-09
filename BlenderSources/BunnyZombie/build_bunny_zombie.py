"""
Build the smooth sculpted 3D Speed / Bunny Zombie character matching BunnyZombie.png:
- Sculpted skull, recessed asymmetric eyes, twin buck teeth, articulated clawed green hands.
- Layered Bunny Hoodie Overall (teal woven fleece w/ normal map, cyan chest band, orange V-bib,
  3D kangaroo hoodie pocket, white drawstrings, fluffy round bunny tail, orange wrist cuffs,
  navy track pants w/ white racing stripes, orange-and-white sporty sneakers).
- Sculpted Bunny-Head Hood wrapping skull w/ orange brow band and rigged pink-lined Bunny Ears
  (Bone_Ear_L / Bone_Ear_R) + dedicated BunnySlide speedster animation!
Exports:
- Assets/Resources/Models/BunnyZombie/BunnyZombie.fbx (Idle, WalkShuffle, BunnySlide, AttackSlashR/L/Both)
- Assets/Resources/Models/BunnyZombie/Textures/*.png
"""

import math
import os
import shutil
import sys
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
NZ_LIB_DIR = os.path.join(PROJECT_ROOT, "BlenderSources", "NormalZombie")
if NZ_LIB_DIR not in sys.path:
    sys.path.insert(0, NZ_LIB_DIR)

import zombie_mesh_lib as zml

TEXTURE_DIR = os.path.join(SCRIPT_DIR, "textures")
PREVIEW_DIR = os.path.join(SCRIPT_DIR, "previews")
BLEND_PATH = os.path.join(SCRIPT_DIR, "BunnyZombie.blend")

UNITY_MODEL_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "BunnyZombie")
UNITY_TEX_DIR = os.path.join(UNITY_MODEL_DIR, "Textures")


def ensure_dirs():
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(UNITY_MODEL_DIR, exist_ok=True)
    os.makedirs(UNITY_TEX_DIR, exist_ok=True)


def generate_bunny_hoodie_textures(tex_dir: str):
    """
    Generate teal fleece hoodie/overall albedo (w/ pale cyan mid-stripe & soft folds)
    plus soft woven fleece tangent-space normal map.
    """
    s1 = 1024
    u = np.linspace(0.0, 1.0, s1, dtype=np.float32)
    v = np.linspace(1.0, 0.0, s1, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # Fine athletic knit / French terry fleece weave
    wales = 48.0
    courses = 72.0
    wx = (uu * wales) % 1.0
    wy = (vv * courses) % 1.0
    local_x = np.where(wx < 0.5, wx * 2.0, (1.0 - wx) * 2.0)
    diag = (wy + 0.72 * local_x) % 1.0
    knit_h = (np.sin(np.pi * np.clip(local_x, 0.0, 1.0)) ** 0.75) * (0.55 + 0.45 * np.cos(2.0 * np.pi * (diag - 0.45)))

    micro_fleece = (
        0.04 * np.sin(uu * 370.0 * np.pi + vv * 190.0 * np.pi)
        + 0.03 * np.cos(uu * 260.0 * np.pi - vv * 390.0 * np.pi)
    )
    rib_mask = np.clip((0.10 - vv) / 0.04, 0.0, 1.0) + np.clip((vv - 0.90) / 0.04, 0.0, 1.0)
    rib_mask = np.clip(rib_mask, 0.0, 1.0)
    rib_h = 0.45 + 0.42 * np.cos(2.0 * np.pi * uu * (wales * 1.1)) + micro_fleece
    fabric_h = np.clip(knit_h + micro_fleece, 0.0, 1.0) * (1.0 - rib_mask) + np.clip(rib_h, 0.0, 1.0) * rib_mask

    fold_macro = 0.045 * np.sin(uu * 10.0 * np.pi + np.sin(vv * 5.0 * np.pi))
    total_h = fabric_h + fold_macro

    # Base teal fleece ramp
    suit_t = np.clip(0.55 * vv + 0.28 * (1.0 - np.abs(uu - 0.5) * 0.65) + 0.20 * (fabric_h - 0.45), 0.0, 1.0)
    teal_rgb = zml.build_palette_ramp(
        suit_t,
        [
            (0.00, "#0A6470"),
            (0.42, "#1094A4"),
            (0.78, "#18B4C4"),
            (1.00, "#2DD0DE"),
        ],
    )

    # Signature BunnyZombie.png horizontal pale cyan chest band (vv around 0.44 .. 0.55)
    stripe_band = np.exp(-((vv - 0.49) / 0.055) ** 4)
    cyan_col = np.array(zml.srgb_hex("#76ECFA"), dtype=np.float32)
    suit_rgb = teal_rgb * (1.0 - 0.72 * stripe_band[..., None]) + cyan_col * (0.72 * stripe_band[..., None])

    hem_shadow = 1.0 - np.clip((vv - 0.10) / 0.05, 0.0, 1.0)
    suit_rgb = np.clip(suit_rgb * (1.0 - 0.16 * hem_shadow[..., None]) * (0.90 + 0.16 * fabric_h[..., None]), 0.0, 1.0)

    suit_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    suit_rgba[..., :3] = suit_rgb
    suit_path = os.path.join(tex_dir, "BunnyZombie_Suit_BaseColor.png")
    suit_img = zml.save_rgba_png("BunnyZombie_Suit_BaseColor", suit_rgba, suit_path, non_color=False)

    # Normal map
    dh_du = (np.roll(total_h, -1, axis=1) - np.roll(total_h, 1, axis=1)) * 0.5
    dh_dv = (np.roll(total_h, 1, axis=0) - np.roll(total_h, -1, axis=0)) * 0.5
    strength = 3.6
    nx, ny, nz = -dh_du * strength, -dh_dv * strength, np.ones_like(dh_du)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    norm_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    norm_rgba[..., 0] = 0.5 + 0.5 * (nx * inv)
    norm_rgba[..., 1] = 0.5 + 0.5 * (ny * inv)
    norm_rgba[..., 2] = 0.5 + 0.5 * (nz * inv)
    norm_path = os.path.join(tex_dir, "BunnyZombie_Suit_Normal.png")
    norm_img = zml.save_rgba_png("BunnyZombie_Suit_Normal", norm_rgba, norm_path, non_color=True)

    return {
        "suit": suit_img,
        "suit_normal": norm_img,
        "suit_file": os.path.basename(suit_path),
        "suit_normal_file": os.path.basename(norm_path),
    }


def build_bunny_head_and_hood(col, mats):
    """Build smooth sculpted zombie head w/ twin buck teeth, thick teal bunny hood, orange visor, and 2 pink-lined bunny ears."""
    # Base sculpted head (no standing hair tufts because hood covers crown!)
    head_objs = zml.build_sculpted_head(col, mats, "BZ", has_hair=False, hat_brow_clip=0.04)

    # Add second front buck tooth next to first so he has BunnyZombie.png's twin front teeth!
    tooth2_pts = [
        Vector((0.028, -0.326, 1.366)),
        Vector((0.029, -0.340, 1.338)),
        Vector((0.029, -0.338, 1.306)),
    ]
    bm_t2 = zml.build_tube_along_points(tooth2_pts, [0.022, 0.020, 0.011], n_seg=8, cap_ends=True, scale_xy=(1.25, 0.72))
    tooth2_obj = zml.finalize_bmesh_object("BZ_Tooth_R", bm_t2, col, mats["tooth"])
    head_objs.append(tooth2_obj)

    # Teal Bunny Hoodie Hood wrapping snugly around back, sides & top of skull with crisp open face cowl
    head_center = Vector((0.0, -0.025, 1.49))
    bm_hood = bmesh.new()
    uv_h = bm_hood.loops.layers.uv.new("UVMap")
    n_rings = 20
    n_seg = 28
    hood_rings = []
    # Open cowl front rim angles around face: cover phi >= -0.45*pi..0.5*pi except front face hole (y < -0.17 & z in 1.32..1.58)
    # Build two-layer shell around cowl by curving back-wrap C-profile from collar (z=1.20) up over crown (z=1.825)
    for i in range(n_rings):
        t = i / (n_rings - 1)  # 0 (neck cowl bottom z=1.18) .. 1 (hood crown z=1.825)
        st = t * math.pi * 0.92
        rx = 0.338 * (0.58 + 0.42 * math.sin(st + 0.25))
        ry = 0.336 * (0.62 + 0.38 * math.sin(st + 0.20))
        zc = 1.20 + t * 0.625
        yc = -0.005 + 0.032 * math.sin(t * math.pi)
        if t > 0.75:
            # Subtle bunched hood top seam
            rx *= (1.0 - 0.48 * ((t - 0.75) / 0.25) ** 1.4)
            ry *= (1.0 - 0.42 * ((t - 0.75) / 0.25) ** 1.4)

        ring = []
        # Bottom/mid hood wraps sides & back; upper forehead (t >= 0.56) closes all the way to front visor!
        for j in range(n_seg):
            fj = j / (n_seg - 1)
            if t >= 0.56:
                full = min(1.0, (t - 0.56) / 0.24)
                span_deg = 224.0 + full * 136.0  # Smoothly expands from C-wrap to full 360 crown dome
                start_deg = -22.0 - full * 68.0
            else:
                belly = 1.0 - abs(t - 0.35) * 1.1
                span_deg = 210.0 + 44.0 * max(0.0, belly)
                start_deg = -15.0 - 22.0 * max(0.0, belly)
            ang = math.radians(start_deg) + fj * math.radians(span_deg)
            ca, sa = math.cos(ang), math.sin(ang)
            x = ca * rx
            y = yc + sa * ry
            p_outer = Vector((x, y, zc))
            edge_dist = min(fj, 1.0 - fj)
            if t < 0.80 and edge_dist < 0.08:
                inward = (1.0 - edge_dist / 0.08) * 0.020
                p_outer.x *= (1.0 - inward * 1.3)
                p_outer.y = min(p_outer.y, p_outer.y + 0.014 * (1.0 - edge_dist / 0.08))
            ring.append((bm_hood.verts.new(p_outer), fj, t))
        hood_rings.append(ring)

    for i in range(n_rings - 1):
        ra, rb = hood_rings[i], hood_rings[i + 1]
        for j in range(n_seg - 1):
            f = bm_hood.faces.new((ra[j][0], ra[j + 1][0], rb[j + 1][0], rb[j][0]))
            for lp, uv_c in zip(f.loops, [(ra[j][1], ra[j][2]), (ra[j + 1][1], ra[j][2]), (rb[j + 1][1], rb[j][2]), (rb[j][1], rb[j][2])]):
                lp[uv_h].uv = uv_c

    # Close crown apex of hood cleanly
    apex = bm_hood.verts.new(Vector((0.0, 0.015, 1.835)))
    for j in range(n_seg - 1):
        f = bm_hood.faces.new((hood_rings[-1][j][0], hood_rings[-1][j + 1][0], apex))
        for lp in f.loops:
            lp[uv_h].uv = (0.5, 0.96)
    hood_obj = zml.finalize_bmesh_object("BZ_Hood", bm_hood, col, mats["suit"])

    # Rolled front hood cowl collar framing the face & orange forehead visor sweatband
    cowl_pts = []
    for k in range(17):
        t = k / 16.0  # Left cheek -> over brow -> Right cheek
        a = math.radians(-12.0 + t * 204.0)  # 0=right (-X? wait math.cos(0)=+1 left, pi=-1 right)
        x = -math.cos(a) * 0.282
        z = 1.32 + math.sin(a) * 0.345
        y = -0.205 - 0.055 * math.sin(a)
        cowl_pts.append(Vector((x, y, z)))
    bm_cowl = zml.build_tube_along_points(cowl_pts, [0.028] * len(cowl_pts), n_seg=10, cap_ends=True)
    cowl_obj = zml.finalize_bmesh_object("BZ_HoodTrim", bm_cowl, col, mats["suit"])

    # Chunky Orange-Red Visor / Sweatband across Bunny Zombie's forehead (BunnyZombie.png!)
    brow_pts = []
    for k in range(13):
        t = k / 12.0 * 2.0 - 1.0  # -1..+1
        ang = t * 0.44 * math.pi
        brow_pts.append(Vector((math.sin(ang) * 0.295, -0.02 - math.cos(ang) * 0.285, 1.622 + 0.012 * (1.0 - t * t))))
    bm_brow = zml.build_tube_along_points(brow_pts, [0.036, 0.044] + [0.048] * 9 + [0.044, 0.036], n_seg=12, cap_ends=True, scale_xy=(0.78, 1.35))
    brow_obj = zml.finalize_bmesh_object("BZ_BrowBand", bm_brow, col, mats["orange"])

    # Two Tall Articulated Bunny Ears on Crown (White plush outer shell + Pink inner scoop!)
    ear_objs = []
    for side_name, sx, tilt_x in [("R", -1.0, -9.0), ("L", 1.0, 9.0)]:
        ear_pivot = Vector((sx * 0.115, 0.005, 1.790))

        # Outer white bunny ear paddle
        bm_eo = bmesh.new()
        bmesh.ops.create_uvsphere(bm_eo, u_segments=16, v_segments=14, radius=1.0)
        uv_eo = bm_eo.loops.layers.uv.new("UVMap")
        q_tilt = Euler((math.radians(-4.0), math.radians(-tilt_x), 0.0), "XYZ").to_matrix()
        for v in bm_eo.verts:
            # Long rounded rabbit ear pointing upward (+Z) relative to ear_pivot
            taper = 1.0 - 0.32 * max(0.0, v.co.z)
            # Slight concave front scoop so inner pink nestles with depth!
            concave = 0.014 * max(0.0, -v.co.y) * max(0.0, 1.0 - v.co.z * v.co.z)
            local = Vector((v.co.x * 0.088 * taper, v.co.y * 0.038 + concave, (v.co.z + 1.0) * 0.235))
            v.co = ear_pivot + (q_tilt @ local)
        for f in bm_eo.faces:
            for lp in f.loops:
                lp[uv_eo].uv = (0.5, 0.5)
        eo_obj = zml.finalize_bmesh_object(f"BZ_EarOuter_{side_name}", bm_eo, col, mats["white"])

        # Pink inner bunny ear pad nestled smoothly inside front concave hollow
        bm_ei = bmesh.new()
        bmesh.ops.create_uvsphere(bm_ei, u_segments=14, v_segments=12, radius=1.0)
        uv_ei = bm_ei.loops.layers.uv.new("UVMap")
        for v in bm_ei.verts:
            taper = 1.0 - 0.30 * max(0.0, v.co.z)
            local = Vector((v.co.x * 0.056 * taper, v.co.y * 0.020 - 0.022, (v.co.z + 1.0) * 0.175 + 0.045))
            v.co = ear_pivot + (q_tilt @ local)
        for f in bm_ei.faces:
            for lp in f.loops:
                lp[uv_ei].uv = (0.5, 0.5)
        ei_obj = zml.finalize_bmesh_object(f"BZ_EarInner_{side_name}", bm_ei, col, mats["pink"])

        ear_objs.append((eo_obj, ei_obj, ear_pivot, f"Bone_Ear_{side_name}", sx))

    return head_objs + [hood_obj, cowl_obj, brow_obj], ear_objs


def build_bunny_hoodie_details_and_outfit(col, mats):
    """
    Build sculpted teal hoodie torso & limbs + BunnyZombie.png overall details:
    orange V-bib, 3D kangaroo pocket, drawstrings, fluffy white tail,
    white racing track stripes on navy pants, orange wrist cuffs, and orange sporty sneakers!
    """
    # Use orange wrist cuffs & sporty sneakers while reusing smooth sculpted zombie body!
    custom_mats = dict(mats)
    custom_mats["shoe"] = mats["orange"]
    custom_mats["tie"] = mats["orange"]
    custom_mats["collar"] = mats["white"]

    torso_obj, collar_obj, tie_obj, _, legs_objs, arm_objs = zml.build_sculpted_sweater_and_limbs(
        col, custom_mats, "BZ", add_belt=False
    )

    # Remove standard collar/tie objects from scene and replace w/ BunnyZombie hoodie overall details!
    bpy.data.objects.remove(collar_obj, do_unlink=True)
    bpy.data.objects.remove(tie_obj, do_unlink=True)

    # 1. Orange-Red Chest V-Bib Overlay hugging front chest surface (BunnyZombie.png iconic triangle!)
    bm_bib = bmesh.new()
    uv_b = bm_bib.loops.layers.uv.new("UVMap")
    # Build smooth triangular sculpted bib hugging torso front curvature from z=1.22 down to apex z=0.80
    bib_rows = []
    for i in range(9):
        t = i / 8.0  # 0 (bottom apex z=0.80) .. 1 (shoulder collar top z=1.215)
        z = 0.80 + t * 0.415
        half_w = 0.015 + 0.165 * (t ** 0.85)
        row = []
        for j in range(7):
            u = (j / 6.0) * 2.0 - 1.0  # -1..+1
            x = u * half_w
            # Conform smoothly outside front torso belly/chest ellipse!
            chest_y = -0.194 - 0.008 * math.sin(t * math.pi)
            y = chest_y + 0.032 * (u * u) * (0.4 + 0.6 * t)
            row.append((bm_bib.verts.new(Vector((x, y, z))), j / 6.0, t))
        bib_rows.append(row)
    for i in range(8):
        ra, rb = bib_rows[i], bib_rows[i + 1]
        for j in range(6):
            f = bm_bib.faces.new((ra[j][0], ra[j + 1][0], rb[j + 1][0], rb[j][0]))
            for lp, uv_c in zip(f.loops, [(ra[j][1], ra[j][2]), (ra[j + 1][1], ra[j][2]), (rb[j + 1][1], rb[j][2]), (rb[j][1], rb[j][2])]):
                lp[uv_b].uv = uv_c
    # Give V-bib subtle 3D solid thickness via extrapolate/solidify shell? Even cleaner: solidify modifier or bmesh solidify!
    bmesh.ops.solidify(bm_bib, geom=list(bm_bib.faces), thickness=0.012)
    bib_obj = zml.finalize_bmesh_object("BZ_ChestBib", bm_bib, col, mats["orange"])

    # 2. 3D Sculpted Kangaroo Hoodie Front Pouch Pocket (adds real garment depth on belly!)
    bm_pkt = bmesh.new()
    uv_pk = bm_pkt.loops.layers.uv.new("UVMap")
    pkt_rows = []
    for i in range(7):
        t = i / 6.0  # z = 0.62 .. 0.77
        z = 0.62 + t * 0.155
        half_w = 0.145 - 0.035 * t
        row = []
        for j in range(9):
            u = (j / 8.0) * 2.0 - 1.0
            x = u * half_w
            y = -0.192 - 0.018 * (1.0 - u * u) * math.sin(t * math.pi * 0.85) + 0.025 * (u * u)
            row.append((bm_pkt.verts.new(Vector((x, y, z))), j / 8.0, t))
        pkt_rows.append(row)
    for i in range(6):
        ra, rb = pkt_rows[i], pkt_rows[i + 1]
        for j in range(8):
            f = bm_pkt.faces.new((ra[j][0], ra[j + 1][0], rb[j + 1][0], rb[j][0]))
            for lp, uv_c in zip(f.loops, [(ra[j][1], ra[j][2]), (ra[j + 1][1], ra[j][2]), (rb[j + 1][1], rb[j][2]), (rb[j][1], rb[j][2])]):
                lp[uv_pk].uv = uv_c
    bmesh.ops.solidify(bm_pkt, geom=list(bm_pkt.faces), thickness=0.015)
    pkt_obj = zml.finalize_bmesh_object("BZ_HoodiePocket", bm_pkt, col, mats["suit"])

    # 3. White Hoodie Drawstrings dangling from collar with tip aglets!
    bm_ds = bmesh.new()
    for sx, tip_dx in [(-1.0, -0.015), (1.0, 0.022)]:
        pts = [
            Vector((sx * 0.045, -0.198, 1.210)),
            Vector((sx * 0.048, -0.214, 1.120)),
            Vector((sx * 0.052 + tip_dx * 0.5, -0.218, 1.040)),
            Vector((sx * 0.052 + tip_dx, -0.214, 0.985)),
        ]
        zml.merge_bmesh(bm_ds, zml.build_tube_along_points(pts, [0.008, 0.008, 0.008, 0.011], n_seg=7, cap_ends=True))
    ds_obj = zml.finalize_bmesh_object("BZ_Drawstrings", bm_ds, col, mats["white"])

    # 4. Fluffy Sculpted White Cotton Bunny Tail on lower back (+Y)!
    bm_tail = bmesh.new()
    bmesh.ops.create_uvsphere(bm_tail, u_segments=14, v_segments=10, radius=1.0)
    uv_tl = bm_tail.loops.layers.uv.new("UVMap")
    tail_c = Vector((0.0, 0.215, 0.655))
    for v in bm_tail.verts:
        # Organic cloud-puff wobble on sphere so it looks fluffy, never sterile!
        puff = 1.0 + 0.08 * math.sin(v.co.x * 5.0) * math.cos(v.co.z * 5.0)
        v.co = tail_c + Vector((v.co.x * 0.115, v.co.y * 0.105, v.co.z * 0.115)) * puff
    for f in bm_tail.faces:
        for lp in f.loops:
            lp[uv_tl].uv = (0.5, 0.5)
    tail_obj = zml.finalize_bmesh_object("BZ_BunnyTail", bm_tail, col, mats["white"])

    # 5. Vibrant Orange Wrist Cuffs at ends of sleeves (BunnyZombie.png!) & White Track Stripes on Legs + Shoe Toe Soles!
    torso_extras = [bib_obj, pkt_obj, ds_obj, tail_obj]
    arm_extras = []
    for _, _, _, sh_pos, el_pos, wr_pos, sname in arm_objs:
        sx = 1.0 if sname == "L" else -1.0
        cuff_p0 = el_pos + Vector((sx * 0.002, -0.012, 0.002))
        cuff_p1 = el_pos + Vector((sx * 0.002, -0.056, 0.002))
        bm_cf = zml.build_tube_along_points([cuff_p0, cuff_p1], [0.094, 0.092], n_seg=14, cap_ends=True)
        cf_obj = zml.finalize_bmesh_object(f"BZ_WristCuff_{sname}", bm_cf, col, mats["orange"])
        arm_extras.append((cf_obj, f"Bone_UpperArm_{sname}"))

    leg_extras = []
    for _, _, bname in legs_objs:
        sx = 1.0 if bname.endswith("_L") else -1.0
        # Crisp outer track stripe along trouser outer flank (BunnyZombie.png!)
        st_pts = [
            Vector((sx * 0.254, -0.002, 0.61)),
            Vector((sx * 0.252, -0.010, 0.35)),
            Vector((sx * 0.246, 0.000, 0.12)),
        ]
        bm_st = zml.build_tube_along_points(st_pts, [0.015, 0.014, 0.014], n_seg=6, cap_ends=True, scale_xy=(0.45, 1.35))
        st_obj = zml.finalize_bmesh_object(f"BZ_PantStripe_{bname[-1]}", bm_st, col, mats["white"])
        leg_extras.append((st_obj, bname))

        # Crisp white sporty sneaker sole trim grounded cleanly at z=0.002..0.032m
        bm_sole = bmesh.new()
        bmesh.ops.create_uvsphere(bm_sole, u_segments=16, v_segments=8, radius=1.0)
        uv_sl = bm_sole.loops.layers.uv.new("UVMap")
        shoe_cx = sx * 0.155
        for v in bm_sole.verts:
            ux, uy, uz = v.co.x, v.co.y, v.co.z
            width = 0.102 * (1.0 + 0.16 * max(0.0, -uy) - 0.14 * max(0.0, uy))
            x = shoe_cx + ux * width
            y = -0.055 + uy * 0.175
            z = 0.018 + uz * 0.017
            if z < 0.0:
                z = 0.0
            v.co = Vector((x, y, z))
        for f in bm_sole.faces:
            for lp in f.loops:
                lp[uv_sl].uv = (0.5, 0.5)
        sole_obj = zml.finalize_bmesh_object(f"BZ_ShoeSole_{bname[-1]}", bm_sole, col, mats["white"])
        leg_extras.append((sole_obj, bname))

    return torso_obj, torso_extras, legs_objs, leg_extras, arm_objs, arm_extras


def build_bunny_rig(col, head_objs, ear_objs, torso_obj, torso_extras, legs_objs, leg_extras, arm_objs, arm_extras):
    """Build Bunny Zombie armature (w/ Bone_Ear_L & Bone_Ear_R) and verify <0.001m parenting drift."""
    assignments = [(torso_obj, "Bone_Torso")]
    for ho in head_objs:
        assignments.append((ho, "Bone_Head"))
    for eo, ei, _, bname, _ in ear_objs:
        assignments.append((eo, bname))
        assignments.append((ei, bname))
    for te in torso_extras:
        assignments.append((te, "Bone_Torso"))
    for leg_obj, shoe_obj, bname in legs_objs:
        assignments.append((leg_obj, bname))
        assignments.append((shoe_obj, bname))
    for lo, bname in leg_extras:
        assignments.append((lo, bname))
    for up_obj, fore_obj, claws_obj, _, _, _, sname in arm_objs:
        assignments.append((up_obj, f"Bone_UpperArm_{sname}"))
        assignments.append((fore_obj, f"Bone_Forearm_{sname}"))
        assignments.append((claws_obj, f"Bone_Forearm_{sname}"))
    for ao, bname in arm_extras:
        assignments.append((ao, bname))

    bpy.context.view_layer.update()
    orig_centers = {obj.name: (zml.world_bbox_center(obj), obj.matrix_world.copy()) for obj, _ in assignments}

    arm_data = bpy.data.armatures.new("BunnyZombie_Rig_Data")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new("BunnyZombie_Rig", arm_data)
    col.objects.link(arm_obj)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb_root = arm_data.edit_bones.new("Bone_Root")
    eb_root.head = Vector((0.0, 0.0, 0.0))
    eb_root.tail = Vector((0.0, 0.0, 0.35))

    eb_hips = arm_data.edit_bones.new("Bone_Hips")
    eb_hips.head = Vector((0.0, 0.0, 0.62))
    eb_hips.tail = Vector((0.0, 0.0, 0.85))
    eb_hips.parent = eb_root

    eb_torso = arm_data.edit_bones.new("Bone_Torso")
    eb_torso.head = Vector((0.0, 0.0, 0.82))
    eb_torso.tail = Vector((0.0, 0.0, 1.22))
    eb_torso.parent = eb_hips

    eb_head = arm_data.edit_bones.new("Bone_Head")
    eb_head.head = Vector((0.0, -0.01, 1.22))
    eb_head.tail = Vector((0.0, -0.02, 1.72))
    eb_head.parent = eb_torso

    for _, _, ear_pivot, bname, _ in ear_objs:
        eb_ear = arm_data.edit_bones.new(bname)
        eb_ear.head = ear_pivot.copy()
        eb_ear.tail = ear_pivot + Vector((0.0, 0.0, 0.44))
        eb_ear.parent = eb_head
        eb_ear.align_roll(Vector((0.0, -1.0, 0.0)))

    for _, _, leg_b in legs_objs:
        sx = 1.0 if leg_b.endswith("_L") else -1.0
        eb_leg = arm_data.edit_bones.new(leg_b)
        eb_leg.head = Vector((sx * 0.155, 0.0, 0.62))
        eb_leg.tail = Vector((sx * 0.155, 0.0, 0.06))
        eb_leg.parent = eb_hips
        eb_leg.align_roll(Vector((0.0, -1.0, 0.0)))

    for _, _, _, sh_pos, el_pos, wr_pos, sname in arm_objs:
        eb_up = arm_data.edit_bones.new(f"Bone_UpperArm_{sname}")
        eb_up.head = sh_pos.copy()
        eb_up.tail = el_pos.copy()
        eb_up.parent = eb_torso
        eb_up.align_roll(Vector((0.0, 0.0, 1.0)))

        eb_fa = arm_data.edit_bones.new(f"Bone_Forearm_{sname}")
        eb_fa.head = el_pos.copy()
        eb_fa.tail = wr_pos.copy()
        eb_fa.parent = eb_up
        eb_fa.use_connect = True
        eb_fa.align_roll(Vector((0.0, 0.0, 1.0)))

    bpy.ops.object.mode_set(mode="OBJECT")

    for obj, bname in assignments:
        _, orig_mw = orig_centers[obj.name]
        bone = arm_data.bones[bname]
        tail_mat = arm_obj.matrix_world @ bone.matrix_local @ Matrix.Translation((0.0, bone.length, 0.0))
        obj.parent = arm_obj
        obj.parent_type = "BONE"
        obj.parent_bone = bname
        obj.matrix_parent_inverse = tail_mat.inverted()
        obj.matrix_world = orig_mw

    bpy.context.view_layer.update()
    for obj, _ in assignments:
        orig_c, _ = orig_centers[obj.name]
        drift = (zml.world_bbox_center(obj) - orig_c).length
        if drift >= 0.001:
            raise RuntimeError(f"Bone parenting drift on {obj.name}: {drift:.6f}m")

    print(f"BUNNY_RIG_VERIFIED: {len(assignments)} meshes parented (<0.001m drift)")
    return arm_obj


def author_bunny_animations(arm_obj):
    scene = bpy.context.scene
    scene.render.fps = 24
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()

    def set_world_rot(bone_name: str, axis_world: Vector, deg: float):
        if abs(deg) < 1e-5:
            return
        q = Quaternion(axis_world.normalized(), math.radians(deg))
        arm_obj.pose.bones[bone_name].rotation_euler = zml.world_rot_to_bone_local_euler(arm_obj, bone_name, q)

    def set_world_loc_delta(bone_name: str, delta_world: Vector):
        b_mat = arm_obj.data.bones[bone_name].matrix_local.to_3x3()
        arm_obj.pose.bones[bone_name].location = b_mat.inverted() @ delta_world

    # 1. Idle (frames 1..33 loop): athletic sprinter readiness + subtle bunny ear bounce
    idle_act = bpy.data.actions.new("Idle")
    arm_obj.animation_data.action = idle_act
    for f in (1, 9, 17, 25, 33):
        ph = 2.0 * math.pi * ((f - 1) / 32.0)
        zml.reset_pose_bones(arm_obj)
        set_world_loc_delta("Bone_Hips", Vector((0.0, 0.0, -0.04 * (0.5 - 0.5 * math.cos(ph)))))
        set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), 10.0 + 3.0 * math.sin(ph))
        set_world_rot("Bone_Head", Vector((1.0, 0.0, 0.0)), -6.0)
        set_world_rot("Bone_UpperArm_L", Vector((1.0, 0.0, 0.0)), 6.0 * math.sin(ph))
        set_world_rot("Bone_UpperArm_R", Vector((1.0, 0.0, 0.0)), -6.0 * math.sin(ph))
        set_world_rot("Bone_Ear_L", Vector((1.0, 0.0, 0.0)), -8.0 - 5.0 * math.sin(ph))
        set_world_rot("Bone_Ear_R", Vector((1.0, 0.0, 0.0)), -6.0 + 5.0 * math.sin(ph))
        zml.key_all_bones(arm_obj, f)
    zml.smooth_action_fcurves(idle_act)
    t_idle = arm_obj.animation_data.nla_tracks.new()
    t_idle.name = "Idle"
    t_idle.strips.new("Idle", 1, idle_act).name = "Idle"

    # 2. WalkShuffle (frames 1..21 loop): fast aggressive forward sprint w/ streaming ears!
    walk_act = bpy.data.actions.new("WalkShuffle")
    arm_obj.animation_data.action = walk_act
    for f in [1, 3, 6, 9, 11, 13, 16, 19, 21]:
        ph = 2.0 * math.pi * ((f - 1) / 20.0)
        s = math.sin(ph)
        zml.reset_pose_bones(arm_obj)
        set_world_loc_delta("Bone_Hips", Vector((0.0, 0.0, -0.055 * abs(math.cos(ph)))))
        set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), 15.0)
        set_world_rot("Bone_Head", Vector((1.0, 0.0, 0.0)), -10.0)
        set_world_rot("Bone_Leg_L", Vector((1.0, 0.0, 0.0)), 34.0 * s)
        set_world_rot("Bone_Leg_R", Vector((1.0, 0.0, 0.0)), -34.0 * s)
        set_world_rot("Bone_UpperArm_L", Vector((1.0, 0.0, 0.0)), -26.0 * s)
        set_world_rot("Bone_UpperArm_R", Vector((1.0, 0.0, 0.0)), 26.0 * s)
        set_world_rot("Bone_Ear_L", Vector((1.0, 0.0, 0.0)), -26.0 - 8.0 * s)
        set_world_rot("Bone_Ear_R", Vector((1.0, 0.0, 0.0)), -26.0 + 8.0 * s)
        zml.key_all_bones(arm_obj, f)
    zml.smooth_action_fcurves(walk_act)
    t_walk = arm_obj.animation_data.nla_tracks.new()
    t_walk.name = "WalkShuffle"
    t_walk.strips.new("WalkShuffle", 1, walk_act).name = "WalkShuffle"

    # 3. BunnySlideEntry (frames 1..10, non-looping): Explosive sprint dive-in into speedster slide
    def set_world_rot_quat(bone_name: str, q: Quaternion):
        arm_obj.pose.bones[bone_name].rotation_euler = zml.world_rot_to_bone_local_euler(arm_obj, bone_name, q)

    slide_entry_act = bpy.data.actions.new("BunnySlideEntry")
    arm_obj.animation_data.action = slide_entry_act
    entry_poses = [
        (1, 0.0, 0.0, 0.03, 0.0, 14.0, 6.0, -24.0, 18.0, 0.0, 18.0, 26.0, 12.0, -8.0),
        (4, 0.0, -0.02, 0.03, -6.0, 14.0, 20.0, -34.0, -24.0, 12.0, 28.0, 38.0, 10.0, -24.0),
        (7, 0.02, 0.10, -0.09, -24.0, -10.0, 34.0, -46.0, -32.0, 22.0, 26.0, 52.0, 8.0, -42.0),
        (10, 0.00, 0.14, -0.11, -32.0, -15.0, 42.0, -50.0, -44.0, 26.0, 28.0, 55.0, 6.0, -46.0),
    ]
    for f, dx, dy, dz, hip_x, torso_x, head_x, leg_rx, leg_lx, leg_lz, arm_x, arm_flare, forearm_x, ear_x in entry_poses:
        zml.reset_pose_bones(arm_obj)
        set_world_loc_delta("Bone_Hips", Vector((dx, dy, dz)))
        set_world_rot("Bone_Hips", Vector((1.0, 0.0, 0.0)), hip_x)
        set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), torso_x)
        set_world_rot("Bone_Head", Vector((1.0, 0.0, 0.0)), head_x)
        set_world_rot_quat(
            "Bone_Leg_R",
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(-8.0))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(leg_rx)),
        )
        set_world_rot_quat(
            "Bone_Leg_L",
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(leg_lz))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(leg_lx)),
        )
        # First pitch down (+X) below shoulder/chin, then yaw outward (+Z/-Z)
        set_world_rot_quat(
            "Bone_UpperArm_L",
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(arm_flare))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(arm_x)),
        )
        set_world_rot_quat(
            "Bone_UpperArm_R",
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(-arm_flare))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(arm_x)),
        )
        set_world_rot("Bone_Forearm_L", Vector((1.0, 0.0, 0.0)), forearm_x)
        set_world_rot("Bone_Forearm_R", Vector((1.0, 0.0, 0.0)), forearm_x)
        set_world_rot("Bone_Ear_L", Vector((1.0, 0.0, 0.0)), ear_x)
        set_world_rot("Bone_Ear_R", Vector((1.0, 0.0, 0.0)), ear_x - 3.0)
        zml.key_all_bones(arm_obj, f)
    zml.smooth_action_fcurves(slide_entry_act)
    t_slide_entry = arm_obj.animation_data.nla_tracks.new()
    t_slide_entry.name = "BunnySlideEntry"
    t_slide_entry.strips.new("BunnySlideEntry", 1, slide_entry_act).name = "BunnySlideEntry"

    # 4. BunnySlide (frames 1..28 loop): Dynamic multi-frame carving & scissor-kick parkour slide
    slide_act = bpy.data.actions.new("BunnySlide")
    arm_obj.animation_data.action = slide_act
    for f in [1, 5, 9, 13, 17, 21, 25, 28]:
        ph = 2.0 * math.pi * ((f - 1) / 27.0)
        carve = math.sin(ph)
        kick = math.cos(ph)
        bounce = math.sin(2.0 * ph)
        zml.reset_pose_bones(arm_obj)
        # Keep hips high enough (-0.115m delta) that both legs, hands & sneakers clear Z >= 0.02m during carve!
        set_world_loc_delta("Bone_Hips", Vector((0.055 * carve, 0.14 + 0.025 * kick, -0.115 + 0.025 * bounce)))
        set_world_rot_quat(
            "Bone_Hips",
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(10.0 * carve))
            @ Quaternion(Vector((0.0, 1.0, 0.0)), math.radians(11.0 * carve))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(-32.0 + 3.0 * bounce)),
        )
        set_world_rot_quat(
            "Bone_Torso",
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(11.0 * carve))
            @ Quaternion(Vector((0.0, 1.0, 0.0)), math.radians(7.0 * carve))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(-15.0 + 3.0 * bounce)),
        )
        set_world_rot_quat(
            "Bone_Head",
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(-14.0 * carve))
            @ Quaternion(Vector((0.0, 1.0, 0.0)), math.radians(-9.0 * carve))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(42.0 - 3.0 * bounce)),
        )
        # Dynamic alternating scissor-kick & bank splay (keeps shoes cleanly above floor)
        set_world_rot_quat(
            "Bone_Leg_R",
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(-10.0 + 12.0 * carve))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(-48.0 + 14.0 * kick)),
        )
        set_world_rot_quat(
            "Bone_Leg_L",
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(24.0 + 12.0 * carve))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(-48.0 - 14.0 * kick)),
        )
        # Pitch DOWN (+X positive!) to waist height & yaw WIDE outward (+Z/-Z) for surf balance!
        set_world_rot_quat(
            "Bone_UpperArm_L",
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(56.0 + 14.0 * carve))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(28.0 + 12.0 * kick)),
        )
        set_world_rot_quat(
            "Bone_UpperArm_R",
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(-56.0 + 14.0 * carve))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(28.0 - 12.0 * kick)),
        )
        set_world_rot("Bone_Forearm_L", Vector((1.0, 0.0, 0.0)), 8.0 + 10.0 * kick)
        set_world_rot("Bone_Forearm_R", Vector((1.0, 0.0, 0.0)), 8.0 - 10.0 * kick)
        # Out-of-phase slipstream bunny ear flutter
        set_world_rot_quat(
            "Bone_Ear_L",
            Quaternion(Vector((0.0, 1.0, 0.0)), math.radians(-12.0 * carve))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(-46.0 + 16.0 * math.sin(ph + 0.6))),
        )
        set_world_rot_quat(
            "Bone_Ear_R",
            Quaternion(Vector((0.0, 1.0, 0.0)), math.radians(-12.0 * carve))
            @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(-46.0 + 16.0 * math.sin(ph - 0.6))),
        )
        zml.key_all_bones(arm_obj, f)
    zml.smooth_action_fcurves(slide_act)
    t_slide = arm_obj.animation_data.nla_tracks.new()
    t_slide.name = "BunnySlide"
    t_slide.strips.new("BunnySlide", 1, slide_act).name = "BunnySlide"

    # 4-6. Fast Agile Sprinter Claw Slashes (AttackSlashR, AttackSlashL, AttackSlashBoth)
    for act_name, frames, build_pose in [
        (
            "AttackSlashR",
            (1, 3, 6, 13),
            {
                3: [("Bone_Torso", (0, 0, 1), -24.0), ("Bone_UpperArm_R", (0, 0, 1), -46.0), ("Bone_Ear_L", (1, 0, 0), -18.0)],
                6: [("Bone_Torso", (0, 0, 1), 28.0), ("Bone_UpperArm_R", (0, 0, 1), 58.0), ("Bone_Forearm_R", (1, 0, 0), 18.0), ("Bone_Ear_R", (1, 0, 0), -26.0)],
            },
        ),
        (
            "AttackSlashL",
            (1, 3, 6, 13),
            {
                3: [("Bone_Torso", (0, 0, 1), 24.0), ("Bone_UpperArm_L", (0, 0, 1), 46.0), ("Bone_Ear_R", (1, 0, 0), -18.0)],
                6: [("Bone_Torso", (0, 0, 1), -28.0), ("Bone_UpperArm_L", (0, 0, 1), -58.0), ("Bone_Forearm_L", (1, 0, 0), 18.0), ("Bone_Ear_L", (1, 0, 0), -26.0)],
            },
        ),
        (
            "AttackSlashBoth",
            (1, 4, 9, 17),
            {
                4: [("Bone_Torso", (1, 0, 0), -16.0), ("Bone_UpperArm_L", (1, 0, 0), -80.0), ("Bone_UpperArm_R", (1, 0, 0), -80.0), ("Bone_Ear_L", (1, 0, 0), -28.0), ("Bone_Ear_R", (1, 0, 0), -28.0)],
                9: [("Bone_Torso", (1, 0, 0), 26.0), ("Bone_UpperArm_L", (1, 0, 0), 54.0), ("Bone_UpperArm_R", (1, 0, 0), 54.0), ("Bone_Forearm_L", (1, 0, 0), 22.0), ("Bone_Forearm_R", (1, 0, 0), 22.0), ("Bone_Ear_L", (1, 0, 0), 14.0), ("Bone_Ear_R", (1, 0, 0), 14.0)],
            },
        ),
    ]:
        act = bpy.data.actions.new(act_name)
        arm_obj.animation_data.action = act
        zml.reset_pose_bones(arm_obj)
        zml.key_all_bones(arm_obj, frames[0])
        zml.key_all_bones(arm_obj, frames[-1])
        for fr, ops in build_pose.items():
            zml.reset_pose_bones(arm_obj)
            for bn, ax, dg in ops:
                set_world_rot(bn, Vector(ax), dg)
            zml.key_all_bones(arm_obj, fr)
        zml.smooth_action_fcurves(act)
        tr = arm_obj.animation_data.nla_tracks.new()
        tr.name = act_name
        tr.strips.new(act_name, 1, act).name = act_name

    t_sr = arm_obj.animation_data.nla_tracks["AttackSlashR"]
    t_sl = arm_obj.animation_data.nla_tracks["AttackSlashL"]
    t_sb = arm_obj.animation_data.nla_tracks["AttackSlashBoth"]
    arm_obj.animation_data.action = None
    zml.reset_pose_bones(arm_obj)
    return t_idle, t_walk, t_slide_entry, t_slide, t_sr, t_sl, t_sb


def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    bz_col = bpy.data.collections.new("BunnyZombie")
    studio_col = bpy.data.collections.new("PreviewStudio")
    scene.collection.children.link(bz_col)
    scene.collection.children.link(studio_col)

    common_tex = zml.generate_common_zombie_textures(TEXTURE_DIR, "BunnyZombie")
    hoodie_tex = generate_bunny_hoodie_textures(TEXTURE_DIR)
    for fname in (common_tex["skin_file"], common_tex["eye_file"], hoodie_tex["suit_file"], hoodie_tex["suit_normal_file"]):
        shutil.copy2(os.path.join(TEXTURE_DIR, fname), os.path.join(UNITY_TEX_DIR, fname))

    mats = {
        "skin": zml.create_image_material("BZ_Skin_Mat", common_tex["skin"], roughness=0.58, specular=0.28),
        "suit": zml.create_image_material(
            "BZ_Suit_Mat",
            hoodie_tex["suit"],
            roughness=0.84,
            specular=0.14,
            normal_img=hoodie_tex["suit_normal"],
            normal_strength=0.85,
            sheen_weight=0.45,
            repeat_wrap=True,
        ),
        "eye": zml.create_image_material("BZ_Eye_Mat", common_tex["eye"], roughness=0.14, specular=0.75, coat_weight=0.6),
        "pants": zml.create_solid_material("BZ_Pants_Mat", "#1C2434", roughness=0.74, specular=0.18),
        "orange": zml.create_solid_material("BZ_Orange_Mat", "#EE5A18", roughness=0.50, specular=0.32),
        "white": zml.create_solid_material("BZ_White_Mat", "#F0F4F8", roughness=0.68, specular=0.20),
        "pink": zml.create_solid_material("BZ_Pink_Mat", "#FF78B8", roughness=0.55, specular=0.25),
        "dark": zml.create_solid_material("BZ_Dark_Mat", "#181C18", roughness=0.55, specular=0.20),
        "tooth": zml.create_solid_material("BZ_Tooth_Mat", "#F2F0DB", roughness=0.35, specular=0.45),
    }

    head_objs, ear_objs = build_bunny_head_and_hood(bz_col, mats)
    torso_obj, torso_extras, legs_objs, leg_extras, arm_objs, arm_extras = build_bunny_hoodie_details_and_outfit(bz_col, mats)
    arm_obj = build_bunny_rig(bz_col, head_objs, ear_objs, torso_obj, torso_extras, legs_objs, leg_extras, arm_objs, arm_extras)

    tracks = author_bunny_animations(arm_obj)
    t_idle, t_walk, t_slide_entry, t_slide, t_sr, t_sl, t_sb = tracks

    for t in (t_walk, t_slide_entry, t_slide, t_sr, t_sl, t_sb):
        t.mute = True
    t_idle.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    bv, bp, bt, bmin, bmax = zml.collection_mesh_stats(bz_col)
    print(f"BUNNY_STATS: verts={bv} polys={bp} tris={bt} width={bmax.x-bmin.x:.3f}m depth={bmax.y-bmin.y:.3f}m min_z={bmin.z:.4f}m max_z={bmax.z:.3f}m")

    # Verify BunnySlideEntry + BunnySlide ground clearance across all sampled frames
    t_idle.mute = True
    overall_slide_min_z = 999.0
    overall_slide_max_z = -999.0
    for tr, frames in [(t_slide_entry, [1, 4, 7, 10]), (t_slide, [1, 5, 9, 13, 17, 21, 25, 28])]:
        tr.mute = False
        for fn in frames:
            scene.frame_set(fn)
            bpy.context.view_layer.update()
            _, _, _, fmin, fmax = zml.collection_mesh_stats(bz_col)
            overall_slide_min_z = min(overall_slide_min_z, fmin.z)
            overall_slide_max_z = max(overall_slide_max_z, fmax.z)
        tr.mute = True
    print(f"BUNNY_SLIDE_FRAME_BOUNDS: overall_min_z={overall_slide_min_z:.4f}m overall_max_z={overall_slide_max_z:.3f}m")

    t_idle.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    cam_obj, _ = zml.setup_preview_studio(studio_col)
    look_tgt = Vector((0.0, -0.05, 1.08))
    zml.aim_camera(cam_obj, (1.85, -2.75, 1.42), look_tgt)

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"SAVED_BLEND: {BLEND_PATH}")

    # Export FBX with ALL 7 NLA tracks enabled
    arm_obj.animation_data.action = None
    for t in tracks:
        t.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    zml.export_rigged_fbx(bz_col, arm_obj, os.path.join(UNITY_MODEL_DIR, "BunnyZombie.fbx"))

    if "--skip-renders" in sys.argv:
        return

    # 1. 4-Angle Turnaround Preview Sheet
    for t in (t_walk, t_slide_entry, t_slide, t_sr, t_sl, t_sb):
        t.mute = True
    t_idle.mute = False
    views = [
        ("front", (0.0, -3.05, 1.15), False, 1),
        ("three_quarter", (1.80, -2.55, 1.40), True, 6),
        ("side", (3.00, -0.10, 1.12), False, 1),
        ("back_three_quarter", (-1.85, 2.55, 1.40), False, 1),
    ]
    v_paths = []
    for vn, cp, use_walk, fn in views:
        t_idle.mute = use_walk
        t_walk.mute = not use_walk
        scene.frame_set(fn)
        bpy.context.view_layer.update()
        out = os.path.join(PREVIEW_DIR, f"{vn}.png")
        zml.aim_camera(cam_obj, cp, look_tgt)
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        v_paths.append(out)
    zml.stitch_grid_2x2(v_paths, "BunnyZombie_PreviewSheet", os.path.join(PREVIEW_DIR, "BunnyZombie_PreviewSheet.png"))

    # 2. Multi-Frame Speedster Slide Sequence (Dive-In -> Carve Left -> Low Glide -> Carve Right)
    t_idle.mute = True
    t_walk.mute = True
    zml.aim_camera(cam_obj, (2.60, -2.55, 1.22), Vector((0.0, -0.05, 0.88)))
    slide_paths = []
    for label, track, fnum in [
        ("dive_in", t_slide_entry, 4),
        ("carve_left", t_slide, 8),
        ("low_glide", t_slide, 15),
        ("carve_right", t_slide, 22),
    ]:
        track.mute = False
        scene.frame_set(fnum)
        bpy.context.view_layer.update()
        out = os.path.join(PREVIEW_DIR, f"state_{label}.png")
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        track.mute = True
        slide_paths.append(out)
    zml.stitch_strip(slide_paths, "BunnyZombie_Slide_Strip", os.path.join(PREVIEW_DIR, "BunnyZombie_Slide_Strip.png"))
    print("BUNNY_ZOMBIE_ALL_RENDERS_OK")


if __name__ == "__main__":
    main()
