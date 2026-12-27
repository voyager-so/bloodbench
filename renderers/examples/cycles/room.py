"""A closed matte room whose small lamp shines at the ceiling."""
from math import radians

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


def add_box(mat, location, size):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location, scale=size)
    bpy.context.object.data.materials.append(mat)


white = matte("White", (0.75, 0.75, 0.75))
add_box(white, (0, 0, -0.05), (5, 6, 0.1))
add_box(white, (0, 0, 3.05), (5, 6, 0.1))
add_box(matte("Red", (0.6, 0.1, 0.07)), (-2.55, 0, 1.5), (0.1, 6, 3))
add_box(matte("Green", (0.12, 0.4, 0.15)), (2.55, 0, 1.5), (0.1, 6, 3))
add_box(white, (0, 3.05, 1.5), (5, 0.1, 3))
add_box(white, (0, -3.05, 1.5), (5, 0.1, 3))
add_box(matte("Blue", (0.1, 0.2, 0.5)), (1.1, 1.2, 0.5), (0.9, 0.9, 1))
add_box(matte("Black", (0, 0, 0)), (0, 0.5, 2.29), (0.2, 0.2, 0.01))
add_ball(white, (-1, 1, 0.6), 0.6)
add_ball(metal("Metal", (0.85, 0.85, 0.85), 0.3), (0.2, -0.2, 0.3), 0.3)
bpy.ops.object.light_add(type="AREA", location=(0, 0.5, 2.3), rotation=(radians(180), 0, 0))
bpy.context.object.data.size = 0.2
bpy.context.object.data.energy = 200

bpy.ops.object.camera_add(location=(0, -2.8, 1.5))
scene.camera = bpy.context.object
scene.camera.data.lens = 24
scene.camera.rotation_euler = (Vector((0, 1, 1.2)) - scene.camera.location).to_track_quat("-Z", "Y").to_euler()

scene.render.engine = "CYCLES"
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
scene.cycles.samples = 64
scene.cycles.diffuse_bounces = 12
scene.render.filepath = "room.png"
bpy.ops.render.render(write_still=True)
