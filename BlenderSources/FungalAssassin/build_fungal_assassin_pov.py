"""
Extract the ACTUAL Shadowcap Assassin arms, braided vines, and curved cyan spore-sickle
blades directly from FungalAssassin.blend into first-person POV hand FBXs so the FPS
claws match the 3D Shadowcap model 1:1.

Exports:
- Assets/Resources/Models/FungalAssassin/FungalAssassin_PovHand_R.fbx
- Assets/Resources/Models/FungalAssassin/FungalAssassin_PovHand_L.fbx
- BlenderSources/FungalAssassin/previews/FungalAssassin_PovHands_Exact_Preview.png
"""

import math
import os
import sys
import bpy
from mathutils import Matrix, Quaternion, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
NZ_LIB_DIR = os.path.join(PROJECT_ROOT, "BlenderSources", "NormalZombie")
if NZ_LIB_DIR not in sys.path:
    sys.path.insert(0, NZ_LIB_DIR)

import zombie_mesh_lib as zml

BLEND_PATH = os.path.join(SCRIPT_DIR, "FungalAssassin.blend")
PREVIEW_DIR = os.path.join(SCRIPT_DIR, "previews")
UNITY_MODEL_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Models", "FungalAssassin")
POV_SCALE = 1.32


def aim_pose_bone_world(arm_obj, bone_name: str, target_dir: Vector, roll_deg: float = 0.0):
    """Rotate pose bone cleanly in world space so its +Y bone axis points along `target_dir`."""
    bpy.context.view_layer.update()
    pb = arm_obj.pose.bones[bone_name]
    pb.rotation_mode = "QUATERNION"
    cur_m = (arm_obj.matrix_world @ pb.matrix).to_3x3().normalized()
    cur_y = cur_m.col[1].normalized()
    tgt_y = target_dir.normalized()
    q_dir = cur_y.rotation_difference(tgt_y)
    if abs(roll_deg) > 1e-4:
        q_dir = Quaternion(tgt_y, math.radians(roll_deg)) @ q_dir
    d_world = q_dir.to_matrix()
    q_local_delta = (cur_m.inverted() @ d_world @ cur_m).to_quaternion()
    pb.rotation_quaternion = pb.rotation_quaternion @ q_local_delta
    bpy.context.view_layer.update()


def extract_baked_part(depsgraph, src_obj, target_name: str, pivot_world: Vector, scale: float, col):
    """Evaluate deformed mesh from `src_obj`, bake wrist-centered transform, and link to `col`."""
    eval_obj = src_obj.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=True, depsgraph=depsgraph)
    mesh.name = target_name + "_Mesh"

    # Preserve world position relative to evaluated wrist pivot, scaled cleanly for FPS view
    to_world = eval_obj.matrix_world.copy()
    bake_mat = Matrix.Scale(scale, 4) @ Matrix.Translation(-pivot_world) @ to_world
    mesh.transform(bake_mat)

    new_obj = bpy.data.objects.new(target_name, mesh)
    col.objects.link(new_obj)
    return new_obj


def main():
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(UNITY_MODEL_DIR, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    scene = bpy.context.scene

    arm_obj = bpy.data.objects["FungalAssassin_Armature"]
    arm_obj.data.pose_position = "POSE"
    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
        for track in arm_obj.animation_data.nla_tracks:
            track.mute = True

    zml.reset_pose_bones(arm_obj)
    bpy.context.view_layer.update()

    # Pose both arms into a sleek symmetrical First-Person Shadowcap combat guard stance.
    # Reminder in Blender world: -Y is forward, +Z is up, -X is Character Right ("R"), +X is Character Left ("L").
    for side, sx in [("R", -1.0), ("L", 1.0)]:
        # Upper arm drops down & out behind elbow so it smoothly runs off screen bottom corner
        upper_dir = Vector((-sx * 0.14, -0.78, 0.61)).normalized()
        aim_pose_bone_world(arm_obj, f"Bone_Arm_{side}", upper_dir, roll_deg=0.0)

        # Forearm reaches forward (-Y), slightly inward (-sx), and gently upward (+Z) toward wrist at (0,0,0)
        forearm_dir = Vector((-sx * 0.28, -0.93, 0.24)).normalized()
        aim_pose_bone_world(arm_obj, f"Bone_Forearm_{side}", forearm_dir, roll_deg=sx * 14.0)

        # Curved cyan spore-sickle blade aims forward (-Y), gently inward (-sx) toward reticle,
        # rolled subtly so its sculpted glowing edge and crescent curve catch light cleanly.
        blade_dir = Vector((-sx * 0.14, -0.97, 0.19)).normalized()
        aim_pose_bone_world(arm_obj, f"Bone_Blade_{side}", blade_dir, roll_deg=-sx * 22.0)

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_arm = arm_obj.evaluated_get(depsgraph)

    pov_collections = {}
    extracted_groups = {}

    for side in ("R", "L"):
        col = bpy.data.collections.new(f"FA_PovHand_{side}")
        scene.collection.children.link(col)
        pov_collections[side] = col

        # Exact evaluated world wrist joint = tail of Bone_Forearm_{side}
        pb_fore = eval_arm.pose.bones[f"Bone_Forearm_{side}"]
        wrist_world = eval_arm.matrix_world @ pb_fore.tail

        arm_mesh = extract_baked_part(
            depsgraph, bpy.data.objects[f"FA_ArmMesh_{side}"], f"FA_PovArm_{side}", wrist_world, POV_SCALE, col
        )
        arm_vines = extract_baked_part(
            depsgraph, bpy.data.objects[f"FA_ArmVines_{side}"], f"FA_PovVines_{side}", wrist_world, POV_SCALE, col
        )
        blade = extract_baked_part(
            depsgraph, bpy.data.objects[f"FA_SickleBlade_{side}"], f"FA_PovBlade_{side}", wrist_world, POV_SCALE, col
        )
        extracted_groups[side] = (arm_mesh, arm_vines, blade)

        verts, polys, tris, mn, mx = zml.collection_mesh_stats(col)
        print(
            f"FA_EXACT_POV_{side}_STATS: verts={verts} polys={polys} tris={tris} "
            f"min=({mn.x:.3f},{mn.y:.3f},{mn.z:.3f}) max=({mx.x:.3f},{mx.y:.3f},{mx.z:.3f})"
        )

        fbx_out = os.path.join(UNITY_MODEL_DIR, f"FungalAssassin_PovHand_{side}.fbx")
        zml.export_static_collection_fbx(col, fbx_out)

    # Render dual-panel preview in clean dark studio (hide original character model)
    for col_old in list(scene.collection.children):
        if col_old not in pov_collections.values():
            zml.set_collection_hidden(col_old, True)

    preview_col = bpy.data.collections.new("Preview")
    scene.collection.children.link(preview_col)
    cam_obj, disc = zml.setup_preview_studio(preview_col)
    if disc:
        disc.hide_render = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    cam_obj.data.lens = 24.0

    # In Blender looking down -Y with +Z up: -X is Screen RIGHT, +X is Screen LEFT!
    r_root = bpy.data.objects.new("R_Pivot", None)
    preview_col.objects.link(r_root)
    r_root.location = Vector((-0.32, -0.48, 0.81))
    r_root.rotation_euler = (0.0, 0.0, 0.0)
    for o in extracted_groups["R"]:
        o.parent = r_root

    l_root = bpy.data.objects.new("L_Pivot", None)
    preview_col.objects.link(l_root)
    l_root.location = Vector((0.32, -0.48, 0.81))
    l_root.rotation_euler = (0.0, 0.0, 0.0)
    for o in extracted_groups["L"]:
        o.parent = l_root

    for obj in preview_col.objects:
        if obj.type == "LIGHT":
            obj.location = Vector((-0.6 if obj.name == "Key" else 0.6, -1.3, 2.2))
            obj.data.energy = 115.0

    # Shot 1: True 16:9 First-Person Camera View
    zml.aim_camera(cam_obj, (0.0, 0.0, 1.0), (0.0, -2.0, 0.90))
    fps_path = os.path.join(PREVIEW_DIR, "pov_exact_fps.png")
    scene.render.filepath = fps_path
    bpy.ops.render.render(write_still=True)

    # Shot 2: Close-up 3/4 View of Right Actual Model Arm + Sickle Blade
    for o in extracted_groups["L"]:
        o.hide_render = True
    zml.aim_camera(cam_obj, (-0.95, -1.25, 1.05), (-0.34, -0.62, 0.76))
    cam_obj.data.lens = 42.0
    hero_path = os.path.join(PREVIEW_DIR, "pov_exact_hero.png")
    scene.render.filepath = hero_path
    bpy.ops.render.render(write_still=True)

    preview_path = os.path.join(PREVIEW_DIR, "FungalAssassin_PovHands_Exact_Preview.png")
    zml.stitch_strip([fps_path, hero_path], "FungalAssassin_PovHands_Exact_Preview", preview_path)
    print(f"FUNGAL_EXACT_POV_PREVIEW_OK: {preview_path}")


if __name__ == "__main__":
    main()
