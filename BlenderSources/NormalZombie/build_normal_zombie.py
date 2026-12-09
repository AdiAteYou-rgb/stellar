"""
Build the smooth sculpted 3D Normal Zombie character with knitted purple wool sweater,
3-bone swinging necktie, 6 NLA animations, upgraded smooth POV clawed arm, and wind slipstream.
Exports:
- Assets/Resources/Models/NormalZombie/NormalZombie.fbx
- Assets/Resources/Models/NormalZombie/ZombieArm_Pov.fbx
- Assets/Resources/Models/NormalZombie/ZombieWindTrail.fbx
- Assets/Resources/Models/NormalZombie/Textures/*.png (including NormalZombie_Suit_Normal.png)
"""

import math
import os
import shutil
import sys
import bmesh
import bpy
from mathutils import Euler, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import zombie_mesh_lib as zml

PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
TEXTURE_DIR = os.path.join(SCRIPT_DIR, "textures")
PREVIEW_DIR = os.path.join(SCRIPT_DIR, "previews")
BLEND_PATH = os.path.join(SCRIPT_DIR, "NormalZombie.blend")

UNITY_MODEL_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "NormalZombie")
UNITY_TEX_DIR = os.path.join(UNITY_MODEL_DIR, "Textures")


def ensure_dirs():
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(UNITY_MODEL_DIR, exist_ok=True)
    os.makedirs(UNITY_TEX_DIR, exist_ok=True)


def build_wind_trail(col, mats):
    """Build sleek spiraling wind ribbons + wispy slipstream swooshes trailing toward +Y behind fly lunge."""
    ribbon_mat = mats["wind_ribbon"]
    cone_mat = mats["wind_cone"]

    bm_rib = bmesh.new()
    for k in range(4):
        phase0 = k * (math.pi * 0.5)
        pts = []
        rads = []
        n_s = 20
        for i in range(n_s):
            t = i / (n_s - 1)
            y = -0.30 + t * 2.35
            ang = phase0 + t * 2.8 * math.pi
            rad = 0.34 + 0.24 * math.sin(t * math.pi * 0.78)
            pts.append(Vector((math.cos(ang) * rad, y, math.sin(ang) * rad)))
            w = 0.028 * math.sin(math.pi * (0.08 + 0.86 * t))
            rads.append(max(0.005, w))
        zml.merge_bmesh(bm_rib, zml.build_tube_along_points(pts, rads, n_seg=6, cap_ends=True, scale_xy=(0.40, 1.45)))
    rib_obj = zml.finalize_bmesh_object("Wind_Ribbons", bm_rib, col, ribbon_mat)

    bm_cones = bmesh.new()
    for k in range(5):
        ang = k * (2.0 * math.pi / 5.0) + 0.3
        r0 = 0.38 + (k % 2) * 0.12
        pts = [
            Vector((math.cos(ang) * (r0 * 0.75), 0.05 + (k % 2) * 0.15, math.sin(ang) * (r0 * 0.75))),
            Vector((math.cos(ang) * r0, 0.85, math.sin(ang) * r0)),
            Vector((math.cos(ang) * (r0 * 1.32), 1.95 + (k % 2) * 0.25, math.sin(ang) * (r0 * 1.32))),
        ]
        zml.merge_bmesh(bm_cones, zml.build_tube_along_points(pts, [0.006, 0.028, 0.005], n_seg=5, cap_ends=True, scale_xy=(0.5, 1.5)))
    cones_obj = zml.finalize_bmesh_object("Wind_Cones", bm_cones, col, cone_mat)
    return [rib_obj, cones_obj]


def author_normal_zombie_animations(arm_obj):
    scene = bpy.context.scene
    scene.render.fps = 24
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()

    def set_world_rot(bone_name: str, axis_world: Vector, deg: float):
        if abs(deg) < 1e-5:
            return
        q = zml.Quaternion(axis_world.normalized(), math.radians(deg))
        arm_obj.pose.bones[bone_name].rotation_euler = zml.world_rot_to_bone_local_euler(arm_obj, bone_name, q)

    def set_world_loc_delta(bone_name: str, delta_world: Vector):
        b_mat = arm_obj.data.bones[bone_name].matrix_local.to_3x3()
        arm_obj.pose.bones[bone_name].location = b_mat.inverted() @ delta_world

    t_idle, t_walk, t_sr, t_sl, t_sb = zml.author_common_idle_walk_slashes(arm_obj, set_world_rot, set_world_loc_delta)

    # FeralLunge (frames 1..25): Jump crouch -> Airborne horizontal fly dive -> Land cushion
    lunge_act = bpy.data.actions.new("FeralLunge")
    arm_obj.animation_data.action = lunge_act
    for f in (1, 25):
        zml.reset_pose_bones(arm_obj)
        zml.key_all_bones(arm_obj, f)

    zml.reset_pose_bones(arm_obj)
    set_world_loc_delta("Bone_Root", Vector((0.0, 0.0, -0.06)))
    set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), 22.0)
    set_world_rot("Bone_Leg_L", Vector((1.0, 0.0, 0.0)), -16.0)
    set_world_rot("Bone_Leg_R", Vector((1.0, 0.0, 0.0)), -16.0)
    set_world_rot("Bone_UpperArm_L", Vector((1.0, 0.0, 0.0)), -32.0)
    set_world_rot("Bone_UpperArm_R", Vector((1.0, 0.0, 0.0)), -32.0)
    zml.apply_tie_pose(set_world_rot, pitch_deg=14.0, left_swing_deg=12.0, lag_phase=0.4, swing_amp=4.0)
    zml.key_all_bones(arm_obj, 4)

    for f, lift_z, amp in [(9, 0.56, 5.0), (15, 0.60, 7.0)]:
        zml.reset_pose_bones(arm_obj)
        set_world_loc_delta("Bone_Root", Vector((0.0, 0.68, lift_z)))
        set_world_rot("Bone_Root", Vector((1.0, 0.0, 0.0)), 64.0)
        set_world_rot("Bone_Head", Vector((1.0, 0.0, 0.0)), -46.0)
        set_world_rot("Bone_UpperArm_L", Vector((1.0, 0.0, 0.0)), -68.0)
        set_world_rot("Bone_UpperArm_R", Vector((1.0, 0.0, 0.0)), -68.0)
        set_world_rot("Bone_Forearm_L", Vector((1.0, 0.0, 0.0)), -12.0)
        set_world_rot("Bone_Forearm_R", Vector((1.0, 0.0, 0.0)), -12.0)
        set_world_rot("Bone_Leg_L", Vector((1.0, 0.0, 0.0)), 14.0)
        set_world_rot("Bone_Leg_R", Vector((1.0, 0.0, 0.0)), 20.0)
        # Wind blows tie backward & slightly left during airborne dive
        zml.apply_tie_pose(set_world_rot, pitch_deg=32.0, left_swing_deg=18.0, lag_phase=f * 0.4, swing_amp=amp)
        zml.key_all_bones(arm_obj, f)

    zml.reset_pose_bones(arm_obj)
    set_world_loc_delta("Bone_Root", Vector((0.0, 0.0, 0.0)))
    set_world_rot("Bone_Torso", Vector((1.0, 0.0, 0.0)), 14.0)
    zml.apply_tie_pose(set_world_rot, pitch_deg=18.0, left_swing_deg=15.0, lag_phase=2.2, swing_amp=6.0)
    zml.key_all_bones(arm_obj, 21)

    zml.smooth_action_fcurves(lunge_act)
    t_lunge = arm_obj.animation_data.nla_tracks.new()
    t_lunge.name = "FeralLunge"
    t_lunge.strips.new("FeralLunge", 1, lunge_act).name = "FeralLunge"

    arm_obj.animation_data.action = None
    zml.reset_pose_bones(arm_obj)
    return t_idle, t_walk, t_lunge, t_sr, t_sl, t_sb


def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    nz_col = bpy.data.collections.new("NormalZombie")
    arm_pov_col = bpy.data.collections.new("ZombieArm_Pov")
    wind_col = bpy.data.collections.new("ZombieWindTrail")
    studio_col = bpy.data.collections.new("PreviewStudio")
    for c in (nz_col, arm_pov_col, wind_col, studio_col):
        scene.collection.children.link(c)

    common_tex = zml.generate_common_zombie_textures(TEXTURE_DIR, "NormalZombie")
    knit_tex = zml.generate_knit_sweater_textures(
        TEXTURE_DIR,
        "NormalZombie",
        [
            (0.00, "#381156"),
            (0.42, "#591A80"),
            (0.78, "#7229A0"),
            (1.00, "#8B42B9"),
        ],
    )
    for fname in (common_tex["skin_file"], common_tex["eye_file"], knit_tex["suit_file"], knit_tex["suit_normal_file"]):
        shutil.copy2(os.path.join(TEXTURE_DIR, fname), os.path.join(UNITY_TEX_DIR, fname))

    mats = {
        "skin": zml.create_image_material("NZ_Skin_Mat", common_tex["skin"], roughness=0.58, specular=0.28),
        "suit": zml.create_image_material(
            "NZ_Suit_Mat",
            knit_tex["suit"],
            roughness=0.86,
            specular=0.14,
            normal_img=knit_tex["suit_normal"],
            normal_strength=0.95,
            sheen_weight=0.45,
            repeat_wrap=True,
        ),
        "cuff": zml.create_image_material(
            "NZ_Cuff_Mat",
            knit_tex["suit"],
            roughness=0.84,
            specular=0.14,
            normal_img=knit_tex["suit_normal"],
            normal_strength=0.95,
            sheen_weight=0.45,
            repeat_wrap=True,
        ),
        "eye": zml.create_image_material("NZ_Eye_Mat", common_tex["eye"], roughness=0.14, specular=0.75, coat_weight=0.6),
        "pants": zml.create_solid_material("NZ_Pants_Mat", "#2C3B4E", roughness=0.78, specular=0.15),
        "shoe": zml.create_solid_material("NZ_Shoe_Mat", "#452A1F", roughness=0.52, specular=0.30),
        "tie": zml.create_solid_material("NZ_Tie_Mat", "#D92424", roughness=0.48, specular=0.32),
        "collar": zml.create_solid_material("NZ_Collar_Mat", "#EDF2F7", roughness=0.68, specular=0.20),
        "dark": zml.create_solid_material("NZ_Dark_Mat", "#181C18", roughness=0.55, specular=0.20),
        "tooth": zml.create_solid_material("NZ_Tooth_Mat", "#F2F0DB", roughness=0.35, specular=0.45),
        "wind_ribbon": zml.create_solid_material("NZ_WindRibbon_Mat", "#CFF8FF", roughness=0.15, emission_hex="#8CEBFF", emission_strength=1.8, alpha=0.62),
        "wind_cone": zml.create_solid_material("NZ_WindCone_Mat", "#E0F9FF", roughness=0.20, emission_hex="#9CEFFF", emission_strength=1.2, alpha=0.28),
    }

    head_objs = zml.build_sculpted_head(nz_col, mats, "NZ", has_hair=True)
    torso_obj, collar_obj, tie_obj, belt_objs, legs_objs, arm_objs = zml.build_sculpted_sweater_and_limbs(nz_col, mats, "NZ", add_belt=False)
    arm_obj = zml.build_zombie_rig(nz_col, "NormalZombie_Rig", head_objs, torso_obj, collar_obj, tie_obj, belt_objs, legs_objs, arm_objs)

    tracks = author_normal_zombie_animations(arm_obj)
    t_idle, t_walk, t_lunge, t_sr, t_sl, t_sb = tracks

    zml.build_smooth_pov_arm(arm_pov_col, mats)
    build_wind_trail(wind_col, mats)

    for t in (t_walk, t_lunge, t_sr, t_sl, t_sb):
        t.mute = True
    t_idle.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    zv, zp, zt, zmin, zmax = zml.collection_mesh_stats(nz_col)
    print(f"ZOMBIE_STATS: verts={zv} polys={zp} tris={zt} width={zmax.x-zmin.x:.3f}m depth={zmax.y-zmin.y:.3f}m min_z={zmin.z:.4f}m max_z={zmax.z:.3f}m")
    for cname, c in [("ZombieArm_Pov", arm_pov_col), ("ZombieWindTrail", wind_col)]:
        cv, cp, ct, cmin, cmax = zml.collection_mesh_stats(c)
        print(f"COMPANION_STATS | {cname}: verts={cv} polys={cp} tris={ct} dims=({cmax.x-cmin.x:.3f}, {cmax.y-cmin.y:.3f}, {cmax.z-cmin.z:.3f})")

    for c in (arm_pov_col, wind_col):
        zml.set_collection_hidden(c, True)

    cam_obj, _ = zml.setup_preview_studio(studio_col)
    look_tgt = Vector((0.0, -0.05, 0.98))
    zml.aim_camera(cam_obj, (1.85, -2.65, 1.38), look_tgt)

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"SAVED_BLEND: {BLEND_PATH}")

    # Export FBXs with ALL 6 NLA tracks enabled
    arm_obj.animation_data.action = None
    for t in tracks:
        t.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()

    zml.export_rigged_fbx(nz_col, arm_obj, os.path.join(UNITY_MODEL_DIR, "NormalZombie.fbx"))
    for c, fn in [(arm_pov_col, "ZombieArm_Pov.fbx"), (wind_col, "ZombieWindTrail.fbx")]:
        zml.set_collection_hidden(c, False)
        zml.export_static_collection_fbx(c, os.path.join(UNITY_MODEL_DIR, fn))
        zml.set_collection_hidden(c, True)

    if "--skip-renders" in sys.argv:
        return

    # 1. Turnaround Sheet (using WalkShuffle frame 7 on 3/4 view so tie swing + sculpted shape show clearly, Idle on other views)
    for t in (t_walk, t_lunge, t_sr, t_sl, t_sb):
        t.mute = True
    t_idle.mute = False
    views = [
        ("front", (0.0, -2.85, 1.08), False, 1),
        ("three_quarter", (1.65, -2.35, 1.34), True, 8),   # Mid-stride showing left-swinging tie & knitted sweater!
        ("side", (2.85, -0.10, 1.05), False, 1),
        ("back_three_quarter", (-1.75, 2.35, 1.34), False, 1),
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
    zml.stitch_grid_2x2(v_paths, "NormalZombie_PreviewSheet", os.path.join(PREVIEW_DIR, "NormalZombie_PreviewSheet.png"))

    # 2. FeralLunge Strip
    t_walk.mute = True
    t_idle.mute = True
    t_lunge.mute = False
    zml.aim_camera(cam_obj, (3.25, -2.00, 1.35), Vector((0.0, 0.20, 0.92)))
    lunge_paths = []
    for fnum, label, show_wind in [(4, "crouch", False), (12, "fly_wind", True), (21, "land", False)]:
        zml.set_collection_hidden(wind_col, not show_wind)
        if show_wind:
            for wo in wind_col.objects:
                wo.location = Vector((0.0, 0.42, 0.96))
                wo.rotation_euler = Euler((math.radians(8.0), 0.0, 0.0), "XYZ")
        scene.frame_set(fnum)
        bpy.context.view_layer.update()
        out = os.path.join(PREVIEW_DIR, f"lunge_{fnum}_{label}.png")
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        lunge_paths.append(out)
    zml.set_collection_hidden(wind_col, True)
    zml.stitch_strip(lunge_paths, "NormalZombie_FeralLunge_Strip", os.path.join(PREVIEW_DIR, "NormalZombie_FeralLunge_Strip.png"))

    # 3. 3-Hit Combo Slash Strip
    t_lunge.mute = True
    zml.aim_camera(cam_obj, (1.55, -2.45, 1.25), Vector((0.0, -0.20, 1.02)))
    combo_paths = []
    for track, fnum, label in [(t_sr, 8, "slash_r"), (t_sl, 8, "slash_l"), (t_sb, 12, "slash_both")]:
        track.mute = False
        scene.frame_set(fnum)
        bpy.context.view_layer.update()
        out = os.path.join(PREVIEW_DIR, f"combo_{label}.png")
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        track.mute = True
        combo_paths.append(out)
    zml.stitch_strip(combo_paths, "NormalZombie_SlashCombo_Strip", os.path.join(PREVIEW_DIR, "NormalZombie_SlashCombo_Strip.png"))
    print("NORMAL_ZOMBIE_ALL_RENDERS_OK")


if __name__ == "__main__":
    main()
