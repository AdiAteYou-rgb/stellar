"""
Build the optimized stylized 3D Moonflower model in Blender 5.3.1 with a
4-bone rig and Idle + WalkWobble animations, save Moonflower.blend,
export Moonflower.fbx + PNG textures for Unity, and render visual verification previews.
"""

import math
import os
import shutil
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
BLEND_PATH = os.path.join(SCRIPT_DIR, "Moonflower.blend")

UNITY_MODEL_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "Moonflower")
UNITY_TEX_DIR = os.path.join(UNITY_MODEL_DIR, "Textures")
FBX_PATH = os.path.join(UNITY_MODEL_DIR, "Moonflower.fbx")

HEAD_CENTER_WORLD = Vector((0.0, 0.0, 1.32))
HEAD_PIVOT_WORLD = Vector((0.0, 0.06, 1.04))
PETAL_SCALE_X = 0.455
PETAL_SCALE_Z = 0.465
UV_EXTENT = 0.56


def ensure_dirs():
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(UNITY_TEX_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Shared Star Silhouette & Surface Math (used by both mesh & texture!)
# ---------------------------------------------------------------------------
def star_radius_norm(theta: float) -> float:
    rel = theta - math.pi * 0.5
    wave = 0.5 + 0.5 * math.cos(5.0 * rel)
    lobe = math.pow(max(wave, 0.0), 0.92)
    top_boost = 0.080 * math.pow(max(math.sin(theta), 0.0), 3.0)
    lower_boost = 0.035 * math.pow(max(-math.sin(theta), 0.0), 1.6)
    return 0.660 + 0.320 * lobe + top_boost + lower_boost


def star_radius_norm_np(theta: np.ndarray) -> np.ndarray:
    rel = theta - (np.pi * 0.5)
    wave = 0.5 + 0.5 * np.cos(5.0 * rel)
    lobe = np.power(np.clip(wave, 0.0, 1.0), 0.92)
    top_boost = 0.080 * np.power(np.clip(np.sin(theta), 0.0, 1.0), 3.0)
    lower_boost = 0.035 * np.power(np.clip(-np.sin(theta), 0.0, 1.0), 1.6)
    return 0.660 + 0.320 * lobe + top_boost + lower_boost


def eval_petal_surfaces(u: float, theta: float):
    r_outer = star_radius_norm(theta)
    r = u * r_outer
    x = r * math.cos(theta) * PETAL_SCALE_X
    z_rel = r * math.sin(theta) * PETAL_SCALE_Z

    cup_y = 0.072 * (u ** 2.0)
    petal_wave = math.cos(5.0 * (theta - math.pi * 0.5))
    ridge = 0.020 * (u ** 1.35) * petal_wave

    dome = math.sqrt(max(0.0, 1.0 - 0.88 * (u ** 2.15)))
    half_thick = 0.028 + 0.126 * dome

    y_mid = cup_y
    y_front = y_mid - half_thick - ridge * 0.85
    y_back = y_mid + half_thick + ridge * 0.25
    return x, z_rel, y_front, y_back, y_mid


def eval_petal_y_at_xz(x: float, z_rel: float):
    nx = x / PETAL_SCALE_X
    nz = z_rel / PETAL_SCALE_Z
    theta = math.atan2(nz, nx)
    r = math.hypot(nx, nz)
    r_outer = star_radius_norm(theta)
    u = min(1.0, r / max(r_outer, 1e-6))
    _, _, y_front, y_back, _ = eval_petal_surfaces(u, theta)
    return y_front, y_back


# ---------------------------------------------------------------------------
# Procedural Texture Generation (NumPy -> Blender Images -> Saved PNG)
# ---------------------------------------------------------------------------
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


def srgb_hex(hex_str: str):
    h = hex_str.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def build_palette_ramp(t: np.ndarray, stops):
    out = np.zeros(t.shape + (3,), dtype=np.float32)
    first_col = np.array(srgb_hex(stops[0][1]), dtype=np.float32)
    out[:] = first_col

    for i in range(len(stops) - 1):
        p0, h0 = stops[i]
        p1, h1 = stops[i + 1]
        c0 = np.array(srgb_hex(h0), dtype=np.float32)
        c1 = np.array(srgb_hex(h1), dtype=np.float32)
        alpha = np.clip((t - p0) / max(p1 - p0, 1e-6), 0.0, 1.0)
        alpha = alpha * alpha * (3.0 - 2.0 * alpha)
        mask = t >= p0
        for ch in range(3):
            vals = c0[ch] * (1.0 - alpha) + c1[ch] * alpha
            out[..., ch] = np.where(mask, vals, out[..., ch])
    return out


def generate_textures():
    h = 1024
    w = 1024
    coords = np.linspace(-UV_EXTENT, UV_EXTENT, w, dtype=np.float32)
    x_grid, z_grid = np.meshgrid(coords, -coords)

    nx = x_grid / PETAL_SCALE_X
    nz = z_grid / PETAL_SCALE_Z
    theta = np.arctan2(nz, nx)
    r = np.hypot(nx, nz)
    r_star = star_radius_norm_np(theta)
    s = r / np.maximum(r_star, 1e-5)

    wobble = (
        0.010 * np.sin(5.0 * theta + 0.35)
        + 0.006 * np.cos(10.0 * theta - 0.7)
        + 0.004 * np.sin(14.0 * s + 3.0 * theta)
    )
    s_paint = np.clip(s + wobble * np.clip(s * 2.5, 0.0, 1.0), 0.0, 1.3)
    petal_spine = 0.5 + 0.5 * np.cos(5.0 * (theta - np.pi * 0.5))

    front_stops = [
        (0.00, "#E4F8FF"),
        (0.14, "#BCE9FF"),
        (0.25, "#BCE9FF"),
        (0.32, "#73CBFA"),
        (0.45, "#73CBFA"),
        (0.51, "#399EE3"),
        (0.64, "#399EE3"),
        (0.70, "#2376B3"),
        (0.83, "#2376B3"),
        (0.89, "#1A5275"),
        (1.05, "#15425E"),
    ]
    front_rgb = build_palette_ramp(s_paint, front_stops)
    front_vein = (0.045 * petal_spine - 0.030 * (1.0 - petal_spine)) * np.clip((s - 0.25) / 0.65, 0.0, 1.0)
    front_rgb = np.clip(front_rgb + front_vein[..., None], 0.0, 1.0)

    back_stops = [
        (0.00, "#154663"),
        (0.28, "#1D5E87"),
        (0.55, "#287BB5"),
        (0.76, "#226D9F"),
        (0.90, "#1A5275"),
        (1.05, "#15425E"),
    ]
    back_rgb = build_palette_ramp(s_paint, back_stops)
    back_vein = (0.055 * petal_spine - 0.025 * (1.0 - petal_spine)) * np.clip((s - 0.22) / 0.65, 0.0, 1.0)
    back_rgb = np.clip(back_rgb + back_vein[..., None], 0.0, 1.0)

    atlas_rgba = np.ones((h, w * 2, 4), dtype=np.float32)
    atlas_rgba[:, :w, :3] = front_rgb
    atlas_rgba[:, w:, :3] = back_rgb
    flower_tex_path = os.path.join(TEXTURE_DIR, "Moonflower_Flower_BaseColor.png")
    flower_img = save_rgba_png("Moonflower_Flower_BaseColor", atlas_rgba, flower_tex_path, colorspace="sRGB")

    glow_intensity = np.clip(1.0 - (s_paint / 0.72), 0.0, 1.0) ** 1.85
    glow_tint = np.array(srgb_hex("#7BD8FF"), dtype=np.float32)
    em_rgba = np.ones((h, w * 2, 4), dtype=np.float32)
    em_rgba[:, :, :3] = 0.0
    em_rgba[:, :w, :3] = glow_intensity[..., None] * glow_tint[None, None, :]
    flower_em_path = os.path.join(TEXTURE_DIR, "Moonflower_Flower_Emission.png")
    flower_em_img = save_rgba_png("Moonflower_Flower_Emission", em_rgba, flower_em_path, colorspace="sRGB")

    u_lin = np.linspace(0.0, 1.0, w, dtype=np.float32)
    v_lin = np.linspace(1.0, 0.0, h, dtype=np.float32)
    uu, vv = np.meshgrid(u_lin, v_lin)

    dist_midrib = np.abs(uu - 0.5) * 2.0
    fol_t = np.clip(0.48 * vv + 0.38 * dist_midrib + 0.14 * (vv * dist_midrib), 0.0, 1.0)
    foliage_stops = [
        (0.00, "#2C4F19"),
        (0.28, "#3F6E23"),
        (0.58, "#5A9330"),
        (0.84, "#7AB542"),
        (1.00, "#94CC56"),
    ]
    fol_rgb = build_palette_ramp(fol_t, foliage_stops)

    midrib_line = np.exp(-((uu - 0.5) / 0.032) ** 2) * (1.0 - 0.5 * vv)
    vein_phase = (vv - 0.28 * dist_midrib) * 7.5 * np.pi
    lateral_veins = (
        np.exp(-((np.sin(vein_phase)) / 0.26) ** 2)
        * np.clip(dist_midrib * 2.2, 0.0, 1.0)
        * (1.0 - dist_midrib ** 3)
    )
    fol_rgb = np.clip(fol_rgb + 0.050 * midrib_line[..., None] + 0.030 * lateral_veins[..., None], 0.0, 1.0)

    fol_rgba = np.ones((h, w, 4), dtype=np.float32)
    fol_rgba[..., :3] = fol_rgb
    foliage_tex_path = os.path.join(TEXTURE_DIR, "Moonflower_Foliage_BaseColor.png")
    foliage_img = save_rgba_png("Moonflower_Foliage_BaseColor", fol_rgba, foliage_tex_path, colorspace="sRGB")

    # Copy textures directly into Unity Assets/Resources/Models/Moonflower/Textures/
    for src in (flower_tex_path, flower_em_path, foliage_tex_path):
        shutil.copy2(src, os.path.join(UNITY_TEX_DIR, os.path.basename(src)))

    return flower_img, flower_em_img, foliage_img


# ---------------------------------------------------------------------------
# Materials (Blender 5.3 Principled BSDF)
# ---------------------------------------------------------------------------
def create_image_material(
    name: str,
    base_img: bpy.types.Image,
    roughness: float,
    specular: float = 0.26,
    subsurface: float = 0.12,
    subsurface_scale: float = 0.035,
    emission_img: bpy.types.Image = None,
    emission_strength: float = 0.0,
):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Subsurface Weight"].default_value = subsurface
    bsdf.inputs["Subsurface Scale"].default_value = subsurface_scale

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = base_img
    tex_node.extension = "EXTEND"
    tex_node.location = (-340, 260)
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])

    if emission_img is not None and emission_strength > 0.0:
        em_node = nt.nodes.new("ShaderNodeTexImage")
        em_node.image = emission_img
        em_node.extension = "EXTEND"
        em_node.location = (-340, -60)
        nt.links.new(em_node.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat


def create_solid_material(
    name: str,
    hex_color: str,
    roughness: float,
    specular: float = 0.5,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.1,
    emission_strength: float = 0.0,
):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    r, g, b = srgb_hex(hex_color)
    lin = tuple(((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in (r, g, b))
    rgba = (lin[0], lin[1], lin[2], 1.0)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Coat Weight"].default_value = coat_weight
    bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


# ---------------------------------------------------------------------------
# Mesh Building Helpers (Optimized Topology — ~2,800-3,200 polys)
# ---------------------------------------------------------------------------
def finalize_bmesh_object(name: str, bm: bmesh.types.BMesh, collection, material, location=(0, 0, 0), rot_deg=(0, 0, 0)):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(material)
    collection.objects.link(obj)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
    return obj


def set_atlas_uv_from_xz(uv_layer, face, coords_local, is_back: bool):
    u_center = 0.75 if is_back else 0.25
    half_span = 0.225
    for loop, (x, z_rel) in zip(face.loops, coords_local):
        u = u_center + half_span * (x / UV_EXTENT)
        v = 0.5 + 0.45 * (z_rel / UV_EXTENT)
        loop[uv_layer].uv = (u, v)


def build_petals(collection, material):
    """Optimized 5-pointed rounded star cushion: n_ang=60, 7 radial rings, 2 rim rings."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    n_ang = 60
    u_rings = [0.06, 0.20, 0.38, 0.58, 0.76, 0.90, 1.00]
    rim_phis = [0.30 * math.pi, 0.70 * math.pi]

    def add_ring_vertices(positions_xz_y):
        ring = []
        for x, z_rel, y in positions_xz_y:
            v = bm.verts.new((x, y, z_rel))
            ring.append((v, (x, z_rel)))
        return ring

    _, _, y_front_pole, y_back_pole, _ = eval_petal_surfaces(0.0, 0.0)
    front_pole = bm.verts.new((0.0, y_front_pole, 0.0))
    back_pole = bm.verts.new((0.0, y_back_pole, 0.0))

    rings = []
    for u in u_rings:
        pts = []
        for i in range(n_ang):
            theta = (2.0 * math.pi * i) / n_ang
            x, z_rel, y_f, _, _ = eval_petal_surfaces(u, theta)
            pts.append((x, z_rel, y_f))
        rings.append(add_ring_vertices(pts))

    for phi in rim_phis:
        pts = []
        for i in range(n_ang):
            theta = (2.0 * math.pi * i) / n_ang
            x_edge, z_edge, y_f, y_b, _ = eval_petal_surfaces(1.0, theta)
            y_c = 0.5 * (y_f + y_b)
            half_t = 0.5 * (y_b - y_f)
            r_len = max(math.hypot(x_edge, z_edge), 1e-6)
            out_expand = 0.018 * math.sin(phi)
            x = x_edge + (x_edge / r_len) * out_expand
            z_rel = z_edge + (z_edge / r_len) * out_expand
            y = y_c - half_t * math.cos(phi)
            pts.append((x, z_rel, y))
        rings.append(add_ring_vertices(pts))

    for u in reversed(u_rings):
        pts = []
        for i in range(n_ang):
            theta = (2.0 * math.pi * i) / n_ang
            x, z_rel, _, y_b, _ = eval_petal_surfaces(u, theta)
            pts.append((x, z_rel, y_b))
        rings.append(add_ring_vertices(pts))

    first_ring = rings[0]
    for i in range(n_ang):
        ni = (i + 1) % n_ang
        v1, xz1 = first_ring[i]
        v2, xz2 = first_ring[ni]
        f = bm.faces.new((front_pole, v2, v1))
        set_atlas_uv_from_xz(uv_layer, f, [(0.0, 0.0), xz2, xz1], is_back=False)

    n_front_and_rim = len(u_rings) + len(rim_phis)
    for r_idx in range(len(rings) - 1):
        ra = rings[r_idx]
        rb = rings[r_idx + 1]
        use_back = r_idx >= (n_front_and_rim - 1)
        for i in range(n_ang):
            ni = (i + 1) % n_ang
            va0, xza0 = ra[i]
            va1, xza1 = ra[ni]
            vb0, xzb0 = rb[i]
            vb1, xzb1 = rb[ni]
            f = bm.faces.new((va0, va1, vb1, vb0))
            set_atlas_uv_from_xz(uv_layer, f, [xza0, xza1, xzb1, xzb0], is_back=use_back)

    last_ring = rings[-1]
    for i in range(n_ang):
        ni = (i + 1) % n_ang
        v1, xz1 = last_ring[i]
        v2, xz2 = last_ring[ni]
        f = bm.faces.new((back_pole, v1, v2))
        set_atlas_uv_from_xz(uv_layer, f, [(0.0, 0.0), xz1, xz2], is_back=True)

    return finalize_bmesh_object("MF_Petals", bm, collection, material, location=HEAD_CENTER_WORLD)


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


def stem_point_world(t: float) -> Vector:
    ctrl = [
        Vector((0.02, 0.00, 0.03)),
        Vector((0.06, -0.01, 0.14)),
        Vector((0.14, -0.02, 0.34)),
        Vector((-0.02, 0.00, 0.54)),
        Vector((-0.13, 0.02, 0.72)),
        Vector((-0.02, 0.095, 0.98)),
        Vector((0.00, 0.145, 1.23)),
    ]
    return eval_catmull_rom(ctrl, t)


def build_stem(collection, material):
    """Optimized stem: n_rings=22, n_seg=12."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    n_rings = 22
    n_seg = 12
    rings = []

    for i in range(n_rings + 1):
        t = i / n_rings
        center = stem_point_world(t)
        c_prev = stem_point_world(max(0.0, t - 0.015))
        c_next = stem_point_world(min(1.0, t + 0.015))
        tangent = (c_next - c_prev).normalized()

        ref = Vector((0.0, -1.0, 0.0))
        if abs(tangent.dot(ref)) > 0.95:
            ref = Vector((1.0, 0.0, 0.0))
        side = tangent.cross(ref).normalized()
        front = side.cross(tangent).normalized()

        root_flare = 0.028 * math.exp(-t * 9.0)
        top_taper = 1.0 - 0.38 * max(0.0, (t - 0.90) / 0.10) ** 2
        radius = (0.048 + 0.008 * (1.0 - t) + root_flare) * top_taper

        ring = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            p = center + (math.cos(ang) * side + math.sin(ang) * front) * radius
            p.z = max(p.z, 0.002)
            v = bm.verts.new(p)
            ring.append((v, j / n_seg, t))
        rings.append(ring)

    for i in range(n_rings):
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

    bottom_c = bm.verts.new(Vector((stem_point_world(0.0).x, stem_point_world(0.0).y, 0.002)))
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f = bm.faces.new((bottom_c, rings[0][nj][0], rings[0][j][0]))
        for loop in f.loops:
            loop[uv_layer].uv = (0.5, 0.05)

    top_c = bm.verts.new(stem_point_world(1.0))
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f = bm.faces.new((top_c, rings[-1][j][0], rings[-1][nj][0]))
        for loop in f.loops:
            loop[uv_layer].uv = (0.5, 0.95)

    return finalize_bmesh_object("MF_Stem", bm, collection, material, location=(0, 0, 0))


def build_3d_leaf_bmesh(
    length: float,
    max_width: float,
    thickness: float,
    arch_height: float,
    v_fold: float,
    base_stem_embed: float = 0.04,
    n_len: int = 10,
    n_wid: int = 4,
):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def width_profile(s: float) -> float:
        if s <= 0.0:
            return 0.16 * max_width
        belly = math.sin(math.pi * (s ** 0.72))
        neck = 0.14 * (1.0 - s) ** 4.0
        return max_width * (0.94 * belly + neck)

    top_grid = []
    bot_grid = []

    for i in range(n_len + 1):
        s = i / n_len
        x = -base_stem_embed + s * (length + base_stem_embed)
        half_w = 0.5 * width_profile(s)
        arch_z = arch_height * math.sin(math.pi * (s ** 0.85)) - 0.12 * arch_height * (s ** 2.2)
        tip_taper = 1.0 - 0.72 * (s ** 3.0)
        local_thick = thickness * (0.38 + 0.62 * math.sin(math.pi * (s ** 0.65))) * tip_taper

        top_row = []
        bot_row = []
        for j in range(n_wid + 1):
            w_frac = (j / n_wid) * 2.0 - 1.0
            y = w_frac * half_w
            edge_curve = math.sqrt(max(0.0, 1.0 - (w_frac ** 2) * 0.96))
            v_raise = v_fold * abs(w_frac) * math.sin(math.pi * s)
            z_mid = arch_z + v_raise
            ht = 0.5 * local_thick * (0.20 + 0.80 * edge_curve)

            vt = bm.verts.new((x, y, z_mid + ht))
            vb = bm.verts.new((x, y, z_mid - ht))
            u_uv = 0.5 + 0.48 * w_frac
            v_uv = s
            top_row.append((vt, (u_uv, v_uv)))
            bot_row.append((vb, (u_uv, v_uv)))

        top_grid.append(top_row)
        bot_grid.append(bot_row)

    for i in range(n_len):
        for j in range(n_wid):
            vt00, uv00 = top_grid[i][j]
            vt10, uv10 = top_grid[i + 1][j]
            vt11, uv11 = top_grid[i + 1][j + 1]
            vt01, uv01 = top_grid[i][j + 1]
            ft = bm.faces.new((vt00, vt10, vt11, vt01))
            for loop, uv in zip(ft.loops, [uv00, uv10, uv11, uv01]):
                loop[uv_layer].uv = uv

            vb00, _ = bot_grid[i][j]
            vb10, _ = bot_grid[i + 1][j]
            vb11, _ = bot_grid[i + 1][j + 1]
            vb01, _ = bot_grid[i][j + 1]
            fb = bm.faces.new((vb00, vb01, vb11, vb10))
            for loop, uv in zip(fb.loops, [uv00, uv01, uv11, uv10]):
                loop[uv_layer].uv = uv

    for i in range(n_len):
        vt0, uv0 = top_grid[i][0]
        vt1, uv1 = top_grid[i + 1][0]
        vb0, _ = bot_grid[i][0]
        vb1, _ = bot_grid[i + 1][0]
        f0 = bm.faces.new((vt0, vb0, vb1, vt1))
        for loop, uv in zip(f0.loops, [uv0, uv0, uv1, uv1]):
            loop[uv_layer].uv = uv

        vt0, uv0 = top_grid[i][n_wid]
        vt1, uv1 = top_grid[i + 1][n_wid]
        vb0, _ = bot_grid[i][n_wid]
        vb1, _ = bot_grid[i + 1][n_wid]
        f1 = bm.faces.new((vt0, vt1, vb1, vb0))
        for loop, uv in zip(f1.loops, [uv0, uv1, uv1, uv0]):
            loop[uv_layer].uv = uv

    for j in range(n_wid):
        vt0, uv0 = top_grid[0][j]
        vt1, uv1 = top_grid[0][j + 1]
        vb0, _ = bot_grid[0][j]
        vb1, _ = bot_grid[0][j + 1]
        fr = bm.faces.new((vt0, vt1, vb1, vb0))
        for loop, uv in zip(fr.loops, [uv0, uv1, uv1, uv0]):
            loop[uv_layer].uv = uv

        vt0, uv0 = top_grid[n_len][j]
        vt1, uv1 = top_grid[n_len][j + 1]
        vb0, _ = bot_grid[n_len][j]
        vb1, _ = bot_grid[n_len][j + 1]
        fe = bm.faces.new((vt0, vb0, vb1, vt1))
        for loop, uv in zip(fe.loops, [uv0, uv0, uv1, uv1]):
            loop[uv_layer].uv = uv

    return bm


def build_mid_leaves(collection, material):
    attach_l = stem_point_world(0.60)
    bm_l = build_3d_leaf_bmesh(
        length=0.40,
        max_width=0.22,
        thickness=0.056,
        arch_height=0.072,
        v_fold=0.044,
        base_stem_embed=0.035,
        n_len=10,
        n_wid=4,
    )
    leaf_l = finalize_bmesh_object(
        "MF_Leaf_L", bm_l, collection, material, location=attach_l, rot_deg=(-20.0, -26.0, 164.0)
    )

    attach_r = stem_point_world(0.32)
    bm_r = build_3d_leaf_bmesh(
        length=0.37,
        max_width=0.205,
        thickness=0.054,
        arch_height=0.066,
        v_fold=0.040,
        base_stem_embed=0.035,
        n_len=10,
        n_wid=4,
    )
    leaf_r = finalize_bmesh_object(
        "MF_Leaf_R", bm_r, collection, material, location=attach_r, rot_deg=(20.0, -24.0, 14.0)
    )
    return leaf_l, leaf_r


def build_basal_rosette(collection, material):
    """Optimized basal rosette cushions: 12x7 segments per lobe."""
    bm_all = bmesh.new()
    bm_all.loops.layers.uv.new("UVMap")

    pad_specs = [
        (0.145, 0.076, 0.046, 166.0, -14.0, 6.0, (-0.12, -0.02, 0.072)),
        (0.130, 0.072, 0.042, 198.0, -5.0, -4.0, (-0.11, 0.02, 0.042)),
        (0.138, 0.074, 0.044, -14.0, -10.0, -6.0, (0.14, -0.02, 0.060)),
        (0.122, 0.068, 0.040, -44.0, -4.0, 4.0, (0.12, 0.02, 0.040)),
        (0.105, 0.066, 0.038, -96.0, -5.0, 0.0, (0.02, -0.10, 0.038)),
        (0.128, 0.072, 0.042, 86.0, -8.0, 0.0, (0.01, 0.11, 0.046)),
        (0.120, 0.068, 0.040, 132.0, -6.0, 4.0, (-0.08, 0.09, 0.042)),
    ]

    for rx, ry, rz, yaw, pitch, roll, offset in pad_specs:
        bm_pad = bmesh.new()
        uv_pad = bm_pad.loops.layers.uv.new("UVMap")
        bmesh.ops.create_uvsphere(bm_pad, u_segments=12, v_segments=7, radius=1.0)
        for v in bm_pad.verts:
            x = v.co.x * rx
            y = v.co.y * ry
            arch = 0.016 * (1.0 - v.co.x * v.co.x)
            z = v.co.z * rz + arch
            if v.co.z < 0.0:
                z *= 0.72
            v.co = Vector((x, y, z))
        for f in bm_pad.faces:
            for loop in f.loops:
                u_uv = 0.5 + 0.45 * (loop.vert.co.y / max(ry, 1e-5))
                v_uv = 0.5 + 0.45 * (loop.vert.co.x / max(rx, 1e-5))
                loop[uv_pad].uv = (u_uv, v_uv)

        mat_xform = (
            Matrix.Translation(Vector(offset))
            @ Euler((math.radians(roll), math.radians(pitch), math.radians(yaw)), "XYZ").to_matrix().to_4x4()
        )
        bmesh.ops.transform(bm_pad, matrix=mat_xform, verts=bm_pad.verts)

        tmp_mesh = bpy.data.meshes.new("_tmp_pad")
        bm_pad.to_mesh(tmp_mesh)
        bm_pad.free()
        bm_all.from_mesh(tmp_mesh)
        bpy.data.meshes.remove(tmp_mesh)

    min_z = min(v.co.z for v in bm_all.verts)
    if min_z < 0.0:
        for v in bm_all.verts:
            v.co.z -= min_z

    return finalize_bmesh_object("MF_BaseRosette", bm_all, collection, material, location=(0, 0, 0))


def build_calyx(collection, material):
    """Optimized back calyx: cup 14x8, sepals 7x4."""
    bm_all = bmesh.new()
    uv_all = bm_all.loops.layers.uv.new("UVMap")

    calyx_origin_local = Vector((0.0, 0.0, -0.06))
    bm_cup = bmesh.new()
    uv_cup = bm_cup.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm_cup, u_segments=14, v_segments=8, radius=1.0)
    for v in bm_cup.verts:
        v.co.x *= 0.138
        v.co.y = 0.145 + v.co.y * 0.078
        v.co.z = calyx_origin_local.z + v.co.z * 0.138
    for f in bm_cup.faces:
        for loop in f.loops:
            rad = min(1.0, math.hypot(loop.vert.co.x, loop.vert.co.z - calyx_origin_local.z) / 0.138)
            loop[uv_cup].uv = (0.5, 0.25 + 0.35 * rad)

    tmp_cup = bpy.data.meshes.new("_tmp_cup")
    bm_cup.to_mesh(tmp_cup)
    bm_cup.free()
    bm_all.from_mesh(tmp_cup)
    bpy.data.meshes.remove(tmp_cup)

    n_len = 7
    n_wid = 4
    sepal_reach = 0.255
    sepal_max_w = 0.125

    for k in range(5):
        ang_rad = math.radians(90.0 + 36.0 + k * 72.0)
        dir_x = math.cos(ang_rad)
        dir_z = math.sin(ang_rad)
        side_x = -dir_z
        side_z = dir_x

        top_grid = []
        bot_grid = []

        for i in range(n_len + 1):
            s = i / n_len
            dist = 0.03 + s * (sepal_reach - 0.03)
            half_w = 0.5 * sepal_max_w * (math.sin(math.pi * (s ** 0.72)) * 0.92 + 0.22 * (1.0 - s) ** 3)
            thick = 0.036 * (0.35 + 0.65 * math.sin(math.pi * (s ** 0.65))) * (1.0 - 0.65 * s ** 2.5)

            top_row = []
            bot_row = []
            for j in range(n_wid + 1):
                w_frac = (j / n_wid) * 2.0 - 1.0
                px = dir_x * dist + side_x * (w_frac * half_w)
                pz = calyx_origin_local.z * (1.0 - 0.75 * s) + dir_z * dist + side_z * (w_frac * half_w)

                _, y_petal_back = eval_petal_y_at_xz(px, pz)
                ridge_bump = 0.010 * (1.0 - abs(w_frac)) * math.sin(math.pi * s)
                edge_round = math.sqrt(max(0.0, 1.0 - (w_frac ** 2) * 0.92))
                y_inner = y_petal_back - 0.008
                y_outer = y_petal_back + 0.018 + thick * edge_round + ridge_bump

                vo = bm_all.verts.new((px, y_outer, pz))
                vi = bm_all.verts.new((px, y_inner, pz))
                uv = (0.5 + 0.48 * w_frac, s)
                top_row.append((vo, uv))
                bot_row.append((vi, uv))

            top_grid.append(top_row)
            bot_grid.append(bot_row)

        for i in range(n_len):
            for j in range(n_wid):
                vo00, uv00 = top_grid[i][j]
                vo10, uv10 = top_grid[i + 1][j]
                vo11, uv11 = top_grid[i + 1][j + 1]
                vo01, uv01 = top_grid[i][j + 1]
                fo = bm_all.faces.new((vo00, vo10, vo11, vo01))
                for loop, uv in zip(fo.loops, [uv00, uv10, uv11, uv01]):
                    loop[uv_all].uv = uv

                vi00, _ = bot_grid[i][j]
                vi10, _ = bot_grid[i + 1][j]
                vi11, _ = bot_grid[i + 1][j + 1]
                vi01, _ = bot_grid[i][j + 1]
                fi = bm_all.faces.new((vi00, vi01, vi11, vi10))
                for loop, uv in zip(fi.loops, [uv00, uv01, uv11, uv10]):
                    loop[uv_all].uv = uv

        for i in range(n_len):
            vo0, uv0 = top_grid[i][0]
            vo1, uv1 = top_grid[i + 1][0]
            vi0, _ = bot_grid[i][0]
            vi1, _ = bot_grid[i + 1][0]
            f0 = bm_all.faces.new((vo0, vi0, vi1, vo1))
            for loop, uv in zip(f0.loops, [uv0, uv0, uv1, uv1]):
                loop[uv_all].uv = uv

            vo0, uv0 = top_grid[i][n_wid]
            vo1, uv1 = top_grid[i + 1][n_wid]
            vi0, _ = bot_grid[i][n_wid]
            vi1, _ = bot_grid[i + 1][n_wid]
            f1 = bm_all.faces.new((vo0, vo1, vi1, vi0))
            for loop, uv in zip(f1.loops, [uv0, uv1, uv1, uv0]):
                loop[uv_all].uv = uv

        for j in range(n_wid):
            vo0, uv0 = top_grid[n_len][j]
            vo1, uv1 = top_grid[n_len][j + 1]
            vi0, _ = bot_grid[n_len][j]
            vi1, _ = bot_grid[n_len][j + 1]
            fe = bm_all.faces.new((vo0, vi0, vi1, vo1))
            for loop, uv in zip(fe.loops, [uv0, uv0, uv1, uv1]):
                loop[uv_all].uv = uv

    return finalize_bmesh_object("MF_Calyx", bm_all, collection, material, location=HEAD_CENTER_WORLD)


# ---------------------------------------------------------------------------
# Expressive 3D Face Parts (Optimized segments)
# ---------------------------------------------------------------------------
def build_ellipsoid_part(name: str, radii, world_pos: Vector, rot_deg, collection, material, u_seg: int, v_seg: int):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u_seg, v_segments=v_seg, radius=1.0)
    rx, ry, rz = radii
    for v in bm.verts:
        v.co.x *= rx
        v.co.y *= ry
        v.co.z *= rz
    return finalize_bmesh_object(name, bm, collection, material, location=world_pos, rot_deg=rot_deg)


def build_smile(collection, material):
    """Optimized smile tube: n_arc=14, n_tube=8."""
    bm = bmesh.new()
    n_arc = 14
    n_tube = 8
    tube_r = 0.0115

    x_span = 0.064
    z_top = -0.090
    z_dip = 0.040

    spine_pts = []
    for i in range(n_arc + 1):
        t = (i / n_arc) * 2.0 - 1.0
        x = t * x_span
        z_rel = z_top - z_dip * (1.0 - t * t)
        y_surf, _ = eval_petal_y_at_xz(x, z_rel)
        spine_pts.append(Vector((x, y_surf - 0.005, z_rel)))

    rings = []
    for i, p in enumerate(spine_pts):
        p_prev = spine_pts[max(0, i - 1)]
        p_next = spine_pts[min(n_arc, i + 1)]
        tang = (p_next - p_prev).normalized()
        front = Vector((0.0, -1.0, 0.0))
        norm = tang.cross(front).normalized()
        bi = norm.cross(tang).normalized()

        end_taper = 0.55 + 0.45 * math.sin(math.pi * (i / n_arc))
        r = tube_r * end_taper

        ring = []
        for j in range(n_tube):
            ang = (2.0 * math.pi * j) / n_tube
            v = bm.verts.new(p + (math.cos(ang) * norm + math.sin(ang) * bi) * r)
            ring.append(v)
        rings.append(ring)

    for i in range(n_arc):
        for j in range(n_tube):
            nj = (j + 1) % n_tube
            bm.faces.new((rings[i][j], rings[i][nj], rings[i + 1][nj], rings[i + 1][j]))

    c0 = bm.verts.new(spine_pts[0] - (spine_pts[1] - spine_pts[0]).normalized() * 0.005)
    c1 = bm.verts.new(spine_pts[-1] + (spine_pts[-1] - spine_pts[-2]).normalized() * 0.005)
    for j in range(n_tube):
        nj = (j + 1) % n_tube
        bm.faces.new((c0, rings[0][nj], rings[0][j]))
        bm.faces.new((c1, rings[-1][j], rings[-1][nj]))

    return finalize_bmesh_object("MF_Smile", bm, collection, material, location=HEAD_CENTER_WORLD)


def build_face(collection, mats):
    eye_mat, highlight_mat, nose_mat, smile_mat = mats
    objs = []

    eye_specs = [
        ("MF_Eye_L", "MF_EyeHighlight_L", -0.120, 0.056, (0.064, 0.036, 0.106), (0.0, 6.0, 0.0)),
        ("MF_Eye_R", "MF_EyeHighlight_R", +0.120, 0.056, (0.064, 0.036, 0.106), (0.0, -6.0, 0.0)),
    ]
    for eye_name, hl_name, ex, ez_rel, radii, rot_deg in eye_specs:
        ey, _ = eval_petal_y_at_xz(ex, ez_rel)
        eye_world = HEAD_CENTER_WORLD + Vector((ex, ey - 0.006, ez_rel))
        objs.append(
            build_ellipsoid_part(eye_name, radii, eye_world, rot_deg, collection, eye_mat, u_seg=16, v_seg=10)
        )

        dx_n = -0.018 / radii[0]
        dz_n = 0.042 / radii[2]
        dy_eye = -radii[1] * math.sqrt(max(0.05, 1.0 - dx_n * dx_n - dz_n * dz_n))
        hl_world = eye_world + Vector((-0.018, dy_eye - 0.002, 0.042))
        objs.append(
            build_ellipsoid_part(
                hl_name, (0.014, 0.010, 0.017), hl_world, (8.0, 8.0, 0.0), collection, highlight_mat, u_seg=10, v_seg=6
            )
        )

    nx, nz_rel = 0.0, -0.020
    ny, _ = eval_petal_y_at_xz(nx, nz_rel)
    nose_world = HEAD_CENTER_WORLD + Vector((nx, ny - 0.008, nz_rel))
    objs.append(
        build_ellipsoid_part(
            "MF_NoseCenter", (0.048, 0.028, 0.065), nose_world, (0.0, 0.0, 0.0), collection, nose_mat, u_seg=14, v_seg=8
        )
    )
    objs.append(build_smile(collection, smile_mat))
    return objs


# ---------------------------------------------------------------------------
# 4-Bone Rigid Armature + Idle & WalkWobble Animations (Blender 5.3 Slotted)
# ---------------------------------------------------------------------------
def world_bbox_center(obj) -> Vector:
    mw = obj.matrix_world
    pts = [mw @ Vector(corner) for corner in obj.bound_box]
    return sum(pts, Vector((0.0, 0.0, 0.0))) / len(pts)


def build_armature_and_parent(mf_col, bone_assignments):
    """
    Create 4-bone MF_Armature at (0,0,0) and rigidly parent every mesh to its bone,
    computing exact matrix_parent_inverse and asserting zero world-space drift.
    """
    bpy.context.view_layer.update()
    orig_centers = {obj.name: (world_bbox_center(obj), obj.matrix_world.copy()) for obj, _ in bone_assignments}

    arm_data = bpy.data.armatures.new("MF_Armature_Data")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new("MF_Armature", arm_data)
    mf_col.objects.link(arm_obj)
    arm_obj.location = Vector((0.0, 0.0, 0.0))

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb_body = arm_data.edit_bones.new("Bone_Body")
    eb_body.head = Vector((0.0, 0.0, 0.0))
    eb_body.tail = Vector((0.0, 0.0, 0.55))
    eb_body.roll = 0.0

    eb_head = arm_data.edit_bones.new("Bone_Head")
    eb_head.head = HEAD_PIVOT_WORLD.copy()
    eb_head.tail = HEAD_PIVOT_WORLD + Vector((0.0, 0.0, 0.44))
    eb_head.parent = eb_body
    eb_head.use_connect = False
    eb_head.roll = 0.0

    leaf_l_head = stem_point_world(0.60)
    eb_leaf_l = arm_data.edit_bones.new("Bone_Leaf_L")
    eb_leaf_l.head = leaf_l_head
    eb_leaf_l.tail = leaf_l_head + Vector((-0.24, -0.05, 0.12))
    eb_leaf_l.parent = eb_body
    eb_leaf_l.use_connect = False
    eb_leaf_l.align_roll(Vector((0.0, -1.0, 0.0)))

    leaf_r_head = stem_point_world(0.32)
    eb_leaf_r = arm_data.edit_bones.new("Bone_Leaf_R")
    eb_leaf_r.head = leaf_r_head
    eb_leaf_r.tail = leaf_r_head + Vector((0.23, -0.05, 0.10))
    eb_leaf_r.parent = eb_body
    eb_leaf_r.use_connect = False
    eb_leaf_r.align_roll(Vector((0.0, -1.0, 0.0)))

    bpy.ops.object.mode_set(mode="OBJECT")

    for obj, bone_name in bone_assignments:
        orig_center, orig_mw = orig_centers[obj.name]
        bone = arm_data.bones[bone_name]
        tail_mat = arm_obj.matrix_world @ bone.matrix_local @ Matrix.Translation((0.0, bone.length, 0.0))
        obj.parent = arm_obj
        obj.parent_type = "BONE"
        obj.parent_bone = bone_name
        obj.matrix_parent_inverse = tail_mat.inverted()
        obj.matrix_world = orig_mw

    bpy.context.view_layer.update()

    # Assert exact world position preservation after bone parenting
    for obj, _ in bone_assignments:
        orig_center, _ = orig_centers[obj.name]
        new_center = world_bbox_center(obj)
        drift = (new_center - orig_center).length
        if drift >= 0.001:
            raise RuntimeError(f"Bone parenting drift on {obj.name}: {drift:.6f}m")

    print(f"BONE_PARENT_VERIFIED: {len(bone_assignments)} meshes parented with <0.001m drift")
    return arm_obj


def smooth_action_fcurves(action):
    """Apply smooth Bezier auto-clamped handles via Blender 5.3 slotted action API."""
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "BEZIER"
                        kp.handle_left_type = "AUTO_CLAMPED"
                        kp.handle_right_type = "AUTO_CLAMPED"


def author_animations(arm_obj):
    """Create Idle (frames 1..25) and WalkWobble (frames 1..25) NLA tracks on MF_Armature."""
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = 25

    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()

    bone_names = ["Bone_Body", "Bone_Head", "Bone_Leaf_L", "Bone_Leaf_R"]
    for bn in bone_names:
        pb = arm_obj.pose.bones[bn]
        pb.rotation_mode = "XYZ"
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")

    # 1. Idle Action (strictly neutral upright rest pose)
    idle_act = bpy.data.actions.new("Idle")
    arm_obj.animation_data.action = idle_act
    for frame in (1, 25):
        for bn in bone_names:
            pb = arm_obj.pose.bones[bn]
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
            pb.keyframe_insert(data_path="location", frame=frame)
            pb.keyframe_insert(data_path="rotation_euler", frame=frame)
    smooth_action_fcurves(idle_act)

    idle_track = arm_obj.animation_data.nla_tracks.new()
    idle_track.name = "Idle"
    idle_strip = idle_track.strips.new("Idle", 1, idle_act)
    idle_strip.name = "Idle"

    # 2. WalkWobble Action (playful left/right waddle loop across 1..25)
    walk_act = bpy.data.actions.new("WalkWobble")
    arm_obj.animation_data.action = walk_act

    keyframes = [1, 4, 7, 10, 13, 16, 19, 22, 25]
    for frame in keyframes:
        phase = 2.0 * math.pi * ((frame - 1) / 24.0)
        lag = phase - 0.55

        # Bone_Body: +Z rotation tilts top LEFT (-X), -Z rotation tilts top RIGHT (+X)
        pb_body = arm_obj.pose.bones["Bone_Body"]
        body_roll_z = math.radians(11.5) * math.sin(phase)
        body_yaw_y = math.radians(5.0) * math.sin(phase)
        body_pitch_x = math.radians(2.5) * (1.0 - math.cos(2.0 * phase)) * 0.5
        body_bounce_z = 0.042 * abs(math.cos(phase))
        pb_body.location = Vector((0.0, body_bounce_z, 0.0))  # Local +Y = world +Z!
        pb_body.rotation_euler = Euler((body_pitch_x, body_yaw_y, body_roll_z), "XYZ")
        pb_body.keyframe_insert(data_path="location", frame=frame)
        pb_body.keyframe_insert(data_path="rotation_euler", frame=frame)

        # Bone_Head: springy delayed follow-through wobble
        pb_head = arm_obj.pose.bones["Bone_Head"]
        head_roll_z = math.radians(7.5) * math.sin(lag)
        head_nod_x = math.radians(3.0) * math.sin(2.0 * lag)
        pb_head.location = Vector((0.0, 0.0, 0.0))
        pb_head.rotation_euler = Euler((head_nod_x, 0.0, head_roll_z), "XYZ")
        pb_head.keyframe_insert(data_path="location", frame=frame)
        pb_head.keyframe_insert(data_path="rotation_euler", frame=frame)

        # Mid leaves: rhythmic lively flutter
        pb_ll = arm_obj.pose.bones["Bone_Leaf_L"]
        pb_ll.location = Vector((0.0, 0.0, 0.0))
        pb_ll.rotation_euler = Euler((0.0, 0.0, math.radians(6.5) * math.sin(phase - 0.35)), "XYZ")
        pb_ll.keyframe_insert(data_path="location", frame=frame)
        pb_ll.keyframe_insert(data_path="rotation_euler", frame=frame)

        pb_lr = arm_obj.pose.bones["Bone_Leaf_R"]
        pb_lr.location = Vector((0.0, 0.0, 0.0))
        pb_lr.rotation_euler = Euler((0.0, 0.0, -math.radians(6.5) * math.sin(phase - 0.35)), "XYZ")
        pb_lr.keyframe_insert(data_path="location", frame=frame)
        pb_lr.keyframe_insert(data_path="rotation_euler", frame=frame)

    smooth_action_fcurves(walk_act)

    walk_track = arm_obj.animation_data.nla_tracks.new()
    walk_track.name = "WalkWobble"
    walk_strip = walk_track.strips.new("WalkWobble", 1, walk_act)
    walk_strip.name = "WalkWobble"

    # Clear active action so both NLA tracks control export cleanly
    arm_obj.animation_data.action = None
    # Reset pose bones to rest pose
    for bn in bone_names:
        pb = arm_obj.pose.bones[bn]
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")

    print("NLA_TRACKS:", [t.name for t in arm_obj.animation_data.nla_tracks])
    return idle_track, walk_track, idle_act, walk_act


# ---------------------------------------------------------------------------
# Preview Studio (Lights, Background, Turntable, Renders + Walk Wobble Strip)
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
        r, g, b = srgb_hex("#273044")
        lin = tuple(((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in (r, g, b))
        bg_node.inputs["Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
        bg_node.inputs["Strength"].default_value = 0.65

    bm_disc = bmesh.new()
    bmesh.ops.create_cone(bm_disc, cap_ends=True, cap_tris=False, segments=48, radius1=1.25, radius2=1.25, depth=0.02)
    disc_mat = create_solid_material("PreviewFloorMat", "#1F2636", roughness=0.90, specular=0.12)
    finalize_bmesh_object("Preview_TurntableDisc", bm_disc, studio_col, disc_mat, location=(0.0, 0.0, -0.011))

    def add_area_light(name, loc, target_loc, energy, size, color_rgb):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color_rgb
        lobj = bpy.data.objects.new(name, ldata)
        studio_col.objects.link(lobj)
        lobj.location = Vector(loc)
        direction = Vector(target_loc) - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lobj

    target = Vector((0.0, 0.0, 0.92))
    add_area_light("Studio_KeyLight", (2.1, -2.5, 2.4), target, energy=175.0, size=2.4, color_rgb=(1.0, 0.97, 0.94))
    add_area_light("Studio_FillLight", (-2.2, -2.0, 1.5), target, energy=90.0, size=2.8, color_rgb=(0.84, 0.92, 1.0))
    add_area_light("Studio_RimBackLight", (-1.4, 2.4, 2.2), target, energy=135.0, size=2.2, color_rgb=(0.90, 0.96, 1.0))
    add_area_light("Studio_BackFillLight", (1.8, 2.2, 1.4), target, energy=80.0, size=2.4, color_rgb=(0.92, 0.95, 1.0))

    cam_data = bpy.data.cameras.new("PreviewCamera")
    cam_data.lens = 48.0
    cam_obj = bpy.data.objects.new("PreviewCamera", cam_data)
    studio_col.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def aim_camera(cam_obj, cam_loc, target_loc):
    cam_obj.location = Vector(cam_loc)
    direction = Vector(target_loc) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def read_png_rgba(filepath: str) -> np.ndarray:
    img = bpy.data.images.load(filepath)
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    arr = buf.reshape((h, w, 4))
    return np.flipud(arr)


def stitch_preview_sheet(view_paths, out_path: str):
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

    sheet_img = save_rgba_png("Moonflower_PreviewSheet", grid, out_path, colorspace="sRGB")
    bpy.data.images.remove(sheet_img)


def stitch_strip(frame_paths, out_path: str):
    imgs = [read_png_rgba(p) for p in frame_paths]
    h, w, _ = imgs[0].shape
    n = len(imgs)
    strip = np.zeros((h, w * n, 4), dtype=np.float32)
    for idx, img in enumerate(imgs):
        strip[:, idx * w : (idx + 1) * w] = img
        if idx > 0:
            strip[:, idx * w - 2 : idx * w + 2, :3] = 0.35
    strip[..., 3] = 1.0
    strip_img = save_rgba_png("Moonflower_WalkWobble_Strip", strip, out_path, colorspace="sRGB")
    bpy.data.images.remove(strip_img)


# ---------------------------------------------------------------------------
# Main Build, Export & Render Pipeline
# ---------------------------------------------------------------------------
def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    mf_col = bpy.data.collections.new("Moonflower")
    scene.collection.children.link(mf_col)
    studio_col = bpy.data.collections.new("PreviewStudio")
    scene.collection.children.link(studio_col)

    flower_img, flower_em_img, foliage_img = generate_textures()

    petal_mat = create_image_material(
        "MF_Petal_Mat",
        flower_img,
        roughness=0.58,
        specular=0.26,
        subsurface=0.14,
        subsurface_scale=0.035,
        emission_img=flower_em_img,
        emission_strength=0.34,
    )
    foliage_mat = create_image_material(
        "MF_Foliage_Mat",
        foliage_img,
        roughness=0.60,
        specular=0.25,
        subsurface=0.10,
        subsurface_scale=0.03,
    )
    eye_mat = create_solid_material("MF_Eye_Mat", "#0B3247", roughness=0.14, specular=0.55, coat_weight=0.65, coat_roughness=0.07)
    highlight_mat = create_solid_material("MF_EyeHighlight_Mat", "#FFFFFF", roughness=0.06, emission_strength=0.32)
    nose_mat = create_solid_material("MF_Nose_Mat", "#EBF574", roughness=0.32, specular=0.25, emission_strength=0.40)
    smile_mat = create_solid_material("MF_Smile_Mat", "#0D384F", roughness=0.28, specular=0.35)

    # Build optimized meshes in world space
    rosette = build_basal_rosette(mf_col, foliage_mat)
    stem = build_stem(mf_col, foliage_mat)
    leaf_l, leaf_r = build_mid_leaves(mf_col, foliage_mat)
    petals = build_petals(mf_col, petal_mat)
    calyx = build_calyx(mf_col, foliage_mat)
    face_objs = build_face(mf_col, (eye_mat, highlight_mat, nose_mat, smile_mat))

    bone_assignments = [
        (rosette, "Bone_Body"),
        (stem, "Bone_Body"),
        (leaf_l, "Bone_Leaf_L"),
        (leaf_r, "Bone_Leaf_R"),
        (petals, "Bone_Head"),
        (calyx, "Bone_Head"),
    ] + [(fo, "Bone_Head") for fo in face_objs]

    arm_obj = build_armature_and_parent(mf_col, bone_assignments)
    idle_track, walk_track, idle_act, walk_act = author_animations(arm_obj)

    cam_obj = setup_preview_studio(studio_col)
    look_target = Vector((0.0, 0.0, 0.90))
    aim_camera(cam_obj, (1.55, -2.55, 1.18), look_target)

    # Metrics before saving
    bpy.context.view_layer.update()
    total_verts = 0
    total_polys = 0
    total_tris = 0
    min_pt = Vector((1e9, 1e9, 1e9))
    max_pt = Vector((-1e9, -1e9, -1e9))
    for obj in mf_col.objects:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        total_verts += len(mesh.vertices)
        total_polys += len(mesh.polygons)
        total_tris += sum(max(1, len(p.vertices) - 2) for p in mesh.polygons)
        mw = obj.matrix_world
        for v in mesh.vertices:
            wp = mw @ v.co
            min_pt.x = min(min_pt.x, wp.x)
            min_pt.y = min(min_pt.y, wp.y)
            min_pt.z = min(min_pt.z, wp.z)
            max_pt.x = max(max_pt.x, wp.x)
            max_pt.y = max(max_pt.y, wp.y)
            max_pt.z = max(max_pt.z, wp.z)

    print(
        f"MOONFLOWER_STATS: verts={total_verts} polys={total_polys} tris={total_tris} "
        f"width={max_pt.x - min_pt.x:.3f}m depth={max_pt.y - min_pt.y:.3f}m "
        f"min_z={min_pt.z:.4f}m max_z={max_pt.z:.3f}m"
    )

    # Save Moonflower.blend in upright rest pose with packed textures & both NLA tracks unmuted
    idle_track.mute = False
    walk_track.mute = False
    scene.frame_set(1)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"SAVED_BLEND: {BLEND_PATH}")

    # Export FBX into Unity Assets/Resources/Models/Moonflower/Moonflower.fbx
    bpy.ops.object.select_all(action="DESELECT")
    for obj in mf_col.objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=FBX_PATH,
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
    print(f"EXPORTED_FBX: {FBX_PATH}")

    # 1. Render 4-angle static sheet (using upright Idle pose)
    walk_track.mute = True
    idle_track.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    views = [
        ("front", (0.0, -2.95, 0.96)),
        ("three_quarter", (1.65, -2.50, 1.18)),
        ("side", (2.95, 0.0, 0.98)),
        ("back_three_quarter", (-1.75, 2.40, 1.22)),
    ]
    view_paths = []
    for name, cam_pos in views:
        out_png = os.path.join(PREVIEW_DIR, f"{name}.png")
        aim_camera(cam_obj, cam_pos, look_target)
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        view_paths.append(out_png)
        print(f"RENDERED: {out_png}")

    sheet_path = os.path.join(PREVIEW_DIR, "Moonflower_PreviewSheet.png")
    stitch_preview_sheet(view_paths, sheet_path)
    print(f"PREVIEW_SHEET: {sheet_path}")

    # 2. Render 3-frame WalkWobble strip (Frame 1 Upright, Frame 7 Wobble Left, Frame 19 Wobble Right)
    idle_track.mute = True
    walk_track.mute = False
    aim_camera(cam_obj, (0.0, -2.95, 0.96), look_target)

    wobble_paths = []
    for frame_num, label in [(1, "upright"), (7, "wobble_left"), (19, "wobble_right")]:
        scene.frame_set(frame_num)
        bpy.context.view_layer.update()
        out_png = os.path.join(PREVIEW_DIR, f"walk_{frame_num}_{label}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        wobble_paths.append(out_png)
        print(f"RENDERED_WALK: {out_png}")

    strip_path = os.path.join(PREVIEW_DIR, "Moonflower_WalkWobble_Strip.png")
    stitch_strip(wobble_paths, strip_path)
    print(f"WALK_STRIP: {strip_path}")


if __name__ == "__main__":
    main()
