"""
Build the smooth sculpted 3D Shadowcap (Assassin Fungi) character matching FungalAssassin_Concept.png:
- Swept-back pointed midnight-violet ink-cap mushroom hood w/ notched rim, glowing cyan spots,
  and vibrant electric-cyan radial underside gills (`Bone_Head` + flexible `Bone_CapTip`).
- Dark obsidian shadowed face w/ sharp glowing electric-cyan crescent eyes.
- Lean cream-parchment stem torso & limbs, layered dark-violet wrapped neck scarf w/ 2
  flowing tattered trailing tails (`Bone_Scarf1`, `Bone_Scarf2`), and tied waist sash.
- Vine-mycelium spiral-wrapped forearms terminating in twin curved razor-sharp bioluminescent
  cyan spore-sickle mantis blades (`Bone_BladeL`, `Bone_BladeR`).
- Crouched athletic legs transitioning into splayed gnarled root-tendril feet grounded at `min_z = 0.000 m`.

Exports:
- BlenderSources/FungalAssassin/FungalAssassin.blend
- Assets/Resources/Models/FungalAssassin/FungalAssassin.fbx
  (Idle, RunSprint, AttackSlashCombo, ShadowBurrowAmbush)
- Assets/Resources/Models/FungalAssassin/Textures/*.png
- Previews: FungalAssassin_PreviewSheet.png & FungalAssassin_Attacks_Strip.png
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
BLEND_PATH = os.path.join(SCRIPT_DIR, "FungalAssassin.blend")

UNITY_MODEL_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "FungalAssassin")
UNITY_TEX_DIR = os.path.join(UNITY_MODEL_DIR, "Textures")


def ensure_dirs():
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(UNITY_MODEL_DIR, exist_ok=True)
    os.makedirs(UNITY_TEX_DIR, exist_ok=True)


def normal_from_height(h: np.ndarray, strength: float = 4.0) -> np.ndarray:
    dh_du = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dh_dv = (np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)) * 0.5
    nx, ny, nz = -dh_du * strength, -dh_dv * strength, np.ones_like(dh_du)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    rgba = np.ones((h.shape[0], h.shape[1], 4), dtype=np.float32)
    rgba[..., 0] = 0.5 + 0.5 * (nx * inv)
    rgba[..., 1] = 0.5 + 0.5 * (ny * inv)
    rgba[..., 2] = 0.5 + 0.5 * (nz * inv)
    return rgba


def attach_emission_texture(mat, em_img: bpy.types.Image, strength: float = 2.8, repeat_wrap: bool = False):
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    etex = nt.nodes.new("ShaderNodeTexImage")
    etex.image = em_img
    etex.extension = "REPEAT" if repeat_wrap else "EXTEND"
    etex.location = (-360, -280)
    nt.links.new(etex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = strength


def generate_assassin_textures(tex_dir: str):
    """Synthesize violet bioluminescent hood cap, parchment stem, fibrous scarf, and glowing cyan sickle blade textures."""
    s1 = 1024
    u = np.linspace(0.0, 1.0, s1, dtype=np.float32)
    v = np.linspace(1.0, 0.0, s1, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # 1. Assassin Hood Cap (u = around cap, v = 0 rim -> 1 swept tip)
    rib = 0.04 * np.sin(uu * 24.0 * np.pi + vv * 4.0) + 0.025 * np.cos(uu * 42.0 * np.pi)
    cap_t = np.clip(0.24 + 0.65 * vv + rib, 0.0, 1.0)
    cap_rgb = zml.build_palette_ramp(
        cap_t,
        [
            (0.00, "#24133D"),
            (0.35, "#3E2168"),
            (0.75, "#5A338F"),
            (1.00, "#7C50B6"),
        ],
    )
    # Bioluminescent glowing cyan spots scattered around upper hood dome & swept ridge
    spots = [
        (0.18, 0.36, 0.048),
        (0.32, 0.52, 0.055),
        (0.47, 0.40, 0.062),
        (0.56, 0.62, 0.052),
        (0.72, 0.44, 0.058),
        (0.86, 0.56, 0.048),
        (0.24, 0.68, 0.040),
        (0.41, 0.74, 0.044),
        (0.65, 0.76, 0.038),
        (0.80, 0.30, 0.042),
        (0.10, 0.54, 0.036),
        (0.92, 0.42, 0.035),
        (0.51, 0.25, 0.034),
        (0.63, 0.29, 0.028),
    ]
    spot_m = np.zeros_like(uu)
    spot_c = np.zeros_like(uu)
    for sx, sy, sr in spots:
        du = np.minimum(np.abs(uu - sx), 1.0 - np.abs(uu - sx))
        d = np.hypot(du * 1.15, (vv - sy) * 0.85)
        spot_m = np.maximum(spot_m, np.clip(1.0 - (d - sr * 0.45) / (sr * 0.50), 0.0, 1.0) ** 1.6)
        spot_c = np.maximum(spot_c, np.clip(1.0 - (d - sr * 0.18) / (sr * 0.32), 0.0, 1.0) ** 1.4)

    cyan_rim = np.array(zml.srgb_hex("#1EE6F5"), dtype=np.float32)
    cyan_core = np.array(zml.srgb_hex("#B3FFFF"), dtype=np.float32)
    cap_rgb = cap_rgb * (1.0 - spot_m[..., None]) + cyan_rim * spot_m[..., None]
    cap_rgb = cap_rgb * (1.0 - 0.75 * spot_c[..., None]) + cyan_core * (0.75 * spot_c[..., None])
    cap_em = cyan_rim * (0.85 * spot_m[..., None]) + cyan_core * (0.70 * spot_c[..., None])

    cap_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    cap_rgba[..., :3] = np.clip(cap_rgb, 0.0, 1.0)
    cap_path = os.path.join(tex_dir, "FungalAssassin_Cap_BaseColor.png")
    cap_img = zml.save_rgba_png("FungalAssassin_Cap_BaseColor", cap_rgba, cap_path, non_color=False)

    cap_em_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    cap_em_rgba[..., :3] = np.clip(cap_em, 0.0, 1.0)
    cap_em_path = os.path.join(tex_dir, "FungalAssassin_Cap_Emission.png")
    cap_em_img = zml.save_rgba_png("FungalAssassin_Cap_Emission", cap_em_rgba, cap_em_path, non_color=False)

    cap_h = 0.50 + 0.5 * rib + 0.04 * spot_m
    cap_norm_path = os.path.join(tex_dir, "FungalAssassin_Cap_Normal.png")
    cap_norm_img = zml.save_rgba_png("FungalAssassin_Cap_Normal", normal_from_height(cap_h, 4.0), cap_norm_path, non_color=True)

    # 2. Pale Parchment-Lavender Stem Texture (subtle fibrous fungal lines)
    fib = 0.045 * np.sin(uu * 34.0 * np.pi + 1.4 * np.sin(vv * 8.0 * np.pi)) + 0.02 * np.cos(uu * 80.0 * np.pi)
    stem_t = np.clip(0.55 + 0.30 * vv + fib, 0.0, 1.0)
    stem_rgb = zml.build_palette_ramp(
        stem_t,
        [
            (0.00, "#9E8D86"),
            (0.40, "#C7B8AC"),
            (0.78, "#E3D6CA"),
            (1.00, "#F5EBE0"),
        ],
    )
    stem_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    stem_rgba[..., :3] = stem_rgb
    stem_path = os.path.join(tex_dir, "FungalAssassin_Stem_BaseColor.png")
    stem_img = zml.save_rgba_png("FungalAssassin_Stem_BaseColor", stem_rgba, stem_path, non_color=False)

    stem_norm_path = os.path.join(tex_dir, "FungalAssassin_Stem_Normal.png")
    stem_norm_img = zml.save_rgba_png("FungalAssassin_Stem_Normal", normal_from_height(0.5 + fib, 3.6), stem_norm_path, non_color=True)

    # 3. Fibrous Dark-Violet Scarf & Root Textures (512x512)
    s5 = 512
    u5 = np.linspace(0.0, 1.0, s5, dtype=np.float32)
    v5 = np.linspace(1.0, 0.0, s5, dtype=np.float32)
    uu5, vv5 = np.meshgrid(u5, v5)
    weave = 0.07 * np.sin(uu5 * 48.0 * np.pi + vv5 * 14.0 * np.pi) + 0.04 * np.cos(vv5 * 60.0 * np.pi)
    scarf_t = np.clip(0.45 + 0.38 * vv5 + weave, 0.0, 1.0)
    scarf_rgb = zml.build_palette_ramp(
        scarf_t,
        [
            (0.00, "#241936"),
            (0.45, "#3E2C59"),
            (0.85, "#5A417D"),
            (1.00, "#715599"),
        ],
    )
    scarf_rgba = np.ones((s5, s5, 4), dtype=np.float32)
    scarf_rgba[..., :3] = scarf_rgb
    scarf_path = os.path.join(tex_dir, "FungalAssassin_Scarf_BaseColor.png")
    scarf_img = zml.save_rgba_png("FungalAssassin_Scarf_BaseColor", scarf_rgba, scarf_path, non_color=False)

    scarf_norm_path = os.path.join(tex_dir, "FungalAssassin_Scarf_Normal.png")
    scarf_norm_img = zml.save_rgba_png("FungalAssassin_Scarf_Normal", normal_from_height(0.5 + weave, 4.2), scarf_norm_path, non_color=True)

    # 4. Bioluminescent Spore-Sickle Energy Blade Texture (v=0 dull hilt -> v=1 glowing sharp cyan/white edge & tip)
    blade_t = np.clip(0.75 * vv5 + 0.30 * (1.0 - np.abs(uu5 - 0.5) * 1.4), 0.0, 1.0)
    blade_rgb = zml.build_palette_ramp(
        blade_t,
        [
            (0.00, "#2E4D66"),
            (0.30, "#1FB5C9"),
            (0.68, "#4BF9FF"),
            (1.00, "#DBFFFF"),
        ],
    )
    blade_em_rgb = blade_rgb * np.clip(vv5 * 1.15, 0.25, 1.0)[..., None]
    blade_rgba = np.ones((s5, s5, 4), dtype=np.float32)
    blade_rgba[..., :3] = blade_rgb
    blade_path = os.path.join(tex_dir, "FungalAssassin_Blade_BaseColor.png")
    blade_img = zml.save_rgba_png("FungalAssassin_Blade_BaseColor", blade_rgba, blade_path, non_color=False)

    blade_em_rgba = np.ones((s5, s5, 4), dtype=np.float32)
    blade_em_rgba[..., :3] = blade_em_rgb
    blade_em_path = os.path.join(tex_dir, "FungalAssassin_Blade_Emission.png")
    blade_em_img = zml.save_rgba_png("FungalAssassin_Blade_Emission", blade_em_rgba, blade_em_path, non_color=False)

    return {
        "cap": cap_img,
        "cap_em": cap_em_img,
        "cap_norm": cap_norm_img,
        "stem": stem_img,
        "stem_norm": stem_norm_img,
        "scarf": scarf_img,
        "scarf_norm": scarf_norm_img,
        "blade": blade_img,
        "blade_em": blade_em_img,
        "files": [
            os.path.basename(cap_path),
            os.path.basename(cap_em_path),
            os.path.basename(cap_norm_path),
            os.path.basename(stem_path),
            os.path.basename(stem_norm_path),
            os.path.basename(scarf_path),
            os.path.basename(scarf_norm_path),
            os.path.basename(blade_path),
            os.path.basename(blade_em_path),
        ],
    }


def make_sickle_blade_bm(side_x: float):
    """Build one sleek curved razor spore-sickle mantis blade extending from local wrist along -Y/+side."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    # Centerline points in blade local space (pivot at 0,0,0 wrist socket; builds curving crescent blade forward-downward)
    n_len = 14
    blade_rings = []
    for i in range(n_len):
        t = i / (n_len - 1)  # 0 at hilt -> 1 at razor tip
        # Crescent curve: sweeps outward then curves sharply inward-downward like concept art mantis blade
        cx = side_x * (0.045 * math.sin(t * math.pi * 0.85) - 0.075 * (t ** 2.1))
        cy = -0.40 * t
        cz = -0.12 * (t ** 1.35) + 0.035 * math.sin(t * math.pi)
        chord = 0.028 + 0.046 * math.sin(t * math.pi * 0.88)
        if t > 0.72:
            chord *= max(0.04, (1.0 - t) / 0.28)
        thick = 0.013 * (1.0 - 0.78 * t)

        # Diamond-edged cross section (4 verts around spine -> sharp outer edge!)
        edge_dir = Vector((side_x * 0.55, -0.35, -0.75)).normalized()
        side_n = Vector((side_x * 0.35, 0.20, 0.90)).normalized().cross(edge_dir).normalized()
        c = Vector((cx, cy, cz))
        pts_ring = [
            c - edge_dir * (chord * 0.28),
            c + side_n * thick,
            c + edge_dir * (chord * 0.82),
            c - side_n * thick,
        ]
        blade_rings.append([(bm.verts.new(p), uv_edge, t) for p, uv_edge in zip(pts_ring, [0.15, 0.5, 0.96, 0.5])])

    for i in range(n_len - 1):
        ra, rb = blade_rings[i], blade_rings[i + 1]
        for j in range(4):
            nj = (j + 1) % 4
            f = bm.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            for lp, pt in zip(f.loops, (ra[j], ra[nj], rb[nj], rb[j])):
                lp[uv].uv = (pt[2], pt[1])

    f0 = bm.faces.new(tuple(pt[0] for pt in reversed(blade_rings[0])))
    for lp in f0.loops:
        lp[uv].uv = (0.0, 0.2)
    f1 = bm.faces.new(tuple(pt[0] for pt in blade_rings[-1]))
    for lp in f1.loops:
        lp[uv].uv = (1.0, 0.98)

    return bm


def make_scary_hood_cap_and_gills(col, mats):
    """Build swept-back pointed midnight-violet ink-cap hood & electric-cyan underside gills (`Bone_Head` + `Bone_CapTip`)."""
    cap_mat = mats["cap"]
    gills_mat = mats["cyan_gills"]

    bm_cap = bmesh.new()
    uv_c = bm_cap.loops.layers.uv.new("UVMap")
    bm_gills = bmesh.new()
    uv_g = bm_gills.loops.layers.uv.new("UVMap")

    # Swept-back spine curve of cap from rim center (0, -0.04, 0.88) curling up and back to pointed tip (0, +0.44, 1.32)
    n_rings = 16
    n_seg = 30
    rings = []

    for ir in range(n_rings):
        tv = ir / (n_rings - 1)  # 0 at wide wavy rim -> 1 at swept-back curved point!
        # Spine offset backward (+Y) and upward (+Z) with a slight witch-hood curl at tip
        cy = -0.04 + 0.48 * (tv ** 1.45) - 0.04 * math.sin(tv * math.pi)
        cz = 0.87 + 0.48 * math.sin(tv * math.pi * 0.56) + 0.06 * (tv ** 2.5)
        r_x = 0.43 * (1.0 - tv) ** 0.72 + 0.012
        r_y = 0.40 * (1.0 - tv) ** 0.76 + 0.012
        if tv < 0.14:
            # Slightly flared bell rim
            flare = 1.0 + 0.08 * (1.0 - tv / 0.14)
            r_x *= flare
            r_y *= flare
        tilt = math.radians(-10.0 + 38.0 * (tv ** 1.25))  # Rim tilts slightly forward-down, tip sweeps backward!
        rot_tilt = Matrix.Rotation(tilt, 3, "X")

        row = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            # Subtle organic rim notches near bottom brim
            notch = 1.0 + (0.045 * math.sin(ang * 5.0 + 0.8) if tv < 0.25 else 0.0)
            drop_rim = -0.04 * max(0.0, 1.0 - tv * 4.0) * math.cos(ang * 3.0)
            # Keep front (-Y) edge slightly higher so glowing cyan eyes & shadowed head peek cleanly under the brim
            front_lift = 0.055 * max(0.0, -sa) * max(0.0, 1.0 - tv * 2.5)
            local = Vector((ca * r_x * notch, sa * r_y * notch, drop_rim + front_lift))
            pos = Vector((0.0, cy, cz)) + rot_tilt @ local
            row.append((bm_cap.verts.new(pos), j / n_seg, tv))
        rings.append(row)

    for ir in range(n_rings - 1):
        ra, rb = rings[ir], rings[ir + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm_cap.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1 = 1.0 if nj == 0 else ra[nj][1]
            for lp, uv_pt in zip(f.loops, [(ra[j][1], ra[j][2]), (u1, ra[j][2]), (u1, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[uv_c].uv = uv_pt

    # Cap sharp tip cone cleanly
    tip_pt = Vector((0.0, 0.49, 1.34))
    v_tip = bm_cap.verts.new(tip_pt)
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f = bm_cap.faces.new((rings[-1][j][0], rings[-1][nj][0], v_tip))
        for lp in f.loops:
            lp[uv_c].uv = (0.5, 0.98)

    # Thick rolled under-rim transitioning cleanly into glowing radial electric-cyan gills inside hood cavity
    rim_out = rings[0]
    rim_lip = []
    for j in range(n_seg):
        co = rim_out[j][0].co
        dir_in = Vector((-co.x * 0.08, -(co.y + 0.04) * 0.08, -0.025))
        rim_lip.append((bm_cap.verts.new(co + dir_in), rim_out[j][1], 0.04))
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f = bm_cap.faces.new((rim_out[j][0], rim_lip[j][0], rim_lip[nj][0], rim_out[nj][0]))
        for lp, pt in zip(f.loops, (rim_out[j], rim_lip[j], rim_lip[nj], rim_out[nj])):
            lp[uv_c].uv = (pt[1], pt[2])

    # Radiant cyan gills spanning from inner lip back up to closed apex inside hood!
    gill_rings = []
    n_gr = 7
    for ig in range(n_gr):
        tg = ig / (n_gr - 1)
        row = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            p_out = rim_lip[j][0].co
            p_in = Vector((ca * 0.02, -0.04 + sa * 0.02, 0.90))
            # Arched concavity inside mushroom bell!
            pos = p_out * (1.0 - tg) + p_in * tg + Vector((0.0, 0.0, 0.065 * math.sin(tg * math.pi)))
            # Fluted gill ridges radially
            ridge = 0.008 * math.cos(ang * 24.0) * math.sin(tg * math.pi)
            pos.z -= ridge
            row.append((bm_gills.verts.new(pos), j / n_seg, tg))
        gill_rings.append(row)
    for ig in range(n_gr - 1):
        ra, rb = gill_rings[ig], gill_rings[ig + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm_gills.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1 = 1.0 if nj == 0 else ra[nj][1]
            for lp, uv_pt in zip(f.loops, [(ra[j][1], ra[j][2]), (u1, ra[j][2]), (u1, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[uv_g].uv = uv_pt
    v_gill_c = bm_gills.verts.new(Vector((0.0, -0.04, 0.90)))
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f = bm_gills.faces.new((gill_rings[-1][j][0], gill_rings[-1][nj][0], v_gill_c))
        for lp in f.loops:
            lp[uv_g].uv = (0.5, 0.98)

    cap_obj = zml.finalize_bmesh_object("FA_HoodCap", bm_cap, col, cap_mat)
    gills_obj = zml.finalize_bmesh_object("FA_HoodGills", bm_gills, col, gills_mat)
    return cap_obj, gills_obj


def make_head_and_eyes(col, mats):
    """Build smooth shadowed obsidian head tucked under the glowing cyan gills + intense narrowed eyes."""
    bm_hd = bmesh.new()
    bmesh.ops.create_uvsphere(bm_hd, u_segments=22, v_segments=16, radius=1.0)
    uv_h = bm_hd.loops.layers.uv.new("UVMap")
    for v in bm_hd.verts:
        # Smooth stylized ovoid head (slightly wider jaw/cheek under cowl)
        v.co = Vector((v.co.x * 0.165, -0.055 + v.co.y * 0.155, 0.785 + v.co.z * 0.145))
    for f in bm_hd.faces:
        for lp in f.loops:
            lp[uv_h].uv = (0.5, 0.5)
    head_obj = zml.finalize_bmesh_object("FA_ShadowHead", bm_hd, col, mats["shadow_face"])

    bm_eyes = bmesh.new()
    for sx in (-1.0, 1.0):
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=14, v_segments=10, radius=1.0)
        uv_e = bm_e.loops.layers.uv.new("UVMap")
        rot_e = Euler((math.radians(8.0), math.radians(-sx * 24.0), math.radians(-sx * 26.0)), "XYZ").to_matrix()
        ec = Vector((sx * 0.064, -0.184, 0.785))
        for v in bm_e.verts:
            # Fierce tapered almond crescent eye seated flush into dark head contour
            tap = 1.0 - 0.42 * max(0.0, -sx * v.co.x)
            local = Vector((v.co.x * 0.056, v.co.y * 0.022, v.co.z * 0.034 * tap))
            v.co = ec + rot_e @ local
        for f in bm_e.faces:
            for lp in f.loops:
                lp[uv_e].uv = (0.5, 0.5)
        zml.merge_bmesh(bm_eyes, bm_e)
    eyes_obj = zml.finalize_bmesh_object("FA_Eyes", bm_eyes, col, mats["eye_glow"])

    return head_obj, eyes_obj


def make_torso_scarf_sash(col, mats):
    """Build lean cream-parchment stem torso, wrapped violet neck scarf + flowing tattered ribbons, and tied waist sash."""
    # 1. Lean Agile Stem Torso (Z = 0.38 .. 0.72, low crouched pelvis up to scarfed shoulders)
    bm_torso = bmesh.new()
    uv_t = bm_torso.loops.layers.uv.new("UVMap")
    n_seg = 22
    n_rings = 14
    prof = [
        (0.38, 0.135, 0.105, 0.02),
        (0.46, 0.128, 0.100, 0.005),
        (0.55, 0.120, 0.095, -0.015),
        (0.64, 0.132, 0.102, -0.030),
        (0.71, 0.115, 0.095, -0.040),
    ]
    rings = []
    for i in range(n_rings):
        fi = (i / (n_rings - 1)) * (len(prof) - 1)
        k = min(len(prof) - 2, int(fi))
        fr = fi - k
        a, b = prof[k], prof[k + 1]
        z, rx, ry, y_off = (a[m] * (1.0 - fr) + b[m] * fr for m in range(4))
        row = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            v = bm_torso.verts.new(Vector((ca * rx, y_off + sa * ry, z)))
            row.append((v, j / n_seg, i / (n_rings - 1)))
        rings.append(row)
    for i in range(n_rings - 1):
        ra, rb = rings[i], rings[i + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm_torso.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1 = 1.0 if nj == 0 else ra[nj][1]
            for lp, uv_pt in zip(f.loops, [(ra[j][1], ra[j][2]), (u1, ra[j][2]), (u1, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[uv_t].uv = uv_pt
    for row, flip, cz in [(rings[0], True, 0.38), (rings[-1], False, 0.71)]:
        cv = bm_torso.verts.new(Vector((0.0, -0.02, cz)))
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            tri = (cv, row[nj][0], row[j][0]) if flip else (cv, row[j][0], row[nj][0])
            f = bm_torso.faces.new(tri)
            for lp in f.loops:
                lp[uv_t].uv = (0.5, 0.5)
    torso_obj = zml.finalize_bmesh_object("FA_StemTorso", bm_torso, col, mats["stem"])

    # 2. Wrapped Dark-Violet Mycelium Neck Scarf Collar + Waist Sash + 2 Flowing Tattered Tails (for skinning!)
    bm_collar = bmesh.new()
    # Thick layered collar wrap hugging neck base around Z = 0.66..0.72
    for z_ring, r_x, r_y, tube_r in [(0.665, 0.148, 0.125, 0.036), (0.700, 0.142, 0.122, 0.038)]:
        pts = []
        n_w = 18
        for k in range(n_w + 1):
            a = (2.0 * math.pi * k) / n_w
            pts.append(Vector((math.cos(a) * r_x, -0.042 + math.sin(a) * r_y, z_ring - 0.015 * max(0.0, -math.sin(a)))))
        bm_w = zml.build_tube_along_points(pts, [tube_r] * len(pts), n_seg=8, cap_ends=False, scale_xy=(0.85, 1.15))
        zml.merge_bmesh(bm_collar, bm_w)

    # Tied Waist Sash around pelvis Z = 0.45 + small trailing sash tails on +X/+Y
    sash_pts = []
    for k in range(19):
        a = (2.0 * math.pi * k) / 18
        sash_pts.append(Vector((math.cos(a) * 0.142, -0.005 + math.sin(a) * 0.114, 0.455 + 0.012 * math.sin(a * 2.0))))
    bm_sh = zml.build_tube_along_points(sash_pts, [0.025] * len(sash_pts), n_seg=8, cap_ends=False, scale_xy=(0.8, 1.35))
    zml.merge_bmesh(bm_collar, bm_sh)
    # Waist sash knot tails curving out right/back
    for idx_t, (dx, dy, dz) in enumerate([(0.24, 0.14, 0.41), (0.28, 0.10, 0.35)]):
        t_pts = [
            Vector((0.12, 0.05, 0.445)),
            Vector((0.18 + idx_t * 0.02, 0.09, 0.43 - idx_t * 0.02)),
            Vector((dx, dy, dz)),
        ]
        bm_wt = zml.build_tube_along_points(t_pts, [0.024, 0.018, 0.005], n_seg=6, cap_ends=True, scale_xy=(1.5, 0.4))
        zml.merge_bmesh(bm_collar, bm_wt)
    collar_obj = zml.finalize_bmesh_object("FA_ScarfAndSash", bm_collar, col, mats["scarf"])

    # 3. Flowing Tattered Neck Scarf Tails with organic S-curve ripple & tapered frayed ribbons!
    bm_tails = bmesh.new()
    tail_specs = [
        # Upper fluttering wave ribbon
        (
            [
                Vector((0.06, 0.08, 0.68)),
                Vector((0.15, 0.22, 0.72)),
                Vector((0.26, 0.36, 0.78)),
                Vector((0.37, 0.50, 0.75)),
                Vector((0.46, 0.61, 0.71)),
                Vector((0.54, 0.69, 0.73)),
            ],
            [0.036, 0.056, 0.064, 0.050, 0.028, 0.006],
        ),
        # Lower trailing ribbon curling oppositely
        (
            [
                Vector((0.08, 0.08, 0.64)),
                Vector((0.17, 0.20, 0.62)),
                Vector((0.27, 0.34, 0.63)),
                Vector((0.36, 0.46, 0.58)),
                Vector((0.43, 0.55, 0.53)),
                Vector((0.49, 0.62, 0.55)),
            ],
            [0.032, 0.048, 0.052, 0.042, 0.024, 0.005],
        ),
    ]
    for pts, r_list in tail_specs:
        bm_tb = zml.build_tube_along_points(pts, r_list, n_seg=8, cap_ends=True, scale_xy=(1.65, 0.30))
        zml.merge_bmesh(bm_tails, bm_tb)
    tails_obj = zml.finalize_bmesh_object("FA_ScarfTails", bm_tails, col, mats["scarf"])

    return torso_obj, collar_obj, tails_obj


def make_vine_arms_and_blades(col, mats):
    """Build ONE continuous seamless arm + spiral vine tendrils per side terminating in curved glowing cyan sickle blades."""
    arm_objs = {}
    for side_name, sx in [("R", -1.0), ("L", 1.0)]:
        sh = Vector((sx * 0.125, -0.025, 0.650))
        el = Vector((sx * 0.295, -0.010, 0.575))
        wr = Vector((sx * 0.435, -0.075, 0.525))

        # 1. One continuous sculpted arm mesh from shoulder -> elbow -> wrist (skinned cleanly to Arm + Forearm!)
        arm_pts = [
            sh,
            sh.lerp(el, 0.35) + Vector((0.0, 0.008, 0.014)),
            sh.lerp(el, 0.70) + Vector((0.0, 0.006, 0.008)),
            el,
            el.lerp(wr, 0.35),
            el.lerp(wr, 0.70),
            wr,
        ]
        arm_radii = [0.050, 0.044, 0.039, 0.037, 0.032, 0.027, 0.024]
        bm_arm = zml.build_tube_along_points(arm_pts, arm_radii, n_seg=12, cap_ends=True)
        arm_mesh_obj = zml.finalize_bmesh_object(f"FA_ArmMesh_{side_name}", bm_arm, col, mats["stem"])

        # 2. Two braided spiral violet vines wrapping smoothly from mid-bicep down to wrist socket
        bm_vines = bmesh.new()
        arm_start = sh.lerp(el, 0.35)
        for phase_off in (0.0, math.pi):
            v_pts = []
            for k in range(15):
                tk = k / 14.0
                if tk < 0.45:
                    t_sub = tk / 0.45
                    base_p = arm_start.lerp(el, t_sub)
                    rad = 0.045 - 0.006 * t_sub
                    seg_dir = (el - arm_start).normalized()
                else:
                    t_sub = (tk - 0.45) / 0.55
                    base_p = el.lerp(wr, t_sub)
                    rad = 0.039 - 0.013 * t_sub
                    seg_dir = (wr - el).normalized()
                up_v = Vector((0.0, 0.0, 1.0))
                side_v = seg_dir.cross(up_v).normalized()
                up_v2 = side_v.cross(seg_dir).normalized()
                ang = phase_off + tk * 3.6 * math.pi
                v_pts.append(base_p + (side_v * math.cos(ang) + up_v2 * math.sin(ang)) * rad)
            bm_vn = zml.build_tube_along_points(v_pts, [0.013 * (1.0 - 0.38 * (k / 14.0)) for k in range(15)], n_seg=6, cap_ends=True)
            zml.merge_bmesh(bm_vines, bm_vn)
        vine_obj = zml.finalize_bmesh_object(f"FA_ArmVines_{side_name}", bm_vines, col, mats["scarf"])

        # 3. Spore-Sickle Blade built at wrist pivot `wr`
        bm_bl = make_sickle_blade_bm(sx)
        bmesh.ops.transform(bm_bl, matrix=Matrix.Translation(wr), verts=bm_bl.verts)
        bl_obj = zml.finalize_bmesh_object(f"FA_SickleBlade_{side_name}", bm_bl, col, mats["blade"])

        arm_objs[side_name] = {
            "arm_mesh": arm_mesh_obj,
            "vines": vine_obj,
            "blade": bl_obj,
            "sh": sh,
            "el": el,
            "wr": wr,
        }
    return arm_objs


def make_root_legs_and_feet(col, mats):
    """Build ONE continuous seamless stem leg per side + splayed gnarled woody root-tendril feet grounded at Z=0.000."""
    leg_objs = {}
    for side_name, sx, hip_x, knee_pos, ankle_pos in [
        ("R", -1.0, -0.105, Vector((-0.245, -0.055, 0.270)), Vector((-0.265, 0.035, 0.095))),
        ("L", 1.0, 0.105, Vector((0.245, -0.085, 0.270)), Vector((0.265, -0.025, 0.095))),
    ]:
        hip = Vector((hip_x, 0.005, 0.425))
        leg_pts = [
            hip,
            hip.lerp(knee_pos, 0.35) + Vector((sx * 0.018, -0.018, 0.022)),
            hip.lerp(knee_pos, 0.72) + Vector((sx * 0.014, -0.014, 0.012)),
            knee_pos,
            knee_pos.lerp(ankle_pos, 0.35) + Vector((0.0, 0.012, 0.0)),
            knee_pos.lerp(ankle_pos, 0.72) + Vector((0.0, 0.010, 0.0)),
            ankle_pos,
        ]
        leg_radii = [0.082, 0.072, 0.062, 0.058, 0.052, 0.049, 0.054]
        bm_leg = zml.build_tube_along_points(leg_pts, leg_radii, n_seg=14, cap_ends=True)
        leg_mesh_obj = zml.finalize_bmesh_object(f"FA_LegMesh_{side_name}", bm_leg, col, mats["stem"])

        # Gnarled woody root-tendril toes gripping flat down at Z = 0.000
        bm_ft = bmesh.new()
        ankle_base = Vector((ankle_pos.x, ankle_pos.y, 0.095))
        toe_dirs_deg = [-128, -90, -52, 8, 138]
        for idx, tdeg in enumerate(toe_dirs_deg):
            ang = math.radians(tdeg) if sx > 0 else math.radians(180.0 - tdeg)
            ca, sa = math.cos(ang), math.sin(ang)
            t_len = 0.165 if idx in (0, 1, 2) else 0.125
            wig = 0.022 if idx % 2 == 0 else -0.020
            px, py = -sa, ca
            pts = [
                ankle_base,
                Vector((ankle_base.x + ca * t_len * 0.42 + px * wig, ankle_base.y + sa * t_len * 0.42 + py * wig, 0.044)),
                Vector((ankle_base.x + ca * t_len * 0.78 - px * wig * 0.5, ankle_base.y + sa * t_len * 0.78 - py * wig * 0.5, 0.018)),
                Vector((ankle_base.x + ca * t_len, ankle_base.y + sa * t_len, 0.008)),
            ]
            bm_toe = zml.build_tube_along_points(pts, [0.034, 0.024, 0.015, 0.008], n_seg=7, cap_ends=True)
            zml.merge_bmesh(bm_ft, bm_toe)
        min_fz = min(v.co.z for v in bm_ft.verts)
        for v in bm_ft.verts:
            if abs(v.co.z - min_fz) < 0.015:
                v.co.z = max(0.0, v.co.z - min_fz)
            else:
                v.co.z -= min_fz
        ft_obj = zml.finalize_bmesh_object(f"FA_RootFoot_{side_name}", bm_ft, col, mats["roots"])

        leg_objs[side_name] = {
            "leg_mesh": leg_mesh_obj,
            "foot": ft_obj,
            "hip": hip,
            "knee": knee_pos,
            "ankle": ankle_pos,
        }
    return leg_objs


def build_assassin_rig(col, head_obj, eyes_obj, cap_obj, gills_obj, torso_obj, collar_obj, tails_obj, arm_objs, leg_objs):
    """Build articulated ninja-fungus armature with smooth weight-painted Hood Tip & Scarf Tails."""
    arm_data = bpy.data.armatures.new("FungalAssassin_Armature")
    arm_obj = bpy.data.objects.new("FungalAssassin_Armature", arm_data)
    col.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    def add_bone(name, head, tail, parent=None):
        b = arm_data.edit_bones.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = arm_data.edit_bones[parent]
            b.use_connect = False
        return b

    add_bone("Bone_Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.22))
    add_bone("Bone_Pelvis", (0.0, 0.0, 0.42), (0.0, 0.0, 0.56), "Bone_Root")
    add_bone("Bone_Spine", (0.0, -0.01, 0.46), (0.0, -0.04, 0.72), "Bone_Pelvis")
    add_bone("Bone_Head", (0.0, -0.045, 0.72), (0.0, -0.045, 0.96), "Bone_Spine")
    add_bone("Bone_CapTip", (0.0, 0.14, 1.10), (0.0, 0.48, 1.34), "Bone_Head")
    add_bone("Bone_Scarf1", (0.06, 0.08, 0.66), (0.24, 0.30, 0.68), "Bone_Spine")
    add_bone("Bone_Scarf2", (0.24, 0.30, 0.68), (0.50, 0.60, 0.64), "Bone_Scarf1")

    for side in ("L", "R"):
        a = arm_objs[side]
        add_bone(f"Bone_Arm_{side}", a["sh"], a["el"], "Bone_Spine")
        add_bone(f"Bone_Forearm_{side}", a["el"], a["wr"], f"Bone_Arm_{side}")
        add_bone(f"Bone_Blade_{side}", a["wr"], a["wr"] + Vector((0.0, -0.24, -0.06)), f"Bone_Forearm_{side}")

        lg = leg_objs[side]
        add_bone(f"Bone_Thigh_{side}", lg["hip"], lg["knee"], "Bone_Pelvis")
        add_bone(f"Bone_Shin_{side}", lg["knee"], lg["ankle"], f"Bone_Thigh_{side}")
        add_bone(f"Bone_Foot_{side}", lg["ankle"], Vector((lg["ankle"].x, lg["ankle"].y - 0.10, 0.01)), f"Bone_Shin_{side}")

    bpy.ops.object.mode_set(mode="OBJECT")

    # Rigid bone-parent assignments
    assignments = [
        (torso_obj, "Bone_Spine"),
        (collar_obj, "Bone_Spine"),
        (head_obj, "Bone_Head"),
        (eyes_obj, "Bone_Head"),
        (gills_obj, "Bone_Head"),
    ]
    for side in ("L", "R"):
        a = arm_objs[side]
        assignments.append((a["blade"], f"Bone_Blade_{side}"))
        lg = leg_objs[side]
        assignments.append((lg["foot"], f"Bone_Foot_{side}"))

    orig_centers = {o.name: zml.world_bbox_center(o) for o, _ in assignments}
    for obj, bone_name in assignments:
        bone_mat = arm_obj.matrix_world @ arm_obj.data.bones[bone_name].matrix_local
        world_m = obj.matrix_world.copy()
        obj.parent = arm_obj
        obj.parent_type = "BONE"
        obj.parent_bone = bone_name
        obj.matrix_parent_inverse = (bone_mat @ Matrix.Translation((0.0, arm_obj.data.bones[bone_name].length, 0.0))).inverted()
        obj.matrix_world = world_m

    # Smooth vertex-group skinning for continuous Arm meshes & spiral vines (`Bone_Arm` -> `Bone_Forearm`)
    for side in ("L", "R"):
        a = arm_objs[side]
        elbow_x = a["el"].x
        sx_s = 1.0 if side == "L" else -1.0
        for mesh_obj in (a["arm_mesh"], a["vines"]):
            mesh_obj.parent = arm_obj
            mesh_obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()
            vg_u = mesh_obj.vertex_groups.new(name=f"Bone_Arm_{side}")
            vg_f = mesh_obj.vertex_groups.new(name=f"Bone_Forearm_{side}")
            for idx, v in enumerate(mesh_obj.data.vertices):
                wp = mesh_obj.matrix_world @ v.co
                # Smooth blend across elbow zone (~ +/- 0.045m along limb outward axis)
                t_elb = max(0.0, min(1.0, ((wp.x * sx_s - abs(elbow_x)) + 0.045) / 0.090))
                t_elb = t_elb * t_elb * (3.0 - 2.0 * t_elb)
                vg_u.add([idx], 1.0 - t_elb, "REPLACE")
                if t_elb > 0.001:
                    vg_f.add([idx], t_elb, "REPLACE")
            mod_a = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
            mod_a.object = arm_obj
            mod_a.use_vertex_groups = True

        lg = leg_objs[side]
        knee_z = lg["knee"].z
        l_obj = lg["leg_mesh"]
        l_obj.parent = arm_obj
        l_obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()
        vg_th = l_obj.vertex_groups.new(name=f"Bone_Thigh_{side}")
        vg_sh = l_obj.vertex_groups.new(name=f"Bone_Shin_{side}")
        for idx, v in enumerate(l_obj.data.vertices):
            wp = l_obj.matrix_world @ v.co
            # Upper z > knee_z -> Thigh, lower z < knee_z -> Shin with 0.08m smooth blend
            t_knee = max(0.0, min(1.0, ((knee_z + 0.04) - wp.z) / 0.08))
            t_knee = t_knee * t_knee * (3.0 - 2.0 * t_knee)
            vg_th.add([idx], 1.0 - t_knee, "REPLACE")
            if t_knee > 0.001:
                vg_sh.add([idx], t_knee, "REPLACE")
        mod_l = l_obj.modifiers.new(name="Armature", type="ARMATURE")
        mod_l.object = arm_obj
        mod_l.use_vertex_groups = True

    # Smooth vertex-group skinning for flexible Hood Cap (`Bone_Head` + `Bone_CapTip`)
    cap_obj.parent = arm_obj
    cap_obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()
    vg_hd = cap_obj.vertex_groups.new(name="Bone_Head")
    vg_tip = cap_obj.vertex_groups.new(name="Bone_CapTip")
    for idx, v in enumerate(cap_obj.data.vertices):
        wp = cap_obj.matrix_world @ v.co
        # Smooth bend along swept-back tip (y > 0.04, z > 1.05)
        tip_t = max(0.0, min(1.0, (wp.y - 0.02) / 0.36 * 0.65 + (wp.z - 1.04) / 0.30 * 0.55))
        tip_t = tip_t * tip_t * (3.0 - 2.0 * tip_t)
        vg_hd.add([idx], max(0.0, 1.0 - tip_t), "REPLACE")
        if tip_t > 0.001:
            vg_tip.add([idx], tip_t, "REPLACE")
    mod_c = cap_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod_c.object = arm_obj
    mod_c.use_vertex_groups = True

    # Smooth vertex-group skinning for Flowing Scarf Tails (`Bone_Spine` -> `Bone_Scarf1` -> `Bone_Scarf2`)
    tails_obj.parent = arm_obj
    tails_obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()
    vg_sp = tails_obj.vertex_groups.new(name="Bone_Spine")
    vg_s1 = tails_obj.vertex_groups.new(name="Bone_Scarf1")
    vg_s2 = tails_obj.vertex_groups.new(name="Bone_Scarf2")
    for idx, v in enumerate(tails_obj.data.vertices):
        wp = tails_obj.matrix_world @ v.co
        t_dist = max(0.0, min(1.0, (wp.y - 0.08) / 0.52))
        if t_dist < 0.35:
            w1 = t_dist / 0.35
            vg_sp.add([idx], 1.0 - w1, "REPLACE")
            vg_s1.add([idx], w1, "REPLACE")
        else:
            w2 = (t_dist - 0.35) / 0.65
            vg_s1.add([idx], 1.0 - w2, "REPLACE")
            vg_s2.add([idx], w2, "REPLACE")
    mod_t = tails_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod_t.object = arm_obj
    mod_t.use_vertex_groups = True

    bpy.context.view_layer.update()
    for obj, _ in assignments:
        drift = (zml.world_bbox_center(obj) - orig_centers[obj.name]).length
        if drift >= 0.001:
            raise RuntimeError(f"Bone parenting drift on {obj.name}: {drift:.6f}m")

    return arm_obj


def author_assassin_animations(arm_obj):
    arm_obj.animation_data_create()
    bone_rest_mats = {b.name: b.matrix_local.to_3x3() for b in arm_obj.data.bones}

    def set_world_rot(bname, axis_world, angle_deg):
        pb = arm_obj.pose.bones[bname]
        pb.rotation_mode = "XYZ"
        if abs(angle_deg) < 1e-5:
            pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
            return
        q_w = Quaternion(Vector(axis_world).normalized(), math.radians(angle_deg))
        r_m = bone_rest_mats[bname]
        pb.rotation_euler = (r_m.inverted() @ q_w.to_matrix() @ r_m).to_euler("XYZ")

    def set_world_loc(bname, delta):
        pb = arm_obj.pose.bones[bname]
        pb.location = bone_rest_mats[bname].inverted() @ Vector(delta)

    # 1. Idle (1..37 loop): low tense springy ninja crouch + scarf flutter + slight blade poise
    idle_act = bpy.data.actions.new("Idle")
    arm_obj.animation_data.action = idle_act
    for f in (1, 10, 19, 28, 37):
        ph = 2.0 * math.pi * ((f - 1) / 36.0)
        s = math.sin(ph)
        c = math.cos(ph)
        zml.reset_pose_bones(arm_obj)
        set_world_loc("Bone_Pelvis", (0.0, 0.0, -0.025 * (1.0 - c) * 0.5))
        set_world_rot("Bone_Spine", (1.0, 0.0, 0.0), 10.0 + 3.0 * s)
        set_world_rot("Bone_Head", (1.0, 0.0, 0.0), -6.0 - 2.0 * s)
        set_world_rot("Bone_CapTip", (1.0, 0.0, 0.0), 4.0 * c)
        set_world_rot("Bone_Scarf1", (0.0, 0.0, 1.0), 8.0 * s)
        set_world_rot("Bone_Scarf2", (0.0, 1.0, 0.0), 12.0 * c)
        set_world_rot("Bone_Arm_L", (1.0, 0.0, 0.0), 4.0 * s)
        set_world_rot("Bone_Arm_R", (1.0, 0.0, 0.0), -4.0 * s)
        zml.key_all_bones(arm_obj, f)
    zml.smooth_action_fcurves(idle_act)
    t_idle = arm_obj.animation_data.nla_tracks.new()
    t_idle.name = "Idle"
    t_idle.strips.new("Idle", 1, idle_act).name = "Idle"

    # 2. RunSprint (1..25 loop): aggressive forward ninja-dash crouch, swept-back blades, fast pumping legs
    run_act = bpy.data.actions.new("RunSprint")
    arm_obj.animation_data.action = run_act
    for f in [1, 4, 7, 10, 13, 16, 19, 22, 25]:
        ph = 2.0 * math.pi * ((f - 1) / 24.0)
        s = math.sin(ph)
        zml.reset_pose_bones(arm_obj)
        set_world_loc("Bone_Pelvis", (0.0, 0.0, -0.045 * abs(math.cos(ph))))
        set_world_rot("Bone_Spine", (1.0, 0.0, 0.0), 26.0)
        set_world_rot("Bone_Spine", (0.0, 0.0, 1.0), -8.0 * s)
        set_world_rot("Bone_Head", (1.0, 0.0, 0.0), -18.0)
        set_world_rot("Bone_CapTip", (1.0, 0.0, 0.0), 12.0 * math.cos(ph))
        set_world_rot("Bone_Scarf1", (0.0, 0.0, 1.0), 14.0 * s)
        set_world_rot("Bone_Scarf2", (1.0, 0.0, 0.0), -14.0 + 16.0 * math.cos(ph))
        set_world_rot("Bone_Arm_L", (0.0, 0.0, 1.0), -28.0 - 10.0 * s)
        set_world_rot("Bone_Arm_R", (0.0, 0.0, 1.0), 28.0 - 10.0 * s)
        set_world_rot("Bone_Thigh_L", (1.0, 0.0, 0.0), 34.0 * s)
        set_world_rot("Bone_Thigh_R", (1.0, 0.0, 0.0), -34.0 * s)
        set_world_rot("Bone_Shin_L", (1.0, 0.0, 0.0), -24.0 * max(0.0, -s))
        set_world_rot("Bone_Shin_R", (1.0, 0.0, 0.0), -24.0 * max(0.0, s))
        zml.key_all_bones(arm_obj, f)
    zml.smooth_action_fcurves(run_act)
    t_run = arm_obj.animation_data.nla_tracks.new()
    t_run.name = "RunSprint"
    t_run.strips.new("RunSprint", 1, run_act).name = "RunSprint"

    # 3. AttackSlashCombo (1..37): Right cross-slash -> Left cross-slash -> Dual X-Rend lunge!
    slash_act = bpy.data.actions.new("AttackSlashCombo")
    arm_obj.animation_data.action = slash_act
    for f in (1, 37):
        zml.reset_pose_bones(arm_obj)
        zml.key_all_bones(arm_obj, f)

    # Frame 6: Whip Right sickle forward across target
    zml.reset_pose_bones(arm_obj)
    set_world_loc("Bone_Pelvis", (0.0, -0.06, -0.05))
    set_world_rot("Bone_Spine", (0.0, 0.0, 1.0), 32.0)
    set_world_rot("Bone_Arm_R", (0.0, 0.0, 1.0), 62.0)
    set_world_rot("Bone_Forearm_R", (1.0, 0.0, 0.0), 22.0)
    set_world_rot("Bone_Blade_R", (1.0, 0.0, 0.0), 18.0)
    set_world_rot("Bone_Scarf2", (0.0, 0.0, 1.0), -22.0)
    zml.key_all_bones(arm_obj, 6)

    # Frame 14: Whip Left sickle across target
    zml.reset_pose_bones(arm_obj)
    set_world_loc("Bone_Pelvis", (0.0, -0.08, -0.06))
    set_world_rot("Bone_Spine", (0.0, 0.0, 1.0), -34.0)
    set_world_rot("Bone_Arm_L", (0.0, 0.0, 1.0), -64.0)
    set_world_rot("Bone_Forearm_L", (1.0, 0.0, 0.0), 24.0)
    set_world_rot("Bone_Blade_L", (1.0, 0.0, 0.0), 18.0)
    set_world_rot("Bone_Scarf2", (0.0, 0.0, 1.0), 22.0)
    zml.key_all_bones(arm_obj, 14)

    # Frame 20: Wind-back coil before dual X-rend
    zml.reset_pose_bones(arm_obj)
    set_world_loc("Bone_Pelvis", (0.0, 0.04, -0.09))
    set_world_rot("Bone_Spine", (1.0, 0.0, 0.0), -14.0)
    set_world_rot("Bone_Arm_L", (0.0, 0.0, 1.0), -46.0)
    set_world_rot("Bone_Arm_R", (0.0, 0.0, 1.0), 46.0)
    zml.key_all_bones(arm_obj, 20)

    # Frame 26: Explosive Dual X-Rend Lunge!
    zml.reset_pose_bones(arm_obj)
    set_world_loc("Bone_Pelvis", (0.0, -0.14, -0.04))
    set_world_rot("Bone_Spine", (1.0, 0.0, 0.0), 28.0)
    set_world_rot("Bone_Arm_L", (0.0, 0.0, 1.0), -58.0)
    set_world_rot("Bone_Arm_R", (0.0, 0.0, 1.0), 58.0)
    set_world_rot("Bone_Forearm_L", (1.0, 0.0, 0.0), 28.0)
    set_world_rot("Bone_Forearm_R", (1.0, 0.0, 0.0), 28.0)
    set_world_rot("Bone_Scarf1", (1.0, 0.0, 0.0), -18.0)
    set_world_rot("Bone_CapTip", (1.0, 0.0, 0.0), 14.0)
    zml.key_all_bones(arm_obj, 26)
    zml.smooth_action_fcurves(slash_act)
    t_slash = arm_obj.animation_data.nla_tracks.new()
    t_slash.name = "AttackSlashCombo"
    t_slash.strips.new("AttackSlashCombo", 1, slash_act).name = "AttackSlashCombo"

    # 4. ShadowBurrowAmbush (1..41): Sink low underground leaving only shark-fin cap peeking -> explode up into ambush X-rend!
    ambush_act = bpy.data.actions.new("ShadowBurrowAmbush")
    arm_obj.animation_data.action = ambush_act
    for f in (1, 41):
        zml.reset_pose_bones(arm_obj)
        zml.key_all_bones(arm_obj, f)

    # Frame 8..22: Burrowed underground! Only pointed cap ridge slices at ground level
    for fb in (9, 21):
        zml.reset_pose_bones(arm_obj)
        set_world_loc("Bone_Root", (0.0, 0.0, -0.82))
        set_world_rot("Bone_Head", (1.0, 0.0, 0.0), 26.0)
        set_world_rot("Bone_CapTip", (1.0, 0.0, 0.0), 18.0)
        zml.key_all_bones(arm_obj, fb)

    # Frame 28: Erupt upward out of earth with blades wide!
    zml.reset_pose_bones(arm_obj)
    set_world_loc("Bone_Root", (0.0, 0.0, 0.14))
    set_world_rot("Bone_Spine", (1.0, 0.0, 0.0), -10.0)
    set_world_rot("Bone_Arm_L", (1.0, 0.0, 0.0), -42.0)
    set_world_rot("Bone_Arm_R", (1.0, 0.0, 0.0), -42.0)
    set_world_rot("Bone_Arm_L", (0.0, 0.0, 1.0), -45.0)
    set_world_rot("Bone_Arm_R", (0.0, 0.0, 1.0), 45.0)
    set_world_rot("Bone_Scarf1", (1.0, 0.0, 0.0), 18.0)
    zml.key_all_bones(arm_obj, 28)
    zml.smooth_action_fcurves(ambush_act)
    t_ambush = arm_obj.animation_data.nla_tracks.new()
    t_ambush.name = "ShadowBurrowAmbush"
    t_ambush.strips.new("ShadowBurrowAmbush", 1, ambush_act).name = "ShadowBurrowAmbush"

    return [t_idle, t_run, t_slash, t_ambush]


def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    fa_col = bpy.data.collections.new("FungalAssassin")
    studio_col = bpy.data.collections.new("Studio")
    scene.collection.children.link(fa_col)
    scene.collection.children.link(studio_col)

    tex = generate_assassin_textures(TEXTURE_DIR)
    for fname in tex["files"]:
        shutil.copy2(os.path.join(TEXTURE_DIR, fname), os.path.join(UNITY_TEX_DIR, fname))

    cap_mat = zml.create_image_material(
        "FA_Cap_Mat",
        tex["cap"],
        roughness=0.58,
        specular=0.22,
        coat_weight=0.04,
        normal_img=tex["cap_norm"],
        normal_strength=0.68,
        repeat_wrap=True,
    )
    attach_emission_texture(cap_mat, tex["cap_em"], strength=2.7, repeat_wrap=True)

    stem_mat = zml.create_image_material(
        "FA_Stem_Mat",
        tex["stem"],
        roughness=0.60,
        specular=0.26,
        normal_img=tex["stem_norm"],
        normal_strength=0.55,
        repeat_wrap=True,
    )

    scarf_mat = zml.create_image_material(
        "FA_Scarf_Mat",
        tex["scarf"],
        roughness=0.72,
        specular=0.18,
        sheen_weight=0.35,
        normal_img=tex["scarf_norm"],
        normal_strength=0.75,
        repeat_wrap=True,
    )

    blade_mat = zml.create_image_material(
        "FA_Blade_Mat",
        tex["blade"],
        roughness=0.14,
        specular=0.80,
        coat_weight=0.80,
    )
    attach_emission_texture(blade_mat, tex["blade_em"], strength=3.4)

    mats = {
        "cap": cap_mat,
        "stem": stem_mat,
        "scarf": scarf_mat,
        "blade": blade_mat,
        "cyan_gills": zml.create_solid_material("FA_CyanGills_Mat", "#2CF7FF", roughness=0.25, specular=0.65, emission_hex="#18E5FF", emission_strength=2.6),
        "eye_glow": zml.create_solid_material("FA_EyeGlow_Mat", "#B8FFFF", roughness=0.10, specular=0.85, emission_hex="#40F8FF", emission_strength=4.2),
        "shadow_face": zml.create_solid_material("FA_ShadowFace_Mat", "#141022", roughness=0.75, specular=0.18),
        "roots": zml.create_solid_material("FA_Roots_Mat", "#6B4F3B", roughness=0.78, specular=0.16),
    }

    cap_obj, gills_obj = make_scary_hood_cap_and_gills(fa_col, mats)
    head_obj, eyes_obj = make_head_and_eyes(fa_col, mats)
    torso_obj, collar_obj, tails_obj = make_torso_scarf_sash(fa_col, mats)
    arm_objs = make_vine_arms_and_blades(fa_col, mats)
    leg_objs = make_root_legs_and_feet(fa_col, mats)

    arm_obj = build_assassin_rig(fa_col, head_obj, eyes_obj, cap_obj, gills_obj, torso_obj, collar_obj, tails_obj, arm_objs, leg_objs)
    tracks = author_assassin_animations(arm_obj)
    t_idle, t_run, t_slash, t_ambush = tracks

    for t in tracks:
        t.mute = True
    t_idle.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    av, ap, at, amin, amax = zml.collection_mesh_stats(fa_col)
    print(f"FUNGAL_ASSASSIN_STATS: verts={av} polys={ap} tris={at} width={amax.x-amin.x:.3f}m depth={amax.y-amin.y:.3f}m min_z={amin.z:.4f}m max_z={amax.z:.3f}m")

    cam_obj, _ = zml.setup_preview_studio(studio_col)
    look_tgt = Vector((0.0, 0.0, 0.68))

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"SAVED_BLEND: {BLEND_PATH}")

    # Export FBX with all 4 NLA tracks enabled
    arm_obj.animation_data.action = None
    for t in tracks:
        t.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()
    zml.export_rigged_fbx(fa_col, arm_obj, os.path.join(UNITY_MODEL_DIR, "FungalAssassin.fbx"))

    if "--skip-renders" in sys.argv:
        return

    # 1. 4-Angle Turnaround Preview Sheet
    for t in tracks:
        t.mute = True
    t_idle.mute = False
    views = [
        ("front", (0.0, -2.55, 0.78), 1),
        ("three_quarter", (1.65, -2.10, 1.05), 10),
        ("side", (2.60, 0.05, 0.78), 1),
        ("back_three_quarter", (-1.65, 2.15, 1.05), 1),
    ]
    v_paths = []
    for vn, cp, fn in views:
        scene.frame_set(fn)
        bpy.context.view_layer.update()
        out = os.path.join(PREVIEW_DIR, f"{vn}.png")
        zml.aim_camera(cam_obj, cp, look_tgt)
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        v_paths.append(out)
    zml.stitch_grid_2x2(v_paths, "FungalAssassin_PreviewSheet", os.path.join(PREVIEW_DIR, "FungalAssassin_PreviewSheet.png"))

    # 2. Attacks & Stealth Strip (Idle Crouch -> Dual X-Rend Slash -> Underground Cap-Fin Burrow -> Ambush Eruption)
    zml.aim_camera(cam_obj, (1.50, -2.25, 0.95), look_tgt)
    strip_paths = []
    for label, track, fn in [
        ("stealth_idle", t_idle, 1),
        ("x_rend_slash", t_slash, 26),
        ("burrow_fin", t_ambush, 15),
        ("ambush_erupt", t_ambush, 28),
    ]:
        for tr in tracks:
            tr.mute = True
        track.mute = False
        scene.frame_set(fn)
        bpy.context.view_layer.update()
        out = os.path.join(PREVIEW_DIR, f"atk_{label}.png")
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        strip_paths.append(out)
    zml.stitch_strip(strip_paths, "FungalAssassin_Attacks_Strip", os.path.join(PREVIEW_DIR, "FungalAssassin_Attacks_Strip.png"))
    print("FUNGAL_ASSASSIN_ALL_RENDERS_OK")


if __name__ == "__main__":
    main()
