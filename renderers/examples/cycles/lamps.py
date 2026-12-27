"""Matte blocks under any number of small coloured lamps."""
import bpy
from mathutils import Vector

from scatter import scatter

COUNT = 1024
COLORS = ((1, 0.72, 0.42), (1, 0.86, 0.66), (0.62, 0.8, 1), (1, 0.5, 0.3))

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


bpy.ops.mesh.primitive_plane_add(size=1)
bpy.context.object.scale = 60, 80, 1
bpy.context.object.data.materials.append(matte("Ground", (0.22, 0.21, 0.2)))
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.7, segments=128, ring_count=64, location=(-1.6, -13, 0.7))
bpy.context.object.data.shade_smooth()
bpy.context.object.data.materials.append(metal("Ball", (0.85, 0.85, 0.85), 0.3))

bpy.ops.mesh.primitive_cube_add(size=1)
bpy.context.object.data.materials.append(matte("Block", (0.45, 0.42, 0.4)))
block = bpy.context.object
for (x, y, z), turn, size in zip(*scatter(240, 12, 2.1, 0.7, height=(0.2, 0.7), size=(0.7, 1.3), seed=3)):
    copy = bpy.data.objects.new("Block", block.data)
    copy.location = x, -z, y
    copy.rotation_euler.z = turn
    copy.scale = 0.8 * size, 0.8 * size, 1.4 * size
    scene.collection.objects.link(copy)
bpy.data.objects.remove(block)

columns = round(0.75 * COUNT ** 0.5)
lamps = zip(*scatter(COUNT, columns, 24 / columns, 0.8, height=(2.6, 4.6), size=(0.15, 1), seed=5))
for i, ((x, y, z), _, power) in enumerate(lamps):
    light = bpy.data.lights.new("Lamp", "AREA")
    light.size = 0.04
    light.energy = 9216 / COUNT * power
    light.color = COLORS[i % 4]
    lamp = bpy.data.objects.new("Lamp", light)
    lamp.location = x, -z, y
    lamp.visible_camera = False
    scene.collection.objects.link(lamp)

bpy.ops.object.camera_add(location=(0, -19, 1.7))
scene.camera = bpy.context.object
scene.camera.data.lens = 28
scene.camera.rotation_euler = (Vector((0, 0, 1.3)) - scene.camera.location).to_track_quat("-Z", "Y").to_euler()

scene.render.engine = "CYCLES"
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
scene.cycles.samples = 64
scene.render.filepath = "lamps.png"
bpy.ops.render.render(write_still=True)
