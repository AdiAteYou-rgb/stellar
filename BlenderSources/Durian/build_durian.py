"""
Build a stylized, low-poly 3D Durian model in Blender 5.3.1 with:
- Smoothly recessed eye sockets + 20-segment recessed curved eyes that nestle
  inside the head contour with zero popping out
- Goofy expression: sculpted asymmetrical eyebrows, off-kilter playful gaze, and a
  lopsided open buck-tooth grin
- Crisp flat-faceted chunky pyramidal spikes, woody stem, and 4 crown leaves
- Total budget: 1,000-2,000 polygons and <= 2,000 triangles
- Exports Durian.fbx + PNG textures to Assets/Resources/Models/Durian/ and saves Durian.blend
"""

import math
import os
import shutil
import sys
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector


# ---------------------------------------------------------------------------
# Paths & Constants
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
TEXTURE_DIR = os.path.join(SCRIPT_DIR, "textures")
PREVIEW_DIR = os.path.join(SCRIPT_DIR, "previews")
BLEND_PATH = os.path.join(SCRIPT_DIR, "Durian.blend")

UNITY_MODEL_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "Durian")
UNITY_TEX_DIR = os.path.join(UNITY_MODEL_DIR, "Textures")
FBX_PATH = os.path.join(UNITY_MODEL_DIR, "Durian.fbx")

BODY_CENTER = Vector((0.0, 0.0, 0.73))
BODY_RX = 0.56
BODY_RY = 0.54
BODY_RZ = 0.68

EYE_X = 0.164
EYE_Z = 0.798
EYE_MESH_RX = 0.132
EYE_MESH_RZ = 0.150
EYE_SOCKET_RADIUS_MUL = 1.26
EYE_SOCKET_DEPTH = 0.095
EYE_APEX_INSET = 0.022
EYE_EDGE_DEPTH = 0.044


def ensure_dirs():
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(UNITY_MODEL_DIR, exist_ok=True)
    os.makedirs(UNITY_TEX_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Analytical Surface Functions (Shared by Mesh + Procedural Textures)
# ---------------------------------------------------------------------------
def warp_u_to_alpha(u: float) -> float:
    """Cluster azimuth samples smoothly toward front center (u=0.5 -> alpha=0 -> -Y)."""
    s_u = 2.0 * u - 1.0
    return math.pi * (0.38 * s_u + 0.62 * (s_u ** 3))


def warp_v_to_phi(v: float) -> float:
    """Cluster latitude samples gently around the front face band."""
    t_v = 2.0 * v - 1.0
    return 0.5 * math.pi * (0.76 * t_v + 0.24 * (t_v ** 3))


def eval_unindented_hull(alpha: float, phi: float) -> Vector:
    """Smooth ovoid + ribbed side/back husk lobes + soft face frame ridges."""
    cos_p = math.cos(phi)
    sin_p = math.sin(phi)
    sin_a = math.sin(alpha)
    cos_a = math.cos(alpha)

    waist_mod = 1.0 + 0.055 * math.sin(phi * 1.4 - 0.35) - 0.04 * (sin_p ** 2)
    r_horiz = cos_p * waist_mod

    back_mask = max(0.0, min(1.0, (abs(alpha) - 0.48) / 0.45))
    lobe_rib = 0.032 * math.cos(5.0 * alpha) * (cos_p ** 1.2) * back_mask
    ridge_angle = abs(alpha) - 0.66
    frame_ridge = 0.024 * math.exp(-((ridge_angle / 0.21) ** 2)) * (cos_p ** 1.5)

    front_weight = max(0.0, math.cos(alpha)) ** 2.0 * (cos_p ** 1.4)
    flat_y = 0.020 * front_weight

    rad_scale = 1.0 + lobe_rib + frame_ridge
    x = BODY_RX * r_horiz * sin_a * rad_scale
    y = -BODY_RY * r_horiz * cos_a * rad_scale + flat_y
    z = BODY_CENTER.z + BODY_RZ * sin_p
    return Vector((x, y, z))


def eval_unindented_face_y(x: float, z: float) -> float:
    """Exact un-indented front (-Y) surface depth for any (x, z) on the face."""
    nz = max(-0.98, min(0.98, (z - BODY_CENTER.z) / BODY_RZ))
    phi = math.asin(nz)
    cos_p = max(0.08, math.cos(phi))
    waist_mod = 1.0 + 0.055 * math.sin(phi * 1.4 - 0.35) - 0.04 * (nz ** 2)
    r_horiz = cos_p * waist_mod

    alpha = math.asin(max(-0.95, min(0.95, x / max(1e-4, BODY_RX * r_horiz))))
    for _ in range(3):
        ridge_angle = abs(alpha) - 0.66
        back_mask = max(0.0, min(1.0, (abs(alpha) - 0.48) / 0.45))
        lobe_rib = 0.032 * math.cos(5.0 * alpha) * (cos_p ** 1.2) * back_mask
        frame_ridge = 0.024 * math.exp(-((ridge_angle / 0.21) ** 2)) * (cos_p ** 1.5)
        rad_scale = 1.0 + lobe_rib + frame_ridge
        alpha = math.asin(max(-0.95, min(0.95, x / max(1e-4, BODY_RX * r_horiz * rad_scale))))

    return eval_unindented_hull(alpha, phi).y


def eval_body_point(u: float, v: float) -> Vector:
    """Sculpted body point with compact, smoothly localized inward eye sockets."""
    alpha = warp_u_to_alpha(u)
    phi = warp_v_to_phi(v)
    pt = eval_unindented_hull(alpha, phi)

    if pt.y < -0.12:
        front_fade = max(0.0, min(1.0, (-pt.y - 0.12) / 0.20))

        socket_push = 0.0
        rim_cushion = 0.0
        for sign_x in (-1.0, 1.0):
            ex = sign_x * EYE_X
            dx = (pt.x - ex) / (EYE_MESH_RX * EYE_SOCKET_RADIUS_MUL)
            dz = (pt.z - EYE_Z) / (EYE_MESH_RZ * EYE_SOCKET_RADIUS_MUL)
            d = math.hypot(dx, dz)

            if d < 1.0:
                w = (1.0 - d * d) ** 2
                socket_push = max(socket_push, EYE_SOCKET_DEPTH * w)

            rim_d = (d - 1.05) / 0.26
            rim_cushion += 0.006 * math.exp(-(rim_d * rim_d))

        mx = pt.x / 0.15
        mz = (pt.z - 0.575) / 0.055
        mouth_push = 0.007 * math.exp(-(mx * mx + mz * mz))

        pt.y += front_fade * (socket_push - rim_cushion + mouth_push)

    return pt


# ---------------------------------------------------------------------------
# Color & Texture Helpers (Pure NumPy -> Blender PNG)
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


def generate_goofy_eye_texture(
    name: str,
    filepath: str,
    iris_cx: float,
    iris_cz: float,
    iris_r: float,
    pupil_r: float,
) -> bpy.types.Image:
    e_size = 512
    eu = np.linspace(0.0, 1.0, e_size, dtype=np.float32)
    ev = np.linspace(1.0, 0.0, e_size, dtype=np.float32)
    euu, evv = np.meshgrid(eu, ev)
    ex = (euu - 0.5) * 2.0
    ez = (evv - 0.5) * 2.0
    er = np.hypot(ex / 0.94, ez / 0.94)

    # Warm ivory sclera feathering cleanly into warm bronze socket color
    eye_rgb = np.zeros((e_size, e_size, 3), dtype=np.float32)
    eye_rgb[:] = np.array(srgb_hex("#FCF9EF"), dtype=np.float32)

    rim_t1 = np.clip((er - 0.50) / 0.14, 0.0, 1.0)
    sclera_mid = np.array(srgb_hex("#C9B079"), dtype=np.float32)
    eye_rgb = eye_rgb * (1.0 - 0.80 * (rim_t1[..., None] ** 1.2)) + sclera_mid * (0.80 * (rim_t1[..., None] ** 1.2))

    rim_t2 = np.clip((er - 0.58) / 0.13, 0.0, 1.0)
    socket_edge_col = np.array(srgb_hex("#876015"), dtype=np.float32)
    eye_rgb = eye_rgb * (1.0 - 0.98 * (rim_t2[..., None] ** 1.1)) + socket_edge_col * (0.98 * (rim_t2[..., None] ** 1.1))

    # Off-kilter goofy iris & pupil
    r_iris = np.hypot(ex - iris_cx, ez - iris_cz)
    iris_edge = np.clip((iris_r - r_iris) / 0.022, 0.0, 1.0)
    iris_base = np.array(srgb_hex("#341807"), dtype=np.float32)
    iris_amber = np.array(srgb_hex("#915219"), dtype=np.float32)
    amber_crescent = np.clip((-(ez - iris_cz) - 0.02) / max(iris_r * 0.78, 0.05), 0.0, 1.0) * np.clip(r_iris / max(iris_r, 0.05), 0.0, 1.0)
    iris_col = iris_base * (1.0 - 0.65 * amber_crescent[..., None]) + iris_amber * (0.65 * amber_crescent[..., None])
    eye_rgb = eye_rgb * (1.0 - iris_edge[..., None]) + iris_col * iris_edge[..., None]

    pupil_edge = np.clip((pupil_r - r_iris) / 0.016, 0.0, 1.0)[..., None]
    pupil_col = np.array(srgb_hex("#120802"), dtype=np.float32)
    eye_rgb = eye_rgb * (1.0 - pupil_edge) + pupil_col * pupil_edge

    # Crisp twin white catchlight sparkles relative to iris center
    g1 = np.clip((0.082 - np.hypot(ex - (iris_cx - 0.105), ez - (iris_cz + 0.13))) / 0.014, 0.0, 1.0)
    g2 = np.clip((0.040 - np.hypot(ex - (iris_cx + 0.085), ez - (iris_cz - 0.105))) / 0.011, 0.0, 1.0)
    glint_mask = np.clip(g1 + g2, 0.0, 1.0)[..., None]
    eye_rgb = eye_rgb * (1.0 - glint_mask) + np.array([1.0, 1.0, 1.0], dtype=np.float32) * glint_mask

    eye_rgba = np.ones((e_size, e_size, 4), dtype=np.float32)
    eye_rgba[..., :3] = np.clip(eye_rgb, 0.0, 1.0)
    return save_rgba_png(name, eye_rgba, filepath)


def generate_textures():
    # ------------------------------------------------------------------
    # 1. Durian_Body_BaseColor.png (1024x1024)
    # ------------------------------------------------------------------
    b_size = 1024
    u_lin = np.linspace(0.0, 1.0, b_size, dtype=np.float32)
    v_lin = np.linspace(1.0, 0.0, b_size, dtype=np.float32)
    uu, vv = np.meshgrid(u_lin, v_lin)

    s_u = 2.0 * uu - 1.0
    t_v = 2.0 * vv - 1.0
    alpha = np.pi * (0.38 * s_u + 0.62 * (s_u ** 3))
    phi = 0.5 * np.pi * (0.76 * t_v + 0.24 * (t_v ** 3))

    cos_p = np.cos(phi)
    sin_p = np.sin(phi)
    sin_a = np.sin(alpha)
    cos_a = np.cos(alpha)

    waist_mod = 1.0 + 0.055 * np.sin(phi * 1.4 - 0.35) - 0.04 * (sin_p ** 2)
    r_horiz = cos_p * waist_mod
    back_mask = np.clip((np.abs(alpha) - 0.48) / 0.45, 0.0, 1.0)
    lobe_rib = 0.032 * np.cos(5.0 * alpha) * (np.maximum(0.0, cos_p) ** 1.2) * back_mask
    frame_ridge = 0.024 * np.exp(-(((np.abs(alpha) - 0.66) / 0.21) ** 2)) * (np.maximum(0.0, cos_p) ** 1.5)
    rad_scale = 1.0 + lobe_rib + frame_ridge

    wx = BODY_RX * r_horiz * sin_a * rad_scale
    wy = -BODY_RY * r_horiz * cos_a * rad_scale
    wz = BODY_CENTER.z + BODY_RZ * sin_p

    rib_wave = 0.5 + 0.5 * np.cos(5.0 * alpha)
    organic_mottle = 0.06 * np.sin(alpha * 11.0 + phi * 7.0) * np.cos(alpha * 6.0 - phi * 9.0)
    rind_t = np.clip(0.24 + 0.46 * vv + 0.24 * rib_wave + organic_mottle, 0.0, 1.0)
    rind_stops = [
        (0.00, "#3E320C"),
        (0.35, "#6B5717"),
        (0.70, "#9E8022"),
        (1.00, "#C4A131"),
    ]
    body_rgb = build_palette_ramp(rind_t, rind_stops)

    is_front = wy < 0.0
    face_rx_panel = 0.345
    face_rz_panel = 0.425
    face_d = np.hypot(wx / face_rx_panel, (wz - (BODY_CENTER.z + 0.015)) / face_rz_panel)
    face_mask = np.where(is_front, 1.0 - np.clip((face_d - 0.89) / 0.14, 0.0, 1.0), 0.0)
    seam_band = np.where(is_front, np.exp(-(((face_d - 0.96) / 0.060) ** 2)), 0.0)

    face_t = np.clip(0.46 + 0.50 * ((wz - BODY_CENTER.z) / face_rz_panel) - 0.20 * (face_d ** 1.5), 0.0, 1.0)
    face_stops = [
        (0.00, "#B88520"),
        (0.45, "#DCA93A"),
        (0.85, "#EBC152"),
        (1.00, "#F2CF6B"),
    ]
    face_rgb = build_palette_ramp(face_t, face_stops)

    seam_col = np.array(srgb_hex("#4D3B10"), dtype=np.float32)
    body_rgb = body_rgb * (1.0 - face_mask[..., None]) + face_rgb * face_mask[..., None]
    seam_w = np.clip(seam_band * 0.72, 0.0, 0.72)[..., None]
    body_rgb = body_rgb * (1.0 - seam_w) + seam_col * seam_w

    ao_col = np.array(srgb_hex("#876015"), dtype=np.float32)
    blush_col = np.array(srgb_hex("#E37C30"), dtype=np.float32)
    for sign_x in (-1.0, 1.0):
        ex = sign_x * EYE_X
        r_sock = np.hypot((wx - ex) / (EYE_MESH_RX * 1.05), (wz - EYE_Z) / (EYE_MESH_RZ * 1.05))
        ao_inner = np.clip(1.0 - (r_sock - 0.62) / 0.45, 0.0, 1.0)
        ao_mask = np.where(is_front, (ao_inner ** 1.3) * 0.72, 0.0)[..., None]
        body_rgb = body_rgb * (1.0 - ao_mask) + ao_col * ao_mask

        bx = (wx - sign_x * 0.215) / 0.070
        bz = (wz - 0.620) / 0.042
        blush_mask = np.where(is_front, np.exp(-(bx * bx + bz * bz)) * 0.42, 0.0)[..., None]
        body_rgb = body_rgb * (1.0 - blush_mask) + blush_col * blush_mask

    # Goofy lopsided open grin + cute single off-center buck tooth
    mx0, mx1 = -0.115, 0.128
    mt = np.clip((wx - mx0) / (mx1 - mx0), 0.0, 1.0)
    lip_top = 0.592 + 0.020 * mt - 0.010 * np.sin(np.pi * mt)
    lip_bot = lip_top - 0.062 * (np.maximum(0.0, np.sin(np.pi * mt)) ** 0.85)
    # Signed distance inside mouth capsule
    half_h = np.maximum(0.004, 0.5 * (lip_top - lip_bot))
    mid_z = 0.5 * (lip_top + lip_bot)
    mouth_end_fade = np.where((wx >= mx0) & (wx <= mx1), 1.0, 0.0)
    dx_end = np.maximum(0.0, np.maximum(mx0 - wx, wx - mx1))
    dist_mouth = np.hypot(dx_end, np.maximum(0.0, np.abs(wz - mid_z) - half_h))
    # Anti-aliased outline + interior
    outline_mask = np.where(is_front, np.clip((0.0105 - dist_mouth) / 0.0035, 0.0, 1.0), 0.0)
    interior_mask = np.where(is_front & (mouth_end_fade > 0.5), np.clip((half_h - np.abs(wz - mid_z)) / 0.0035, 0.0, 1.0), 0.0)

    mouth_dark = np.array(srgb_hex("#351A06"), dtype=np.float32)
    outline_col = np.array(srgb_hex("#4B2A0C"), dtype=np.float32)
    body_rgb = body_rgb * (1.0 - outline_mask[..., None]) + outline_col * outline_mask[..., None]
    body_rgb = body_rgb * (1.0 - interior_mask[..., None]) + mouth_dark * interior_mask[..., None]

    # Cheeky little pink tongue peek at lower-right interior
    tg_d = np.hypot((wx - 0.030) / 0.052, (wz - 0.546) / 0.022)
    tongue_mask = interior_mask * np.clip((1.0 - tg_d) / 0.14, 0.0, 1.0)
    tongue_col = np.array(srgb_hex("#DF5C56"), dtype=np.float32)
    body_rgb = body_rgb * (1.0 - tongue_mask[..., None]) + tongue_col * tongue_mask[..., None]

    # Single cute off-center white buck tooth hanging from upper lip!
    tx0, tx1 = -0.042, 0.008
    tz_top = lip_top + 0.001
    tz_bot = lip_top - 0.034
    t_cx = 0.5 * (tx0 + tx1)
    t_cz = 0.5 * (tz_top + tz_bot)
    t_hx = 0.5 * (tx1 - tx0) - 0.006
    t_hz = 0.5 * (tz_top - tz_bot) - 0.006
    d_tooth = np.hypot(np.maximum(0.0, np.abs(wx - t_cx) - t_hx), np.maximum(0.0, np.abs(wz - t_cz) - t_hz)) - 0.006
    tooth_mask = interior_mask * np.clip((-d_tooth) / 0.003, 0.0, 1.0)
    tooth_col = np.array(srgb_hex("#FFF8E6"), dtype=np.float32)
    body_rgb = body_rgb * (1.0 - tooth_mask[..., None]) + tooth_col * tooth_mask[..., None]

    body_rgba = np.ones((b_size, b_size, 4), dtype=np.float32)
    body_rgba[..., :3] = np.clip(body_rgb, 0.0, 1.0)
    body_img = save_rgba_png("Durian_Body_BaseColor", body_rgba, os.path.join(TEXTURE_DIR, "Durian_Body_BaseColor.png"))

    # ------------------------------------------------------------------
    # 2. Durian_Spike_BaseColor.png (512x512)
    # ------------------------------------------------------------------
    s_size = 512
    su = np.linspace(0.0, 1.0, s_size, dtype=np.float32)
    sv = np.linspace(1.0, 0.0, s_size, dtype=np.float32)
    _, sv_g = np.meshgrid(su, sv)
    spike_stops = [
        (0.00, "#4F4012"),
        (0.30, "#836B1C"),
        (0.65, "#C7A129"),
        (0.90, "#F0C637"),
        (1.00, "#FFE468"),
    ]
    spike_rgb = build_palette_ramp(sv_g, spike_stops)
    spike_rgba = np.ones((s_size, s_size, 4), dtype=np.float32)
    spike_rgba[..., :3] = spike_rgb
    spike_img = save_rgba_png("Durian_Spike_BaseColor", spike_rgba, os.path.join(TEXTURE_DIR, "Durian_Spike_BaseColor.png"))

    # ------------------------------------------------------------------
    # 3. Goofy Left & Right Eye Textures (512x512 each)
    # ------------------------------------------------------------------
    eye_l_img = generate_goofy_eye_texture(
        "Durian_Eye_L_BaseColor",
        os.path.join(TEXTURE_DIR, "Durian_Eye_L_BaseColor.png"),
        iris_cx=+0.055,
        iris_cz=+0.058,
        iris_r=0.39,
        pupil_r=0.205,
    )
    eye_r_img = generate_goofy_eye_texture(
        "Durian_Eye_R_BaseColor",
        os.path.join(TEXTURE_DIR, "Durian_Eye_R_BaseColor.png"),
        iris_cx=+0.072,
        iris_cz=-0.052,
        iris_r=0.33,
        pupil_r=0.170,
    )

    # ------------------------------------------------------------------
    # 4. Durian_Foliage_BaseColor.png (512x512)
    # ------------------------------------------------------------------
    fu = np.linspace(0.0, 1.0, s_size, dtype=np.float32)
    fv = np.linspace(1.0, 0.0, s_size, dtype=np.float32)
    fuu, fvv = np.meshgrid(fu, fv)
    center_d = np.abs(fuu - 0.5) * 2.0
    fol_t = np.clip(0.55 * fvv + 0.35 * center_d, 0.0, 1.0)
    foliage_stops = [
        (0.00, "#2B4F12"),
        (0.45, "#4A7D20"),
        (0.85, "#6EA62E"),
        (1.00, "#8BC242"),
    ]
    fol_rgb = build_palette_ramp(fol_t, foliage_stops)
    midrib = np.exp(-((fuu - 0.5) / 0.035) ** 2) * (1.0 - 0.35 * fvv)
    fol_rgb = np.clip(fol_rgb + 0.055 * midrib[..., None], 0.0, 1.0)

    fol_rgba = np.ones((s_size, s_size, 4), dtype=np.float32)
    fol_rgba[..., :3] = fol_rgb
    foliage_img = save_rgba_png("Durian_Foliage_BaseColor", fol_rgba, os.path.join(TEXTURE_DIR, "Durian_Foliage_BaseColor.png"))

    for tex_name in (
        "Durian_Body_BaseColor.png",
        "Durian_Spike_BaseColor.png",
        "Durian_Eye_L_BaseColor.png",
        "Durian_Eye_R_BaseColor.png",
        "Durian_Foliage_BaseColor.png",
    ):
        shutil.copy2(os.path.join(TEXTURE_DIR, tex_name), os.path.join(UNITY_TEX_DIR, tex_name))

    return body_img, spike_img, eye_l_img, eye_r_img, foliage_img


# ---------------------------------------------------------------------------
# Materials (Blender 5.3 Principled BSDF)
# ---------------------------------------------------------------------------
def create_image_material(
    name: str,
    img: bpy.types.Image,
    roughness: float,
    specular: float = 0.25,
    coat_weight: float = 0.0,
    subsurface: float = 0.0,
):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Coat Weight"].default_value = coat_weight
    bsdf.inputs["Subsurface Weight"].default_value = subsurface
    if subsurface > 0.0:
        bsdf.inputs["Subsurface Scale"].default_value = 0.025

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "EXTEND"
    tex.location = (-320, 220)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def create_solid_material(name: str, hex_color: str, roughness: float, specular: float = 0.25):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = srgb_to_linear_rgba(hex_color)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    return mat


# ---------------------------------------------------------------------------
# Mesh Helpers & Low-Poly Durian Parts
# ---------------------------------------------------------------------------
def finalize_bmesh_object(name: str, bm: bmesh.types.BMesh, collection, material, smooth: bool = True):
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
    return obj


def merge_bmesh(dst_bm, src_bm, xform_matrix: Matrix = None):
    if xform_matrix is not None:
        bmesh.ops.transform(src_bm, matrix=xform_matrix, verts=src_bm.verts)
    tmp = bpy.data.meshes.new("_tmp_merge")
    src_bm.to_mesh(tmp)
    src_bm.free()
    dst_bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)


def build_durian_body(collection, body_mat):
    """Build low-poly ovoid durian hull (448 polys) with compact inward eye sockets."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    u_seg = 28
    v_seg = 16

    p_bot = eval_body_point(0.5, 0.0)
    p_top = eval_body_point(0.5, 1.0)
    v_bot = bm.verts.new(p_bot)
    v_top = bm.verts.new(p_top)

    rings = []
    for j in range(1, v_seg):
        v_frac = j / v_seg
        ring = []
        for i in range(u_seg + 1):
            u_frac = i / u_seg
            vert = bm.verts.new(eval_body_point(u_frac, v_frac))
            ring.append((vert, u_frac, v_frac))
        rings.append(ring)

    bottom_ring = rings[0]
    for i in range(u_seg):
        va, ua, va_t = bottom_ring[i]
        vb, ub, vb_t = bottom_ring[i + 1]
        f = bm.faces.new((v_bot, vb, va))
        for loop, uv in zip(f.loops, [(0.5 * (ua + ub), 0.0), (ub, vb_t), (ua, va_t)]):
            loop[uv_layer].uv = uv

    for r_idx in range(len(rings) - 1):
        r0 = rings[r_idx]
        r1 = rings[r_idx + 1]
        for i in range(u_seg):
            v00, u00, t00 = r0[i]
            v10, u10, t10 = r0[i + 1]
            v11, u11, t11 = r1[i + 1]
            v01, u01, t01 = r1[i]
            f = bm.faces.new((v00, v10, v11, v01))
            for loop, uv in zip(f.loops, [(u00, t00), (u10, t10), (u11, t11), (u01, t01)]):
                loop[uv_layer].uv = uv

    top_ring = rings[-1]
    for i in range(u_seg):
        va, ua, va_t = top_ring[i]
        vb, ub, vb_t = top_ring[i + 1]
        f = bm.faces.new((v_top, va, vb))
        for loop, uv in zip(f.loops, [(0.5 * (ua + ub), 1.0), (ua, va_t), (ub, vb_t)]):
            loop[uv_layer].uv = uv

    return finalize_bmesh_object("DR_Body", bm, collection, body_mat, smooth=True)


def build_recessed_eye(name: str, sign_x: float, collection, eye_mat):
    """
    Build a smooth round 20-segment recessed eye (60 polys, 100 tris) contoured to
    sit cleanly INSIDE the head contour without popping out.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    n_rad = 20
    n_rings = 3
    ex = sign_x * EYE_X

    def make_eye_point(r_frac: float, ang: float):
        dx = r_frac * math.cos(ang)
        dz = r_frac * math.sin(ang)
        wx = ex + dx * EYE_MESH_RX
        wz = EYE_Z + dz * EYE_MESH_RZ
        y_ref = eval_unindented_face_y(wx, wz)
        wy = y_ref + EYE_APEX_INSET + EYE_EDGE_DEPTH * (r_frac ** 2.35)
        u = 0.5 + 0.47 * dx
        v = 0.5 + 0.47 * dz
        return Vector((wx, wy, wz)), (u, v)

    p_center, uv_center = make_eye_point(0.0, 0.0)
    v_center = bm.verts.new(p_center)

    rings = []
    for k in range(1, n_rings + 1):
        rf = k / n_rings
        ring = []
        for i in range(n_rad):
            ang = (2.0 * math.pi * i) / n_rad
            pt, uv = make_eye_point(rf, ang)
            ring.append((bm.verts.new(pt), uv))
        rings.append(ring)

    r0 = rings[0]
    for i in range(n_rad):
        ni = (i + 1) % n_rad
        v1, uv1 = r0[i]
        v2, uv2 = r0[ni]
        f = bm.faces.new((v_center, v2, v1))
        for loop, uv in zip(f.loops, [uv_center, uv2, uv1]):
            loop[uv_layer].uv = uv

    for k in range(n_rings - 1):
        ra = rings[k]
        rb = rings[k + 1]
        for i in range(n_rad):
            ni = (i + 1) % n_rad
            va0, uva0 = ra[i]
            va1, uva1 = ra[ni]
            vb0, uvb0 = rb[i]
            vb1, uvb1 = rb[ni]
            f = bm.faces.new((va0, va1, vb1, vb0))
            for loop, uv in zip(f.loops, [uva0, uva1, uvb1, uvb0]):
                loop[uv_layer].uv = uv

    return finalize_bmesh_object(name, bm, collection, eye_mat, smooth=True)


def build_brow_tube(name: str, xz_radii, collection, brow_mat):
    """Build a sculpted expressive eyebrow hugging the forehead surface (~30 polys, ~48 tris)."""
    bm = bmesh.new()
    pts = []
    radii = []
    for x, z, rad in xz_radii:
        y = eval_unindented_face_y(x, z) - 0.008
        pts.append(Vector((x, y, z)))
        radii.append(rad)

    n_seg = 6
    rings = []
    for idx, (p, rad) in enumerate(zip(pts, radii)):
        p_prev = pts[max(0, idx - 1)]
        p_next = pts[min(len(pts) - 1, idx + 1)]
        tang = (p_next - p_prev).normalized()
        side = tang.cross(Vector((0.0, -1.0, 0.0))).normalized()
        front = side.cross(tang).normalized()
        ring = []
        for j in range(n_seg):
            a = (2.0 * math.pi * j) / n_seg
            ring.append(bm.verts.new(p + (math.cos(a) * side + math.sin(a) * front * 0.80) * rad))
        rings.append(ring)

    for idx in range(len(rings) - 1):
        ra, rb = rings[idx], rings[idx + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            bm.faces.new((ra[j], ra[nj], rb[nj], rb[j]))

    c0 = bm.verts.new(pts[0] - (pts[1] - pts[0]).normalized() * 0.006)
    c1 = bm.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * 0.006)
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        bm.faces.new((c0, rings[0][nj], rings[0][j]))
        bm.faces.new((c1, rings[-1][j], rings[-1][nj]))

    return finalize_bmesh_object(name, bm, collection, brow_mat, smooth=True)


def build_goofy_eyebrows(collection, brow_mat):
    """Left brow arched high and quizzical; right brow relaxed low for goofy personality."""
    left_spec = [
        (-0.262, 0.918, 0.011),
        (-0.215, 0.968, 0.021),
        (-0.162, 0.996, 0.023),
        (-0.112, 0.985, 0.019),
        (-0.076, 0.955, 0.013),
    ]
    right_spec = [
        (+0.080, 0.916, 0.013),
        (+0.125, 0.942, 0.022),
        (+0.172, 0.946, 0.022),
        (+0.220, 0.930, 0.019),
        (+0.264, 0.900, 0.011),
    ]
    brow_l = build_brow_tube("DR_Brow_L", left_spec, collection, brow_mat)
    brow_r = build_brow_tube("DR_Brow_R", right_spec, collection, brow_mat)
    return brow_l, brow_r


def build_spike_bmesh(base_radius: float, length: float) -> bmesh.types.BMesh:
    """Chunky 2-ring 4-sided stylized durian pyramid (8 polys, 12 tris)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    rings_spec = [
        (0.00, base_radius * 1.00, 0.00),
        (0.40, base_radius * 0.54, 0.45),
    ]
    rings = []
    for z_frac, rad, v_uv in rings_spec:
        ring = []
        for i in range(4):
            ang = (math.pi * 0.25) + i * (math.pi * 0.5)
            vert = bm.verts.new((math.cos(ang) * rad, math.sin(ang) * rad, z_frac * length))
            ring.append((vert, i / 4.0, v_uv))
        rings.append(ring)

    tip = bm.verts.new((0.0, 0.0, length))

    r_base, r_mid = rings[0], rings[1]
    for i in range(4):
        ni = (i + 1) % 4
        va0, u0, v0 = r_base[i]
        va1, u1, _ = r_base[ni]
        vb0, _, v1 = r_mid[i]
        vb1, _, _ = r_mid[ni]
        u1_fix = 1.0 if ni == 0 else u1

        fq = bm.faces.new((va0, va1, vb1, vb0))
        for loop, uv in zip(fq.loops, [(u0, v0), (u1_fix, v0), (u1_fix, v1), (u0, v1)]):
            loop[uv_layer].uv = uv

        ft = bm.faces.new((vb0, vb1, tip))
        for loop, uv in zip(ft.loops, [(u0, v1), (u1_fix, v1), (0.5 * (u0 + u1_fix), 1.0)]):
            loop[uv_layer].uv = uv

    return bm


def build_durian_spikes(collection, spike_mat):
    """Distribute crisp flat-faceted chunky durian spikes around hull (~48 spikes = 384 polys)."""
    bm_all = bmesh.new()
    bm_all.loops.layers.uv.new("UVMap")

    ring_configs = [
        (54.0, 8, 22.5, 0.128, 0.170),     # Upper crown shoulders
        (28.0, 12, 0.0, 0.145, 0.200),     # Upper armored belly
        (2.0, 14, 12.86, 0.152, 0.216),    # Wide equator silhouette spikes
        (-25.0, 13, 0.0, 0.145, 0.200),    # Lower armored belly
        (-52.0, 10, 18.0, 0.130, 0.172),   # Bottom hull spikes
        (-74.0, 5, 36.0, 0.115, 0.148),    # Low keel spikes
    ]

    spike_count = 0
    for lat_deg, n_slots, off_deg, base_r, s_len in ring_configs:
        phi = math.radians(lat_deg)
        for k in range(n_slots):
            ang_deg = (k * 360.0 / n_slots) + off_deg
            alpha = math.radians(((ang_deg + 180.0) % 360.0) - 180.0)

            if abs(alpha) < math.radians(44.0) and -60.0 < lat_deg < 60.0:
                continue

            pt = eval_unindented_hull(alpha, phi)
            out_dir = Vector((
                pt.x / (BODY_RX * BODY_RX),
                pt.y / (BODY_RY * BODY_RY),
                (pt.z - BODY_CENTER.z) / (BODY_RZ * BODY_RZ),
            )).normalized()

            anchor = pt - out_dir * 0.032
            rot_q = Vector((0.0, 0.0, 1.0)).rotation_difference(out_dir)
            twist_q = Matrix.Rotation(alpha, 4, out_dir)
            mat = Matrix.Translation(anchor) @ twist_q @ rot_q.to_matrix().to_4x4()

            bm_s = build_spike_bmesh(base_r, s_len)
            merge_bmesh(bm_all, bm_s, mat)
            spike_count += 1

    print(f"DURIAN_SPIKE_COUNT={spike_count}")
    return finalize_bmesh_object("DR_Spikes", bm_all, collection, spike_mat, smooth=False)


def build_crown_stem_and_leaves(collection, stem_mat, foliage_mat):
    """Build sturdy top durian stem stub + 4 lively arched olive-green crown leaves (~88 polys)."""
    bm_stem = bmesh.new()
    pts = [
        Vector((0.0, 0.0, 1.37)),
        Vector((-0.01, 0.01, 1.46)),
        Vector((-0.03, 0.03, 1.54)),
        Vector((-0.05, 0.05, 1.61)),
    ]
    radii = [0.095, 0.072, 0.064, 0.072]
    rings = []
    n_seg = 8
    for idx, (p, rad) in enumerate(zip(pts, radii)):
        p_prev = pts[max(0, idx - 1)]
        p_next = pts[min(len(pts) - 1, idx + 1)]
        tang = (p_next - p_prev).normalized()
        side = tang.cross(Vector((0.0, -1.0, 0.0))).normalized()
        front = side.cross(tang).normalized()
        ring = []
        for j in range(n_seg):
            a = (2.0 * math.pi * j) / n_seg
            ring.append(bm_stem.verts.new(p + (math.cos(a) * side + math.sin(a) * front) * rad))
        rings.append(ring)

    for idx in range(len(rings) - 1):
        ra, rb = rings[idx], rings[idx + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            bm_stem.faces.new((ra[j], ra[nj], rb[nj], rb[j]))

    top_cap = bm_stem.verts.new(pts[-1] + Vector((-0.01, 0.01, 0.018)))
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        bm_stem.faces.new((rings[-1][j], rings[-1][nj], top_cap))

    stem_obj = finalize_bmesh_object("DR_CrownStem", bm_stem, collection, stem_mat, smooth=True)

    # 4 plump low-poly crown leaves (n_len=3, n_wid=2 -> 4*22 = 88 polys, 152 tris)
    bm_leaves = bmesh.new()
    bm_leaves.loops.layers.uv.new("UVMap")

    leaf_specs = [
        (-90.0, 0.27, 0.175, 0.075, 0.11),
        (-165.0, 0.31, 0.185, 0.072, 0.14),
        (-15.0, 0.31, 0.185, 0.072, 0.14),
        (90.0, 0.29, 0.175, 0.070, 0.13),
    ]
    n_len, n_wid = 3, 2
    for az_deg, leaf_len, leaf_w, arch, droop in leaf_specs:
        bm_l = bmesh.new()
        uv_l = bm_l.loops.layers.uv.new("UVMap")
        az = math.radians(az_deg)
        rad_dir = Vector((math.cos(az), math.sin(az), 0.0)).normalized()
        side_dir = Vector((-math.sin(az), math.cos(az), 0.0)).normalized()
        up_dir = Vector((0.0, 0.0, 1.0))

        top_grid, bot_grid = [], []
        for i in range(n_len + 1):
            s = i / n_len
            belly = math.sin(math.pi * (0.14 + 0.78 * s))
            hw = 0.5 * leaf_w * (0.28 * (1.0 - s) ** 2 + 0.96 * belly)
            z_off = arch * math.sin(math.pi * (s ** 0.72)) - droop * (s ** 1.85)
            ht = 0.017 * (0.45 + 0.55 * math.sin(math.pi * s))
            tr, br = [], []
            for j in range(n_wid + 1):
                wf = (j / n_wid) * 2.0 - 1.0
                base_p = (
                    Vector((0.0, 0.0, 1.41))
                    + rad_dir * (0.04 + s * leaf_len)
                    + side_dir * (wf * hw)
                    + up_dir * z_off
                )
                vt = bm_l.verts.new(base_p + up_dir * ht)
                vb = bm_l.verts.new(base_p - up_dir * ht * 0.7)
                uv = (0.5 + 0.45 * wf, s)
                tr.append((vt, uv))
                br.append((vb, uv))
            top_grid.append(tr)
            bot_grid.append(br)

        for i in range(n_len):
            for j in range(n_wid):
                ft = bm_l.faces.new((top_grid[i][j][0], top_grid[i + 1][j][0], top_grid[i + 1][j + 1][0], top_grid[i][j + 1][0]))
                for loop, uv in zip(ft.loops, [top_grid[i][j][1], top_grid[i + 1][j][1], top_grid[i + 1][j + 1][1], top_grid[i][j + 1][1]]):
                    loop[uv_l].uv = uv
                fb = bm_l.faces.new((bot_grid[i][j][0], bot_grid[i][j + 1][0], bot_grid[i + 1][j + 1][0], bot_grid[i + 1][j][0]))
                for loop, uv in zip(fb.loops, [bot_grid[i][j][1], bot_grid[i][j + 1][1], bot_grid[i + 1][j + 1][1], bot_grid[i + 1][j][1]]):
                    loop[uv_l].uv = uv

        for i in range(n_len):
            f0 = bm_l.faces.new((top_grid[i][0][0], bot_grid[i][0][0], bot_grid[i + 1][0][0], top_grid[i + 1][0][0]))
            for loop, uv in zip(f0.loops, [top_grid[i][0][1], top_grid[i][0][1], top_grid[i + 1][0][1], top_grid[i + 1][0][1]]):
                loop[uv_l].uv = uv
            f1 = bm_l.faces.new((top_grid[i][n_wid][0], top_grid[i + 1][n_wid][0], bot_grid[i + 1][n_wid][0], bot_grid[i][n_wid][0]))
            for loop, uv in zip(f1.loops, [top_grid[i][n_wid][1], top_grid[i + 1][n_wid][1], top_grid[i + 1][n_wid][1], top_grid[i][n_wid][1]]):
                loop[uv_l].uv = uv

        for j in range(n_wid):
            fr = bm_l.faces.new((top_grid[0][j][0], top_grid[0][j + 1][0], bot_grid[0][j + 1][0], bot_grid[0][j][0]))
            for loop, uv in zip(fr.loops, [top_grid[0][j][1], top_grid[0][j + 1][1], bot_grid[0][j + 1][1], top_grid[0][j][1]]):
                loop[uv_l].uv = uv
            fe = bm_l.faces.new((top_grid[n_len][j][0], bot_grid[n_len][j][0], bot_grid[n_len][j + 1][0], top_grid[n_len][j + 1][0]))
            for loop, uv in zip(fe.loops, [top_grid[n_len][j][1], top_grid[n_len][j][1], bot_grid[n_len][j + 1][1], top_grid[n_len][j + 1][1]]):
                loop[uv_l].uv = uv

        merge_bmesh(bm_leaves, bm_l)

    leaves_obj = finalize_bmesh_object("DR_CrownLeaves", bm_leaves, collection, foliage_mat, smooth=True)
    return stem_obj, leaves_obj


# ---------------------------------------------------------------------------
# Preview Studio & Sheet Compositing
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
        bg_node.inputs["Color"].default_value = srgb_to_linear_rgba("#1E221C")
        bg_node.inputs["Strength"].default_value = 0.55

    bm_disc = bmesh.new()
    bmesh.ops.create_cone(bm_disc, cap_ends=True, cap_tris=False, segments=48, radius1=1.25, radius2=1.25, depth=0.02)
    disc_mat = create_solid_material("PreviewFloorMat", "#181B16", roughness=0.88, specular=0.14)
    finalize_bmesh_object("Preview_TurntableDisc", bm_disc, studio_col, disc_mat, smooth=True)
    bpy.data.objects["Preview_TurntableDisc"].location = Vector((0.0, 0.0, -0.011))

    def add_area_light(name, loc, target_loc, energy, size, color_rgb):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color_rgb
        lobj = bpy.data.objects.new(name, ldata)
        studio_col.objects.link(lobj)
        lobj.location = Vector(loc)
        lobj.rotation_euler = (Vector(target_loc) - lobj.location).to_track_quat("-Z", "Y").to_euler()

    target = Vector((0.0, 0.0, 0.80))
    add_area_light("Studio_Key", (2.1, -2.5, 2.3), target, 145.0, 2.5, (1.0, 0.97, 0.92))
    add_area_light("Studio_Fill", (-2.2, -2.0, 1.5), target, 85.0, 2.8, (0.92, 0.96, 1.0))
    add_area_light("Studio_RimBack", (-1.5, 2.4, 2.1), target, 125.0, 2.2, (1.0, 0.96, 0.88))
    add_area_light("Studio_BackFill", (1.8, 2.2, 1.4), target, 80.0, 2.4, (0.94, 0.96, 1.0))

    cam_data = bpy.data.cameras.new("PreviewCamera")
    cam_data.lens = 50.0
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


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    durian_col = bpy.data.collections.new("Durian")
    scene.collection.children.link(durian_col)
    studio_col = bpy.data.collections.new("PreviewStudio")
    scene.collection.children.link(studio_col)

    body_img, spike_img, eye_l_img, eye_r_img, foliage_img = generate_textures()

    body_mat = create_image_material("DR_Body_Mat", body_img, roughness=0.66, specular=0.22, subsurface=0.04)
    spike_mat = create_image_material("DR_Spike_Mat", spike_img, roughness=0.48, specular=0.30)
    eye_l_mat = create_image_material("DR_Eye_L_Mat", eye_l_img, roughness=0.08, specular=0.65, coat_weight=0.65)
    eye_r_mat = create_image_material("DR_Eye_R_Mat", eye_r_img, roughness=0.08, specular=0.65, coat_weight=0.65)
    foliage_mat = create_image_material("DR_Foliage_Mat", foliage_img, roughness=0.54, specular=0.25)
    stem_mat = create_solid_material("DR_Stem_Mat", "#4F3C18", roughness=0.74, specular=0.20)
    brow_mat = create_solid_material("DR_Brow_Mat", "#3B2208", roughness=0.55, specular=0.25)

    body_obj = build_durian_body(durian_col, body_mat)
    eye_l_obj = build_recessed_eye("DR_Eye_L", -1.0, durian_col, eye_l_mat)
    eye_r_obj = build_recessed_eye("DR_Eye_R", +1.0, durian_col, eye_r_mat)
    brow_l_obj, brow_r_obj = build_goofy_eyebrows(durian_col, brow_mat)
    spikes_obj = build_durian_spikes(durian_col, spike_mat)
    stem_obj, leaves_obj = build_crown_stem_and_leaves(durian_col, stem_mat, foliage_mat)

    parts = [body_obj, eye_l_obj, eye_r_obj, brow_l_obj, brow_r_obj, spikes_obj, stem_obj, leaves_obj]

    bpy.context.view_layer.update()
    global_min_z = min(v.co.z for obj in parts for v in obj.data.vertices)
    dz = 0.002 - global_min_z
    for obj in parts:
        for v in obj.data.vertices:
            v.co.z += dz
        obj.data.update()

    bpy.context.view_layer.update()

    eye_front_min_y = min(v.co.y for v in eye_l_obj.data.vertices)
    surrounding_brow_y = eval_unindented_face_y(-EYE_X, EYE_Z)
    bridge_y = eval_unindented_face_y(0.0, EYE_Z)
    eye_inset_mm = (eye_front_min_y - surrounding_brow_y) * 1000.0
    print(
        f"EYE_INSET_VERIFY: eye_front_min_y={eye_front_min_y:.4f}m "
        f"surrounding_profile_y={surrounding_brow_y:.4f}m bridge_y={bridge_y:.4f}m "
        f"EYE_INSET_MARGIN_MM={eye_inset_mm:.1f}mm"
    )
    if eye_inset_mm <= 10.0:
        raise RuntimeError(f"Eyes are not sufficiently recessed inside contour: {eye_inset_mm:.1f}mm")

    total_verts = 0
    total_polys = 0
    total_tris = 0
    min_pt = Vector((1e9, 1e9, 1e9))
    max_pt = Vector((-1e9, -1e9, -1e9))
    for obj in parts:
        mesh = obj.data
        nv = len(mesh.vertices)
        np_c = len(mesh.polygons)
        nt_c = sum(max(1, len(p.vertices) - 2) for p in mesh.polygons)
        total_verts += nv
        total_polys += np_c
        total_tris += nt_c
        print(f"PART_STATS {obj.name}: verts={nv} polys={np_c} tris={nt_c}")
        for v in mesh.vertices:
            min_pt.x = min(min_pt.x, v.co.x)
            min_pt.y = min(min_pt.y, v.co.y)
            min_pt.z = min(min_pt.z, v.co.z)
            max_pt.x = max(max_pt.x, v.co.x)
            max_pt.y = max(max_pt.y, v.co.y)
            max_pt.z = max(max_pt.z, v.co.z)

    print(
        f"DURIAN_STATS: verts={total_verts} polys={total_polys} tris={total_tris} "
        f"width={max_pt.x - min_pt.x:.3f}m depth={max_pt.y - min_pt.y:.3f}m "
        f"min_z={min_pt.z:.4f}m max_z={max_pt.z:.3f}m"
    )
    if not (1000 <= total_polys <= 2000):
        raise RuntimeError(f"Polygon count {total_polys} outside requested 1000-2000 budget!")

    # Save Durian.blend
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"SAVED_BLEND: {BLEND_PATH}")

    # Export Durian.fbx to Unity Assets/Resources/Models/Durian/Durian.fbx
    bpy.ops.object.select_all(action="DESELECT")
    for obj in durian_col.objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.export_scene.fbx(
        filepath=FBX_PATH,
        use_selection=True,
        object_types={"MESH"},
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        bake_anim=False,
        path_mode="COPY",
        embed_textures=False,
    )
    print(f"EXPORTED_FBX: {FBX_PATH}")

    if "--skip-renders" in sys.argv:
        return

    cam_obj = setup_preview_studio(studio_col)
    look_mid = Vector((0.0, 0.0, 0.5 * (min_pt.z + max_pt.z)))
    views = [
        ("front", (0.0, -2.75, 0.85)),
        ("three_quarter", (1.60, -2.25, 1.05)),
        ("side", (2.75, 0.0, 0.85)),
        ("back_three_quarter", (-1.65, 2.20, 1.08)),
    ]
    view_paths = []
    for v_name, c_loc in views:
        out_png = os.path.join(PREVIEW_DIR, f"{v_name}.png")
        aim_camera(cam_obj, c_loc, look_mid)
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        view_paths.append(out_png)
        print(f"RENDERED: {out_png}")

    sheet_path = os.path.join(PREVIEW_DIR, "Durian_PreviewSheet.png")
    stitch_grid_2x2(view_paths, "Durian_PreviewSheet", sheet_path)
    print(f"PREVIEW_SHEET: {sheet_path}")

    eye_focus = Vector((0.0, -0.45, EYE_Z + dz))
    detail_views = [
        ("eye_closeup_three_quarter", (0.62, -1.35, 0.98), Vector((0.05, -0.45, EYE_Z + dz - 0.02))),
        ("eye_closeup_profile", (1.28, -0.52, EYE_Z + dz + 0.02), eye_focus),
    ]
    detail_paths = []
    for d_name, c_loc, t_loc in detail_views:
        out_png = os.path.join(PREVIEW_DIR, f"{d_name}.png")
        aim_camera(cam_obj, c_loc, t_loc)
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        detail_paths.append(out_png)
        print(f"RENDERED: {out_png}")

    detail_strip = os.path.join(PREVIEW_DIR, "Durian_EyeDetail_Strip.png")
    stitch_strip(detail_paths, "Durian_EyeDetail_Strip", detail_strip)
    print(f"EYE_DETAIL_STRIP: {detail_strip}")


if __name__ == "__main__":
    main()
