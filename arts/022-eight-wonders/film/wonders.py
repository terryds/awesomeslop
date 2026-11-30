# About Green: seven wonders. Blender's default cube flashes, then hard cuts to seven wonders of the world,
# each one reclaimed by green: moss on the stone, vines, trees and grass. Everything is built here from primitives.
#   blender -b --factory-startup -P wonders.py -- <shot> <first> <last> <width> <height> <outdir> [samples]
# shot: cube | pyramids | wall | petra | colosseum | chichen | taj | machu | machu_clay
import bpy, bmesh, math, random, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
TAG = argv[0]
SHOT, F0, F1, W, H, OUT = argv[0], int(argv[1]), int(argv[2]), int(argv[3]), int(argv[4]), argv[5]
SAMPLES = int(argv[6]) if len(argv) > 6 else 32
FRAMES = int(argv[7]) if len(argv) > 7 else (F1 - F0 + 1)   # the shot's full length, for the camera push
R = random.Random(hash(SHOT) & 0xffff)
PI = math.pi

S = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
S.render.engine = "BLENDER_EEVEE"
S.render.resolution_x, S.render.resolution_y = W, H
S.render.fps = 24
S.eevee.taa_render_samples = SAMPLES
S.eevee.use_shadows = True
try:
    S.eevee.use_raytracing = True
    S.eevee.ray_tracing_options.resolution_scale = "2"
    S.eevee.use_fast_gi = True
    S.eevee.volumetric_tile_size = "8"
    S.eevee.volumetric_samples = 32
    S.eevee.volumetric_end = 400
except Exception: pass
S.view_settings.view_transform = "AgX"
try: S.view_settings.look = "AgX - Punchy"
except Exception: pass
S.view_settings.exposure = 0.25
S.render.image_settings.file_format = "PNG"

# ---------- materials ----------
def mat(name, color, rough=0.8, emit=None, strength=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m

def mossy(name, stone, moss=(0.11, 0.32, 0.06), amount=0.55, scale=3.0):
    """stone with moss on its upward faces and in noisy patches"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.9
    geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sep.inputs[0])
    up = N.new("ShaderNodeMapRange"); up.inputs[1].default_value = 0.3; up.inputs[2].default_value = 0.9; L.new(sep.outputs[2], up.inputs[0])
    noi = N.new("ShaderNodeTexNoise"); noi.inputs["Scale"].default_value = scale; noi.inputs["Detail"].default_value = 6
    nr = N.new("ShaderNodeMapRange"); nr.inputs[1].default_value = 0.62 - amount * 0.25; nr.inputs[2].default_value = 0.7 - amount * 0.25; L.new(noi.outputs[0], nr.inputs[0])
    mx = N.new("ShaderNodeMath"); mx.operation = "MAXIMUM"; L.new(up.outputs[0], mx.inputs[0]); L.new(nr.outputs[0], mx.inputs[1])
    gr = N.new("ShaderNodeMath"); gr.operation = "MULTIPLY"; L.new(mx.outputs[0], gr.inputs[0]); gr.inputs[1].default_value = amount * 1.4
    cl = N.new("ShaderNodeClamp"); L.new(gr.outputs[0], cl.inputs[0])
    var = N.new("ShaderNodeTexNoise"); var.inputs["Scale"].default_value = scale * 6
    st = N.new("ShaderNodeMix"); st.data_type = "RGBA"; st.inputs["Factor"].default_value = 0.35
    st.inputs[6].default_value = (*stone, 1); st.inputs[7].default_value = tuple(c * 0.7 for c in stone) + (1,)
    L.new(var.outputs[0], st.inputs["Factor"])
    mo = N.new("ShaderNodeMix"); mo.data_type = "RGBA"; L.new(cl.outputs[0], mo.inputs["Factor"])
    L.new(st.outputs[2], mo.inputs[6]); mo.inputs[7].default_value = (*moss, 1)
    L.new(mo.outputs[2], b.inputs["Base Color"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35; L.new(var.outputs[0], bump.inputs["Height"]); L.new(bump.outputs[0], b.inputs["Normal"])
    return m

FLAT = SHOT.endswith("_flat"); SHOT = SHOT[:-5] if FLAT else SHOT
CLAY = SHOT.endswith("_clay")
LEAF = [mat("leaf%d" % i, c, 0.7) for i, c in enumerate([(0.06, 0.25, 0.04), (0.1, 0.35, 0.05), (0.04, 0.18, 0.05), (0.16, 0.4, 0.07)])]
GRASS = mossy("grass", (0.12, 0.3, 0.06), moss=(0.18, 0.42, 0.08), amount=0.4, scale=1.5)
BARK = mat("bark", (0.16, 0.1, 0.06), 0.9)

# ---------- mesh helpers ----------
def link(o):
    S.collection.objects.link(o); return o
def box(name, loc, size, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.name = name
    o.scale = size; o.data.materials.append(m); return o
def cyl(name, loc, r, d, m, verts=24, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d, location=loc, rotation=rot); o = bpy.context.object; o.name = name
    o.data.materials.append(m); return o
def cone(name, loc, r1, r2, d, m, verts=4, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=d, location=loc, rotation=rot); o = bpy.context.object; o.name = name
    o.data.materials.append(m); return o
def ico(name, loc, r, m, sub=2):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=r, location=loc); o = bpy.context.object; o.name = name
    o.data.materials.append(m); return o
def lumpy(o, strength=0.3, size=0.6):
    t = bpy.data.textures.new("lump%d" % R.randint(0, 1 << 30), "CLOUDS"); t.noise_scale = size
    d = o.modifiers.new("lump", "DISPLACE"); d.texture = t; d.strength = strength
    bpy.ops.object.shade_smooth() if bpy.context.object == o else None
    return o
def tree(x, y, z=0, h=None, kind="round"):
    h = h or R.uniform(3, 6)
    cyl("trunk", (x, y, z + h * 0.35), 0.08 * h ** 0.8, h * 0.7, BARK, 8)
    if kind == "palm":
        for k in range(7):
            a = k / 7 * 2 * PI; f = box("frond", (x + math.cos(a) * h * .22, y + math.sin(a) * h * .22, z + h * .68), (h * .45, h * .09, .03), R.choice(LEAF), (0, -.45, a))
        return
    for k in range(R.randint(3, 5)):
        o = ico("crown", (x + R.uniform(-.4, .4) * h * .25, y + R.uniform(-.4, .4) * h * .25, z + h * R.uniform(.7, .95)), h * R.uniform(.22, .32), R.choice(LEAF), 2)
        lumpy(o, h * .12, .5)
def bushes(n, area, zf=lambda x, y: 0, avoid=lambda x, y: False, r=(0.4, 1.2)):
    for _ in range(n):
        x, y = R.uniform(*area[0]), R.uniform(*area[1])
        if avoid(x, y): continue
        o = ico("bush", (x, y, zf(x, y)), R.uniform(*r), R.choice(LEAF), 1); o.scale.z = .6; lumpy(o, .25, .4)
def trees(n, area, zf=lambda x, y: 0, avoid=lambda x, y: False, h=(3, 6), kind="round"):
    for _ in range(n):
        x, y = R.uniform(*area[0]), R.uniform(*area[1])
        if not avoid(x, y): tree(x, y, zf(x, y), R.uniform(*h), kind)
def ground(size=400, z=0, hills=0.0, m=None):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z)); o = bpy.context.object; o.name = "ground"
    o.data.materials.append(m or GRASS)
    if hills:
        sub = o.modifiers.new("sub", "SUBSURF"); sub.levels = sub.render_levels = 6; sub.subdivision_type = "SIMPLE"
        t = bpy.data.textures.new("hills", "CLOUDS"); t.noise_scale = 40
        d = o.modifiers.new("hills", "DISPLACE"); d.texture = t; d.strength = hills
    return o
def vines(obj_box, n=30, m=None):
    """hanging vine strands along the top edge of a box (x0,x1,y,ztop)"""
    x0, x1, y, zt, length = obj_box
    for _ in range(n):
        x = R.uniform(x0, x1); l = R.uniform(.3, 1) * length
        box("vine", (x, y, zt - l / 2), (.06, .06, l), m or R.choice(LEAF))

# ---------- world, light, camera ----------
def world(top, horizon, strength=1.0, fog=0.0, fogc=(0.6, 0.8, 0.6)):
    w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; nt = w.node_tree; N = nt.nodes; L = nt.links
    bg = N["Background"]; bg.inputs["Strength"].default_value = strength * 0.9
    top = (top[0] * .6, top[1] * .8, min(1, top[2] * 1.15)); horizon = (horizon[0] * .85, horizon[1] * .93, min(1, horizon[2] * 1.08))
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = N.new("ShaderNodeValToRGB"); L.new(sep.outputs[2], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (*horizon, 1)
    ramp.color_ramp.elements[1].position = 0.45; ramp.color_ramp.elements[1].color = (*top, 1)
    L.new(ramp.outputs[0], bg.inputs["Color"])
    if fog and os.environ.get("FOG"):
        v = N.new("ShaderNodeVolumePrincipled"); v.inputs["Density"].default_value = fog; v.inputs["Color"].default_value = (*fogc, 1)
        L.new(v.outputs[0], N["World Output"].inputs["Volume"])
def sun(rot, energy=6.5, color=(1.0, 0.92, 0.78), angle=3.0):
    d = bpy.data.lights.new("sun", "SUN"); d.energy = energy; d.color = color; d.angle = math.radians(angle)
    o = bpy.data.objects.new("sun", d); o.rotation_euler = [math.radians(a) for a in rot]; link(o)
def camera(a, b, look_a, look_b, lens=35):
    """a slow push from position a to b, looking from look_a to look_b, over the shot's frames"""
    c = bpy.data.cameras.new("cam"); c.lens = lens; c.clip_end = 2000
    o = bpy.data.objects.new("cam", c); link(o); S.camera = o
    tgt = bpy.data.objects.new("tgt", None); link(tgt)
    tr = o.constraints.new("TRACK_TO"); tr.target = tgt; tr.track_axis = "TRACK_NEGATIVE_Z"; tr.up_axis = "UP_Y"
    for f, p, q in ((1, a, look_a), (FRAMES, b, look_b)):
        o.location = p; o.keyframe_insert("location", frame=f); tgt.location = q; tgt.keyframe_insert("location", frame=f)
    for ob in (o, tgt):
        for fc in ob.animation_data.action.fcurves if hasattr(ob.animation_data.action, "fcurves") else []:
            for k in fc.keyframe_points: k.interpolation = "SINE"

STONE = lambda n, c, amt=0.55, sc=3.0: (mat(n + "_clay", (0.62, 0.62, 0.62), 0.6) if CLAY else mossy(n, c, amount=amt, scale=sc))

# ---------- realism kit: a physical sky, haze, dense grass and wildflowers, depth of field ----------
REAL = not CLAY and os.environ.get("REAL") == "1"   # the photoreal final stage now comes from GPT-Image
def real_sky(elev=35, rot=30, strength=0.22, haze=0.0):
    w = S.world; nt = w.node_tree; N = nt.nodes; L = nt.links
    for n in list(N):
        if n.type not in ("BACKGROUND", "OUTPUT_WORLD"): N.remove(n)
    sky = N.new("ShaderNodeTexSky"); sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(elev); sky.sun_rotation = math.radians(rot); sky.sun_disc = False
    try: sky.air_density = 1.2; sky.aerosol_density = 1.6
    except Exception: pass
    L.new(sky.outputs[0], N["Background"].inputs["Color"]); N["Background"].inputs["Strength"].default_value = strength
    if haze:
        v = N.new("ShaderNodeVolumePrincipled"); v.inputs["Density"].default_value = haze
        v.inputs["Color"].default_value = (0.75, 0.85, 1.0, 1); L.new(v.outputs[0], N["World Output"].inputs["Volume"])
_tuft = None
def tuft():
    global _tuft
    if _tuft: return _tuft
    bm = bmesh.new(); r = random.Random(3)
    for k in range(9):
        a = r.uniform(0, 2 * PI); lean = r.uniform(.1, .5); h = r.uniform(.5, 1.0); w = .04
        base = Vector((math.cos(a) * .08, math.sin(a) * .08, 0)); tip = base + Vector((math.cos(a) * lean * h, math.sin(a) * lean * h, h))
        side = Vector((-math.sin(a), math.cos(a), 0)) * w
        vs = [bm.verts.new(base - side), bm.verts.new(base + side), bm.verts.new(tip)]; bm.faces.new(vs)
    me = bpy.data.meshes.new("tuft"); bm.to_mesh(me); o = bpy.data.objects.new("tuft", me); link(o); o.location = (0, 0, -5000)
    m = bpy.data.materials.new("blade"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links; b = N["Principled BSDF"]
    oi = N.new("ShaderNodeObjectInfo"); rp = N.new("ShaderNodeValToRGB"); L.new(oi.outputs["Random"], rp.inputs[0])
    rp.color_ramp.elements[0].color = (0.08, 0.32, 0.03, 1); rp.color_ramp.elements[1].color = (0.32, 0.5, 0.06, 1)
    L.new(rp.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6
    try: b.inputs["Subsurface Weight"].default_value = 0.2
    except Exception: pass
    me.materials.append(m); _tuft = o; return o
_flowers = None
def flower_set():
    global _flowers
    if _flowers: return _flowers
    col = bpy.data.collections.new("flowers"); S.collection.children.link(col)
    for i, c in enumerate([(0.95, 0.85, 0.1), (0.95, 0.35, 0.55), (0.98, 0.97, 0.92), (0.6, 0.35, 0.9), (1.0, 0.5, 0.1)]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=.09, location=(0, 0, -5000)); o = bpy.context.object
        o.scale.z = .5; o.data.materials.append(mat("petal%d" % i, c, 0.5)); [c.objects.unlink(o) for c in list(o.users_collection)]; col.objects.link(o)
    _flowers = col; return col
def meadow(cx, cy, w, h, grass=20000, flowers=1500, on=None, size=1.0):
    """a patch of instanced grass tufts and wildflowers, shrink-wrapped onto the ground below it"""
    if not REAL: return
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=60, y_subdivisions=60, size=1, location=(cx, cy, 200)); p = bpy.context.object
    p.scale = (w, h, 1); p.hide_render = False
    if on:
        sw = p.modifiers.new("wrap", "SHRINKWRAP"); sw.target = on; sw.wrap_method = "PROJECT"; sw.use_project_z = True; sw.use_negative_direction = True; sw.offset = 0.05
    else: p.location.z = 0.02
    p.data.materials.append(mat("patchinvis", (0, 0, 0)))
    for n, inst, sc in ((grass, "g", 1.6 * size), (flowers, "f", 1.0 * size)):
        if not n: continue
        ps = p.modifiers.new("ps" + inst, "PARTICLE_SYSTEM").particle_system; st = ps.settings
        st.type = "HAIR"; st.count = n; st.hair_length = 1; st.use_advanced_hair = True
        st.render_type = "OBJECT" if inst == "g" else "COLLECTION"
        if inst == "g":
            t = tuft()
            if t: st.instance_object = t
            else: st.render_type = "COLLECTION"; st.instance_collection = model("grass_medium_01"); st.use_collection_pick_random = True
        else: st.instance_collection = flower_set(); st.use_collection_pick_random = True
        st.particle_size = sc; st.size_random = 0.6; st.use_rotations = True; st.rotation_mode = "OB_Z"; st.phase_factor_random = 2.0
        st.use_emit_random = True; ps.seed = R.randint(0, 9999)
    p.show_instancer_for_render = False
    return p
def lens_dof(fstop=5.6):
    if not REAL: return
    c = S.camera.data; c.dof.use_dof = True; c.dof.focus_object = bpy.data.objects["tgt"]; c.dof.aperture_fstop = fstop

# ---------- realism, part 2: scanned CC0 assets from Poly Haven (sky, plants, trees, stone and ground textures) ----------
ASSETS = os.environ.get("ASSETS", "assets")   # Poly Haven CC0 downloads, only used with REAL=1 (not in this film)
_models = {}
def model(name):
    """import a glTF once into its own hidden collection, to be instanced"""
    if name in _models: return _models[name]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath="%s/models/%s/%s_1k.gltf" % (ASSETS, name, name))
    col = bpy.data.collections.new("m_" + name)
    for o in set(bpy.data.objects) - before:
        for c in list(o.users_collection): c.objects.unlink(o)
        col.objects.link(o)
    _models[name] = col; return col
def place(name, loc, scale=1.0, rot=None):
    e = bpy.data.objects.new(name, None); e.instance_type = "COLLECTION"; e.instance_collection = model(name)
    e.location = loc; e.scale = (scale, scale, scale); e.rotation_euler.z = R.uniform(0, 2 * PI) if rot is None else rot; link(e); return e
def pbr(name, tex, scale=0.1, tint=(1, 1, 1), moss=0.0, mosscol=(0.12, 0.3, 0.05)):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale, scale); L.new(tc.outputs["Object"], mp.inputs[0])
    def img(f, data=False):
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load("%s/tex/%s/%s.jpg" % (ASSETS, tex, f), check_existing=True)
        t.projection = "BOX"; t.projection_blend = 0.3
        if data: t.image.colorspace_settings.name = "Non-Color"
        L.new(mp.outputs[0], t.inputs[0]); return t
    d, n, r = img("diff"), img("nor", True), img("rough", True)
    tn = N.new("ShaderNodeMix"); tn.data_type = "RGBA"; tn.blend_type = "MULTIPLY"; tn.inputs["Factor"].default_value = 1
    L.new(d.outputs[0], tn.inputs[6]); tn.inputs[7].default_value = (*tint, 1)
    out = tn.outputs[2]
    if moss:
        geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sep.inputs[0])
        up = N.new("ShaderNodeMapRange"); up.inputs[1].default_value = 0.35; up.inputs[2].default_value = 0.95; L.new(sep.outputs[2], up.inputs[0])
        noi = N.new("ShaderNodeTexNoise"); noi.inputs["Scale"].default_value = 0.08; noi.inputs["Detail"].default_value = 8; L.new(tc.outputs["Object"], noi.inputs[0])
        nr = N.new("ShaderNodeMapRange"); nr.inputs[1].default_value = 0.5; nr.inputs[2].default_value = 0.62; L.new(noi.outputs[0], nr.inputs[0])
        mx = N.new("ShaderNodeMath"); mx.operation = "MAXIMUM"; L.new(up.outputs[0], mx.inputs[0]); L.new(nr.outputs[0], mx.inputs[1])
        k = N.new("ShaderNodeMath"); k.operation = "MULTIPLY"; L.new(mx.outputs[0], k.inputs[0]); k.inputs[1].default_value = moss
        mc = N.new("ShaderNodeMix"); mc.data_type = "RGBA"; L.new(k.outputs[0], mc.inputs["Factor"]); L.new(out, mc.inputs[6])
        gv = N.new("ShaderNodeMix"); gv.data_type = "RGBA"; gv.inputs[6].default_value = (*mosscol, 1); gv.inputs[7].default_value = (mosscol[0] * 1.8, mosscol[1] * 1.4, mosscol[2], 1)
        L.new(noi.outputs[0], gv.inputs["Factor"]); L.new(gv.outputs[2], mc.inputs[7]); out = mc.outputs[2]
    L.new(out, b.inputs["Base Color"]); L.new(r.outputs[0], b.inputs["Roughness"])
    nm = N.new("ShaderNodeNormalMap"); L.new(n.outputs[0], nm.inputs["Color"]); L.new(nm.outputs[0], b.inputs["Normal"])
    return m
def hdri_sky(rot=0, strength=1.0):
    w = S.world; nt = w.node_tree; N = nt.nodes; L = nt.links
    for n in list(N):
        if n.type not in ("BACKGROUND", "OUTPUT_WORLD"): N.remove(n)
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, math.radians(rot)); L.new(tc.outputs["Generated"], mp.inputs[0])
    e = N.new("ShaderNodeTexEnvironment"); e.image = bpy.data.images.load(ASSETS + "/sky.hdr", check_existing=True); L.new(mp.outputs[0], e.inputs[0])
    L.new(e.outputs[0], N["Background"].inputs["Color"]); N["Background"].inputs["Strength"].default_value = strength
STONE_TEX = {"lime": ("sandstone_blocks_08", 0.08, (1.0, 0.95, 0.85)), "wallstone": ("rock_wall_08", 0.12, (1, 1, 1)), "rose": ("red_sandstone_wall", 0.06, (1.05, 0.9, 0.85)),
             "trav": ("castle_brick_07", 0.12, (1.0, 0.95, 0.85)), "lime2": ("castle_brick_07", 0.1, (1.0, 0.98, 0.9)), "marble": ("marble_01", 0.05, (1.05, 1.05, 1.05)),
             "granite": ("rock_wall_08", 0.1, (1, 1, 1))}
if REAL:
    _STONE0 = STONE
    def STONE(n, c, amt=0.55, sc=3.0):
        if n not in STONE_TEX: return _STONE0(n, c, amt, sc)
        t, k, tint = STONE_TEX[n]; return pbr(n, t, k, tint, moss=min(1.0, amt * 1.3))
    GRASS = pbr("grassground", "aerial_grass_rock", 0.06, (0.8, 1.05, 0.6))
    def bushes(n, area, zf=lambda x, y: 0, avoid=lambda x, y: False, r=(0.4, 1.2)):
        for _ in range(n):
            x, y = R.uniform(*area[0]), R.uniform(*area[1])
            if avoid(x, y): continue
            place(R.choice(["fern_02", "fern_02", "shrub_01", "boulder_01"]), (x, y, zf(x, y)), R.uniform(*r) * 1.6)
    def tuft():
        global _tuft
        if _tuft: return _tuft
        col = model("grass_medium_01"); objs = [o for o in col.objects if o.type == "MESH"]; _tuft = objs[0] if len(objs) == 1 else None
        return _tuft
    def flower_set():
        global _flowers
        if _flowers: return _flowers
        col = bpy.data.collections.new("flowers")
        for m in ("flower_gazania", "dandelion_01", "celandine_01"):
            for o in model(m).objects:
                if o.type == "MESH": col.objects.link(o)
        _flowers = col; return col

# ---------- the shots ----------
def shot_cube():
    w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.022, 0.022, 0.024, 1)
    S.view_settings.view_transform = "Standard"; S.view_settings.look = "None"
    g = bpy.data.materials.new("grid"); g.use_nodes = True; nt = g.node_tree; N = nt.nodes; L = nt.links
    em = N.new("ShaderNodeEmission"); L.new(em.outputs[0], N["Material Output"].inputs["Surface"]); N.remove(N["Principled BSDF"])
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
    def line(axis_out, period, width):
        f = N.new("ShaderNodeMath"); f.operation = "PINGPONG"; L.new(axis_out, f.inputs[0]); f.inputs[1].default_value = period / 2
        lt = N.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; L.new(f.outputs[0], lt.inputs[0]); lt.inputs[1].default_value = width
        return lt
    lx, ly = line(sep.outputs[0], 1, .012), line(sep.outputs[1], 1, .012)
    mx = N.new("ShaderNodeMath"); mx.operation = "MAXIMUM"; L.new(lx.outputs[0], mx.inputs[0]); L.new(ly.outputs[0], mx.inputs[1])
    col = N.new("ShaderNodeMix"); col.data_type = "RGBA"; L.new(mx.outputs[0], col.inputs["Factor"])
    col.inputs[6].default_value = (0.03, 0.03, 0.033, 1); col.inputs[7].default_value = (0.075, 0.075, 0.08, 1)
    L.new(col.outputs[2], em.inputs["Color"])
    bpy.ops.mesh.primitive_plane_add(size=200); p = bpy.context.object; p.data.materials.append(g)
    for (sx, sy, c) in ((200, .03, (0.55, 0.12, 0.13)), (.03, 200, (0.33, 0.48, 0.1))):
        box("axis", (0, 0, .002), (sx, sy, .002), mat("ax", c, emit=c, strength=1.2))
    box("Cube", (0, 0, 1), (2, 2, 2), mat("grey", (0.42, 0.42, 0.42), 0.5))
    hull = box("outline", (0, 0, 1), (2.06, 2.06, 2.06), mat("orange", (0, 0, 0), emit=(1.0, 0.45, 0.08), strength=3))
    hull.data.materials[0].use_backface_culling = True; hull.visible_shadow = False
    bpy.ops.object.select_all(action="DESELECT"); hull.select_set(True); bpy.context.view_layer.objects.active = hull
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.flip_normals(); bpy.ops.object.mode_set(mode="OBJECT")
    d = bpy.data.lights.new("l", "SUN"); d.energy = 3; o = bpy.data.objects.new("l", d); o.rotation_euler = (math.radians(40), math.radians(10), math.radians(30)); link(o)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1
    camera((7.4, -6.5, 5.3), (6.6, -5.8, 4.8), (0, 0, .7), (0, 0, .8), lens=40)

def shot_pyramids():
    world((0.18, 0.42, 0.8), (0.75, 0.85, 0.8), 1.0)
    sun((50, 0, 35), 6.8, (1.0, 0.88, 0.7))
    ground(800, 0, 6, GRASS)
    STN = STONE("lime", (0.7, 0.56, 0.36), 0.4, 1.6)
    for (x, y, s) in ((0, 0, 1), (-60, 40, .85), (55, 70, .62)):
        b = 115 * s; h = 72 * s
        n = 26
        for k in range(n):
            w = b * (1 - k / n); box("course", (x, y, h * (k + .5) / n), (w, w, h / n * 1.02), STN)
        cone("cap", (x, y, h * (n - .5) / n + h / n / 2 + 1), b / n * .75, 0, h / n * 1.6, STN, 4, (0, 0, PI / 4))
    bushes(260, ((-200, 200), (-120, 200)), avoid=lambda x, y: abs(x) < 70 and abs(y) < 70 or (x + 60) ** 2 + (y - 40) ** 2 < 55 ** 2, r=(1.5, 4))
    trees(40, ((-200, 200), (-140, -60)), h=(8, 14), kind="palm")
    camera((-40, -260, 22), (-30, -215, 20), (0, 0, 35), (0, 0, 33), lens=50)
    if REAL:
        hdri_sky(215, 1.0); meadow(-25, -170, 120, 150, 5000, 900, on=bpy.data.objects["ground"], size=9); lens_dof(8)

def shot_wall():
    world((0.32, 0.52, 0.72), (0.8, 0.88, 0.8), 1.0, fog=0.006)
    sun((45, 0, -40), 6.0, (1.0, 0.9, 0.75))
    ground(1200, 0, 40, GRASS)
    STN = STONE("wallstone", (0.55, 0.5, 0.44), 0.6, 2.0)
    # the wall rides a sine ridge, with towers every so often
    def path(t): return Vector((t, 60 * math.sin(t / 90), 18 + 14 * math.sin(t / 60 + 1)))
    prev = None
    for i in range(-60, 61):
        t = i * 6; p = path(t)
        if prev is not None:
            d = p - prev; L = d.length; mid = (p + prev) / 2
            o = box("wall", mid, (L + .6, 6, 8), STN); o.rotation_euler = (0, -math.atan2(d.z, math.hypot(d.x, d.y)), math.atan2(d.y, d.x))
            for k in (-1, 1):
                c = box("crenel", mid + Vector((0, 0, 5)), (L * .45, 1, 2), STN); c.rotation_euler = o.rotation_euler.copy()
                c.location += Vector((-math.sin(o.rotation_euler.z) * 2.6 * k, math.cos(o.rotation_euler.z) * 2.6 * k, 0))
        if i % 15 == 0: box("tower", p + Vector((0, 0, 4)), (12, 12, 16), STN)
        prev = p
    # the ground under the wall is a ridge: hills come from the displace; add a long green berm
    for i in range(-60, 61, 2):
        p = path(i * 6); o = ico("berm", (p.x, p.y, p.z - 14), 16, GRASS, 2); o.scale = (1.5, 1.2, .9)
    bushes(200, ((-360, 360), (-200, 200)), zf=lambda x, y: 10, r=(3, 7))
    camera((-200, -70, 75), (-175, -58, 68), (0, 10, 20), (12, 14, 20), lens=32)

def shot_petra():
    world((0.55, 0.5, 0.4), (0.85, 0.75, 0.6), 0.8, fog=0.01, fogc=(0.85, 0.8, 0.7))
    sun((55, 0, 25), 5.5, (1.0, 0.85, 0.7))
    ROSE = STONE("rose", (0.62, 0.32, 0.22), 0.45, 2.5)
    ground(300, 0, 0, ROSE)
    cliff = box("cliff", (0, 8, 40), (90, 12, 80), ROSE); lumpy(cliff, 2, 8)
    for x in (-24, 24): c = box("canyon", (x * 2.2, -10, 40), (30, 40, 80), ROSE); lumpy(c, 3, 6)
    # the Treasury: two storeys of columns, a pediment, a round tholos on top
    box("face", (0, 1.8, 20), (34, 1, 40), ROSE)
    for i in range(6):
        cyl("col", (-12.5 + i * 5, 0, 8), 1.1, 16, ROSE, 16)
    box("entab", (0, 0, 17.5), (32, 3, 3), ROSE)
    poly = cone("ped", (0, 0, 21.5), 10, 0, 5, ROSE, 3, (PI / 2, 0, 0)); poly.scale = (1.7, 1, 1)
    for i in range(4): cyl("col2", (-9 + i * 6 if i < 2 else -9 + (i + 1) * 4.5, 0, 31), .9, 13, ROSE, 16)
    cyl("tholos", (0, 0, 31), 4, 13, ROSE, 24); cone("roof", (0, 0, 39.5), 4.6, 0, 4, ROSE, 24); ico("urn", (0, 0, 42), 1, ROSE, 2)
    box("door", (0, .9, 6), (5, 1, 10), mat("dark", (0.05, 0.03, 0.02)))
    vines((-17, 17, -.8, 40, 14), 40)
    bushes(60, ((-40, 40), (-60, -5)), r=(1, 3)); trees(10, ((-40, 40), (-70, -20)), h=(6, 10))
    camera((0, -95, 8), (0, -78, 9), (0, 0, 20), (0, 0, 21), lens=35)

def shot_colosseum():
    world((0.35, 0.55, 0.78), (0.9, 0.88, 0.75), 1.0, fog=0.004)
    sun((50, 0, 40), 6.3, (1.0, 0.9, 0.75))
    ground(800, 0, 2, GRASS)
    TRAV = STONE("trav", (0.72, 0.62, 0.46), 0.5, 2.0)
    A, B, n = 48, 38, 64
    for tier in range(4):
        z = 4 + tier * 9
        for i in range(n):
            a = i / n * 2 * PI
            if tier >= 2 and math.sin(a) < -0.3 and math.cos(a) > -0.2: continue   # the broken south side
            x, y = A * math.cos(a), B * math.sin(a)
            o = box("pier", (x, y, z), (1.6, 3.2, 9 if tier < 3 else 6), TRAV); o.rotation_euler.z = a
            if i % 1 == 0:
                nx, ny = A * math.cos(a + PI / n), B * math.sin(a + PI / n)
                lt = box("lintel", ((x + nx) / 2, (y + ny) / 2, z + 4), (math.hypot(nx - x, ny - y) + .4, 3.2, 1.4), TRAV); lt.rotation_euler.z = math.atan2(ny - y, nx - x)
    inner = cyl("cavea", (0, 0, 10), 1, 20, TRAV, 48); inner.scale = (A * .82, B * .8, 1)
    arena = cyl("arena", (0, 0, 2), 1, 4, GRASS, 48); arena.scale = (A * .5, B * .45, 1)
    bushes(140, ((-200, 200), (-200, 200)), avoid=lambda x, y: (x / 60) ** 2 + (y / 50) ** 2 < 1, r=(2, 5))
    trees(30, ((-200, 200), (-200, -60)), h=(10, 16))
    camera((-70, -165, 70), (-60, -140, 62), (0, 0, 12), (0, 0, 13), lens=35)

def shot_chichen():
    world((0.3, 0.5, 0.7), (0.8, 0.86, 0.78), 1.0, fog=0.008, fogc=(0.7, 0.85, 0.7))
    sun((48, 0, 35), 6.0, (1.0, 0.9, 0.75))
    ground(800, 0, 3, GRASS)
    LIME = STONE("lime2", (0.7, 0.66, 0.56), 0.6, 2.5)
    for k in range(9):
        s = 55 - k * 5.2; box("terrace", (0, 0, k * 2.6 + 1.3), (s, s, 2.6), LIME)
    for a in range(4):
        for k in range(9):
            s = 55 - k * 5.2; d = s / 2 + 1.2
            st = box("step", (0, 0, k * 2.6 + 1.3), (9, 2.6, 2.6), LIME); st.rotation_euler.z = a * PI / 2
            st.location.x, st.location.y = -math.sin(a * PI / 2) * d, -math.cos(a * PI / 2) * d
        pass
    box("temple", (0, 0, 26), (12, 12, 6), LIME); box("templeroof", (0, 0, 29.5), (13, 13, 1), LIME)
    box("templedoor", (0, -6, 25), (4, .5, 4), mat("dark2", (0.04, 0.03, 0.02)))
    trees(120, ((-250, 250), (-100, 250)), avoid=lambda x, y: abs(x) < 50 and abs(y) < 50 or (y < -40 and abs(x) < 70), h=(12, 22))
    bushes(150, ((-200, 200), (-200, 60)), avoid=lambda x, y: abs(x) < 40 and abs(y) < 40 or (y < -40 and abs(x) < 45), r=(2, 5))
    camera((30, -140, 14), (25, -115, 13), (0, 0, 16), (0, 0, 16), lens=40)

def shot_taj():
    world((0.45, 0.6, 0.8), (0.95, 0.9, 0.82), 1.1, fog=0.005, fogc=(0.9, 0.9, 0.85))
    sun((40, 0, 30), 6.0, (1.0, 0.88, 0.75))
    ground(800, 0, 0, GRASS)
    MARB = STONE("marble", (0.88, 0.86, 0.82), 0.3, 3.0)
    box("plinth", (0, 0, 2.5), (70, 70, 5), MARB)
    box("hall", (0, 0, 17), (34, 34, 24), MARB)
    for a in range(4):
        iw = box("iwan", (0, 0, 15), (12, 1, 18), mat("shade%d" % a, (0.35, 0.4, 0.38))); iw.rotation_euler.z = a * PI / 2
        iw.location = Vector((math.sin(a * PI / 2) * 17.1, -math.cos(a * PI / 2) * 17.1, 15))
    cyl("drum", (0, 0, 32), 11, 6, MARB, 32)
    d = ico("dome", (0, 0, 40), 12.5, MARB, 4); d.scale.z = 1.25
    cone("finial", (0, 0, 57), 1.2, 0, 6, mat("gold", (0.8, 0.6, 0.2), 0.3), 12)
    for (x, y) in ((28, 28), (-28, 28), (28, -28), (-28, -28)):
        cyl("minaret", (x, y, 22), 1.6, 40, MARB, 16); cyl("bal", (x, y, 30), 2.4, .8, MARB, 16); ico("cap", (x, y, 43.5), 2.2, MARB, 2)
    for (x, y) in ((11, 11), (-11, 11), (11, -11), (-11, -11)):
        cyl("chhatri", (x, y, 31), 3, 4, MARB, 16); ico("cdome", (x, y, 34), 3, MARB, 3)
    pool = box("pool", (0, -95, .15), (10, 120, .3), mat("water", (0.05, 0.15, 0.2), 0.02))
    for k in range(-5, 6):
        for sx in (-12, 12): tree(sx, -40 - abs(k) * 11 - (k > 0) * 5, 0, 7, "round")
    for k in range(18):
        for sx in (-9, 9): o = cone("cypress", (sx, -45 - k * 6.5, 4), 1.4, 0, 8, LEAF[2], 10)
    camera((0, -175, 8), (0, -150, 9), (0, 0, 24), (0, 0, 26), lens=45)
    if REAL:
        hdri_sky(200, 1.0); meadow(-30, -95, 22, 150, 3000, 600, size=6); meadow(30, -95, 22, 150, 3000, 600, size=6); lens_dof(8)

def shot_machu():
    world((0.55, 0.65, 0.72), (0.86, 0.9, 0.88), 1.0, fog=0.012, fogc=(0.85, 0.9, 0.88))
    sun((45, 0, 30), 5.8, (1.0, 0.9, 0.78))
    ground(1000, -60, 30, GRASS)
    GR = mat("clayg", (0.62, 0.62, 0.62), 0.6) if CLAY else GRASS
    STN = STONE("granite", (0.6, 0.58, 0.55), 0.55, 3.0)
    # the saddle ridge with terraces stepping down the front
    ridge = ico("ridge", (0, 20, -40), 90, GR, 4); ridge.scale = (1.4, .8, .75); lumpy(ridge, 10, 30)
    for k in range(10):
        w = 70 - k * 2; box("terrace", (0, -38 - k * 4, 22 - k * 3.2), (w, 4, 1.2), GR); box("tw", (0, -40 - k * 4, 19.6 - k * 3.2), (w, .8, 3.2), STN)
    # the stone town on the saddle, with roofless walls and gables
    for i in range(28):
        x, y = R.uniform(-30, 30), R.uniform(-30, 15)
        b = box("house", (x, y, 25), (R.uniform(4, 7), R.uniform(3, 5), 3.5), STN); b.rotation_euler.z = R.uniform(-.2, .2)
        if R.random() < .6:
            g = cone("gable", (x, y, 28.2), 2.6, 0, 3, mat("thatch", (0.55, 0.45, 0.25)) if not CLAY else GR, 4, (0, 0, PI / 4)); g.scale = (1.3, .9, 1)
    peak = ico("huayna", (12, 105, 20), 40, GR, 4); peak.scale = (.8, .75, 1.9); lumpy(peak, 8, 14)
    for (x, y, s) in ((-80, 160, 1.4), (90, 180, 1.2), (-150, 90, 1)):
        p = ico("peak", (x, y, 0), 60 * s, GR, 4); p.scale = (1, .9, 1.5); lumpy(p, 10, 18)
    if not CLAY:
        for i in range(10):
            c = ico("cloud", (R.uniform(-150, 150), R.uniform(60, 220), R.uniform(30, 80)), R.uniform(10, 22), mat("cloud%d" % i, (0.95, 0.96, 0.97), 1.0), 2)
            c.scale.z = .35; lumpy(c, 4, 8)
        bushes(80, ((-90, 90), (-90, -45)), zf=lambda x, y: 2, r=(2, 4))
    camera((-20, -150, 52), (-15, -128, 47), (0, 30, 30), (2, 35, 31), lens=35)

def shot_christ():
    world((0.3, 0.5, 0.78), (0.85, 0.88, 0.82), 1.0)
    sun((40, 0, 25), 6.5, (1.0, 0.9, 0.78))
    SOAP = STONE("soapstone", (0.82, 0.8, 0.74), 0.15, 3.0)
    GR = mat("clayg2", (0.62, 0.62, 0.62), 0.6) if CLAY else GRASS
    ground(1600, -120, 20, GR)
    mt = ico("corcovado", (0, 0, -60), 70, GR, 4); mt.scale = (1.0, 1.0, 1.25); lumpy(mt, 8, 20)
    box("pedestal", (0, 0, 31), (5, 5, 8), SOAP); box("plinth", (0, 0, 26.5), (7, 7, 2), SOAP)
    robe = cone("robe", (0, 0, 41), 2.6, 1.3, 13, SOAP, 32)
    cyl("chest", (0, 0, 49.2), 1.35, 3.6, SOAP, 24)
    arms = box("arms", (0, 0, 50.2), (19, 1.2, 1.3), SOAP)
    for sx in (-1, 1):
        box("sleeve", (sx * 7.8, 0, 49.6), (3.6, 1.5, 1.9), SOAP); ico("hand", (sx * 9.8, 0, 50.1), .65, SOAP, 2)
    ico("head", (0, 0, 52.6), 1.05, SOAP, 3)
    # Rio far below: the bay, the city's towers, Sugarloaf
    box("bay", (60, 160, -118), (500, 260, .5), mat("bay", (0.05, 0.25, 0.32), 0.05))
    for i in range(220):
        x, y = R.uniform(-160, 200), R.uniform(70, 150)
        box("bldg", (x, y, -118), (R.uniform(2, 5), R.uniform(2, 5), R.uniform(3, 14)), mat("city%d" % (i % 4), [(0.85, 0.82, 0.75), (0.75, 0.72, 0.68), (0.9, 0.88, 0.85), (0.6, 0.62, 0.6)][i % 4], 0.7))
    sl = ico("sugarloaf", (120, 230, -120), 30, GR, 4); sl.scale = (.8, .8, 1.6); lumpy(sl, 4, 10)
    trees(60, ((-40, 40), (-40, 40)), zf=lambda x, y: max(-40, 18 - (x * x + y * y) * 0.02), avoid=lambda x, y: abs(x) < 9 and abs(y) < 9, h=(5, 9))
    camera((-22, -40, 30), (-20, -36, 31), (0, 0, 44), (0, 0, 45), lens=30)

{"cube": shot_cube, "pyramids": shot_pyramids, "wall": shot_wall, "petra": shot_petra, "colosseum": shot_colosseum,
 "chichen": shot_chichen, "taj": shot_taj, "machu": shot_machu, "machu_clay": shot_machu, "christ": shot_christ, "christ_clay": shot_christ}[SHOT[:-5] if CLAY else SHOT]()

if FLAT:   # Blender's material preview look: base colours, unlit
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        nt = m.node_tree; N = nt.nodes; L = nt.links
        b = next((n for n in N if n.type == "BSDF_PRINCIPLED"), None); out = next((n for n in N if n.type == "OUTPUT_MATERIAL"), None)
        if not b or not out: continue
        em = N.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 0.9
        src = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].links else None
        if src: L.new(src, em.inputs["Color"])
        else: em.inputs["Color"].default_value = b.inputs["Base Color"].default_value
        if b.inputs["Emission Strength"].default_value > 0 and not src: em.inputs["Color"].default_value = b.inputs["Emission Color"].default_value
        L.new(em.outputs[0], out.inputs["Surface"])
    for o in list(bpy.data.objects):
        if o.type == "LIGHT": bpy.data.objects.remove(o, do_unlink=True)
    S.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.85
    S.view_settings.view_transform = "Standard"; S.view_settings.look = "None"

if CLAY:   # everything in one plain grey clay, a soft grey studio world
    cm = mat("clay_all", (0.6, 0.6, 0.6), 0.65)
    for o in bpy.data.objects:
        if o.type == "MESH" and o.data.materials:
            for i in range(len(o.data.materials)): o.data.materials[i] = cm
    nt = S.world.node_tree; bg = nt.nodes["Background"]
    for l in list(bg.inputs["Color"].links): nt.links.remove(l)
    bg.inputs["Color"].default_value = (0.42, 0.43, 0.45, 1); bg.inputs["Strength"].default_value = 1.0
    S.view_settings.look = "None"

S.frame_start, S.frame_end = 1, FRAMES
import os
os.makedirs(OUT, exist_ok=True)
for f in range(F0, F1 + 1):
    S.frame_set(f)
    S.render.filepath = os.path.join(OUT, "%s_%04d.png" % (TAG, f))
    bpy.ops.render.render(write_still=True)
