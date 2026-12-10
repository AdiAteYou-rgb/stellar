"""
Generate seamless 1024x1024 stylized 3D Arena Environment textures (BaseColor + Normal)
using tileable periodic multi-octave gradient noise, periodic Voronoi flagstones, and
staggered beveled ashlar masonry (zero diagonal striping, zero tile seams).

Outputs to:
  Assets/Resources/Models/ArenaEnvironment/Textures/*.png
  BlenderSources/ArenaEnvironment/Arena3D_Textures_Preview.png
"""

import math
import os
import sys
import bpy
import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
NZ_LIB_DIR = os.path.join(PROJECT_ROOT, "BlenderSources", "NormalZombie")
if NZ_LIB_DIR not in sys.path:
    sys.path.insert(0, NZ_LIB_DIR)

import zombie_mesh_lib as zml

UNITY_TEX_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "ArenaEnvironment", "Textures")


def periodic_grid(size: int):
    """Return periodic UV coordinate grids with endpoint=False for zero-seam tiling."""
    coord = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    uu, vv = np.meshgrid(coord, 1.0 - coord)
    return uu, vv


def periodic_value_noise(uu: np.ndarray, vv: np.ndarray, period: int, rng) -> np.ndarray:
    """Smooth strictly-periodic 2D bicubic/quintic value noise at integer cell frequency `period`."""
    lat = rng.uniform(-1.0, 1.0, size=(period, period)).astype(np.float32)
    gx = (uu * period) % period
    gy = (vv * period) % period
    ix0 = np.floor(gx).astype(np.int32) % period
    iy0 = np.floor(gy).astype(np.int32) % period
    ix1 = (ix0 + 1) % period
    iy1 = (iy0 + 1) % period
    fx = gx - np.floor(gx)
    fy = gy - np.floor(gy)
    # C2 quintic interpolation for silky-smooth organic gradients
    ux = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    uy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    v00 = lat[iy0, ix0]
    v10 = lat[iy0, ix1]
    v01 = lat[iy1, ix0]
    v11 = lat[iy1, ix1]
    return (v00 * (1.0 - ux) + v10 * ux) * (1.0 - uy) + (v01 * (1.0 - ux) + v11 * ux) * uy


def periodic_fbm(uu: np.ndarray, vv: np.ndarray, octaves, seed: int = 0) -> np.ndarray:
    """Isotropic periodic fractional Brownian noise (zero diagonal artifacts!)."""
    rng = np.random.default_rng(seed)
    acc = np.zeros_like(uu, dtype=np.float32)
    w_sum = 0.0
    for period, amp in octaves:
        acc += periodic_value_noise(uu, vv, int(period), rng) * float(amp)
        w_sum += float(amp)
    return acc / max(w_sum, 1e-5)


def periodic_voronoi(uu: np.ndarray, vv: np.ndarray, cells_x: int, cells_y: int, jitter: float, seed: int):
    """
    Exact periodic 2D Voronoi distances (F1, F2 - F1 edge distance, cell_id_hash)
    for natural organic stepping stones / stylized mossy paving.
    """
    rng = np.random.default_rng(seed)
    pts_x = (np.arange(cells_x)[None, :] + 0.5 + rng.uniform(-jitter, jitter, (cells_y, cells_x))).astype(np.float32)
    pts_y = (np.arange(cells_y)[:, None] + 0.5 + rng.uniform(-jitter, jitter, (cells_y, cells_x))).astype(np.float32)
    cell_val = rng.uniform(0.0, 1.0, (cells_y, cells_x)).astype(np.float32)

    gx = (uu * cells_x) % cells_x
    gy = (vv * cells_y) % cells_y
    ix = np.floor(gx).astype(np.int32)
    iy = np.floor(gy).astype(np.int32)

    d1 = np.full_like(uu, 1e6, dtype=np.float32)
    d2 = np.full_like(uu, 1e6, dtype=np.float32)
    cid = np.zeros_like(uu, dtype=np.float32)

    aspect = float(cells_y) / float(cells_x)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            nx = (ix + dx) % cells_x
            ny = (iy + dy) % cells_y
            px = pts_x[ny, nx] + (ix + dx - nx)  # unwrap relative to ix, iy
            py = pts_y[ny, nx] + (iy + dy - ny)
            dist = np.hypot((px - gx) * aspect, py - gy)
            better1 = dist < d1
            d2 = np.where(better1, d1, np.minimum(d2, dist))
            d1 = np.where(better1, dist, d1)
            cid = np.where(better1, cell_val[ny, nx], cid)

    edge_dist = d2 - d1
    return d1, edge_dist, cid


def normal_from_periodic_height(height: np.ndarray, strength: float) -> np.ndarray:
    """Compute seamless tangent-space normal map RGBA (+X right, +Y up in OpenGL/Unity)."""
    dh_du = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    dh_dv = (np.roll(height, 1, axis=0) - np.roll(height, -1, axis=0)) * 0.5
    nx = -dh_du * strength
    ny = -dh_dv * strength
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    h, w = height.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., 0] = 0.5 + 0.5 * (nx * inv_len)
    rgba[..., 1] = 0.5 + 0.5 * (ny * inv_len)
    rgba[..., 2] = 0.5 + 0.5 * (nz * inv_len)
    return np.clip(rgba, 0.0, 1.0)


def stone_masonry_fields(
    uu: np.ndarray,
    vv: np.ndarray,
    n_rows: int,
    n_cols: int,
    seam_w: float,
    bevel_w: float,
    seed: int,
):
    """Build seamless staggered ashlar stone block masks, stone IDs, and beveled stone height."""
    warp_u = periodic_fbm(uu, vv, [(6, 1.0), (14, 0.45)], seed + 11) * 0.015
    warp_v = periodic_fbm(uu, vv, [(6, 1.0), (14, 0.45)], seed + 23) * 0.018

    uu_w = (uu + warp_u) % 1.0
    vv_w = (vv + warp_v) % 1.0

    row_f = (vv_w * n_rows) % n_rows
    row_idx = np.floor(row_f).astype(np.int32) % n_rows
    ly = row_f - np.floor(row_f)

    stagger = np.where((row_idx % 2) == 1, 0.5, 0.0).astype(np.float32)
    u_stagger = (uu_w * n_cols + stagger) % n_cols
    col_idx = np.floor(u_stagger).astype(np.int32) % n_cols
    lx = u_stagger - np.floor(u_stagger)

    dx = np.minimum(lx, 1.0 - lx) * (n_rows / max(1.0, float(n_cols)))
    dy = np.minimum(ly, 1.0 - ly)

    edge_dist = np.minimum(dx, dy)
    corner_r = np.hypot(np.maximum(0.0, bevel_w - dx), np.maximum(0.0, bevel_w - dy))
    mortar_mask = np.clip((seam_w - edge_dist) / (seam_w * 0.42), 0.0, 1.0)
    stone_face = np.clip((edge_dist - seam_w * 0.72) / max(bevel_w, 1e-4), 0.0, 1.0)
    stone_face = stone_face * np.clip(1.0 - (corner_r / max(bevel_w * 1.4, 1e-4)) ** 2 * 0.22, 0.75, 1.0)
    stone_face = stone_face * stone_face * (3.0 - 2.0 * stone_face)

    rng = np.random.default_rng(seed)
    lut = rng.uniform(0.0, 1.0, size=(n_rows, n_cols)).astype(np.float32)
    block_rand = lut[row_idx, col_idx]
    block_tint = np.roll(lut, 1, axis=1)[row_idx, col_idx]
    return stone_face, mortar_mask, block_rand, block_tint


def generate_arena_floor(size: int = 1024):
    """
    Lush stylized garden lawn courtyard + organic stepping flagstones (bright tint-friendly palette).
    """
    uu, vv = periodic_grid(size)

    macro = periodic_fbm(uu, vv, [(3, 1.0), (6, 0.65), (12, 0.35)], seed=101)
    med = periodic_fbm(uu, vv, [(18, 1.0), (34, 0.65), (60, 0.35)], seed=202)
    fine = periodic_fbm(uu, vv, [(90, 1.0), (160, 0.60)], seed=303)

    # Organic domain-warped grass turf texture
    wu = (uu + 0.018 * macro + 0.006 * med) % 1.0
    wv = (vv + 0.018 * med - 0.006 * macro) % 1.0
    tufts = periodic_fbm(wu, wv, [(28, 1.0), (64, 0.75), (128, 0.45)], seed=355)

    # Organic polygonal Voronoi courtyard flagstones dotted evenly across all quadrants (~25% coverage)
    d1, edge_d, cid = periodic_voronoi(wu, wv, cells_x=5, cells_y=5, jitter=0.38, seed=405)
    has_stone = cid > 0.66
    stone_shape = np.clip((edge_d - 0.105) / 0.045, 0.0, 1.0) * has_stone.astype(np.float32)
    stone_bevel = np.clip((edge_d - 0.105) / 0.15, 0.0, 1.0) * stone_shape
    stone_rim = np.clip((0.12 - np.abs(edge_d - 0.105)) / 0.12, 0.0, 1.0) * has_stone.astype(np.float32)

    # Bright vivid garden lawn base so biome color multipliers stay vibrant
    grass_t = np.clip(0.54 + 0.48 * tufts + 0.36 * macro + 0.18 * fine, 0.0, 1.0)
    grass_rgb = zml.build_palette_ramp(
        grass_t,
        [
            (0.00, "#4E7F3B"),
            (0.32, "#6FA850"),
            (0.68, "#8BC263"),
            (1.00, "#B0DE84"),
        ],
    )

    # Light weathered stepping stone surface
    stone_t = np.clip(0.48 + 0.34 * cid + 0.36 * med + 0.18 * fine, 0.0, 1.0)
    stone_rgb = zml.build_palette_ramp(
        stone_t,
        [
            (0.00, "#7E8782"),
            (0.45, "#A4ADA5"),
            (0.82, "#C6CEC4"),
            (1.00, "#DFE5DA"),
        ],
    )

    soil_moss = np.array(zml.srgb_hex("#456934"), dtype=np.float32)

    floor_rgb = grass_rgb * (1.0 - stone_shape[..., None]) + stone_rgb * stone_shape[..., None]
    floor_rgb = floor_rgb * (1.0 - 0.30 * stone_rim[..., None]) + soil_moss * (0.30 * stone_rim[..., None])

    # Tiny natural clover highlights
    clover = np.clip((tufts - 0.48) / 0.25, 0.0, 1.0) * (1.0 - stone_shape)
    floor_rgb = floor_rgb * (1.0 - 0.22 * clover[..., None]) + np.array([0.82, 0.94, 0.58], dtype=np.float32) * (0.22 * clover[..., None])

    floor_rgba = np.ones((size, size, 4), dtype=np.float32)
    floor_rgba[..., :3] = np.clip(floor_rgb, 0.0, 1.0)

    height = (
        0.24 * tufts * (1.0 - stone_shape)
        + (0.48 + 0.22 * stone_bevel + 0.14 * med + 0.06 * fine) * stone_shape
        - 0.12 * stone_rim
    )
    norm_rgba = normal_from_periodic_height(height, strength=4.0)

    base_path = os.path.join(UNITY_TEX_DIR, "Arena_Floor_BaseColor.png")
    norm_path = os.path.join(UNITY_TEX_DIR, "Arena_Floor_Normal.png")
    zml.save_rgba_png("Arena_Floor_BaseColor", floor_rgba, base_path, non_color=False)
    zml.save_rgba_png("Arena_Floor_Normal", norm_rgba, norm_path, non_color=True)
    return base_path, norm_path


def generate_arena_wall(size: int = 1024):
    """Staggered carved ashlar garden fortress masonry with bevels, cracks, & seam moss."""
    uu, vv = periodic_grid(size)

    macro = periodic_fbm(uu, vv, [(3, 1.0), (7, 0.6), (14, 0.35)], seed=505)
    med = periodic_fbm(uu, vv, [(20, 1.0), (42, 0.6), (76, 0.3)], seed=606)
    fine = periodic_fbm(uu, vv, [(96, 1.0), (170, 0.5)], seed=707)

    stone_face, mortar_mask, block_rand, block_tint = stone_masonry_fields(
        uu, vv, n_rows=5, n_cols=3, seam_w=0.026, bevel_w=0.044, seed=808
    )

    # Subtle broken hairline stone fractures (only where secondary mask passes so no closed loops form)
    cr_field = periodic_fbm(uu, vv, [(10, 1.0), (24, 0.6), (52, 0.3)], seed=888)
    cr_mask = np.clip((med + 0.10) * 3.0, 0.0, 1.0)
    cracks = np.clip((0.022 - np.abs(cr_field)) / 0.022, 0.0, 1.0) * cr_mask * (stone_face > 0.25).astype(np.float32)

    stone_t = np.clip(
        0.50 + 0.24 * (block_rand - 0.5) + 0.16 * (block_tint - 0.5) + 0.26 * med + 0.14 * fine - 0.22 * cracks,
        0.0,
        1.0,
    )
    stone_rgb = zml.build_palette_ramp(
        stone_t,
        [
            (0.00, "#4F5763"),
            (0.32, "#737D8A"),
            (0.68, "#939DA9"),
            (1.00, "#BAC3CE"),
        ],
    )

    mortar_rgb = np.array(zml.srgb_hex("#2D323A"), dtype=np.float32)
    moss_cluster = np.clip((macro * 0.9 + med * 0.5 + 0.32) * (0.18 + 0.82 * mortar_mask), 0.0, 1.0)
    moss_mask = np.clip((moss_cluster - 0.35) / 0.35, 0.0, 1.0)
    moss_rgb = zml.build_palette_ramp(
        np.clip(0.5 + 0.7 * fine, 0.0, 1.0),
        [(0.0, "#3D5C32"), (0.5, "#5A8446"), (1.0, "#7AA85E")],
    )

    wall_rgb = stone_rgb * (1.0 - mortar_mask[..., None]) + mortar_rgb * mortar_mask[..., None]
    bevel_hl = np.clip((stone_face - 0.15) * (1.0 - stone_face) * 4.0, 0.0, 1.0)
    wall_rgb = wall_rgb * (1.0 + 0.10 * bevel_hl[..., None]) * (1.0 - 0.30 * cracks[..., None])
    wall_rgb = wall_rgb * (1.0 - 0.85 * moss_mask[..., None]) + moss_rgb * (0.85 * moss_mask[..., None])

    wall_rgba = np.ones((size, size, 4), dtype=np.float32)
    wall_rgba[..., :3] = np.clip(wall_rgb, 0.0, 1.0)

    height = 0.72 * stone_face * (1.0 - mortar_mask) + 0.18 * med * stone_face + 0.08 * fine - 0.24 * cracks
    norm_rgba = normal_from_periodic_height(height, strength=6.2)

    base_path = os.path.join(UNITY_TEX_DIR, "Arena_Wall_BaseColor.png")
    norm_path = os.path.join(UNITY_TEX_DIR, "Arena_Wall_Normal.png")
    zml.save_rgba_png("Arena_Wall_BaseColor", wall_rgba, base_path, non_color=False)
    zml.save_rgba_png("Arena_Wall_Normal", norm_rgba, norm_path, non_color=True)
    return base_path, norm_path


def generate_arena_stone_block(size: int = 1024):
    """Carved stone cover block texture (bright tintable base for procedural cover blocks)."""
    uu, vv = periodic_grid(size)

    med = periodic_fbm(uu, vv, [(16, 1.0), (36, 0.6), (72, 0.3)], seed=1010)
    fine = periodic_fbm(uu, vv, [(96, 1.0), (168, 0.5)], seed=1111)

    stone_face, mortar_mask, block_rand, _ = stone_masonry_fields(
        uu, vv, n_rows=2, n_cols=2, seam_w=0.032, bevel_w=0.055, seed=1212
    )
    frame_inset = np.minimum(np.minimum(uu, 1.0 - uu), np.minimum(vv, 1.0 - vv))
    trim_groove = np.clip(1.0 - np.abs(frame_inset - 0.075) / 0.020, 0.0, 1.0)

    t_val = np.clip(0.56 + 0.18 * (block_rand - 0.5) + 0.26 * med + 0.14 * fine - 0.18 * trim_groove, 0.0, 1.0)
    rgb = zml.build_palette_ramp(
        t_val,
        [
            (0.00, "#7E8790"),
            (0.45, "#A9B2BA"),
            (0.85, "#CDD4D8"),
            (1.00, "#E6EBEF"),
        ],
    )
    rgb = rgb * (1.0 - 0.45 * mortar_mask[..., None]) + np.array([0.34, 0.38, 0.41], dtype=np.float32) * (0.45 * mortar_mask[..., None])
    rgb = rgb * (1.0 - 0.22 * trim_groove[..., None])

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)

    height = 0.65 * stone_face * (1.0 - mortar_mask) + 0.16 * med + 0.06 * fine - 0.26 * trim_groove
    norm_rgba = normal_from_periodic_height(height, strength=5.4)

    base_path = os.path.join(UNITY_TEX_DIR, "Arena_StoneBlock_BaseColor.png")
    norm_path = os.path.join(UNITY_TEX_DIR, "Arena_StoneBlock_Normal.png")
    zml.save_rgba_png("Arena_StoneBlock_BaseColor", rgba, base_path, non_color=False)
    zml.save_rgba_png("Arena_StoneBlock_Normal", norm_rgba, norm_path, non_color=True)
    return base_path, norm_path


def main():
    os.makedirs(UNITY_TEX_DIR, exist_ok=True)
    os.makedirs(SCRIPT_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    fl_b, _ = generate_arena_floor(1024)
    wl_b, _ = generate_arena_wall(1024)
    sb_b, _ = generate_arena_stone_block(1024)

    preview_path = os.path.join(SCRIPT_DIR, "Arena3D_Textures_Preview.png")
    zml.stitch_strip([fl_b, wl_b, sb_b], "Arena3D_Textures_Preview", preview_path)

    print(f"ARENA_3D_TEX_GENERATED_OK: floor={fl_b}, wall={wl_b}, block={sb_b}, preview={preview_path}")


if __name__ == "__main__":
    main()
