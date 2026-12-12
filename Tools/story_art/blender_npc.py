"""Story character for Chevir I/O, built and rendered in Blender for pixel art.

Builds a chibi character from simple shapes, renders each pose / face at 4x the sprite size with Cycles, and
leaves the PNGs in OUT_DIR. pixelate.py then turns them into the 98x245 pixel-art sprites the story uses.

Run (Blender 4.x / 5.x, or the `bpy` wheel):
    blender -b -P Tools/story_art/blender_npc.py -- <out_dir>
    python Tools/story_art/blender_npc.py <out_dir>      # with `pip install bpy`
"""
import math
import os
import sys

import bpy
from mathutils import Vector

SCALE = 4  # supersampling: rendered at 4x the final sprite size
W, H = 98, 245  # final sprite size in pixels; 1 Blender unit = 100 px

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
OUT_DIR = os.path.abspath(argv[0] if argv else "story_art_out")
os.makedirs(OUT_DIR, exist_ok=True)

COLORS = {
    "skin": "#f2c29b",
    "skin_dark": "#e3a47e",
    "hair": "#3b2219",
    "sweater": "#e0584f",
    "collar": "#f4f1ea",
    "jeans": "#3a4f7a",
    "shoe": "#f7f5f2",
    "sole": "#b9b4ad",
    "bag": "#8a5a3b",
    "eye": "#1f1a24",
    "white": "#ffffff",
    "mouth": "#9c2f45",
    "tongue": "#e0707a",
    "blush": "#f4a29a",
    "brow": "#2c1912",
}


def srgb(hexcode):
    h = hexcode.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)


def material(name):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    color = srgb(COLORS[name])
    if name in ("eye", "white", "mouth", "brow", "blush", "tongue"):
        # Flat: facial features keep their exact colour.
        shader = nodes.new("ShaderNodeEmission")
        shader.inputs["Color"].default_value = color
    else:
        shader = nodes.new("ShaderNodeBsdfDiffuse")
        shader.inputs["Color"].default_value = color
    mat.node_tree.links.new(shader.outputs[0], out.inputs["Surface"])
    return mat


def finish(obj, mat, smooth=True):
    obj.data.materials.append(material(mat))
    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
    return obj


def ellipsoid(name, loc, size, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    return finish(obj, mat)


def capsule(name, a, b, radius, mat, radius_b=None):
    """A limb from point a to point b: a tapered cylinder with round ends."""
    a, b = Vector(a), Vector(b)
    radius_b = radius if radius_b is None else radius_b
    d = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=radius, radius2=radius_b, depth=d.length,
                                    location=(a + b) / 2)
    obj = bpy.context.active_object
    obj.name = name
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    finish(obj, mat)
    parts = [obj]
    parts.append(ellipsoid(name + "_a", a, (radius,) * 3, mat))
    parts.append(ellipsoid(name + "_b", b, (radius_b,) * 3, mat))
    return parts


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_scene():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = False
    scene.render.film_transparent = True
    scene.render.resolution_x = W * SCALE
    scene.render.resolution_y = H * SCALE
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.render.filter_size = 0.8

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7

    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 3.2
    sun.angle = math.radians(8)
    sun_obj = bpy.data.objects.new("Sun", sun)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(50), math.radians(-25), math.radians(-20))

    cam = bpy.data.cameras.new("Cam")
    cam.type = "ORTHO"
    cam.ortho_scale = H / 100.0
    cam_obj = bpy.data.objects.new("Cam", cam)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (0, -10, H / 200.0)
    cam_obj.rotation_euler = (math.radians(90), 0, 0)
    scene.camera = cam_obj


def build_body():
    # Legs, shoes
    for s in (-1, 1):
        capsule("leg%d" % s, (s * 0.085, 0, 0.86), (s * 0.1, 0, 0.17), 0.085, "jeans", 0.07)
        ellipsoid("shoe%d" % s, (s * 0.1, -0.035, 0.085), (0.085, 0.12, 0.065), "shoe")
        ellipsoid("sole%d" % s, (s * 0.1, -0.035, 0.035), (0.088, 0.122, 0.03), "sole")
    ellipsoid("hips", (0, 0, 0.9), (0.165, 0.115, 0.11), "jeans")

    # Sweater: torso widening to a soft hem
    ellipsoid("torso", (0, 0, 1.17), (0.19, 0.125, 0.3), "sweater")
    ellipsoid("hem", (0, 0, 0.98), (0.185, 0.122, 0.08), "sweater")
    ellipsoid("shoulders", (0, 0, 1.36), (0.215, 0.12, 0.085), "sweater")
    bpy.ops.mesh.primitive_torus_add(major_radius=0.07, minor_radius=0.022, location=(0, -0.01, 1.455))
    finish(bpy.context.active_object, "collar")

    capsule("neck", (0, 0, 1.43), (0, 0, 1.58), 0.055, "skin")

    # Satchel strap and bag
    capsule("strap", (-0.16, -0.115, 1.42), (0.17, -0.13, 0.97), 0.024, "bag")
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.2, -0.06, 0.9))
    bag = bpy.context.active_object
    bag.scale = (0.12, 0.05, 0.1)
    bpy.ops.object.modifier_add(type="BEVEL")
    bag.modifiers["Bevel"].width = 0.02
    bag.modifiers["Bevel"].segments = 3
    finish(bag, "bag")


def build_head():
    hz = 1.84
    ellipsoid("head", (0, 0, hz), (0.285, 0.26, 0.295), "skin")
    for s in (-1, 1):
        ellipsoid("ear%d" % s, (s * 0.275, 0.01, hz - 0.02), (0.035, 0.03, 0.05), "skin_dark")

    # Hair: a cap over the skull, long hair behind the shoulders, bangs and two front locks
    ellipsoid("hair_cap", (0, 0.045, hz + 0.06), (0.315, 0.275, 0.3), "hair")
    ellipsoid("hair_back", (0, 0.15, hz - 0.3), (0.31, 0.08, 0.44), "hair")
    ellipsoid("bangs_l", (-0.1, -0.17, hz + 0.2), (0.18, 0.1, 0.095), "hair", rot=(0, math.radians(-14), 0))
    ellipsoid("bangs_r", (0.12, -0.16, hz + 0.21), (0.17, 0.1, 0.08), "hair", rot=(0, math.radians(18), 0))
    for s in (-1, 1):
        capsule("lock%d" % s, (s * 0.26, -0.08, hz + 0.1), (s * 0.27, -0.03, hz - 0.36), 0.055, "hair", 0.045)


def build_face(eyes_open=True, mouth_open=False):
    hz = 1.84
    for s in (-1, 1):
        x = s * 0.1
        if eyes_open:
            ellipsoid("eye%d" % s, (x, -0.232, hz - 0.03), (0.038, 0.02, 0.055), "eye")
            ellipsoid("shine%d" % s, (x + 0.013, -0.252, hz - 0.01), (0.013, 0.008, 0.015), "white")
        else:
            capsule("lid%d" % s, (x - 0.036, -0.238, hz - 0.035), (x + 0.036, -0.238, hz - 0.035), 0.009, "eye")
        capsule("brow%d" % s, (x - 0.036, -0.235, hz + 0.06 - s * 0.004), (x + 0.036, -0.235, hz + 0.06 + s * 0.004),
                0.009, "brow")
        ellipsoid("blush%d" % s, (s * 0.16, -0.228, hz - 0.1), (0.04, 0.012, 0.022), "blush")
    if mouth_open:
        ellipsoid("mouth", (0, -0.25, hz - 0.14), (0.036, 0.012, 0.03), "mouth")
        ellipsoid("tongue", (0, -0.256, hz - 0.155), (0.021, 0.008, 0.012), "tongue")
    else:
        capsule("mouth", (-0.035, -0.25, hz - 0.128), (0, -0.253, hz - 0.142), 0.009, "mouth")
        capsule("mouth2", (0, -0.253, hz - 0.142), (0.035, -0.25, hz - 0.128), 0.009, "mouth")


def build_arms(pose):
    # Left arm (viewer's left) always rests on the side.
    capsule("uarm_l", (-0.2, 0, 1.37), (-0.25, 0, 1.08), 0.06, "sweater", 0.052)
    capsule("farm_l", (-0.25, 0, 1.08), (-0.265, -0.02, 0.86), 0.052, "sweater", 0.047)
    ellipsoid("hand_l", (-0.268, -0.025, 0.8), (0.048, 0.04, 0.058), "skin")
    if pose == "idle":
        capsule("uarm_r", (0.2, 0, 1.37), (0.25, 0, 1.08), 0.06, "sweater", 0.052)
        capsule("farm_r", (0.25, 0, 1.08), (0.265, -0.02, 0.86), 0.052, "sweater", 0.047)
        ellipsoid("hand_r", (0.268, -0.025, 0.8), (0.048, 0.04, 0.058), "skin")
        return
    # Waving: elbow out, forearm up, open palm toward the camera; two angles make the wave.
    wrist = (0.38, -0.06, 1.7) if pose == "wave" else (0.33, -0.06, 1.72)
    tilt = -12 if pose == "wave" else 14
    capsule("uarm_r", (0.2, 0, 1.37), (0.37, -0.03, 1.36), 0.058, "sweater", 0.052)
    capsule("farm_r", (0.37, -0.03, 1.36), wrist, 0.052, "sweater", 0.046)
    hx, hy, hzz = wrist[0], wrist[1] - 0.01, wrist[2] + 0.075
    ellipsoid("palm_r", (hx, hy, hzz), (0.07, 0.03, 0.072), "skin", rot=(0, math.radians(tilt), 0))
    for i, ang in enumerate((-40, -15, 5, 25)):
        a = math.radians(ang + tilt)
        base = Vector((hx + math.sin(a) * 0.05, hy - 0.005, hzz + math.cos(a) * 0.05))
        tip = base + Vector((math.sin(a) * 0.06, 0, math.cos(a) * 0.06))
        capsule("finger%d" % i, base, tip, 0.019, "skin")
    thumb_a = math.radians(-80 + tilt)
    tb = Vector((hx - 0.055, hy - 0.005, hzz - 0.015))
    capsule("thumb", tb, tb + Vector((math.sin(thumb_a) * 0.05, 0, math.cos(thumb_a) * 0.05 + 0.02)), 0.02, "skin")


FRAMES = {
    # name: (arm pose, eyes open, mouth open)
    "npc_idle": ("idle", True, False),
    "npc_talk": ("idle", True, True),
    "npc_blink": ("idle", False, False),
    "npc_wave_idle": ("wave", True, False),
    "npc_wave": ("wave", True, True),
    "npc_wave2_idle": ("wave2", True, False),
    "npc_wave2": ("wave2", True, True),
}


def build_pov_hands():
    """First-person foreground: the learner's own forearms coming up from the bottom corners, empty hands.
    216x124 sprite (the file keeps its old name)."""
    scene = bpy.context.scene
    # 540x310 sprite (drawn 2x on a 1080-wide screen, the same pixel size as Aysel), rendered at 2x.
    scene.render.resolution_x = 540 * 2
    scene.render.resolution_y = 310 * 2
    cam = scene.camera
    cam.data.ortho_scale = 2.16
    cam.location = (0, -10, 0.62)  # 2.16 x 1.24 units
    # Matches Aysel's palette: denim-blue jacket with a lighter knit cuff.
    COLORS["hoodie"] = "#3d6fa8"
    COLORS["cuff"] = "#5b8cc4"
    for s in (-1, 1):
        # Forearm in the sleeve, from the bottom corner up to the wrist
        capsule("sleeve%d" % s, (s * 1.25, 0.0, -0.45), (s * 0.82, -0.05, 0.5), 0.2, "hoodie", 0.16)
        capsule("cuff%d" % s, (s * 0.86, -0.05, 0.42), (s * 0.8, -0.06, 0.55), 0.165, "cuff", 0.16)
        # Empty, relaxed hand: back of the hand toward the camera, fingers slightly spread and pointing up
        ellipsoid("palm%d" % s, (s * 0.76, -0.1, 0.7), (0.14, 0.07, 0.15), "skin", rot=(0, math.radians(s * 18), 0))
        for k, ang in enumerate((8, 0, -8, -16)):
            a = math.radians(s * (ang - 22))
            base = Vector((s * 0.76 - s * (0.09 - k * 0.06) + math.sin(a) * 0.1, -0.12, 0.7 + math.cos(a) * 0.1))
            tip = base + Vector((math.sin(a) * 0.13, 0, math.cos(a) * 0.13))
            capsule("finger%d%d" % (s, k), base, tip, 0.035, "skin", 0.03)
        capsule("thumb%d" % s, (s * 0.66, -0.13, 0.66), (s * 0.56, -0.15, 0.76), 0.038, "skin", 0.033)


def main():
    if "pov_hands_bag" in argv[1:]:
        clear()
        build_scene()
        build_pov_hands()
        bpy.context.scene.render.filepath = os.path.join(OUT_DIR, "pov_hands_bag.png")
        bpy.ops.render.render(write_still=True)
        print("rendered pov_hands_bag")
        return
    only = argv[1:] if len(argv) > 1 else list(FRAMES)
    for name in only:
        pose, eyes, mouth = FRAMES[name]
        clear()
        build_scene()
        build_body()
        build_head()
        build_face(eyes, mouth)
        build_arms(pose)
        bpy.context.scene.render.filepath = os.path.join(OUT_DIR, name + ".png")
        bpy.ops.render.render(write_still=True)
        print("rendered", name)


main()
