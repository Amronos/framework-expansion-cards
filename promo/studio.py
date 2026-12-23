"""Studio shots. macro, 0-6 s: parts land on the board. build, 6-14 s: the case closes. hero, 26-30 s."""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: F403

shot = sys.argv[-1]
START, END = {"macro": (0, 6), "build": (6, 14), "hero": (26, 30)}[shot]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = stage()
parts, trace_glow = load_card()

CENTRE = Vector((1.5, 1.6, 0.34))
CASE_PARTS = ("BASE", "LID", "S1", "S2")
root = bpy.data.objects.new("card", None)
board = bpy.data.objects.new("board", None)
for e in (root, board):
    e.rotation_mode = "XYZ"
    scene.collection.objects.link(e)
board.parent = root
BOARD_Z = parts["PCB"].location.z - CENTRE.z
rest = {}
for name, o in parts.items():
    o.location = o.location - CENTRE
    if name not in CASE_PARTS:
        o.location.z -= BOARD_Z
    rest[name] = o.location.copy()
    o.parent = root if name in CASE_PARTS else board

PASSIVES = ["C2", "C1", "R1", "R11", "C3", "R8", "R7", "R2", "R3", "R4", "R5", "R6", "R10", "R9"]
# ref: (start, landing, offset it comes from)
LANDINGS = {ref: (1.55 + i * 0.125, 2 + i * 0.125, Vector((0, 0, 1.6))) for i, ref in enumerate(PASSIVES)}
LANDINGS["U1"] = (3.2, 3.75, Vector((0, 0, 2.2)))
LANDINGS["U2"] = (3.4, 4.0, Vector((0, 0, 2.4)))
LANDINGS["J3"] = (6.3, 7.0, Vector((0, -1.7, 0.5)))
LANDINGS["J2"] = (6.8, 7.5, Vector((0, -1.7, 0.5)))
LANDINGS["J1"] = (7.3, 8.0, Vector((0, 1.9, 0)))
PCB_HIT, LID_HIT, SCREW_HIT = 12.0, 12.5, 13.0

if shot == "macro":
    for ref in (*CASE_PARTS, "J1", "J2", "J3"):
        parts[ref].hide_render = True

# ---------- light that spreads through the traces from a point ----------
n, l = trace_glow.node_tree.nodes, trace_glow.node_tree.links
coord, origin, dist, behind, decay, lit, gain = (n.new(k) for k in (
    "ShaderNodeTexCoord", "ShaderNodeCombineXYZ", "ShaderNodeVectorMath", "ShaderNodeMath", "ShaderNodeMapRange",
    "ShaderNodeMath", "ShaderNodeMath"))
dist.operation, behind.operation, lit.operation, gain.operation = "DISTANCE", "SUBTRACT", "GREATER_THAN", "MULTIPLY"
decay.interpolation_type = "SMOOTHERSTEP"
decay.inputs["From Min"].default_value, decay.inputs["From Max"].default_value = 1.7, 0
radius = behind.inputs[0]
lit.inputs[1].default_value = 0
l.new(coord.outputs["Object"], dist.inputs[0])
l.new(origin.outputs[0], dist.inputs[1])
l.new(dist.outputs["Value"], behind.inputs[1])
l.new(behind.outputs[0], decay.inputs["Value"])
l.new(behind.outputs[0], lit.inputs[0])
l.new(decay.outputs["Result"], gain.inputs[0])
l.new(lit.outputs[0], gain.inputs[1])
power = n.new("ShaderNodeMath")
power.operation = "MULTIPLY"
l.new(gain.outputs[0], power.inputs[0])
l.new(power.outputs[0], n["Principled BSDF"].inputs["Emission Strength"])
power.inputs[1].default_value = 3.2

USB = Vector((0, 1.15, 0)) - rest["GLOW"]
MCU = rest["U2"] - rest["GLOW"]
# (start, end, origin)
WAVES = [(-0.5, 3.0, USB), (4.0, 5.7, MCU), (8.0, 9.3, USB), (12.95, 14.2, MCU), (26.0, 27.6, USB), (28.0, 29.6, USB)]


def flight(t, a, b):
    return 1 - ease_in(ramp(t, a, b))


CAMS = {
    "macro": [
        (0, -2.0, -2.7, 0.55, 0.15, 0.75, 0),
        (2.0, -1.7, -3.1, 1.0, 0.0, 0.35, 0),
        (4.0, 1.2, -3.3, 1.8, 0.0, 0.2, 0),
        (6.0, 0.5, -4.1, 4.4, 0, 0, 0),
    ],
    "build": [
        (6.0, -2.5, -10.0, 6.0, 0, -0.1, 0),
        (8.0, 0.4, -7.8, 7.0, 0, 0.1, 0),
        (9.4, 0.0, -4.0, 8.6, 0, -0.05, 0),
        (10.3, 0.0, -3.7, 8.2, 0, -0.05, 0),
        (11.3, 0, -14.2, 8.6, 0, 0, 0.55),
        (12.5, 0, -9.8, 6.6, 0, 0, 0.3),
        (13.2, 0, -8.2, 5.2, 0, 0, 0),
        (14.0, 0, -7.6, 4.0, 0, 0, 0),
    ],
    "hero": [
        (26.0, 0, -8.0, 5.6, 0, 0, -0.75),
        (30.0, 0, -8.6, 5.0, 0, 0, -0.75),
    ],
}
cam = camera(75, 1.3 if shot == "macro" else 3.2)


key = area("key", (-7, -5, 11), (0, 0, 0), 5, 1500, (1, 0.95, 0.9))
rim = area("rim", (6, 9, 6), (0, 0, 0), 3, 1900, (0.72, 0.83, 1), 8)
area("fill", (9, -9, 2), (0, 0, 0), 6, 450, (0.85, 0.75, 1))
strip = area("top strip", (0, 1, 10), (0, 0, 0), 1.2, 700, size_y=9)
box("backdrop", (400, 0.1, 400), (0, 26, -8), material("backdrop", (0.05, 0.058, 0.07), 0.9))
backlight = area("backdrop glow", (0, 14, -5), (0, 26, 0), 6, 5200, (0.75, 0.85, 1))


def animate(t):
    out = []
    apart = 1 - smooth(ramp(t, 11.4, PCB_HIT))
    shake = sum(thud(t, h, s) for h, s in ((3.75, -0.008), (4.0, -0.03), (7.0, -0.02), (7.5, -0.02), (8.0, -0.03),
                                           (PCB_HIT, -0.03), (LID_HIT, -0.035), (SCREW_HIT, -0.03)))
    for ref, (a, b, off) in LANDINGS.items():
        out.append((parts[ref], "location", rest[ref] + off * flight(t, a, b)))
        if ref in PASSIVES or ref[0] == "U":
            out.append((parts[ref], "hide_render", t < a))
            out.append((parts[ref], "rotation_euler", (0.5 * flight(t, a, b), 0, 1.2 * flight(t, a, b))))

    flip = smooth(ramp(t, 8.45, 9.35)) + smooth(ramp(t, 10.3, 11.15))
    out.append((board, "rotation_euler", (0, math.pi * flip + 0.3 * math.sin(math.pi * ramp(t, 8.45, 11.15)) * (9.8 - t), 0)))
    out.append((board, "location", (0, 0, BOARD_Z + 0.55 * apart * smooth(ramp(t, 10.3, 11.2)))))

    arrive = 1 - ease_out(ramp(t, 10.35, 11.3))
    if shot != "macro":
        out.append((parts["BASE"], "location", rest["BASE"] + Vector((0, 0, -1.25 * apart - 9 * arrive))))
        out.append((parts["LID"], "location", rest["LID"] + Vector((0, 0, 2.4 * flight(t, 11.8, LID_HIT) + 9 * arrive))))
        for i, ref in enumerate(("S1", "S2")):
            k = ramp(t, 12.2 + i * 0.06, SCREW_HIT - 0.06 + i * 0.06)
            out.append((parts[ref], "location", rest[ref] + Vector((0, 0, 3.4 * (1 - k) ** 1.6 + 9 * arrive))))
            out.append((parts[ref], "rotation_euler", (0, 0, -14 * k)))
        out += [(parts[ref], "hide_render", t < 10.35) for ref in CASE_PARTS]

    start, end, source = max((w for w in WAVES if w[0] <= t), default=WAVES[0], key=lambda w: w[0])
    f = round(t * FPS)
    for sock, value in [(radius, 5.2 * ramp(t, start, end) - 0.02), *zip(origin.inputs, source)]:
        sock.default_value = value
        sock.keyframe_insert("default_value", frame=f)

    if shot == "macro":
        yaw = 0.0
    elif shot == "build":
        yaw = -0.45 * (1 - smooth(ramp(t, 6, 8.6))) - 0.5 * smooth(ramp(t, 10.3, 11.4)) - 0.55 * smooth(ramp(t, 11.4, 12.9)) \
            - 5.6 * smooth(ramp(t, 12.95, 14.0))
    else:
        yaw = 0.62 - 0.3 * (t - 26) - 0.5 * (1 - ease_out(ramp(t, 26, 27.2)))
    bob = 0.05 * math.sin((t - 26) * 1.6) if shot == "hero" else 0
    out.append((root, "rotation_euler", (0.10 * smooth(ramp(t, 12.4, 13.4)), 0, yaw)))
    out.append((root, "location", (0, 0, shake + bob)))

    if shot == "macro":
        # The low camera sees the rim light mirrored in the board, so it stays dim here.
        up = smooth(ramp(t, 1.3, 3.2))
        for lamp, dark, bright in ((key, 90, 1500), (rim, 25, 160), (strip, 40, 700), (backlight, 500, 5200)):
            out.append((lamp.data, "energy", dark + (bright - dark) * up))

    v = spline(CAMS[shot], t)
    eye, target = Vector(v[:3]), Vector(v[3:])
    out.append((cam, "location", eye))
    out.append((cam, "rotation_quaternion", look_at(eye, target)))
    out.append((cam.data.dof, "focus_distance", (eye - target).length - (0 if shot == "macro" else 0.6)))
    return out


save_shot(shot, START, END, animate)
