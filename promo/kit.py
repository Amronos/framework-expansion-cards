"""Shared Blender helpers. Scene units are centimetres; card space matches enclosure.sc."""
import math
import os

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BUILD = os.path.join(HERE, "build")
FPS = 30

MASK = (0.004, 0.014, 0.06)
UNDER = (0.012, 0.035, 0.13)
CASE = (0.10, 0.34, 0.72)
LIGHT = (0.1, 0.5, 1.0)


# ---------- easing ----------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ramp(t, a, b):
    return clamp((t - a) / (b - a))


def smooth(x):
    return x * x * x * (x * (6 * x - 15) + 10)


def ease_in(x):
    return x * x * x


def ease_out(x):
    return 1 - (1 - x) ** 4


def thud(t, hit, size, decay=14, freq=5):
    if t < hit:
        return 0.0
    d = t - hit
    return size * math.exp(-decay * d) * math.sin(2 * math.pi * freq * d)


# ---------- materials ----------
def material(name, color, rough=0.4, metal=0.0, **inputs):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for key, value in inputs.items():
        b.inputs[key.replace("_", " ")].default_value = value
    return m


def printed_plastic(name, color):
    """FDM-printed look: faint 0.2 mm layer lines stacked along the object's Z."""
    m = material(name, color, 0.42, Subsurface_Weight=0.08, Subsurface_Scale=0.05)
    n, l = m.node_tree.nodes, m.node_tree.links
    coord = n.new("ShaderNodeTexCoord")
    wave = n.new("ShaderNodeTexWave")
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 0.314 / 0.02
    wave.inputs["Distortion"].default_value = 0.15
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.002
    l.new(coord.outputs["Object"], wave.inputs["Vector"])
    l.new(wave.outputs["Color"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], n["Principled BSDF"].inputs["Normal"])
    return m


def clear_plastic(name):
    """Thin clear sheet without refraction, which EEVEE can only smear in screen space."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.remove(n["Principled BSDF"])
    see, gloss, mix, facing = (n.new(f"ShaderNode{k}") for k in ("BsdfTransparent", "BsdfAnisotropic", "MixShader", "Fresnel"))
    see.inputs["Color"].default_value = (0.93, 0.95, 0.96, 1)
    gloss.inputs["Roughness"].default_value = 0.08
    facing.inputs["IOR"].default_value = 1.45
    front, inside = n.new("ShaderNodeMath"), n.new("ShaderNodeNewGeometry")
    front.operation = "MULTIPLY"
    outside = n.new("ShaderNodeMath")
    outside.operation = "SUBTRACT"
    outside.inputs[0].default_value = 1
    l.new(inside.outputs["Backfacing"], outside.inputs[1])
    l.new(facing.outputs[0], front.inputs[0])
    l.new(outside.outputs[0], front.inputs[1])
    l.new(front.outputs[0], mix.inputs[0])
    l.new(see.outputs[0], mix.inputs[1])
    l.new(gloss.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], n["Material Output"].inputs["Surface"])
    m.surface_render_method = "BLENDED"
    m.use_transparency_overlap = True
    return m


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


# ---------- geometry ----------
def bake_mesh(obj, matrix):
    """Moves a mesh into scene space and puts its origin at its own centre."""
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    world = matrix @ obj.matrix_world
    obj.parent = None
    obj.matrix_world = Matrix()
    obj.data.transform(world)
    pts = [v.co for v in obj.data.vertices]
    centre = Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)])
    obj.data.transform(Matrix.Translation(-centre))
    obj.location = centre
    return obj


def shade(obj, angle=35):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))


def bevel(obj, width, segments=3, angle=40):
    m = obj.modifiers.new("bevel", "BEVEL")
    m.width, m.segments = width, segments
    m.limit_method, m.angle_limit = "ANGLE", math.radians(angle)
    m.harden_normals = True
    return m


def box(name, size, loc, mat, r=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name, o.scale = name, size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if r:
        bevel(o, r)
    shade(o)
    assign(o, mat)
    return o


def tube(name, points, radius, mat):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u = "3D", radius, 5, 24
    s = c.splines.new("BEZIER")
    s.bezier_points.add(len(points) - 1)
    for bp, p in zip(s.bezier_points, points):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = bpy.data.objects.new(name, c)
    bpy.context.collection.objects.link(o)
    c.materials.append(mat)
    return o


def screw(name, mat):
    """M2 x 6 countersunk, head flush at z=0."""
    prof = [(0, 0), (0.19, 0), (0.2, -0.008), (0.1, -0.108), (0.1, -0.56), (0.07, -0.6), (0, -0.6)]
    seg, verts, faces = 48, [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        verts += [(r * math.cos(a), r * math.sin(a), z) for r, z in prof]
    k = len(prof)
    for i in range(seg):
        j = (i + 1) % seg
        faces += [(i * k + q, i * k + q + 1, j * k + q + 1, j * k + q) for q in range(k - 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.075, depth=0.12)
    cut = bpy.context.object
    cut.hide_render = cut.hide_viewport = True
    cut.parent = o
    b = o.modifiers.new("hex", "BOOLEAN")
    b.object, b.operation = cut, "DIFFERENCE"
    assign(o, mat)
    shade(o, 30)
    return o


# ---------- card ----------
BOARD_TO_CARD = Matrix.Scale(100, 4) @ Matrix.Translation((-0.125, 0.157, 0.00252))


def card_materials():
    tin = material("tin", (0.72, 0.72, 0.7), 0.32, 1)
    ic = material("ic", (0.012, 0.012, 0.013), 0.45)
    ic_mark = material("ic mark", (0.35, 0.35, 0.34), 0.6)
    silk = material("silk", (0.85, 0.85, 0.85), 0.6)
    return {
        "mat_0": tin, "mat_1": tin, "mat_11": tin, "mat_9": tin,
        "mat_2": material("resistor", (0.01, 0.01, 0.012), 0.3),
        "mat_3": material("capacitor", (0.23, 0.11, 0.05), 0.5),
        "mat_4": material("steel", (0.75, 0.76, 0.78), 0.22, 1),
        "mat_5": material("plug core", (0.015, 0.015, 0.015), 0.5),
        "mat_6": material("contact gold", (1.0, 0.66, 0.22), 0.2, 1),
        "mat_7": tin,
        "mat_8": material("socket", (0.015, 0.015, 0.016), 0.38),
        "mat_10": ic, "mat_13": ic,
        "mat_12": ic_mark, "mat_14": ic_mark,
        "mat_15": material("jst", (0.86, 0.83, 0.74), 0.42, Subsurface_Weight=0.1, Subsurface_Scale=0.05),
        "mat_16": material("copper gold", (1.0, 0.62, 0.2), 0.24, 1),
        "mat_17": material("pad", (1.0, 0.66, 0.26), 0.26, 1),
        "mat_18": silk, "mat_19": silk,
        "mat_20": material("mask", MASK, 0.3, Coat_Weight=0.4, Coat_Roughness=0.15),
        "mat_21": material("mask back", MASK, 0.55),
        "mat_22": material("fr4", (0.02, 0.018, 0.012), 0.7),
    }


def join(objs, name):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    objs[0].name = name
    return objs[0]


def load_card():
    """Returns {ref: object} in card space, plus the material that lights the traces."""
    bpy.ops.import_scene.gltf(filepath=os.path.join(BUILD, "board.glb"))
    bpy.context.view_layer.update()
    imported = list(bpy.context.selected_objects)
    mats = card_materials()
    trace_glow = material("trace glow", UNDER, 0.33, 0.3, Coat_Weight=0.4, Coat_Roughness=0.15, Emission_Color=(*LIGHT, 1))
    under_mask = material("copper under mask", UNDER, 0.33, 0.3, Coat_Weight=0.4, Coat_Roughness=0.15)
    parts, pcb = {}, []
    for o in imported:
        if o.type != "MESH":
            continue
        ref = o.parent.name
        first = o.data.materials[0].name
        for i, m in enumerate(o.data.materials):
            o.data.materials[i] = mats[m.name]
        world = o.matrix_world.copy()
        if ref != "Node_0":
            parts[ref] = o
            continue
        lift = {"mat_17": 4e-5, "mat_18": 5e-5, "mat_19": -5e-5}.get(first, 0)
        if first == "mat_16":
            under = o.copy()
            under.data = o.data.copy()
            bpy.context.collection.objects.link(under)
            under.parent = None
            under.matrix_world = Matrix.Translation((0, 0, 2.2e-5)) @ world
            assign(under, under_mask)
            pcb.append(under)
        o.parent = None
        o.matrix_world = Matrix.Translation((0, 0, lift)) @ world
        pcb.append(o)
    bpy.context.view_layer.update()
    for o in pcb + list(parts.values()):
        m = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = m
    parts["PCB"] = join(pcb, "PCB")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.import_scene.gltf(filepath=os.path.join(BUILD, "tracks.glb"))
    bpy.context.view_layer.update()
    lit = []
    for o in list(bpy.context.selected_objects):
        if o.type == "MESH":
            m = Matrix.Translation((0, 0, 3.2e-5)) @ o.matrix_world
            o.parent = None
            o.matrix_world = m
            assign(o, trace_glow)
            lit.append(o)
    parts["GLOW"] = join(lit, "GLOW")
    for o in list(parts.values()):
        bpy.context.view_layer.update()
        bake_mesh(o, BOARD_TO_CARD)
        shade(o, 30)
    for o in imported:
        try:
            if o.type == "EMPTY":
                bpy.data.objects.remove(o)
        except ReferenceError:
            pass

    case = printed_plastic("case print", CASE)
    clear = clear_plastic("clear lid")
    for name, mat in (("base", case), ("lid", clear)):
        bpy.ops.wm.stl_import(filepath=f"{REPO}/serial-card/enclosure/{name}.stl")
        o = bpy.context.object
        o.name = name.upper()
        bpy.context.view_layer.update()
        bake_mesh(o, Matrix.Scale(0.1, 4))
        d = o.modifiers.new("dissolve", "DECIMATE")
        d.decimate_type, d.angle_limit = "DISSOLVE", math.radians(1)
        bevel(o, 0.012, 2)
        shade(o, 30)
        assign(o, mat)
        parts[name.upper()] = o
    steel = material("screw", (0.55, 0.55, 0.57), 0.25, 1)
    for name, x in (("S1", 0.37), ("S2", 2.63)):
        s = screw(name, steel)
        s.location = (x, 1.55, 0.675)
        parts[name] = s
    return parts, trace_glow


# ---------- animation ----------
def bake(frames, fn):
    """Calls fn(t) per frame. It returns [(id, property, value)] to keyframe."""
    for f in frames:
        for target, path, value in fn(f / FPS):
            setattr(target, path, value)
            target.keyframe_insert(path, frame=f)


def save_shot(name, start, end, fn):
    scene = bpy.context.scene
    bake(range(start * FPS, end * FPS + 1), fn)
    scene.frame_start, scene.frame_end = start * FPS, end * FPS - 1
    scene.render.filepath = f"{BUILD}/frames/####"
    bpy.ops.wm.save_as_mainfile(filepath=f"{BUILD}/{name}.blend")


def look_at(eye, target):
    return (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_matrix().to_quaternion()


def spline(keys, t):
    """Smooth path through [(time, *values)], easing to rest at both ends."""
    if t <= keys[0][0]:
        return keys[0][1:]
    if t >= keys[-1][0]:
        return keys[-1][1:]
    i = next(i for i in range(len(keys) - 1) if keys[i][0] <= t < keys[i + 1][0])
    a, b = keys[i], keys[i + 1]
    h = b[0] - a[0]
    u = (t - a[0]) / h

    def slope(j, c):
        if j == 0 or j == len(keys) - 1:
            return 0.0
        p, k, n = keys[j - 1], keys[j], keys[j + 1]
        l, r = (k[c] - p[c]) / (k[0] - p[0]), (n[c] - k[c]) / (n[0] - k[0])
        return 0.0 if l * r <= 0 else 2 * l * r / (l + r)

    out = []
    for c in range(1, len(a)):
        m0, m1 = slope(i, c) * h, slope(i + 1, c) * h
        out.append((2 * u**3 - 3 * u**2 + 1) * a[c] + (u**3 - 2 * u**2 + u) * m0
                   + (-2 * u**3 + 3 * u**2) * b[c] + (u**3 - u**2) * m1)
    return tuple(out)


# ---------- stage ----------
def area(name, loc, target, size, power, color=(1, 1, 1), size_y=None):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.color, d.size = power, color, size
    if size_y:
        d.shape, d.size_y = "RECTANGLE", size_y
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = look_at(loc, target)
    return o


def camera(lens, fstop):
    c = bpy.data.cameras.new("cam")
    c.lens, c.sensor_width, c.clip_start, c.clip_end = lens, 36, 0.05, 1000
    c.dof.use_dof, c.dof.aperture_fstop = True, fstop
    o = bpy.data.objects.new("cam", c)
    o.rotation_mode = "QUATERNION"
    bpy.context.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def softbox_world(world):
    """Dark studio with a bright overhead band and horizon strips, so metal has something to reflect."""
    n, l = world.node_tree.nodes, world.node_tree.links
    coord, split, band = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB")
    l.new(coord.outputs["Generated"], split.inputs[0])
    remap = n.new("ShaderNodeMapRange")
    remap.inputs["From Min"].default_value = -1
    l.new(split.outputs["Z"], remap.inputs["Value"])
    l.new(remap.outputs["Result"], band.inputs[0])
    l.new(band.outputs[0], n["Background"].inputs[0])
    e = band.color_ramp.elements
    e[0].position, e[0].color = 0.0, (0.01, 0.01, 0.012, 1)
    e[1].position, e[1].color = 1.0, (0.10, 0.11, 0.13, 1)
    for pos, c in ((0.48, (0.02, 0.022, 0.026, 1)), (0.60, (0.16, 0.17, 0.2, 1)), (0.72, (0.05, 0.055, 0.065, 1)), (0.86, (0.35, 0.37, 0.4, 1))):
        e.new(pos).color = c


def stage():
    s = bpy.context.scene
    s.render.fps = FPS
    s.render.resolution_x = s.render.resolution_y = 1080
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = 0.4
    w = bpy.data.worlds.new("world")
    s.world = w
    w.use_nodes = True
    softbox_world(w)
    s.render.engine = "BLENDER_EEVEE"
    s.eevee.taa_render_samples = 48
    s.eevee.use_raytracing = True
    s.eevee.use_shadows = True
    s.eevee.motion_blur_steps = 2
    s.render.image_settings.file_format = "PNG"
    return s
