"""
Build 8 stylized, low-poly 3D Arena obstacles in Blender 5.3.1:
  1. Obstacle_Rock
  2. Obstacle_Tree
  3. Obstacle_StonePillar
  4. Obstacle_FallenLog
  5. Obstacle_Crate
  6. Obstacle_Bush
  7. Obstacle_StoneWall
  8. Obstacle_HedgeWall
Each obstacle is grounded cleanly at Z=0, uses shared 512x512 procedural textures,
is saved inside BlenderSources/ArenaObstacles/ArenaObstacles.blend, exported
individually to Assets/Resources/Models/ArenaObstacles/Obstacle_<Name>.fbx, and
rendered into a 2x4 preview sheet for visual inspection.
"""

import math
import os
import random
import shutil
import sys
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector


# ---------------------------------------------------------------------------
# Paths & Constants
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
TEXTURE_DIR = os.path.join(SCRIPT_DIR, "textures")
PREVIEW_DIR = os.path.join(SCRIPT_DIR, "previews")
BLEND_PATH = os.path.join(SCRIPT_DIR, "ArenaObstacles.blend")

UNITY_OBS_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "ArenaObstacles")
UNITY_TEX_DIR = os.path.join(UNITY_OBS_DIR, "Textures")


def ensure_dirs():
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(UNITY_OBS_DIR, exist_ok=True)
    os.makedirs(UNITY_TEX_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Color & Procedural Textures (Pure NumPy -> Blender PNG)
# ---------------------------------------------------------------------------
def srgb_hex(hex_str: str):
    h = hex_str.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def srgb_to_linear_rgba(hex_str: str):
    r, g, b = srgb_hex(hex_str)
    lin = tuple(((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in (r, g, b))
    return (lin[0], lin[1], lin[2], 1.0)


def save_rgba_png(name: str, rgba: np.ndarray, filepath: str, colorspace: str = "sRGB") -> bpy.types.Image:
    h, w, _ = rgba.shape
    flipped = np.flipud(rgba).astype(np.float32)
    flat = np.ascontiguousarray(flipped).ravel()
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(flat)
    img.filepath_raw = filepath
    img.file_format = "PNG"
    img.save()
    return img


def build_palette_ramp(t: np.ndarray, stops):
    out = np.zeros(t.shape + (3,), dtype=np.float32)
    out[:] = np.array(srgb_hex(stops[0][1]), dtype=np.float32)
    for i in range(len(stops) - 1):
        p0, h0 = stops[i]
        p1, h1 = stops[i + 1]
        c0 = np.array(srgb_hex(h0), dtype=np.float32)
        c1 = np.array(srgb_hex(h1), dtype=np.float32)
        alpha = np.clip((t - p0) / max(p1 - p0, 1e-6), 0.0, 1.0)
        alpha = alpha * alpha * (3.0 - 2.0 * alpha)
        mask = t >= p0
        for ch in range(3):
            out[..., ch] = np.where(mask, c0[ch] * (1.0 - alpha) + c1[ch] * alpha, out[..., ch])
    return out


def periodic_noise(uu, vv, freq_u, freq_v, seed_phase=0.0):
    return (
        np.sin(2.0 * np.pi * freq_u * uu + seed_phase) * np.cos(2.0 * np.pi * freq_v * vv - 0.7 * seed_phase)
        + 0.5 * np.sin(2.0 * np.pi * (freq_u * 2.0) * uu - 1.3 * seed_phase + 2.0 * np.pi * freq_v * vv)
    ) / 1.5


def generate_textures():
    sz = 512
    lin = np.linspace(0.0, 1.0, sz, dtype=np.float32)
    uu, vv = np.meshgrid(lin, 1.0 - lin)

    # 1. Obs_Stone_BaseColor.png (weathered slate-limestone mottle)
    st_n = 0.5 + 0.25 * periodic_noise(uu, vv, 3, 3, 0.4) + 0.18 * periodic_noise(uu, vv, 7, 7, 1.9) + 0.07 * periodic_noise(uu, vv, 13, 13, 3.1)
    stone_t = np.clip(0.25 + 0.65 * st_n, 0.0, 1.0)
    stone_stops = [
        (0.00, "#50555E"),
        (0.35, "#6E747E"),
        (0.70, "#8E949E"),
        (1.00, "#B4BAC2"),
    ]
    stone_rgb = build_palette_ramp(stone_t, stone_stops)
    # Subtle warm weathered lichen blotches
    warm_blotch = np.clip(periodic_noise(uu, vv, 4, 4, 2.4) * 0.45 + 0.2, 0.0, 1.0)[..., None] * 0.14
    stone_rgb = stone_rgb * (1.0 - warm_blotch) + np.array(srgb_hex("#7C7A68"), dtype=np.float32) * warm_blotch
    stone_rgba = np.ones((sz, sz, 4), dtype=np.float32)
    stone_rgba[..., :3] = np.clip(stone_rgb, 0.0, 1.0)
    stone_img = save_rgba_png("Obs_Stone_BaseColor", stone_rgba, os.path.join(TEXTURE_DIR, "Obs_Stone_BaseColor.png"))

    # 2. Obs_Bark_BaseColor.png (grooved vertical bark)
    furrow = np.sin(2.0 * np.pi * 10.0 * uu + 1.4 * np.sin(2.0 * np.pi * 3.0 * vv))
    bark_t = np.clip(0.46 + 0.34 * furrow + 0.20 * periodic_noise(uu, vv, 5, 2, 1.1), 0.0, 1.0)
    bark_stops = [
        (0.00, "#382414"),
        (0.35, "#593B22"),
        (0.72, "#7A5433"),
        (1.00, "#966B44"),
    ]
    bark_rgba = np.ones((sz, sz, 4), dtype=np.float32)
    bark_rgba[..., :3] = build_palette_ramp(bark_t, bark_stops)
    bark_img = save_rgba_png("Obs_Bark_BaseColor", bark_rgba, os.path.join(TEXTURE_DIR, "Obs_Bark_BaseColor.png"))

    # 3. Obs_Wood_BaseColor.png (timber plank grain + subtle plank grooves)
    grain = np.sin(2.0 * np.pi * 2.0 * vv + 0.65 * np.sin(2.0 * np.pi * 12.0 * vv) + 1.2 * np.sin(2.0 * np.pi * 2.0 * uu))
    plank_seam = np.exp(-((np.sin(4.0 * np.pi * vv) / 0.06) ** 2))
    wood_t = np.clip(0.55 + 0.26 * grain + 0.14 * periodic_noise(uu, vv, 3, 6, 0.8), 0.0, 1.0)
    wood_stops = [
        (0.00, "#6E4620"),
        (0.40, "#9E6A36"),
        (0.78, "#C28B4E"),
        (1.00, "#D6A366"),
    ]
    wood_rgb = build_palette_ramp(wood_t, wood_stops)
    wood_rgb = wood_rgb * (1.0 - 0.35 * plank_seam[..., None]) + np.array(srgb_hex("#452A12"), dtype=np.float32) * (0.35 * plank_seam[..., None])
    wood_rgba = np.ones((sz, sz, 4), dtype=np.float32)
    wood_rgba[..., :3] = np.clip(wood_rgb, 0.0, 1.0)
    wood_img = save_rgba_png("Obs_Wood_BaseColor", wood_rgba, os.path.join(TEXTURE_DIR, "Obs_Wood_BaseColor.png"))

    # 4. Obs_Foliage_BaseColor.png (lush stylized leafy garden gradient)
    fol_n = 0.5 + 0.30 * periodic_noise(uu, vv, 4, 4, 0.7) + 0.20 * periodic_noise(uu, vv, 9, 9, 2.2)
    fol_t = np.clip(0.22 + 0.50 * vv + 0.28 * fol_n, 0.0, 1.0)
    fol_stops = [
        (0.00, "#1E4D22"),
        (0.38, "#337530"),
        (0.74, "#54A43F"),
        (1.00, "#7CCB53"),
    ]
    fol_rgba = np.ones((sz, sz, 4), dtype=np.float32)
    fol_rgba[..., :3] = build_palette_ramp(fol_t, fol_stops)
    foliage_img = save_rgba_png("Obs_Foliage_BaseColor", fol_rgba, os.path.join(TEXTURE_DIR, "Obs_Foliage_BaseColor.png"))

    # 5. Obs_Moss_BaseColor.png (velvety mossy green)
    moss_n = 0.5 + 0.32 * periodic_noise(uu, vv, 6, 6, 1.5) + 0.18 * periodic_noise(uu, vv, 14, 14, 0.3)
    moss_t = np.clip(0.25 + 0.65 * moss_n, 0.0, 1.0)
    moss_stops = [
        (0.00, "#2B5B24"),
        (0.45, "#4E8833"),
        (0.82, "#74B046"),
        (1.00, "#93CC5A"),
    ]
    moss_rgba = np.ones((sz, sz, 4), dtype=np.float32)
    moss_rgba[..., :3] = build_palette_ramp(moss_t, moss_stops)
    moss_img = save_rgba_png("Obs_Moss_BaseColor", moss_rgba, os.path.join(TEXTURE_DIR, "Obs_Moss_BaseColor.png"))

    for tex_name in (
        "Obs_Stone_BaseColor.png",
        "Obs_Bark_BaseColor.png",
        "Obs_Wood_BaseColor.png",
        "Obs_Foliage_BaseColor.png",
        "Obs_Moss_BaseColor.png",
    ):
        shutil.copy2(os.path.join(TEXTURE_DIR, tex_name), os.path.join(UNITY_TEX_DIR, tex_name))

    return stone_img, bark_img, wood_img, foliage_img, moss_img


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def create_image_material(name: str, img: bpy.types.Image, roughness: float, specular: float = 0.25):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "REPEAT"
    tex.location = (-320, 220)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def create_solid_material(name: str, hex_color: str, roughness: float, metallic: float = 0.0, specular: float = 0.35):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = srgb_to_linear_rgba(hex_color)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Specular IOR Level"].default_value = specular
    return mat


# ---------------------------------------------------------------------------
# UV-Safe Multi-Material Mesh Assembly Helpers
# ---------------------------------------------------------------------------
def assign_box_uvs(bm: bmesh.types.BMesh, uv_scale: float = 1.0):
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = ((co.x + 0.5) * uv_scale, (co.y + 0.5) * uv_scale)
            elif ax >= ay and ax >= az:
                loop[uv_layer].uv = ((co.y + 0.5) * uv_scale, co.z * uv_scale)
            else:
                loop[uv_layer].uv = ((co.x + 0.5) * uv_scale, co.z * uv_scale)


def add_box_to_bmesh(dst_bm: bmesh.types.BMesh, mat_index: int, size_xyz, center_xyz, rot_deg=(0, 0, 0), uv_scale=1.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size_xyz
    rot_m = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    scale_m = Matrix.Diagonal((sx, sy, sz, 1.0))
    trans_m = Matrix.Translation(Vector(center_xyz))
    bmesh.ops.transform(bm, matrix=trans_m @ rot_m @ scale_m, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    assign_box_uvs(bm, uv_scale=uv_scale)
    for f in bm.faces:
        f.material_index = mat_index
        f.smooth = False
    tmp = bpy.data.meshes.new("_tmp_box")
    bm.to_mesh(tmp)
    bm.free()
    dst_bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)


def add_icosphere_to_bmesh(
    dst_bm: bmesh.types.BMesh,
    mat_index: int,
    subdiv: int,
    scale_xyz,
    center_xyz,
    rot_deg=(0, 0, 0),
    noise_amp: float = 0.0,
    seed: int = 1,
    smooth: bool = True,
):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    rng = random.Random(seed)
    if noise_amp > 0.0:
        for v in bm.verts:
            d = v.co.normalized()
            harmonic = 1.0 + noise_amp * (
                0.6 * math.sin(d.x * 5.0 + seed) * math.cos(d.y * 4.5 - seed)
                + 0.4 * math.sin(d.z * 6.0 + seed * 1.7)
                + (rng.uniform(-0.35, 0.35))
            )
            v.co *= harmonic
    rot_m = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    scale_m = Matrix.Diagonal((scale_xyz[0], scale_xyz[1], scale_xyz[2], 1.0))
    trans_m = Matrix.Translation(Vector(center_xyz))
    bmesh.ops.transform(bm, matrix=trans_m @ rot_m @ scale_m, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    assign_box_uvs(bm, uv_scale=1.15)
    for f in bm.faces:
        f.material_index = mat_index
        f.smooth = smooth
    tmp = bpy.data.meshes.new("_tmp_ico")
    bm.to_mesh(tmp)
    bm.free()
    dst_bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)


def add_cylinder_to_bmesh(
    dst_bm: bmesh.types.BMesh,
    mat_index: int,
    segments: int,
    r_bot: float,
    r_top: float,
    height: float,
    center_xyz,
    rot_deg=(0, 0, 0),
    cap_mat_index: int = None,
    smooth: bool = True,
):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=r_bot,
        radius2=r_top,
        depth=height,
    )
    rot_m = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    trans_m = Matrix.Translation(Vector(center_xyz))
    bmesh.ops.transform(bm, matrix=trans_m @ rot_m, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    assign_box_uvs(bm, uv_scale=1.25)
    for f in bm.faces:
        is_cap = (len(f.verts) > 4)
        f.material_index = cap_mat_index if (cap_mat_index is not None and is_cap) else mat_index
        f.smooth = smooth and not is_cap
    tmp = bpy.data.meshes.new("_tmp_cyl")
    bm.to_mesh(tmp)
    bm.free()
    dst_bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)


def finalize_obstacle(name: str, bm: bmesh.types.BMesh, mats_list, collection):
    """Ground mesh at min_z=0 centered at (0,0) XY, append materials cleanly."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    min_z = min(zs)
    for v in bm.verts:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= min_z

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    for mat in mats_list:
        obj.data.materials.append(mat)
    collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 8 Stylized Arena Obstacle Builders
# ---------------------------------------------------------------------------
def build_rock(mats, col):
    stone_i, _, _, _, moss_i, _, _, _ = range(len(mats))
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    # Faceted angular main boulder + 2 shoulder rocks + velvety moss cap
    add_icosphere_to_bmesh(bm, stone_i, subdiv=2, scale_xyz=(0.48, 0.44, 0.45), center_xyz=(0.0, 0.0, 0.36), noise_amp=0.22, seed=11, smooth=False)
    add_icosphere_to_bmesh(bm, stone_i, subdiv=1, scale_xyz=(0.30, 0.28, 0.26), center_xyz=(-0.26, -0.14, 0.18), noise_amp=0.18, seed=23, smooth=False)
    add_icosphere_to_bmesh(bm, stone_i, subdiv=1, scale_xyz=(0.27, 0.28, 0.24), center_xyz=(0.25, 0.16, 0.17), noise_amp=0.18, seed=37, smooth=False)
    add_icosphere_to_bmesh(bm, moss_i, subdiv=1, scale_xyz=(0.30, 0.27, 0.12), center_xyz=(-0.03, 0.02, 0.72), rot_deg=(8, -10, 15), noise_amp=0.10, seed=41, smooth=True)
    return finalize_obstacle("Obstacle_Rock", bm, mats, col)


def build_tree(mats, col):
    stone_i, bark_i, _, foliage_i, _, _, _, _ = range(len(mats))
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    # Sturdy flared bark trunk + angled branch stub + 4 plump low-poly foliage canopy puffs
    add_cylinder_to_bmesh(bm, bark_i, segments=8, r_bot=0.20, r_top=0.11, height=0.56, center_xyz=(0.0, 0.0, 0.28), smooth=True)
    add_cylinder_to_bmesh(bm, bark_i, segments=6, r_bot=0.07, r_top=0.045, height=0.26, center_xyz=(0.14, -0.04, 0.42), rot_deg=(0, 48, -15), smooth=True)
    add_icosphere_to_bmesh(bm, foliage_i, subdiv=2, scale_xyz=(0.44, 0.42, 0.28), center_xyz=(0.0, 0.0, 0.66), noise_amp=0.10, seed=101, smooth=False)
    add_icosphere_to_bmesh(bm, foliage_i, subdiv=1, scale_xyz=(0.32, 0.30, 0.24), center_xyz=(-0.20, -0.14, 0.78), noise_amp=0.10, seed=102, smooth=False)
    add_icosphere_to_bmesh(bm, foliage_i, subdiv=1, scale_xyz=(0.31, 0.30, 0.24), center_xyz=(0.21, 0.12, 0.76), noise_amp=0.10, seed=103, smooth=False)
    add_icosphere_to_bmesh(bm, foliage_i, subdiv=1, scale_xyz=(0.28, 0.28, 0.22), center_xyz=(0.0, 0.02, 0.92), noise_amp=0.08, seed=104, smooth=False)
    return finalize_obstacle("Obstacle_Tree", bm, mats, col)


def build_stone_pillar(mats, col):
    stone_i, _, _, _, moss_i, _, _, _ = range(len(mats))
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    # Stepped plinth, chamfered octagonal column with mid-band collar, capstone, mossy tuft
    add_box_to_bmesh(bm, stone_i, (0.86, 0.86, 0.12), (0.0, 0.0, 0.06))
    add_box_to_bmesh(bm, stone_i, (0.72, 0.72, 0.10), (0.0, 0.0, 0.17))
    add_cylinder_to_bmesh(bm, stone_i, segments=8, r_bot=0.32, r_top=0.30, height=0.62, center_xyz=(0.0, 0.0, 0.53), rot_deg=(0, 0, 22.5), smooth=False)
    add_cylinder_to_bmesh(bm, stone_i, segments=8, r_bot=0.35, r_top=0.35, height=0.08, center_xyz=(0.0, 0.0, 0.52), rot_deg=(0, 0, 22.5), smooth=False)
    add_box_to_bmesh(bm, stone_i, (0.80, 0.80, 0.13), (0.0, 0.0, 0.90))
    add_icosphere_to_bmesh(bm, moss_i, subdiv=1, scale_xyz=(0.26, 0.24, 0.08), center_xyz=(-0.10, -0.10, 0.97), noise_amp=0.12, seed=55, smooth=True)
    return finalize_obstacle("Obstacle_StonePillar", bm, mats, col)


def build_fallen_log(mats, col):
    _, bark_i, _, _, moss_i, _, _, cut_i = range(len(mats))
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    # Horizontal log along X with lighter wood-cut end caps, side stub, and 2 moss cushions
    add_cylinder_to_bmesh(bm, bark_i, segments=10, r_bot=0.24, r_top=0.22, height=1.00, center_xyz=(0.0, 0.0, 0.23), rot_deg=(0, 90, 0), cap_mat_index=cut_i, smooth=True)
    add_cylinder_to_bmesh(bm, bark_i, segments=7, r_bot=0.095, r_top=0.068, height=0.26, center_xyz=(0.14, 0.10, 0.42), rot_deg=(28, -22, 0), cap_mat_index=cut_i, smooth=True)
    add_icosphere_to_bmesh(bm, moss_i, subdiv=1, scale_xyz=(0.22, 0.15, 0.075), center_xyz=(-0.18, -0.03, 0.44), noise_amp=0.14, seed=71, smooth=True)
    add_icosphere_to_bmesh(bm, moss_i, subdiv=1, scale_xyz=(0.16, 0.13, 0.065), center_xyz=(0.26, 0.04, 0.42), noise_amp=0.14, seed=72, smooth=True)
    return finalize_obstacle("Obstacle_FallenLog", bm, mats, col)


def build_crate(mats, col):
    _, _, wood_i, _, _, metal_i, _, _ = range(len(mats))
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    # Recessed inner wooden box + raised edge rails + diagonal cross braces + 8 dark iron corner caps
    add_box_to_bmesh(bm, wood_i, (0.86, 0.86, 0.86), (0.0, 0.0, 0.50))
    # Horizontal top/bottom rails
    for zc in (0.08, 0.92):
        add_box_to_bmesh(bm, wood_i, (0.98, 0.12, 0.12), (0.0, -0.44, zc))
        add_box_to_bmesh(bm, wood_i, (0.98, 0.12, 0.12), (0.0, +0.44, zc))
        add_box_to_bmesh(bm, wood_i, (0.12, 0.98, 0.12), (-0.44, 0.0, zc))
        add_box_to_bmesh(bm, wood_i, (0.12, 0.98, 0.12), (+0.44, 0.0, zc))
    # 4 vertical corner posts
    for sx in (-0.44, +0.44):
        for sy in (-0.44, +0.44):
            add_box_to_bmesh(bm, wood_i, (0.12, 0.12, 0.98), (sx, sy, 0.50))
    # 4 diagonal side braces
    add_box_to_bmesh(bm, wood_i, (0.92, 0.06, 0.10), (0.0, -0.45, 0.50), rot_deg=(0, 45, 0))
    add_box_to_bmesh(bm, wood_i, (0.92, 0.06, 0.10), (0.0, +0.45, 0.50), rot_deg=(0, -45, 0))
    add_box_to_bmesh(bm, wood_i, (0.06, 0.92, 0.10), (-0.45, 0.0, 0.50), rot_deg=(45, 0, 0))
    add_box_to_bmesh(bm, wood_i, (0.06, 0.92, 0.10), (+0.45, 0.0, 0.50), rot_deg=(-45, 0, 0))
    # 8 small metal corner brackets
    for sx in (-0.445, +0.445):
        for sy in (-0.445, +0.445):
            for sz in (0.075, 0.925):
                add_box_to_bmesh(bm, metal_i, (0.145, 0.145, 0.145), (sx, sy, sz))
    return finalize_obstacle("Obstacle_Crate", bm, mats, col)


def build_bush(mats, col):
    _, _, _, foliage_i, _, _, berry_i, _ = range(len(mats))
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    # 5 overlapping shrub puffs + 6 bright red berries
    puffs = [
        ((0.0, 0.0, 0.34), (0.44, 0.42, 0.34), 201),
        ((-0.24, -0.14, 0.24), (0.28, 0.27, 0.24), 202),
        ((+0.25, -0.10, 0.25), (0.29, 0.27, 0.24), 203),
        ((-0.14, +0.22, 0.26), (0.28, 0.28, 0.24), 204),
        ((+0.02, -0.02, 0.55), (0.31, 0.29, 0.24), 205),
    ]
    for c_pos, s_xyz, sd in puffs:
        add_icosphere_to_bmesh(bm, foliage_i, subdiv=1, scale_xyz=s_xyz, center_xyz=c_pos, noise_amp=0.14, seed=sd, smooth=False)

    berries = [
        (-0.18, -0.34, 0.36),
        (0.14, -0.32, 0.48),
        (0.32, -0.22, 0.30),
        (-0.08, -0.16, 0.68),
        (0.24, 0.22, 0.38),
        (-0.28, 0.18, 0.32),
    ]
    for bx, by, bz in berries:
        add_icosphere_to_bmesh(bm, berry_i, subdiv=1, scale_xyz=(0.048, 0.048, 0.048), center_xyz=(bx, by, bz), seed=300, smooth=True)
    return finalize_obstacle("Obstacle_Bush", bm, mats, col)


def build_stone_wall(mats, col):
    stone_i, _, _, _, moss_i, _, _, _ = range(len(mats))
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    # Rustic masonry wall spanning local X: base curb + staggered stone blocks + top capstone + moss tufts
    add_box_to_bmesh(bm, stone_i, (1.02, 0.68, 0.14), (0.0, 0.0, 0.07))
    # Row 1 (3 blocks)
    for idx, x in enumerate((-0.33, 0.0, 0.33)):
        dy = 0.02 if idx % 2 == 0 else -0.02
        add_box_to_bmesh(bm, stone_i, (0.31, 0.56 + (idx % 2) * 0.05, 0.28), (x, dy, 0.28))
    # Row 2 (2 wide + 2 end blocks)
    add_box_to_bmesh(bm, stone_i, (0.20, 0.58, 0.26), (-0.40, -0.015, 0.54))
    add_box_to_bmesh(bm, stone_i, (0.36, 0.54, 0.26), (-0.11, 0.02, 0.54))
    add_box_to_bmesh(bm, stone_i, (0.40, 0.58, 0.26), (+0.29, -0.015, 0.54))
    # Top capstone ledge
    add_box_to_bmesh(bm, stone_i, (1.04, 0.68, 0.14), (0.0, 0.0, 0.74))
    # Moss tufts
    add_icosphere_to_bmesh(bm, moss_i, subdiv=1, scale_xyz=(0.18, 0.14, 0.06), center_xyz=(-0.22, -0.06, 0.82), noise_amp=0.14, seed=81, smooth=True)
    add_icosphere_to_bmesh(bm, moss_i, subdiv=1, scale_xyz=(0.15, 0.13, 0.055), center_xyz=(0.24, 0.05, 0.82), noise_amp=0.14, seed=82, smooth=True)
    return finalize_obstacle("Obstacle_StoneWall", bm, mats, col)


def build_hedge_wall(mats, col):
    stone_i, bark_i, _, foliage_i, _, _, berry_i, _ = range(len(mats))
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    # Trimmed garden hedgerow spanning X: low stone planter curb + end wooden stakes + manicured hedge body + top leaf puffs
    add_box_to_bmesh(bm, stone_i, (1.02, 0.68, 0.16), (0.0, 0.0, 0.08))
    add_cylinder_to_bmesh(bm, bark_i, segments=6, r_bot=0.065, r_top=0.055, height=0.82, center_xyz=(-0.47, 0.0, 0.45), smooth=False)
    add_cylinder_to_bmesh(bm, bark_i, segments=6, r_bot=0.065, r_top=0.055, height=0.82, center_xyz=(+0.47, 0.0, 0.45), smooth=False)
    add_box_to_bmesh(bm, foliage_i, (0.90, 0.60, 0.62), (0.0, 0.0, 0.47))
    for idx, x in enumerate((-0.28, 0.0, +0.28)):
        add_icosphere_to_bmesh(bm, foliage_i, subdiv=1, scale_xyz=(0.22, 0.28, 0.18), center_xyz=(x, 0.0, 0.78), noise_amp=0.12, seed=90 + idx, smooth=False)
    for bx, by, bz in [(-0.24, -0.31, 0.56), (0.16, -0.31, 0.44), (-0.08, +0.31, 0.62)]:
        add_icosphere_to_bmesh(bm, berry_i, subdiv=1, scale_xyz=(0.04, 0.04, 0.04), center_xyz=(bx, by, bz), seed=310, smooth=True)
    return finalize_obstacle("Obstacle_HedgeWall", bm, mats, col)


# ---------------------------------------------------------------------------
# Preview Studio & 2x4 Grid Compositing
# ---------------------------------------------------------------------------
def setup_preview_studio(studio_col):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    try:
        scene.view_settings.view_transform = "Standard"
    except Exception:
        pass

    world = bpy.data.worlds.new("ObstaclePreviewWorld")
    scene.world = world
    bg_node = world.node_tree.nodes.get("Background")
    if bg_node:
        bg_node.inputs["Color"].default_value = srgb_to_linear_rgba("#1A211C")
        bg_node.inputs["Strength"].default_value = 0.65

    bm_disc = bmesh.new()
    bmesh.ops.create_cone(bm_disc, cap_ends=True, cap_tris=False, segments=32, radius1=0.95, radius2=0.95, depth=0.02)
    disc_mat = create_solid_material("PreviewFloorMat", "#141915", roughness=0.88)
    disc_obj = finalize_obstacle("Preview_FloorDisc", bm_disc, [disc_mat], studio_col)
    disc_obj.location = Vector((0.0, 0.0, -0.021))

    def add_area_light(name, loc, target_loc, energy, size, color_rgb):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color_rgb
        lobj = bpy.data.objects.new(name, ldata)
        studio_col.objects.link(lobj)
        lobj.location = Vector(loc)
        lobj.rotation_euler = (Vector(target_loc) - lobj.location).to_track_quat("-Z", "Y").to_euler()

    target = Vector((0.0, 0.0, 0.48))
    add_area_light("Obs_Key", (2.0, -2.3, 2.2), target, 145.0, 2.2, (1.0, 0.97, 0.92))
    add_area_light("Obs_Fill", (-2.0, -1.8, 1.5), target, 85.0, 2.4, (0.90, 0.96, 1.0))
    add_area_light("Obs_Rim", (-1.4, 2.2, 2.0), target, 115.0, 2.0, (1.0, 0.97, 0.90))

    cam_data = bpy.data.cameras.new("ObsPreviewCamera")
    cam_data.lens = 45.0
    cam_obj = bpy.data.objects.new("ObsPreviewCamera", cam_data)
    studio_col.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def read_png_rgba(filepath: str) -> np.ndarray:
    img = bpy.data.images.load(filepath)
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return np.flipud(buf.reshape((h, w, 4)))


def stitch_2x4_sheet(img_paths, out_path: str):
    imgs = [read_png_rgba(p) for p in img_paths]
    h, w, _ = imgs[0].shape
    sheet = np.zeros((h * 2, w * 4, 4), dtype=np.float32)
    for idx, img in enumerate(imgs):
        r = idx // 4
        c = idx % 4
        sheet[r * h : (r + 1) * h, c * w : (c + 1) * w] = img
    for c in range(1, 4):
        sheet[:, c * w - 2 : c * w + 2, :3] = 0.35
    sheet[h - 2 : h + 2, :, :3] = 0.35
    sheet[..., 3] = 1.0
    out_img = save_rgba_png("ArenaObstacles_PreviewSheet", sheet, out_path)
    bpy.data.images.remove(out_img)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    obs_col = bpy.data.collections.new("ArenaObstacles")
    scene.collection.children.link(obs_col)
    studio_col = bpy.data.collections.new("PreviewStudio")
    scene.collection.children.link(studio_col)

    stone_img, bark_img, wood_img, foliage_img, moss_img = generate_textures()

    mats = [
        create_image_material("OBS_Stone_Mat", stone_img, roughness=0.78, specular=0.20),
        create_image_material("OBS_Bark_Mat", bark_img, roughness=0.82, specular=0.18),
        create_image_material("OBS_Wood_Mat", wood_img, roughness=0.68, specular=0.25),
        create_image_material("OBS_Foliage_Mat", foliage_img, roughness=0.56, specular=0.22),
        create_image_material("OBS_Moss_Mat", moss_img, roughness=0.72, specular=0.18),
        create_solid_material("OBS_Metal_Mat", "#30353D", roughness=0.35, metallic=0.70, specular=0.60),
        create_solid_material("OBS_Berry_Mat", "#E8354E", roughness=0.25, specular=0.55),
        create_solid_material("OBS_WoodCut_Mat", "#D8B178", roughness=0.70, specular=0.20),
    ]

    builders = [
        build_rock,
        build_tree,
        build_stone_pillar,
        build_fallen_log,
        build_crate,
        build_bush,
        build_stone_wall,
        build_hedge_wall,
    ]

    built_objs = []
    for builder in builders:
        obj = builder(mats, obs_col)
        mesh = obj.data
        nv = len(mesh.vertices)
        np_c = len(mesh.polygons)
        nt_c = sum(max(1, len(p.vertices) - 2) for p in mesh.polygons)
        dims = tuple(round(d, 3) for d in obj.dimensions)
        print(f"OBSTACLE_STATS {obj.name}: verts={nv} polys={np_c} tris={nt_c} dims={dims}")
        built_objs.append(obj)

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"SAVED_BLEND: {BLEND_PATH}")

    # Export each obstacle individually to Assets/Resources/Models/ArenaObstacles/Obstacle_<Name>.fbx
    for obj in built_objs:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        fbx_path = os.path.join(UNITY_OBS_DIR, f"{obj.name}.fbx")
        bpy.ops.export_scene.fbx(
            filepath=fbx_path,
            use_selection=True,
            object_types={"MESH"},
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Z",
            axis_up="Y",
            bake_anim=False,
            path_mode="COPY",
            embed_textures=False,
        )
        print(f"EXPORTED_FBX: {fbx_path}")

    if "--skip-renders" in sys.argv:
        return

    # Hide all obstacles first, then unhide 1 at a time for clean pedestal showcase shots
    cam_obj = setup_preview_studio(studio_col)
    for obj in built_objs:
        obj.hide_render = True

    shot_paths = []
    for obj in built_objs:
        obj.hide_render = False
        center_z = 0.5 * obj.dimensions.z
        target = Vector((0.0, 0.0, center_z))
        cam_obj.location = Vector((1.55, -1.75, center_z + 0.72))
        cam_obj.rotation_euler = (target - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
        out_png = os.path.join(PREVIEW_DIR, f"{obj.name}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        shot_paths.append(out_png)
        obj.hide_render = True
        print(f"RENDERED: {out_png}")

    for obj in built_objs:
        obj.hide_render = False

    sheet_path = os.path.join(PREVIEW_DIR, "ArenaObstacles_PreviewSheet.png")
    stitch_2x4_sheet(shot_paths, sheet_path)
    print(f"OBSTACLES_PREVIEW_SHEET: {sheet_path}")


if __name__ == "__main__":
    main()
