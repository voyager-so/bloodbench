"""A metal ball over any number of matte balls in a regular grid."""
import bpy
from mathutils import Vector

SIDE = 316
gap = 40 / SIDE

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


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


bpy.ops.mesh.primitive_plane_add(size=120)
bpy.context.object.data.materials.append(matte("Ground", (0.3, 0.25, 0.19)))
bpy.ops.mesh.primitive_uv_sphere_add(radius=1.2, segments=128, ring_count=64, location=(0, -8, 1.6))
bpy.context.object.data.shade_smooth()
bpy.context.object.data.materials.append(metal("Metal", (0.85, 0.85, 0.85), 0.3))

bpy.ops.mesh.primitive_uv_sphere_add(radius=0.35 * gap)
bpy.context.object.data.shade_smooth()
bpy.context.object.data.materials.append(matte("Ball", (0.46, 0.43, 0.39)))
ball = bpy.context.object
bpy.ops.mesh.primitive_grid_add(x_subdivisions=SIDE - 1, y_subdivisions=SIDE - 1, size=40 - gap,
                                location=(0, 0, 0.35 * gap))
ball.parent = bpy.context.object
ball.parent.instance_type = "VERTS"
ball.parent.show_instancer_for_render = False

bpy.ops.object.light_add(type="AREA", location=(-14, -10, 18))
aim(bpy.context.object, (0, 0, 0))
sun = bpy.context.object.data
sun.size = 1
sun.energy, sun.color = 24000, (1, 0.9, 0.75)
scene.world = bpy.data.worlds.new("World")
scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.65, 0.85, 1)

bpy.ops.object.camera_add(location=(0, -24, 5.5))
scene.camera = bpy.context.object
scene.camera.data.lens = 35
aim(scene.camera, (0, -2, 0))

scene.render.engine = "CYCLES"
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
scene.cycles.samples = 64
scene.render.filepath = "grid100k.png"
bpy.ops.render.render(write_still=True)
