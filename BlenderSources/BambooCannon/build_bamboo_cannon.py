"""
Build the 2-tile Titan plant Bamboo Cannon (PlantType.BambooCannon) plus its
dedicated 3D attack & POV models in Blender 5.3.1:
- Titan Bamboo Cannon character (grounded Z=0, facing -Y forward) with sculpted
  3-segment culm, flared brass muzzle & hoops, mossy A-frame siege carriage,
  smoothly recessed fierce eyes + furrowed brows, leaf clusters, rear roots,
  curved burning fuse, and muzzle blast flash.
- 4 NLA animations (24 fps): Idle, WalkStomp, AttackSlug, AttackMortar.
- 4 companion 3D attack / POV FBX assets: BambooSlug, BambooMortarShell,
  BambooBlastModel, and BambooCannon_Pov.
- Saves BambooCannon.blend under BlenderSources/BambooCannon/, copies PNGs &
  exports all 5 FBXs into Assets/Resources/Models/BambooCannon/, and renders
  4 preview sheets under BlenderSources/BambooCannon/previews/.
"""

import math
import os
import shutil
import sys
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector


# ---------------------------------------------------------------------------
# Paths & Key Proportions
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
TEXTURE_DIR = os.path.join(SCRIPT_DIR, "textures")
PREVIEW_DIR = os.path.join(SCRIPT_DIR, "previews")
BLEND_PATH = os.path.join(SCRIPT_DIR, "BambooCannon.blend")

UNITY_MODEL_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "BambooCannon")
UNITY_TEX_DIR = os.path.join(UNITY_MODEL_DIR, "Textures")

BARREL_Y_BACK = 1.05
BARREL_Y_FRONT = -1.26
BARREL_CENTER_Z = 0.94
BARREL_PIVOT_WORLD = Vector((0.0, -0.02, BARREL_CENTER_Z))
MUZZLE_WORLD = Vector((0.0, BARREL_Y_FRONT - 0.06, BARREL_CENTER_Z))


def ensure_dirs():
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(UNITY_MODEL_DIR, exist_ok=True)
    os.makedirs(UNITY_TEX_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Texture Generation (Pure NumPy -> PNG)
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


def generate_textures():
    # 1. Bamboo Barrel BaseColor (1024x1024): v=0 rear breech -> v=1 front muzzle; u=0 bottom seam -> u=0.5 top crown
    size = 1024
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(1.0, 0.0, size, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # Top-light shading around barrel circumference (u=0.5 top bright emerald, u=0/1 shaded olive belly)
    top_weight = 0.5 - 0.5 * np.cos(uu * 2.0 * np.pi)
    front_weight = np.clip(vv, 0.0, 1.0)
    tone = np.clip(0.62 * top_weight + 0.30 * front_weight + 0.08, 0.0, 1.0)

    barrel_stops = [
        (0.00, "#0F4622"),  # Deep belly emerald
        (0.32, "#197538"),  # Lush mid bamboo green
        (0.68, "#269E45"),  # Vibrant Titan bamboo green
        (0.92, "#46C456"),  # Bright crown highlight
        (1.00, "#66DE6B"),  # Sunny crest sheen
    ]
    barrel_rgb = build_palette_ramp(tone, barrel_stops)

    # Subtle vertical-along-barrel bamboo fiber striations
    fiber = (
        0.55 * np.sin(uu * 88.0 * np.pi)
        + 0.30 * np.sin(uu * 190.0 * np.pi + 1.2)
        + 0.15 * np.cos(vv * 32.0 * np.pi)
    )
    barrel_rgb = np.clip(barrel_rgb + 0.024 * fiber[..., None], 0.0, 1.0)

    # Pale sage bamboo node bands at segment dividers
    for nv, width in [(0.34, 0.022), (0.68, 0.022), (0.04, 0.026)]:
        band = np.exp(-((vv - nv) / width) ** 2)
        rim = np.exp(-((np.abs(vv - nv) - width * 0.85) / (width * 0.45)) ** 2)
        band_col = np.array(srgb_hex("#7FE672"), dtype=np.float32)
        dark_col = np.array(srgb_hex("#0D3B1A"), dtype=np.float32)
        barrel_rgb = barrel_rgb * (1.0 - 0.36 * band[..., None]) + band_col * (0.36 * band[..., None])
        barrel_rgb = barrel_rgb * (1.0 - 0.28 * rim[..., None]) + dark_col * (0.28 * rim[..., None])

    barrel_rgba = np.ones((size, size, 4), dtype=np.float32)
    barrel_rgba[..., :3] = barrel_rgb
    barrel_img = save_rgba_png(
        "BambooCannon_Barrel_BaseColor",
        barrel_rgba,
        os.path.join(TEXTURE_DIR, "BambooCannon_Barrel_BaseColor.png"),
    )

    # 2. Mossy Siege Carriage Wood (512x512)
    s5 = 512
    u5 = np.linspace(0.0, 1.0, s5, dtype=np.float32)
    v5 = np.linspace(1.0, 0.0, s5, dtype=np.float32)
    uu5, vv5 = np.meshgrid(u5, v5)

    wood_wave = 0.5 + 0.5 * np.sin(uu5 * 22.0 * np.pi + 1.4 * np.sin(vv5 * 9.0 * np.pi))
    wood_t = np.clip(0.55 * vv5 + 0.45 * wood_wave, 0.0, 1.0)
    wood_rgb = build_palette_ramp(
        wood_t,
        [
            (0.00, "#3D2A13"),
            (0.42, "#5E431D"),
            (0.76, "#7A5826"),
            (1.00, "#916B30"),
        ],
    )
    # Paint lush organic moss patches onto upper carriage sections
    moss_field = (
        np.sin(uu5 * 9.0 * np.pi + 0.4) * np.cos(vv5 * 7.5 * np.pi - 0.3)
        + 0.45 * np.cos(uu5 * 19.0 * np.pi - vv5 * 14.0 * np.pi)
    )
    moss_mask = np.clip((moss_field - 0.24) * 3.2, 0.0, 1.0) * np.clip((vv5 - 0.28) * 2.1, 0.0, 1.0)
    moss_col = np.array(srgb_hex("#499E30"), dtype=np.float32)
    wood_rgb = wood_rgb * (1.0 - 0.85 * moss_mask[..., None]) + moss_col * (0.85 * moss_mask[..., None])
    wood_rgba = np.ones((s5, s5, 4), dtype=np.float32)
    wood_rgba[..., :3] = wood_rgb
    wood_img = save_rgba_png(
        "BambooCannon_Wood_BaseColor",
        wood_rgba,
        os.path.join(TEXTURE_DIR, "BambooCannon_Wood_BaseColor.png"),
    )

    # 3. Brushed Golden Brass Trim (512x512)
    brass_t = np.clip(
        0.55 * (1.0 - np.abs(vv5 - 0.5) * 1.8) + 0.30 * (0.5 + 0.5 * np.cos(uu5 * 2.0 * np.pi)) + 0.15,
        0.0,
        1.0,
    )
    brass_rgb = build_palette_ramp(
        brass_t,
        [
            (0.00, "#75460B"),
            (0.32, "#B87817"),
            (0.68, "#ECA728"),
            (0.92, "#FFCF4C"),
            (1.00, "#FFE584"),
        ],
    )
    # Subtle brushed grain
    brush = np.sin(uu5 * 130.0 * np.pi) * 0.5 + np.cos(vv5 * 70.0 * np.pi) * 0.5
    brass_rgb = np.clip(brass_rgb + 0.018 * brush[..., None], 0.0, 1.0)
    brass_rgba = np.ones((s5, s5, 4), dtype=np.float32)
    brass_rgba[..., :3] = brass_rgb
    brass_img = save_rgba_png(
        "BambooCannon_Metal_BaseColor",
        brass_rgba,
        os.path.join(TEXTURE_DIR, "BambooCannon_Metal_BaseColor.png"),
    )

    # 4. Foliage / Leaves BaseColor (512x512)
    midrib = np.exp(-((uu5 - 0.5) / 0.04) ** 2)
    vein = np.exp(-((np.sin((vv5 - np.abs(uu5 - 0.5) * 0.7) * 18.0 * np.pi)) / 0.35) ** 2)
    fol_t = np.clip(0.75 * vv5 + 0.25 * (1.0 - np.abs(uu5 - 0.5) * 1.4), 0.0, 1.0)
    fol_rgb = build_palette_ramp(
        fol_t,
        [
            (0.00, "#1D6B22"),
            (0.45, "#37A62E"),
            (0.82, "#63D13A"),
            (1.00, "#97EE54"),
        ],
    )
    fol_rgb = np.clip(fol_rgb + 0.07 * midrib[..., None] + 0.03 * vein[..., None], 0.0, 1.0)
    fol_rgba = np.ones((s5, s5, 4), dtype=np.float32)
    fol_rgba[..., :3] = fol_rgb
    fol_img = save_rgba_png(
        "BambooCannon_Foliage_BaseColor",
        fol_rgba,
        os.path.join(TEXTURE_DIR, "BambooCannon_Foliage_BaseColor.png"),
    )

    # 5. Fierce Warrior Eye BaseColor (512x512)
    ex = (uu5 - 0.5) * 2.0
    ey = (vv5 - 0.5) * 2.0
    er = np.hypot(ex, ey)
    # Fierce forward-staring warrior pupil (+ex maps forward toward muzzle -Y)
    px = ex - 0.11
    py = ey - 0.02
    pr = np.hypot(px, py)

    sclera = np.array(srgb_hex("#F3F7E4"), dtype=np.float32)
    sclera_rim = np.array(srgb_hex("#BAC7A2"), dtype=np.float32)
    iris_outer = np.array(srgb_hex("#1D4B16"), dtype=np.float32)
    iris_inner = np.array(srgb_hex("#4E9A28"), dtype=np.float32)
    pupil_col = np.array(srgb_hex("#0D120C"), dtype=np.float32)

    rim_shade = np.clip((er - 0.65) / 0.35, 0.0, 1.0) ** 1.4
    eye_rgb = sclera * (1.0 - 0.45 * rim_shade[..., None]) + sclera_rim * (0.45 * rim_shade[..., None])

    iris_mask = 1.0 - np.clip((pr - 0.46) / 0.03, 0.0, 1.0)
    iris_grad = np.clip((pr - 0.24) / 0.22, 0.0, 1.0)
    iris_col = iris_inner * (1.0 - iris_grad[..., None]) + iris_outer * iris_grad[..., None]
    eye_rgb = eye_rgb * (1.0 - iris_mask[..., None]) + iris_col * iris_mask[..., None]

    pupil_mask = 1.0 - np.clip((pr - 0.25) / 0.025, 0.0, 1.0)
    eye_rgb = eye_rgb * (1.0 - pupil_mask[..., None]) + pupil_col * pupil_mask[..., None]

    # Sharp specular highlights (large top-right + tiny secondary)
    hl1 = 1.0 - np.clip((np.hypot(ex - 0.16, ey - 0.20) - 0.105) / 0.02, 0.0, 1.0)
    hl2 = 1.0 - np.clip((np.hypot(ex + 0.12, ey + 0.14) - 0.048) / 0.015, 0.0, 1.0)
    hl = np.clip(hl1 + hl2 * 0.85, 0.0, 1.0)
    eye_rgb = eye_rgb * (1.0 - hl[..., None]) + np.array([1.0, 1.0, 1.0], dtype=np.float32) * hl[..., None]

    eye_rgba = np.ones((s5, s5, 4), dtype=np.float32)
    eye_rgba[..., :3] = eye_rgb
    eye_img = save_rgba_png(
        "BambooCannon_Eye_BaseColor",
        eye_rgba,
        os.path.join(TEXTURE_DIR, "BambooCannon_Eye_BaseColor.png"),
    )

    return {
        "barrel": barrel_img,
        "wood": wood_img,
        "brass": brass_img,
        "foliage": fol_img,
        "eye": eye_img,
    }


# ---------------------------------------------------------------------------
# Materials (Cycles Principled BSDF)
# ---------------------------------------------------------------------------
def create_image_material(name: str, img: bpy.types.Image, roughness: float, specular: float = 0.35, metallic: float = 0.0, subsurface: float = 0.0, coat_weight: float = 0.0):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Coat Weight"].default_value = coat_weight
    if subsurface > 0.0:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface
        bsdf.inputs["Subsurface Scale"].default_value = 0.025

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "EXTEND"
    tex.location = (-320, 220)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def create_solid_material(name: str, hex_color: str, roughness: float, specular: float = 0.45, coat_weight: float = 0.0, emission_hex: str = None, emission_strength: float = 0.0):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = srgb_to_linear_rgba(hex_color)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Coat Weight"].default_value = coat_weight
    if emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = srgb_to_linear_rgba(emission_hex or hex_color)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


# ---------------------------------------------------------------------------
# Mesh Helpers
# ---------------------------------------------------------------------------
def finalize_bmesh_object(name: str, bm: bmesh.types.BMesh, collection, material, location=(0, 0, 0), rot_deg=(0, 0, 0), smooth=True):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(material)
    collection.objects.link(obj)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
    return obj


def merge_bmesh(dst: bmesh.types.BMesh, src: bmesh.types.BMesh):
    src_uv = src.loops.layers.uv.active
    dst_uv = dst.loops.layers.uv.active or dst.loops.layers.uv.new("UVMap")
    v_map = {}
    for v in src.verts:
        v_map[v] = dst.verts.new(v.co)
    for f in src.faces:
        nf = dst.faces.new([v_map[v] for v in f.verts])
        if src_uv and dst_uv:
            for nl, ol in zip(nf.loops, f.loops):
                nl[dst_uv].uv = ol[src_uv].uv
    src.free()


def eval_catmull_rom(pts, t: float) -> Vector:
    n = len(pts) - 1
    scaled = max(0.0, min(1.0, t)) * n
    idx = min(int(scaled), n - 1)
    u = scaled - idx
    p0 = pts[max(idx - 1, 0)]
    p1 = pts[idx]
    p2 = pts[min(idx + 1, n)]
    p3 = pts[min(idx + 2, n)]
    u2 = u * u
    u3 = u2 * u
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * u
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
    )


def build_tube_along_points(pts, radii, n_seg: int = 10, cap_ends: bool = True):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rings = []
    n_pts = len(pts)

    for i, (p, r) in enumerate(zip(pts, radii)):
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(n_pts - 1, i + 1)]
        tang = (p_next - p_prev).normalized()
        ref = Vector((0.0, -1.0, 0.0))
        if abs(tang.dot(ref)) > 0.94:
            ref = Vector((1.0, 0.0, 0.0))
        side = tang.cross(ref).normalized()
        front = side.cross(tang).normalized()

        t_v = i / max(1, n_pts - 1)
        ring = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            v = bm.verts.new(p + (math.cos(ang) * side + math.sin(ang) * front) * r)
            ring.append((v, j / n_seg, t_v))
        rings.append(ring)

    for i in range(n_pts - 1):
        ra = rings[i]
        rb = rings[i + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            va0, ua0, va_t = ra[j]
            va1, ua1, _ = ra[nj]
            vb0, ub0, vb_t = rb[j]
            vb1, ub1, _ = rb[nj]
            u1_fix = 1.0 if nj == 0 else ua1
            f = bm.faces.new((va0, va1, vb1, vb0))
            for loop, uv in zip(f.loops, [(ua0, va_t), (u1_fix, va_t), (u1_fix, vb_t), (ua0, vb_t)]):
                loop[uv_layer].uv = uv

    if cap_ends:
        c0 = bm.verts.new(pts[0])
        c1 = bm.verts.new(pts[-1])
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f0 = bm.faces.new((c0, rings[0][nj][0], rings[0][j][0]))
            for loop in f0.loops:
                loop[uv_layer].uv = (0.5, 0.05)
            f1 = bm.faces.new((c1, rings[-1][j][0], rings[-1][nj][0]))
            for loop in f1.loops:
                loop[uv_layer].uv = (0.5, 0.95)
    return bm


def make_bamboo_leaf_bm(length: float = 0.36, width: float = 0.14, arch_z: float = 0.07, camber: float = 0.025, n_len: int = 5) -> bmesh.types.BMesh:
    """Create a pointed, cambered bamboo leaf mesh growing along local +Y, base at origin."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    rows = []
    for i in range(n_len):
        t = (i + 0.5) / n_len
        if i == 0:
            t = 0.08
        y = t * length
        # Sharp bamboo lance shape: slim base -> widest at 35% -> tapered needle tip
        w = width * (math.sin(math.pi * (t ** 0.72)) ** 0.78) * (1.0 - 0.18 * t)
        w = max(w, 0.012)
        z_curve = arch_z * math.sin(math.pi * t) - camber * (t ** 2.2)

        v_l = bm.verts.new(Vector((-w, y, z_curve - 0.012 * (1.0 - t))))
        v_m = bm.verts.new(Vector((0.0, y, z_curve + 0.014)))
        v_r = bm.verts.new(Vector((w, y, z_curve - 0.012 * (1.0 - t))))
        rows.append((t, v_l, v_m, v_r))

    v_base = bm.verts.new(Vector((0.0, 0.0, 0.0)))
    v_tip = bm.verts.new(Vector((0.0, length, -camber * 1.15)))

    # Base fan
    t0, l0, m0, r0 = rows[0]
    f_bl = bm.faces.new((v_base, m0, l0))
    f_br = bm.faces.new((v_base, r0, m0))
    for loop, uv in zip(f_bl.loops, [(0.5, 0.0), (0.5, t0), (0.05, t0)]):
        loop[uv_layer].uv = uv
    for loop, uv in zip(f_br.loops, [(0.5, 0.0), (0.95, t0), (0.5, t0)]):
        loop[uv_layer].uv = uv

    for idx in range(len(rows) - 1):
        ta, la, ma, ra = rows[idx]
        tb, lb, mb, rb = rows[idx + 1]
        fl = bm.faces.new((la, ma, mb, lb))
        fr = bm.faces.new((ma, ra, rb, mb))
        for loop, uv in zip(fl.loops, [(0.05, ta), (0.5, ta), (0.5, tb), (0.05, tb)]):
            loop[uv_layer].uv = uv
        for loop, uv in zip(fr.loops, [(0.5, ta), (0.95, ta), (0.95, tb), (0.5, tb)]):
            loop[uv_layer].uv = uv

    tl, ll, ml, rl = rows[-1]
    f_tl = bm.faces.new((ll, ml, v_tip))
    f_tr = bm.faces.new((ml, rl, v_tip))
    for loop, uv in zip(f_tl.loops, [(0.05, tl), (0.5, tl), (0.5, 1.0)]):
        loop[uv_layer].uv = uv
    for loop, uv in zip(f_tr.loops, [(0.5, tl), (0.95, tl), (0.5, 1.0)]):
        loop[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def make_beveled_box_bm(size_xyz, uv_margin=0.08) -> bmesh.types.BMesh:
    sx, sy, sz = size_xyz
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(sx, sy, sz) * 0.14, segments=1, affect="EDGES")
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for loop in f.loops:
            p = loop.vert.co
            u = 0.5 + (p.x / max(sx, 1e-4)) * (0.5 - uv_margin)
            v = 0.5 + ((p.y + p.z * 0.65) / max(sy + sz, 1e-4)) * (0.5 - uv_margin)
            loop[uv_layer].uv = (max(0.02, min(0.98, u)), max(0.02, min(0.98, v)))
    return bm


def make_ring_collar_bm(y_center: float, length: float, r_outer_b: float, r_outer_f: float, r_inner: float, n_seg: int = 24, v_mid: float = 0.5, include_rivets: bool = True, rivet_count: int = 8) -> bmesh.types.BMesh:
    """Build a thick hollow ring collar oriented along Y around BARREL_CENTER_Z."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    y0 = y_center + length * 0.5
    y1 = y_center - length * 0.5

    outer_b, outer_f, inner_b, inner_f = [], [], [], []
    for j in range(n_seg):
        ang = (2.0 * math.pi * j) / n_seg - math.pi * 0.5
        ca, sa = math.cos(ang), math.sin(ang)
        outer_b.append(bm.verts.new(Vector((ca * r_outer_b, y0, BARREL_CENTER_Z + sa * r_outer_b))))
        outer_f.append(bm.verts.new(Vector((ca * r_outer_f, y1, BARREL_CENTER_Z + sa * r_outer_f))))
        inner_b.append(bm.verts.new(Vector((ca * r_inner, y0, BARREL_CENTER_Z + sa * r_inner))))
        inner_f.append(bm.verts.new(Vector((ca * r_inner, y1, BARREL_CENTER_Z + sa * r_inner))))

    for j in range(n_seg):
        nj = (j + 1) % n_seg
        u0, u1 = j / n_seg, (j + 1) / n_seg
        # Outer cylinder
        fo = bm.faces.new((outer_b[j], outer_b[nj], outer_f[nj], outer_f[j]))
        for lp, uv in zip(fo.loops, [(u0, v_mid - 0.12), (u1, v_mid - 0.12), (u1, v_mid + 0.12), (u0, v_mid + 0.12)]):
            lp[uv_layer].uv = uv
        # Inner cylinder
        fi = bm.faces.new((inner_f[j], inner_f[nj], inner_b[nj], inner_b[j]))
        for lp in fi.loops:
            lp[uv_layer].uv = (u0, 0.25)
        # Front cap
        ff = bm.faces.new((outer_f[j], outer_f[nj], inner_f[nj], inner_f[j]))
        for lp, uv in zip(ff.loops, [(u0, 0.80), (u1, 0.80), (u1, 0.65), (u0, 0.65)]):
            lp[uv_layer].uv = uv
        # Back cap
        fb = bm.faces.new((inner_b[j], inner_b[nj], outer_b[nj], outer_b[j]))
        for lp, uv in zip(fb.loops, [(u0, 0.35), (u1, 0.35), (u1, 0.20), (u0, 0.20)]):
            lp[uv_layer].uv = uv

    if include_rivets:
        r_mid = 0.5 * (r_outer_b + r_outer_f) + 0.012
        for k in range(rivet_count):
            ang = (2.0 * math.pi * (k + 0.5)) / rivet_count
            ca, sa = math.cos(ang), math.sin(ang)
            bm_r = bmesh.new()
            bmesh.ops.create_icosphere(bm_r, subdivisions=1, radius=0.026)
            for v in bm_r.verts:
                v.co += Vector((ca * r_mid, y_center, BARREL_CENTER_Z + sa * r_mid))
            ru = bm_r.loops.layers.uv.new("UVMap")
            for f in bm_r.faces:
                for lp in f.loops:
                    lp[ru].uv = (0.5, 0.85)
            merge_bmesh(bm, bm_r)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def make_flame_bm(radius_xy: float, height_z: float, tip_lean_y: float = 0.06, center=(0, 0, 0)) -> bmesh.types.BMesh:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=7, radius=1.0)
    cx, cy, cz = center
    for v in bm.verts:
        # Map z in [-1, 1] -> t in [0, 1] for crisp teardrop silhouette
        t = (v.co.z + 1.0) * 0.5
        radial = (1.0 - 0.78 * (t ** 1.65)) * radius_xy
        # Asymmetric S-flame curl
        wy = math.sin(t * math.pi * 1.15) * tip_lean_y
        v.co = Vector((
            cx + v.co.x * radial,
            cy + v.co.y * radial + wy,
            cz + t * height_z,
        ))
    for f in bm.faces:
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------------------------
# Build Titan Bamboo Cannon Character
# ---------------------------------------------------------------------------
def build_barrel_and_eyes(col, mats):
    """
    Build 3-segment sculpted barrel with smooth orbital eye sockets, dark bore,
    flared brass muzzle collar, mid-barrel brass hoops, eyes, and furrowed brows.
    Returns (objects_dict, barrel_verts_world, eye_centers_world)
    """
    barrel_mat = mats["barrel"]
    brass_mat = mats["brass"]
    bore_mat = mats["bore"]
    eye_mat = mats["eye"]
    brow_mat = mats["brow"]

    # Barrel profile along Y from +1.05 (rear) to -1.26 (flared muzzle)
    # 20 axial slices for crisp bamboo segment ridges & flared cannon bell
    y_slices = [
        (1.05, 0.34),
        (0.95, 0.42),
        (0.75, 0.415),
        (0.55, 0.410),
        (0.40, 0.445),  # Rear node ridge peak
        (0.32, 0.412),
        (0.15, 0.415),
        (-0.08, 0.422),
        (-0.30, 0.428),
        (-0.44, 0.460),  # Mid node ridge peak
        (-0.52, 0.432),
        (-0.68, 0.440),
        (-0.84, 0.446),
        (-0.98, 0.452),
        (-1.10, 0.468),
        (-1.18, 0.505),
        (-1.26, 0.542),  # Flared cannon muzzle lip
    ]
    n_seg = 24

    # Fierce eye socket anchors on the front bamboo cheeks (visible in front-3/4 AND side views)
    eye_left_anchor = Vector((-0.415, -0.80, BARREL_CENTER_Z + 0.135))
    eye_right_anchor = Vector((0.415, -0.80, BARREL_CENTER_Z + 0.135))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rings = []

    for yi, (yv, rv) in enumerate(y_slices):
        v_coord = 1.0 - (yv - BARREL_Y_FRONT) / (BARREL_Y_BACK - BARREL_Y_FRONT)
        ring = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg - math.pi * 0.5  # j=0 is bottom belly (0, y, -r)
            ca, sa = math.cos(ang), math.sin(ang)
            p = Vector((ca * rv, yv, BARREL_CENTER_Z + sa * rv))

            # Smooth orbital socket indentation so eyes nestle cleanly into the front cheeks
            for anchor in (eye_left_anchor, eye_right_anchor):
                d_socket = (p - anchor).length
                if d_socket < 0.27:
                    indent = 0.044 * math.exp(-((d_socket / 0.135) ** 2))
                    normal_rad = Vector((ca, 0.0, sa)).normalized()
                    p -= normal_rad * indent

            v = bm.verts.new(p)
            ring.append((v, j / n_seg, v_coord))
        rings.append(ring)

    for yi in range(len(y_slices) - 1):
        ra = rings[yi]
        rb = rings[yi + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            va0, ua0, va_t = ra[j]
            va1, ua1, _ = ra[nj]
            vb0, ub0, vb_t = rb[j]
            vb1, ub1, _ = rb[nj]
            u1_fix = 1.0 if nj == 0 else ua1
            f = bm.faces.new((va0, va1, vb1, vb0))
            for lp, uv in zip(f.loops, [(ua0, va_t), (u1_fix, va_t), (u1_fix, vb_t), (ua0, vb_t)]):
                lp[uv_layer].uv = uv

    # Hollow recessed muzzle lip inward at front (-1.26 -> -0.82 bore)
    lip_in_ring = []
    deep_ring = []
    for j in range(n_seg):
        ang = (2.0 * math.pi * j) / n_seg - math.pi * 0.5
        ca, sa = math.cos(ang), math.sin(ang)
        lip_in_ring.append(bm.verts.new(Vector((ca * 0.385, -1.24, BARREL_CENTER_Z + sa * 0.385))))
        deep_ring.append(bm.verts.new(Vector((ca * 0.350, -0.78, BARREL_CENTER_Z + sa * 0.350))))

    front_outer = rings[-1]
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f1 = bm.faces.new((front_outer[j][0], front_outer[nj][0], lip_in_ring[nj], lip_in_ring[j]))
        for lp in f1.loops:
            lp[uv_layer].uv = (0.5, 0.85)
        f2 = bm.faces.new((lip_in_ring[j], lip_in_ring[nj], deep_ring[nj], deep_ring[j]))
        for lp in f2.loops:
            lp[uv_layer].uv = (0.15, 0.10)

    # Close rear breech cap cleanly
    rear_c = bm.verts.new(Vector((0.0, BARREL_Y_BACK, BARREL_CENTER_Z)))
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        fb = bm.faces.new((rear_c, rings[0][nj][0], rings[0][j][0]))
        for lp in fb.loops:
            lp[uv_layer].uv = (0.15, 0.05)

    # Save barrel vertex positions for socket clearance measurement
    barrel_obj = finalize_bmesh_object("BC_Barrel", bm, col, barrel_mat)

    # Recessed dark inner bore plug & shadow throat
    bm_bore = bmesh.new()
    bmesh.ops.create_cone(bm_bore, cap_ends=True, cap_tris=False, segments=18, radius1=0.385, radius2=0.34, depth=0.48)
    uv_b = bm_bore.loops.layers.uv.new("UVMap")
    for v in bm_bore.verts:
        v.co = Vector((v.co.x, -v.co.z - 0.98, BARREL_CENTER_Z + v.co.y))
    for f in bm_bore.faces:
        for lp in f.loops:
            lp[uv_b].uv = (0.5, 0.5)
    bore_obj = finalize_bmesh_object("BC_MuzzleBore", bm_bore, col, bore_mat)

    # Brass muzzle collar + 2 mid-barrel armor hoops + side carriage brass straps
    bm_brass = make_ring_collar_bm(y_center=-1.20, length=0.17, r_outer_b=0.525, r_outer_f=0.592, r_inner=0.382, n_seg=24, v_mid=0.55, include_rivets=True, rivet_count=10)
    bm_hoop1 = make_ring_collar_bm(y_center=-0.26, length=0.11, r_outer_b=0.472, r_outer_f=0.472, r_inner=0.415, n_seg=22, v_mid=0.45, include_rivets=True, rivet_count=8)
    bm_hoop2 = make_ring_collar_bm(y_center=0.22, length=0.11, r_outer_b=0.464, r_outer_f=0.464, r_inner=0.405, n_seg=22, v_mid=0.45, include_rivets=True, rivet_count=8)
    merge_bmesh(bm_brass, bm_hoop1)
    merge_bmesh(bm_brass, bm_hoop2)

    # Horizontal brass tie-bars connecting hoops to cradle trunnion sides
    for sx in (-1.0, 1.0):
        bar = make_beveled_box_bm((0.06, 0.56, 0.08))
        for v in bar.verts:
            v.co += Vector((sx * 0.455, -0.02, BARREL_CENTER_Z - 0.05))
        merge_bmesh(bm_brass, bar)

    brass_obj = finalize_bmesh_object("BC_BrassBands", bm_brass, col, brass_mat)

    # Fierce recessed eyeball domes nestled into left/right barrel cheek sockets
    eye_objs = []
    eye_verify_logs = []
    for side_name, sx in [("L", -1.0), ("R", 1.0)]:
        # Outward + forward cheek normal direction so eyes read fiercely from front & side
        out_dir = Vector((sx * 0.78, -0.58, 0.24)).normalized()
        up_axis = (Vector((0.0, 0.0, 1.0)) - out_dir * out_dir.z).normalized()
        fwd_cand = up_axis.cross(out_dir).normalized()
        fwd_axis = fwd_cand if fwd_cand.y < 0.0 else -fwd_cand  # Guaranteed forward (-Y) on BOTH eyes!

        # Center embedded smoothly inside the carved 0.401m orbital cheek pit
        eye_center = Vector((sx * 0.363, -0.80, BARREL_CENTER_Z + 0.118))

        bm_eye = bmesh.new()
        uv_e = bm_eye.loops.layers.uv.new("UVMap")
        bmesh.ops.create_uvsphere(bm_eye, u_segments=14, v_segments=10, radius=1.0)
        rx, ry, rz = 0.125, 0.108, 0.052  # Almond eye tucked cleanly into socket
        for v in bm_eye.verts:
            lx = v.co.x * rx
            ly = v.co.y * ry
            lz = v.co.z * rz
            v.co = eye_center + fwd_axis * lx + up_axis * ly + out_dir * lz

        for f in bm_eye.faces:
            for lp in f.loops:
                rel = lp.vert.co - eye_center
                uu_v = 0.5 + rel.dot(fwd_axis) / (2.15 * rx)
                vv_v = 0.5 + rel.dot(up_axis) / (2.15 * ry)
                lp[uv_e].uv = (max(0.02, min(0.98, uu_v)), max(0.02, min(0.98, vv_v)))

        eobj = finalize_bmesh_object(f"BC_Eye_{side_name}", bm_eye, col, eye_mat)
        eye_objs.append(eobj)

        # Measure eye frontmost bulge vs surrounding barrel cheek rim
        front_pt_proj = max((v.co - eye_center).dot(out_dir) for v in eobj.data.vertices)
        barrel_rim_proj = max(
            (v.co - eye_center).dot(out_dir)
            for v in barrel_obj.data.vertices
            if 0.135 < (v.co - eye_center).length < 0.24
        )
        inset_mm = (barrel_rim_proj - front_pt_proj) * 1000.0
        eye_verify_logs.append(f"{side_name}:{inset_mm:.1f}mm")

        # Furrowed expressive dark-green V-scowl brow sitting snugly just above each eye socket
        bm_brow = make_beveled_box_bm((0.25, 0.068, 0.062))
        rot_tilt = Matrix.Rotation(math.radians(-22.0), 3, "Y")  # Dip front corner downward into scowl
        basis_mat = Matrix((fwd_axis, out_dir, up_axis)).transposed() @ rot_tilt
        brow_anchor = eye_center + up_axis * 0.098 + out_dir * 0.044 + fwd_axis * 0.015
        for v in bm_brow.verts:
            v.co = brow_anchor + (basis_mat @ v.co)
        brow_obj = finalize_bmesh_object(f"BC_Brow_{side_name}", bm_brow, col, brow_mat)
        eye_objs.append(brow_obj)

    print("EYE_INSET_VERIFY:", " | ".join(eye_verify_logs))
    return barrel_obj, bore_obj, brass_obj, eye_objs


def build_siege_carriage(col, mats):
    """Build sturdy 2-space Titan mossy timber A-frame siege carriage grounded strictly at Z=0."""
    wood_mat = mats["wood"]
    fol_mat = mats["foliage"]
    brass_mat = mats["brass"]

    def make_leg(name, top_pt, bot_pt, rad_top=0.095, rad_bot=0.115):
        pts = [
            bot_pt,
            bot_pt.lerp(top_pt, 0.22),
            bot_pt.lerp(top_pt, 0.72),
            top_pt,
        ]
        radii = [rad_bot * 1.10, rad_bot, rad_top, rad_top * 0.92]
        bm = build_tube_along_points(pts, radii, n_seg=8, cap_ends=True)

        # Wrap diagonal vine coiled tightly up the leg
        v_pts = []
        v_rads = []
        for s in range(11):
            t = s / 10.0
            c = bot_pt.lerp(top_pt, 0.12 + t * 0.76)
            ang = t * 2.2 * math.pi + (0.0 if top_pt.x < 0 else math.pi)
            r_off = (rad_bot * (1.0 - t) + rad_top * t) + 0.020
            v_pts.append(c + Vector((math.cos(ang) * r_off, math.sin(ang) * r_off, 0.0)))
            v_rads.append(0.026 * (1.0 - 0.2 * t))
        bm_v = build_tube_along_points(v_pts, v_rads, n_seg=6, cap_ends=True)
        for v in bm.verts:
            if v.co.z < 0.0:
                v.co.z = 0.0
        v_obj = finalize_bmesh_object(name + "_Vine", bm_v, col, fol_mat)
        leg_obj = finalize_bmesh_object(name, bm, col, wood_mat)
        return leg_obj, v_obj

    leg_specs = [
        ("BC_Leg_FL", Vector((-0.44, -0.34, 0.84)), Vector((-0.66, -0.58, 0.04))),
        ("BC_Leg_FR", Vector((0.44, -0.34, 0.84)), Vector((0.66, -0.58, 0.04))),
        ("BC_Leg_RL", Vector((-0.44, 0.30, 0.84)), Vector((-0.66, 0.56, 0.04))),
        ("BC_Leg_RR", Vector((0.44, 0.30, 0.84)), Vector((0.66, 0.56, 0.04))),
    ]
    legs = []
    for lname, tpt, bpt in leg_specs:
        leg_obj, vine_obj = make_leg(lname, tpt, bpt)
        legs.append((leg_obj, vine_obj, lname.replace("BC_", "Bone_")))

    # Carriage crossbars, trunnion side cheeks, cradle bed & brass axle hubs
    bm_frame = bmesh.new()
    # Left/right trunnion A-frame cheek blocks
    for sx in (-1.0, 1.0):
        # Upper side cheek joining FL & RL tops around barrel pivot
        cheek = make_beveled_box_bm((0.15, 0.80, 0.24))
        for v in cheek.verts:
            v.co += Vector((sx * 0.46, -0.02, 0.84))
        merge_bmesh(bm_frame, cheek)

        # Lower side tie beam
        side_bar = make_beveled_box_bm((0.11, 0.96, 0.13))
        for v in side_bar.verts:
            v.co += Vector((sx * 0.55, -0.01, 0.28))
        merge_bmesh(bm_frame, side_bar)

        # Circular wooden trunnion hub drum on outer carriage cheeks
        bm_hub = bmesh.new()
        bmesh.ops.create_cone(bm_hub, cap_ends=True, cap_tris=False, segments=14, radius1=0.20, radius2=0.18, depth=0.14)
        rot_x90 = Matrix.Rotation(math.radians(90.0), 3, "Y")
        uv_h = bm_hub.loops.layers.uv.new("UVMap")
        for v in bm_hub.verts:
            v.co = Vector((sx * 0.54, -0.02, BARREL_CENTER_Z)) + (rot_x90 @ (Vector((v.co.x, v.co.y, v.co.z * sx))))
        for f in bm_hub.faces:
            for lp in f.loops:
                lp[uv_h].uv = (0.4, 0.5)
        merge_bmesh(bm_frame, bm_hub)

    # Transverse cross beams (front lower, rear lower lowered for mortar pitch clearance, upper barrel cradle)
    for y_pos, z_pos, w_span, thickness in [(-0.46, 0.28, 1.18, 0.13), (0.46, 0.24, 1.18, 0.12), (-0.02, 0.44, 0.96, 0.15)]:
        cross = make_beveled_box_bm((w_span, thickness, thickness))
        for v in cross.verts:
            v.co += Vector((0.0, y_pos, z_pos))
        merge_bmesh(bm_frame, cross)

    frame_obj = finalize_bmesh_object("BC_CarriageFrame", bm_frame, col, wood_mat)

    # Brass trunnion bolts & side hub caps
    bm_trunnion_brass = bmesh.new()
    uv_tb = bm_trunnion_brass.loops.layers.uv.new("UVMap")
    for sx in (-1.0, 1.0):
        bm_cap = bmesh.new()
        bmesh.ops.create_cone(bm_cap, cap_ends=True, cap_tris=False, segments=14, radius1=0.115, radius2=0.095, depth=0.08)
        rot_y90 = Matrix.Rotation(math.radians(90.0), 3, "Y")
        for v in bm_cap.verts:
            v.co = Vector((sx * 0.61, -0.02, BARREL_CENTER_Z)) + (rot_y90 @ v.co)
        ru = bm_cap.loops.layers.uv.new("UVMap")
        for f in bm_cap.faces:
            for lp in f.loops:
                lp[ru].uv = (0.5, 0.65)
        merge_bmesh(bm_trunnion_brass, bm_cap)
    hub_caps_obj = finalize_bmesh_object("BC_TrunnionCaps", bm_trunnion_brass, col, brass_mat)

    return legs, frame_obj, hub_caps_obj


def build_leaves_roots_fuse_flash(col, mats):
    """Build sprouting leaves, rear gnarly roots, burning fuse + flame, and hidden-at-rest muzzle flash."""
    fol_mat = mats["foliage"]
    wood_mat = mats["wood"]
    flame_outer_mat = mats["flame_outer"]
    flame_core_mat = mats["flame_core"]
    flash_mat = mats["muzzle_flash"]

    def make_leaf_cluster(name, specs):
        bm = bmesh.new()
        for pos, euler_deg, length, width, arch in specs:
            bm_l = make_bamboo_leaf_bm(length=length, width=width, arch_z=arch)
            rot = Euler(tuple(math.radians(a) for a in euler_deg), "XYZ").to_matrix()
            for v in bm_l.verts:
                v.co = Vector(pos) + (rot @ v.co)
            merge_bmesh(bm, bm_l)
        return finalize_bmesh_object(name, bm, col, fol_mat)

    leaves_l = make_leaf_cluster(
        "BC_Leaves_L",
        [
            ((-0.42, 0.34, BARREL_CENTER_Z + 0.22), (16.0, -18.0, 58.0), 0.44, 0.16, 0.08),
            ((-0.44, 0.38, BARREL_CENTER_Z + 0.16), (26.0, -10.0, 88.0), 0.36, 0.13, 0.06),
            ((-0.42, -0.44, BARREL_CENTER_Z + 0.24), (12.0, -16.0, 46.0), 0.38, 0.14, 0.07),
        ],
    )
    leaves_r = make_leaf_cluster(
        "BC_Leaves_R",
        [
            ((0.42, 0.34, BARREL_CENTER_Z + 0.22), (16.0, 18.0, -58.0), 0.44, 0.16, 0.08),
            ((0.44, 0.38, BARREL_CENTER_Z + 0.16), (26.0, 10.0, -88.0), 0.36, 0.13, 0.06),
            ((0.42, -0.44, BARREL_CENTER_Z + 0.24), (12.0, 16.0, -46.0), 0.38, 0.14, 0.07),
        ],
    )
    leaves_top = make_leaf_cluster(
        "BC_Leaves_Top",
        [
            ((0.04, 0.38, BARREL_CENTER_Z + 0.42), (38.0, 8.0, -16.0), 0.46, 0.16, 0.09),
            ((-0.08, -0.44, BARREL_CENTER_Z + 0.44), (34.0, -10.0, 18.0), 0.42, 0.15, 0.08),
        ],
    )

    # Rear gnarly woody roots sprouting out of cannon breech (like BambooCannon.png)
    bm_roots = bmesh.new()
    root_curves = [
        [Vector((0.0, 1.02, BARREL_CENTER_Z + 0.08)), Vector((0.0, 1.24, BARREL_CENTER_Z + 0.05)), Vector((-0.05, 1.46, BARREL_CENTER_Z - 0.04))],
        [Vector((-0.18, 1.02, BARREL_CENTER_Z - 0.06)), Vector((-0.34, 1.22, BARREL_CENTER_Z - 0.14)), Vector((-0.46, 1.40, BARREL_CENTER_Z - 0.25))],
        [Vector((0.18, 1.02, BARREL_CENTER_Z - 0.06)), Vector((0.34, 1.22, BARREL_CENTER_Z - 0.12)), Vector((0.46, 1.38, BARREL_CENTER_Z - 0.22))],
        [Vector((-0.14, 1.02, BARREL_CENTER_Z + 0.20)), Vector((-0.26, 1.18, BARREL_CENTER_Z + 0.28)), Vector((-0.34, 1.34, BARREL_CENTER_Z + 0.32))],
        [Vector((0.14, 1.02, BARREL_CENTER_Z - 0.20)), Vector((0.25, 1.18, BARREL_CENTER_Z - 0.30)), Vector((0.32, 1.32, BARREL_CENTER_Z - 0.38))],
    ]
    for pts in root_curves:
        sampled = [eval_catmull_rom(pts, k / 5.0) for k in range(6)]
        rads = [0.068 * (1.0 - 0.72 * (k / 5.0)) for k in range(6)]
        merge_bmesh(bm_roots, build_tube_along_points(sampled, rads, n_seg=7, cap_ends=True))
    roots_obj = finalize_bmesh_object("BC_Roots", bm_roots, col, wood_mat)

    # Curved Fuse Stalk & Burning Stylized Flame at Rear Breech
    fuse_pts = [
        Vector((0.0, 0.96, BARREL_CENTER_Z + 0.32)),
        Vector((0.0, 1.14, BARREL_CENTER_Z + 0.48)),
        Vector((0.0, 1.26, BARREL_CENTER_Z + 0.68)),
        Vector((0.0, 1.28, BARREL_CENTER_Z + 0.84)),
    ]
    sampled_f = [eval_catmull_rom(fuse_pts, k / 6.0) for k in range(7)]
    rads_f = [0.044 * (1.0 - 0.45 * (k / 6.0)) for k in range(7)]
    bm_fuse = build_tube_along_points(sampled_f, rads_f, n_seg=8, cap_ends=True)
    fuse_stem_obj = finalize_bmesh_object("BC_FuseStem", bm_fuse, col, wood_mat)

    flame_base = fuse_pts[-1] - Vector((0.0, 0.0, 0.03))
    bm_flame_out = make_flame_bm(0.145, 0.34, tip_lean_y=0.055, center=flame_base)
    flame_outer_obj = finalize_bmesh_object("BC_FuseFlame_Outer", bm_flame_out, col, flame_outer_mat)

    bm_flame_in = make_flame_bm(0.082, 0.21, tip_lean_y=0.035, center=flame_base + Vector((0.0, 0.0, 0.02)))
    flame_core_obj = finalize_bmesh_object("BC_FuseFlame_Core", bm_flame_in, col, flame_core_mat)

    # Stylized jagged 3D Muzzle Flash Starburst (crisp radial jets + inner flame spear around brass muzzle)
    bm_flash = bmesh.new()
    # Sleek center flame spear
    bm_cone = bmesh.new()
    bmesh.ops.create_cone(bm_cone, cap_ends=True, cap_tris=False, segments=10, radius1=0.26, radius2=0.012, depth=0.52)
    for v in bm_cone.verts:
        v.co = Vector((v.co.x, -v.co.z - 0.24, v.co.y))
    uc = bm_cone.loops.layers.uv.new("UVMap")
    for f in bm_cone.faces:
        for lp in f.loops:
            lp[uc].uv = (0.5, 0.5)
    merge_bmesh(bm_flash, bm_cone)

    # 8 radial jagged fiery starburst petals framing the muzzle ring
    for k in range(8):
        ang = k * (math.pi * 0.25)
        bm_sp = bmesh.new()
        r_base = 0.105 if k % 2 == 0 else 0.08
        len_s = 0.44 if k % 2 == 0 else 0.34
        bmesh.ops.create_cone(bm_sp, cap_ends=True, cap_tris=False, segments=4, radius1=r_base, radius2=0.008, depth=len_s)
        rot_s = Matrix.Rotation(math.radians(-68.0 if k % 2 == 0 else -58.0), 3, "X")
        rot_y = Matrix.Rotation(ang, 3, "Y")
        for v in bm_sp.verts:
            p = rot_s @ Vector((v.co.x, v.co.y, v.co.z + len_s * 0.48))
            v.co = rot_y @ p + Vector((math.cos(ang) * 0.16, 0.02, math.sin(ang) * 0.16))
        us = bm_sp.loops.layers.uv.new("UVMap")
        for f in bm_sp.faces:
            for lp in f.loops:
                lp[us].uv = (0.5, 0.5)
        merge_bmesh(bm_flash, bm_sp)

    flash_obj = finalize_bmesh_object("BC_MuzzleFlash", bm_flash, col, flash_mat, location=MUZZLE_WORLD)
    return leaves_l, leaves_r, leaves_top, roots_obj, fuse_stem_obj, flame_outer_obj, flame_core_obj, flash_obj, fuse_pts[0]


# ---------------------------------------------------------------------------
# Rigging & NLA Animations (Blender 5.3.1 Slotted Actions)
# ---------------------------------------------------------------------------
def world_bbox_center(obj) -> Vector:
    mw = obj.matrix_world
    pts = [mw @ Vector(c) for c in obj.bound_box]
    return sum(pts, Vector((0.0, 0.0, 0.0))) / len(pts)


def world_rot_to_bone_local_euler(arm_obj, bone_name: str, world_rot_quat: Quaternion) -> Euler:
    bone_mat = arm_obj.data.bones[bone_name].matrix_local.to_3x3()
    local_mat = bone_mat.inverted() @ world_rot_quat.to_matrix() @ bone_mat
    return local_mat.to_euler("XYZ")


def smooth_action_fcurves(action):
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "BEZIER"
                        kp.handle_left_type = "AUTO_CLAMPED"
                        kp.handle_right_type = "AUTO_CLAMPED"


def reset_pose_bones(arm_obj, hide_flash: bool = True):
    flash_s = Vector((0.005, 0.005, 0.005)) if hide_flash else Vector((1.0, 1.0, 1.0))
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        if pb.name == "Bone_Muzzle":
            pb.scale = flash_s.copy()
        else:
            pb.scale = Vector((1.0, 1.0, 1.0))


def key_all_bones(arm_obj, frame: int):
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="location", frame=frame)
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)
        pb.keyframe_insert(data_path="scale", frame=frame)


def build_armature_and_parent(col, bone_assignments, fuse_pivot):
    bpy.context.view_layer.update()
    orig_centers = {obj.name: (world_bbox_center(obj), obj.matrix_world.copy()) for obj, _ in bone_assignments}

    arm_data = bpy.data.armatures.new("BambooCannon_Rig_Data")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new("BambooCannon_Rig", arm_data)
    col.objects.link(arm_obj)
    arm_obj.location = Vector((0.0, 0.0, 0.0))

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb_root = arm_data.edit_bones.new("Bone_Root")
    eb_root.head = Vector((0.0, 0.0, 0.0))
    eb_root.tail = Vector((0.0, 0.0, 0.35))
    eb_root.roll = 0.0

    # Four siege carriage leg bones
    leg_defs = [
        ("Bone_Leg_FL", Vector((-0.44, -0.34, 0.84)), Vector((-0.66, -0.58, 0.04))),
        ("Bone_Leg_FR", Vector((0.44, -0.34, 0.84)), Vector((0.66, -0.58, 0.04))),
        ("Bone_Leg_RL", Vector((-0.44, 0.30, 0.84)), Vector((-0.66, 0.56, 0.04))),
        ("Bone_Leg_RR", Vector((0.44, 0.30, 0.84)), Vector((0.66, 0.56, 0.04))),
    ]
    for bname, h, t in leg_defs:
        eb = arm_data.edit_bones.new(bname)
        eb.head = h
        eb.tail = t
        eb.parent = eb_root
        eb.use_connect = False
        eb.align_roll(Vector((0.0, -1.0, 0.0)))

    eb_car = arm_data.edit_bones.new("Bone_Carriage")
    eb_car.head = Vector((0.0, -0.02, 0.42))
    eb_car.tail = Vector((0.0, -0.02, 0.80))
    eb_car.parent = eb_root
    eb_car.use_connect = False
    eb_car.roll = 0.0

    # Barrel bone sits cleanly at trunnion pivot aiming forward along -Y
    eb_barrel = arm_data.edit_bones.new("Bone_Barrel")
    eb_barrel.head = BARREL_PIVOT_WORLD.copy()
    eb_barrel.tail = BARREL_PIVOT_WORLD + Vector((0.0, -0.65, 0.0))
    eb_barrel.parent = eb_car
    eb_barrel.use_connect = False
    eb_barrel.align_roll(Vector((0.0, 0.0, 1.0)))

    for bname, sx in [("Bone_Brow_L", -1.0), ("Bone_Brow_R", 1.0)]:
        eb = arm_data.edit_bones.new(bname)
        eb.head = Vector((sx * 0.30, -0.82, BARREL_CENTER_Z + 0.25))
        eb.tail = Vector((sx * 0.22, -0.92, BARREL_CENTER_Z + 0.25))
        eb.parent = eb_barrel
        eb.use_connect = False
        eb.align_roll(Vector((0.0, 0.0, 1.0)))

    for bname, h, t in [
        ("Bone_Leaves_L", Vector((-0.42, 0.34, BARREL_CENTER_Z + 0.22)), Vector((-0.66, 0.46, BARREL_CENTER_Z + 0.32))),
        ("Bone_Leaves_R", Vector((0.42, 0.34, BARREL_CENTER_Z + 0.22)), Vector((0.66, 0.46, BARREL_CENTER_Z + 0.32))),
        ("Bone_Leaves_Top", Vector((0.0, 0.12, BARREL_CENTER_Z + 0.42)), Vector((0.0, 0.34, BARREL_CENTER_Z + 0.62))),
    ]:
        eb = arm_data.edit_bones.new(bname)
        eb.head = h
        eb.tail = t
        eb.parent = eb_barrel
        eb.use_connect = False
        eb.align_roll(Vector((0.0, 0.0, 1.0)))

    eb_fuse = arm_data.edit_bones.new("Bone_Fuse")
    eb_fuse.head = fuse_pivot.copy()
    eb_fuse.tail = fuse_pivot + Vector((0.0, 0.28, 0.52))
    eb_fuse.parent = eb_barrel
    eb_fuse.use_connect = False
    eb_fuse.align_roll(Vector((0.0, 0.0, 1.0)))

    eb_muz = arm_data.edit_bones.new("Bone_Muzzle")
    eb_muz.head = MUZZLE_WORLD.copy()
    eb_muz.tail = MUZZLE_WORLD + Vector((0.0, -0.35, 0.0))
    eb_muz.parent = eb_barrel
    eb_muz.use_connect = False
    eb_muz.align_roll(Vector((0.0, 0.0, 1.0)))

    bpy.ops.object.mode_set(mode="OBJECT")

    for obj, bname in bone_assignments:
        _, orig_mw = orig_centers[obj.name]
        bone = arm_data.bones[bname]
        tail_mat = arm_obj.matrix_world @ bone.matrix_local @ Matrix.Translation((0.0, bone.length, 0.0))
        obj.parent = arm_obj
        obj.parent_type = "BONE"
        obj.parent_bone = bname
        obj.matrix_parent_inverse = tail_mat.inverted()
        obj.matrix_world = orig_mw

    bpy.context.view_layer.update()
    for obj, _ in bone_assignments:
        orig_c, _ = orig_centers[obj.name]
        drift = (world_bbox_center(obj) - orig_c).length
        if drift >= 0.001:
            raise RuntimeError(f"Bone parenting drift on {obj.name}: {drift:.6f}m")

    print(f"BAMBOO_RIG_VERIFIED: {len(bone_assignments)} meshes parented (<0.001m drift)")
    return arm_obj


def author_animations(arm_obj):
    scene = bpy.context.scene
    scene.render.fps = 24
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()

    def set_world_rot(bone_name: str, axis_world: Vector, deg: float):
        q = Quaternion(axis_world.normalized(), math.radians(deg))
        arm_obj.pose.bones[bone_name].rotation_euler = world_rot_to_bone_local_euler(arm_obj, bone_name, q)

    def set_world_loc_delta(bone_name: str, delta_world: Vector):
        b_mat = arm_obj.data.bones[bone_name].matrix_local.to_3x3()
        arm_obj.pose.bones[bone_name].location = b_mat.inverted() @ delta_world

    # 1. Idle (frames 1..37 loop): heavy armored siege breathing + gentle leaf & fuse bob
    idle_act = bpy.data.actions.new("Idle")
    arm_obj.animation_data.action = idle_act
    for f in (1, 10, 19, 28, 37):
        ph = 2.0 * math.pi * ((f - 1) / 36.0)
        reset_pose_bones(arm_obj, hide_flash=True)
        set_world_loc_delta("Bone_Barrel", Vector((0.0, 0.0, 0.020 * math.sin(ph))))
        set_world_rot("Bone_Barrel", Vector((1.0, 0.0, 0.0)), -1.8 * math.sin(ph))
        set_world_rot("Bone_Leaves_L", Vector((0.0, 1.0, 0.0)), 4.5 * math.sin(ph - 0.5))
        set_world_rot("Bone_Leaves_R", Vector((0.0, 1.0, 0.0)), -4.5 * math.sin(ph - 0.5))
        set_world_rot("Bone_Leaves_Top", Vector((1.0, 0.0, 0.0)), 4.0 * math.cos(ph))
        set_world_rot("Bone_Fuse", Vector((1.0, 0.0, 0.0)), 5.0 * math.sin(ph * 2.0))
        arm_obj.pose.bones["Bone_Fuse"].scale = Vector((1.0 + 0.08 * math.sin(ph * 2.0), 1.0 + 0.12 * math.cos(ph * 2.0), 1.0 + 0.08 * math.sin(ph * 2.0)))
        key_all_bones(arm_obj, f)
    smooth_action_fcurves(idle_act)
    t_idle = arm_obj.animation_data.nla_tracks.new()
    t_idle.name = "Idle"
    t_idle.strips.new("Idle", 1, idle_act).name = "Idle"

    # 2. WalkStomp (frames 1..25 loop): hefty alternating Titan siege-carriage leg stomps & barrel rock
    walk_act = bpy.data.actions.new("WalkStomp")
    arm_obj.animation_data.action = walk_act
    for f in [1, 4, 7, 10, 13, 16, 19, 22, 25]:
        ph = 2.0 * math.pi * ((f - 1) / 24.0)
        stride_a = math.sin(ph)
        lift_a = max(0.0, math.sin(ph))
        lift_b = max(0.0, -math.sin(ph))

        reset_pose_bones(arm_obj, hide_flash=True)
        # Diagonal gait: (FL + RR) vs (FR + RL)
        set_world_rot("Bone_Leg_FL", Vector((1.0, 0.0, 0.0)), -16.0 * stride_a)
        set_world_loc_delta("Bone_Leg_FL", Vector((0.0, -0.07 * stride_a, 0.09 * lift_a)))
        set_world_rot("Bone_Leg_RR", Vector((1.0, 0.0, 0.0)), -15.0 * stride_a)
        set_world_loc_delta("Bone_Leg_RR", Vector((0.0, -0.07 * stride_a, 0.09 * lift_a)))

        set_world_rot("Bone_Leg_FR", Vector((1.0, 0.0, 0.0)), 16.0 * stride_a)
        set_world_loc_delta("Bone_Leg_FR", Vector((0.0, 0.07 * stride_a, 0.09 * lift_b)))
        set_world_rot("Bone_Leg_RL", Vector((1.0, 0.0, 0.0)), 15.0 * stride_a)
        set_world_loc_delta("Bone_Leg_RL", Vector((0.0, 0.07 * stride_a, 0.09 * lift_b)))

        # Chassis rock + stomp drop
        set_world_loc_delta("Bone_Carriage", Vector((0.0, 0.0, -0.055 * abs(math.cos(ph)))))
        set_world_rot("Bone_Carriage", Vector((0.0, 1.0, 0.0)), 6.5 * stride_a)
        set_world_rot("Bone_Barrel", Vector((1.0, 0.0, 0.0)), -4.5 * abs(math.sin(ph)))
        set_world_rot("Bone_Leaves_L", Vector((0.0, 1.0, 0.0)), 10.0 * stride_a)
        set_world_rot("Bone_Leaves_R", Vector((0.0, 1.0, 0.0)), 10.0 * stride_a)
        set_world_rot("Bone_Fuse", Vector((1.0, 0.0, 0.0)), -9.0 * math.cos(ph))
        key_all_bones(arm_obj, f)
    smooth_action_fcurves(walk_act)
    t_walk = arm_obj.animation_data.nla_tracks.new()
    t_walk.name = "WalkStomp"
    t_walk.strips.new("WalkStomp", 1, walk_act).name = "WalkStomp"

    # 3. AttackSlug (frames 1..21 non-loop): coiled anticipation -> snappy backward barrel recoil + muzzle flash -> settle
    slug_act = bpy.data.actions.new("AttackSlug")
    arm_obj.animation_data.action = slug_act
    for f in (1, 21):
        reset_pose_bones(arm_obj, hide_flash=True)
        key_all_bones(arm_obj, f)

    # Frame 4: Slight forward load / brow clamp
    reset_pose_bones(arm_obj, hide_flash=True)
    set_world_loc_delta("Bone_Barrel", Vector((0.0, -0.04, -0.02)))
    set_world_rot("Bone_Barrel", Vector((1.0, 0.0, 0.0)), 2.5)
    set_world_loc_delta("Bone_Brow_L", Vector((0.0, 0.0, -0.022)))
    set_world_loc_delta("Bone_Brow_R", Vector((0.0, 0.0, -0.022)))
    key_all_bones(arm_obj, 4)

    # Frame 7: FIRE! Sharp backward barrel kick (+Y), slight pitch up, crisp muzzle blast starburst!
    reset_pose_bones(arm_obj, hide_flash=False)
    set_world_loc_delta("Bone_Carriage", Vector((0.0, 0.06, -0.04)))
    set_world_loc_delta("Bone_Barrel", Vector((0.0, 0.22, 0.04)))
    set_world_rot("Bone_Barrel", Vector((1.0, 0.0, 0.0)), -10.5)
    arm_obj.pose.bones["Bone_Barrel"].scale = Vector((1.05, 0.94, 1.05))
    arm_obj.pose.bones["Bone_Muzzle"].scale = Vector((0.92, 0.96, 0.92))
    set_world_loc_delta("Bone_Brow_L", Vector((0.0, 0.0, -0.032)))
    set_world_loc_delta("Bone_Brow_R", Vector((0.0, 0.0, -0.032)))
    set_world_rot("Bone_Leaves_L", Vector((0.0, 0.0, 1.0)), -16.0)
    set_world_rot("Bone_Leaves_R", Vector((0.0, 0.0, 1.0)), 16.0)
    set_world_rot("Bone_Fuse", Vector((1.0, 0.0, 0.0)), -18.0)
    key_all_bones(arm_obj, 7)

    # Frame 12: Dampened rebound forward
    reset_pose_bones(arm_obj, hide_flash=True)
    set_world_loc_delta("Bone_Barrel", Vector((0.0, 0.05, 0.0)))
    set_world_rot("Bone_Barrel", Vector((1.0, 0.0, 0.0)), -2.0)
    key_all_bones(arm_obj, 12)

    smooth_action_fcurves(slug_act)
    t_slug = arm_obj.animation_data.nla_tracks.new()
    t_slug.name = "AttackSlug"
    t_slug.strips.new("AttackSlug", 1, slug_act).name = "AttackSlug"

    # 4. AttackMortar (frames 1..37 non-loop):
    # Legs brace wide -> barrel elevates cleanly UP 27 deg -> fuse flares 1.75x -> mortar launch blast & recoil -> recover
    mortar_act = bpy.data.actions.new("AttackMortar")
    arm_obj.animation_data.action = mortar_act
    for f in (1, 37):
        reset_pose_bones(arm_obj, hide_flash=True)
        key_all_bones(arm_obj, f)

    # Frame 10: High-angle mortar siege charge & carriage squat!
    reset_pose_bones(arm_obj, hide_flash=True)
    for leg_b, sx in [("Bone_Leg_FL", -1), ("Bone_Leg_FR", 1), ("Bone_Leg_RL", -1), ("Bone_Leg_RR", 1)]:
        set_world_rot(leg_b, Vector((0.0, 1.0, 0.0)), sx * -8.0)
    set_world_loc_delta("Bone_Carriage", Vector((0.0, 0.02, -0.055)))
    set_world_loc_delta("Bone_Barrel", Vector((0.0, -0.06, 0.11)))  # Lift clear of rear carriage crossbar
    set_world_rot("Bone_Barrel", Vector((1.0, 0.0, 0.0)), -27.0)  # Front tilts UP 27 deg!
    arm_obj.pose.bones["Bone_Barrel"].scale = Vector((1.07, 0.96, 1.07))
    arm_obj.pose.bones["Bone_Fuse"].scale = Vector((1.55, 1.75, 1.55))
    set_world_loc_delta("Bone_Brow_L", Vector((0.0, 0.0, -0.036)))
    set_world_loc_delta("Bone_Brow_R", Vector((0.0, 0.0, -0.036)))
    set_world_rot("Bone_Leaves_L", Vector((0.0, 1.0, 0.0)), -12.0)
    set_world_rot("Bone_Leaves_R", Vector((0.0, 1.0, 0.0)), 12.0)
    key_all_bones(arm_obj, 10)

    # Frame 14: MASSIVE MORTAR LAUNCH! Bold muzzle starburst, heavy siege recoil -> zero clipping
    reset_pose_bones(arm_obj, hide_flash=False)
    for leg_b, sx in [("Bone_Leg_FL", -1), ("Bone_Leg_FR", 1), ("Bone_Leg_RL", -1), ("Bone_Leg_RR", 1)]:
        set_world_rot(leg_b, Vector((0.0, 1.0, 0.0)), sx * -10.0)
    set_world_loc_delta("Bone_Carriage", Vector((0.0, 0.10, -0.09)))
    set_world_loc_delta("Bone_Barrel", Vector((0.0, 0.12, 0.06)))
    set_world_rot("Bone_Barrel", Vector((1.0, 0.0, 0.0)), -29.0)
    arm_obj.pose.bones["Bone_Barrel"].scale = Vector((1.09, 0.91, 1.09))
    arm_obj.pose.bones["Bone_Muzzle"].scale = Vector((1.16, 1.24, 1.16))
    arm_obj.pose.bones["Bone_Fuse"].scale = Vector((1.35, 1.45, 1.35))
    set_world_loc_delta("Bone_Brow_L", Vector((0.0, 0.0, -0.038)))
    set_world_loc_delta("Bone_Brow_R", Vector((0.0, 0.0, -0.038)))
    set_world_rot("Bone_Leaves_L", Vector((0.0, 0.0, 1.0)), -24.0)
    set_world_rot("Bone_Leaves_R", Vector((0.0, 0.0, 1.0)), 24.0)
    key_all_bones(arm_obj, 14)

    # Frame 23: Return swing down toward level
    reset_pose_bones(arm_obj, hide_flash=True)
    set_world_loc_delta("Bone_Carriage", Vector((0.0, 0.04, -0.03)))
    set_world_rot("Bone_Barrel", Vector((1.0, 0.0, 0.0)), -12.0)
    key_all_bones(arm_obj, 23)

    smooth_action_fcurves(mortar_act)
    t_mortar = arm_obj.animation_data.nla_tracks.new()
    t_mortar.name = "AttackMortar"
    t_mortar.strips.new("AttackMortar", 1, mortar_act).name = "AttackMortar"

    # Reset pose cleanly
    arm_obj.animation_data.action = None
    reset_pose_bones(arm_obj, hide_flash=True)
    return t_idle, t_walk, t_slug, t_mortar


# ---------------------------------------------------------------------------
# Companion 3D Attack & POV Models (Slug, MortarShell, Blast, POV)
# ---------------------------------------------------------------------------
def make_bamboo_projectile(col, mats, is_mortar: bool):
    """Build aerodynamic BambooSlug or chunky high-impact BambooMortarShell centered at origin facing -Y."""
    barrel_mat = mats["barrel"]
    brass_mat = mats["brass"]
    fol_mat = mats["foliage"]
    amber_mat = mats["amber_tip"]
    flame_mat = mats["flame_outer"]

    prefix = "MortarShell" if is_mortar else "Slug"
    r_body = 0.165 if is_mortar else 0.115
    y_back = 0.28 if is_mortar else 0.21
    y_front = -0.24 if is_mortar else -0.18
    n_seg = 16

    # Body bamboo canister
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    prof = [
        (y_back, r_body * 0.88),
        (y_back * 0.45, r_body * 1.04),
        (0.0, r_body * 0.96),
        (y_front * 0.55, r_body * 1.04),
        (y_front, r_body * 0.92),
    ]
    rings = []
    for i, (yv, rv) in enumerate(prof):
        tv = i / (len(prof) - 1)
        ring = []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg - math.pi * 0.5
            ring.append((bm.verts.new(Vector((math.cos(ang) * rv, yv, math.sin(ang) * rv))), j / n_seg, tv))
        rings.append(ring)

    for i in range(len(prof) - 1):
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            v00, u0, t0 = rings[i][j]
            v01, u1, _ = rings[i][nj]
            v10, _, t1 = rings[i + 1][j]
            v11, _, _ = rings[i + 1][nj]
            f = bm.faces.new((v00, v01, v11, v10))
            u1f = 1.0 if nj == 0 else u1
            for lp, coord in zip(f.loops, [(u0, t0), (u1f, t0), (u1f, t1), (u0, t1)]):
                lp[uv].uv = coord

    cb = bm.verts.new(Vector((0.0, y_back, 0.0)))
    cf = bm.verts.new(Vector((0.0, y_front, 0.0)))
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f0 = bm.faces.new((cb, rings[0][nj][0], rings[0][j][0]))
        f1 = bm.faces.new((cf, rings[-1][j][0], rings[-1][nj][0]))
        for lp in list(f0.loops) + list(f1.loops):
            lp[uv].uv = (0.5, 0.5)
    body_obj = finalize_bmesh_object(f"{prefix}_Body", bm, col, barrel_mat)

    # Golden brass armor band(s) around shell waist
    bm_br = bmesh.new()
    band_ys = [-0.08, 0.10] if is_mortar else [0.01]
    for by in band_ys:
        # Temporarily reuse local origin height by offsetting Z back down cleanly
        bm_ring = bmesh.new()
        r_out = r_body * 1.15
        len_b = 0.068 if is_mortar else 0.075
        uv_r = bm_ring.loops.layers.uv.new("UVMap")
        ob, of, ib, inf = [], [], [], []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg - math.pi * 0.5
            ca, sa = math.cos(ang), math.sin(ang)
            ob.append(bm_ring.verts.new(Vector((ca * r_out, by + len_b * 0.5, sa * r_out))))
            of.append(bm_ring.verts.new(Vector((ca * r_out, by - len_b * 0.5, sa * r_out))))
            ib.append(bm_ring.verts.new(Vector((ca * r_body * 0.88, by + len_b * 0.5, sa * r_body * 0.88))))
            inf.append(bm_ring.verts.new(Vector((ca * r_body * 0.88, by - len_b * 0.5, sa * r_body * 0.88))))
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            for lp in bm_ring.faces.new((ob[j], ob[nj], of[nj], of[j])).loops:
                lp[uv_r].uv = (j / n_seg, 0.55)
            for lp in bm_ring.faces.new((of[j], of[nj], inf[nj], inf[j])).loops:
                lp[uv_r].uv = (j / n_seg, 0.8)
            for lp in bm_ring.faces.new((ib[j], ib[nj], ob[nj], ob[j])).loops:
                lp[uv_r].uv = (j / n_seg, 0.25)
        merge_bmesh(bm_br, bm_ring)
    brass_obj = finalize_bmesh_object(f"{prefix}_BrassBand", bm_br, col, brass_mat)

    # Glowing molten amber nose cone (slug) vs hot deep orange-red dome warhead (mortar)
    nose_mat = mats["blast_fire"] if is_mortar else amber_mat
    bm_nose = bmesh.new()
    bmesh.ops.create_uvsphere(bm_nose, u_segments=14, v_segments=9, radius=1.0)
    nose_len = 0.22 if is_mortar else 0.175
    uv_n = bm_nose.loops.layers.uv.new("UVMap")
    for v in bm_nose.verts:
        taper = 1.0 - (0.35 * abs(v.co.y) if not is_mortar else 0.08 * abs(v.co.y))
        v.co = Vector((v.co.x * r_body * 0.90 * taper, y_front - abs(v.co.y) * nose_len, v.co.z * r_body * 0.90 * taper))
    for f in bm_nose.faces:
        for lp in f.loops:
            lp[uv_n].uv = (0.5, 0.5)
    nose_obj = finalize_bmesh_object(f"{prefix}_NoseWarhead", bm_nose, col, nose_mat)

    # Radial tail stabilizer leaves (flared boldly outward like BambooShellProjectile.png!)
    bm_fins = bmesh.new()
    n_fins = 6 if is_mortar else 4
    fin_len = 0.30 if is_mortar else 0.24
    fin_w = 0.105 if is_mortar else 0.088
    for k in range(n_fins):
        ang = (2.0 * math.pi * k) / n_fins
        bm_l = make_bamboo_leaf_bm(length=fin_len, width=fin_w, arch_z=0.055, camber=0.02, n_len=4)
        rot_tilt = Matrix.Rotation(math.radians(-62.0), 3, "X")
        rot_roll = Matrix.Rotation(ang, 3, "Y")
        for v in bm_l.verts:
            p = rot_tilt @ Vector((v.co.x, v.co.y, v.co.z))
            v.co = rot_roll @ (p + Vector((0.0, y_back - 0.03, r_body * 0.65)))
        merge_bmesh(bm_fins, bm_l)
    fins_obj = finalize_bmesh_object(f"{prefix}_TailLeaves", bm_fins, col, fol_mat)

    objs = [body_obj, brass_obj, nose_obj, fins_obj]
    if is_mortar:
        bm_tail_flame = make_flame_bm(0.115, 0.28, tip_lean_y=0.04, center=(0.0, 0.0, 0.0))
        rot_back = Matrix.Rotation(math.radians(-90.0), 3, "X")
        for v in bm_tail_flame.verts:
            v.co = rot_back @ v.co + Vector((0.0, y_back + 0.01, 0.0))
        objs.append(finalize_bmesh_object(f"{prefix}_TailFuse", bm_tail_flame, col, flame_mat))
    return objs


def make_bamboo_blast_model(col, mats):
    """Build 4-part 3D stylized explosion burst (~1.0m diameter centered at origin, inspired by BambooBlast.png)."""
    core_mat = mats["blast_core"]
    fire_mat = mats["blast_fire"]
    ring_mat = mats["blast_ring"]
    fol_mat = mats["foliage"]

    # 1. Blast_Core: hot bright golden-yellow bumpy plasma cloud
    bm_core = bmesh.new()
    bmesh.ops.create_icosphere(bm_core, subdivisions=2, radius=0.19)
    uv_c = bm_core.loops.layers.uv.new("UVMap")
    for v in bm_core.verts:
        bump = 1.0 + 0.22 * math.sin(v.co.x * 16.0) * math.cos(v.co.y * 16.0) * math.sin(v.co.z * 16.0)
        v.co *= bump
    for f in bm_core.faces:
        for lp in f.loops:
            lp[uv_c].uv = (0.5, 0.5)
    core_obj = finalize_bmesh_object("Blast_Core", bm_core, col, core_mat)

    # 2. Blast_Spikes: fiery orange-red 12-point radial comic starburst cones
    bm_spikes = bmesh.new()
    uv_s = bm_spikes.loops.layers.uv.new("UVMap")
    spike_dirs = []
    for k in range(8):
        a = k * (2.0 * math.pi / 8.0)
        spike_dirs.append(Vector((math.cos(a), math.sin(a), 0.16 if k % 2 == 0 else -0.10)).normalized())
    for k in range(4):
        a = k * (math.pi * 0.5) + 0.4
        spike_dirs.append(Vector((0.45 * math.cos(a), 0.45 * math.sin(a), 0.80 if k % 2 == 0 else -0.60)).normalized())

    for idx_s, d in enumerate(spike_dirs):
        bm_cone = bmesh.new()
        d_len = 0.48 if idx_s % 2 == 0 else 0.36
        bmesh.ops.create_cone(bm_cone, cap_ends=True, cap_tris=False, segments=4, radius1=0.105, radius2=0.008, depth=d_len)
        rot = d.to_track_quat("Z", "Y").to_matrix()
        for v in bm_cone.verts:
            v.co = rot @ (v.co + Vector((0.0, 0.0, d_len * 0.55)))
        uc = bm_cone.loops.layers.uv.new("UVMap")
        for f in bm_cone.faces:
            for lp in f.loops:
                lp[uc].uv = (0.5, 0.5)
        merge_bmesh(bm_spikes, bm_cone)
    spikes_obj = finalize_bmesh_object("Blast_Spikes", bm_spikes, col, fire_mat)

    # 3. Blast_Ring: notched thorny neon-lime shockwave ring (XY plane)
    bm_ring = bmesh.new()
    uv_r = bm_ring.loops.layers.uv.new("UVMap")
    n_maj = 24
    n_tub = 6
    maj_r = 0.42
    tub_r = 0.038
    rings = []
    for i in range(n_maj):
        ang = (2.0 * math.pi * i) / n_maj
        thorn = 1.0 + (0.28 if i % 3 == 0 else 0.0)
        c = Vector((math.cos(ang) * maj_r * thorn, math.sin(ang) * maj_r * thorn, 0.0))
        rad = Vector((math.cos(ang), math.sin(ang), 0.0))
        up = Vector((0.0, 0.0, 1.0))
        ring = []
        for j in range(n_tub):
            ta = (2.0 * math.pi * j) / n_tub
            ring.append(bm_ring.verts.new(c + (math.cos(ta) * rad + math.sin(ta) * up) * tub_r))
        rings.append(ring)
    for i in range(n_maj):
        ni = (i + 1) % n_maj
        for j in range(n_tub):
            nj = (j + 1) % n_tub
            f = bm_ring.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
            for lp in f.loops:
                lp[uv_r].uv = (0.5, 0.8)
    ring_obj = finalize_bmesh_object("Blast_Ring", bm_ring, col, ring_mat)

    # 4. Blast_Leaves: 8 bamboo leaves blasting outward around circumference
    bm_leaves = bmesh.new()
    for k in range(8):
        ang = k * (2.0 * math.pi / 8.0) + 0.2
        d = Vector((math.cos(ang), math.sin(ang), 0.25 if k % 2 == 0 else -0.15)).normalized()
        bm_l = make_bamboo_leaf_bm(length=0.21, width=0.075, arch_z=0.025, camber=0.01, n_len=3)
        rot = d.to_track_quat("Y", "Z").to_matrix()
        for v in bm_l.verts:
            v.co = d * 0.34 + (rot @ v.co)
        merge_bmesh(bm_leaves, bm_l)
    leaves_obj = finalize_bmesh_object("Blast_Leaves", bm_leaves, col, fol_mat)

    return [core_obj, spikes_obj, ring_obj, leaves_obj]


def make_bamboo_pov_model(col, mats):
    """Build sleek First-Person BambooCannon_Pov weapon model centered nicely facing -Y forward."""
    barrel_mat = mats["barrel"]
    brass_mat = mats["brass"]
    bore_mat = mats["bore"]
    fol_mat = mats["foliage"]
    wood_mat = mats["wood"]
    flame_mat = mats["flame_outer"]
    flash_mat = mats["muzzle_flash"]

    # Front barrel section (~0.74m long, slightly tapered into flared muzzle collar)
    prof = [
        (0.32, 0.135),
        (0.10, 0.138),
        (0.02, 0.152),  # Mid node
        (-0.04, 0.138),
        (-0.26, 0.145),
        (-0.34, 0.158),
        (-0.39, 0.172),
    ]
    n_seg = 20
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    rings = []
    for i, (yv, rv) in enumerate(prof):
        tv = i / (len(prof) - 1)
        ring = []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg - math.pi * 0.5
            ring.append((bm.verts.new(Vector((math.cos(ang) * rv, yv, math.sin(ang) * rv))), j / n_seg, tv))
        rings.append(ring)

    for i in range(len(prof) - 1):
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            v00, u0, t0 = rings[i][j]
            v01, u1, _ = rings[i][nj]
            v10, _, t1 = rings[i + 1][j]
            v11, _, _ = rings[i + 1][nj]
            f = bm.faces.new((v00, v01, v11, v10))
            u1f = 1.0 if nj == 0 else u1
            for lp, coord in zip(f.loops, [(u0, t0), (u1f, t0), (u1f, t1), (u0, t1)]):
                lp[uv].uv = coord

    cb = bm.verts.new(Vector((0.0, 0.32, 0.0)))
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f0 = bm.faces.new((cb, rings[0][nj][0], rings[0][j][0]))
        for lp in f0.loops:
            lp[uv].uv = (0.15, 0.05)

    # Lip + bore hollow inside
    lip_in = [bm.verts.new(Vector((math.cos(2.0 * math.pi * j / n_seg - math.pi * 0.5) * 0.125, -0.38, math.sin(2.0 * math.pi * j / n_seg - math.pi * 0.5) * 0.125))) for j in range(n_seg)]
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f = bm.faces.new((rings[-1][j][0], rings[-1][nj][0], lip_in[nj], lip_in[j]))
        for lp in f.loops:
            lp[uv].uv = (0.5, 0.8)

    barrel_obj = finalize_bmesh_object("BC_PovBarrel", bm, col, barrel_mat)

    # Inner bore disc
    bm_bore = bmesh.new()
    bmesh.ops.create_cone(bm_bore, cap_ends=True, cap_tris=False, segments=16, radius1=0.125, radius2=0.11, depth=0.18)
    ub = bm_bore.loops.layers.uv.new("UVMap")
    for v in bm_bore.verts:
        v.co = Vector((v.co.x, -v.co.z - 0.30, v.co.y))
    for f in bm_bore.faces:
        for lp in f.loops:
            lp[ub].uv = (0.5, 0.5)
    bore_obj = finalize_bmesh_object("BC_PovBore", bm_bore, col, bore_mat)

    # Muzzle brass collar & mid band (built at BARREL_CENTER_Z=0 by temp override)
    bm_br = bmesh.new()
    for y_c, l_b, r_b, r_f in [(-0.365, 0.068, 0.172, 0.194), (0.04, 0.052, 0.154, 0.154)]:
        bm_c = bmesh.new()
        uv_c = bm_c.loops.layers.uv.new("UVMap")
        ob, of, ib, inf = [], [], [], []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg - math.pi * 0.5
            ca, sa = math.cos(ang), math.sin(ang)
            ob.append(bm_c.verts.new(Vector((ca * r_b, y_c + l_b * 0.5, sa * r_b))))
            of.append(bm_c.verts.new(Vector((ca * r_f, y_c - l_b * 0.5, sa * r_f))))
            ib.append(bm_c.verts.new(Vector((ca * 0.124, y_c + l_b * 0.5, sa * 0.124))))
            inf.append(bm_c.verts.new(Vector((ca * 0.124, y_c - l_b * 0.5, sa * 0.124))))
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            for lp in bm_c.faces.new((ob[j], ob[nj], of[nj], of[j])).loops:
                lp[uv_c].uv = (j / n_seg, 0.55)
            for lp in bm_c.faces.new((of[j], of[nj], inf[nj], inf[j])).loops:
                lp[uv_c].uv = (j / n_seg, 0.8)
            for lp in bm_c.faces.new((ib[j], ib[nj], ob[nj], ob[j])).loops:
                lp[uv_c].uv = (j / n_seg, 0.25)
        merge_bmesh(bm_br, bm_c)
    brass_obj = finalize_bmesh_object("BC_PovBrass", bm_br, col, brass_mat)

    # Left & Right Bamboo Side Leaves + Rear Fuse + Spark Flame + POV Muzzle Flash
    bm_fol = bmesh.new()
    for pos, deg in [((-0.135, -0.02, 0.08), (15.0, -18.0, 52.0)), ((-0.145, 0.04, 0.04), (24.0, -12.0, 78.0))]:
        bm_l = make_bamboo_leaf_bm(length=0.16, width=0.056, arch_z=0.03, camber=0.01, n_len=4)
        rot = Euler(tuple(math.radians(a) for a in deg), "XYZ").to_matrix()
        for v in bm_l.verts:
            v.co = Vector(pos) + (rot @ v.co)
        merge_bmesh(bm_fol, bm_l)
    leaves_obj = finalize_bmesh_object("BC_PovLeaves", bm_fol, col, fol_mat)

    fuse_pts = [Vector((-0.03, 0.19, 0.12)), Vector((-0.05, 0.25, 0.19)), Vector((-0.05, 0.28, 0.25))]
    bm_fs = build_tube_along_points(fuse_pts, [0.015, 0.012, 0.009], n_seg=6, cap_ends=True)
    fuse_obj = finalize_bmesh_object("BC_PovFuseStem", bm_fs, col, wood_mat)

    bm_ff = make_flame_bm(0.042, 0.10, tip_lean_y=0.02, center=fuse_pts[-1])
    flame_obj = finalize_bmesh_object("BC_PovFuseFlame", bm_ff, col, flame_mat)

    bm_mf = bmesh.new()
    bmesh.ops.create_cone(bm_mf, cap_ends=True, cap_tris=False, segments=10, radius1=0.14, radius2=0.01, depth=0.26)
    um = bm_mf.loops.layers.uv.new("UVMap")
    for v in bm_mf.verts:
        v.co = Vector((v.co.x, -v.co.z - 0.50, v.co.y))
    for f in bm_mf.faces:
        for lp in f.loops:
            lp[um].uv = (0.5, 0.5)
    flash_obj = finalize_bmesh_object("BC_PovMuzzleFlash", bm_mf, col, flash_mat)

    return [barrel_obj, bore_obj, brass_obj, leaves_obj, fuse_obj, flame_obj, flash_obj]


# ---------------------------------------------------------------------------
# Cycles Preview Studio & Showcase Stitching
# ---------------------------------------------------------------------------
def setup_preview_studio(studio_col):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    try:
        scene.view_settings.view_transform = "Standard"
    except Exception:
        pass

    world = bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    bg_node = world.node_tree.nodes.get("Background")
    if bg_node:
        bg_node.inputs["Color"].default_value = srgb_to_linear_rgba("#1C241E")
        bg_node.inputs["Strength"].default_value = 0.65

    bm_disc = bmesh.new()
    bmesh.ops.create_cone(bm_disc, cap_ends=True, cap_tris=False, segments=48, radius1=1.85, radius2=1.85, depth=0.025)
    disc_mat = create_solid_material("PreviewFloorMat", "#141A15", roughness=0.88, specular=0.14)
    disc_obj = finalize_bmesh_object("Preview_TurntableDisc", bm_disc, studio_col, disc_mat, location=(0.0, 0.0, -0.013))

    def add_area_light(name, loc, target_loc, energy, size, color_rgb):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color_rgb
        lobj = bpy.data.objects.new(name, ldata)
        studio_col.objects.link(lobj)
        lobj.location = Vector(loc)
        lobj.rotation_euler = (Vector(target_loc) - lobj.location).to_track_quat("-Z", "Y").to_euler()
        return lobj

    target = Vector((0.0, 0.0, 0.78))
    lights = [
        add_area_light("Studio_Key", (2.8, -3.2, 2.8), target, 280.0, 2.8, (1.0, 0.97, 0.92)),
        add_area_light("Studio_Fill", (-2.6, -2.5, 1.9), target, 145.0, 3.0, (0.88, 0.94, 1.0)),
        add_area_light("Studio_RimBack", (-1.8, 3.0, 2.5), target, 200.0, 2.6, (0.98, 0.96, 0.88)),
        add_area_light("Studio_BackFill", (2.2, 2.8, 1.7), target, 120.0, 2.8, (0.90, 0.96, 0.92)),
    ]

    cam_data = bpy.data.cameras.new("PreviewCamera")
    cam_data.lens = 45.0
    cam_obj = bpy.data.objects.new("PreviewCamera", cam_data)
    studio_col.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj, disc_obj, lights


def aim_camera(cam_obj, cam_loc, target_loc):
    cam_obj.location = Vector(cam_loc)
    cam_obj.rotation_euler = (Vector(target_loc) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()


def read_png_rgba(filepath: str) -> np.ndarray:
    img = bpy.data.images.load(filepath)
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return np.flipud(buf.reshape((h, w, 4)))


def stitch_grid_2x2(view_paths, out_name: str, out_path: str):
    imgs = [read_png_rgba(p) for p in view_paths]
    h, w, _ = imgs[0].shape
    grid = np.zeros((h * 2, w * 2, 4), dtype=np.float32)
    grid[0:h, 0:w] = imgs[0]
    grid[0:h, w : 2 * w] = imgs[1]
    grid[h : 2 * h, 0:w] = imgs[2]
    grid[h : 2 * h, w : 2 * w] = imgs[3]
    grid[h - 2 : h + 2, :, :3] = 0.35
    grid[:, w - 2 : w + 2, :3] = 0.35
    grid[..., 3] = 1.0
    img = save_rgba_png(out_name, grid, out_path)
    bpy.data.images.remove(img)


def stitch_strip(frame_paths, out_name: str, out_path: str):
    imgs = [read_png_rgba(p) for p in frame_paths]
    h, w, _ = imgs[0].shape
    strip = np.zeros((h, w * len(imgs), 4), dtype=np.float32)
    for idx, img in enumerate(imgs):
        strip[:, idx * w : (idx + 1) * w] = img
        if idx > 0:
            strip[:, idx * w - 2 : idx * w + 2, :3] = 0.35
    strip[..., 3] = 1.0
    out_img = save_rgba_png(out_name, strip, out_path)
    bpy.data.images.remove(out_img)


def export_static_collection_fbx(collection, filepath: str):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in collection.objects:
        obj.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=filepath,
        use_selection=True,
        object_types={"MESH"},
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        bake_anim=False,
        path_mode="COPY",
        embed_textures=False,
    )
    print(f"EXPORTED_STATIC_FBX: {filepath}")


def set_collection_hidden(collection, hidden: bool):
    for obj in collection.objects:
        obj.hide_render = hidden
        obj.hide_viewport = hidden


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    titan_col = bpy.data.collections.new("BambooCannon")
    slug_col = bpy.data.collections.new("BambooSlug")
    mortar_col = bpy.data.collections.new("BambooMortarShell")
    blast_col = bpy.data.collections.new("BambooBlastModel")
    pov_col = bpy.data.collections.new("BambooCannon_Pov")
    studio_col = bpy.data.collections.new("PreviewStudio")
    for c in (titan_col, slug_col, mortar_col, blast_col, pov_col, studio_col):
        scene.collection.children.link(c)

    texs = generate_textures()
    for fname in (
        "BambooCannon_Barrel_BaseColor.png",
        "BambooCannon_Wood_BaseColor.png",
        "BambooCannon_Metal_BaseColor.png",
        "BambooCannon_Foliage_BaseColor.png",
        "BambooCannon_Eye_BaseColor.png",
    ):
        shutil.copy2(os.path.join(TEXTURE_DIR, fname), os.path.join(UNITY_TEX_DIR, fname))

    mats = {
        "barrel": create_image_material("BC_Barrel_Mat", texs["barrel"], roughness=0.46, specular=0.35, subsurface=0.06),
        "wood": create_image_material("BC_Wood_Mat", texs["wood"], roughness=0.72, specular=0.22),
        "brass": create_image_material("BC_Brass_Mat", texs["brass"], roughness=0.28, specular=0.65, metallic=0.82),
        "foliage": create_image_material("BC_Foliage_Mat", texs["foliage"], roughness=0.48, specular=0.30, subsurface=0.08),
        "eye": create_image_material("BC_Eye_Mat", texs["eye"], roughness=0.12, specular=0.80, coat_weight=0.6),
        "brow": create_solid_material("BC_Brow_Mat", "#12421B", roughness=0.38, specular=0.40),
        "bore": create_solid_material("BC_Bore_Mat", "#090B08", roughness=0.92, specular=0.05),
        "flame_outer": create_solid_material("BC_FlameOuter_Mat", "#FF7814", roughness=0.18, emission_hex="#FF6A00", emission_strength=3.2),
        "flame_core": create_solid_material("BC_FlameCore_Mat", "#FFF2A6", roughness=0.10, emission_hex="#FFE875", emission_strength=4.8),
        "muzzle_flash": create_solid_material("BC_MuzzleFlash_Mat", "#FFB020", roughness=0.12, emission_hex="#FF9518", emission_strength=5.2),
        "amber_tip": create_solid_material("BC_AmberTip_Mat", "#FF8C14", roughness=0.20, coat_weight=0.5, emission_hex="#FF7808", emission_strength=2.4),
        "blast_core": create_solid_material("BC_BlastCore_Mat", "#FFF8B8", roughness=0.12, emission_hex="#FFEE82", emission_strength=5.4),
        "blast_fire": create_solid_material("BC_BlastFire_Mat", "#FF4C0E", roughness=0.18, emission_hex="#FF5210", emission_strength=4.0),
        "blast_ring": create_solid_material("BC_BlastRing_Mat", "#72F52C", roughness=0.22, emission_hex="#5EEB1E", emission_strength=2.8),
    }

    # Build Titan Character
    barrel_obj, bore_obj, brass_obj, eye_objs = build_barrel_and_eyes(titan_col, mats)
    legs, frame_obj, hub_caps_obj = build_siege_carriage(titan_col, mats)
    leaves_l, leaves_r, leaves_top, roots_obj, fuse_stem_obj, flame_outer_obj, flame_core_obj, flash_obj, fuse_pivot = build_leaves_roots_fuse_flash(titan_col, mats)

    bone_assignments = [
        (frame_obj, "Bone_Carriage"),
        (hub_caps_obj, "Bone_Carriage"),
        (barrel_obj, "Bone_Barrel"),
        (bore_obj, "Bone_Barrel"),
        (brass_obj, "Bone_Barrel"),
        (roots_obj, "Bone_Barrel"),
        (leaves_l, "Bone_Leaves_L"),
        (leaves_r, "Bone_Leaves_R"),
        (leaves_top, "Bone_Leaves_Top"),
        (fuse_stem_obj, "Bone_Fuse"),
        (flame_outer_obj, "Bone_Fuse"),
        (flame_core_obj, "Bone_Fuse"),
        (flash_obj, "Bone_Muzzle"),
    ]
    for leg_obj, vine_obj, leg_bone in legs:
        bone_assignments.append((leg_obj, leg_bone))
        bone_assignments.append((vine_obj, leg_bone))
    for eo in eye_objs:
        if "Brow_L" in eo.name:
            bone_assignments.append((eo, "Bone_Brow_L"))
        elif "Brow_R" in eo.name:
            bone_assignments.append((eo, "Bone_Brow_R"))
        else:
            bone_assignments.append((eo, "Bone_Barrel"))

    arm_obj = build_armature_and_parent(titan_col, bone_assignments, fuse_pivot)
    t_idle, t_walk, t_slug, t_mortar = author_animations(arm_obj)

    # Build 4 Companion Attack / POV Models (hidden from Titan renders initially)
    slug_objs = make_bamboo_projectile(slug_col, mats, is_mortar=False)
    mortar_objs = make_bamboo_projectile(mortar_col, mats, is_mortar=True)
    blast_objs = make_bamboo_blast_model(blast_col, mats)
    pov_objs = make_bamboo_pov_model(pov_col, mats)

    # Stats helper
    def count_collection_stats(col, exclude_names=()):
        verts = polys = tris = 0
        min_pt = Vector((1e9, 1e9, 1e9))
        max_pt = Vector((-1e9, -1e9, -1e9))
        for obj in col.objects:
            if obj.type != "MESH" or obj.name in exclude_names:
                continue
            m = obj.data
            verts += len(m.vertices)
            polys += len(m.polygons)
            tris += sum(max(1, len(p.vertices) - 2) for p in m.polygons)
            mw = obj.matrix_world
            for v in m.vertices:
                wp = mw @ v.co
                min_pt.x = min(min_pt.x, wp.x)
                min_pt.y = min(min_pt.y, wp.y)
                min_pt.z = min(min_pt.z, wp.z)
                max_pt.x = max(max_pt.x, wp.x)
                max_pt.y = max(max_pt.y, wp.y)
                max_pt.z = max(max_pt.z, wp.z)
        return verts, polys, tris, min_pt, max_pt

    # Compute stats in pure Idle pose
    for t in (t_walk, t_slug, t_mortar):
        t.mute = True
    t_idle.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    tv, tp, tt, tmin, tmax = count_collection_stats(titan_col, exclude_names=("BC_MuzzleFlash",))
    print(
        f"BAMBOO_TITAN_STATS: verts={tv} polys={tp} tris={tt} "
        f"width={tmax.x - tmin.x:.3f}m depth={tmax.y - tmin.y:.3f}m "
        f"min_z={tmin.z:.4f}m max_z={tmax.z:.3f}m"
    )
    for cname, col in [("BambooSlug", slug_col), ("BambooMortarShell", mortar_col), ("BambooBlastModel", blast_col), ("BambooCannon_Pov", pov_col)]:
        cv, cp, ct, cmin, cmax = count_collection_stats(col)
        print(f"COMPANION_STATS | {cname}: verts={cv} polys={cp} tris={ct} dims=({cmax.x-cmin.x:.3f}, {cmax.y-cmin.y:.3f}, {cmax.z-cmin.z:.3f})")

    # Save BambooCannon.blend cleanly in Idle (with companion collections offset offstage? Keep at origin & hidden from viewport except Titan, or unhide on render)
    for c in (slug_col, mortar_col, blast_col, pov_col):
        set_collection_hidden(c, True)

    cam_obj, disc_obj, _ = setup_preview_studio(studio_col)
    look_target = Vector((0.0, 0.0, 0.78))
    aim_camera(cam_obj, (2.35, -3.55, 1.50), look_target)

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"SAVED_BLEND: {BLEND_PATH}")

    # Export Titan FBX with ALL 4 NLA tracks active
    arm_obj.animation_data.action = None
    for t in (t_idle, t_walk, t_slug, t_mortar):
        t.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    titan_fbx = os.path.join(UNITY_MODEL_DIR, "BambooCannon.fbx")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in titan_col.objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=titan_fbx,
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=True,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        path_mode="COPY",
        embed_textures=False,
    )
    print(f"EXPORTED_TITAN_FBX: {titan_fbx}")

    # Export 4 companion static FBXs cleanly (unhide briefly so export selection works cleanly)
    for col, fname in [
        (slug_col, "BambooSlug.fbx"),
        (mortar_col, "BambooMortarShell.fbx"),
        (blast_col, "BambooBlastModel.fbx"),
        (pov_col, "BambooCannon_Pov.fbx"),
    ]:
        set_collection_hidden(col, False)
        export_static_collection_fbx(col, os.path.join(UNITY_MODEL_DIR, fname))
        set_collection_hidden(col, True)

    if "--skip-renders" in sys.argv:
        return

    # 1. Titan 4-Angle Preview Sheet (Idle frame 1)
    for t in (t_walk, t_slug, t_mortar):
        t.mute = True
    t_idle.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    titan_views = [
        ("front", (0.0, -4.15, 1.15)),
        ("three_quarter", (2.45, -3.45, 1.55)),
        ("side", (4.10, -0.05, 1.15)),
        ("back_three_quarter", (-2.55, 3.40, 1.65)),
    ]
    titan_paths = []
    for vname, cpos in titan_views:
        out_png = os.path.join(PREVIEW_DIR, f"{vname}.png")
        aim_camera(cam_obj, cpos, look_target)
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        titan_paths.append(out_png)
        print(f"RENDERED: {out_png}")

    sheet_path = os.path.join(PREVIEW_DIR, "BambooCannon_PreviewSheet.png")
    stitch_grid_2x2(titan_paths, "BambooCannon_PreviewSheet", sheet_path)
    print(f"PREVIEW_SHEET: {sheet_path}")

    # 2. AttackSlug 3-frame Strip (wide 3/4 view showing barrel recoil + muzzle starburst)
    t_idle.mute = True
    t_slug.mute = False
    aim_camera(cam_obj, (3.65, -2.85, 1.50), Vector((0.0, -0.15, 0.85)))
    slug_strip_paths = []
    for fnum, label in [(1, "ready"), (7, "slug_blast"), (12, "rebound")]:
        scene.frame_set(fnum)
        bpy.context.view_layer.update()
        out_png = os.path.join(PREVIEW_DIR, f"slug_{fnum}_{label}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        slug_strip_paths.append(out_png)
    slug_strip = os.path.join(PREVIEW_DIR, "BambooCannon_AttackSlug_Strip.png")
    stitch_strip(slug_strip_paths, "BambooCannon_AttackSlug_Strip", slug_strip)
    print(f"SLUG_STRIP: {slug_strip}")

    # 3. AttackMortar 3-frame Strip (Level Aim -> Pitched Siege Brace + Big Fuse -> Huge Mortar Blast!)
    t_slug.mute = True
    t_mortar.mute = False
    aim_camera(cam_obj, (3.85, -2.55, 1.58), Vector((0.0, -0.08, 0.96)))
    mortar_strip_paths = []
    for fnum, label in [(1, "level"), (10, "mortar_brace"), (14, "mortar_blast")]:
        scene.frame_set(fnum)
        bpy.context.view_layer.update()
        out_png = os.path.join(PREVIEW_DIR, f"mortar_{fnum}_{label}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        mortar_strip_paths.append(out_png)
    mortar_strip = os.path.join(PREVIEW_DIR, "BambooCannon_AttackMortar_Strip.png")
    stitch_strip(mortar_strip_paths, "BambooCannon_AttackMortar_Strip", mortar_strip)
    print(f"MORTAR_STRIP: {mortar_strip}")

    # 4. Companion 2x2 Attacks & POV Showcase Sheet (side-3/4 angle showcasing nose + bamboo body + brass + leaf fins!)
    set_collection_hidden(titan_col, True)
    disc_obj.location = Vector((0.0, 0.0, -0.55))

    attack_showcases = [
        ("attack_slug", slug_col, (0.96, -0.45, 0.34), Vector((0.0, 0.05, 0.0))),
        ("attack_mortar", mortar_col, (1.18, -0.55, 0.40), Vector((0.0, 0.08, 0.0))),
        ("attack_blast", blast_col, (1.15, -1.25, 0.78), Vector((0.0, 0.0, 0.0))),
        ("attack_pov", pov_col, (0.94, -0.78, 0.44), Vector((0.0, -0.02, 0.02))),
    ]
    atk_paths = []
    for aname, acol, cpos, tgt in attack_showcases:
        set_collection_hidden(acol, False)
        if aname == "attack_pov":
            for o in acol.objects:
                if "MuzzleFlash" in o.name:
                    o.hide_render = True
        aim_camera(cam_obj, cpos, tgt)
        out_png = os.path.join(PREVIEW_DIR, f"{aname}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        atk_paths.append(out_png)
        set_collection_hidden(acol, True)
        print(f"RENDERED_ATTACK: {out_png}")

    atk_sheet = os.path.join(PREVIEW_DIR, "BambooCannon_Attacks_PreviewSheet.png")
    stitch_grid_2x2(atk_paths, "BambooCannon_Attacks_PreviewSheet", atk_sheet)
    print(f"ATTACKS_SHEET: {atk_sheet}")


if __name__ == "__main__":
    main()
