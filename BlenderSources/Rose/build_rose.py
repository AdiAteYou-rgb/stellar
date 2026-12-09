"""
Build an original, sassy stylized 3D Rose character in Blender 5.3.1 with:
- Articulated 11-petal 2-tier rose blossom (curls forward into a closed rosebud cannon)
- Sassy half-lidded expression (almond golden eyes, winged lashes, arched brow, smirk)
- Vine arms (left hand on hip, right rosebud thorn-blaster arm) + leaf dress + thorns
- 4 NLA animations: Idle, WalkWobble, AttackNormal (arm extends to shoot),
  AttackLaser (curls into a rose and blasts big laser from center of petals)
- Strictly saves ONLY under BlenderSources/Rose/ (nothing written into Assets/).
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
# Paths & Constants
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
TEXTURE_DIR = os.path.join(SCRIPT_DIR, "textures")
PREVIEW_DIR = os.path.join(SCRIPT_DIR, "previews")
BLEND_PATH = os.path.join(SCRIPT_DIR, "Rose.blend")
UNITY_MODEL_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "Rose")
UNITY_TEX_DIR = os.path.join(UNITY_MODEL_DIR, "Textures")
FBX_PATH = os.path.join(UNITY_MODEL_DIR, "Rose.fbx")

HEAD_CENTER_WORLD = Vector((0.0, 0.0, 1.38))
HEAD_PIVOT_WORLD = Vector((0.0, 0.02, 1.12))


def ensure_dirs():
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(UNITY_MODEL_DIR, exist_ok=True)
    os.makedirs(UNITY_TEX_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Texture Generation (Pure NumPy -> Blender PNG)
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
    size = 1024
    u_lin = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v_lin = np.linspace(1.0, 0.0, size, dtype=np.float32)
    uu, vv = np.meshgrid(u_lin, v_lin)

    # 1. Rose Petal BaseColor (v=0 deep burgundy base -> v=1 coral-pink lip)
    center_dist = np.abs(uu - 0.5) * 2.0
    petal_t = np.clip(0.84 * vv + 0.16 * center_dist, 0.0, 1.0)
    petal_stops = [
        (0.00, "#420518"),  # Deep wine-burgundy petal base
        (0.28, "#8E0B2D"),  # Rich royal velvet crimson
        (0.62, "#D61B49"),  # Vibrant ruby rose
        (0.86, "#F74978"),  # Luminous rose-coral upper petal
        (1.00, "#FF7BA2"),  # Soft pink curled lip highlight
    ]
    petal_rgb = build_palette_ramp(petal_t, petal_stops)
    # Delicate painted vertical petal veins
    vein_wave = np.exp(-((np.sin((uu - 0.5) * 14.0 * np.pi)) / 0.25) ** 2)
    vein_mask = np.clip(vv * 1.4, 0.0, 1.0) * (1.0 - 0.45 * vv ** 3)
    petal_rgb = np.clip(petal_rgb + 0.040 * vein_wave[..., None] * vein_mask[..., None], 0.0, 1.0)

    petal_rgba = np.ones((size, size, 4), dtype=np.float32)
    petal_rgba[..., :3] = petal_rgb
    petal_img = save_rgba_png(
        "Rose_Petal_BaseColor",
        petal_rgba,
        os.path.join(TEXTURE_DIR, "Rose_Petal_BaseColor.png"),
    )

    # 2. Rose Face BaseColor (radial blush porcelain center -> rich crimson outer edge)
    fx = (uu - 0.5) * 2.0
    fy = (vv - 0.5) * 2.0
    fr = np.clip(np.hypot(fx, fy), 0.0, 1.25)
    face_stops = [
        (0.00, "#FFE8EF"),  # Warm rose-porcelain highlight center
        (0.32, "#FBC8D8"),  # Soft blush petal skin
        (0.58, "#EE7B9F"),  # Warm coral-rose cheek shade
        (0.78, "#C21C47"),  # Rich crimson petal transition
        (1.00, "#8E0B2D"),  # Deep crimson outer rim
    ]
    face_rgb = build_palette_ramp(fr, face_stops)
    # Subtle soft rosy cheek blush ovals on left/right lower cheeks
    cheek_l = np.exp(-(((fx + 0.36) / 0.18) ** 2 + ((fy + 0.14) / 0.12) ** 2))
    cheek_r = np.exp(-(((fx - 0.36) / 0.18) ** 2 + ((fy + 0.14) / 0.12) ** 2))
    blush_col = np.array(srgb_hex("#FF6688"), dtype=np.float32)
    cheek_mask = np.clip((cheek_l + cheek_r) * 0.30, 0.0, 0.35)[..., None]
    face_rgb = face_rgb * (1.0 - cheek_mask) + blush_col * cheek_mask

    face_rgba = np.ones((size, size, 4), dtype=np.float32)
    face_rgba[..., :3] = face_rgb
    face_img = save_rgba_png(
        "Rose_Face_BaseColor",
        face_rgba,
        os.path.join(TEXTURE_DIR, "Rose_Face_BaseColor.png"),
    )

    # 3. Foliage BaseColor (deep forest emerald -> sunlit leaf green)
    fol_t = np.clip(0.55 * vv + 0.33 * center_dist + 0.12 * (vv * center_dist), 0.0, 1.0)
    foliage_stops = [
        (0.00, "#123319"),  # Deep aristocratic forest emerald
        (0.34, "#1E592B"),  # Rich emerald-jade stem
        (0.68, "#33873E"),  # Lush emerald leaf
        (0.90, "#5EB04F"),  # Fresh sunlit edge highlight
        (1.00, "#7CCB63"),
    ]
    fol_rgb = build_palette_ramp(fol_t, foliage_stops)
    midrib = np.exp(-((uu - 0.5) / 0.030) ** 2) * (1.0 - 0.4 * vv)
    lat_veins = (
        np.exp(-((np.sin((vv - 0.30 * center_dist) * 8.0 * np.pi)) / 0.24) ** 2)
        * np.clip(center_dist * 2.0, 0.0, 1.0)
        * (1.0 - center_dist ** 3)
    )
    fol_rgb = np.clip(fol_rgb + 0.045 * midrib[..., None] + 0.025 * lat_veins[..., None], 0.0, 1.0)

    fol_rgba = np.ones((size, size, 4), dtype=np.float32)
    fol_rgba[..., :3] = fol_rgb
    foliage_img = save_rgba_png(
        "Rose_Foliage_BaseColor",
        fol_rgba,
        os.path.join(TEXTURE_DIR, "Rose_Foliage_BaseColor.png"),
    )

    return petal_img, face_img, foliage_img


# ---------------------------------------------------------------------------
# Materials (Blender 5.3 Principled BSDF)
# ---------------------------------------------------------------------------
def create_image_material(name: str, img: bpy.types.Image, roughness: float, specular: float = 0.32, subsurface: float = 0.10):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Subsurface Weight"].default_value = subsurface
    bsdf.inputs["Subsurface Scale"].default_value = 0.032

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "EXTEND"
    tex.location = (-320, 220)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def create_solid_material(
    name: str,
    hex_color: str,
    roughness: float,
    specular: float = 0.45,
    coat_weight: float = 0.0,
    emission_hex: str = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    rgba = srgb_to_linear_rgba(hex_color)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Coat Weight"].default_value = coat_weight
    bsdf.inputs["Alpha"].default_value = alpha
    if emission_strength > 0.0:
        em_rgba = srgb_to_linear_rgba(emission_hex or hex_color)
        bsdf.inputs["Emission Color"].default_value = em_rgba
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


# ---------------------------------------------------------------------------
# Mesh Helpers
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


def build_tube_along_points(pts, radii, n_seg: int = 12, cap_ends: bool = True):
    """Build a closed smooth tube along `pts` with per-ring `radii` and UVs."""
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


def build_sculpted_leaf_bmesh(
    length: float,
    max_width: float,
    thickness: float,
    arch: float,
    v_fold: float,
    tip_curl: float = 0.0,
    base_embed: float = 0.03,
    n_len: int = 10,
    n_wid: int = 4,
):
    """
    Local axes: +X length from base (0) -> tip (length), Y width, Z thickness/arch.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    top_grid = []
    bot_grid = []

    for i in range(n_len + 1):
        s = i / n_len
        x = -base_embed + s * (length + base_embed)
        # Stylish slightly soft-pointed couture dress leaf (not overly needle-sharp)
        belly = math.sin(math.pi * (0.06 + 0.86 * s))
        half_w = 0.5 * max_width * (0.95 * belly + 0.14 * (1.0 - s) ** 4.0)
        z_arch = arch * math.sin(math.pi * (s ** 0.85)) - tip_curl * max(0.0, s - 0.65) ** 2.0
        local_thick = thickness * (0.35 + 0.65 * math.sin(math.pi * (s ** 0.65))) * (1.0 - 0.72 * s ** 3.0)

        top_row = []
        bot_row = []
        for j in range(n_wid + 1):
            wf = (j / n_wid) * 2.0 - 1.0
            y = wf * half_w
            edge_round = math.sqrt(max(0.0, 1.0 - (wf ** 2) * 0.96))
            z_mid = z_arch + v_fold * abs(wf) * math.sin(math.pi * s)
            ht = 0.5 * local_thick * (0.20 + 0.80 * edge_round)

            vt = bm.verts.new((x, y, z_mid + ht))
            vb = bm.verts.new((x, y, z_mid - ht))
            uv = (0.5 + 0.48 * wf, s)
            top_row.append((vt, uv))
            bot_row.append((vb, uv))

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


def merge_bmesh(dst_bm, src_bm, xform_matrix: Matrix = None):
    if xform_matrix is not None:
        bmesh.ops.transform(src_bm, matrix=xform_matrix, verts=src_bm.verts)
    tmp = bpy.data.meshes.new("_tmp_merge")
    src_bm.to_mesh(tmp)
    src_bm.free()
    dst_bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)


# ---------------------------------------------------------------------------
# Character Parts
# ---------------------------------------------------------------------------
def build_leaf_dress(collection, foliage_mat, petal_mat):
    """6-petal flared couture emerald leaf gown grounded at Z=0 + crimson waist sash."""
    bm_dress = bmesh.new()
    bm_dress.loops.layers.uv.new("UVMap")

    n_leaves = 6
    for k in range(n_leaves):
        ang = math.radians(k * 60.0 + 18.0)
        bm_leaf = build_sculpted_leaf_bmesh(
            length=0.58,
            max_width=0.31,
            thickness=0.032,
            arch=0.042,
            v_fold=0.025,
            tip_curl=-0.12,  # Subtle outward hem flare
            base_embed=0.02,
            n_len=10,
            n_wid=4,
        )
        # Orient +X downward and flared outward by ~32 deg from vertical
        # Local +Z points outward-front along radial vector
        rad = Vector((math.cos(ang), math.sin(ang), 0.0)).normalized()
        side = Vector((-math.sin(ang), math.cos(ang), 0.0)).normalized()
        x_ax = (rad * 0.44 + Vector((0.0, 0.0, -0.90))).normalized()  # Downward-outward skirt drape
        y_ax = side
        z_ax = x_ax.cross(y_ax).normalized()
        if z_ax.dot(rad) < 0:
            z_ax = -z_ax
            y_ax = -y_ax

        waist_pt = Vector((-0.02, 0.0, 0.56)) + rad * 0.075
        mat = Matrix((
            (x_ax.x, y_ax.x, z_ax.x, waist_pt.x),
            (x_ax.y, y_ax.y, z_ax.y, waist_pt.y),
            (x_ax.z, y_ax.z, z_ax.z, waist_pt.z),
            (0.0, 0.0, 0.0, 1.0),
        ))
        merge_bmesh(bm_dress, bm_leaf, mat)

    # Shift dress cleanly so lowest hem touches Z = 0.002m
    min_z = min(v.co.z for v in bm_dress.verts)
    if min_z != 0.002:
        dz = 0.002 - min_z
        for v in bm_dress.verts:
            v.co.z += dz

    dress_obj = finalize_bmesh_object("RS_LeafDress", bm_dress, collection, foliage_mat)

    # Stylish contoured crimson petal-belt sash around Z = 0.56 (tapered organic band, no flat cylinder edges)
    bm_sash = bmesh.new()
    uv_s = bm_sash.loops.layers.uv.new("UVMap")
    n_sb = 24
    n_sr = 7
    sash_rings = []
    for j in range(n_sr):
        v_frac = (j / (n_sr - 1)) * 2.0 - 1.0  # -1 .. +1
        z_off = 0.565 + v_frac * 0.044
        r_belt = 0.112 - 0.018 * (v_frac * v_frac) + (0.008 if v_frac < 0 else 0.0)
        ring = []
        for i in range(n_sb):
            ang = (2.0 * math.pi * i) / n_sb
            # Slight front V-dip for chic couture waist line
            dip = -0.018 * max(0.0, -math.sin(ang)) * (1.0 - abs(v_frac) * 0.4)
            v = bm_sash.verts.new((-0.02 + math.cos(ang) * r_belt, math.sin(ang) * r_belt, z_off + dip))
            ring.append((v, i / n_sb, j / (n_sr - 1)))
        sash_rings.append(ring)
    for j in range(n_sr - 1):
        for i in range(n_sb):
            ni = (i + 1) % n_sb
            f = bm_sash.faces.new((sash_rings[j][i][0], sash_rings[j][ni][0], sash_rings[j + 1][ni][0], sash_rings[j + 1][i][0]))
            v0 = 0.20 + 0.55 * (j / (n_sr - 1))
            v1 = 0.20 + 0.55 * ((j + 1) / (n_sr - 1))
            for loop, uv in zip(f.loops, [(0.2, v0), (0.8, v0), (0.8, v1), (0.2, v1)]):
                loop[uv_s].uv = uv

    # Hip knot + two flowing ribbon tails
    for tail_ang, tail_len in [(152.0, 0.24), (178.0, 0.18)]:
        bm_tail = build_sculpted_leaf_bmesh(
            length=tail_len, max_width=0.072, thickness=0.016, arch=0.020, v_fold=0.008, n_len=6, n_wid=2
        )
        rad = Vector((math.cos(math.radians(tail_ang)), math.sin(math.radians(tail_ang)), 0.0))
        x_ax = (rad * 0.48 + Vector((0.0, -0.22, -0.85))).normalized()
        y_ax = Vector((0.0, 0.0, 1.0)).cross(x_ax).normalized()
        z_ax = x_ax.cross(y_ax).normalized()
        mat = Matrix((
            (x_ax.x, y_ax.x, z_ax.x, -0.10),
            (x_ax.y, y_ax.y, z_ax.y, -0.04),
            (x_ax.z, y_ax.z, z_ax.z, 0.55),
            (0.0, 0.0, 0.0, 1.0),
        ))
        merge_bmesh(bm_sash, bm_tail, mat)

    sash_obj = finalize_bmesh_object("RS_WaistSash", bm_sash, collection, petal_mat)
    return dress_obj, sash_obj


def stem_spine_world(t: float) -> Vector:
    """Confident contrapposto hip-pop curve from waist (0.48) up to neck (1.16)."""
    ctrl = [
        Vector((-0.02, 0.00, 0.48)),
        Vector((-0.055, -0.01, 0.64)),   # Sassy hip curve left
        Vector((0.025, 0.01, 0.88)),     # Sweeping torso poise right
        Vector((0.00, 0.02, 1.15)),      # Centered proud neck
    ]
    return eval_catmull_rom(ctrl, t)


def build_stem_and_collar(collection, foliage_mat, petal_mat):
    """Sleek stem torso + 3 sculpted rose thorns + popped 5-leaf royal sepal collar."""
    n_rings = 18
    pts = [stem_spine_world(i / n_rings) for i in range(n_rings + 1)]
    radii = [0.072 - 0.022 * math.sin(math.pi * (i / n_rings)) + 0.016 * ((i / n_rings) ** 2) for i in range(n_rings + 1)]
    bm_stem = build_tube_along_points(pts, radii, n_seg=12, cap_ends=True)

    # Add 3 sleek stylized rose thorns along side/back of stem
    thorn_specs = [
        (0.38, Vector((0.85, 0.45, 0.25))),
        (0.62, Vector((-0.75, 0.55, 0.22))),
        (0.80, Vector((0.65, 0.65, 0.28))),
    ]
    for t_pos, dir_v in thorn_specs:
        base_p = stem_spine_world(t_pos) + dir_v.normalized() * 0.032
        bm_th = bmesh.new()
        uv_th = bm_th.loops.layers.uv.new("UVMap")
        bmesh.ops.create_cone(bm_th, cap_ends=True, cap_tris=False, segments=8, radius1=0.024, radius2=0.002, depth=0.075)
        for v in bm_th.verts:
            v.co.z += 0.035
        for f in bm_th.faces:
            for loop in f.loops:
                loop[uv_th].uv = (0.5, 0.15)
        rot_q = Vector((0.0, 0.0, 1.0)).rotation_difference(dir_v.normalized())
        mat = Matrix.Translation(base_p) @ rot_q.to_matrix().to_4x4()
        merge_bmesh(bm_stem, bm_th, mat)

    stem_obj = finalize_bmesh_object("RS_Stem", bm_stem, collection, foliage_mat)

    # Popped Royal Sepal Collar around neck Z = 1.03 (wider flared queen collar, doesn't poke chin!)
    bm_collar = bmesh.new()
    bm_collar.loops.layers.uv.new("UVMap")
    for k in range(5):
        ang = math.radians(k * 72.0 + 36.0)
        rad = Vector((math.cos(ang), math.sin(ang), 0.0))
        side = Vector((-math.sin(ang), math.cos(ang), 0.0))
        bm_sep = build_sculpted_leaf_bmesh(
            length=0.21, max_width=0.105, thickness=0.022, arch=0.028, v_fold=0.014, base_embed=0.02, n_len=7, n_wid=4
        )
        # Flare wider outward so collar frames the neck gracefully below the face
        x_ax = (rad * 0.90 + Vector((0.0, 0.0, 0.44))).normalized()
        y_ax = side
        z_ax = x_ax.cross(y_ax).normalized()
        if z_ax.z < 0:
            z_ax = -z_ax
            y_ax = -y_ax
        neck_pt = Vector((0.0, 0.02, 1.045)) + rad * 0.042
        mat = Matrix((
            (x_ax.x, y_ax.x, z_ax.x, neck_pt.x),
            (x_ax.y, y_ax.y, z_ax.y, neck_pt.y),
            (x_ax.z, y_ax.z, z_ax.z, neck_pt.z),
            (0.0, 0.0, 0.0, 1.0),
        ))
        merge_bmesh(bm_collar, bm_sep, mat)

    collar_obj = finalize_bmesh_object("RS_Collar", bm_collar, collection, foliage_mat)
    return stem_obj, collar_obj


def build_arms(collection, foliage_mat, petal_mat, crystal_mat):
    """
    Build sassy left hip-rest vine arm (RS_Arm_L) and poised right shooting vine arm
    with a sleek crimson rosebud blaster cuff (RS_Arm_R, RS_ThornCuff, RS_WristCrystal)
    that swings cleanly forward (-Y) in AttackNormal.
    """
    # Left Arm (-X): curved from shoulder onto left hip sash
    arm_l_ctrl = [
        Vector((-0.03, 0.00, 0.94)),
        Vector((-0.18, -0.02, 0.89)),
        Vector((-0.26, -0.03, 0.77)),
        Vector((-0.18, -0.04, 0.64)),
        Vector((-0.10, -0.03, 0.57)),
    ]
    pts_l = [eval_catmull_rom(arm_l_ctrl, i / 14.0) for i in range(15)]
    rad_l = [0.032 - 0.008 * math.sin(math.pi * (i / 14.0)) for i in range(15)]
    rad_l[-1] = 0.036
    bm_al = build_tube_along_points(pts_l, rad_l, n_seg=10)
    bm_cuff_l = build_sculpted_leaf_bmesh(0.11, 0.065, 0.018, 0.015, 0.008, n_len=5, n_wid=2)
    mat_cl = Matrix.Translation(pts_l[-1] + Vector((-0.02, -0.01, 0.02))) @ Euler((0.4, 0.5, 2.2), "XYZ").to_matrix().to_4x4()
    merge_bmesh(bm_al, bm_cuff_l, mat_cl)
    arm_l_obj = finalize_bmesh_object("RS_Arm_L", bm_al, collection, foliage_mat)

    # Right Arm (+X): gracefully poised out/down at her right side in Idle,
    # slightly longer sleek reach so AttackNormal clearly extends her arm straight out to shoot!
    arm_r_ctrl = [
        Vector((0.03, 0.00, 0.94)),
        Vector((0.16, -0.03, 0.86)),
        Vector((0.29, -0.07, 0.76)),
        Vector((0.40, -0.12, 0.67)),
    ]
    pts_r = [eval_catmull_rom(arm_r_ctrl, i / 14.0) for i in range(15)]
    rad_r = [0.032 - 0.006 * math.sin(math.pi * (i / 14.0)) for i in range(15)]
    bm_ar = build_tube_along_points(pts_r, rad_r, n_seg=10)
    arm_r_obj = finalize_bmesh_object("RS_Arm_R", bm_ar, collection, foliage_mat)

    wrist_pos = pts_r[-1]
    wrist_dir = (pts_r[-1] - Vector((0.03, 0.00, 0.94))).normalized()
    wrist_rot = Vector((0.0, 0.0, 1.0)).rotation_difference(wrist_dir)

    # Sleek 5-petal forward-cupped crimson rosebud blaster cuff around the wrist tip
    bm_cuff = bmesh.new()
    bm_cuff.loops.layers.uv.new("UVMap")
    for k in range(5):
        c_ang = math.radians(k * 72.0)
        bm_cp = build_sculpted_leaf_bmesh(0.11, 0.056, 0.015, 0.016, 0.010, n_len=6, n_wid=2)
        rad_local = Vector((math.cos(c_ang), math.sin(c_ang), 0.0))
        # Cupped forward at ~22 deg flare around emitter crystal (not sticking 90 deg sideways)
        x_loc = (Vector((0.0, 0.0, 1.0)) * 0.91 + rad_local * 0.41).normalized()
        y_loc = Vector((-math.sin(c_ang), math.cos(c_ang), 0.0))
        z_loc = x_loc.cross(y_loc).normalized()
        m_loc = Matrix((
            (x_loc.x, y_loc.x, z_loc.x, rad_local.x * 0.020),
            (x_loc.y, y_loc.y, z_loc.y, rad_local.y * 0.020),
            (x_loc.z, y_loc.z, z_loc.z, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        ))
        m_world = Matrix.Translation(wrist_pos - wrist_dir * 0.025) @ wrist_rot.to_matrix().to_4x4() @ m_loc
        merge_bmesh(bm_cuff, bm_cp, m_world)
    cuff_obj = finalize_bmesh_object("RS_ThornCuff", bm_cuff, collection, petal_mat)

    # Faceted glowing ruby-magenta crystal emitter tip at wrist palm
    bm_cry = bmesh.new()
    bmesh.ops.create_icosphere(bm_cry, subdivisions=1, radius=1.0)
    for v in bm_cry.verts:
        v.co.x *= 0.032
        v.co.y *= 0.032
        v.co.z *= 0.058
    m_cry = Matrix.Translation(wrist_pos + wrist_dir * 0.045) @ wrist_rot.to_matrix().to_4x4()
    bmesh.ops.transform(bm_cry, matrix=m_cry, verts=bm_cry.verts)
    crystal_obj = finalize_bmesh_object("RS_WristCrystal", bm_cry, collection, crystal_mat)

    return arm_l_obj, arm_r_obj, cuff_obj, crystal_obj, wrist_pos, wrist_dir


def build_sassy_head_and_face(collection, face_mat, foliage_mat, mats):
    """
    Build RS_FaceHead, RS_BackCalyx, and sassy expression parts
    (almond half-lidded golden eyes, winged lashes, asymmetric brows, side smirk).
    """
    eye_mat, iris_mat, hl_mat, lid_mat, dark_mat = mats
    objs = []

    # Sculpted rose face cushion (front faces -Y)
    bm_head = bmesh.new()
    uv_h = bm_head.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm_head, u_segments=26, v_segments=16, radius=1.0)
    rx, ry, rz = 0.225, 0.145, 0.235
    for v in bm_head.verts:
        v.co.x *= rx
        v.co.y *= ry
        v.co.z *= rz
    for f in bm_head.faces:
        for loop in f.loops:
            u = 0.5 + 0.45 * (loop.vert.co.x / rx)
            v = 0.5 + 0.45 * (loop.vert.co.z / rz)
            loop[uv_h].uv = (u, v)

    face_head = finalize_bmesh_object("RS_FaceHead", bm_head, collection, face_mat, location=HEAD_CENTER_WORLD)
    objs.append(face_head)

    # Emerald back rose receptacle cup + 5 sculpted green sepals hugging back of red petals
    bm_back = bmesh.new()
    uv_b = bm_back.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm_back, u_segments=16, v_segments=10, radius=1.0)
    for v in bm_back.verts:
        v.co.x *= 0.215
        v.co.y = 0.095 + v.co.y * 0.095
        v.co.z = -0.02 + v.co.z * 0.215
    for f in bm_back.faces:
        for loop in f.loops:
            loop[uv_b].uv = (0.5, 0.25 + 0.35 * max(0.0, loop.vert.co.y))
    for k in range(5):
        ang_rad = math.radians(90.0 + 36.0 + k * 72.0)
        rad = Vector((math.cos(ang_rad), 0.0, math.sin(ang_rad))).normalized()
        side = Vector((-rad.z, 0.0, rad.x)).normalized()
        bm_sep = build_sculpted_leaf_bmesh(
            length=0.30, max_width=0.14, thickness=0.028, arch=0.045, v_fold=0.015, base_embed=0.02, n_len=7, n_wid=4
        )
        x_ax = (rad * 0.94 + Vector((0.0, -0.34, 0.0))).normalized()
        y_ax = side
        z_ax = x_ax.cross(y_ax).normalized()
        if z_ax.y < 0:
            z_ax = -z_ax
            y_ax = -y_ax
        m_sep = Matrix((
            (x_ax.x, y_ax.x, z_ax.x, rad.x * 0.08),
            (x_ax.y, y_ax.y, z_ax.y, 0.145),
            (x_ax.z, y_ax.z, z_ax.z, rad.z * 0.08 - 0.02),
            (0.0, 0.0, 0.0, 1.0),
        ))
        merge_bmesh(bm_back, bm_sep, m_sep)
    back_calyx = finalize_bmesh_object("RS_BackCalyx", bm_back, collection, foliage_mat, location=HEAD_CENTER_WORLD)
    objs.append(back_calyx)

    def head_front_y(x: float, z_rel: float) -> float:
        nx = x / rx
        nz = z_rel / rz
        inside = max(0.05, 1.0 - nx * nx - nz * nz)
        return -ry * math.sqrt(inside)

    def make_ellipsoid(name, radii, local_pos, rot_deg, mat, u_seg=16, v_seg=10):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=u_seg, v_segments=v_seg, radius=1.0)
        for v in bm.verts:
            v.co.x *= radii[0]
            v.co.y *= radii[1]
            v.co.z *= radii[2]
        return finalize_bmesh_object(name, bm, collection, mat, location=HEAD_CENTER_WORLD + local_pos, rot_deg=rot_deg)

    # Sassy almond half-lidded eyes (-X = viewer left, +X = viewer right)
    eye_specs = [
        ("L", -0.082, 0.032, (0.046, 0.028, 0.062), (0.0, 11.0, -14.0), (0.0, 14.0, -6.0)),
        ("R", +0.082, 0.032, (0.046, 0.028, 0.062), (0.0, -11.0, 14.0), (0.0, -14.0, 6.0)),
    ]
    for side_tag, ex, ez_rel, e_rad, e_rot, lid_rot in eye_specs:
        ey = head_front_y(ex, ez_rel)
        eye_loc = Vector((ex, ey - 0.004, ez_rel))
        objs.append(make_ellipsoid(f"RS_Eye_{side_tag}", e_rad, eye_loc, e_rot, eye_mat, 16, 10))

        # Luminous golden-amber iris perched flush on lower-front of dark plum eye
        iris_loc = eye_loc + Vector((0.0, -e_rad[1] * 0.72, -0.008))
        objs.append(make_ellipsoid(f"RS_Iris_{side_tag}", (0.028, 0.014, 0.036), iris_loc, e_rot, iris_mat, 14, 8))

        # Crisp white highlight glint
        hl_loc = eye_loc + Vector((-0.015, -e_rad[1] * 0.88, +0.016))
        objs.append(make_ellipsoid(f"RS_EyeHighlight_{side_tag}", (0.010, 0.008, 0.012), hl_loc, (0, 0, 0), hl_mat, 10, 6))

        # Heavy half-lidded crimson eyelid covering upper half of eye for sassy gaze
        bm_lid = bmesh.new()
        bmesh.ops.create_uvsphere(bm_lid, u_segments=14, v_segments=8, radius=1.0)
        for v in bm_lid.verts:
            if v.co.z < -0.05:
                v.co.z = -0.05
            v.co.x *= e_rad[0] * 1.12
            v.co.y *= e_rad[1] * 1.14
            v.co.z *= e_rad[2] * 1.05
        lid_loc = eye_loc + Vector((0.0, -0.004, +0.006))
        objs.append(finalize_bmesh_object(f"RS_Eyelid_{side_tag}", bm_lid, collection, lid_mat, location=HEAD_CENTER_WORLD + lid_loc, rot_deg=lid_rot))

        # Dramatic winged dark eyeliner / lash flick on outer upper lid
        sign_x = -1.0 if side_tag == "L" else 1.0
        lash_pts = [
            eye_loc + Vector((-sign_x * 0.025, -e_rad[1] * 0.96, +0.014)),
            eye_loc + Vector((sign_x * 0.022, -e_rad[1] * 1.04, +0.016)),
            eye_loc + Vector((sign_x * 0.058, -e_rad[1] * 0.65, +0.036)),
        ]
        bm_lash = build_tube_along_points(lash_pts, [0.005, 0.0085, 0.0025], n_seg=8)
        objs.append(finalize_bmesh_object(f"RS_Lash_{side_tag}", bm_lash, collection, dark_mat, location=HEAD_CENTER_WORLD))

    # Asymmetrical raised eyebrows (+X brow arched higher!)
    brow_l_pts = [
        Vector((-0.118, head_front_y(-0.118, 0.095) - 0.010, 0.095)),
        Vector((-0.075, head_front_y(-0.075, 0.110) - 0.012, 0.110)),
        Vector((-0.042, head_front_y(-0.042, 0.102) - 0.010, 0.102)),
    ]
    brow_r_pts = [
        Vector((0.042, head_front_y(0.042, 0.105) - 0.010, 0.105)),
        Vector((0.080, head_front_y(0.080, 0.132) - 0.012, 0.132)),  # Sassy high arch!
        Vector((0.125, head_front_y(0.125, 0.112) - 0.010, 0.112)),
    ]
    objs.append(finalize_bmesh_object("RS_Brow_L", build_tube_along_points(brow_l_pts, [0.005, 0.008, 0.004], n_seg=8), collection, dark_mat, location=HEAD_CENTER_WORLD))
    objs.append(finalize_bmesh_object("RS_Brow_R", build_tube_along_points(brow_r_pts, [0.005, 0.0085, 0.004], n_seg=8), collection, dark_mat, location=HEAD_CENTER_WORLD))

    # Confident asymmetrical side-smirk
    smirk_pts = []
    for i in range(9):
        t = i / 8.0
        sx = -0.045 + t * 0.105
        # Lifted higher on +X side for unmistakable smirk
        sz = -0.068 - 0.014 * math.sin(math.pi * t) + 0.026 * (t ** 1.6)
        sy = head_front_y(sx, sz) - 0.006
        smirk_pts.append(Vector((sx, sy, sz)))
    smirk_rad = [0.0045 + 0.0045 * math.sin(math.pi * (i / 8.0)) for i in range(9)]
    objs.append(finalize_bmesh_object("RS_Smirk", build_tube_along_points(smirk_pts, smirk_rad, n_seg=8), collection, dark_mat, location=HEAD_CENTER_WORLD))

    return objs


def build_rose_petals(collection, petal_mat):
    """
    Build 11 articulated cupped, broadly rounded rose petals (5 inner + 6 outer)
    that wrap into a layered crimson rosebud cone when curled forward.
    """
    petal_infos = []

    def make_cupped_petal(name: str, length: float, width: float, cup_depth: float, roll_back: float,
                          hinge_world: Vector, dir_xz: Vector, flare_deg: float):
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        n_len = 8
        n_wid = 6

        side_xz = Vector((-dir_xz.z, 0.0, dir_xz.x)).normalized()
        front_n = Vector((0.0, -1.0, 0.0))
        rad_rot = Matrix.Rotation(math.radians(flare_deg), 3, side_xz)
        ax_len = (rad_rot @ dir_xz).normalized()
        ax_front = (rad_rot @ front_n).normalized()
        ax_wid = side_xz

        top_grid = []
        bot_grid = []
        for i in range(n_len + 1):
            s = i / n_len
            # Broad lush rounded rose-petal width (rounded wide upper lip so curled rosebud wraps smoothly!)
            base_flare = math.sin(math.pi * (0.16 + 0.66 * s))
            round_cap = math.sqrt(max(0.14, 1.0 - max(0.0, (s - 0.62) / 0.40) ** 2))
            half_w = 0.5 * width * (0.28 * (1.0 - s) ** 2 + 0.96 * base_flare * (0.45 + 0.55 * round_cap))
            cup_z = cup_depth * math.sin(math.pi * (s ** 0.78)) - roll_back * (max(0.0, s - 0.78) / 0.22) ** 2
            thick = 0.022 * (0.48 + 0.52 * math.sin(math.pi * s)) * (1.0 - 0.45 * s ** 3)

            t_row = []
            b_row = []
            for j in range(n_wid + 1):
                wf = (j / n_wid) * 2.0 - 1.0
                lat_round = math.sqrt(max(0.22, 1.0 - 0.20 * (wf ** 2) * (s ** 1.4)))
                edge_cup = cup_depth * 0.75 * (wf * wf) * math.sin(math.pi * s)
                tip_dip = 0.012 * (s ** 2.5) * math.cos(wf * math.pi * 0.5)
                r_dist = (s * length * lat_round) - tip_dip

                p_mid = (
                    hinge_world
                    + ax_len * r_dist
                    + ax_wid * (wf * half_w)
                    + ax_front * (cup_z + edge_cup)
                )
                vt = bm.verts.new(p_mid + ax_front * (0.5 * thick))
                vb = bm.verts.new(p_mid - ax_front * (0.5 * thick))
                uv = (0.5 + 0.48 * wf, s)
                t_row.append((vt, uv))
                b_row.append((vb, uv))
            top_grid.append(t_row)
            bot_grid.append(b_row)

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

        return finalize_bmesh_object(name, bm, collection, petal_mat, location=(0, 0, 0))

    # Inner Tier: 5 plush rounded petals closely hugging face
    for k in range(5):
        theta = math.pi * 0.5 + k * (2.0 * math.pi / 5.0)
        dir_xz = Vector((math.cos(theta), 0.0, math.sin(theta))).normalized()
        hinge = HEAD_CENTER_WORLD + dir_xz * 0.165 + Vector((0.0, 0.015 + (k % 2) * 0.008, 0.0))
        obj = make_cupped_petal(
            f"RS_Petal_I{k}",
            length=0.31,
            width=0.33,
            cup_depth=0.072,
            roll_back=0.042,
            hinge_world=hinge,
            dir_xz=dir_xz,
            flare_deg=18.0,
        )
        petal_infos.append((obj, f"Bone_Petal_I{k}", hinge, dir_xz, "inner"))

    # Outer Tier: 6 lush broad rose petals staggered behind inner tier
    for k in range(6):
        theta = math.pi * 0.5 + math.pi / 6.0 + k * (2.0 * math.pi / 6.0)
        dir_xz = Vector((math.cos(theta), 0.0, math.sin(theta))).normalized()
        hinge = HEAD_CENTER_WORLD + dir_xz * 0.188 + Vector((0.0, 0.056 + (k % 2) * 0.009, 0.0))
        obj = make_cupped_petal(
            f"RS_Petal_O{k}",
            length=0.37,
            width=0.38,
            cup_depth=0.084,
            roll_back=0.058,
            hinge_world=hinge,
            dir_xz=dir_xz,
            flare_deg=12.0,
        )
        petal_infos.append((obj, f"Bone_Petal_O{k}", hinge, dir_xz, "outer"))

    return petal_infos


def build_laser_core_and_flare(collection, core_mat, inner_beam_mat, flare_mat):
    """
    Build glowing gold-white core + dual-layered laser beam (hot bright core inside
    magenta plasma sheath + crisp shock rings) emerging straight out of the curled rosebud!
    """
    core_center = HEAD_CENTER_WORLD + Vector((0.0, -0.25, 0.0))

    bm_core = bmesh.new()
    bmesh.ops.create_icosphere(bm_core, subdivisions=2, radius=0.068)
    core_obj = finalize_bmesh_object("RS_LaserCore", bm_core, collection, core_mat, location=core_center)

    # Outer translucent magenta energy sheath + double shock rings
    bm_flare = bmesh.new()
    bmesh.ops.create_cone(bm_flare, cap_ends=True, cap_tris=False, segments=16, radius1=0.072, radius2=0.044, depth=1.15)
    for v in bm_flare.verts:
        v.co = Vector((v.co.x, -v.co.z - 0.58, v.co.y))

    for ring_y, maj_r, min_r in [(-0.08, 0.095, 0.008), (-0.28, 0.125, 0.006)]:
        bm_ring = bmesh.new()
        n_r = 22
        n_t = 8
        rings = []
        for i in range(n_r):
            ang = (2.0 * math.pi * i) / n_r
            c = Vector((math.cos(ang) * maj_r, ring_y, math.sin(ang) * maj_r))
            rad = Vector((math.cos(ang), 0.0, math.sin(ang)))
            fwd = Vector((0.0, 1.0, 0.0))
            ring = []
            for j in range(n_t):
                ta = (2.0 * math.pi * j) / n_t
                ring.append(bm_ring.verts.new(c + (math.cos(ta) * rad + math.sin(ta) * fwd) * min_r))
            rings.append(ring)
        for i in range(n_r):
            ni = (i + 1) % n_r
            for j in range(n_t):
                nj = (j + 1) % n_t
                bm_ring.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
        merge_bmesh(bm_flare, bm_ring)

    # Hot bright gold-white inner laser core inside the magenta sheath
    bm_inner = bmesh.new()
    bmesh.ops.create_cone(bm_inner, cap_ends=True, cap_tris=False, segments=14, radius1=0.036, radius2=0.022, depth=1.20)
    for v in bm_inner.verts:
        v.co = Vector((v.co.x, -v.co.z - 0.60, v.co.y))

    flare_obj = finalize_bmesh_object("RS_LaserFlare", bm_flare, collection, flare_mat, location=core_center)
    inner_obj = finalize_bmesh_object("RS_LaserInnerBeam", bm_inner, collection, inner_beam_mat, location=core_center)
    return core_obj, flare_obj, inner_obj, core_center


# ---------------------------------------------------------------------------
# Rigging & NLA Animations (Blender 5.3 Slotted Actions)
# ---------------------------------------------------------------------------
def world_bbox_center(obj) -> Vector:
    mw = obj.matrix_world
    pts = [mw @ Vector(c) for c in obj.bound_box]
    return sum(pts, Vector((0.0, 0.0, 0.0))) / len(pts)


def build_armature_and_parent(rose_col, bone_assignments, petal_infos, wrist_pos, wrist_dir, core_center):
    bpy.context.view_layer.update()
    orig_centers = {obj.name: (world_bbox_center(obj), obj.matrix_world.copy()) for obj, _ in bone_assignments}

    arm_data = bpy.data.armatures.new("Rose_Armature_Data")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new("Rose_Armature", arm_data)
    rose_col.objects.link(arm_obj)
    arm_obj.location = Vector((0.0, 0.0, 0.0))

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb_body = arm_data.edit_bones.new("Bone_Body")
    eb_body.head = Vector((0.0, 0.0, 0.0))
    eb_body.tail = Vector((0.0, 0.0, 0.56))
    eb_body.roll = 0.0

    eb_arm_l = arm_data.edit_bones.new("Bone_Arm_L")
    eb_arm_l.head = Vector((-0.03, 0.00, 0.94))
    eb_arm_l.tail = Vector((-0.14, -0.02, 0.62))
    eb_arm_l.parent = eb_body
    eb_arm_l.use_connect = False
    eb_arm_l.align_roll(Vector((0.0, -1.0, 0.0)))

    eb_arm_r = arm_data.edit_bones.new("Bone_Arm_R")
    eb_arm_r.head = Vector((0.03, 0.00, 0.94))
    eb_arm_r.tail = wrist_pos.copy()
    eb_arm_r.parent = eb_body
    eb_arm_r.use_connect = False
    eb_arm_r.align_roll(Vector((0.0, 0.0, 1.0)))

    eb_head = arm_data.edit_bones.new("Bone_Head")
    eb_head.head = HEAD_PIVOT_WORLD.copy()
    eb_head.tail = HEAD_PIVOT_WORLD + Vector((0.0, 0.0, 0.42))
    eb_head.parent = eb_body
    eb_head.use_connect = False
    eb_head.roll = 0.0

    for _, bone_name, hinge, dir_xz, _ in petal_infos:
        eb_p = arm_data.edit_bones.new(bone_name)
        eb_p.head = hinge.copy()
        eb_p.tail = hinge + dir_xz * 0.25
        eb_p.parent = eb_head
        eb_p.use_connect = False
        # Explicitly orient bone local +Z toward front (-Y) and local +X = Y x Z = tangent!
        # Checking direction guarantees +X rotation curls petal INWARD over the face (-Y)!
        y_ax = dir_xz.normalized()
        z_ax = Vector((0.0, -1.0, 0.0))
        x_ax = y_ax.cross(z_ax).normalized()
        z_ax = x_ax.cross(y_ax).normalized()
        eb_p.matrix = Matrix((
            (x_ax.x, y_ax.x, z_ax.x, hinge.x),
            (x_ax.y, y_ax.y, z_ax.y, hinge.y),
            (x_ax.z, y_ax.z, z_ax.z, hinge.z),
            (0.0, 0.0, 0.0, 1.0),
        ))
        eb_p.length = 0.25

    eb_core = arm_data.edit_bones.new("Bone_LaserCore")
    eb_core.head = core_center.copy()
    eb_core.tail = core_center + Vector((0.0, -0.14, 0.0))
    eb_core.parent = eb_head
    eb_core.use_connect = False
    eb_core.align_roll(Vector((0.0, 0.0, 1.0)))

    eb_beam = arm_data.edit_bones.new("Bone_LaserBeam")
    eb_beam.head = core_center.copy()
    eb_beam.tail = core_center + Vector((0.0, -0.45, 0.0))
    eb_beam.parent = eb_core
    eb_beam.use_connect = False
    eb_beam.align_roll(Vector((0.0, 0.0, 1.0)))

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

    for obj, _ in bone_assignments:
        orig_center, _ = orig_centers[obj.name]
        new_center = world_bbox_center(obj)
        drift = (new_center - orig_center).length
        if drift >= 0.001:
            raise RuntimeError(f"Bone parenting drift on {obj.name}: {drift:.6f}m")

    print(f"BONE_PARENT_VERIFIED: {len(bone_assignments)} meshes parented with <0.001m drift")
    return arm_obj


def world_rot_to_bone_local_euler(arm_obj, bone_name: str, world_rot_quat: Quaternion) -> Euler:
    """Convert a desired world-space rotation delta around a bone's head into local pose Euler XYZ."""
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


def reset_pose_bones(arm_obj, hide_laser: bool = True):
    laser_s = Vector((0.005, 0.005, 0.005)) if hide_laser else Vector((1.0, 1.0, 1.0))
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        if pb.name in ("Bone_LaserCore", "Bone_LaserBeam"):
            pb.scale = laser_s.copy()
        else:
            pb.scale = Vector((1.0, 1.0, 1.0))


def key_all_bones(arm_obj, frame: int, key_scale: bool = True):
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="location", frame=frame)
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)
        if key_scale:
            pb.keyframe_insert(data_path="scale", frame=frame)


def author_animations(arm_obj, petal_infos):
    scene = bpy.context.scene
    scene.render.fps = 24
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()

    reset_pose_bones(arm_obj, hide_laser=True)

    # Compute exact local Euler that swings Bone_Arm_R straight out forward (-Y) from its poised side pose!
    arm_r_bone = arm_obj.data.bones["Bone_Arm_R"]
    arm_r_rest_vec = (arm_r_bone.tail_local - arm_r_bone.head_local).normalized()
    aim_forward_vec = Vector((0.12, -0.98, 0.14)).normalized()
    arm_r_aim_quat = arm_r_rest_vec.rotation_difference(aim_forward_vec)
    arm_r_aim_euler = world_rot_to_bone_local_euler(arm_obj, "Bone_Arm_R", arm_r_aim_quat)
    arm_r_recoil_quat = arm_r_rest_vec.rotation_difference(Vector((0.16, -0.74, 0.65)).normalized())
    arm_r_recoil_euler = world_rot_to_bone_local_euler(arm_obj, "Bone_Arm_R", arm_r_recoil_quat)

    # 1. Idle (frames 1..37): Sassy diva poise with subtle hip sway & gentle petal breathing
    idle_act = bpy.data.actions.new("Idle")
    arm_obj.animation_data.action = idle_act
    for frame in (1, 10, 19, 28, 37):
        phase = 2.0 * math.pi * ((frame - 1) / 36.0)
        reset_pose_bones(arm_obj, hide_laser=True)
        pb_body = arm_obj.pose.bones["Bone_Body"]
        pb_body.rotation_euler = Euler((0.0, math.radians(3.0) * math.sin(phase), math.radians(3.5) * math.sin(phase)), "XYZ")
        pb_head = arm_obj.pose.bones["Bone_Head"]
        pb_head.rotation_euler = Euler((math.radians(2.0) * math.cos(phase), math.radians(-3.0) * math.sin(phase), math.radians(-2.5) * math.sin(phase)), "XYZ")
        pb_arm_r = arm_obj.pose.bones["Bone_Arm_R"]
        pb_arm_r.rotation_euler = Euler((0.0, math.radians(3.5) * math.sin(phase - 0.5), 0.0), "XYZ")
        key_all_bones(arm_obj, frame)
    smooth_action_fcurves(idle_act)
    idle_track = arm_obj.animation_data.nla_tracks.new()
    idle_track.name = "Idle"
    idle_track.strips.new("Idle", 1, idle_act).name = "Idle"

    # 2. WalkWobble (frames 1..25): Confident sassy runway hip-sway walk
    walk_act = bpy.data.actions.new("WalkWobble")
    arm_obj.animation_data.action = walk_act
    for frame in [1, 4, 7, 10, 13, 16, 19, 22, 25]:
        phase = 2.0 * math.pi * ((frame - 1) / 24.0)
        lag = phase - 0.55
        reset_pose_bones(arm_obj, hide_laser=True)
        pb_body = arm_obj.pose.bones["Bone_Body"]
        pb_body.location = Vector((0.0, 0.036 * abs(math.cos(phase)), 0.0))
        pb_body.rotation_euler = Euler((math.radians(3.0) * (1.0 - math.cos(2.0 * phase)) * 0.5, math.radians(7.0) * math.sin(phase), math.radians(9.5) * math.sin(phase)), "XYZ")
        pb_head = arm_obj.pose.bones["Bone_Head"]
        pb_head.rotation_euler = Euler((math.radians(2.5) * math.sin(2.0 * lag), math.radians(-5.0) * math.sin(lag), math.radians(-5.5) * math.sin(lag)), "XYZ")
        pb_arm_r = arm_obj.pose.bones["Bone_Arm_R"]
        pb_arm_r.rotation_euler = Euler((0.0, math.radians(8.0) * math.sin(phase), math.radians(6.0) * math.cos(phase)), "XYZ")
        key_all_bones(arm_obj, frame)
    smooth_action_fcurves(walk_act)
    walk_track = arm_obj.animation_data.nla_tracks.new()
    walk_track.name = "WalkWobble"
    walk_track.strips.new("WalkWobble", 1, walk_act).name = "WalkWobble"

    # 3. AttackNormal (frames 1..21): Puts shooting arm straight forward (-Y) and fires with recoil
    norm_act = bpy.data.actions.new("AttackNormal")
    arm_obj.animation_data.action = norm_act

    # Frame 1 & 21: Idle start/end
    for f in (1, 21):
        reset_pose_bones(arm_obj, hide_laser=True)
        key_all_bones(arm_obj, f)

    # Frame 7: Arm extended straight forward aiming dead ahead (-Y), torso angled open slightly to showcase arm!
    reset_pose_bones(arm_obj, hide_laser=True)
    arm_obj.pose.bones["Bone_Body"].rotation_euler = Euler((math.radians(-3.0), math.radians(-10.0), math.radians(-3.0)), "XYZ")
    arm_obj.pose.bones["Bone_Head"].rotation_euler = Euler((math.radians(3.0), math.radians(10.0), math.radians(3.0)), "XYZ")
    arm_obj.pose.bones["Bone_Arm_R"].rotation_euler = arm_r_aim_euler
    arm_obj.pose.bones["Bone_Arm_R"].scale = Vector((1.12, 1.12, 1.12))
    key_all_bones(arm_obj, 7)

    # Frame 10: Snappy recoil kickback on shooting arm & proud head tilt
    reset_pose_bones(arm_obj, hide_laser=True)
    arm_obj.pose.bones["Bone_Body"].rotation_euler = Euler((math.radians(5.0), math.radians(-14.0), math.radians(-5.0)), "XYZ")
    arm_obj.pose.bones["Bone_Head"].rotation_euler = Euler((math.radians(-5.0), math.radians(14.0), math.radians(5.0)), "XYZ")
    arm_obj.pose.bones["Bone_Arm_R"].rotation_euler = arm_r_recoil_euler
    key_all_bones(arm_obj, 10)

    # Frame 14: Follow-through settle back toward aim
    reset_pose_bones(arm_obj, hide_laser=True)
    arm_obj.pose.bones["Bone_Body"].rotation_euler = Euler((0.0, math.radians(-6.0), math.radians(-2.0)), "XYZ")
    arm_obj.pose.bones["Bone_Head"].rotation_euler = Euler((0.0, math.radians(6.0), math.radians(2.0)), "XYZ")
    arm_obj.pose.bones["Bone_Arm_R"].rotation_euler = arm_r_aim_euler
    key_all_bones(arm_obj, 14)

    smooth_action_fcurves(norm_act)
    norm_track = arm_obj.animation_data.nla_tracks.new()
    norm_track.name = "AttackNormal"
    norm_track.strips.new("AttackNormal", 1, norm_act).name = "AttackNormal"

    # 4. AttackLaser (frames 1..37): Curls ALL 11 petals forward into a closed rosebud & blasts laser from center!
    laser_act = bpy.data.actions.new("AttackLaser")
    arm_obj.animation_data.action = laser_act

    def set_petal_curl(inner_deg: float, outer_deg: float):
        for _, bone_name, _, _, tier in petal_infos:
            deg = inner_deg if tier == "inner" else outer_deg
            arm_obj.pose.bones[bone_name].rotation_euler = Euler((math.radians(deg), 0.0, 0.0), "XYZ")

    # Frames 1 & 37: Open sassy Rose Idle
    for f in (1, 37):
        reset_pose_bones(arm_obj, hide_laser=True)
        key_all_bones(arm_obj, f)

    # Frame 10: Coiled down + ALL 11 petals curled deeply INWARD (+112/+104 deg) into a closed Rosebud Cannon!
    reset_pose_bones(arm_obj, hide_laser=False)
    arm_obj.pose.bones["Bone_Body"].location = Vector((0.0, -0.055, 0.0))
    arm_obj.pose.bones["Bone_Body"].rotation_euler = Euler((math.radians(-6.0), 0.0, 0.0), "XYZ")
    arm_obj.pose.bones["Bone_Head"].rotation_euler = Euler((math.radians(6.0), 0.0, 0.0), "XYZ")
    arm_obj.pose.bones["Bone_Arm_L"].rotation_euler = Euler((math.radians(18.0), math.radians(-22.0), math.radians(-18.0)), "XYZ")
    arm_obj.pose.bones["Bone_Arm_R"].rotation_euler = Euler((math.radians(-18.0), 0.0, math.radians(-22.0)), "XYZ")
    set_petal_curl(inner_deg=112.0, outer_deg=104.0)
    arm_obj.pose.bones["Bone_LaserCore"].scale = Vector((0.95, 0.95, 0.95))
    arm_obj.pose.bones["Bone_LaserBeam"].scale = Vector((0.005, 0.005, 0.005))
    key_all_bones(arm_obj, 10)

    # Frames 14 & 22: BLASTING BIG LASER straight out of middle of closed curled rose petals!
    for f, pulse_deg, core_s, beam_len in [(14, 96.0, 1.15, 1.50), (22, 100.0, 1.05, 1.35)]:
        reset_pose_bones(arm_obj, hide_laser=False)
        arm_obj.pose.bones["Bone_Body"].location = Vector((0.0, -0.025, 0.0))
        arm_obj.pose.bones["Bone_Body"].rotation_euler = Euler((math.radians(8.5), 0.0, 0.0), "XYZ")
        arm_obj.pose.bones["Bone_Head"].rotation_euler = Euler((math.radians(-6.0), 0.0, 0.0), "XYZ")
        arm_obj.pose.bones["Bone_Arm_L"].rotation_euler = Euler((math.radians(24.0), math.radians(-26.0), math.radians(-20.0)), "XYZ")
        arm_obj.pose.bones["Bone_Arm_R"].rotation_euler = Euler((math.radians(-24.0), 0.0, math.radians(-24.0)), "XYZ")
        set_petal_curl(inner_deg=pulse_deg + 8.0, outer_deg=pulse_deg)
        arm_obj.pose.bones["Bone_LaserCore"].scale = Vector((core_s, core_s, core_s))
        arm_obj.pose.bones["Bone_LaserBeam"].scale = Vector((1.05, beam_len, 1.05))
        key_all_bones(arm_obj, f)

    # Frame 28: Unfurling petals smoothly back open
    reset_pose_bones(arm_obj, hide_laser=True)
    set_petal_curl(inner_deg=24.0, outer_deg=18.0)
    key_all_bones(arm_obj, 28)

    smooth_action_fcurves(laser_act)
    laser_track = arm_obj.animation_data.nla_tracks.new()
    laser_track.name = "AttackLaser"
    laser_track.strips.new("AttackLaser", 1, laser_act).name = "AttackLaser"

    # Reset cleanly to Idle frame 1
    arm_obj.animation_data.action = None
    reset_pose_bones(arm_obj, hide_laser=True)
    print("NLA_TRACKS:", [t.name for t in arm_obj.animation_data.nla_tracks])
    return idle_track, walk_track, norm_track, laser_track


# ---------------------------------------------------------------------------
# Studio & Preview Sheet Rendering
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
        bg_node.inputs["Color"].default_value = srgb_to_linear_rgba("#241B2E")
        bg_node.inputs["Strength"].default_value = 0.65

    bm_disc = bmesh.new()
    bmesh.ops.create_cone(bm_disc, cap_ends=True, cap_tris=False, segments=48, radius1=1.25, radius2=1.25, depth=0.02)
    disc_mat = create_solid_material("PreviewFloorMat", "#1B1424", roughness=0.88, specular=0.14)
    finalize_bmesh_object("Preview_TurntableDisc", bm_disc, studio_col, disc_mat, location=(0.0, 0.0, -0.011))

    def add_area_light(name, loc, target_loc, energy, size, color_rgb):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color_rgb
        lobj = bpy.data.objects.new(name, ldata)
        studio_col.objects.link(lobj)
        lobj.location = Vector(loc)
        lobj.rotation_euler = (Vector(target_loc) - lobj.location).to_track_quat("-Z", "Y").to_euler()

    target = Vector((0.0, 0.0, 0.94))
    add_area_light("Studio_Key", (2.1, -2.5, 2.4), target, 185.0, 2.3, (1.0, 0.96, 0.95))
    add_area_light("Studio_Fill", (-2.2, -2.0, 1.5), target, 95.0, 2.7, (0.90, 0.92, 1.0))
    add_area_light("Studio_RimBack", (-1.4, 2.4, 2.2), target, 140.0, 2.2, (1.0, 0.90, 0.96))
    add_area_light("Studio_BackFill", (1.8, 2.2, 1.4), target, 85.0, 2.4, (0.94, 0.92, 1.0))

    cam_data = bpy.data.cameras.new("PreviewCamera")
    cam_data.lens = 48.0
    cam_obj = bpy.data.objects.new("PreviewCamera", cam_data)
    studio_col.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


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


def stitch_grid_2x2(view_paths, out_path: str):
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
    img = save_rgba_png("Rose_PreviewSheet", grid, out_path)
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


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    rose_col = bpy.data.collections.new("Rose")
    scene.collection.children.link(rose_col)
    studio_col = bpy.data.collections.new("PreviewStudio")
    scene.collection.children.link(studio_col)

    petal_img, face_img, foliage_img = generate_textures()
    for tex_name in ("Rose_Petal_BaseColor.png", "Rose_Face_BaseColor.png", "Rose_Foliage_BaseColor.png"):
        shutil.copy2(os.path.join(TEXTURE_DIR, tex_name), os.path.join(UNITY_TEX_DIR, tex_name))

    petal_mat = create_image_material("RS_Petal_Mat", petal_img, roughness=0.58, specular=0.25, subsurface=0.14)
    face_mat = create_image_material("RS_Face_Mat", face_img, roughness=0.74, specular=0.14, subsurface=0.10)
    foliage_mat = create_image_material("RS_Foliage_Mat", foliage_img, roughness=0.56, specular=0.26, subsurface=0.08)

    eye_mat = create_solid_material("RS_Eye_Mat", "#1D071B", roughness=0.10, specular=0.65, coat_weight=0.7)
    iris_mat = create_solid_material("RS_Iris_Mat", "#FFB82E", roughness=0.15, emission_hex="#FFA822", emission_strength=0.50)
    hl_mat = create_solid_material("RS_Highlight_Mat", "#FFFFFF", roughness=0.05, emission_hex="#FFFFFF", emission_strength=0.40)
    lid_mat = create_solid_material("RS_Eyelid_Mat", "#B8143B", roughness=0.50, specular=0.30)
    dark_mat = create_solid_material("RS_DarkAccent_Mat", "#380616", roughness=0.22, specular=0.45)

    crystal_mat = create_solid_material("RS_Crystal_Mat", "#FF3B8A", roughness=0.14, emission_hex="#FF3B8A", emission_strength=1.8)
    core_mat = create_solid_material("RS_LaserCore_Mat", "#FFF0B8", roughness=0.08, emission_hex="#FFE885", emission_strength=4.0)
    inner_beam_mat = create_solid_material("RS_LaserInner_Mat", "#FFF6DC", roughness=0.08, emission_hex="#FFF2C2", emission_strength=4.5)
    flare_mat = create_solid_material("RS_LaserFlare_Mat", "#FF42A8", roughness=0.15, emission_hex="#FF3399", emission_strength=2.4, alpha=0.55)

    dress_obj, sash_obj = build_leaf_dress(rose_col, foliage_mat, petal_mat)
    stem_obj, collar_obj = build_stem_and_collar(rose_col, foliage_mat, petal_mat)
    arm_l_obj, arm_r_obj, cuff_obj, crystal_obj, wrist_pos, wrist_dir = build_arms(rose_col, foliage_mat, petal_mat, crystal_mat)
    face_objs = build_sassy_head_and_face(rose_col, face_mat, foliage_mat, (eye_mat, iris_mat, hl_mat, lid_mat, dark_mat))
    petal_infos = build_rose_petals(rose_col, petal_mat)
    core_obj, flare_obj, inner_obj, core_center = build_laser_core_and_flare(rose_col, core_mat, inner_beam_mat, flare_mat)

    bone_assignments = [
        (dress_obj, "Bone_Body"),
        (sash_obj, "Bone_Body"),
        (stem_obj, "Bone_Body"),
        (collar_obj, "Bone_Body"),
        (arm_l_obj, "Bone_Arm_L"),
        (arm_r_obj, "Bone_Arm_R"),
        (cuff_obj, "Bone_Arm_R"),
        (crystal_obj, "Bone_Arm_R"),
        (core_obj, "Bone_LaserCore"),
        (flare_obj, "Bone_LaserBeam"),
        (inner_obj, "Bone_LaserBeam"),
    ]
    bone_assignments += [(fo, "Bone_Head") for fo in face_objs]
    bone_assignments += [(p_obj, b_name) for p_obj, b_name, _, _, _ in petal_infos]

    arm_obj = build_armature_and_parent(rose_col, bone_assignments, petal_infos, wrist_pos, wrist_dir, core_center)
    idle_track, walk_track, norm_track, laser_track = author_animations(arm_obj, petal_infos)

    cam_obj = setup_preview_studio(studio_col)
    look_target = Vector((0.0, 0.0, 0.94))
    aim_camera(cam_obj, (1.55, -2.55, 1.22), look_target)

    # Stats in pure upright Idle pose (only idle_track active)
    for t in (walk_track, norm_track, laser_track):
        t.mute = True
    idle_track.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    total_verts = 0
    total_polys = 0
    total_tris = 0
    min_pt = Vector((1e9, 1e9, 1e9))
    max_pt = Vector((-1e9, -1e9, -1e9))
    for obj in rose_col.objects:
        if obj.type != "MESH" or obj.name in ("RS_LaserCore", "RS_LaserFlare", "RS_LaserInnerBeam"):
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
        f"ROSE_STATS: verts={total_verts} polys={total_polys} tris={total_tris} "
        f"width={max_pt.x - min_pt.x:.3f}m depth={max_pt.y - min_pt.y:.3f}m "
        f"min_z={min_pt.z:.4f}m max_z={max_pt.z:.3f}m"
    )

    # Save Rose.blend cleanly in Idle pose (idle unmuted, others muted so opening looks clean; all 4 NLA tracks stored!)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"SAVED_BLEND: {BLEND_PATH}")

    # Export FBX into Assets/Resources/Models/Rose/Rose.fbx with ALL 4 NLA tracks unmuted
    arm_obj.animation_data.action = None
    for t in (idle_track, walk_track, norm_track, laser_track):
        t.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action="DESELECT")
    for obj in rose_col.objects:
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

    if "--skip-renders" in sys.argv:
        return

    for t in (walk_track, norm_track, laser_track):
        t.mute = True
    idle_track.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    # 1. Render 4-angle Idle preview sheet
    views = [
        ("front", (0.0, -2.95, 1.00)),
        ("three_quarter", (1.60, -2.50, 1.22)),
        ("side", (2.95, 0.0, 1.00)),
        ("back_three_quarter", (-1.70, 2.45, 1.24)),
    ]
    view_paths = []
    for name, cam_pos in views:
        out_png = os.path.join(PREVIEW_DIR, f"{name}.png")
        aim_camera(cam_obj, cam_pos, look_target)
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        view_paths.append(out_png)
        print(f"RENDERED: {out_png}")

    sheet_path = os.path.join(PREVIEW_DIR, "Rose_PreviewSheet.png")
    stitch_grid_2x2(view_paths, sheet_path)
    print(f"PREVIEW_SHEET: {sheet_path}")

    # 2. Render 3-frame Normal Attack Strip (side-angled 3/4 view showing arm extended cleanly out!)
    idle_track.mute = True
    norm_track.mute = False
    aim_camera(cam_obj, (1.95, -2.25, 1.16), look_target)
    norm_paths = []
    for fnum, label in [(1, "ready"), (7, "arm_extended"), (10, "recoil")]:
        scene.frame_set(fnum)
        bpy.context.view_layer.update()
        out_png = os.path.join(PREVIEW_DIR, f"norm_{fnum}_{label}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        norm_paths.append(out_png)
    norm_strip = os.path.join(PREVIEW_DIR, "Rose_NormalAttack_Strip.png")
    stitch_strip(norm_paths, "Rose_NormalAttack_Strip", norm_strip)
    print(f"NORMAL_STRIP: {norm_strip}")

    # 3. Render 3-frame Big Laser Strip (front-3/4 view: Open -> Curled Up Charging -> Firing Big Laser!)
    norm_track.mute = True
    laser_track.mute = False
    aim_camera(cam_obj, (1.45, -2.75, 1.20), look_target)
    laser_paths = []
    for fnum, label in [(1, "open"), (10, "curled_charge"), (14, "laser_blast")]:
        scene.frame_set(fnum)
        bpy.context.view_layer.update()
        out_png = os.path.join(PREVIEW_DIR, f"laser_{fnum}_{label}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        laser_paths.append(out_png)
    laser_strip = os.path.join(PREVIEW_DIR, "Rose_BigLaser_Strip.png")
    stitch_strip(laser_paths, "Rose_BigLaser_Strip", laser_strip)
    print(f"LASER_STRIP: {laser_strip}")


if __name__ == "__main__":
    main()
