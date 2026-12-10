"""
Build the smooth sculpted 3D Nightcap Hive (Houser Fungi) matching FungalHive_Concept.png:
- Chunky midnight-violet shelf-fungi colony body sitting on a mossy soil & twisted root mound
  laced with glowing electric-cyan mycelium veins (`min_z = 0.000 m`).
- Broad undulating overhanging mushroom cap w/ 4 volcano-like chimney spore vents, glowing
  cyan bioluminescent spots, and fluted cream-parchment underside gills.
- Genuine sculpted front (-Y) launch burrow cave lined with glowing cyan gills, framed by
  a segmented arch collar, with a coiled mini Shadowcap assassin ready inside (`Bone_ReadyAssassin`).
- Sly half-lidded glowing cyan cartoon eyes and smirk above the burrow mouth.

Exports:
- BlenderSources/FungalHive/FungalHive.blend
- Assets/Resources/Models/FungalHive/FungalHive.fbx (Idle, Launch, Recharging)
- Assets/Resources/Models/FungalHive/Textures/*.png
- Previews: FungalHive_PreviewSheet.png & FungalHive_Launch_Strip.png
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
BLEND_PATH = os.path.join(SCRIPT_DIR, "FungalHive.blend")

UNITY_MODEL_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "FungalHive")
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


def attach_emission_texture(mat, em_img: bpy.types.Image, strength: float = 2.6, repeat_wrap: bool = False):
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    etex = nt.nodes.new("ShaderNodeTexImage")
    etex.image = em_img
    etex.extension = "REPEAT" if repeat_wrap else "EXTEND"
    etex.location = (-360, -280)
    nt.links.new(etex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = strength


def generate_fungal_hive_textures(tex_dir: str):
    """Synthesize violet bioluminescent mushroom cap, velvet ribbed hive stalk, gills, and mossy soil."""
    s1 = 1024
    u = np.linspace(0.0, 1.0, s1, dtype=np.float32)
    v = np.linspace(1.0, 0.0, s1, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # 1. Cap BaseColor, Normal & Emission (centered polar projection u,v -> radial gradient + cyan spots)
    dx = (uu - 0.5) * 2.0
    dy = (vv - 0.5) * 2.0
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    striation = 0.045 * np.sin(ang * 22.0 + 1.8 * np.sin(rad * 8.0)) + 0.025 * np.cos(ang * 39.0 - rad * 10.0)
    bump_grain = 0.015 * np.sin(uu * 180.0 * np.pi) * np.cos(vv * 160.0 * np.pi)
    cap_t = np.clip(0.82 - 0.58 * rad + striation + bump_grain, 0.0, 1.0)

    cap_rgb = zml.build_palette_ramp(
        cap_t,
        [
            (0.00, "#23123D"),
            (0.32, "#3F2169"),
            (0.68, "#5D3391"),
            (1.00, "#8354BD"),
        ],
    )

    # Bioluminescent electric-cyan spots distributed organically across cap (avoiding very center apex bump)
    spots = [
        (0.34, 0.42, 0.068),
        (0.66, 0.36, 0.062),
        (0.50, 0.27, 0.056),
        (0.24, 0.58, 0.052),
        (0.76, 0.56, 0.058),
        (0.42, 0.72, 0.064),
        (0.62, 0.70, 0.050),
        (0.22, 0.36, 0.038),
        (0.79, 0.38, 0.042),
        (0.33, 0.25, 0.036),
        (0.67, 0.23, 0.034),
        (0.28, 0.74, 0.040),
        (0.73, 0.74, 0.036),
        (0.51, 0.83, 0.034),
        (0.15, 0.51, 0.030),
        (0.85, 0.49, 0.032),
        (0.47, 0.48, 0.038),
        (0.57, 0.55, 0.030),
    ]
    spot_mask = np.zeros_like(rad)
    spot_core = np.zeros_like(rad)
    for sx, sy, sr in spots:
        d = np.hypot((uu - sx) * 1.04, (vv - sy) * 0.96)
        m = np.clip(1.0 - (d - sr * 0.52) / (sr * 0.52), 0.0, 1.0) ** 1.6
        c = np.clip(1.0 - (d - sr * 0.22) / (sr * 0.34), 0.0, 1.0) ** 1.4
        spot_mask = np.maximum(spot_mask, m)
        spot_core = np.maximum(spot_core, c)

    cyan_rim = np.array(zml.srgb_hex("#12D8E6"), dtype=np.float32)
    cyan_core = np.array(zml.srgb_hex("#8EFFFF"), dtype=np.float32)
    cap_rgb = cap_rgb * (1.0 - spot_mask[..., None]) + cyan_rim * spot_mask[..., None]
    cap_rgb = cap_rgb * (1.0 - 0.75 * spot_core[..., None]) + cyan_core * (0.75 * spot_core[..., None])
    cap_rgb = np.clip(cap_rgb, 0.0, 1.0)

    cap_em_rgb = np.zeros_like(cap_rgb)
    cap_em_rgb = cyan_rim * (0.85 * spot_mask[..., None]) + cyan_core * (0.65 * spot_core[..., None])
    cap_em_rgb = np.clip(cap_em_rgb, 0.0, 1.0)

    cap_h = 0.50 + 0.5 * striation + bump_grain + 0.06 * spot_mask
    cap_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    cap_rgba[..., :3] = cap_rgb
    cap_path = os.path.join(tex_dir, "FungalHive_Cap_BaseColor.png")
    cap_img = zml.save_rgba_png("FungalHive_Cap_BaseColor", cap_rgba, cap_path, non_color=False)

    cap_em_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    cap_em_rgba[..., :3] = cap_em_rgb
    cap_em_path = os.path.join(tex_dir, "FungalHive_Cap_Emission.png")
    cap_em_img = zml.save_rgba_png("FungalHive_Cap_Emission", cap_em_rgba, cap_em_path, non_color=False)

    cap_norm_path = os.path.join(tex_dir, "FungalHive_Cap_Normal.png")
    cap_norm_img = zml.save_rgba_png("FungalHive_Cap_Normal", normal_from_height(cap_h, 4.4), cap_norm_path, non_color=True)

    # 2. Velvet Plum-Violet Hive Body Stalk
    rib = 0.085 * np.sin(uu * 26.0 * np.pi + 0.8 * np.sin(vv * 10.0 * np.pi))
    vein = 0.025 * np.cos(uu * 64.0 * np.pi + vv * 42.0 * np.pi)
    body_t = np.clip(0.32 + 0.50 * vv + rib + vein, 0.0, 1.0)
    body_rgb = zml.build_palette_ramp(
        body_t,
        [
            (0.00, "#24173D"),
            (0.40, "#412A63"),
            (0.75, "#5A3D82"),
            (1.00, "#75529F"),
        ],
    )
    body_h = 0.50 + 0.65 * rib + vein
    body_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    body_rgba[..., :3] = body_rgb
    body_path = os.path.join(tex_dir, "FungalHive_Body_BaseColor.png")
    body_img = zml.save_rgba_png("FungalHive_Body_BaseColor", body_rgba, body_path, non_color=False)

    body_norm_path = os.path.join(tex_dir, "FungalHive_Body_Normal.png")
    body_norm_img = zml.save_rgba_png("FungalHive_Body_Normal", normal_from_height(body_h, 4.2), body_norm_path, non_color=True)

    # 3. Cream-Parchment Underside Gills (fluted strips along u)
    s5 = 512
    u5 = np.linspace(0.0, 1.0, s5, dtype=np.float32)
    v5 = np.linspace(1.0, 0.0, s5, dtype=np.float32)
    uu5, vv5 = np.meshgrid(u5, v5)
    gill_wave = 0.5 + 0.5 * np.cos(uu5 * 96.0 * np.pi)
    gill_t = np.clip(0.28 + 0.45 * gill_wave + 0.25 * vv5, 0.0, 1.0)
    gill_rgb = zml.build_palette_ramp(
        gill_t,
        [
            (0.00, "#6E5A58"),
            (0.38, "#A99588"),
            (0.76, "#D8C9B8"),
            (1.00, "#EFE5D6"),
        ],
    )
    gill_rgba = np.ones((s5, s5, 4), dtype=np.float32)
    gill_rgba[..., :3] = gill_rgb
    gill_path = os.path.join(tex_dir, "FungalHive_Gills_BaseColor.png")
    gill_img = zml.save_rgba_png("FungalHive_Gills_BaseColor", gill_rgba, gill_path, non_color=False)

    # 4. Mossy Soil & Bark Roots Texture
    clump = 0.14 * np.sin(uu * 18.0 * np.pi) * np.cos(vv * 18.0 * np.pi) + 0.09 * np.sin(uu * 46.0 * np.pi + vv * 38.0 * np.pi)
    moss = np.clip(0.35 + 0.65 * np.sin(uu * 12.0 * np.pi + np.cos(vv * 10.0 * np.pi) * 2.0), 0.0, 1.0) ** 2.2
    soil_t = np.clip(0.45 + 0.35 * vv + clump, 0.0, 1.0)
    soil_rgb = zml.build_palette_ramp(
        soil_t,
        [
            (0.00, "#2E2016"),
            (0.42, "#4B3524"),
            (0.78, "#6A4C34"),
            (1.00, "#856345"),
        ],
    )
    moss_col = np.array(zml.srgb_hex("#4E7334"), dtype=np.float32)
    soil_rgb = soil_rgb * (1.0 - 0.32 * moss[..., None]) + moss_col * (0.32 * moss[..., None])
    soil_h = 0.50 + clump
    soil_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    soil_rgba[..., :3] = np.clip(soil_rgb, 0.0, 1.0)
    soil_path = os.path.join(tex_dir, "FungalHive_Soil_BaseColor.png")
    soil_img = zml.save_rgba_png("FungalHive_Soil_BaseColor", soil_rgba, soil_path, non_color=False)

    soil_norm_path = os.path.join(tex_dir, "FungalHive_Soil_Normal.png")
    soil_norm_img = zml.save_rgba_png("FungalHive_Soil_Normal", normal_from_height(soil_h, 5.2), soil_norm_path, non_color=True)

    return {
        "cap": cap_img,
        "cap_em": cap_em_img,
        "cap_norm": cap_norm_img,
        "body": body_img,
        "body_norm": body_norm_img,
        "gills": gill_img,
        "soil": soil_img,
        "soil_norm": soil_norm_img,
        "files": [
            os.path.basename(cap_path),
            os.path.basename(cap_em_path),
            os.path.basename(cap_norm_path),
            os.path.basename(body_path),
            os.path.basename(body_norm_path),
            os.path.basename(gill_path),
            os.path.basename(soil_path),
            os.path.basename(soil_norm_path),
        ],
    }


def make_shelf_plate_bm(width: float, depth: float, thick: float, n_u: int = 12, n_r: int = 6):
    """Build one smooth curved scalloped shelf-fungus bracket fan projecting along +Y locally (rotated outward around hive)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    # Build two faces: top dome & gill underside joined cleanly at front scalloped edge and root edge
    top_grid = []
    bot_grid = []
    for ir in range(n_r):
        t_r = ir / (n_r - 1)  # 0 at root base, 1 at outer fan rim
        row_t = []
        row_b = []
        for iu in range(n_u):
            t_u = iu / (n_u - 1)  # 0..1 fan spread (-72 deg .. +72 deg)
            ang = (t_u - 0.5) * math.radians(144.0)
            scallop = 1.0 + 0.09 * math.sin(t_u * 5.0 * math.pi) * (t_r ** 1.4)
            r_x = math.sin(ang) * (width * 0.5) * (0.28 + 0.72 * math.sin(t_r * math.pi * 0.52)) * scallop
            r_y = math.cos(ang) * depth * t_r * scallop
            dome_z = thick * math.sin(t_r * math.pi * 0.85) * (1.0 - 0.35 * ((t_u - 0.5) * 2.0) ** 2)
            edge_pinch = max(0.05, 1.0 - t_r ** 2.4)
            z_top = 0.015 * math.sin(t_r * math.pi) + dome_z * 0.65
            z_bot = -thick * 0.38 * edge_pinch + 0.01 * math.sin(t_r * math.pi)
            if ir == n_r - 1:
                z_bot = z_top - 0.006
            vt = bm.verts.new(Vector((r_x, r_y, z_top)))
            vb = bm.verts.new(Vector((r_x, r_y, z_bot)))
            # Polar cap UVs near center for top
            u_cap = 0.5 + 0.42 * (r_x / max(width * 0.5, 0.01))
            v_cap = 0.5 + 0.42 * (r_y / max(depth, 0.01))
            row_t.append((vt, u_cap, v_cap))
            row_b.append((vb, t_u, t_r))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    for ir in range(n_r - 1):
        for iu in range(n_u - 1):
            a, b = top_grid[ir][iu], top_grid[ir][iu + 1]
            c, d = top_grid[ir + 1][iu + 1], top_grid[ir + 1][iu]
            f = bm.faces.new((a[0], b[0], c[0], d[0]))
            for lp, pt in zip(f.loops, (a, b, c, d)):
                lp[uv].uv = (pt[1], pt[2])

            a2, b2 = bot_grid[ir][iu], bot_grid[ir][iu + 1]
            c2, d2 = bot_grid[ir + 1][iu + 1], bot_grid[ir + 1][iu]
            f2 = bm.faces.new((d2[0], c2[0], b2[0], a2[0]))
            for lp, pt in zip(f2.loops, (d2, c2, b2, a2)):
                lp[uv].uv = (pt[1], pt[2])

    # Stitch outer fan rim and side root walls cleanly
    for iu in range(n_u - 1):
        t0, t1 = top_grid[-1][iu], top_grid[-1][iu + 1]
        b0, b1 = bot_grid[-1][iu], bot_grid[-1][iu + 1]
        f = bm.faces.new((t0[0], t1[0], b1[0], b0[0]))
        for lp in f.loops:
            lp[uv].uv = (0.5, 0.25)

    for ir in range(n_r - 1):
        # Left side edge iu=0
        f_l = bm.faces.new((bot_grid[ir][0][0], top_grid[ir][0][0], top_grid[ir + 1][0][0], bot_grid[ir + 1][0][0]))
        for lp in f_l.loops:
            lp[uv].uv = (0.2, 0.5)
        # Right side edge iu=-1
        f_r = bm.faces.new((top_grid[ir][-1][0], bot_grid[ir][-1][0], bot_grid[ir + 1][-1][0], top_grid[ir + 1][-1][0]))
        for lp in f_r.loops:
            lp[uv].uv = (0.2, 0.5)

    return bm


def build_soil_roots_and_mycelium(col, mats):
    """Build lumpy mossy soil pedestal resting flush at Z=0.000, gnarled roots, and glowing cyan mycelium veins."""
    soil_mat = mats["soil"]
    cyan_mat = mats["cyan_glow"]
    grass_mat = mats["grass"]

    # 1. Lumpy organic soil mound (Z = 0.000 .. 0.24)
    bm_soil = bmesh.new()
    uv_s = bm_soil.loops.layers.uv.new("UVMap")
    n_r = 16
    n_seg = 48
    rings = []
    # Center top vertex
    v_top = bm_soil.verts.new(Vector((0.0, 0.0, 0.22)))
    for ir in range(1, n_r):
        tr = ir / (n_r - 1)  # 0..1 outer radius
        ring = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            lobe = 1.0 + 0.09 * math.sin(ang * 5.0 + 0.4) + 0.045 * math.cos(ang * 8.0)
            r_xy = tr * 0.84 * lobe
            x = ca * r_xy
            y = sa * r_xy * 0.94
            if ir == n_r - 1:
                z = 0.0
            elif ir == n_r - 2:
                z = 0.028 + 0.012 * math.sin(ang * 6.0)
            else:
                z = 0.22 * (1.0 - tr ** 1.55) + 0.018 * math.sin(ang * 4.0 + tr * 5.0)
                z = max(0.012, z)
            v = bm_soil.verts.new(Vector((x, y, z)))
            # Clean world-planar UVs avoid radial pie stretching!
            ring.append((v, 0.5 + x * 0.52, 0.5 + y * 0.52))
        rings.append(ring)

    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f = bm_soil.faces.new((v_top, rings[0][j][0], rings[0][nj][0]))
        f.loops[0][uv_s].uv = (0.5, 0.5)
        f.loops[1][uv_s].uv = (rings[0][j][1], rings[0][j][2])
        f.loops[2][uv_s].uv = (rings[0][nj][1], rings[0][nj][2])

    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm_soil.faces.new((ra[j][0], rb[j][0], rb[nj][0], ra[nj][0]))
            for lp, pt in zip(f.loops, (ra[j], rb[j], rb[nj], ra[nj])):
                lp[uv_s].uv = (pt[1], pt[2])

    # Bottom flat cap at Z = 0.0
    v_bot = bm_soil.verts.new(Vector((0.0, 0.0, 0.0)))
    outer_r = rings[-1]
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f = bm_soil.faces.new((v_bot, outer_r[nj][0], outer_r[j][0]))
        for lp in f.loops:
            lp[uv_s].uv = (0.5, 0.5)

    soil_obj = zml.finalize_bmesh_object("FH_SoilMound", bm_soil, col, soil_mat)

    # 2. 10 Smooth Twisted Gnarled Roots + 7 Organic Flowing Cyan Mycelium Veins
    bm_roots = bmesh.new()
    bm_veins = bmesh.new()
    root_angles_deg = [-145, -108, -72, -38, 12, 46, 86, 122, 160, 194]
    for idx, adeg in enumerate(root_angles_deg):
        rad_a = math.radians(adeg)
        perp_a = rad_a + math.pi * 0.5
        ca, sa = math.cos(rad_a), math.sin(rad_a)
        px, py = math.cos(perp_a), math.sin(perp_a)

        wiggle = 0.060 if idx % 2 == 0 else -0.052
        r_len = 0.77 + 0.07 * (idx % 3)
        # 9-point smooth spline along mound contour!
        pts = []
        radii = []
        for k in range(9):
            tk = k / 8.0
            r_cur = 0.34 + (r_len - 0.34) * tk
            sway = math.sin(tk * 2.2 * math.pi) * wiggle * (1.0 - 0.4 * tk)
            # Match soil mound curve smoothly
            tr_mound = min(1.0, r_cur / 0.84)
            z_m = 0.24 * (1.0 - tr_mound ** 1.5) + 0.020
            pts.append(Vector((ca * r_cur + px * sway, sa * r_cur + py * sway, max(0.015, z_m))))
            radii.append(0.062 * (1.0 - 0.80 * tk) + 0.008)
        bm_r = zml.build_tube_along_points(pts, radii, n_seg=10, cap_ends=True, scale_xy=(1.15, 0.78))
        zml.merge_bmesh(bm_roots, bm_r)

        # Glowing cyan mycelium veins nested smoothly along root ridge
        if idx in (0, 1, 2, 3, 5, 7, 9):
            v_pts = [
                p + Vector((px * 0.008 * math.sin(k * 0.9), py * 0.008 * math.sin(k * 0.9), r * 0.56 + 0.003))
                for k, (p, r) in enumerate(zip(pts, radii))
            ]
            v_radii = [0.012 * (1.0 - 0.68 * (k / 8.0)) + 0.002 for k in range(9)]
            bm_v = zml.build_tube_along_points(v_pts, v_radii, n_seg=6, cap_ends=True)
            zml.merge_bmesh(bm_veins, bm_v)

    roots_obj = zml.finalize_bmesh_object("FH_Roots", bm_roots, col, soil_mat)
    veins_obj = zml.finalize_bmesh_object("FH_MyceliumVeins", bm_veins, col, cyan_mat)

    # 3. Stylized Grass Tufts & Dirt Pebbles around mound edge
    bm_grass = bmesh.new()
    for base_ang_deg in (-56, -24, 24, 58, 138, -135):
        ba = math.radians(base_ang_deg)
        bx, by = math.cos(ba) * 0.68, math.sin(ba) * 0.64
        for blade in (-1, 0, 1):
            ang_b = ba + blade * 0.25
            b_pts = [
                Vector((bx + blade * 0.02, by, 0.02)),
                Vector((bx + math.cos(ang_b) * 0.04, by + math.sin(ang_b) * 0.04, 0.11)),
                Vector((bx + math.cos(ang_b) * 0.09, by + math.sin(ang_b) * 0.09, 0.18 - abs(blade) * 0.03)),
            ]
            bm_b = zml.build_tube_along_points(b_pts, [0.016, 0.011, 0.003], n_seg=5, cap_ends=True, scale_xy=(1.5, 0.5))
            zml.merge_bmesh(bm_grass, bm_b)
    grass_obj = zml.finalize_bmesh_object("FH_GrassTufts", bm_grass, col, grass_mat)

    return [soil_obj, roots_obj, veins_obj, grass_obj]


def build_hive_body_burrow_face_shelves(col, mats):
    """Build chunky velvet-purple dome body with sculpted recessed launch burrow, arch rim, glowing gills, sly eyes, and shelf plates."""
    body_mat = mats["body"]
    cyan_mat = mats["cyan_glow"]
    dark_mat = mats["dark_interior"]
    pupil_mat = mats["pupil"]
    gills_mat = mats["gills"]

    # 1. Main Hive Body with Genuine Recessed Front-Lower Burrow Cave (Z = 0.08 .. 1.18)
    # Front faces -Y (angle = -pi/2 in XY plane)
    bm_body = bmesh.new()
    uv_b = bm_body.loops.layers.uv.new("UVMap")
    n_seg = 40
    n_rings = 24
    rings = []

    arch_half_w = 0.295
    arch_h = 0.62
    for ir in range(n_rings):
        tv = ir / (n_rings - 1)
        z = 0.09 + tv * 1.07
        # Outer dome radius profile
        r_base = 0.58 * math.sin(0.30 + tv * 2.18) + 0.05 * (1.0 - tv)
        if tv > 0.85:
            r_base *= 1.0 - 0.35 * ((tv - 0.85) / 0.15)
        r_base = max(0.18, r_base)

        row = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            x0 = ca * r_base
            y0 = sa * r_base

            # Smooth burrow recess on front (-Y) lower mouth
            r_eff = r_base
            if sa < -0.15 and z < arch_h:
                u_w = abs(x0) / arch_half_w
                u_z = max(0.0, (z - 0.10) / (arch_h - 0.10))
                # Arch boundary: oval arch shape
                arch_dist = math.sqrt((u_w ** 2) + (max(0.0, u_z) ** 2.2))
                if arch_dist < 1.0:
                    depth_t = math.cos(arch_dist * math.pi * 0.5) ** 0.72
                    r_eff = r_base - 0.43 * depth_t

            x = ca * r_eff
            y = sa * r_eff
            # Subtle organic lumpiness
            wobble = 0.012 * math.sin(ang * 5.0 + tv * 4.0)
            x += ca * wobble
            y += sa * wobble
            v = bm_body.verts.new(Vector((x, y, z)))
            row.append((v, j / n_seg, tv))
        rings.append(row)

    for ir in range(n_rings - 1):
        ra, rb = rings[ir], rings[ir + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm_body.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1 = 1.0 if nj == 0 else ra[nj][1]
            for lp, uv_c in zip(f.loops, [(ra[j][1], ra[j][2]), (u1, ra[j][2]), (u1, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[uv_b].uv = uv_c

    # Close bottom & top
    for ring, flip, cz in [(rings[0], True, 0.09), (rings[-1], False, 1.16)]:
        cv = bm_body.verts.new(Vector((0.0, 0.0, cz)))
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            tri = (cv, ring[nj][0], ring[j][0]) if flip else (cv, ring[j][0], ring[nj][0])
            f = bm_body.faces.new(tri)
            for lp in f.loops:
                lp[uv_b].uv = (0.5, 0.1 if flip else 0.95)

    body_obj = zml.finalize_bmesh_object("FH_HiveBody", bm_body, col, body_mat)

    # 2. Sculpted Segmented Burrow Arch Frame hugging hive body flush + Glowing Cyan Inner Gills + Dark Cave
    bm_arch = bmesh.new()
    arch_pts = []
    n_arch = 17
    for k in range(n_arch):
        tk = k / (n_arch - 1)
        phi = math.pi * tk  # 0 (right base) -> pi (left base)
        ax = math.cos(phi) * 0.288
        az = 0.13 + math.sin(phi) * 0.475
        tv_a = max(0.0, min(1.0, (az - 0.09) / 1.07))
        r_dom = 0.58 * math.sin(0.30 + tv_a * 2.18) + 0.05 * (1.0 - tv_a)
        ay = -math.sqrt(max(0.02, r_dom * r_dom - ax * ax)) * 0.96
        arch_pts.append(Vector((ax, ay, az)))
    arch_radii = [0.044 + 0.012 * math.sin(math.pi * (k / (n_arch - 1))) for k in range(n_arch)]
    bm_a_tube = zml.build_tube_along_points(arch_pts, arch_radii, n_seg=10, cap_ends=True, scale_xy=(0.95, 1.05))
    zml.merge_bmesh(bm_arch, bm_a_tube)
    arch_obj = zml.finalize_bmesh_object("FH_BurrowArch", bm_arch, col, mats["arch"])

    # Glowing electric-cyan radial inner burrow gills lining the arch entrance
    bm_cgills = bmesh.new()
    for k in range(11):
        tk = k / 10.0
        phi = math.radians(10.0 + tk * 160.0)
        gx_out = math.cos(phi) * 0.270
        gz_out = 0.14 + math.sin(phi) * 0.445
        gx_in = math.cos(phi) * 0.220
        gz_in = 0.14 + math.sin(phi) * 0.375
        rib_pts = [
            Vector((gx_out, -0.455, gz_out)),
            Vector(((gx_out + gx_in) * 0.5, -0.34, (gz_out + gz_in) * 0.5)),
            Vector((gx_in, -0.21, gz_in)),
        ]
        bm_rib = zml.build_tube_along_points(rib_pts, [0.016, 0.014, 0.010], n_seg=6, cap_ends=True)
        zml.merge_bmesh(bm_cgills, bm_rib)
    cgills_obj = zml.finalize_bmesh_object("FH_BurrowCyanGills", bm_cgills, col, cyan_mat)

    # Dark curved interior cave backwall inside burrow
    bm_cave = bmesh.new()
    bmesh.ops.create_uvsphere(bm_cave, u_segments=14, v_segments=10, radius=1.0)
    uv_c = bm_cave.loops.layers.uv.new("UVMap")
    for v in bm_cave.verts:
        v.co = Vector((v.co.x * 0.235, -0.23 + v.co.y * 0.14, 0.34 + v.co.z * 0.24))
    for f in bm_cave.faces:
        for lp in f.loops:
            lp[uv_c].uv = (0.5, 0.5)
    cave_obj = zml.finalize_bmesh_object("FH_BurrowDarkCave", bm_cave, col, dark_mat)

    # 3. Expressive Sly Half-Lidded PvZ Face flush on front dome surface (Z ~ 0.68..0.88, dome surface y ~ -0.595)
    bm_eyes = bmesh.new()
    bm_pupils = bmesh.new()
    bm_brows = bmesh.new()
    for sx in (-1.0, 1.0):
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=16, v_segments=12, radius=1.0)
        uv_e = bm_e.loops.layers.uv.new("UVMap")
        ang_yaw = math.radians(-sx * 18.0)
        ang_roll = math.radians(-sx * 8.0)
        rot_e = Euler((math.radians(-6.0), ang_roll, ang_yaw), "XYZ").to_matrix()
        eye_c = Vector((sx * 0.155, -0.585, 0.785))
        for v in bm_e.verts:
            local = Vector((v.co.x * 0.102, v.co.y * 0.045, v.co.z * 0.064))
            v.co = eye_c + rot_e @ local
        for f in bm_e.faces:
            for lp in f.loops:
                lp[uv_e].uv = (0.5, 0.5)
        zml.merge_bmesh(bm_eyes, bm_e)

        # Sly inward-gazing dark pupil + white glint
        bm_p = bmesh.new()
        bmesh.ops.create_uvsphere(bm_p, u_segments=12, v_segments=10, radius=1.0)
        uv_p = bm_p.loops.layers.uv.new("UVMap")
        pupil_c = eye_c + rot_e @ Vector((-sx * 0.015, -0.036, -0.002))
        for v in bm_p.verts:
            local = Vector((v.co.x * 0.042, v.co.y * 0.022, v.co.z * 0.045))
            v.co = pupil_c + rot_e @ local
        for f in bm_p.faces:
            for lp in f.loops:
                lp[uv_p].uv = (0.5, 0.5)
        zml.merge_bmesh(bm_pupils, bm_p)

        # Heavy sly half-lidded purple brow ridge curving down toward center right above eye!
        brow_pts = [
            Vector((sx * 0.048, -0.618, 0.802)),
            Vector((sx * 0.150, -0.612, 0.836)),
            Vector((sx * 0.258, -0.556, 0.858)),
        ]
        bm_br = zml.build_tube_along_points(brow_pts, [0.024, 0.030, 0.022], n_seg=8, cap_ends=True, scale_xy=(0.85, 1.25))
        zml.merge_bmesh(bm_brows, bm_br)

    # Sly confident mouth smirk tube between eyes & burrow arch
    smirk_pts = [
        Vector((-0.072, -0.600, 0.692)),
        Vector((-0.020, -0.616, 0.674)),
        Vector((0.035, -0.615, 0.676)),
        Vector((0.088, -0.594, 0.700)),
    ]
    bm_smirk = zml.build_tube_along_points(smirk_pts, [0.010, 0.015, 0.015, 0.010], n_seg=6, cap_ends=True)
    zml.merge_bmesh(bm_brows, bm_smirk)

    eyes_obj = zml.finalize_bmesh_object("FH_HiveEyes", bm_eyes, col, cyan_mat)
    pupils_obj = zml.finalize_bmesh_object("FH_HivePupils", bm_pupils, col, pupil_mat)
    brows_obj = zml.finalize_bmesh_object("FH_HiveBrowsMouth", bm_brows, col, body_mat)

    # 4. Overlapping Shelf-Fungi Plates hugging Left/Right/Back flanks of the hive body
    bm_shelf_caps = bmesh.new()
    bm_shelf_gills = bmesh.new()
    shelf_specs = [
        # (az_deg, z, scale_w, scale_d, thick, tilt_deg)
        (-168, 0.30, 0.34, 0.24, 0.065, -8),
        (-152, 0.52, 0.44, 0.30, 0.080, -6),
        (-168, 0.74, 0.38, 0.26, 0.070, -5),
        (-136, 0.66, 0.34, 0.22, 0.062, -7),
        (-12, 0.28, 0.32, 0.22, 0.060, -8),
        (-26, 0.48, 0.40, 0.27, 0.075, -6),
        (-8, 0.68, 0.36, 0.24, 0.068, -5),
        (28, 0.40, 0.38, 0.25, 0.068, -7),
        (145, 0.44, 0.40, 0.26, 0.070, -6),
        (92, 0.56, 0.42, 0.28, 0.074, -5),
    ]
    for az_deg, sz, sw, sd, st, tilt in shelf_specs:
        bm_pl = make_shelf_plate_bm(sw, sd, st, n_u=11, n_r=5)
        # Rotate plate so +Y projects radially outward along (cos(az), sin(az))
        rot_m = (
            Matrix.Translation(Vector((math.cos(math.radians(az_deg)) * 0.47, math.sin(math.radians(az_deg)) * 0.47, sz)))
            @ Euler((math.radians(tilt), 0.0, math.radians(az_deg - 90.0)), "XYZ").to_matrix().to_4x4()
        )
        bmesh.ops.transform(bm_pl, matrix=rot_m, verts=bm_pl.verts)
        zml.merge_bmesh(bm_shelf_caps, bm_pl)

    shelf_obj = zml.finalize_bmesh_object("FH_ShelfPlates", bm_shelf_caps, col, mats["cap"])
    bm_shelf_gills.free()

    return [body_obj, arch_obj, cgills_obj, cave_obj, eyes_obj, pupils_obj, brows_obj, shelf_obj]


def build_main_cap_and_vents(col, mats):
    """Build broad curved main violet mushroom cap with wavy rim, cream radial gills underneath, and 4 glowing spore chimneys."""
    cap_mat = mats["cap"]
    gills_mat = mats["gills"]
    cyan_mat = mats["cyan_glow"]

    # 1. Main Mushroom Cap Shell + Cream Fluted Underside Gills (centered around Z = 1.04 .. 1.56)
    bm_cap = bmesh.new()
    uv_c = bm_cap.loops.layers.uv.new("UVMap")
    bm_gills = bmesh.new()
    uv_g = bm_gills.loops.layers.uv.new("UVMap")

    n_seg = 40
    n_top_rings = 14
    n_gill_rings = 8

    top_rings = []
    v_apex = bm_cap.verts.new(Vector((0.0, 0.0, 1.54)))
    for ir in range(1, n_top_rings):
        tr = ir / (n_top_rings - 1)  # 0..1 outer rim
        ring = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            rim_wave = 1.0 + 0.055 * math.sin(ang * 5.0 + 0.7) + 0.025 * math.cos(ang * 9.0)
            r_xy = 0.79 * math.sin(tr * math.pi * 0.50) * (1.0 + 0.08 * tr) * rim_wave
            z_dome = 1.54 - 0.51 * (tr ** 1.75) + 0.032 * (tr ** 2) * math.sin(ang * 5.0 + 0.7)
            # Lift front brow rim slightly so sly eyes read clearly!
            front_lift = max(0.0, -sa) * 0.065 * (tr ** 2)
            v = bm_cap.verts.new(Vector((ca * r_xy, sa * r_xy, z_dome + front_lift)))
            ring.append((v, 0.5 + 0.48 * ca * tr, 0.5 + 0.48 * sa * tr))
        top_rings.append(ring)

    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f = bm_cap.faces.new((v_apex, top_rings[0][j][0], top_rings[0][nj][0]))
        f.loops[0][uv_c].uv = (0.5, 0.5)
        f.loops[1][uv_c].uv = (top_rings[0][j][1], top_rings[0][j][2])
        f.loops[2][uv_c].uv = (top_rings[0][nj][1], top_rings[0][nj][2])

    for i in range(len(top_rings) - 1):
        ra, rb = top_rings[i], top_rings[i + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm_cap.faces.new((ra[j][0], rb[j][0], rb[nj][0], ra[nj][0]))
            for lp, pt in zip(f.loops, (ra[j], rb[j], rb[nj], ra[nj])):
                lp[uv_c].uv = (pt[1], pt[2])

    # Thick purple lip curling slightly under at rim, then transitioning to cream-parchment fluted gills!
    rim_outer = top_rings[-1]
    rim_under = []
    for j in range(n_seg):
        co = rim_outer[j][0].co
        v = bm_cap.verts.new(Vector((co.x * 0.96, co.y * 0.96, co.z - 0.042)))
        rim_under.append((v, rim_outer[j][1], rim_outer[j][2]))
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f = bm_cap.faces.new((rim_outer[j][0], rim_under[j][0], rim_under[nj][0], rim_outer[nj][0]))
        for lp, pt in zip(f.loops, (rim_outer[j], rim_under[j], rim_under[nj], rim_outer[nj])):
            lp[uv_c].uv = (pt[1], pt[2])

    # Cream underside gills meshing smoothly from inner stalk (r ~ 0.34) out to cap rim lip
    gill_rings = []
    for ig in range(n_gill_rings):
        tg = ig / (n_gill_rings - 1)  # 0 at outer rim, 1 at inner body seam
        row = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            outer_p = rim_under[j][0].co
            inner_r = 0.34
            inner_z = 1.07
            px = outer_p.x * (1.0 - tg) + (ca * inner_r) * tg
            py = outer_p.y * (1.0 - tg) + (sa * inner_r) * tg
            pz = outer_p.z * (1.0 - tg) + inner_z * tg + 0.045 * math.sin(tg * math.pi)
            v = bm_gills.verts.new(Vector((px, py, pz)))
            row.append((v, j / n_seg, tg))
        gill_rings.append(row)

    for i in range(n_gill_rings - 1):
        ra, rb = gill_rings[i], gill_rings[i + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm_gills.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1 = 1.0 if nj == 0 else ra[nj][1]
            for lp, uv_c2 in zip(f.loops, [(ra[j][1], ra[j][2]), (u1, ra[j][2]), (u1, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[uv_g].uv = uv_c2

    cap_obj = zml.finalize_bmesh_object("FH_MainCap", bm_cap, col, cap_mat)
    gills_obj = zml.finalize_bmesh_object("FH_MainCapGills", bm_gills, col, gills_mat)

    # 2. Four Volcano Chimney Spore Vents on upper cap + glowing electric-cyan inner spore wells
    bm_vents = bmesh.new()
    bm_vent_glow = bmesh.new()
    vent_specs = [
        # (pos_xyz, tilt_euler_deg, height, base_r, top_r)
        ((-0.34, -0.22, 1.38), (16, -24, 0), 0.14, 0.085, 0.052),
        ((0.24, -0.28, 1.42), (18, 18, 0), 0.15, 0.090, 0.055),
        ((0.04, 0.24, 1.46), (-18, 4, 0), 0.13, 0.082, 0.050),
        ((-0.26, 0.18, 1.36), (-14, -22, 0), 0.12, 0.074, 0.045),
    ]
    for vpos, vrot_deg, vh, vr0, vr1 in vent_specs:
        bm_v = bmesh.new()
        uv_v = bm_v.loops.layers.uv.new("UVMap")
        n_vs = 14
        # Outer chimney rings (flare into cap -> narrow waist -> crater lip -> inner recess)
        prof = [
            (0.0, vr0 * 1.25),
            (vh * 0.35, vr0 * 0.85),
            (vh * 0.85, vr1 * 1.05),
            (vh, vr1 * 0.92),
            (vh * 0.65, vr1 * 0.56),
        ]
        v_rings = []
        for idx, (pz, pr) in enumerate(prof):
            vr = []
            for j in range(n_vs):
                ang = (2.0 * math.pi * j) / n_vs
                # Slight organic rim bump
                w = pr * (1.0 + 0.08 * math.sin(ang * 3.0))
                vr.append(bm_v.verts.new(Vector((math.cos(ang) * w, math.sin(ang) * w, pz))))
            v_rings.append(vr)
        for i in range(len(v_rings) - 1):
            ra, rb = v_rings[i], v_rings[i + 1]
            for j in range(n_vs):
                nj = (j + 1) % n_vs
                f = bm_v.faces.new((ra[j], ra[nj], rb[nj], rb[j]))
                for lp in f.loops:
                    lp[uv_v].uv = (0.12, 0.12)
        rot_m = Matrix.Translation(Vector(vpos)) @ Euler(tuple(math.radians(a) for a in vrot_deg), "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm_v, matrix=rot_m, verts=bm_v.verts)
        zml.merge_bmesh(bm_vents, bm_v)

        # Glowing cyan spore pool inside the vent throat
        bm_g = bmesh.new()
        bmesh.ops.create_uvsphere(bm_g, u_segments=12, v_segments=8, radius=vr1 * 0.66)
        uv_gg = bm_g.loops.layers.uv.new("UVMap")
        bmesh.ops.transform(bm_g, matrix=rot_m @ Matrix.Translation(Vector((0.0, 0.0, vh * 0.72))), verts=bm_g.verts)
        for f in bm_g.faces:
            for lp in f.loops:
                lp[uv_gg].uv = (0.5, 0.5)
        zml.merge_bmesh(bm_vent_glow, bm_g)

    vents_obj = zml.finalize_bmesh_object("FH_ChimneyVents", bm_vents, col, cap_mat)
    vent_glow_obj = zml.finalize_bmesh_object("FH_ChimneyGlows", bm_vent_glow, col, cyan_mat)

    return [cap_obj, gills_obj, vents_obj, vent_glow_obj]


def build_coiled_mini_assassin(col, mats):
    """Build the coiled sneaky Shadowcap hooded mini-assassin nestled inside the launch burrow (`Bone_ReadyAssassin`)."""
    cap_mat = mats["cap"]
    cyan_mat = mats["cyan_glow"]
    dark_mat = mats["dark_interior"]
    scarf_mat = mats["body"]

    # Coiled inside burrow center ~(0.0, -0.34, 0.24)
    # 1. Coiled tail/scarf ring resting on burrow floor
    bm_coil = bmesh.new()
    coil_pts = [
        Vector((-0.14, -0.34, 0.165)),
        Vector((-0.09, -0.42, 0.165)),
        Vector((0.03, -0.44, 0.170)),
        Vector((0.14, -0.38, 0.175)),
        Vector((0.12, -0.27, 0.185)),
        Vector((0.00, -0.25, 0.210)),
    ]
    bm_c1 = zml.build_tube_along_points(coil_pts, [0.030, 0.044, 0.048, 0.044, 0.038, 0.046], n_seg=10, cap_ends=True)
    zml.merge_bmesh(bm_coil, bm_c1)

    # Neck wrap collar
    neck_pts = [
        Vector((-0.085, -0.34, 0.245)),
        Vector((-0.055, -0.405, 0.238)),
        Vector((0.055, -0.405, 0.238)),
        Vector((0.085, -0.34, 0.245)),
    ]
    bm_c2 = zml.build_tube_along_points(neck_pts, [0.028, 0.036, 0.036, 0.028], n_seg=8, cap_ends=True)
    zml.merge_bmesh(bm_coil, bm_c2)
    coil_obj = zml.finalize_bmesh_object("FH_ReadyCoil", bm_coil, col, scarf_mat)

    # 2. Shadowed dark head sphere
    bm_hd = bmesh.new()
    bmesh.ops.create_uvsphere(bm_hd, u_segments=14, v_segments=10, radius=1.0)
    uv_h = bm_hd.loops.layers.uv.new("UVMap")
    for v in bm_hd.verts:
        v.co = Vector((v.co.x * 0.085, -0.33 + v.co.y * 0.080, 0.30 + v.co.z * 0.078))
    for f in bm_hd.faces:
        for lp in f.loops:
            lp[uv_h].uv = (0.5, 0.5)
    hd_obj = zml.finalize_bmesh_object("FH_ReadyHead", bm_hd, col, dark_mat)

    # 3. Sharp glowing electric-cyan ninja eyes peering out from burrow
    bm_me = bmesh.new()
    for sx in (-1.0, 1.0):
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=10, v_segments=8, radius=1.0)
        uv_me = bm_e.loops.layers.uv.new("UVMap")
        rot_me = Euler((math.radians(6.0), math.radians(-sx * 22.0), math.radians(-sx * 18.0)), "XYZ").to_matrix()
        c_e = Vector((sx * 0.036, -0.398, 0.296))
        for v in bm_e.verts:
            v.co = c_e + rot_me @ Vector((v.co.x * 0.026, v.co.y * 0.014, v.co.z * 0.015))
        for f in bm_e.faces:
            for lp in f.loops:
                lp[uv_me].uv = (0.5, 0.5)
        zml.merge_bmesh(bm_me, bm_e)
    me_obj = zml.finalize_bmesh_object("FH_ReadyEyes", bm_me, col, cyan_mat)

    # 4. Sleek pointed purple mushroom hood cap + glowing cyan underside rim
    bm_mc = bmesh.new()
    uv_mc = bm_mc.loops.layers.uv.new("UVMap")
    n_s = 20
    n_r = 9
    mc_rings = []
    v_tip = bm_mc.verts.new(Vector((0.0, -0.30, 0.47)))
    for ir in range(1, n_r):
        tr = ir / (n_r - 1)
        row = []
        for j in range(n_s):
            ang = (2.0 * math.pi * j) / n_s
            ca, sa = math.cos(ang), math.sin(ang)
            r = 0.145 * math.sin(tr * math.pi * 0.52) * (1.0 + 0.10 * max(0.0, -sa))
            z = 0.47 - 0.155 * (tr ** 1.4) + 0.015 * tr * max(0.0, -sa)
            y = -0.33 + sa * r + 0.03 * (1.0 - tr)
            x = ca * r
            row.append((bm_mc.verts.new(Vector((x, y, z))), 0.5 + 0.45 * ca * tr, 0.5 + 0.45 * sa * tr))
        mc_rings.append(row)
    for j in range(n_s):
        nj = (j + 1) % n_s
        f = bm_mc.faces.new((v_tip, mc_rings[0][j][0], mc_rings[0][nj][0]))
        f.loops[0][uv_mc].uv = (0.5, 0.5)
        f.loops[1][uv_mc].uv = (mc_rings[0][j][1], mc_rings[0][j][2])
        f.loops[2][uv_mc].uv = (mc_rings[0][nj][1], mc_rings[0][nj][2])
    for i in range(len(mc_rings) - 1):
        ra, rb = mc_rings[i], mc_rings[i + 1]
        for j in range(n_s):
            nj = (j + 1) % n_s
            f = bm_mc.faces.new((ra[j][0], rb[j][0], rb[nj][0], ra[nj][0]))
            for lp, pt in zip(f.loops, (ra[j], rb[j], rb[nj], ra[nj])):
                lp[uv_mc].uv = (pt[1], pt[2])
    # Underside bright cyan glow cone
    bm_mg = bmesh.new()
    bmesh.ops.create_cone(bm_mg, cap_ends=True, cap_tris=True, segments=18, radius1=0.132, radius2=0.05, depth=0.04)
    uv_mg = bm_mg.loops.layers.uv.new("UVMap")
    bmesh.ops.transform(bm_mg, matrix=Matrix.Translation(Vector((0.0, -0.33, 0.33))), verts=bm_mg.verts)
    for f in bm_mg.faces:
        for lp in f.loops:
            lp[uv_mg].uv = (0.5, 0.5)
    mc_obj = zml.finalize_bmesh_object("FH_ReadyCap", bm_mc, col, cap_mat)
    mg_obj = zml.finalize_bmesh_object("FH_ReadyCapGills", bm_mg, col, cyan_mat)

    return [coil_obj, hd_obj, me_obj, mc_obj, mg_obj]


def build_hive_rig(col, base_objs, body_objs, cap_objs, ready_objs):
    """Build armature with Bone_Root, Bone_HiveBody, Bone_MainCap, Bone_ReadyAssassin."""
    arm_data = bpy.data.armatures.new("FungalHive_Armature")
    arm_obj = bpy.data.objects.new("FungalHive_Armature", arm_data)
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

    add_bone("Bone_Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.25))
    add_bone("Bone_HiveBody", (0.0, 0.0, 0.12), (0.0, 0.0, 1.05), "Bone_Root")
    add_bone("Bone_MainCap", (0.0, 0.0, 1.04), (0.0, 0.0, 1.54), "Bone_HiveBody")
    add_bone("Bone_ReadyAssassin", (0.0, -0.33, 0.16), (0.0, -0.33, 0.45), "Bone_Root")

    bpy.ops.object.mode_set(mode="OBJECT")

    assignments = []
    for o in base_objs:
        assignments.append((o, "Bone_Root"))
    for o in body_objs:
        assignments.append((o, "Bone_HiveBody"))
    for o in cap_objs:
        assignments.append((o, "Bone_MainCap"))
    for o in ready_objs:
        assignments.append((o, "Bone_ReadyAssassin"))

    orig_centers = {o.name: zml.world_bbox_center(o) for o, _ in assignments}
    for obj, bone_name in assignments:
        bone_mat = arm_obj.matrix_world @ arm_obj.data.bones[bone_name].matrix_local
        world_m = obj.matrix_world.copy()
        obj.parent = arm_obj
        obj.parent_type = "BONE"
        obj.parent_bone = bone_name
        obj.matrix_parent_inverse = (bone_mat @ Matrix.Translation((0.0, arm_obj.data.bones[bone_name].length, 0.0))).inverted()
        obj.matrix_world = world_m

    bpy.context.view_layer.update()
    for obj, _ in assignments:
        drift = (zml.world_bbox_center(obj) - orig_centers[obj.name]).length
        if drift >= 0.001:
            raise RuntimeError(f"Bone parenting drift on {obj.name}: {drift:.6f}m")

    return arm_obj


def author_hive_animations(arm_obj):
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

    def set_scale(bname, s):
        pb = arm_obj.pose.bones[bname]
        pb.scale = Vector(s) if isinstance(s, (tuple, list)) else Vector((s, s, s))

    # 1. Idle (1..41): gentle hive breathing + coiled Shadowcap peeking side-to-side
    idle_act = bpy.data.actions.new("Idle")
    arm_obj.animation_data.action = idle_act
    for f in (1, 11, 21, 31, 41):
        ph = 2.0 * math.pi * ((f - 1) / 40.0)
        zml.reset_pose_bones(arm_obj)
        s = math.sin(ph)
        set_scale("Bone_HiveBody", (1.0 + 0.025 * s, 1.0 + 0.025 * s, 1.0 - 0.030 * s))
        set_rot_cap = 2.5 * math.cos(ph)
        set_world_rot("Bone_MainCap", (1.0, 0.0, 0.0), set_rot_cap)
        set_scale("Bone_MainCap", (1.0 - 0.015 * s, 1.0 - 0.015 * s, 1.0 + 0.03 * s))
        set_world_loc("Bone_ReadyAssassin", (0.012 * s, -0.008 * math.cos(ph), 0.010 * abs(s)))
        set_world_rot("Bone_ReadyAssassin", (0.0, 0.0, 1.0), 10.0 * s)
        zml.key_all_bones(arm_obj, f)
    zml.smooth_action_fcurves(idle_act)
    t_idle = arm_obj.animation_data.nla_tracks.new()
    t_idle.name = "Idle"
    t_idle.strips.new("Idle", 1, idle_act).name = "Idle"

    # 2. Launch (1..31): swell up -> slam impulse as Shadowcap dives out/down into ground -> recover empty
    launch_act = bpy.data.actions.new("Launch")
    arm_obj.animation_data.action = launch_act
    # Frame 1: Ready
    zml.reset_pose_bones(arm_obj)
    zml.key_all_bones(arm_obj, 1)
    # Frame 8: Inhale / spore charge swell
    zml.reset_pose_bones(arm_obj)
    set_scale("Bone_HiveBody", (1.08, 1.08, 0.90))
    set_world_rot("Bone_MainCap", (1.0, 0.0, 0.0), -6.5)
    set_world_loc("Bone_ReadyAssassin", (0.0, 0.035, 0.025))
    set_world_rot("Bone_ReadyAssassin", (1.0, 0.0, 0.0), -18.0)
    zml.key_all_bones(arm_obj, 8)
    # Frame 14: Explosive plunge + Shadowcap dives forward into lawn soil!
    zml.reset_pose_bones(arm_obj)
    set_scale("Bone_HiveBody", (1.14, 1.14, 0.80))
    set_world_rot("Bone_MainCap", (1.0, 0.0, 0.0), 11.0)
    set_world_loc("Bone_ReadyAssassin", (0.0, -0.46, -0.22))
    set_world_rot("Bone_ReadyAssassin", (1.0, 0.0, 0.0), 58.0)
    set_scale("Bone_ReadyAssassin", 0.65)
    zml.key_all_bones(arm_obj, 14)
    # Frame 19: Assassin fully underground (scale=0.001), hive rebounds up
    zml.reset_pose_bones(arm_obj)
    set_scale("Bone_HiveBody", (0.94, 0.94, 1.10))
    set_world_rot("Bone_MainCap", (1.0, 0.0, 0.0), -4.5)
    set_world_loc("Bone_ReadyAssassin", (0.0, -0.58, -0.40))
    set_scale("Bone_ReadyAssassin", 0.001)
    zml.key_all_bones(arm_obj, 19)
    # Frame 31: Settle empty
    zml.reset_pose_bones(arm_obj)
    set_scale("Bone_ReadyAssassin", 0.001)
    zml.key_all_bones(arm_obj, 31)
    zml.smooth_action_fcurves(launch_act)
    t_launch = arm_obj.animation_data.nla_tracks.new()
    t_launch.name = "Launch"
    t_launch.strips.new("Launch", 1, launch_act).name = "Launch"

    # 3. Recharging (1..41 loop): empty burrow, deeper spore-regrow breathing
    rech_act = bpy.data.actions.new("Recharging")
    arm_obj.animation_data.action = rech_act
    for f in (1, 11, 21, 31, 41):
        ph = 2.0 * math.pi * ((f - 1) / 40.0)
        s = math.sin(ph)
        zml.reset_pose_bones(arm_obj)
        set_scale("Bone_HiveBody", (1.0 + 0.035 * s, 1.0 + 0.035 * s, 1.0 - 0.040 * s))
        set_world_rot("Bone_MainCap", (1.0, 0.0, 0.0), 3.0 * math.cos(ph))
        set_scale("Bone_ReadyAssassin", 0.001)
        zml.key_all_bones(arm_obj, f)
    zml.smooth_action_fcurves(rech_act)
    t_rech = arm_obj.animation_data.nla_tracks.new()
    t_rech.name = "Recharging"
    t_rech.strips.new("Recharging", 1, rech_act).name = "Recharging"

    return [t_idle, t_launch, t_rech]


def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    fh_col = bpy.data.collections.new("FungalHive")
    studio_col = bpy.data.collections.new("Studio")
    scene.collection.children.link(fh_col)
    scene.collection.children.link(studio_col)

    tex = generate_fungal_hive_textures(TEXTURE_DIR)
    for fname in tex["files"]:
        shutil.copy2(os.path.join(TEXTURE_DIR, fname), os.path.join(UNITY_TEX_DIR, fname))

    cap_mat = zml.create_image_material(
        "FH_Cap_Mat",
        tex["cap"],
        roughness=0.58,
        specular=0.24,
        coat_weight=0.05,
        normal_img=tex["cap_norm"],
        normal_strength=0.72,
    )
    attach_emission_texture(cap_mat, tex["cap_em"], strength=2.6)

    body_mat = zml.create_image_material(
        "FH_Body_Mat",
        tex["body"],
        roughness=0.62,
        specular=0.26,
        sheen_weight=0.22,
        normal_img=tex["body_norm"],
        normal_strength=0.65,
        repeat_wrap=True,
    )

    gills_mat = zml.create_image_material(
        "FH_Gills_Mat",
        tex["gills"],
        roughness=0.58,
        specular=0.22,
        repeat_wrap=True,
    )

    soil_mat = zml.create_image_material(
        "FH_Soil_Mat",
        tex["soil"],
        roughness=0.86,
        specular=0.15,
        normal_img=tex["soil_norm"],
        normal_strength=0.85,
        repeat_wrap=True,
    )

    mats = {
        "cap": cap_mat,
        "body": body_mat,
        "gills": gills_mat,
        "soil": soil_mat,
        "arch": zml.create_solid_material("FH_Arch_Mat", "#573C6B", roughness=0.64, specular=0.24),
        "cyan_glow": zml.create_solid_material("FH_CyanGlow_Mat", "#28FFE4", roughness=0.14, specular=0.75, emission_hex="#20F5FF", emission_strength=3.4),
        "dark_interior": zml.create_solid_material("FH_DarkInterior_Mat", "#120B1F", roughness=0.78, specular=0.12),
        "pupil": zml.create_solid_material("FH_Pupil_Mat", "#0D1520", roughness=0.12, specular=0.85),
        "grass": zml.create_solid_material("FH_Grass_Mat", "#4C7D2C", roughness=0.66, specular=0.20),
    }

    base_objs = build_soil_roots_and_mycelium(fh_col, mats)
    body_objs = build_hive_body_burrow_face_shelves(fh_col, mats)
    cap_objs = build_main_cap_and_vents(fh_col, mats)
    ready_objs = build_coiled_mini_assassin(fh_col, mats)

    arm_obj = build_hive_rig(fh_col, base_objs, body_objs, cap_objs, ready_objs)
    tracks = author_hive_animations(arm_obj)
    t_idle, t_launch, t_rech = tracks

    for t in tracks:
        t.mute = True
    t_idle.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    hv, hp, ht, hmin, hmax = zml.collection_mesh_stats(fh_col)
    print(f"FUNGAL_HIVE_STATS: verts={hv} polys={hp} tris={ht} width={hmax.x-hmin.x:.3f}m depth={hmax.y-hmin.y:.3f}m min_z={hmin.z:.4f}m max_z={hmax.z:.3f}m")

    cam_obj, _ = zml.setup_preview_studio(studio_col)
    look_tgt = Vector((0.0, -0.05, 0.72))

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"SAVED_BLEND: {BLEND_PATH}")

    # Export FBX with all 3 NLA tracks
    arm_obj.animation_data.action = None
    for t in tracks:
        t.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()
    zml.export_rigged_fbx(fh_col, arm_obj, os.path.join(UNITY_MODEL_DIR, "FungalHive.fbx"))

    if "--skip-renders" in sys.argv:
        return

    # 1. 4-Angle Turnaround Sheet
    for t in tracks:
        t.mute = True
    t_idle.mute = False
    views = [
        ("front", (0.0, -2.95, 0.85), 1),
        ("three_quarter", (1.95, -2.35, 1.25), 11),
        ("side", (3.00, -0.05, 0.90), 1),
        ("back_three_quarter", (-1.95, 2.35, 1.25), 1),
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
    zml.stitch_grid_2x2(v_paths, "FungalHive_PreviewSheet", os.path.join(PREVIEW_DIR, "FungalHive_PreviewSheet.png"))

    # 2. Launch Sequence Strip (Ready -> Swell -> Dive Out -> Empty Recharging)
    zml.aim_camera(cam_obj, (1.45, -2.55, 1.10), look_tgt)
    strip_paths = []
    for label, track, fn in [
        ("idle_ready", t_idle, 1),
        ("charge_swell", t_launch, 8),
        ("dive_out", t_launch, 14),
        ("recharging_empty", t_rech, 1),
    ]:
        for tr in tracks:
            tr.mute = True
        track.mute = False
        scene.frame_set(fn)
        bpy.context.view_layer.update()
        out = os.path.join(PREVIEW_DIR, f"launch_{label}.png")
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        strip_paths.append(out)
    zml.stitch_strip(strip_paths, "FungalHive_Launch_Strip", os.path.join(PREVIEW_DIR, "FungalHive_Launch_Strip.png"))
    print("FUNGAL_HIVE_ALL_RENDERS_OK")


if __name__ == "__main__":
    main()
