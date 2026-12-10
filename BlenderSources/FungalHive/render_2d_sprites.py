import math
import os
import bpy
from mathutils import Vector

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

def render_transparent_sprite(blend_path: str, out_png: str, cam_loc, look_tgt):
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"

    disc = bpy.data.objects.get("Preview_TurntableDisc")
    if disc is not None:
        disc.hide_render = True
        disc.hide_viewport = True

    cam = scene.camera
    cam.data.lens = 45.0
    cam.location = Vector(cam_loc)
    cam.rotation_euler = (Vector(look_tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()

    # Keep Idle NLA active only
    for o in bpy.data.objects:
        if o.type == "ARMATURE" and o.animation_data:
            for t in o.animation_data.nla_tracks:
                t.mute = (t.name != "Idle")
    scene.frame_set(1)
    bpy.context.view_layer.update()

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED_2D_SPRITE: {out_png}")

if __name__ == "__main__":
    render_transparent_sprite(
        os.path.join(PROJECT_ROOT, "BlenderSources", "FungalHive", "FungalHive.blend"),
        os.path.join(PROJECT_ROOT, "Assets", "Sprites", "FungalHive.png"),
        cam_loc=(-1.05, -2.55, 1.02),
        look_tgt=(0.0, -0.05, 0.72),
    )
    render_transparent_sprite(
        os.path.join(PROJECT_ROOT, "BlenderSources", "FungalAssassin", "FungalAssassin.blend"),
        os.path.join(PROJECT_ROOT, "Assets", "Sprites", "FungalAssassin.png"),
        cam_loc=(-1.10, -2.20, 0.94),
        look_tgt=(0.0, 0.0, 0.68),
    )
