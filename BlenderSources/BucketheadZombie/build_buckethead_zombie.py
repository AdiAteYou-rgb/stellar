"""
Build the smooth sculpted 3D Buckethead Zombie character matching BucketheadZombie.png:
- Same smooth organic skull, asymmetric recessed eyes, buck tooth, articulated claws,
  and 3-bone cloth-weighted swinging necktie as Normal Zombie.
- Dark brown knitted sweater-coat w/ woven wool normal map, dark leather belt & silver buckle,
  slate trousers, sculpted loafers, and dented metallic steel bucket w/ red paint splat & wire handle.
- 6 NLA tracks: Idle, WalkShuffle, BucketBlock (curled tank-bucket enclosure!), AttackSlashR/L/Both.
Exports:
- Assets/Resources/Models/BucketheadZombie/BucketheadZombie.fbx
- Assets/Resources/Models/BucketheadZombie/Textures/*.png
"""

import math
import os
import shutil
import sys
import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
NZ_LIB_DIR = os.path.join(PROJECT_ROOT, "BlenderSources", "NormalZombie")
if NZ_LIB_DIR not in sys.path:
    sys.path.insert(0, NZ_LIB_DIR)

import zombie_mesh_lib as zml

TEXTURE_DIR = os.path.join(SCRIPT_DIR, "textures")
PREVIEW_DIR = os.path.join(SCRIPT_DIR, "previews")
BLEND_PATH = os.path.join(SCRIPT_DIR, "BucketheadZombie.blend")

UNITY_MODEL_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "BucketheadZombie")
UNITY_TEX_DIR = os.path.join(UNITY_MODEL_DIR, "Textures")

BUCKET_PIVOT = Vector((0.0, -0.025, 1.565))


def ensure_dirs():
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(UNITY_MODEL_DIR, exist_ok=True)
    os.makedirs(UNITY_TEX_DIR, exist_ok=True)


def build_bucket_meshes(col, mats):
    """Build smooth dented steel bucket w/ rolled lower rim, crimson paint splat, and diagonal wire handle."""
    steel_mat = mats["bucket"]
    splat_mat = mats["tie"]
    handle_mat = mats["metal"]

    n_seg = 32
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Profile starting cleanly at z=0.0 relative to BUCKET_PIVOT (inner/rolled lip -> outer wall -> crown dome)
    wall_profile = [
        # (local_z, r, has_dent)
        (0.030, 0.308, False),  # Inner tuck inside rolled bottom lip
        (0.008, 0.324, False),
        (0.000, 0.342, False),  # Ground contact base of rolled rim!
        (0.020, 0.354, False),  # Rolled lower rim outer swell
        (0.046, 0.342, False),
        (0.056, 0.322, True),   # Lower wall waist
        (0.145, 0.312, True),
        (0.240, 0.302, True),   # Stamping ridge 1
        (0.252, 0.308, False),
        (0.264, 0.300, True),
        (0.365, 0.289, True),
        (0.398, 0.283, False),  # Top rim bevel
        (0.415, 0.258, False),  # Domed steel tank lid transition
        (0.425, 0.140, False),
    ]

    dent_centers = [
        (math.radians(-38.0), 0.17, 0.015),
        (math.radians(48.0), 0.29, 0.013),
        (math.radians(150.0), 0.22, 0.016),
    ]

    rings = []
    for i, (lz, rad, allow_dent) in enumerate(wall_profile):
        v_coord = i / (len(wall_profile) - 1)
        ring = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            r_eff = rad
            if allow_dent:
                for da, dz, depth in dent_centers:
                    ang_diff = math.atan2(math.sin(ang - da), math.cos(ang - da))
                    r_eff -= depth * math.exp(-((ang_diff / 0.34) ** 2) - ((lz - dz) / 0.065) ** 2)
            p = BUCKET_PIVOT + Vector((math.cos(ang) * r_eff, math.sin(ang) * r_eff, lz))
            ring.append((bm.verts.new(p), j / n_seg, v_coord))
        rings.append(ring)

    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for j in range(n_seg):
            nj = (j + 1) % n_seg
            f = bm.faces.new((ra[j][0], ra[nj][0], rb[nj][0], rb[j][0]))
            u1_fix = 1.0 if nj == 0 else ra[nj][1]
            for lp, uv_c in zip(f.loops, [(ra[j][1], ra[j][2]), (u1_fix, ra[j][2]), (u1_fix, rb[j][2]), (ra[j][1], rb[j][2])]):
                lp[uv].uv = uv_c

    # Close bottom hollow base & top steel lid dome
    c_bot = bm.verts.new(BUCKET_PIVOT + Vector((0.0, 0.0, 0.030)))
    c_top = bm.verts.new(BUCKET_PIVOT + Vector((0.0, 0.0, 0.428)))
    for j in range(n_seg):
        nj = (j + 1) % n_seg
        f_bot = bm.faces.new((c_bot, rings[0][nj][0], rings[0][j][0]))
        f_top = bm.faces.new((c_top, rings[-1][j][0], rings[-1][nj][0]))
        for lp in list(f_bot.loops) + list(f_top.loops):
            lp[uv].uv = (0.5, 0.5)

    bucket_obj = zml.finalize_bmesh_object("BH_Bucket", bm, col, steel_mat)

    # Iconic Crimson Paint Splat hugging front wall (BucketheadZombie.png!)
    bm_splat = bmesh.new()
    bmesh.ops.create_uvsphere(bm_splat, u_segments=14, v_segments=10, radius=1.0)
    uv_sp = bm_splat.loops.layers.uv.new("UVMap")
    for v in bm_splat.verts:
        # Flatten into thick paint blob & wrap onto front cylinder wall
        ang = -0.5 * math.pi + v.co.x * 0.25 + v.co.z * 0.08
        lz = 0.235 + v.co.z * 0.072 + 0.015 * math.sin(v.co.x * 3.0)
        taper_r = 0.304 - (lz - 0.14) * 0.10
        thick = 0.011 * max(0.0, -v.co.y)
        r_s = taper_r + thick
        v.co = BUCKET_PIVOT + Vector((math.cos(ang) * r_s, math.sin(ang) * r_s, lz))
    for f in bm_splat.faces:
        for lp in f.loops:
            lp[uv_sp].uv = (0.5, 0.5)
    splat_obj = zml.finalize_bmesh_object("BH_Bucket_Splat", bm_splat, col, splat_mat)

    # Diagonal metallic wire bail handle draped over front rim (matches BucketheadZombie.png)
    handle_pts = []
    n_h = 16
    for i in range(n_h):
        t = (i / (n_h - 1)) * 2.0 - 1.0  # -1 (Right hinge) .. +1 (Left hinge)
        ang = t * (0.48 * math.pi)
        x = math.sin(ang) * 0.365
        y = -math.cos(ang) * 0.375
        z = BUCKET_PIVOT.z + 0.068 - 0.095 * math.cos(ang) * (1.0 - 0.25 * t)
        handle_pts.append(Vector((x, y, z)))
    bm_handle = zml.build_tube_along_points(handle_pts, [0.013] * len(handle_pts), n_seg=8, cap_ends=True)
    handle_obj = zml.finalize_bmesh_object("BH_Bucket_Handle", bm_handle, col, handle_mat)

    return [bucket_obj, splat_obj, handle_obj]


def set_bucket_armature_pose(arm_obj, world_pos: Vector, world_rot: Quaternion, local_scale: Vector):
    """Exact Bone_Bucket solver relative to posed Bone_Head so tank dome lands cleanly upright at world_pos."""
    bpy.context.view_layer.update()
    pb_head = arm_obj.pose.bones["Bone_Head"]
    pb_bk = arm_obj.pose.bones["Bone_Bucket"]
    b_head = arm_obj.data.bones["Bone_Head"]
    b_bk = arm_obj.data.bones["Bone_Bucket"]

    # Include b_bk.matrix_local rotation so world_rot=(Identity) keeps the bucket Z-up in world space!
    # Note: in bone-local space +Y is vertical world Z axis, X is width, Z is front/back.
    bone_rest_rot = b_bk.matrix_local.to_3x3().to_4x4()
    target_mat = (
        Matrix.Translation(world_pos)
        @ world_rot.to_matrix().to_4x4()
        @ bone_rest_rot
        @ Matrix.Diagonal((local_scale.x, local_scale.z, local_scale.y, 1.0))
    )
    rest_rel = b_head.matrix_local.inverted() @ b_bk.matrix_local
    m_basis = (pb_head.matrix @ rest_rel).inverted() @ target_mat
    loc, rot_q, scl = m_basis.decompose()
    pb_bk.rotation_mode = "XYZ"
    pb_bk.location = loc
    pb_bk.rotation_euler = rot_q.to_euler("XYZ")
    pb_bk.scale = scl


def author_buckethead_animations(arm_obj, bucket_objs):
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

    t_idle, t_walk, t_sr, t_sl, t_sb = zml.author_common_idle_walk_slashes(arm_obj, set_world_rot, set_world_loc_delta)

    # Give resting Buckethead poses the iconic slight rakish bucket tilt (matches BucketheadZombie.png)
    rest_bucket_tilt = Quaternion(Euler((math.radians(6.5), math.radians(-5.0), math.radians(4.0)), "XYZ"))
    for act in (
        t_idle.strips[0].action,
        t_walk.strips[0].action,
        t_sr.strips[0].action,
        t_sl.strips[0].action,
        t_sb.strips[0].action,
    ):
        arm_obj.animation_data.action = act
        # Apply slight tilt onto existing Bone_Bucket keyframes
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    frames = sorted({int(kp.co[0]) for fc in bag.fcurves for kp in fc.keyframe_points})
                    for fr in frames:
                        scene.frame_set(fr)
                        bpy.context.view_layer.update()
                        pb_bk = arm_obj.pose.bones["Bone_Bucket"]
                        pb_bk.rotation_mode = "XYZ"
                        pb_bk.rotation_euler = zml.world_rot_to_bone_local_euler(arm_obj, "Bone_Bucket", rest_bucket_tilt)
                        pb_bk.keyframe_insert(data_path="rotation_euler", frame=fr)
        zml.smooth_action_fcurves(act)

    # BucketBlock (frames 1..25 loop): Buckethead curls tight down inside giant tank-scale Bucket dome!
    blk_act = bpy.data.actions.new("BucketBlock")
    arm_obj.animation_data.action = blk_act

    for idx, f in enumerate([1, 7, 13, 19, 25]):
        rumble = math.sin(2.0 * math.pi * (idx / 4.0))
        zml.reset_pose_bones(arm_obj)
        # Curl zombie tightly down in center & completely enclosed inside tank dome
        set_world_loc_delta("Bone_Hips", Vector((0.0, 0.08, -0.39 - 0.008 * abs(rumble))))
        set_world_rot("Bone_Hips", Vector((1.0, 0.0, 0.0)), 14.0)
        set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), 34.0)
        set_world_rot("Bone_Head", Vector((1.0, 0.0, 0.0)), 22.0)
        set_world_rot("Bone_Leg_L", Vector((1.0, 0.0, 0.0)), -76.0)
        set_world_rot("Bone_Leg_R", Vector((1.0, 0.0, 0.0)), -76.0)
        set_world_rot("Bone_UpperArm_L", Vector((0.0, 0.0, 1.0)), -45.0)
        set_world_rot("Bone_UpperArm_R", Vector((0.0, 0.0, 1.0)), 45.0)
        set_world_rot("Bone_Forearm_L", Vector((0.0, 0.0, 1.0)), -58.0)
        set_world_rot("Bone_Forearm_R", Vector((0.0, 0.0, 1.0)), 58.0)
        zml.apply_tie_pose(set_world_rot, pitch_deg=14.0, left_swing_deg=10.0, lag_phase=0.5, swing_amp=2.0)

        # Giant upright Tank-Bucket shifted slightly forward (-0.12) & scaled 2.95x to cover him 100%!
        tank_rot = Quaternion(Euler((math.radians(rumble * 1.1), math.radians(rumble * 0.9), 0.0), "XYZ"))
        set_bucket_armature_pose(
            arm_obj,
            world_pos=Vector((0.0, -0.14, 0.015)),
            world_rot=tank_rot,
            local_scale=Vector((2.98, 2.98, 2.80)),
        )
        zml.key_all_bones(arm_obj, f)

    zml.smooth_action_fcurves(blk_act)
    t_blk = arm_obj.animation_data.nla_tracks.new()
    t_blk.name = "BucketBlock"
    t_blk.strips.new("BucketBlock", 1, blk_act).name = "BucketBlock"

    arm_obj.animation_data.action = None
    zml.reset_pose_bones(arm_obj)
    return t_idle, t_walk, t_blk, t_sr, t_sl, t_sb


def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    bh_col = bpy.data.collections.new("BucketheadZombie")
    studio_col = bpy.data.collections.new("PreviewStudio")
    scene.collection.children.link(bh_col)
    scene.collection.children.link(studio_col)

    common_tex = zml.generate_common_zombie_textures(TEXTURE_DIR, "BucketheadZombie")
    knit_tex = zml.generate_knit_sweater_textures(
        TEXTURE_DIR,
        "BucketheadZombie",
        [
            (0.00, "#261B15"),
            (0.42, "#3F2E25"),
            (0.78, "#523D32"),
            (1.00, "#664D40"),
        ],
    )
    for fname in (common_tex["skin_file"], common_tex["eye_file"], knit_tex["suit_file"], knit_tex["suit_normal_file"]):
        shutil.copy2(os.path.join(TEXTURE_DIR, fname), os.path.join(UNITY_TEX_DIR, fname))

    mats = {
        "skin": zml.create_image_material("BH_Skin_Mat", common_tex["skin"], roughness=0.58, specular=0.28),
        "suit": zml.create_image_material(
            "BH_Suit_Mat",
            knit_tex["suit"],
            roughness=0.86,
            specular=0.14,
            normal_img=knit_tex["suit_normal"],
            normal_strength=0.95,
            sheen_weight=0.45,
            repeat_wrap=True,
        ),
        "eye": zml.create_image_material("BH_Eye_Mat", common_tex["eye"], roughness=0.14, specular=0.75, coat_weight=0.6),
        "pants": zml.create_solid_material("BH_Pants_Mat", "#2C3946", roughness=0.78, specular=0.15),
        "shoe": zml.create_solid_material("BH_Shoe_Mat", "#3E271E", roughness=0.52, specular=0.30),
        "belt": zml.create_solid_material("BH_Belt_Mat", "#241914", roughness=0.48, specular=0.35),
        "tie": zml.create_solid_material("BH_Tie_Mat", "#D92424", roughness=0.45, specular=0.35),
        "collar": zml.create_solid_material("BH_Collar_Mat", "#EDF2F7", roughness=0.68, specular=0.20),
        "dark": zml.create_solid_material("BH_Dark_Mat", "#181C18", roughness=0.55, specular=0.20),
        "tooth": zml.create_solid_material("BH_Tooth_Mat", "#F2F0DB", roughness=0.35, specular=0.45),
        "bucket": zml.create_solid_material("BH_Bucket_Mat", "#A6B3C2", roughness=0.34, specular=0.65, metallic=0.82),
        "metal": zml.create_solid_material("BH_Metal_Mat", "#C5D0DB", roughness=0.28, specular=0.75, metallic=0.90),
    }

    head_objs = zml.build_sculpted_head(bh_col, mats, "BH", has_hair=False, hat_brow_clip=0.06)
    torso_obj, collar_obj, tie_obj, belt_objs, legs_objs, arm_objs = zml.build_sculpted_sweater_and_limbs(bh_col, mats, "BH", add_belt=True)
    bucket_objs = build_bucket_meshes(bh_col, mats)

    arm_obj = zml.build_zombie_rig(
        bh_col,
        "BucketheadZombie_Rig",
        head_objs,
        torso_obj,
        collar_obj,
        tie_obj,
        belt_objs,
        legs_objs,
        arm_objs,
        bucket_objs=bucket_objs,
        bucket_pivot=BUCKET_PIVOT,
    )

    tracks = author_buckethead_animations(arm_obj, bucket_objs)
    t_idle, t_walk, t_blk, t_sr, t_sl, t_sb = tracks

    for t in (t_walk, t_blk, t_sr, t_sl, t_sb):
        t.mute = True
    t_idle.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    bv, bp, bt, bmin, bmax = zml.collection_mesh_stats(bh_col)
    print(f"BUCKETHEAD_STATS: verts={bv} polys={bp} tris={bt} width={bmax.x-bmin.x:.3f}m depth={bmax.y-bmin.y:.3f}m min_z={bmin.z:.4f}m max_z={bmax.z:.3f}m")

    # Verify BucketBlock tank containment bounds directly in Blender
    t_idle.mute = True
    t_blk.mute = False
    scene.frame_set(13)
    bpy.context.view_layer.update()
    bk_pts = [bucket_objs[0].matrix_world @ v.co for v in bucket_objs[0].data.vertices]
    bk_min_z = min(p.z for p in bk_pts)
    bk_max_z = max(p.z for p in bk_pts)
    bk_rad = max(math.hypot(p.x, p.y) for p in bk_pts)
    print(f"BUCKET_TANK_BOUNDS: min_z={bk_min_z:.4f}m max_z={bk_max_z:.3f}m radius={bk_rad:.3f}m")

    t_blk.mute = True
    t_idle.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    cam_obj, _ = zml.setup_preview_studio(studio_col)
    look_tgt = Vector((0.0, -0.05, 1.00))
    zml.aim_camera(cam_obj, (1.85, -2.65, 1.38), look_tgt)

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"SAVED_BLEND: {BLEND_PATH}")

    # Export FBX with ALL 6 NLA tracks enabled
    arm_obj.animation_data.action = None
    for t in tracks:
        t.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    zml.export_rigged_fbx(bh_col, arm_obj, os.path.join(UNITY_MODEL_DIR, "BucketheadZombie.fbx"))

    if "--skip-renders" in sys.argv:
        return

    # 1. 4-Angle Turnaround Preview Sheet
    for t in (t_walk, t_blk, t_sr, t_sl, t_sb):
        t.mute = True
    t_idle.mute = False
    views = [
        ("front", (0.0, -2.90, 1.12), False, 1),
        ("three_quarter", (1.68, -2.40, 1.38), True, 8),
        ("side", (2.90, -0.10, 1.08), False, 1),
        ("back_three_quarter", (-1.80, 2.40, 1.38), False, 1),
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
    zml.stitch_grid_2x2(v_paths, "Buckethead_PreviewSheet", os.path.join(PREVIEW_DIR, "Buckethead_PreviewSheet.png"))

    # 2. Tank Block Comparison Strip (Standing -> Walk w/ Tie Swing -> Curled Giant Tank Bucket Block)
    t_walk.mute = True
    zml.aim_camera(cam_obj, (1.85, -2.65, 1.25), Vector((0.0, -0.02, 0.78)))
    blk_paths = []
    for label, track, fnum in [("idle", t_idle, 1), ("walk_tie", t_walk, 8), ("tank_block", t_blk, 13)]:
        track.mute = False
        scene.frame_set(fnum)
        bpy.context.view_layer.update()
        out = os.path.join(PREVIEW_DIR, f"state_{label}.png")
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        track.mute = True
        blk_paths.append(out)
    zml.stitch_strip(blk_paths, "Buckethead_BlockTank_Strip", os.path.join(PREVIEW_DIR, "Buckethead_BlockTank_Strip.png"))
    print("BUCKETHEAD_ALL_RENDERS_OK")


if __name__ == "__main__":
    main()
