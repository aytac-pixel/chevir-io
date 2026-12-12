"""Story 2 scene for Chevir I/O: a Baku street on a sunny morning, seen at eye height (first person).

Old-town style sandstone houses with wooden balconies, shop awnings, plane trees, street lamps and stone paving,
rendered with Cycles at 4x the sprite size; pixelate.py --scene turns it into the 216x384 pixel-art background.
    blender -b -P Tools/story_art/blender_street.py -- <out_dir>
    python Tools/story_art/blender_street.py <out_dir>      # with `pip install bpy`
"""
import math
import os
import random
import sys

import bpy

SCALE = 4
W, H = 216, 384

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
OUT_DIR = os.path.abspath(argv[0] if argv else "story_art_out")
os.makedirs(OUT_DIR, exist_ok=True)
rng = random.Random(7)


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)


_mats = {}


def mat(hexcode, rough=0.85, emit=0.0):
    key = (hexcode, rough, emit)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(hexcode)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = srgb(hexcode)
    bsdf.inputs["Roughness"].default_value = rough
    if emit:
        bsdf.inputs["Emission Color"].default_value = srgb(hexcode)
        bsdf.inputs["Emission Strength"].default_value = emit
    _mats[key] = m
    return m


def box(x0, x1, y0, y1, z0, z1, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.active_object
    o.scale = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    o.data.materials.append(material)
    return o


def cylinder(x, y, z0, z1, r, material, verts=12):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=z1 - z0, location=(x, y, (z0 + z1) / 2))
    o = bpy.context.active_object
    o.data.materials.append(material)
    return o


def blob(x, y, z, r, material):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=r, location=(x, y, z))
    o = bpy.context.active_object
    o.scale = (1, 1, 0.85)
    o.data.materials.append(material)
    return o


def paving():
    m = bpy.data.materials.new("paving")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Color1"].default_value = srgb("#cdbb9c")
    brick.inputs["Color2"].default_value = srgb("#bba98a")
    brick.inputs["Mortar"].default_value = srgb("#9b8a6e")
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.012
    brick.inputs["Brick Width"].default_value = 0.6
    brick.inputs["Row Height"].default_value = 0.3
    coord = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(coord.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def scene_setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 40
    sc.cycles.use_denoising = True
    sc.render.resolution_x = W * SCALE
    sc.render.resolution_y = H * SCALE
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"

    world = bpy.data.worlds.new("Sky")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    sky = nt.nodes.new("ShaderNodeTexSky")
    try:
        sky.sky_type = "NISHITA"
    except TypeError:
        pass
    sky.sun_elevation = math.radians(16)
    sky.sun_rotation = math.radians(250)
    if hasattr(sky, "air_density"):
        sky.air_density = 1.2
        if hasattr(sky, "dust_density"):
            sky.dust_density = 1.6
    nt.links.new(sky.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    nt.nodes["Background"].inputs["Strength"].default_value = 0.26

    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 6.0
    sun.color = (1.0, 0.9, 0.78)
    sun.angle = math.radians(1.5)
    so = bpy.data.objects.new("Sun", sun)
    sc.collection.objects.link(so)
    # Low morning sun from the left, slightly ahead: lights the right-hand houses and throws shadows across the street.
    from mathutils import Vector
    so.rotation_euler = Vector((0.55, -0.25, -0.8)).to_track_quat("-Z", "Y").to_euler()

    cam = bpy.data.cameras.new("Cam")
    cam.lens = 22
    cam.clip_end = 500
    cam.sensor_fit = "VERTICAL"
    co = bpy.data.objects.new("Cam", cam)
    sc.collection.objects.link(co)
    co.location = (0, 0, 1.6)
    co.rotation_euler = (math.radians(84), 0, 0)
    sc.camera = co


FACADES = ["#e3cfa6", "#d9bf94", "#e8d7b5", "#d2b48a", "#e0c79d"]
AWNINGS = ["#2f7d5b", "#b4473b", "#2d5f8f", "#c98a2b"]


def house(side, y0, y1, height):
    """One house on the left (-1) or right (+1) side; the facade faces the street at x = side * 5."""
    face = side * 5.0
    depth = side * 9.0
    wall = mat(rng.choice(FACADES))
    box(face, face + depth, y0, y1, 0, height, wall)
    # Cornice and plinth
    box(face - side * 0.25, face + side * 0.2, y0, y1, height - 0.35, height, mat("#efe3c7"))
    box(face - side * 0.08, face + side * 0.1, y0, y1, 0, 0.5, mat("#b39a72"))
    floors = int((height - 0.6) // 3.3)
    width = y1 - y0
    cols = max(1, int(width // 2.6))
    step = width / cols
    glass = mat("#38506b", rough=0.15)
    frame = mat("#f4efe4")
    wood = mat("#7a4a2b")
    # Ground floor: shop window with awning, and a door
    awning = mat(rng.choice(AWNINGS))
    box(face - side * 0.06, face + side * 0.02, y0 + 0.6, y1 - 1.6, 0.6, 2.7, glass)
    box(face - side * 0.04, face + side * 0.02, y1 - 1.3, y1 - 0.4, 0.0, 2.4, wood)
    aw = box(face, face - side * 1.3, y0 + 0.4, y1 - 1.5, 2.85, 3.0, awning)
    aw.rotation_euler = (0, math.radians(side * -14), 0)
    for f in range(1, floors):
        z = f * 3.3 + 0.6
        balcony = rng.random() < 0.35
        for c in range(cols):
            yc = y0 + step * (c + 0.5)
            box(face - side * 0.05, face + side * 0.02, yc - 0.62, yc + 0.62, z - 0.05, z + 1.95, frame)
            box(face - side * 0.08, face + side * 0.02, yc - 0.5, yc + 0.5, z + 0.05, z + 1.85, glass)
            box(face - side * 0.2, face + side * 0.02, yc - 0.7, yc + 0.7, z - 0.15, z - 0.05, frame)
        if balcony:
            # A Baku "eyvan": a closed wooden balcony with glazing
            yc = y0 + width / 2
            half = min(width / 2 - 0.4, 2.6)
            box(face, face - side * 1.1, yc - half, yc + half, z - 0.25, z, mat("#efe3c7"))
            box(face, face - side * 1.05, yc - half, yc + half, z, z + 0.9, wood)
            box(face - side * 0.95, face - side * 1.07, yc - half + 0.1, yc + half - 0.1, z + 0.9, z + 2.1, glass)
            for k in range(5):
                yy = yc - half + k * (2 * half) / 4
                box(face - side * 0.9, face - side * 1.1, yy - 0.06, yy + 0.06, z + 0.9, z + 2.1, wood)
            box(face, face - side * 1.15, yc - half - 0.05, yc + half + 0.05, z + 2.1, z + 2.3, wood)


def tree(x, y):
    trunk = mat("#5d4330")
    cylinder(x, y, 0, 3.2, 0.14, trunk, 8)
    leaves = [mat("#3f7a3a"), mat("#4f8c3f"), mat("#356b34")]
    for _ in range(11):
        blob(x + rng.uniform(-1.1, 1.1), y + rng.uniform(-1.1, 1.1), rng.uniform(3.3, 5.0), rng.uniform(0.55, 0.95),
             rng.choice(leaves))
    # Iron grate around the trunk
    box(x - 0.6, x + 0.6, y - 0.6, y + 0.6, 0, 0.04, mat("#3a3a3a", rough=0.5))


def lamp(x, y):
    iron = mat("#26282c", rough=0.4)
    cylinder(x, y, 0, 3.6, 0.06, iron, 8)
    cylinder(x, y, 0, 0.5, 0.12, iron, 8)
    box(x - 0.16, x + 0.16, y - 0.16, y + 0.16, 3.6, 4.05, mat("#fff2c8", emit=0.6))
    box(x - 0.2, x + 0.2, y - 0.2, y + 0.2, 4.05, 4.15, iron)


def bench(x, y, side):
    wood = mat("#8a5a35")
    iron = mat("#26282c", rough=0.4)
    box(x - 0.25, x + 0.25, y - 0.9, y + 0.9, 0.42, 0.48, wood)
    box(x + side * 0.22, x + side * 0.28, y - 0.9, y + 0.9, 0.48, 0.9, wood)
    for dy in (-0.8, 0.8):
        box(x - 0.22, x + 0.22, y + dy - 0.04, y + dy + 0.04, 0, 0.42, iron)


def planter(x, y):
    box(x - 0.45, x + 0.45, y - 0.45, y + 0.45, 0, 0.6, mat("#b39a72"))
    for _ in range(3):
        blob(x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.2, 0.2), 0.8, 0.35, mat("#d9536b" if rng.random() < 0.5 else "#4f8c3f"))


def build():
    scene_setup()
    ground = box(-5, 5, -2, 140, -0.05, 0, paving())
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for side in (-1, 1):
        box(side * 5, side * 4.6, -2, 140, 0, 0.12, mat("#bdb2a0"))  # kerb strip by the houses
    for side in (-1, 1):
        y = -2.0
        while y < 120:
            width = rng.uniform(7, 12)
            house(side, y, y + width, rng.choice([10.5, 13.8, 13.8, 17.1]))
            y += width + rng.uniform(0.0, 0.3)
        for k in range(12):
            tree(side * 3.9, 6 + k * 10)
            lamp(side * 3.7, 11 + k * 10)
    bench(-3.6, 9.5, -1)
    bench(3.6, 19.5, 1)
    planter(-3.9, 16)
    planter(3.9, 25.5)
    # Distant hills with houses in the haze closing the street
    haze = [mat("#c3cbd3"), mat("#b6bfca"), mat("#ccd2d8")]
    x = -40.0
    while x < 40:
        w = rng.uniform(3, 7)
        box(x, x + w, 150, 156, 0, rng.uniform(8, 26), rng.choice(haze))
        x += w
    bpy.context.scene.render.filepath = os.path.join(OUT_DIR, "story_bg_02.png")
    bpy.ops.render.render(write_still=True)
    print("rendered story_bg_02")


build()
