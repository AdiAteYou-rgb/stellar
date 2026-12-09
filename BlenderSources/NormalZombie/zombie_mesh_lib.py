"""
Shared procedural sculpting, knitted-sweater texture & normal-map synthesis,
bone rigging (3-bone cloth-weighted swinging tie), animation curve helpers,
and Cycles preview studio utilities for PvZ3D zombies (Normal & Buckethead).
"""

import math
import os
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector


# ---------------------------------------------------------------------------
# Color & Texture Helpers (Pure NumPy -> PNG)
# ---------------------------------------------------------------------------
def srgb_hex(hex_str: str):
    h = hex_str.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def srgb_to_linear_rgba(hex_str: str, alpha: float = 1.0):
    r, g, b = srgb_hex(hex_str)
    lin = tuple(((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in (r, g, b))
    return (lin[0], lin[1], lin[2], alpha)


def save_rgba_png(name: str, rgba: np.ndarray, filepath: str, non_color: bool = False) -> bpy.types.Image:
    h, w, _ = rgba.shape
    flipped = np.flipud(rgba).astype(np.float32)
    flat = np.ascontiguousarray(flipped).ravel()
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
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


def generate_common_zombie_textures(tex_dir: str, prefix: str):
    """Generate smooth contoured green skin + asymmetrical goofy eye textures."""
    s1 = 1024
    u = np.linspace(0.0, 1.0, s1, dtype=np.float32)
    v = np.linspace(1.0, 0.0, s1, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # Smooth zombie skin with subtle pores & tonal warmth toward cheeks/crown
    mottle = (
        0.026 * np.sin(uu * 14.0 * np.pi) * np.cos(vv * 11.0 * np.pi)
        + 0.016 * np.cos(uu * 31.0 * np.pi - vv * 23.0 * np.pi)
        + 0.008 * np.sin(uu * 95.0 * np.pi) * np.sin(vv * 88.0 * np.pi)
    )
    skin_t = np.clip(0.66 * vv + 0.34 * (1.0 - np.abs(uu - 0.5) * 1.05) + mottle, 0.0, 1.0)
    skin_rgb = build_palette_ramp(
        skin_t,
        [
            (0.00, "#477020"),
            (0.38, "#6BA530"),
            (0.76, "#83C141"),
            (1.00, "#9ED756"),
        ],
    )
    skin_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    skin_rgba[..., :3] = skin_rgb
    skin_path = os.path.join(tex_dir, f"{prefix}_Skin_BaseColor.png")
    skin_img = save_rgba_png(f"{prefix}_Skin_BaseColor", skin_rgba, skin_path)

    # Clean stylized eye texture (sclera gradient + slightly off-center glossy pupil + highlight)
    s5 = 512
    u5 = np.linspace(0.0, 1.0, s5, dtype=np.float32)
    v5 = np.linspace(1.0, 0.0, s5, dtype=np.float32)
    uu5, vv5 = np.meshgrid(u5, v5)
    ex = (uu5 - 0.5) * 2.0
    ey = (vv5 - 0.5) * 2.0
    er = np.hypot(ex, ey)

    sclera = np.array(srgb_hex("#FAFCF4"), dtype=np.float32)
    rim_col = np.array(srgb_hex("#C4D1B4"), dtype=np.float32)
    pupil_col = np.array(srgb_hex("#101410"), dtype=np.float32)

    rim = np.clip((er - 0.62) / 0.38, 0.0, 1.0) ** 1.4
    eye_rgb = sclera * (1.0 - 0.58 * rim[..., None]) + rim_col * (0.58 * rim[..., None])

    pr = np.hypot(ex - 0.04, ey + 0.04)
    p_mask = 1.0 - np.clip((pr - 0.31) / 0.035, 0.0, 1.0)
    eye_rgb = eye_rgb * (1.0 - p_mask[..., None]) + pupil_col * p_mask[..., None]

    hl = 1.0 - np.clip((np.hypot(ex - 0.16, ey - 0.14) - 0.105) / 0.025, 0.0, 1.0)
    eye_rgb = eye_rgb * (1.0 - hl[..., None]) + np.array([1.0, 1.0, 1.0], dtype=np.float32) * hl[..., None]

    eye_rgba = np.ones((s5, s5, 4), dtype=np.float32)
    eye_rgba[..., :3] = eye_rgb
    eye_path = os.path.join(tex_dir, f"{prefix}_Eye_BaseColor.png")
    eye_img = save_rgba_png(f"{prefix}_Eye_BaseColor", eye_rgba, eye_path)

    return {"skin": skin_img, "eye": eye_img, "skin_file": os.path.basename(skin_path), "eye_file": os.path.basename(eye_path)}


def generate_knit_sweater_textures(tex_dir: str, prefix: str, palette_stops):
    """
    Synthesize 1024x1024 interlocking V-stitch knitted wool sweater albedo + matching
    tangent-space normal map, with ribbed hem/collar bands & soft fabric folds.
    """
    s1 = 1024
    u = np.linspace(0.0, 1.0, s1, dtype=np.float32)
    v = np.linspace(1.0, 0.0, s1, dtype=np.float32)  # row 0 = v=1.0 (top), row H-1 = v=0.0 (bottom)
    uu, vv = np.meshgrid(u, v)

    wales = 40.0
    courses = 62.0
    wx = (uu * wales) % 1.0
    wy = (vv * courses) % 1.0

    # V-stitch interlocking left/right yarn braids
    left_side = wx < 0.5
    local_x = np.where(left_side, wx * 2.0, (1.0 - wx) * 2.0)  # 0 at wale valley -> 1 at stitch spine center? Flip:
    # Make each half-wale a plump diagonal yarn loop:
    diag = (wy + 0.78 * local_x) % 1.0
    wale_arch = np.sin(np.pi * np.clip(local_x, 0.0, 1.0)) ** 0.70
    course_swell = 0.52 + 0.48 * np.cos(2.0 * np.pi * (diag - 0.45))

    # Secondary twisted ply & fuzzy wool micro-threads
    ply = 0.14 * np.sin((local_x * 3.0 + wy * 2.0) * 2.0 * np.pi)
    micro_wool = (
        0.045 * np.sin(uu * 390.0 * np.pi + vv * 170.0 * np.pi)
        + 0.030 * np.cos(uu * 240.0 * np.pi - vv * 410.0 * np.pi)
    )

    knit_h = np.clip(wale_arch * course_swell + ply * wale_arch + micro_wool, 0.0, 1.0)

    # Ribbed sweater hem (bottom) & neckline cuff band (top)
    rib_mask = np.clip((0.11 - vv) / 0.04, 0.0, 1.0) + np.clip((vv - 0.88) / 0.04, 0.0, 1.0)
    rib_mask = np.clip(rib_mask, 0.0, 1.0)
    rib_h = 0.45 + 0.42 * np.cos(2.0 * np.pi * uu * (wales * 1.15)) + 0.10 * np.sin(2.0 * np.pi * vv * (courses * 1.4)) + micro_wool
    fabric_h = knit_h * (1.0 - rib_mask) + np.clip(rib_h, 0.0, 1.0) * rib_mask

    # Gentle garment folds
    fold_macro = 0.055 * np.sin(uu * 12.0 * np.pi + np.sin(vv * 5.0 * np.pi) * 1.3) + 0.03 * np.cos(vv * 9.0 * np.pi)
    total_h = fabric_h + fold_macro

    # Albedo: modulate base sweater palette by stitch AO & yarn highlight
    fold_color = 0.035 * np.sin(uu * 14.0 * np.pi + np.sin(vv * 6.0 * np.pi))
    suit_t = np.clip(0.58 * vv + 0.24 * (1.0 - np.abs(uu - 0.5) * 0.7) + 0.24 * (fabric_h - 0.45) + fold_color, 0.0, 1.0)
    suit_rgb = build_palette_ramp(suit_t, palette_stops)

    # Subtle seam/hem shadow darkening + valley occlusion
    hem_shadow = 1.0 - np.clip((vv - 0.11) / 0.06, 0.0, 1.0)
    suit_rgb = suit_rgb * (1.0 - 0.20 * hem_shadow[..., None]) * (0.88 + 0.18 * fabric_h[..., None])
    suit_rgb = np.clip(suit_rgb, 0.0, 1.0)

    suit_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    suit_rgba[..., :3] = suit_rgb
    suit_path = os.path.join(tex_dir, f"{prefix}_Suit_BaseColor.png")
    suit_img = save_rgba_png(f"{prefix}_Suit_BaseColor", suit_rgba, suit_path, non_color=False)

    # Tangent-space Normal Map (+X right, +Y up in OpenGL / Unity normal PNG)
    dh_du = (np.roll(total_h, -1, axis=1) - np.roll(total_h, 1, axis=1)) * 0.5
    dh_dv = (np.roll(total_h, 1, axis=0) - np.roll(total_h, -1, axis=0)) * 0.5  # row-1 is +v (up)
    strength = 4.6
    nx = -dh_du * strength
    ny = -dh_dv * strength
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    norm_rgba = np.ones((s1, s1, 4), dtype=np.float32)
    norm_rgba[..., 0] = 0.5 + 0.5 * (nx * inv_len)
    norm_rgba[..., 1] = 0.5 + 0.5 * (ny * inv_len)
    norm_rgba[..., 2] = 0.5 + 0.5 * (nz * inv_len)

    norm_path = os.path.join(tex_dir, f"{prefix}_Suit_Normal.png")
    norm_img = save_rgba_png(f"{prefix}_Suit_Normal", norm_rgba, norm_path, non_color=True)

    return {
        "suit": suit_img,
        "suit_normal": norm_img,
        "suit_file": os.path.basename(suit_path),
        "suit_normal_file": os.path.basename(norm_path),
    }


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def create_image_material(
    name: str,
    img: bpy.types.Image,
    roughness: float,
    specular: float = 0.30,
    coat_weight: float = 0.0,
    normal_img: bpy.types.Image = None,
    normal_strength: float = 0.85,
    sheen_weight: float = 0.0,
    repeat_wrap: bool = False,
):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Coat Weight"].default_value = coat_weight
    if sheen_weight > 0.0 and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen_weight

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "REPEAT" if repeat_wrap else "EXTEND"
    tex.location = (-360, 240)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if normal_img is not None:
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = normal_img
        ntex.extension = "REPEAT" if repeat_wrap else "EXTEND"
        ntex.location = (-580, -80)

        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nmap.location = (-260, -80)
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def create_solid_material(
    name: str,
    hex_color: str,
    roughness: float,
    specular: float = 0.35,
    metallic: float = 0.0,
    emission_hex: str = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = srgb_to_linear_rgba(hex_color)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Alpha"].default_value = alpha
    if emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = srgb_to_linear_rgba(emission_hex or hex_color)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


# ---------------------------------------------------------------------------
# Smooth Organic BMesh Primitives & Loft Builders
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
    v_map = {v: dst.verts.new(v.co) for v in src.verts}
    for f in src.faces:
        nf = dst.faces.new([v_map[v] for v in f.verts])
        if src_uv and dst_uv:
            for nl, ol in zip(nf.loops, f.loops):
                nl[dst_uv].uv = ol[src_uv].uv
    src.free()


def build_tube_along_points(pts, radii, n_seg: int = 12, cap_ends: bool = True, scale_xy=(1.0, 1.0), uv_tile_v: float = 1.0):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rings = []
    n_pts = len(pts)

    prev_side = None
    for i, (p, r) in enumerate(zip(pts, radii)):
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(n_pts - 1, i + 1)]
        tang = (p_next - p_prev).normalized()
        if prev_side is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.90 else Vector((1.0, 0.0, 0.0))
            side = tang.cross(ref).normalized()
        else:
            proj = prev_side - tang * prev_side.dot(tang)
            if proj.length < 1e-5:
                ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.90 else Vector((1.0, 0.0, 0.0))
                side = tang.cross(ref).normalized()
            else:
                side = proj.normalized()
        prev_side = side
        front = side.cross(tang).normalized()

        t_v = (i / max(1, n_pts - 1)) * uv_tile_v
        ring = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            off = (math.cos(ang) * scale_xy[0] * side + math.sin(ang) * scale_xy[1] * front) * r
            ring.append((bm.verts.new(p + off), j / n_seg, t_v))
        rings.append(ring)

    for i in range(n_pts - 1):
        ra = rings[i]
        rb = rings[i + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1_fix = 1.0 if nj == 0 else ra[nj][1]
            for lp, uv in zip(f.loops, [(ra[j][1], ra[j][2]), (u1_fix, ra[j][2]), (u1_fix, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[uv_layer].uv = uv

    if cap_ends:
        c0 = bm.verts.new(pts[0])
        c1 = bm.verts.new(pts[-1])
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f0 = bm.faces.new((c0, rings[0][nj][0], rings[0][j][0]))
            f1 = bm.faces.new((c1, rings[-1][j][0], rings[-1][nj][0]))
            for lp in list(f0.loops) + list(f1.loops):
                lp[uv_layer].uv = (0.5, 0.5)
    return bm


def make_claw_hand_bm(wrist_pos: Vector, fwd_dir: Vector, up_dir: Vector, side_dir: Vector, hand_scale: float = 1.0):
    """Sculpted smooth organic zombie palm, wrist cuff fade, and 4 curved bone claws."""
    palm_bm = bmesh.new()
    bmesh.ops.create_uvsphere(palm_bm, u_segments=14, v_segments=10, radius=1.0)
    uv_p = palm_bm.loops.layers.uv.new("UVMap")
    for v in palm_bm.verts:
        # Taper softly toward wrist (-Y) and widen gently toward knuckles (+Y)
        knuckle_flare = 1.0 + 0.18 * max(0.0, v.co.y)
        palm_flatten = 0.88 - 0.14 * max(0.0, v.co.y)
        v.co = (
            wrist_pos
            + side_dir * (v.co.x * 0.088 * knuckle_flare * hand_scale)
            + fwd_dir * ((v.co.y * 0.105 + 0.088) * hand_scale)
            + up_dir * (v.co.z * 0.058 * palm_flatten * hand_scale)
        )
    for f in palm_bm.faces:
        for lp in f.loops:
            lp[uv_p].uv = (0.5, 0.55)

    # Organic thumb pad bulging subtly on inner palm
    thumb_pts = [
        wrist_pos + side_dir * (-0.055 * hand_scale) + fwd_dir * (0.04 * hand_scale),
        wrist_pos + side_dir * (-0.088 * hand_scale) + fwd_dir * (0.105 * hand_scale) + up_dir * (0.012 * hand_scale),
        wrist_pos + side_dir * (-0.095 * hand_scale) + fwd_dir * (0.155 * hand_scale) + up_dir * (0.016 * hand_scale),
    ]
    merge_bmesh(palm_bm, build_tube_along_points(thumb_pts, [0.032 * hand_scale, 0.028 * hand_scale, 0.022 * hand_scale], n_seg=8, cap_ends=True))

    claws_bm = bmesh.new()
    finger_specs = [
        (-0.082, 0.155, 0.014, 0.108, 0.021, -0.36),  # Thumb claw
        (-0.032, 0.175, 0.014, 0.135, 0.022, -0.26),  # Index claw
        (0.016, 0.180, 0.012, 0.144, 0.022, -0.25),   # Middle claw
        (0.062, 0.166, 0.006, 0.122, 0.020, -0.32),   # Outer claw
    ]
    for lat, reach, vert, clen, crad, droops in finger_specs:
        base = wrist_pos + side_dir * (lat * hand_scale) + fwd_dir * (reach * hand_scale) + up_dir * (vert * hand_scale)
        k_pt = base - fwd_dir * (0.052 * hand_scale)
        mid_k = base - fwd_dir * (0.018 * hand_scale) + up_dir * (0.008 * hand_scale)
        bm_finger = build_tube_along_points(
            [k_pt, mid_k, base],
            [crad * 1.18 * hand_scale, crad * 1.10 * hand_scale, crad * 0.94 * hand_scale],
            n_seg=8,
            cap_ends=True,
        )
        merge_bmesh(palm_bm, bm_finger)

        pts = [
            base,
            base + fwd_dir * (clen * 0.42 * hand_scale) + up_dir * (clen * 0.09 * hand_scale),
            base + fwd_dir * (clen * 0.84 * hand_scale) + up_dir * (clen * droops * 0.52 * hand_scale),
            base + fwd_dir * (clen * 1.12 * hand_scale) + up_dir * (clen * droops * hand_scale),
        ]
        rads = [crad * 0.96 * hand_scale, crad * 0.72 * hand_scale, crad * 0.36 * hand_scale, 0.004 * hand_scale]
        merge_bmesh(claws_bm, build_tube_along_points(pts, rads, n_seg=7, cap_ends=True))

    return palm_bm, claws_bm


# ---------------------------------------------------------------------------
# Shared Smooth Sculpted Character Components (Head, Sweater Torso, Limbs, Tie)
# ---------------------------------------------------------------------------
def build_sculpted_head(col, mats, prefix: str, has_hair: bool = True, hat_brow_clip: float = 0.0):
    """
    Build a single continuous sculpted organic zombie skull (cranium, brow ridge,
    cheekbones, protruding muzzle/jaw, slender tapered neck, carved mouth recess,
    and smoothly recessed orbital sockets) with ZERO primitive box seams.
    """
    skin_mat = mats["skin"]
    eye_mat = mats["eye"]
    dark_mat = mats["dark"]
    tooth_mat = mats["tooth"]

    head_center = Vector((0.0, -0.025, 1.49))
    eye_r_anchor = head_center + Vector((-0.105, -0.268, 0.048))  # Bigger right eye (-X)
    eye_l_anchor = head_center + Vector((0.105, -0.270, 0.042))   # Smaller left eye (+X)

    # Smooth UV grid shaped continuously from neck (z = 1.21) through jaw/skull to crown (z = 1.79)
    n_rings = 26
    n_seg = 36
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    rings = []
    # Bottom neck pole -> neck rings -> skull rings -> crown pole
    for i in range(n_rings):
        t = i / (n_rings - 1)  # 0 (neck bottom) .. 1 (crown tip)
        phi = -0.5 * math.pi + t * math.pi  # -pi/2 .. +pi/2

        # Smooth organic profile curves from neck -> jaw -> cheek -> cranium -> crown
        if t < 0.14:
            # Slender neck tapering slightly up toward under-jaw
            nt = t / 0.14
            rx = 0.108 + 0.035 * (nt ** 1.5)
            ry = 0.108 + 0.042 * (nt ** 1.5)
            zc = 1.215 + 0.075 * nt
            yc = 0.010 - 0.020 * nt
        else:
            # Cranium + jaw shape above neck
            st = (t - 0.14) / 0.86  # 0 .. 1
            s_ang = st * math.pi
            sin_s = math.sin(s_ang)
            cos_s = math.cos(s_ang)
            # Pear-shaped skull silhouette: narrower jawline at bottom, fuller cranium dome above
            dome_w = 0.72 + 0.34 * math.sin(st * math.pi * 0.68)
            rx = 0.290 * sin_s * dome_w
            ry = 0.282 * sin_s * (0.88 + 0.16 * st)
            zc = head_center.z - 0.245 * cos_s + 0.045 * (st ** 2)
            yc = head_center.y + 0.020 * math.sin(st * math.pi)

            if hat_brow_clip > 0.0 and st > 0.72:
                rx *= (1.0 - hat_brow_clip * ((st - 0.72) / 0.28))

        ring_verts = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ux = math.cos(ang)  # +1 left, -1 right
            uy = -math.sin(ang)  # -1 front (-Y), +1 back (+Y)

            x = ux * rx
            y = yc + uy * ry
            z = zc

            if t >= 0.14:
                front_w = max(0.0, -uy)
                back_w = max(0.0, uy)

                # Sculpted occipital back of skull curve
                y += 0.036 * back_w * math.exp(-((z - 1.54) / 0.15) ** 2)

                # Cheekbone flare & mid-cheek hollow
                cheek_flare = math.exp(-((z - 1.445) / 0.065) ** 2) * math.exp(-((abs(ux) - 0.68) / 0.32) ** 2)
                x += math.copysign(0.022, ux) * cheek_flare * front_w
                hollow_w = math.exp(-((z - 1.385) / 0.060) ** 2) * math.exp(-((abs(ux) - 0.66) / 0.28) ** 2)
                x -= math.copysign(0.026, ux) * hollow_w * (0.5 + 0.5 * front_w)

                # Protruding sculpted jaw / muzzle (-Y front below nose)
                jaw_bell = math.exp(-((z - 1.345) / 0.072) ** 2) * (front_w ** 1.4) * math.exp(-(ux / 0.72) ** 2)
                y -= 0.082 * jaw_bell
                # Soft chin curve beneath mouth
                chin_bell = math.exp(-((z - 1.292) / 0.042) ** 2) * (front_w ** 1.6) * math.exp(-(ux / 0.45) ** 2)
                y -= 0.048 * chin_bell
                z -= 0.024 * chin_bell

                # Sculpted brow ridge overarching sockets
                brow_bell = math.exp(-((z - 1.590) / 0.038) ** 2) * (front_w ** 1.7) * math.exp(-(ux / 0.85) ** 2)
                y -= 0.036 * brow_bell

                # Subtle nose bump between eye sockets
                nose_bell = math.exp(-((z - 1.460) / 0.036) ** 2) * (front_w ** 2.2) * math.exp(-(ux / 0.16) ** 2)
                y -= 0.026 * nose_bell

            p = Vector((x, y, z))

            # Smooth orbital socket recesses (big Right -X, smaller Left +X)
            d_r = (p - eye_r_anchor).length
            if d_r < 0.155:
                p.y += 0.046 * math.exp(-((d_r / 0.082) ** 2))
            d_l = (p - eye_l_anchor).length
            if d_l < 0.122:
                p.y += 0.040 * math.exp(-((d_l / 0.064) ** 2))

            # Carved concave mouth pocket right in front skull mesh (zero separate box!)
            if p.y < head_center.y - 0.16:
                mx = abs(p.x) / 0.092
                mz = (p.z - 1.342) / 0.032
                m_env = math.exp(-(mx ** 4) - (mz ** 4))
                p.y += 0.068 * m_env

            v = bm.verts.new(p)
            uv_u = (0.5 + 0.32 * (p.x / 0.30)) if t > 0.80 else (j / n_seg)
            uv_v = (0.5 + 0.32 * (-p.y / 0.30)) if t > 0.80 else t
            ring_verts.append((v, uv_u, uv_v))
        rings.append(ring_verts)

    for i in range(n_rings - 1):
        ra = rings[i]
        rb = rings[i + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1_fix = ra[nj][1] if (i / (n_rings - 1) > 0.78 or nj != 0) else 1.0
            for lp, uv_c in zip(f.loops, [(ra[j][1], ra[j][2]), (u1_fix, ra[j][2]), (u1_fix, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[uv].uv = uv_c

    # Close neck & crown caps
    for edge_ring, flip in [(rings[0], True), (rings[-1], False)]:
        center = sum((rv[0].co for rv in edge_ring), Vector((0, 0, 0))) / len(edge_ring)
        cv = bm.verts.new(center)
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            tri = (cv, edge_ring[nj][0], edge_ring[j][0]) if flip else (cv, edge_ring[j][0], edge_ring[nj][0])
            f = bm.faces.new(tri)
            for lp in f.loops:
                lp[uv].uv = (0.5, 0.02 if flip else 0.98)

    # Small stylized zombie ears sculpted smoothly on ±X temples
    for sx in (-1.0, 1.0):
        bm_ear = bmesh.new()
        bmesh.ops.create_uvsphere(bm_ear, u_segments=10, v_segments=8, radius=1.0)
        uv_ear = bm_ear.loops.layers.uv.new("UVMap")
        ear_center = head_center + Vector((sx * 0.278, 0.020, -0.015))
        for v in bm_ear.verts:
            p = Vector((v.co.x * 0.036, v.co.y * 0.044, v.co.z * 0.068))
            p.x += sx * 0.010 * max(0.0, v.co.z)
            v.co = ear_center + p
        for f in bm_ear.faces:
            for lp in f.loops:
                lp[uv_ear].uv = (0.5, 0.48)
        merge_bmesh(bm, bm_ear)

    head_obj = finalize_bmesh_object(f"{prefix}_Head", bm, col, skin_mat)

    # Asymmetrical glossy eyes cleanly seated inside the sculpted sockets
    eye_objs = []
    eye_logs = []
    for side_name, anchor, r_xy, r_z in [
        ("R", eye_r_anchor + Vector((0.0, 0.042, 0.0)), (0.092, 0.096), 0.040),
        ("L", eye_l_anchor + Vector((0.0, 0.040, 0.0)), (0.068, 0.072), 0.034),
    ]:
        bm_e = bmesh.new()
        uv_e = bm_e.loops.layers.uv.new("UVMap")
        bmesh.ops.create_uvsphere(bm_e, u_segments=16, v_segments=12, radius=1.0)
        for v in bm_e.verts:
            v.co = anchor + Vector((v.co.x * r_xy[0], v.co.y * r_z, v.co.z * r_xy[1]))
        for f in bm_e.faces:
            for lp in f.loops:
                rel = lp.vert.co - anchor
                u_v = 0.5 + rel.x / (2.15 * r_xy[0])
                v_v = 0.5 + rel.z / (2.15 * r_xy[1])
                lp[uv_e].uv = (max(0.02, min(0.98, u_v)), max(0.02, min(0.98, v_v)))
        eo = finalize_bmesh_object(f"{prefix}_Eye_{side_name}", bm_e, col, eye_mat)
        eye_objs.append(eo)

        eye_front_y = min(v.co.y for v in eo.data.vertices)
        rim_pts = [v.co.y for v in head_obj.data.vertices if 0.085 < (v.co - anchor).length < 0.165]
        rim_y = min(rim_pts) if rim_pts else eye_front_y
        eye_logs.append(f"{side_name}:inset={(eye_front_y - rim_y) * 1000.0:.1f}mm")

    print(f"{prefix}_EYE_INSET:", " | ".join(eye_logs))

    # Recessed dark mouth interior lining
    bm_mouth = bmesh.new()
    bmesh.ops.create_uvsphere(bm_mouth, u_segments=14, v_segments=10, radius=1.0)
    uv_m = bm_mouth.loops.layers.uv.new("UVMap")
    for v in bm_mouth.verts:
        v.co = Vector((v.co.x * 0.072, v.co.y * 0.026 - 0.296, v.co.z * 0.022 + 1.342))
    for f in bm_mouth.faces:
        for lp in f.loops:
            lp[uv_m].uv = (0.5, 0.5)
    mouth_obj = finalize_bmesh_object(f"{prefix}_MouthCavity", bm_mouth, col, dark_mat)

    # Organic curved single hanging buck tooth (smooth, zero box corners, clear of mouth depth)
    tooth_pts = [
        Vector((-0.034, -0.326, 1.366)),
        Vector((-0.035, -0.340, 1.338)),
        Vector((-0.035, -0.338, 1.306)),
    ]
    bm_tooth = build_tube_along_points(tooth_pts, [0.022, 0.020, 0.011], n_seg=8, cap_ends=True, scale_xy=(1.25, 0.72))
    tooth_obj = finalize_bmesh_object(f"{prefix}_Tooth", bm_tooth, col, tooth_mat)

    result = [head_obj] + eye_objs + [mouth_obj, tooth_obj]

    if has_hair:
        bm_hair = bmesh.new()
        hair_specs = [
            [Vector((-0.072, -0.025, 1.75)), Vector((-0.095, -0.020, 1.85)), Vector((-0.118, -0.012, 1.94)), Vector((-0.132, 0.002, 1.99))],
            [Vector((0.004, -0.020, 1.76)), Vector((0.008, -0.015, 1.88)), Vector((0.014, -0.005, 1.98)), Vector((0.020, 0.010, 2.03))],
            [Vector((0.080, -0.025, 1.74)), Vector((0.105, -0.018, 1.84)), Vector((0.128, -0.008, 1.92)), Vector((0.142, 0.006, 1.97))],
        ]
        for pts in hair_specs:
            merge_bmesh(bm_hair, build_tube_along_points(pts, [0.025, 0.021, 0.013, 0.004], n_seg=8, cap_ends=True))
        hair_obj = finalize_bmesh_object(f"{prefix}_Hair", bm_hair, col, dark_mat)
        result.append(hair_obj)

    return result


def build_sculpted_sweater_and_limbs(
    col,
    mats,
    prefix: str,
    add_belt: bool = False,
):
    """
    Build smoothly contoured knitted sweater torso (zero beveled boxes), curved collar,
    sculpted multi-segment swinging tie (returned with z splits for 3-bone skinning),
    contoured sleeves with ribbed cuffs (zero sphere joints), clawed arms, trousers, and loafers.
    """
    suit_mat = mats["suit"]
    skin_mat = mats["skin"]
    pants_mat = mats["pants"]
    shoe_mat = mats["shoe"]
    tie_mat = mats["tie"]
    collar_mat = mats["collar"]
    claw_mat = mats["tooth"]

    # 1. Sculpted Organic Sweater Torso (Z = 0.56 .. 1.24, 22 rings x 28 segs)
    # Bottom (v=0..0.11) uses ribbed hem UV band, top (v=0.89..1) uses ribbed neckline
    n_rings = 22
    n_seg = 28
    bm_torso = bmesh.new()
    uv_t = bm_torso.loops.layers.uv.new("UVMap")
    torso_rings = []

    profile = [
        # (z, rx, ry, y_offset, hem_wave, rib_bulge)
        (0.57, 0.258, 0.168, 0.008, 0.016, 0.006),
        (0.60, 0.264, 0.175, 0.006, 0.012, 0.010),  # Ribbed waistband cuff bottom
        (0.65, 0.258, 0.174, 0.002, 0.004, 0.000),  # Slight waist curve
        (0.73, 0.270, 0.184, -0.006, 0.000, 0.000),  # Soft zombie belly swell
        (0.84, 0.280, 0.188, -0.005, 0.000, 0.000),
        (0.95, 0.286, 0.184, 0.004, 0.000, 0.000),   # Full chest & mid-back
        (1.06, 0.292, 0.178, 0.016, 0.000, 0.000),   # Hunched upper back / shoulders
        (1.13, 0.268, 0.164, 0.020, 0.000, 0.000),   # Shoulder slope in
        (1.18, 0.205, 0.140, 0.012, 0.000, 0.006),   # Taper to collarbone
        (1.22, 0.145, 0.118, 0.000, 0.000, 0.008),   # Ribbed neck opening
        (1.24, 0.128, 0.108, -0.005, 0.000, 0.000),
    ]
    # Subdivide profile linearly to n_rings for ultra-smooth silhouette
    sampled = []
    for i in range(n_rings):
        f_idx = (i / (n_rings - 1)) * (len(profile) - 1)
        k0 = min(len(profile) - 2, int(f_idx))
        frac = f_idx - k0
        a, b = profile[k0], profile[k0 + 1]
        sampled.append(tuple(a[m] * (1.0 - frac) + b[m] * frac for m in range(len(a))))

    for i, (z, rx, ry, y_off, hem_w, rib_b) in enumerate(sampled):
        v_coord = i / (n_rings - 1)
        r_verts = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            # Soft rounded superellipse (exponent 2.4 -> plush cloth, never sharp square)
            r_mod = (abs(ca) ** 2.4 + abs(sa) ** 2.4) ** (-1.0 / 2.4)
            # Slight V-dip on front chest collar & scalloped zombie hem
            z_mod = z - hem_w * math.cos(ang * 4.0)
            if v_coord > 0.85 and -sa < -0.35:
                z_mod -= 0.032 * ((v_coord - 0.85) / 0.15) * (-(-sa) - 0.35)
            back_hunch = max(0.0, sa) * 0.022 * math.exp(-((z - 1.07) / 0.16) ** 2)
            x = ca * r_mod * (rx + rib_b)
            y = y_off + sa * r_mod * (ry + rib_b) + back_hunch
            r_verts.append((bm_torso.verts.new(Vector((x, y, z_mod))), j / n_seg, v_coord))
        torso_rings.append(r_verts)

    for i in range(n_rings - 1):
        ra = torso_rings[i]
        rb = torso_rings[i + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm_torso.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1_fix = 1.0 if nj == 0 else ra[nj][1]
            for lp, uv_c in zip(f.loops, [(ra[j][1], ra[j][2]), (u1_fix, ra[j][2]), (u1_fix, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[uv_t].uv = uv_c

    # Close bottom coat cavity cleanly & neck top
    for edge_ring, flip, center_z in [(torso_rings[0], True, 0.59), (torso_rings[-1], False, 1.22)]:
        cv = bm_torso.verts.new(Vector((0.0, 0.0, center_z)))
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            tri = (cv, edge_ring[nj][0], edge_ring[j][0]) if flip else (cv, edge_ring[j][0], edge_ring[nj][0])
            f = bm_torso.faces.new(tri)
            for lp in f.loops:
                lp[uv_t].uv = (0.5, 0.04 if flip else 0.96)

    torso_obj = finalize_bmesh_object(f"{prefix}_Torso", bm_torso, col, suit_mat)

    # 2. Curved White Folded Dress Collar (wrapping front/sides of neck organically)
    collar_pts = [
        Vector((-0.125, -0.055, 1.205)),
        Vector((-0.095, -0.115, 1.185)),
        Vector((-0.032, -0.145, 1.175)),
        Vector((0.032, -0.145, 1.175)),
        Vector((0.095, -0.115, 1.185)),
        Vector((0.125, -0.055, 1.205)),
    ]
    bm_collar = build_tube_along_points(collar_pts, [0.022, 0.030, 0.034, 0.034, 0.030, 0.022], n_seg=10, cap_ends=True, scale_xy=(0.75, 1.25))
    collar_obj = finalize_bmesh_object(f"{prefix}_Collar", bm_collar, col, collar_mat)

    # 3. Sculpted Multi-Section Necktie (knot + tapering blade + diamond arrow tip for 3-bone smooth cloth swing!)
    bm_tie = bmesh.new()
    tie_uv = bm_tie.loops.layers.uv.new("UVMap")
    tie_profile = [
        # (z, half_width, half_thick, y_front)
        (1.208, 0.042, 0.022, -0.155),
        (1.182, 0.048, 0.026, -0.168),  # Knot bulge
        (1.150, 0.032, 0.016, -0.178),  # Knot pinch
        (1.105, 0.036, 0.015, -0.188),  # Upper blade (Bone_Tie_1 / 2 transition)
        (1.045, 0.044, 0.015, -0.195),
        (0.985, 0.049, 0.014, -0.197),  # Mid blade
        (0.928, 0.052, 0.013, -0.194),  # Widest blade above arrow point
        (0.888, 0.032, 0.010, -0.192),  # Arrow taper (Bone_Tie_3)
        (0.848, 0.005, 0.004, -0.190),  # Rounded tip
    ]
    n_tseg = 12
    tie_rings = []
    for i, (tz, tw, tt, ty) in enumerate(tie_profile):
        v_coord = i / (len(tie_profile) - 1)
        tr = []
        for j in range(n_tseg):
            ang = (2.0 * math.pi * j) / n_tseg
            ca, sa = math.cos(ang), math.sin(ang)
            r_mod = (abs(ca) ** 2.6 + abs(sa) ** 2.6) ** (-1.0 / 2.6)
            tr.append((bm_tie.verts.new(Vector((ca * r_mod * tw, ty + sa * r_mod * tt, tz))), j / n_tseg, v_coord))
        tie_rings.append(tr)

    for i in range(len(tie_rings) - 1):
        ra, rb = tie_rings[i], tie_rings[i + 1]
        for j in range(n_tseg):
            nj = (j + 1) % n_tseg
            f = bm_tie.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1_fix = 1.0 if nj == 0 else ra[nj][1]
            for lp, uv_c in zip(f.loops, [(ra[j][1], ra[j][2]), (u1_fix, ra[j][2]), (u1_fix, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[tie_uv].uv = uv_c
    for edge_ring, flip in [(tie_rings[0], True), (tie_rings[-1], False)]:
        center = sum((rv[0].co for rv in edge_ring), Vector((0, 0, 0))) / len(edge_ring)
        cv = bm_tie.verts.new(center)
        for j in range(n_tseg):
            nj = (j + 1) % n_seg if False else (j + 1) % n_tseg
            tri = (cv, edge_ring[nj][0], edge_ring[j][0]) if flip else (cv, edge_ring[j][0], edge_ring[nj][0])
            f = bm_tie.faces.new(tri)
            for lp in f.loops:
                lp[tie_uv].uv = (0.5, 0.5)
    tie_obj = finalize_bmesh_object(f"{prefix}_Tie", bm_tie, col, tie_mat)

    # Optional waist belt & silver buckle (BucketheadZombie.png)
    belt_objs = []
    if add_belt:
        bm_belt = bmesh.new()
        uv_bl = bm_belt.loops.layers.uv.new("UVMap")
        belt_rings = []
        for bz in (0.640, 0.685, 0.728):
            br = []
            rx_b, ry_b = 0.272, 0.188
            for j in range(n_seg):
                ang = (2.0 * math.pi * j) / n_seg
                ca, sa = math.cos(ang), math.sin(ang)
                r_mod = (abs(ca) ** 2.4 + abs(sa) ** 2.4) ** (-1.0 / 2.4)
                br.append((bm_belt.verts.new(Vector((ca * r_mod * rx_b, -0.002 + sa * r_mod * ry_b, bz))), j / n_seg, (bz - 0.640) / 0.088))
            belt_rings.append(br)
        for i in range(2):
            ra, rb = belt_rings[i], belt_rings[i + 1]
            for j in range(n_seg):
                nj = (j + 1) % n_seg
                f = bm_belt.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
                for lp, uv_c in zip(f.loops, [(ra[j][1], ra[j][2]), (ra[nj][1], ra[j][2]), (ra[nj][1], rb[j][2]), (ra[j][1], rb[j][2])]):
                    lp[uv_bl].uv = uv_c
        belt_obj = finalize_bmesh_object(f"{prefix}_Belt", bm_belt, col, mats["belt"])

        # Smooth beveled silver belt buckle (tube frame + plate, zero jagged box)
        bm_bk = bmesh.new()
        bmesh.ops.create_uvsphere(bm_bk, u_segments=14, v_segments=10, radius=1.0)
        uv_bk = bm_bk.loops.layers.uv.new("UVMap")
        for v in bm_bk.verts:
            p = Vector((v.co.x * 0.056, v.co.y * 0.018, v.co.z * 0.052))
            p.x = math.copysign(abs(p.x) ** 0.75 * (0.056 ** 0.25), p.x)
            p.z = math.copysign(abs(p.z) ** 0.75 * (0.052 ** 0.25), p.z)
            v.co = Vector((p.x, -0.195 + p.y, 0.685 + p.z))
        for f in bm_bk.faces:
            for lp in f.loops:
                lp[uv_bk].uv = (0.5, 0.5)
        buckle_obj = finalize_bmesh_object(f"{prefix}_BeltBuckle", bm_bk, col, mats["metal"])
        belt_objs = [belt_obj, buckle_obj]

    # 4. Contoured Trousers & Sculpted Almond Loafers (zero raw cylinders or boxes!)
    legs_objs = []
    for side_name, sx in [("R", -1.0), ("L", 1.0)]:
        leg_pts = [
            Vector((sx * 0.150, 0.005, 0.65)),
            Vector((sx * 0.155, -0.008, 0.48)),
            Vector((sx * 0.156, -0.012, 0.34)),  # Soft knee curve
            Vector((sx * 0.155, 0.004, 0.20)),
            Vector((sx * 0.155, 0.002, 0.115)),  # Pant cuff overhang
            Vector((sx * 0.155, 0.000, 0.095)),
        ]
        bm_leg = build_tube_along_points(leg_pts, [0.116, 0.104, 0.096, 0.090, 0.096, 0.072], n_seg=14, cap_ends=True)
        leg_obj = finalize_bmesh_object(f"{prefix}_Leg_{side_name}", bm_leg, col, pants_mat)

        # Sculpted rounded leather loafer grounded at exact Z = 0.000m
        bm_shoe = bmesh.new()
        bmesh.ops.create_uvsphere(bm_shoe, u_segments=18, v_segments=12, radius=1.0)
        uv_s = bm_shoe.loops.layers.uv.new("UVMap")
        shoe_cx = sx * 0.155
        for v in bm_shoe.verts:
            ux, uy, uz = v.co.x, v.co.y, v.co.z  # -Y front toe
            # Wider forefoot, slim heel, arched instep, flat sole base
            width = 0.098 * (1.0 + 0.16 * max(0.0, -uy) - 0.14 * max(0.0, uy))
            length = 0.172
            h_scale = 0.068 * (0.72 + 0.42 * max(0.0, uy + 0.4))
            x = shoe_cx + ux * width
            y = -0.055 + uy * length
            z = 0.056 + uz * h_scale
            if uy < -0.2:
                # Rounded slightly upturned classic zombie shoe toe
                z += 0.010 * ((-uy - 0.2) ** 1.4)
            if z < 0.0:
                z = 0.0
            elif uz < -0.45:
                # Flat planted shoe sole bottom
                z *= 0.28
            v.co = Vector((x, y, z))
        for f in bm_shoe.faces:
            for lp in f.loops:
                lp[uv_s].uv = (0.5, 0.5)
        shoe_obj = finalize_bmesh_object(f"{prefix}_Shoe_{side_name}", bm_shoe, col, shoe_mat)
        legs_objs.append((leg_obj, shoe_obj, f"Bone_Leg_{side_name}"))

    # 5. Seamless Contoured Knitted Sleeves + Green Forearms + Articulated Claws
    arm_objs = []
    for side_name, sx in [("R", -1.0), ("L", 1.0)]:
        # Smooth Bezier-arched shoulder sleeve tucking seamlessly inside Torso (zero 90-deg armpit kink!)
        sh_pos = Vector((sx * 0.295, -0.035, 1.090))
        el_pos = Vector((sx * 0.345, -0.260, 1.040))
        wr_pos = Vector((sx * 0.330, -0.585, 1.000))

        slv_pts = [
            Vector((sx * 0.215, 0.010, 1.085)),
            Vector((sx * 0.268, -0.010, 1.092)),
            sh_pos,
            Vector((sx * 0.324, -0.115, 1.072)),
            Vector((sx * 0.338, -0.195, 1.054)),
            el_pos - Vector((0.0, -0.015, 0.0)),
            el_pos + Vector((sx * 0.002, -0.032, 0.002)),  # Ribbed knit sleeve cuff!
        ]
        bm_up = build_tube_along_points(slv_pts, [0.072, 0.086, 0.090, 0.088, 0.085, 0.082, 0.086], n_seg=14, cap_ends=True)
        up_obj = finalize_bmesh_object(f"{prefix}_UpperArm_{side_name}", bm_up, col, suit_mat)

        # Forearm emerging smoothly inside sleeve cuff -> contoured forearm -> sculpted palm + claws
        fa_pts = [
            el_pos + Vector((0.0, 0.045, 0.0)),
            el_pos.lerp(wr_pos, 0.30),
            el_pos.lerp(wr_pos, 0.70),
            wr_pos - Vector((0.0, -0.015, 0.0)),
            wr_pos,
        ]
        bm_fore = build_tube_along_points(fa_pts, [0.068, 0.074, 0.070, 0.066, 0.064], n_seg=14, cap_ends=True)
        fwd = (wr_pos - el_pos).normalized()
        up_ax = Vector((0.0, 0.0, 1.0))
        side_ax = Vector((sx, 0.0, 0.0))
        bm_palm, bm_claws = make_claw_hand_bm(wr_pos, fwd, up_ax, side_ax, hand_scale=1.05)
        merge_bmesh(bm_fore, bm_palm)

        fore_obj = finalize_bmesh_object(f"{prefix}_Forearm_{side_name}", bm_fore, col, skin_mat)
        claws_obj = finalize_bmesh_object(f"{prefix}_Claws_{side_name}", bm_claws, col, claw_mat)
        arm_objs.append((up_obj, fore_obj, claws_obj, sh_pos, el_pos, wr_pos, side_name))

    return torso_obj, collar_obj, tie_obj, belt_objs, legs_objs, arm_objs


def build_smooth_pov_arm(col, mats):
    """Build sleek First-Person Zombie Arm pointing along -Y with knitted sleeve + ribbed cuff + clawed hand."""
    suit_mat = mats["suit"]
    cuff_mat = mats["cuff"]
    skin_mat = mats["skin"]
    claw_mat = mats["tooth"]

    sl_pts = [
        Vector((0.025, 0.35, -0.032)),
        Vector((0.018, 0.22, -0.020)),
        Vector((0.008, 0.10, -0.008)),
        Vector((0.000, -0.015, 0.000)),
    ]
    bm_sl = build_tube_along_points(sl_pts, [0.094, 0.092, 0.086, 0.082], n_seg=14, cap_ends=True)
    sl_obj = finalize_bmesh_object("PovArm_Sleeve", bm_sl, col, suit_mat)

    cuff_pts = [Vector((0.0, 0.005, 0.0)), Vector((0.0, -0.028, 0.002)), Vector((0.0, -0.058, 0.003))]
    bm_cf = build_tube_along_points(cuff_pts, [0.086, 0.090, 0.084], n_seg=14, cap_ends=True)
    cf_obj = finalize_bmesh_object("PovArm_Cuff", bm_cf, col, cuff_mat)

    wr_pos = Vector((0.0, -0.185, 0.015))
    bm_fa = build_tube_along_points(
        [Vector((0.0, -0.035, 0.002)), Vector((0.0, -0.110, 0.010)), wr_pos],
        [0.068, 0.070, 0.062],
        n_seg=12,
        cap_ends=True,
    )
    bm_palm, bm_claws = make_claw_hand_bm(wr_pos, Vector((0.0, -1.0, 0.0)), Vector((0.0, 0.0, 1.0)), Vector((1.0, 0.0, 0.0)), hand_scale=0.92)
    merge_bmesh(bm_fa, bm_palm)

    hand_obj = finalize_bmesh_object("PovArm_Hand", bm_fa, col, skin_mat)
    claws_obj = finalize_bmesh_object("PovArm_Claws", bm_claws, col, claw_mat)
    return [sl_obj, cf_obj, hand_obj, claws_obj]


# ---------------------------------------------------------------------------
# Rigging & 3-Bone Smooth Skinned Swinging Tie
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


def reset_pose_bones(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        pb.scale = Vector((1.0, 1.0, 1.0))


def key_all_bones(arm_obj, frame: int):
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="location", frame=frame)
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)
        pb.keyframe_insert(data_path="scale", frame=frame)


def build_zombie_rig(
    col,
    rig_name: str,
    head_objs,
    torso_obj,
    collar_obj,
    tie_obj,
    belt_objs,
    legs_objs,
    arm_objs,
    bucket_objs=None,
    bucket_pivot=None,
):
    """
    Create unified hierarchy rig:
    - Rigid/organic sculpted body parts parented via BONE transform (zero drift).
    - Necktie cleanly Skinned across Bone_Tie_1 -> Bone_Tie_2 -> Bone_Tie_3 for fluid ragdoll cloth bend!
    - Optional Buckethead Bone_Bucket parented to Bone_Head for idle bob & tank-scale curl block.
    """
    bone_assignments = [
        (torso_obj, "Bone_Torso"),
        (collar_obj, "Bone_Torso"),
    ]
    for ho in head_objs:
        bone_assignments.append((ho, "Bone_Head"))
    for bo in belt_objs:
        bone_assignments.append((bo, "Bone_Torso"))
    for leg_obj, shoe_obj, bname in legs_objs:
        bone_assignments.append((leg_obj, bname))
        bone_assignments.append((shoe_obj, bname))
    for up_obj, fore_obj, claws_obj, _, _, _, sname in arm_objs:
        bone_assignments.append((up_obj, f"Bone_UpperArm_{sname}"))
        bone_assignments.append((fore_obj, f"Bone_Forearm_{sname}"))
        bone_assignments.append((claws_obj, f"Bone_Forearm_{sname}"))
    if bucket_objs:
        for bk_o in bucket_objs:
            bone_assignments.append((bk_o, "Bone_Bucket"))

    bpy.context.view_layer.update()
    orig_centers = {obj.name: (world_bbox_center(obj), obj.matrix_world.copy()) for obj, _ in bone_assignments}

    arm_data = bpy.data.armatures.new(f"{rig_name}_Data")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new(rig_name, arm_data)
    col.objects.link(arm_obj)
    arm_obj.location = Vector((0.0, 0.0, 0.0))

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb_root = arm_data.edit_bones.new("Bone_Root")
    eb_root.head = Vector((0.0, 0.0, 0.0))
    eb_root.tail = Vector((0.0, 0.0, 0.35))
    eb_root.roll = 0.0

    eb_hips = arm_data.edit_bones.new("Bone_Hips")
    eb_hips.head = Vector((0.0, 0.0, 0.62))
    eb_hips.tail = Vector((0.0, 0.0, 0.85))
    eb_hips.parent = eb_root
    eb_hips.use_connect = False
    eb_hips.roll = 0.0

    eb_torso = arm_data.edit_bones.new("Bone_Torso")
    eb_torso.head = Vector((0.0, 0.0, 0.82))
    eb_torso.tail = Vector((0.0, 0.0, 1.22))
    eb_torso.parent = eb_hips
    eb_torso.use_connect = False
    eb_torso.roll = 0.0

    eb_head = arm_data.edit_bones.new("Bone_Head")
    eb_head.head = Vector((0.0, -0.01, 1.22))
    eb_head.tail = Vector((0.0, -0.02, 1.72))
    eb_head.parent = eb_torso
    eb_head.use_connect = False
    eb_head.roll = 0.0

    # 3-Bone Cloth Chain for Swinging Tie (Bone_Tie_1 -> Bone_Tie_2 -> Bone_Tie_3)
    eb_t1 = arm_data.edit_bones.new("Bone_Tie_1")
    eb_t1.head = Vector((0.0, -0.175, 1.20))
    eb_t1.tail = Vector((0.0, -0.192, 1.07))
    eb_t1.parent = eb_torso
    eb_t1.use_connect = False
    eb_t1.align_roll(Vector((0.0, -1.0, 0.0)))

    eb_t2 = arm_data.edit_bones.new("Bone_Tie_2")
    eb_t2.head = Vector((0.0, -0.192, 1.07))
    eb_t2.tail = Vector((0.0, -0.196, 0.95))
    eb_t2.parent = eb_t1
    eb_t2.use_connect = True
    eb_t2.align_roll(Vector((0.0, -1.0, 0.0)))

    eb_t3 = arm_data.edit_bones.new("Bone_Tie_3")
    eb_t3.head = Vector((0.0, -0.196, 0.95))
    eb_t3.tail = Vector((0.0, -0.192, 0.84))
    eb_t3.parent = eb_t2
    eb_t3.use_connect = True
    eb_t3.align_roll(Vector((0.0, -1.0, 0.0)))

    if bucket_objs:
        bp = bucket_pivot if bucket_pivot is not None else Vector((0.0, -0.015, 1.56))
        eb_bk = arm_data.edit_bones.new("Bone_Bucket")
        eb_bk.head = bp.copy()
        eb_bk.tail = bp + Vector((0.0, 0.0, 0.42))
        eb_bk.parent = eb_head
        eb_bk.use_connect = False
        eb_bk.roll = 0.0

    for _, _, leg_b in legs_objs:
        sx = 1.0 if leg_b.endswith("_L") else -1.0
        eb_leg = arm_data.edit_bones.new(leg_b)
        eb_leg.head = Vector((sx * 0.155, 0.0, 0.62))
        eb_leg.tail = Vector((sx * 0.155, 0.0, 0.06))
        eb_leg.parent = eb_hips
        eb_leg.use_connect = False
        eb_leg.align_roll(Vector((0.0, -1.0, 0.0)))

    for _, _, _, sh_pos, el_pos, wr_pos, sname in arm_objs:
        eb_up = arm_data.edit_bones.new(f"Bone_UpperArm_{sname}")
        eb_up.head = sh_pos.copy()
        eb_up.tail = el_pos.copy()
        eb_up.parent = eb_torso
        eb_up.use_connect = False
        eb_up.align_roll(Vector((0.0, 0.0, 1.0)))

        eb_fa = arm_data.edit_bones.new(f"Bone_Forearm_{sname}")
        eb_fa.head = el_pos.copy()
        eb_fa.tail = wr_pos.copy()
        eb_fa.parent = eb_up
        eb_fa.use_connect = True
        eb_fa.align_roll(Vector((0.0, 0.0, 1.0)))

    bpy.ops.object.mode_set(mode="OBJECT")

    # Parent rigid/sculpted meshes to bones with zero positional drift
    for obj, bname in bone_assignments:
        _, orig_mw = orig_centers[obj.name]
        bone = arm_data.bones[bname]
        tail_mat = arm_obj.matrix_world @ bone.matrix_local @ Matrix.Translation((0.0, bone.length, 0.0))
        obj.parent = arm_obj
        obj.parent_type = "BONE"
        obj.parent_bone = bname
        obj.matrix_parent_inverse = tail_mat.inverted()
        obj.matrix_world = orig_mw

    # Smooth skinning on the 3-bone necktie so it bends softly like cloth
    vg1 = tie_obj.vertex_groups.new(name="Bone_Tie_1")
    vg2 = tie_obj.vertex_groups.new(name="Bone_Tie_2")
    vg3 = tie_obj.vertex_groups.new(name="Bone_Tie_3")
    for v in tie_obj.data.vertices:
        z = v.co.z
        if z >= 1.13:
            w1, w2, w3 = 1.0, 0.0, 0.0
        elif z >= 1.04:
            a = (1.13 - z) / 0.09
            w1, w2, w3 = 1.0 - a, a, 0.0
        elif z >= 0.96:
            w1, w2, w3 = 0.0, 1.0, 0.0
        elif z >= 0.90:
            a = (0.96 - z) / 0.06
            w1, w2, w3 = 0.0, 1.0 - a, a
        else:
            w1, w2, w3 = 0.0, 0.0, 1.0
        if w1 > 0.0:
            vg1.add([v.index], w1, "REPLACE")
        if w2 > 0.0:
            vg2.add([v.index], w2, "REPLACE")
        if w3 > 0.0:
            vg3.add([v.index], w3, "REPLACE")

    tie_obj.parent = arm_obj
    tie_obj.parent_type = "OBJECT"
    mod = tie_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True

    bpy.context.view_layer.update()
    for obj, _ in bone_assignments:
        orig_c, _ = orig_centers[obj.name]
        drift = (world_bbox_center(obj) - orig_c).length
        if drift >= 0.001:
            raise RuntimeError(f"Bone parenting drift on {obj.name}: {drift:.6f}m")

    print(f"{rig_name}_VERIFIED: {len(bone_assignments)} bone-parented + skinned 3-bone Tie (<0.001m drift)")
    return arm_obj


def apply_tie_pose(set_world_rot, pitch_deg: float, left_swing_deg: float, lag_phase: float = 0.0, swing_amp: float = 0.0):
    """
    Pose the 3-bone necktie with subtle ragdoll-like secondary bend swinging leftward (-X).
    Note: Positive rotation around +Y swings -Z downward vector toward -X (viewer left in Front/3-4!).
    """
    s1 = left_swing_deg * 0.45 + swing_amp * 0.42 * math.sin(lag_phase)
    s2 = left_swing_deg * 0.65 + swing_amp * 0.68 * math.sin(lag_phase - 0.95)
    s3 = left_swing_deg * 0.85 + swing_amp * 0.92 * math.sin(lag_phase - 1.85)

    p1 = pitch_deg * 0.55 + (swing_amp * 0.28) * math.cos(lag_phase)
    p2 = pitch_deg * 0.35 + (swing_amp * 0.35) * math.cos(lag_phase - 1.0)
    p3 = pitch_deg * 0.25 + (swing_amp * 0.42) * math.cos(lag_phase - 1.9)

    set_world_rot("Bone_Tie_1", Vector((math.radians(p1), math.radians(s1), 0.0)).normalized() if (p1 != 0 or s1 != 0) else Vector((1, 0, 0)), math.hypot(p1, s1))
    set_world_rot("Bone_Tie_2", Vector((math.radians(p2), math.radians(s2), 0.0)).normalized() if (p2 != 0 or s2 != 0) else Vector((1, 0, 0)), math.hypot(p2, s2))
    set_world_rot("Bone_Tie_3", Vector((math.radians(p3), math.radians(s3), 0.0)).normalized() if (p3 != 0 or s3 != 0) else Vector((1, 0, 0)), math.hypot(p3, s3))


def author_common_idle_walk_slashes(arm_obj, set_world_rot, set_world_loc_delta):
    """Create shared Idle, WalkShuffle, AttackSlashR, AttackSlashL, AttackSlashBoth NLA tracks."""
    # 1. Idle (frames 1..37 loop)
    idle_act = bpy.data.actions.new("Idle")
    arm_obj.animation_data.action = idle_act
    for f in (1, 10, 19, 28, 37):
        ph = 2.0 * math.pi * ((f - 1) / 36.0)
        reset_pose_bones(arm_obj)
        set_world_loc_delta("Bone_Hips", Vector((0.0, 0.0, -0.025 * (1.0 - math.cos(ph)) * 0.5)))
        set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), 6.0 + 3.0 * math.sin(ph))
        set_world_rot("Bone_Head", Vector((0.0, 1.0, 0.0)), 4.5 * math.sin(ph - 0.5))
        set_world_rot("Bone_UpperArm_L", Vector((1.0, 0.0, 0.0)), 5.0 * math.sin(ph))
        set_world_rot("Bone_UpperArm_R", Vector((1.0, 0.0, 0.0)), -5.0 * math.sin(ph))
        apply_tie_pose(set_world_rot, pitch_deg=7.5, left_swing_deg=6.5, lag_phase=ph, swing_amp=3.2)
        key_all_bones(arm_obj, f)
    smooth_action_fcurves(idle_act)
    t_idle = arm_obj.animation_data.nla_tracks.new()
    t_idle.name = "Idle"
    t_idle.strips.new("Idle", 1, idle_act).name = "Idle"

    # 2. WalkShuffle (frames 1..25 loop): fluid secondary left-swinging tie lag while walking!
    walk_act = bpy.data.actions.new("WalkShuffle")
    arm_obj.animation_data.action = walk_act
    for f in [1, 4, 7, 10, 13, 16, 19, 22, 25]:
        ph = 2.0 * math.pi * ((f - 1) / 24.0)
        s = math.sin(ph)
        reset_pose_bones(arm_obj)
        set_world_loc_delta("Bone_Hips", Vector((0.0, 0.0, -0.045 * abs(math.cos(ph)))))
        set_world_rot("Bone_Hips", Vector((0.0, 1.0, 0.0)), 5.0 * s)
        set_world_rot("Bone_Torso", Vector((0.0, 0.0, 1.0)), -7.5 * s)
        set_world_rot("Bone_Leg_L", Vector((1.0, 0.0, 0.0)), 24.0 * s)
        set_world_rot("Bone_Leg_R", Vector((1.0, 0.0, 0.0)), -24.0 * s)
        set_world_rot("Bone_UpperArm_L", Vector((1.0, 0.0, 0.0)), -12.0 * s)
        set_world_rot("Bone_UpperArm_R", Vector((1.0, 0.0, 0.0)), 12.0 * s)
        set_world_rot("Bone_Head", Vector((0.0, 1.0, 0.0)), -7.0 * s)
        apply_tie_pose(set_world_rot, pitch_deg=14.0, left_swing_deg=18.5, lag_phase=ph, swing_amp=12.0)
        key_all_bones(arm_obj, f)
    smooth_action_fcurves(walk_act)
    t_walk = arm_obj.animation_data.nla_tracks.new()
    t_walk.name = "WalkShuffle"
    t_walk.strips.new("WalkShuffle", 1, walk_act).name = "WalkShuffle"

    # 3. AttackSlashR (frames 1..17)
    sr_act = bpy.data.actions.new("AttackSlashR")
    arm_obj.animation_data.action = sr_act
    for f in (1, 17):
        reset_pose_bones(arm_obj)
        key_all_bones(arm_obj, f)
    reset_pose_bones(arm_obj)
    set_world_rot("Bone_Torso", Vector((0.0, 0.0, 1.0)), -20.0)
    set_world_rot("Bone_UpperArm_R", Vector((0.0, 0.0, 1.0)), -40.0)
    set_world_rot("Bone_Forearm_R", Vector((0.0, 0.0, 1.0)), -18.0)
    apply_tie_pose(set_world_rot, pitch_deg=9.0, left_swing_deg=10.0, lag_phase=0.6, swing_amp=4.0)
    key_all_bones(arm_obj, 4)
    reset_pose_bones(arm_obj)
    set_world_rot("Bone_Torso", Vector((0.0, 0.0, 1.0)), 24.0)
    set_world_rot("Bone_UpperArm_R", Vector((0.0, 0.0, 1.0)), 54.0)
    set_world_rot("Bone_Forearm_R", Vector((1.0, 0.0, 0.0)), 16.0)
    apply_tie_pose(set_world_rot, pitch_deg=14.0, left_swing_deg=18.0, lag_phase=1.8, swing_amp=6.0)
    key_all_bones(arm_obj, 8)
    smooth_action_fcurves(sr_act)
    t_sr = arm_obj.animation_data.nla_tracks.new()
    t_sr.name = "AttackSlashR"
    t_sr.strips.new("AttackSlashR", 1, sr_act).name = "AttackSlashR"

    # 4. AttackSlashL (frames 1..17)
    sl_act = bpy.data.actions.new("AttackSlashL")
    arm_obj.animation_data.action = sl_act
    for f in (1, 17):
        reset_pose_bones(arm_obj)
        key_all_bones(arm_obj, f)
    reset_pose_bones(arm_obj)
    set_world_rot("Bone_Torso", Vector((0.0, 0.0, 1.0)), 20.0)
    set_world_rot("Bone_UpperArm_L", Vector((0.0, 0.0, 1.0)), 40.0)
    set_world_rot("Bone_Forearm_L", Vector((0.0, 0.0, 1.0)), 18.0)
    apply_tie_pose(set_world_rot, pitch_deg=9.0, left_swing_deg=4.0, lag_phase=0.5, swing_amp=4.0)
    key_all_bones(arm_obj, 4)
    reset_pose_bones(arm_obj)
    set_world_rot("Bone_Torso", Vector((0.0, 0.0, 1.0)), -24.0)
    set_world_rot("Bone_UpperArm_L", Vector((0.0, 0.0, 1.0)), -54.0)
    set_world_rot("Bone_Forearm_L", Vector((1.0, 0.0, 0.0)), 16.0)
    apply_tie_pose(set_world_rot, pitch_deg=14.0, left_swing_deg=16.0, lag_phase=2.2, swing_amp=6.0)
    key_all_bones(arm_obj, 8)
    smooth_action_fcurves(sl_act)
    t_sl = arm_obj.animation_data.nla_tracks.new()
    t_sl.name = "AttackSlashL"
    t_sl.strips.new("AttackSlashL", 1, sl_act).name = "AttackSlashL"

    # 5. AttackSlashBoth (frames 1..23): Dual top-down claw slam
    sb_act = bpy.data.actions.new("AttackSlashBoth")
    arm_obj.animation_data.action = sb_act
    for f in (1, 23):
        reset_pose_bones(arm_obj)
        key_all_bones(arm_obj, f)
    reset_pose_bones(arm_obj)
    set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), -16.0)
    set_world_rot("Bone_UpperArm_L", Vector((1.0, 0.0, 0.0)), -76.0)
    set_world_rot("Bone_UpperArm_R", Vector((1.0, 0.0, 0.0)), -76.0)
    set_world_rot("Bone_Forearm_L", Vector((1.0, 0.0, 0.0)), -20.0)
    set_world_rot("Bone_Forearm_R", Vector((1.0, 0.0, 0.0)), -20.0)
    apply_tie_pose(set_world_rot, pitch_deg=5.0, left_swing_deg=9.0, lag_phase=0.3, swing_amp=3.0)
    key_all_bones(arm_obj, 6)
    reset_pose_bones(arm_obj)
    set_world_loc_delta("Bone_Hips", Vector((0.0, 0.0, -0.06)))
    set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), 22.0)
    set_world_rot("Bone_UpperArm_L", Vector((1.0, 0.0, 0.0)), 50.0)
    set_world_rot("Bone_UpperArm_R", Vector((1.0, 0.0, 0.0)), 50.0)
    set_world_rot("Bone_Forearm_L", Vector((1.0, 0.0, 0.0)), 22.0)
    set_world_rot("Bone_Forearm_R", Vector((1.0, 0.0, 0.0)), 22.0)
    apply_tie_pose(set_world_rot, pitch_deg=18.0, left_swing_deg=13.0, lag_phase=1.2, swing_amp=6.0)
    key_all_bones(arm_obj, 12)
    smooth_action_fcurves(sb_act)
    t_sb = arm_obj.animation_data.nla_tracks.new()
    t_sb.name = "AttackSlashBoth"
    t_sb.strips.new("AttackSlashBoth", 1, sb_act).name = "AttackSlashBoth"

    return t_idle, t_walk, t_sr, t_sl, t_sb


# ---------------------------------------------------------------------------
# Cycles Studio & Export Helpers
# ---------------------------------------------------------------------------
def setup_preview_studio(studio_col):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 44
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
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = srgb_to_linear_rgba("#1C1A24")
        bg.inputs["Strength"].default_value = 0.72

    bm_disc = bmesh.new()
    bmesh.ops.create_cone(bm_disc, cap_ends=True, cap_tris=False, segments=48, radius1=1.45, radius2=1.45, depth=0.02)
    disc_mat = create_solid_material("PreviewFloorMat", "#14121A", roughness=0.88, specular=0.14)
    disc_obj = finalize_bmesh_object("Preview_TurntableDisc", bm_disc, studio_col, disc_mat, location=(0.0, 0.0, -0.011))

    def add_light(name, loc, target_loc, energy, size, col_rgb):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col_rgb
        lo = bpy.data.objects.new(name, ld)
        studio_col.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target_loc) - lo.location).to_track_quat("-Z", "Y").to_euler()

    tgt = Vector((0.0, 0.0, 0.96))
    add_light("Key", (2.2, -2.6, 2.5), tgt, 235.0, 2.4, (1.0, 0.96, 0.94))
    add_light("Fill", (-2.2, -2.1, 1.6), tgt, 125.0, 2.6, (0.86, 0.92, 1.0))
    add_light("Rim", (-1.5, 2.5, 2.3), tgt, 180.0, 2.2, (0.94, 0.88, 1.0))

    cam_data = bpy.data.cameras.new("PreviewCamera")
    cam_data.lens = 46.0
    cam_obj = bpy.data.objects.new("PreviewCamera", cam_data)
    studio_col.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj, disc_obj


def aim_camera(cam_obj, loc, tgt):
    cam_obj.location = Vector(loc)
    cam_obj.rotation_euler = (Vector(tgt) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()


def read_png_rgba(filepath: str) -> np.ndarray:
    img = bpy.data.images.load(filepath)
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return np.flipud(buf.reshape((h, w, 4)))


def stitch_grid_2x2(paths, out_name: str, out_path: str):
    imgs = [read_png_rgba(p) for p in paths]
    h, w, _ = imgs[0].shape
    grid = np.zeros((h * 2, w * 2, 4), dtype=np.float32)
    grid[0:h, 0:w] = imgs[0]
    grid[0:h, w : 2 * w] = imgs[1]
    grid[h : 2 * h, 0:w] = imgs[2]
    grid[h : 2 * h, w : 2 * w] = imgs[3]
    grid[h - 2 : h + 2, :, :3] = 0.35
    grid[:, w - 2 : w + 2, :3] = 0.35
    grid[..., 3] = 1.0
    out_img = save_rgba_png(out_name, grid, out_path)
    bpy.data.images.remove(out_img)


def stitch_strip(paths, out_name: str, out_path: str):
    imgs = [read_png_rgba(p) for p in paths]
    h, w, _ = imgs[0].shape
    strip = np.zeros((h, w * len(imgs), 4), dtype=np.float32)
    for idx, img in enumerate(imgs):
        strip[:, idx * w : (idx + 1) * w] = img
        if idx > 0:
            strip[:, idx * w - 2 : idx * w + 2, :3] = 0.35
    strip[..., 3] = 1.0
    out_img = save_rgba_png(out_name, strip, out_path)
    bpy.data.images.remove(out_img)


def export_rigged_fbx(collection, arm_obj, filepath: str):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in collection.objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=filepath,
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
    print(f"EXPORTED_RIGGED_FBX: {filepath}")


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


def set_collection_hidden(col, hidden: bool):
    for obj in col.objects:
        obj.hide_render = hidden
        obj.hide_viewport = hidden


def collection_mesh_stats(col):
    verts = polys = tris = 0
    min_p = Vector((1e9, 1e9, 1e9))
    max_p = Vector((-1e9, -1e9, -1e9))
    for o in col.objects:
        if o.type != "MESH":
            continue
        m = o.data
        verts += len(m.vertices)
        polys += len(m.polygons)
        tris += sum(max(1, len(p.vertices) - 2) for p in m.polygons)
        for v in m.vertices:
            wp = o.matrix_world @ v.co
            min_p.x, min_p.y, min_p.z = min(min_p.x, wp.x), min(min_p.y, wp.y), min(min_p.z, wp.z)
            max_p.x, max_p.y, max_p.z = max(max_p.x, wp.x), max(max_p.y, wp.y), max(max_p.z, wp.z)
    return verts, polys, tris, min_p, max_p
