"""Laptop shots. dock, 14-21 s: the card docks and gets wired. sense, 21-26 s: it finds a sensor."""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: F403

shot = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = stage()
START, END = {"dock": (14, 21), "sense": (21, 26)}[shot]
DOCK = 16.0
JUMPERS = [17 + i * 0.25 for i in range(7)]
QWIIC = 20.0
SENSOR = 21.5
PULSE = (21.6, 23.3)
DESK = -1.335

# ---------- laptop ----------
bpy.ops.import_scene.gltf(filepath=f"{BUILD}/fw/fw13.glb")
bpy.context.view_layer.update()
alu = material("aluminium", (0.64, 0.65, 0.67), 0.36, 0.55)
alu_dark = material("touchpad", (0.45, 0.46, 0.48), 0.3, 0.5)
black = material("bezel", (0.012, 0.012, 0.013), 0.42)
keycap = material("keycap", (0.016, 0.016, 0.018), 0.5)

screen = bpy.data.materials.new("screen")
screen.use_nodes = True
n, l = screen.node_tree.nodes, screen.node_tree.links
image = bpy.data.images.load(f"{BUILD}/term/0419.png")
image.source = "SEQUENCE"
tex = n.new("ShaderNodeTexImage")
tex.image = image
tex.image_user.frame_start, tex.image_user.frame_duration, tex.image_user.frame_offset = 419, 363, 418
tex.image_user.use_auto_refresh = True
coord, flip = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping")
flip.inputs["Location"].default_value = (0, 1, 0)
flip.inputs["Scale"].default_value = (1, -1, 0)
l.new(coord.outputs["Generated"], flip.inputs["Vector"])
l.new(flip.outputs["Vector"], tex.inputs["Vector"])
bsdf = n["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1)
bsdf.inputs["Roughness"].default_value = 0.35
bsdf.inputs["Specular IOR Level"].default_value = 0.12
l.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
bsdf.inputs["Emission Strength"].default_value = 1.7


def is_lid(o):
    while o:
        if "LCD_ASM" in o.name:
            return True
        o = o.parent
    return False


HINGE = Vector((0, -0.62, -0.29))
hinge = bpy.data.objects.new("hinge", None)
hinge.location = HINGE
hinge.rotation_euler = (math.radians(-112), 0, 0)
scene.collection.objects.link(hinge)
meshes = [(o, is_lid(o)) for o in bpy.data.objects if o.type == "MESH"]
keys = []
for o, lid in meshes:
    name = o.name
    if "SD_CARD" in name:
        bpy.data.objects.remove(o)
        continue
    if "BEZEL_1_1" in name:
        mat = screen
    elif "COVER_A" in name or "HINGE_PLATE" in name:
        mat = alu
    elif "C_COVER_REFER_3" in name:
        mat = alu_dark
    elif "KEYBOARD" in name:
        mat = keycap
        keys.append(o)
    elif any(k in name for k in ("BEZEL", "LOGO", "FRAME_", "LENS")):
        mat = black
    else:
        mat = alu
    bake_mesh(o, Matrix.Scale(100, 4))
    assign(o, mat)
    if lid:
        o.location = o.location - HINGE
        o.parent = hinge

ROWS = [
    ["esc"] + [f"F{i}" for i in range(1, 13)] + ["del"],
    list("`1234567890-=") + ["bksp"],
    ["tab"] + list("QWERTYUIOP[]\\"),
    ["caps"] + list("ASDFGHJKL;'") + ["enter"],
    ["shift"] + list("ZXCVBNM,./") + ["shift"],
    ["ctrl", "fn", "\u2756", "alt", "", "alt", "ctrl", "<", "^", "v", ">"],
]
bpy.context.view_layer.update()
caps = sorted((o for o in keys if o.dimensions.x < 12), key=lambda o: -o.location.y)
legend_mat = material("legend", (0.5, 0.5, 0.52), 0.6)
legend_font = bpy.data.fonts.load(f"{BUILD}/fonts/inter.ttf")
assert len(caps) == sum(map(len, ROWS)), len(caps)
for row in ROWS:
    line, caps = sorted(caps[:len(row)], key=lambda o: (round(o.location.x, 1), -o.location.y)), caps[len(row):]
    for key, label in zip(line, row):
        if not label:
            continue
        c = bpy.data.curves.new("legend", "FONT")
        c.body, c.font, c.size = label, legend_font, 0.42 if len(label) == 1 else 0.24
        c.align_x, c.align_y = "CENTER", "CENTER"
        c.materials.append(legend_mat)
        legend = bpy.data.objects.new("legend", c)
        legend.location = (key.location.x, key.location.y, key.location.z + key.dimensions.z / 2 + 0.002)
        scene.collection.objects.link(legend)
join(keys, "keyboard")

# ---------- card ----------
parts, trace_glow = load_card()
card = bpy.data.objects.new("card", None)
card.rotation_mode = "XYZ"
dock = bpy.data.objects.new("dock", None)
for e in (card, dock):
    e.location = (14.831, -9.84, -1.055)
    e.rotation_euler = (0, 0, math.pi / 2)
    scene.collection.objects.link(e)
for o in parts.values():
    o.parent = card
parts["GLOW"].hide_render = True
dock_loc = Vector(dock.location)


def to_world(p):
    return Vector((dock_loc.x - p[1], dock_loc.y + p[0], dock_loc.z + p[2]))


# ---------- travelling light along the Qwiic cable ----------
group = bpy.data.node_groups.new("pulse", "ShaderNodeTree")
group.interface.new_socket("Strength", in_out="OUTPUT", socket_type="NodeSocketFloat")
gn, gl = group.nodes, group.links
geo, point, dist, falloff, power, out = (gn.new(k) for k in (
    "ShaderNodeNewGeometry", "ShaderNodeCombineXYZ", "ShaderNodeVectorMath", "ShaderNodeMapRange", "ShaderNodeMath", "NodeGroupOutput"))
dist.operation = "DISTANCE"
falloff.inputs["From Min"].default_value, falloff.inputs["From Max"].default_value = 1.1, 0.0
falloff.interpolation_type = "SMOOTHSTEP"
power.operation = "MULTIPLY"
gl.new(geo.outputs["Position"], dist.inputs[0])
gl.new(point.outputs[0], dist.inputs[1])
gl.new(dist.outputs["Value"], falloff.inputs["Value"])
gl.new(falloff.outputs["Result"], power.inputs[0])
gl.new(power.outputs[0], out.inputs[0])


def pulsing(mat):
    g = mat.node_tree.nodes.new("ShaderNodeGroup")
    g.node_tree = group
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*LIGHT, 1)
    mat.node_tree.links.new(g.outputs[0], b.inputs["Emission Strength"])
    return mat


# ---------- wiring ----------
housing = material("dupont", (0.014, 0.014, 0.015), 0.42)
pin = material("pin", (1, 0.68, 0.3), 0.22, 1)
WIRES = [(0.75, 0.02, 0.015), (0.02, 0.02, 0.022), (0.9, 0.55, 0.01), (0.03, 0.42, 0.08),
         (0.02, 0.13, 0.75), (0.3, 0.05, 0.55), (0.8, 0.8, 0.8)]
WIRE_Z = -0.2
jumpers = []
MOD = Vector((-3.9, -8.6))
for i, c in enumerate(WIRES):
    x, z = 0.363 + 0.254 * i, 0.457
    e = bpy.data.objects.new(f"jumper{i}", None)
    e.parent = dock
    scene.collection.objects.link(e)
    end = MOD.x + 0.254 * (i - 3)
    lane = (i - 3) * 0.2
    wire = tube(f"wire{i}", [(x, -1.35, z), (x + lane * 0.05, -2.5, z - 0.05), (-0.15 + lane, -4.6 + lane * 0.5, 0.03),
                             (MOD.x + 0.5 + lane, -6.1 + lane * 0.4, -0.08), (end, -7.0, 0.12), (end, -7.3, 0.12)],
                0.062, material(f"wire{i}", c, 0.38))
    tip = box(f"tip{i}", (0.245, 1.4, 0.245), (x, -0.72, z), housing, 0.018)
    metal = box(f"pin{i}", (0.064, 1.2, 0.064), (x, 0.2, z), pin)
    far = box(f"far{i}", (0.245, 1.4, 0.245), (end, -7.75, 0.12), housing, 0.018)
    for o in (wire, tip, metal, far):
        o.parent = e
    jumpers.append(e)

plug = bpy.data.objects.new("qwiic", None)
plug.parent = dock
scene.collection.objects.link(plug)
QX, QZ = 2.435, 0.47
SEN = Vector((5.6, -8.4))
plug_mat = pulsing(material("jst plug", (0.8, 0.78, 0.72), 0.42))
QWIRES = [(0.02, 0.02, 0.022), (0.75, 0.02, 0.015), (0.02, 0.16, 0.8), (0.9, 0.6, 0.01)]


def cable(offset):
    return [(QX + offset, -0.18, QZ), (QX + offset, -1.1, QZ), (QX + 0.5 + offset, -2.9, 0.0), (QX + 1.9 + offset, -4.3, WIRE_Z),
            (SEN.x - 0.15 + offset, -5.5, WIRE_Z + 0.05), (SEN.x + offset, -6.6, 0.1), (SEN.x + offset, -7.1, 0.1)]


cable_objs = [tube(f"q{i}", cable(0.1 * (i - 1.5)), 0.043, pulsing(material(f"q{i}", c, 0.36))) for i, c in enumerate(QWIRES)]
cable_objs.append(box("plug body", (0.46, 0.42, 0.2), (QX, 0.02, QZ), plug_mat, 0.015))
cable_objs.append(box("plug ear", (0.5, 0.12, 0.25), (QX, -0.13, QZ), plug_mat, 0.015))
cable_objs.append(box("sensor plug", (0.46, 0.35, 0.2), (SEN.x, -7.25, 0.1), plug_mat, 0.015))
for o in cable_objs:
    o.parent = plug

# Two generic breakouts: a Qwiic sensor and a 7-pin module.
white_pcb = material("white pcb", (0.62, 0.63, 0.64), 0.3)
dark_pcb = material("dark pcb", (0.012, 0.03, 0.06), 0.3)
gold = material("pad gold", (1, 0.68, 0.28), 0.24, 1)
steel = material("can", (0.7, 0.71, 0.73), 0.24, 1)
glass = material("module glass", (0.004, 0.004, 0.006), 0.06)
modules = []
modules.append(box("sensor pcb", (2.54, 2.54, 0.16), (SEN.x, -8.4, -0.2), white_pcb, 0.02))
modules.append(box("sensor can", (0.3, 0.3, 0.1), (SEN.x, -8.45, -0.07), steel, 0.015))
modules.append(box("sensor ic", (0.32, 0.22, 0.09), (SEN.x + 0.6, -8.6, -0.075), black, 0.01))
modules.append(box("module pcb", (2.9, 3.4, 0.16), (MOD.x, -10.0, -0.2), dark_pcb, 0.02))
modules.append(box("module glass", (2.5, 1.9, 0.12), (MOD.x, -10.4, -0.06), glass, 0.02))
modules.append(box("module header", (1.8, 0.25, 0.25), (MOD.x, -8.55, 0.0), housing, 0.01))
for sx in (-1, 1):
    for sy in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.2, minor_radius=0.05, location=(SEN.x + sx * 1.0, -8.4 + sy * 1.0, -0.125))
        ring = bpy.context.object
        ring.scale.z = 0.25
        assign(ring, gold)
        shade(ring)
        modules.append(ring)
for sy in (1, -1):
    j = parts["J2"].copy()
    j.data = j.data.copy()
    scene.collection.objects.link(j)
    j.location = (SEN.x, -8.4 + sy * 1.0, 0.03)
    j.rotation_euler = (0, 0, math.pi if sy > 0 else 0)
    modules.append(j)
sensor = bpy.data.objects.new("sensor", None)
sensor.parent = dock
scene.collection.objects.link(sensor)
for o in modules:
    o.parent = dock if o.name.startswith("module") else sensor

pulse_light = bpy.data.objects.new("pulse light", bpy.data.lights.new("pulse light", "POINT"))
pulse_light.data.color = LIGHT
pulse_light.data.shadow_soft_size = 0.3
scene.collection.objects.link(pulse_light)

# ---------- set ----------
desk = box("desk", (2000, 2000, 0.2), (0, 0, DESK - 0.1), material("desk", (0.034, 0.038, 0.045), 0.45))
wall = box("wall", (2400, 0.2, 400), (0, 900, 150), material("wall", (0, 0, 0), 0.5, Emission_Strength=1))
n, l = wall.active_material.node_tree.nodes, wall.active_material.node_tree.links
where, offset, reach, wash = (n.new(k) for k in ("ShaderNodeNewGeometry", "ShaderNodeVectorMath", "ShaderNodeVectorMath", "ShaderNodeValToRGB"))
offset.operation, reach.operation = "MULTIPLY_ADD", "LENGTH"
offset.inputs[1].default_value = (1 / 150, 0, 1 / 85)
offset.inputs[2].default_value = (60 / 150, 0, -50 / 85)
l.new(where.outputs["Position"], offset.inputs[0])
l.new(offset.outputs[0], reach.inputs[0])
l.new(reach.outputs["Value"], wash.inputs[0])
l.new(wash.outputs[0], n["Principled BSDF"].inputs["Emission Color"])
wash.color_ramp.interpolation = "EASE"
wash.color_ramp.elements[0].color = (0.10, 0.125, 0.155, 1)
wash.color_ramp.elements[1].color = (0.009, 0.011, 0.014, 1)
area("key", (-18, -34, 42), (4, -6, 0), 22, 42000, (1, 0.95, 0.9))
area("rim", (34, 30, 22), (12, -8, 0), 10, 30000, (0.72, 0.83, 1), 26)
area("side", (48, -20, 14), (15, -8, 0), 14, 15000, (1, 0.94, 0.88))

CAM = [
    # t, eye, target, f-stop
    (14.0, 31.0, -19.5, 6.2, 18.6, -8.8, 0.3, 1.4),
    (15.8, 26.4, -15.8, 4.0, 15.9, -8.2, -0.6, 1.1),
    (18.6, 23.4, -12.6, 3.0, 15.5, -8.3, -0.62, 1.1),
    (20.0, 24.0, -10.4, 3.1, 15.9, -7.8, -0.7, 1.1),
    (21.0, 23.3, -9.7, 2.9, 15.9, -7.7, -0.7, 1.1),
] if shot == "dock" else [
    (21.0, 29.4, -10.8, 3.2, 23.0, -4.3, -1.1, 1.1),
    (21.8, 28.6, -10.9, 2.9, 22.5, -4.5, -1.1, 1.1),
    (23.2, 23.0, -12.6, 2.9, 16.2, -7.2, -0.75, 1.1),
    (24.5, 55.0, -46.0, 27.0, 8.6, -5.4, 4.0, 2.8),
    (26.0, 54.0, -49.5, 26.2, 8.4, -5.6, 3.4, 2.8),
]
cam = camera(62, 1.2)


def along(u):
    pts = [Vector(p) for p in reversed(cable(0))] + [Vector((QX, 1.4, QZ))]
    seg = [(b - a).length for a, b in zip(pts, pts[1:])]
    d = u * sum(seg)
    for a, b, s in zip(pts, pts[1:], seg):
        if d <= s:
            return to_world(a.lerp(b, d / s))
        d -= s
    return to_world(pts[-1])


def animate(t):
    out = []
    # Card: glides in level with the bay and lines up while the plug is still clear of the laptop, then slides home.
    k = smooth(ramp(t, 13.4, 15.4))
    home = ease_in(ramp(t, 15.2, DOCK))
    gap = 4.5 * (1 - k) + 4.6 * (1 - home)
    out.append((card, "location", dock_loc + Vector((gap, -1.6 * (1 - k), 0))))
    out.append((card, "rotation_euler", (0, 0, math.pi / 2 + 0.6 * (1 - k))))
    for e, hit in zip(jumpers, JUMPERS):
        out.append((e, "location", (0, -4.5 * (1 - ease_in(ramp(t, hit - 0.42, hit))), 0)))
        away = t < hit - 0.45
        out += [(c, "hide_render", away) for c in e.children]
    out.append((plug, "location", (0, -4.0 * (1 - ease_in(ramp(t, QWIIC - 0.5, QWIIC))), 0)))
    out += [(c, "hide_render", t < QWIIC - 0.55) for c in plug.children]
    out += [(o, "hide_render", shot == "dock") for o in modules]
    out.append((sensor, "location", (0, -1.8 * (1 - ease_in(ramp(t, SENSOR - 0.45, SENSOR))), 0)))

    u = smooth(ramp(t, *PULSE))
    p = along(u)
    on = ramp(t, PULSE[0] - 0.06, PULSE[0] + 0.06) * (1 - ramp(t, PULSE[1] - 0.05, PULSE[1] + 0.1))
    for axis, v in enumerate(p):
        point.inputs[axis].default_value = v
        point.inputs[axis].keyframe_insert("default_value", frame=round(t * FPS))
    power.inputs[1].default_value = on * 26
    power.inputs[1].keyframe_insert("default_value", frame=round(t * FPS))
    out.append((pulse_light, "location", p + Vector((0, 0, 0.7))))
    out.append((pulse_light.data, "energy", on * 260 * ramp(p.x, 15.1, 16.2)))

    ex, ey, ez, tx, ty, tz, stop = spline(CAM, t)
    jolt = thud(t, DOCK, 0.09) + sum(thud(t, h, 0.018, 22, 9) for h in JUMPERS) + thud(t, QWIIC, 0.05) + thud(t, SENSOR, 0.05)
    eye, tgt = Vector((ex, ey, ez + jolt)), Vector((tx, ty, tz + jolt * 0.6))
    out.append((cam, "location", eye))
    out.append((cam, "rotation_quaternion", look_at(eye, tgt)))
    face = (eye - to_world((1.5, 0, 0.4))).length if shot == "dock" else (eye - tgt).length
    wide = smooth(ramp(t, 23.3, 24.4))
    out.append((cam.data.dof, "focus_distance", face * (1 - wide) + (eye - Vector((4, -4, 5))).length * wide))
    out.append((cam.data.dof, "aperture_fstop", stop))
    return out


save_shot(shot, START, END, animate)
