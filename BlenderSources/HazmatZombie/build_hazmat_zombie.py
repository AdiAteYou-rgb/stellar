"""
Build the smooth sculpted 3D Hazmat Zombie character matching HazmatZombie.png:
- Bright rubberized yellow hazmat bio-suit (crinkled seam normal map), rounded helmet w/ dark bezel
  and glowing neon-green visor, twin circular respirator filter pods w/ glowing intake cores,
  dark harness & waist belt, rounded glowing liquid backpack tank & manifold pipe, kneepads,
  heavy hazard boots w/ green sole accents, and articulated Acid Blaster (`Bone_Weapon`).
- Strong-attack Gun Aura (`HZ_GunAura_Core`, `HZ_GunAura_Ring1`, `HZ_GunAura_Ring2` rigged to
  `Bone_AuraCore/Ring1/Ring2` under `Bone_Weapon`) that stays hidden (`scale=0.001`) in Idle/Walk/AcidShot
  and flares, expands, and spins vividly during `AttackBioCharge` before firing `AttackBioFire`.
Exports:
- Assets/Resources/Models/HazmatZombie/HazmatZombie.fbx (Idle, WalkShuffle, AttackAcidShot, AttackBioCharge, AttackBioFire)
- Assets/Resources/Models/HazmatZombie/Textures/*.png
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
BLEND_PATH = os.path.join(SCRIPT_DIR, "HazmatZombie.blend")

UNITY_MODEL_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "HazmatZombie")
UNITY_TEX_DIR = os.path.join(UNITY_MODEL_DIR, "Textures")


def ensure_dirs():
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(UNITY_MODEL_DIR, exist_ok=True)
    os.makedirs(UNITY_TEX_DIR, exist_ok=True)


def generate_hazmat_textures(tex_dir: str):
    """Synthesize rubberized yellow hazmat suit, crinkled seam normal map, charcoal gear, and bubbling acid glow."""
    s1 = 1024
    u = np.linspace(0.0, 1.0, s1, dtype=np.float32)
    v = np.linspace(1.0, 0.0, s1, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # Rubberized polyurethane hazmat suit grain + gentle fold creases + vertical welded seams
    seam_c = np.exp(-((np.abs(uu - 0.5) - 0.0) / 0.012) ** 4)
    seam_side = np.exp(-((np.abs(uu - 0.25)) / 0.010) ** 4) + np.exp(-((np.abs(uu - 0.75)) / 0.010) ** 4)
    seams = np.clip(0.8 * seam_c + 0.6 * seam_side, 0.0, 1.0)

    wrinkle = (
        0.045 * np.sin(vv * 16.0 * np.pi + 1.2 * np.sin(uu * 8.0 * np.pi))
        + 0.025 * np.cos(uu * 24.0 * np.pi - vv * 20.0 * np.pi)
    )
    rubber_micro = 0.014 * np.sin(uu * 290.0 * np.pi + vv * 230.0 * np.pi) + 0.010 * np.cos(uu * 410.0 * np.pi - vv * 310.0 * np.pi)
    total_h = 0.50 + wrinkle + rubber_micro - 0.055 * seams

    suit_t = np.clip(0.56 * vv + 0.26 * (1.0 - np.abs(uu - 0.5) * 0.6) + 1.4 * wrinkle - 0.08 * seams, 0.0, 1.0)
    suit_rgb = zml.build_palette_ramp(
        suit_t,
        [
            (0.00, "#B87A04"),
            (0.36, "#DE9E0E"),
            (0.76, "#F8CD24"),
            (1.00, "#FFF05E"),
        ],
    )
    suit_rgb = np.clip(suit_rgb * (1.0 - 0.10 * seams[..., None]), 0.0, 1.0)
    suit_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    suit_rgba[..., :3] = suit_rgb
    suit_path = os.path.join(tex_dir, "HazmatZombie_Suit_BaseColor.png")
    suit_img = zml.save_rgba_png("HazmatZombie_Suit_BaseColor", suit_rgba, suit_path, non_color=False)

    dh_du = (np.roll(total_h, -1, axis=1) - np.roll(total_h, 1, axis=1)) * 0.5
    dh_dv = (np.roll(total_h, 1, axis=0) - np.roll(total_h, -1, axis=0)) * 0.5
    strength = 4.2
    nx, ny, nz = -dh_du * strength, -dh_dv * strength, np.ones_like(dh_du)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    norm_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    norm_rgba[..., 0] = 0.5 + 0.5 * (nx * inv)
    norm_rgba[..., 1] = 0.5 + 0.5 * (ny * inv)
    norm_rgba[..., 2] = 0.5 + 0.5 * (nz * inv)
    norm_path = os.path.join(tex_dir, "HazmatZombie_Suit_Normal.png")
    norm_img = zml.save_rgba_png("HazmatZombie_Suit_Normal", norm_rgba, norm_path, non_color=True)

    # Dark charcoal neoprene gear texture
    s5 = 512
    u5 = np.linspace(0.0, 1.0, s5, dtype=np.float32)
    v5 = np.linspace(1.0, 0.0, s5, dtype=np.float32)
    uu5, vv5 = np.meshgrid(u5, v5)
    g_grain = 0.04 * np.sin(uu5 * 140.0 * np.pi) * np.cos(vv5 * 140.0 * np.pi)
    gear_t = np.clip(0.55 * vv5 + 0.25 * (1.0 - np.abs(uu5 - 0.5)) + g_grain, 0.0, 1.0)
    gear_rgb = zml.build_palette_ramp(
        gear_t,
        [
            (0.00, "#14181D"),
            (0.45, "#212730"),
            (0.85, "#313A46"),
            (1.00, "#434E5C"),
        ],
    )
    gear_rgba = np.ones((s5, s5, 4), dtype=np.float32)
    gear_rgba[..., :3] = gear_rgb
    gear_path = os.path.join(tex_dir, "HazmatZombie_Gear_BaseColor.png")
    gear_img = zml.save_rgba_png("HazmatZombie_Gear_BaseColor", gear_rgba, gear_path, non_color=False)

    # Bioluminescent bubbling toxic green glow texture (tank liquid, visor lens, blaster vial)
    swirl = 0.14 * np.sin(uu5 * 7.0 * np.pi + np.cos(vv5 * 5.0 * np.pi) * 1.4) + 0.09 * np.cos(vv5 * 11.0 * np.pi)
    glow_t = np.clip(0.52 * vv5 + 0.34 * (1.0 - np.abs(uu5 - 0.5)) + swirl, 0.0, 1.0)
    glow_rgb = zml.build_palette_ramp(
        glow_t,
        [
            (0.00, "#0D5C18"),
            (0.35, "#20C834"),
            (0.75, "#5EFF52"),
            (1.00, "#BEFF94"),
        ],
    )
    for bx, by, br in [(0.34, 0.62, 0.095), (0.64, 0.44, 0.072), (0.48, 0.30, 0.055), (0.58, 0.74, 0.048)]:
        dist = np.hypot(uu5 - bx, vv5 - by)
        b_mask = 1.0 - np.clip((dist - br * 0.78) / max(0.015, br * 0.25), 0.0, 1.0)
        glow_rgb = glow_rgb * (1.0 - 0.72 * b_mask[..., None]) + np.array([0.85, 1.0, 0.72], dtype=np.float32) * (0.72 * b_mask[..., None])

    glow_rgba = np.ones((s5, s5, 4), dtype=np.float32)
    glow_rgba[..., :3] = np.clip(glow_rgb, 0.0, 1.0)
    glow_path = os.path.join(tex_dir, "HazmatZombie_Glow_BaseColor.png")
    glow_img = zml.save_rgba_png("HazmatZombie_Glow_BaseColor", glow_rgba, glow_path, non_color=False)

    return {
        "suit": suit_img,
        "suit_normal": norm_img,
        "gear": gear_img,
        "glow": glow_img,
        "suit_file": os.path.basename(suit_path),
        "suit_normal_file": os.path.basename(norm_path),
        "gear_file": os.path.basename(gear_path),
        "glow_file": os.path.basename(glow_path),
    }


def make_superellipsoid_bm(center: Vector, radii: Vector, exp_xy: float = 2.4, exp_z: float = 2.4, n_seg: int = 18, n_rings: int = 12):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    rings = []
    for i in range(n_rings):
        t = i / (n_rings - 1)
        phi = -0.5 * math.pi + t * math.pi
        cp, sp = math.cos(phi), math.sin(phi)
        r_ring = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            xy_mod = (abs(ca) ** exp_xy + abs(sa) ** exp_xy) ** (-1.0 / exp_xy) if (abs(ca) + abs(sa)) > 1e-6 else 1.0
            sx_r = cp * ca * xy_mod
            sy_r = cp * sa * xy_mod
            r3 = (abs(math.hypot(sx_r, sy_r)) ** exp_z + abs(sp) ** exp_z) ** (-1.0 / exp_z)
            p = center + Vector((sx_r * r3 * radii.x, sy_r * r3 * radii.y, sp * r3 * radii.z))
            r_ring.append((bm.verts.new(p), j / n_seg, t))
        rings.append(r_ring)
    for i in range(n_rings - 1):
        ra, rb = rings[i], rings[i + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1 = 1.0 if nj == 0 else ra[nj][1]
            for lp, uvc in zip(f.loops, [(ra[j][1], ra[j][2]), (u1, ra[j][2]), (u1, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[uv].uv = uvc
    return bm


def make_torus_bm(center: Vector, major_r: float, minor_r: float, tilt_deg=(0.0, 0.0, 0.0), n_major: int = 24, n_minor: int = 10):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    rot_m = Euler(tuple(math.radians(a) for a in tilt_deg), "XYZ").to_matrix()
    rings = []
    for i in range(n_major):
        u_t = i / n_major
        a = 2.0 * math.pi * u_t
        ca, sa = math.cos(a), math.sin(a)
        ring_c = Vector((ca * major_r, sa * major_r, 0.0))
        rad_dir = Vector((ca, sa, 0.0))
        up_dir = Vector((0.0, 0.0, 1.0))
        r_verts = []
        for j in range(n_minor):
            v_t = j / n_minor
            b = 2.0 * math.pi * v_t
            p = center + (rot_m @ (ring_c + (rad_dir * math.cos(b) + up_dir * math.sin(b)) * minor_r))
            r_verts.append((bm.verts.new(p), u_t, v_t))
        rings.append(r_verts)
    for i in range(n_major):
        ni = (i + 1) % n_major
        ra, rb = rings[i], rings[ni]
        for j in range(n_minor):
            nj = (j + 1) % n_minor
            f = bm.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            for lp in f.loops:
                lp[uv].uv = (0.5, 0.5)
    return bm


def make_glove_bm(wrist_pos: Vector, fwd_dir: Vector, up_dir: Vector, side_dir: Vector, sx: float, cuff_dir: Vector = None):
    """Smooth sculpted rounded rubber hazmat gauntlet (cuff flare, rounded fist/palm, thumb grip)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Wrist cuff ring flaring slightly over sleeve end
    c_back = wrist_pos - (cuff_dir if cuff_dir else fwd_dir) * 0.045
    merge_bmesh_clean = zml.merge_bmesh
    bm_cuff = zml.build_tube_along_points([c_back, wrist_pos], [0.088, 0.080], n_seg=14, cap_ends=True)
    merge_bmesh_clean(bm, bm_cuff)

    # Rounded gloved palm/mitt wrapping pistol grip cleanly
    bm_palm = bmesh.new()
    bmesh.ops.create_uvsphere(bm_palm, u_segments=14, v_segments=10, radius=1.0)
    palm_uv = bm_palm.loops.layers.uv.new("UVMap")
    palm_c = wrist_pos + fwd_dir * 0.068
    for v in bm_palm.verts:
        v.co = (
            palm_c
            + side_dir * (v.co.x * 0.072)
            + fwd_dir * (v.co.y * 0.082)
            + up_dir * (v.co.z * 0.066)
        )
    for f in bm_palm.faces:
        for lp in f.loops:
            lp[palm_uv].uv = (0.5, 0.5)
    merge_bmesh_clean(bm, bm_palm)

    # Wrapped thumb bolster
    th_pts = [
        wrist_pos + fwd_dir * 0.030 - side_dir * (0.040 * sx) + up_dir * 0.025,
        wrist_pos + fwd_dir * 0.075 - side_dir * (0.055 * sx) + up_dir * 0.048,
        wrist_pos + fwd_dir * 0.112 - side_dir * (0.032 * sx) + up_dir * 0.045,
    ]
    merge_bmesh_clean(bm, zml.build_tube_along_points(th_pts, [0.028, 0.026, 0.020], n_seg=8, cap_ends=True))
    return bm


def build_hazmat_helmet_and_visor(col, mats):
    """Build smooth rounded yellow hazmat helmet w/ dark visor bezel, bubbling green visor lens & twin filter mask."""
    head_c = Vector((0.0, -0.020, 1.535))

    # 1. Sculpted rounded helmet hood covering cranium & neck seal (z = 1.21..1.87m)
    bm_helm = bmesh.new()
    uv_h = bm_helm.loops.layers.uv.new("UVMap")
    n_rings, n_seg = 24, 34
    rings = []
    for i in range(n_rings):
        t = i / (n_rings - 1)
        phi = -0.5 * math.pi + t * math.pi
        if t < 0.12:
            nt = t / 0.12
            rx = 0.150 + 0.110 * (nt ** 0.7)
            ry = 0.145 + 0.110 * (nt ** 0.7)
            zc = 1.215 + 0.055 * nt
        else:
            ht = (t - 0.12) / 0.88
            ang_p = -0.42 * math.pi + ht * 0.92 * math.pi
            cp = max(0.06, math.cos(ang_p))
            rx = 0.342 * cp
            ry = 0.340 * cp
            zc = 1.535 + 0.335 * math.sin(ang_p)
        ring = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            x = ca * rx
            y = -0.020 + sa * ry
            # Slight brow overhang & recessed visor dish in front (-Y, z around 1.55)
            z_dist = abs(zc - 1.565) / 0.145
            frontness = max(0.0, -sa)
            if t > 0.25 and frontness > 0.45 and z_dist < 1.0:
                recess = 0.028 * ((frontness - 0.45) / 0.55) * (1.0 - z_dist * z_dist)
                y += recess
            ring.append((bm_helm.verts.new(Vector((x, y, zc))), j / n_seg, t))
        rings.append(ring)

    for i in range(n_rings - 1):
        ra, rb = rings[i], rings[i + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm_helm.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1 = 1.0 if nj == 0 else ra[nj][1]
            for lp, uvc in zip(f.loops, [(ra[j][1], ra[j][2]), (u1, ra[j][2]), (u1, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[uv_h].uv = uvc
    helm_obj = zml.finalize_bmesh_object("HZ_Helmet", bm_helm, col, mats["suit"])

    # 2. Dark Rubber Oval Visor Gasket Frame (HazmatZombie.png wide dark visor rim)
    bezel_pts = []
    for k in range(28):
        a = (2.0 * math.pi * k) / 28
        ca, sa = math.cos(a), math.sin(a)
        x = ca * 0.215
        z = 1.565 + sa * 0.118
        y = -0.255 - 0.088 * math.cos(ca * 0.85)
        bezel_pts.append(Vector((x, y, z)))
    bezel_pts.append(bezel_pts[0].copy())
    bm_bez = zml.build_tube_along_points(bezel_pts, [0.032] * len(bezel_pts), n_seg=10, cap_ends=False)
    bez_obj = zml.finalize_bmesh_object("HZ_VisorBezel", bm_bez, col, mats["gear"])

    # 3. Glowing Neon-Green Domed Visor Lens + Twin Pale Highlight Spots (HazmatZombie.png signature!)
    bm_vis = make_superellipsoid_bm(Vector((0.0, -0.292, 1.565)), Vector((0.205, 0.068, 0.110)), exp_xy=2.2, exp_z=2.2, n_seg=22, n_rings=14)
    vis_obj = zml.finalize_bmesh_object("HZ_VisorGlass", bm_vis, col, mats["glow"])

    # Subtle twin glowing eyes / spots etched inside visor plane
    bm_spots = bmesh.new()
    for sx, rad in [(-0.075, 0.026), (0.065, 0.022)]:
        zml.merge_bmesh(bm_spots, make_superellipsoid_bm(Vector((sx, -0.352, 1.562)), Vector((rad, 0.012, rad)), exp_xy=2.0, exp_z=2.0, n_seg=12, n_rings=8))
    spots_obj = zml.finalize_bmesh_object("HZ_VisorSpots", bm_spots, col, mats["white_glow"])

    # 4. Twin Circular Respirator Mask Snout & Glowing Filter Pods on Chin
    bm_resp = make_superellipsoid_bm(Vector((0.0, -0.320, 1.405)), Vector((0.125, 0.072, 0.068)), exp_xy=2.2, exp_z=2.2, n_seg=16, n_rings=10)
    for sx in (-1.0, 1.0):
        zml.merge_bmesh(bm_resp, make_superellipsoid_bm(Vector((sx * 0.098, -0.365, 1.385)), Vector((0.078, 0.056, 0.078)), exp_xy=2.0, exp_z=2.0, n_seg=16, n_rings=10))
    resp_obj = zml.finalize_bmesh_object("HZ_Respirator", bm_resp, col, mats["gear"])

    bm_fc = bmesh.new()
    for sx in (-1.0, 1.0):
        zml.merge_bmesh(bm_fc, make_superellipsoid_bm(Vector((sx * 0.098, -0.410, 1.385)), Vector((0.044, 0.020, 0.044)), exp_xy=2.0, exp_z=2.0, n_seg=14, n_rings=8))
    fc_obj = zml.finalize_bmesh_object("HZ_FilterCores", bm_fc, col, mats["glow"])

    return [helm_obj, bez_obj, vis_obj, spots_obj, resp_obj, fc_obj]


def build_hazmat_suit_gear_and_blaster(col, mats):
    """Build smooth rubberized hazmat suit torso, harness, acid backpack, kneepads, boots, gloves & Acid Blaster + Aura."""
    # 1. Sculpted Yellow Hazmat Torso (smooth rounded capsule torso z = 0.56..1.25)
    bm_t = make_superellipsoid_bm(Vector((0.0, 0.0, 0.905)), Vector((0.278, 0.192, 0.352)), exp_xy=2.5, exp_z=2.6, n_seg=28, n_rings=20)
    torso_obj = zml.finalize_bmesh_object("HZ_Torso", bm_t, col, mats["suit"])

    # Dark collar gasket ring
    bm_col = make_torus_bm(Vector((0.0, -0.012, 1.225)), major_r=0.165, minor_r=0.036, tilt_deg=(4.0, 0.0, 0.0), n_major=22, n_minor=10)
    col_obj = zml.finalize_bmesh_object("HZ_CollarSeal", bm_col, col, mats["gear"])

    # Dark Waist Belt & Yellow Buckle
    bm_belt = make_torus_bm(Vector((0.0, 0.0, 0.675)), major_r=0.238, minor_r=0.048, tilt_deg=(0.0, 0.0, 0.0), n_major=26, n_minor=10)
    for v in bm_belt.verts:
        v.co.y *= 0.80
    belt_obj = zml.finalize_bmesh_object("HZ_WaistBelt", bm_belt, col, mats["gear"])

    bm_bk = make_superellipsoid_bm(Vector((0.0, -0.228, 0.675)), Vector((0.075, 0.028, 0.048)), exp_xy=3.2, exp_z=3.0, n_seg=14, n_rings=10)
    bk_obj = zml.finalize_bmesh_object("HZ_BeltBuckle", bm_bk, col, mats["suit"])

    # Contoured Dark Shoulder Harness Straps hugging torso front & back
    bm_har = bmesh.new()
    for sx in (-1.0, 1.0):
        st_pts = [
            Vector((sx * 0.145, -0.192, 0.680)),
            Vector((sx * 0.165, -0.205, 0.920)),
            Vector((sx * 0.160, -0.165, 1.150)),
            Vector((sx * 0.145, -0.015, 1.245)),
            Vector((sx * 0.145, 0.155, 1.175)),
            Vector((sx * 0.145, 0.215, 0.960)),
            Vector((sx * 0.145, 0.195, 0.700)),
        ]
        zml.merge_bmesh(bm_har, zml.build_tube_along_points(st_pts, [0.030] * len(st_pts), n_seg=10, cap_ends=True, scale_xy=(1.45, 0.60)))
    har_obj = zml.finalize_bmesh_object("HZ_Harness", bm_har, col, mats["gear"])

    # Chest Biohazard / Pressure Core Gauge
    bm_cg = make_superellipsoid_bm(Vector((0.0, -0.192, 0.985)), Vector((0.088, 0.036, 0.088)), exp_xy=2.0, exp_z=2.0, n_seg=16, n_rings=10)
    cg_obj = zml.finalize_bmesh_object("HZ_ChestGauge", bm_cg, col, mats["gear"])
    bm_cgg = make_superellipsoid_bm(Vector((0.0, -0.214, 0.985)), Vector((0.052, 0.022, 0.052)), exp_xy=2.0, exp_z=2.0, n_seg=14, n_rings=8)
    cgg_obj = zml.finalize_bmesh_object("HZ_ChestGaugeCore", bm_cgg, col, mats["glow"])

    # Rounded Double-Chamber Toxic Backpack Tank (+Y back)
    bm_pack = make_superellipsoid_bm(Vector((0.0, 0.275, 0.945)), Vector((0.228, 0.118, 0.285)), exp_xy=3.0, exp_z=2.8, n_seg=20, n_rings=14)
    pack_obj = zml.finalize_bmesh_object("HZ_BackpackFrame", bm_pack, col, mats["gear"])

    bm_liq = make_superellipsoid_bm(Vector((0.0, 0.308, 0.945)), Vector((0.185, 0.105, 0.232)), exp_xy=2.6, exp_z=2.6, n_seg=20, n_rings=14)
    liq_obj = zml.finalize_bmesh_object("HZ_TankLiquid", bm_liq, col, mats["glow"])

    bm_mani = bmesh.new()
    for sx in (-0.11, 0.11):
        zml.merge_bmesh(bm_mani, make_superellipsoid_bm(Vector((sx, 0.285, 1.245)), Vector((0.055, 0.055, 0.035)), exp_xy=2.0, exp_z=2.0, n_seg=12, n_rings=8))
    mani_pts = [Vector((-0.11, 0.285, 1.275)), Vector((0.0, 0.285, 1.295)), Vector((0.11, 0.285, 1.275))]
    zml.merge_bmesh(bm_mani, zml.build_tube_along_points(mani_pts, [0.028, 0.032, 0.028], n_seg=10, cap_ends=True))
    # Flexible metallic feed hose looping cleanly from tank side toward right hip/arm
    hose_pts = [
        Vector((-0.16, 0.285, 0.78)),
        Vector((-0.27, 0.190, 0.74)),
        Vector((-0.30, -0.020, 0.78)),
        Vector((-0.24, -0.210, 0.87)),
    ]
    zml.merge_bmesh(bm_mani, zml.build_tube_along_points(hose_pts, [0.024, 0.022, 0.020, 0.020], n_seg=10, cap_ends=True))
    mani_obj = zml.finalize_bmesh_object("HZ_TankManifold", bm_mani, col, mats["metal"])

    torso_extras = [col_obj, belt_obj, bk_obj, har_obj, cg_obj, cgg_obj, pack_obj, liq_obj, mani_obj]

    # 2. Legs, Circular Kneepads & Grounded Hazard Boots (min_z = 0.000m!)
    legs_objs = []
    leg_extras = []
    for side_name, sx in [("R", -1.0), ("L", 1.0)]:
        leg_pts = [
            Vector((sx * 0.155, 0.005, 0.66)),
            Vector((sx * 0.160, -0.008, 0.48)),
            Vector((sx * 0.160, -0.014, 0.34)),
            Vector((sx * 0.160, 0.002, 0.18)),
            Vector((sx * 0.160, 0.000, 0.105)),
        ]
        bm_leg = zml.build_tube_along_points(leg_pts, [0.122, 0.112, 0.106, 0.104, 0.110], n_seg=14, cap_ends=True)
        leg_obj = zml.finalize_bmesh_object(f"HZ_Leg_{side_name}", bm_leg, col, mats["suit"])

        # Signature HazmatZombie.png dark round kneepads!
        bm_kp = make_superellipsoid_bm(Vector((sx * 0.160, -0.108, 0.365)), Vector((0.088, 0.036, 0.088)), exp_xy=2.0, exp_z=2.0, n_seg=14, n_rings=10)
        kp_obj = zml.finalize_bmesh_object(f"HZ_Kneepad_{side_name}", bm_kp, col, mats["gear"])
        leg_extras.append((kp_obj, f"Bone_Leg_{side_name}"))

        # Chunky protective rubber boot grounded strictly at Z = 0.000m
        bm_boot = bmesh.new()
        bmesh.ops.create_uvsphere(bm_boot, u_segments=18, v_segments=12, radius=1.0)
        uv_bt = bm_boot.loops.layers.uv.new("UVMap")
        cx = sx * 0.160
        for v in bm_boot.verts:
            ux, uy, uz = v.co.x, v.co.y, v.co.z
            width = 0.112 * (1.0 + 0.14 * max(0.0, -uy) - 0.12 * max(0.0, uy))
            x = cx + ux * width
            y = -0.052 + uy * 0.184
            z = 0.068 + uz * 0.072
            if z < 0.0:
                z = 0.0
            elif uz < -0.45:
                z *= 0.25
            v.co = Vector((x, y, z))
        for f in bm_boot.faces:
            for lp in f.loops:
                lp[uv_bt].uv = (0.5, 0.5)
        boot_obj = zml.finalize_bmesh_object(f"HZ_Boot_{side_name}", bm_boot, col, mats["gear"])
        legs_objs.append((leg_obj, boot_obj, f"Bone_Leg_{side_name}"))

        # Green protective toe/arch glow trim matching HazmatZombie.png boots!
        bm_trim = make_superellipsoid_bm(Vector((cx, -0.075, 0.032)), Vector((0.098, 0.125, 0.022)), exp_xy=2.4, exp_z=2.2, n_seg=14, n_rings=8)
        for v in bm_trim.verts:
            if v.co.z < 0.004:
                v.co.z = 0.004
        trim_obj = zml.finalize_bmesh_object(f"HZ_BootGlow_{side_name}", bm_trim, col, mats["glow"])
        leg_extras.append((trim_obj, f"Bone_Leg_{side_name}"))

    # 3. Two-Handed Blaster Stance Arms & Dark Rubber Hazmat Gauntlet Gloves
    arm_specs = [
        ("R", -1.0, Vector((-0.295, -0.035, 1.090)), Vector((-0.315, -0.265, 1.025)), Vector((-0.185, -0.500, 1.015))),
        ("L", 1.0, Vector((0.295, -0.035, 1.090)), Vector((0.245, -0.275, 1.005)), Vector((-0.035, -0.595, 1.015))),
    ]
    arm_objs = []
    for side_name, sx, sh_pos, el_pos, wr_pos in arm_specs:
        slv_pts = [
            Vector((sx * 0.215, 0.010, 1.085)),
            sh_pos,
            sh_pos.lerp(el_pos, 0.55),
            el_pos + (el_pos - sh_pos).normalized() * 0.02,
        ]
        bm_up = zml.build_tube_along_points(slv_pts, [0.076, 0.094, 0.090, 0.088], n_seg=14, cap_ends=True)
        up_obj = zml.finalize_bmesh_object(f"HZ_UpperArm_{side_name}", bm_up, col, mats["suit"])

        fa_dir = (wr_pos - el_pos).normalized()
        fa_pts = [el_pos - fa_dir * 0.03, el_pos.lerp(wr_pos, 0.45), wr_pos]
        bm_fa = zml.build_tube_along_points(fa_pts, [0.084, 0.082, 0.078], n_seg=14, cap_ends=True)
        fa_obj = zml.finalize_bmesh_object(f"HZ_Forearm_{side_name}", bm_fa, col, mats["suit"])

        up_ax = Vector((0.0, 0.0, 1.0))
        side_ax = Vector((0.0, 0.0, 1.0)).cross(fa_dir).normalized()
        bm_gl = make_glove_bm(wr_pos, fa_dir, up_ax, side_ax, sx, cuff_dir=fa_dir)
        gl_obj = zml.finalize_bmesh_object(f"HZ_Glove_{side_name}", bm_gl, col, mats["gear"])
        arm_objs.append((up_obj, fa_obj, gl_obj, sh_pos, el_pos, wr_pos, side_name))

    # 4. Acid Blaster (`Bone_Weapon` attached to `Bone_Forearm_R`) + Strong Attack Gun Aura
    grip_pos = Vector((-0.155, -0.535, 1.035))
    muzzle_pos = Vector((-0.115, -1.045, 1.055))
    gun_fwd = (muzzle_pos - grip_pos).normalized()
    gun_side = Vector((0.0, 0.0, 1.0)).cross(gun_fwd).normalized()
    gun_up = gun_fwd.cross(gun_side).normalized()

    # Main blaster body + handle grip + barrel shroud
    bm_gun = bmesh.new()
    rec_pts = [
        grip_pos - gun_fwd * 0.075,
        grip_pos + gun_fwd * 0.145,
        grip_pos + gun_fwd * 0.345,
        grip_pos + gun_fwd * 0.460,
    ]
    zml.merge_bmesh(bm_gun, zml.build_tube_along_points(rec_pts, [0.068, 0.080, 0.074, 0.062], n_seg=14, cap_ends=True, scale_xy=(0.82, 1.15)))
    # Vertical grip handle seated cleanly inside right glove
    grip_pts = [grip_pos - gun_up * 0.125 - gun_fwd * 0.015, grip_pos + gun_up * 0.015]
    zml.merge_bmesh(bm_gun, zml.build_tube_along_points(grip_pts, [0.042, 0.046], n_seg=10, cap_ends=True))
    gun_body_obj = zml.finalize_bmesh_object("HZ_BlasterBody", bm_gun, col, mats["gear"])

    # Metallic cooling collar rings along barrel
    bm_gmet = bmesh.new()
    for t_b in (0.36, 0.45):
        bp0 = grip_pos + gun_fwd * t_b
        bp1 = grip_pos + gun_fwd * (t_b + 0.025)
        zml.merge_bmesh(bm_gmet, zml.build_tube_along_points([bp0, bp1], [0.070, 0.070], n_seg=14, cap_ends=True))
    gmet_obj = zml.finalize_bmesh_object("HZ_BlasterTrim", bm_gmet, col, mats["metal"])

    # Top glowing neon-green acid sight/vial + glowing muzzle bore (matches HazmatZombie.png!)
    vial_p0 = grip_pos + gun_fwd * 0.06 + gun_up * 0.095
    vial_p1 = grip_pos + gun_fwd * 0.25 + gun_up * 0.095
    bm_gvial = zml.build_tube_along_points([vial_p0, vial_p1], [0.046, 0.044], n_seg=14, cap_ends=True)
    gvial_obj = zml.finalize_bmesh_object("HZ_BlasterVial", bm_gvial, col, mats["glow"])

    bm_nozz = zml.build_tube_along_points(
        [muzzle_pos - gun_fwd * 0.045, muzzle_pos, muzzle_pos + gun_fwd * 0.015],
        [0.066, 0.088, 0.056],
        n_seg=16,
        cap_ends=True,
    )
    nozz_obj = zml.finalize_bmesh_object("HZ_BlasterNozzle", bm_nozz, col, mats["glow"])

    # Strong Attack Gun Aura Meshes (parented to Bone_AuraCore, Bone_AuraRing1, Bone_AuraRing2 under Bone_Weapon)
    aura_center = muzzle_pos - gun_fwd * 0.045
    bm_ac = make_superellipsoid_bm(aura_center, Vector((0.165, 0.185, 0.165)), exp_xy=2.0, exp_z=2.0, n_seg=18, n_rings=12)
    ac_obj = zml.finalize_bmesh_object("HZ_GunAura_Core", bm_ac, col, mats["aura_core"])

    bm_ar1 = make_torus_bm(aura_center - gun_fwd * 0.06, major_r=0.22, minor_r=0.022, tilt_deg=(78.0, 12.0, 22.0), n_major=26, n_minor=10)
    ar1_obj = zml.finalize_bmesh_object("HZ_GunAura_Ring1", bm_ar1, col, mats["aura_ring"])

    bm_ar2 = make_torus_bm(aura_center + gun_fwd * 0.02, major_r=0.28, minor_r=0.018, tilt_deg=(102.0, -18.0, -25.0), n_major=28, n_minor=10)
    ar2_obj = zml.finalize_bmesh_object("HZ_GunAura_Ring2", bm_ar2, col, mats["aura_ring"])

    weapon_objs = [gun_body_obj, gmet_obj, gvial_obj, nozz_obj]
    aura_specs = [
        (ac_obj, aura_center, "Bone_AuraCore"),
        (ar1_obj, aura_center - gun_fwd * 0.06, "Bone_AuraRing1"),
        (ar2_obj, aura_center + gun_fwd * 0.02, "Bone_AuraRing2"),
    ]

    return torso_obj, torso_extras, legs_objs, leg_extras, arm_objs, grip_pos, muzzle_pos, weapon_objs, aura_specs


def build_hazmat_rig(col, head_objs, torso_obj, torso_extras, legs_objs, leg_extras, arm_objs, grip_pos, muzzle_pos, weapon_objs, aura_specs):
    """Build Hazmat Zombie armature w/ Bone_Weapon & Bone_AuraCore/Ring1/Ring2."""
    assignments = [(torso_obj, "Bone_Torso")]
    for ho in head_objs:
        assignments.append((ho, "Bone_Head"))
    for te in torso_extras:
        assignments.append((te, "Bone_Torso"))
    for leg_obj, boot_obj, bname in legs_objs:
        assignments.append((leg_obj, bname))
        assignments.append((boot_obj, bname))
    for lo, bname in leg_extras:
        assignments.append((lo, bname))
    for up_obj, fa_obj, gl_obj, _, _, _, sname in arm_objs:
        assignments.append((up_obj, f"Bone_UpperArm_{sname}"))
        assignments.append((fa_obj, f"Bone_Forearm_{sname}"))
        assignments.append((gl_obj, f"Bone_Forearm_{sname}"))
    for wo in weapon_objs:
        assignments.append((wo, "Bone_Weapon"))
    for ao, _, bname in aura_specs:
        assignments.append((ao, bname))

    bpy.context.view_layer.update()
    orig_centers = {obj.name: (zml.world_bbox_center(obj), obj.matrix_world.copy()) for obj, _ in assignments}

    arm_data = bpy.data.armatures.new("HazmatZombie_Rig_Data")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new("HazmatZombie_Rig", arm_data)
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

    for _, _, leg_b in legs_objs:
        sx = 1.0 if leg_b.endswith("_L") else -1.0
        eb_leg = arm_data.edit_bones.new(leg_b)
        eb_leg.head = Vector((sx * 0.160, 0.0, 0.62))
        eb_leg.tail = Vector((sx * 0.160, 0.0, 0.06))
        eb_leg.parent = eb_hips
        eb_leg.align_roll(Vector((0.0, -1.0, 0.0)))

    eb_forearm_r = None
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
        if sname == "R":
            eb_forearm_r = eb_fa

    eb_wpn = arm_data.edit_bones.new("Bone_Weapon")
    eb_wpn.head = grip_pos.copy()
    eb_wpn.tail = muzzle_pos.copy()
    eb_wpn.parent = eb_forearm_r
    eb_wpn.align_roll(Vector((0.0, 0.0, 1.0)))

    for _, ac_pt, bname in aura_specs:
        eb_a = arm_data.edit_bones.new(bname)
        eb_a.head = ac_pt.copy()
        eb_a.tail = ac_pt + (muzzle_pos - grip_pos).normalized() * 0.18
        eb_a.parent = eb_wpn
        eb_a.align_roll(Vector((0.0, 0.0, 1.0)))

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

    print(f"HAZMAT_RIG_VERIFIED: {len(assignments)} meshes parented (<0.001m drift)")
    return arm_obj


def author_hazmat_animations(arm_obj):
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

    def hide_aura_bones():
        for b in ("Bone_AuraCore", "Bone_AuraRing1", "Bone_AuraRing2"):
            arm_obj.pose.bones[b].scale = Vector((0.001, 0.001, 0.001))

    # 1. Idle (frames 1..33 loop): alert two-handed acid blaster stance, aura hidden
    idle_act = bpy.data.actions.new("Idle")
    arm_obj.animation_data.action = idle_act
    for f in (1, 9, 17, 25, 33):
        ph = 2.0 * math.pi * ((f - 1) / 32.0)
        zml.reset_pose_bones(arm_obj)
        hide_aura_bones()
        set_world_loc_delta("Bone_Hips", Vector((0.0, 0.0, -0.025 * (0.5 - 0.5 * math.cos(ph)))))
        set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), 4.0 + 2.0 * math.sin(ph))
        set_world_rot("Bone_Head", Vector((1.0, 0.0, 0.0)), -3.0 - 1.5 * math.sin(ph))
        set_world_rot("Bone_Weapon", Vector((1.0, 0.0, 0.0)), 2.5 * math.sin(ph))
        zml.key_all_bones(arm_obj, f)
    zml.smooth_action_fcurves(idle_act)
    t_idle = arm_obj.animation_data.nla_tracks.new()
    t_idle.name = "Idle"
    t_idle.strips.new("Idle", 1, idle_act).name = "Idle"

    # 2. WalkShuffle (frames 1..25 loop): steady heavy-booted patrol keeping weapon level
    walk_act = bpy.data.actions.new("WalkShuffle")
    arm_obj.animation_data.action = walk_act
    for f in [1, 4, 7, 10, 13, 16, 19, 22, 25]:
        ph = 2.0 * math.pi * ((f - 1) / 24.0)
        s = math.sin(ph)
        zml.reset_pose_bones(arm_obj)
        hide_aura_bones()
        set_world_loc_delta("Bone_Hips", Vector((0.0, 0.0, -0.038 * abs(math.cos(ph)))))
        set_world_rot("Bone_Torso", Vector((0.0, 0.0, 1.0)), -4.0 * s)
        set_world_rot("Bone_Head", Vector((0.0, 0.0, 1.0)), 4.0 * s)
        set_world_rot("Bone_Leg_L", Vector((1.0, 0.0, 0.0)), 24.0 * s)
        set_world_rot("Bone_Leg_R", Vector((1.0, 0.0, 0.0)), -24.0 * s)
        set_world_rot("Bone_Weapon", Vector((1.0, 0.0, 0.0)), -2.0 * abs(s))
        zml.key_all_bones(arm_obj, f)
    zml.smooth_action_fcurves(walk_act)
    t_walk = arm_obj.animation_data.nla_tracks.new()
    t_walk.name = "WalkShuffle"
    t_walk.strips.new("WalkShuffle", 1, walk_act).name = "WalkShuffle"

    # 3. AttackAcidShot (frames 1..15): crisp primary shot recoil, aura stays hidden
    shot_act = bpy.data.actions.new("AttackAcidShot")
    arm_obj.animation_data.action = shot_act
    for f in (1, 15):
        zml.reset_pose_bones(arm_obj)
        hide_aura_bones()
        zml.key_all_bones(arm_obj, f)
    zml.reset_pose_bones(arm_obj)
    hide_aura_bones()
    set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), -6.0)
    set_world_rot("Bone_Forearm_R", Vector((1.0, 0.0, 0.0)), -16.0)
    set_world_rot("Bone_Weapon", Vector((1.0, 0.0, 0.0)), -22.0)
    zml.key_all_bones(arm_obj, 4)
    zml.smooth_action_fcurves(shot_act)
    t_shot = arm_obj.animation_data.nla_tracks.new()
    t_shot.name = "AttackAcidShot"
    t_shot.strips.new("AttackAcidShot", 1, shot_act).name = "AttackAcidShot"

    # 4. AttackBioCharge (frames 1..25 loop): braced stance + dramatic spinning glowing Gun Aura!
    charge_act = bpy.data.actions.new("AttackBioCharge")
    arm_obj.animation_data.action = charge_act
    for f in [1, 7, 13, 19, 25]:
        t = (f - 1) / 24.0
        pulse = 1.0 + 0.20 * math.sin(2.0 * math.pi * t * 2.0)
        spin = 360.0 * t
        zml.reset_pose_bones(arm_obj)
        set_world_loc_delta("Bone_Hips", Vector((0.0, 0.03, -0.055)))
        set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), -10.0)
        set_world_rot("Bone_Head", Vector((1.0, 0.0, 0.0)), 8.0)
        set_world_rot("Bone_Leg_L", Vector((1.0, 0.0, 0.0)), 14.0)
        set_world_rot("Bone_Leg_R", Vector((1.0, 0.0, 0.0)), -14.0)
        set_world_rot("Bone_Weapon", Vector((1.0, 0.0, 0.0)), -6.0 + 3.0 * math.sin(4.0 * math.pi * t))

        arm_obj.pose.bones["Bone_AuraCore"].scale = Vector((pulse * 1.15, pulse * 1.15, pulse * 1.15))
        set_world_rot("Bone_AuraCore", Vector((0.0, 1.0, 0.0)), spin)
        arm_obj.pose.bones["Bone_AuraRing1"].scale = Vector((pulse * 1.25, pulse * 1.25, pulse * 1.25))
        set_world_rot("Bone_AuraRing1", Vector((0.0, -1.0, 0.4)), spin)
        arm_obj.pose.bones["Bone_AuraRing2"].scale = Vector((1.10 + 0.24 * math.cos(4.0 * math.pi * t),) * 3)
        set_world_rot("Bone_AuraRing2", Vector((0.4, 1.0, 0.0)), -spin * 1.35)
        zml.key_all_bones(arm_obj, f)
    zml.smooth_action_fcurves(charge_act)
    t_charge = arm_obj.animation_data.nla_tracks.new()
    t_charge.name = "AttackBioCharge"
    t_charge.strips.new("AttackBioCharge", 1, charge_act).name = "AttackBioCharge"

    # 5. AttackBioFire (frames 1..19): massive disruptor blast kickback + aura dissipation
    fire_act = bpy.data.actions.new("AttackBioFire")
    arm_obj.animation_data.action = fire_act
    zml.reset_pose_bones(arm_obj)
    arm_obj.pose.bones["Bone_AuraCore"].scale = Vector((1.45, 1.45, 1.45))
    arm_obj.pose.bones["Bone_AuraRing1"].scale = Vector((1.55, 1.55, 1.55))
    arm_obj.pose.bones["Bone_AuraRing2"].scale = Vector((1.65, 1.65, 1.65))
    zml.key_all_bones(arm_obj, 1)

    zml.reset_pose_bones(arm_obj)
    hide_aura_bones()
    set_world_loc_delta("Bone_Hips", Vector((0.0, 0.06, -0.05)))
    set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), -10.0)
    set_world_rot("Bone_Head", Vector((1.0, 0.0, 0.0)), 6.0)
    set_world_rot("Bone_Forearm_R", Vector((1.0, 0.0, 0.0)), -14.0)
    set_world_rot("Bone_Weapon", Vector((1.0, 0.0, 0.0)), -20.0)
    zml.key_all_bones(arm_obj, 5)

    zml.reset_pose_bones(arm_obj)
    hide_aura_bones()
    zml.key_all_bones(arm_obj, 19)
    zml.smooth_action_fcurves(fire_act)
    t_fire = arm_obj.animation_data.nla_tracks.new()
    t_fire.name = "AttackBioFire"
    t_fire.strips.new("AttackBioFire", 1, fire_act).name = "AttackBioFire"

    arm_obj.animation_data.action = None
    zml.reset_pose_bones(arm_obj)
    return t_idle, t_walk, t_shot, t_charge, t_fire


def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    hz_col = bpy.data.collections.new("HazmatZombie")
    studio_col = bpy.data.collections.new("PreviewStudio")
    scene.collection.children.link(hz_col)
    scene.collection.children.link(studio_col)

    tex = generate_hazmat_textures(TEXTURE_DIR)
    for fname in (tex["suit_file"], tex["suit_normal_file"], tex["gear_file"], tex["glow_file"]):
        shutil.copy2(os.path.join(TEXTURE_DIR, fname), os.path.join(UNITY_TEX_DIR, fname))

    # Glow mat w/ emission node linked to Base Color texture
    glow_mat = zml.create_image_material("HZ_Glow_Mat", tex["glow"], roughness=0.14, specular=0.80, coat_weight=0.75)
    g_bsdf = glow_mat.node_tree.nodes.get("Principled BSDF")
    g_tex = [n for n in glow_mat.node_tree.nodes if n.type == "TEX_IMAGE"][0]
    glow_mat.node_tree.links.new(g_tex.outputs["Color"], g_bsdf.inputs["Emission Color"])
    g_bsdf.inputs["Emission Strength"].default_value = 2.8

    mats = {
        "suit": zml.create_image_material(
            "HZ_Suit_Mat",
            tex["suit"],
            roughness=0.40,
            specular=0.45,
            coat_weight=0.28,
            normal_img=tex["suit_normal"],
            normal_strength=0.78,
            repeat_wrap=True,
        ),
        "gear": zml.create_image_material("HZ_Gear_Mat", tex["gear"], roughness=0.48, specular=0.38, repeat_wrap=True),
        "glow": glow_mat,
        "white_glow": zml.create_solid_material("HZ_WhiteGlow_Mat", "#DCFFCC", roughness=0.12, emission_hex="#E2FFCE", emission_strength=3.2),
        "metal": zml.create_solid_material("HZ_Metal_Mat", "#8E9BA8", roughness=0.28, specular=0.65, metallic=0.84),
        "aura_core": zml.create_solid_material("HZ_AuraCore_Mat", "#4CFF4C", roughness=0.10, emission_hex="#6CFF56", emission_strength=5.2, alpha=0.58),
        "aura_ring": zml.create_solid_material("HZ_AuraRing_Mat", "#A6FF38", roughness=0.08, emission_hex="#8EFF38", emission_strength=6.2, alpha=0.82),
    }

    head_objs = build_hazmat_helmet_and_visor(hz_col, mats)
    torso_obj, torso_extras, legs_objs, leg_extras, arm_objs, grip_pos, muzzle_pos, weapon_objs, aura_specs = build_hazmat_suit_gear_and_blaster(hz_col, mats)
    arm_obj = build_hazmat_rig(hz_col, head_objs, torso_obj, torso_extras, legs_objs, leg_extras, arm_objs, grip_pos, muzzle_pos, weapon_objs, aura_specs)

    tracks = author_hazmat_animations(arm_obj)
    t_idle, t_walk, t_shot, t_charge, t_fire = tracks

    for t in (t_walk, t_shot, t_charge, t_fire):
        t.mute = True
    t_idle.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    # Stats excluding hidden aura geometry
    for ao, _, _ in aura_specs:
        ao.hide_viewport = True
    hv, hp, ht, hmin, hmax = zml.collection_mesh_stats(hz_col)
    for ao, _, _ in aura_specs:
        ao.hide_viewport = False
    print(f"HAZMAT_STATS: verts={hv} polys={hp} tris={ht} width={hmax.x-hmin.x:.3f}m depth={hmax.y-hmin.y:.3f}m min_z={hmin.z:.4f}m max_z={hmax.z:.3f}m")

    cam_obj, _ = zml.setup_preview_studio(studio_col)
    look_tgt = Vector((0.0, -0.10, 0.96))
    zml.aim_camera(cam_obj, (1.85, -2.75, 1.38), look_tgt)

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"SAVED_BLEND: {BLEND_PATH}")

    # Export FBX with ALL 5 NLA tracks enabled
    arm_obj.animation_data.action = None
    for t in tracks:
        t.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    zml.export_rigged_fbx(hz_col, arm_obj, os.path.join(UNITY_MODEL_DIR, "HazmatZombie.fbx"))

    if "--skip-renders" in sys.argv:
        return

    # 1. 4-Angle Turnaround Preview Sheet
    for t in (t_walk, t_shot, t_charge, t_fire):
        t.mute = True
    t_idle.mute = False
    views = [
        ("front", (0.0, -2.95, 1.05), False, 1),
        ("three_quarter", (1.85, -2.55, 1.32), True, 6),
        ("side", (2.95, -0.15, 1.05), False, 1),
        ("back_three_quarter", (-1.85, 2.55, 1.32), False, 1),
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
    zml.stitch_grid_2x2(v_paths, "HazmatZombie_PreviewSheet", os.path.join(PREVIEW_DIR, "HazmatZombie_PreviewSheet.png"))

    # 2. Strong Attack Bio-Disruptor Gun Aura Sequence (Ready -> Aura Charge -> Peak Gun Aura -> Bio Fire Recoil)
    t_walk.mute = True
    zml.aim_camera(cam_obj, (1.80, -2.50, 1.25), Vector((-0.05, -0.35, 0.96)))
    bio_paths = []
    for label, track, fnum in [
        ("ready", t_idle, 1),
        ("charge_start", t_charge, 7),
        ("charge_peak", t_charge, 19),
        ("bio_fire", t_fire, 5),
    ]:
        track.mute = False
        scene.frame_set(fnum)
        bpy.context.view_layer.update()
        out = os.path.join(PREVIEW_DIR, f"bio_{label}.png")
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        track.mute = True
        bio_paths.append(out)
    zml.stitch_strip(bio_paths, "HazmatZombie_BioAttack_Strip", os.path.join(PREVIEW_DIR, "HazmatZombie_BioAttack_Strip.png"))
    print("HAZMAT_ZOMBIE_ALL_RENDERS_OK")


if __name__ == "__main__":
    main()
