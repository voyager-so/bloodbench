"""Three matte balls and a metal one, filmed in a four second camera move."""
import bpy
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def matte(name, color):
    mat = bpy.data.materials.new(name)
    inputs = mat.node_tree.nodes["Principled BSDF"].inputs
    inputs["Base Color"].default_value = (*color, 1)
    inputs["Specular IOR Level"].default_value = 0
    return mat


def metal(name, color, roughness):
    mat = bpy.data.materials.new(name)
    inputs = mat.node_tree.nodes["Principled BSDF"].inputs
    inputs["Base Color"].default_value = (*color, 1)
    inputs["Metallic"].default_value = 1
    inputs["Roughness"].default_value = roughness
    return mat


def add_ball(mat, location, radius):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=128, ring_count=64, location=location)
    bpy.context.object.data.shade_smooth()
    bpy.context.object.data.materials.append(mat)


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def add_glide(kind, start, end):
    """Add an object that moves at constant speed through the whole film."""
    if kind == "CAMERA":
        bpy.ops.object.camera_add()
    else:
        bpy.ops.object.empty_add()
    obj = bpy.context.object
    for frame, obj.location in ((scene.frame_start, start), (scene.frame_end, end)):
        obj.keyframe_insert("location", frame=frame)
    return obj


bpy.ops.mesh.primitive_plane_add(size=30)
bpy.context.object.data.materials.append(matte("Grey", (0.5, 0.5, 0.5)))
add_ball(matte("Red", (0.6, 0.12, 0.08)), (-1.6, 0, 0.5), 0.5)
add_ball(matte("White", (0.75, 0.75, 0.75)), (-0.5, -0.5, 0.5), 0.5)
add_ball(metal("Metal", (0.85, 0.85, 0.85), 0.3), (0.6, 0.2, 0.5), 0.5)
add_ball(matte("Blue", (0.1, 0.2, 0.5)), (1.6, -0.4, 0.5), 0.5)
bpy.ops.object.light_add(type="AREA", location=(-1.5, -1.5, 4))
aim(bpy.context.object, (0, 0, 0))
bpy.context.object.data.size = 0.5
bpy.context.object.data.energy = 300

scene.render.fps = 24
scene.frame_start, scene.frame_end = 0, 95
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
target = add_glide("EMPTY", (0, 0, 0.35), (0.1, 0, 0.4))
scene.camera = add_glide("CAMERA", (0, -5.4, 2.6), (2.2, -4.6, 1.9))
scene.camera.data.lens = 40
scene.camera.constraints.new("TRACK_TO").target = target

scene.render.engine = "CYCLES"
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
scene.cycles.samples = 64
scene.render.image_settings.media_type = "VIDEO"
scene.render.image_settings.file_format = "FFMPEG"
scene.render.ffmpeg.format = "MPEG4"
scene.render.filepath = "walk.mp4"
bpy.ops.render.render(animation=True)
