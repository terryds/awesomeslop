"""Points Blender at the pool and photographs it (linear EXR; comp.py makes the picture).
    blender -b -P render.py -- T OUT.exr [preset]        one frame at second T
    blender -b -P render.py -- jobs.txt                  many frames in one process: "T OUT.exr preset" per line
Presets: draft 360x400, cheap 720x800 (the film), good 1080x1200 at 128 samples."""
import bpy, math, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pool as P, kit, build

# width, height, samples, real diffuse bounces, bounce after which ambient occlusion stands in (0: never), strength of that stand-in
PRESETS = {"tiny": (270, 300, 12, 2, 2, 0.8), "rough": (324, 360, 14, 2, 2, 0.8), "draft": (360, 400, 16, 2, 2, 0.8), "cheap": (720, 800, 16, 2, 2, 0.8), "good": (1080, 1200, 128, 4, 0, 0.0)}
ENV = kit.ENV
AMB = 0.0

def setup(preset):
    global AMB
    W, H, spp, dif, fast, amb = PRESETS[preset]
    fast, AMB = int(ENV("FASTGI", fast)), ENV("AMB", amb)
    kit.PIX = 2 * math.tan(math.radians(P.HFOV) / 2) / W
    sc = bpy.context.scene; r = sc.render; cy = sc.cycles
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 1.0, 0.95, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    r.engine = "CYCLES"; r.threads_mode = "FIXED"; r.threads = 2
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    cy.device = "CPU"; cy.samples = int(ENV("SPP", spp))
    cy.use_adaptive_sampling = ENV("ADAPT", 0) > 0; cy.adaptive_threshold = ENV("ADAPT", 0.05); cy.adaptive_min_samples = max(4, cy.samples // 3)
    cy.use_denoising = ENV("DENOISE", 1) > 0; cy.denoiser = "OPENIMAGEDENOISE"; cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cy.denoising_prefilter = "FAST" if preset != "good" else "ACCURATE"
    cy.max_bounces = 8; cy.diffuse_bounces = int(ENV("DIF", dif)); cy.glossy_bounces = 3; cy.transmission_bounces = 4; cy.volume_bounces = 0; cy.transparent_max_bounces = 8
    cy.caustics_reflective = False; cy.caustics_refractive = False; cy.blur_glossy = 0.5
    cy.sample_clamp_indirect = 6.0; cy.sample_clamp_direct = 0.0
    if fast > 0:                                             # later bounces: ambient occlusion against the world colour instead of more rays
        cy.use_fast_gi = True; cy.fast_gi_method = "REPLACE"; cy.ao_bounces_render = fast; sc.world.light_settings.distance = 3.0
    cy.use_light_tree = True; cy.use_auto_tile = True; cy.tile_size = 512; cy.filter_width = 1.5
    r.use_persistent_data = ENV("PERSIST", 1) > 0
    sc.view_settings.view_transform = "Raw"
    bpy.context.view_layer.use_pass_z = True
    im = r.image_settings
    try: im.media_type = "MULTI_LAYER_IMAGE"
    except Exception: pass
    im.file_format = "OPEN_EXR_MULTILAYER"; im.color_depth = "32"; im.exr_codec = "NONE"
    r.use_file_extension = False

def place():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    col = bpy.context.scene.collection
    objs = build.build(col)
    cd = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cd); col.objects.link(co); bpy.context.scene.camera = co
    cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36.0; cd.lens = 18.0 / math.tan(math.radians(P.HFOV) / 2); cd.clip_start = 0.05; cd.clip_end = 500
    return objs

def set_time(objs, t):
    """Everything that changes with time: the lens, the switches, the water, the chair."""
    import mathutils
    pos, yaw, pitch, roll = P.camera(t)
    f = np.array([math.cos(pitch) * math.cos(yaw), math.cos(pitch) * math.sin(yaw), math.sin(pitch)])
    r = np.array([math.sin(yaw), -math.cos(yaw), 0.0]); u = np.cross(r, f)
    r, u = r * math.cos(roll) + u * math.sin(roll), u * math.cos(roll) - r * math.sin(roll)
    bpy.context.scene.camera.matrix_world = mathutils.Matrix([[r[0], u[0], -f[0], pos[0]], [r[1], u[1], -f[1], pos[1]], [r[2], u[2], -f[2], pos[2]], [0, 0, 0, 1]])
    M = build.MATS; L = P.lights_on(t)
    for g, lv in L.items():
        if "L:" + g in M: M["L:" + g].node_tree.nodes["level"].outputs[0].default_value = lv
    bpy.context.scene.world.node_tree.nodes["Background"].inputs[1].default_value = AMB * sum(L.values()) / len(L)   # the stand-in for later bounces follows the lights
    build.caustic_image(t)
    for name in ("tile", build.RUSTY, "water"):
        M[name].node_tree.nodes["T"].outputs[0].default_value = t
    R = P.ripple(t)[:8]; R += [(0, 0, 0, 0)] * (8 - len(R))
    W = M["water"].node_tree.nodes
    for i, ring_ in enumerate(R):
        for c, v in zip("xyRA", ring_): W["ring%d%s" % (i, c)].outputs[0].default_value = v
    for i, (x, y) in enumerate(P.feet(t)):
        W["foot%dx" % i].outputs[0].default_value = x; W["foot%dy" % i].outputs[0].default_value = y
    for o in objs.get("chair", []):
        o.location = (P.CHAIR[0], P.CHAIR[1], 0.003); o.rotation_euler = (0, 0, math.radians(P.chair_turn(t)))

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    jobs = [l.split() for l in open(args[0]) if l.strip()] if args[0].endswith(".txt") else [args]
    t0 = time.time()
    setup(jobs[0][2] if len(jobs[0]) > 2 else "cheap")
    objs = place()
    print("BUILT %.1fs" % (time.time() - t0), flush=True)
    for job in jobs:
        t, out = float(job[0]), job[1]
        if os.path.exists(out) and os.environ.get("SKIP"): continue
        t1 = time.time()
        set_time(objs, t)
        bpy.context.scene.cycles.seed = int(round(t * P.FPS)) if os.environ.get("ANIMSEED") else int(ENV("SEED", 7))   # one noise pattern for the whole film: nothing boils
        bpy.context.scene.render.filepath = out + ".tmp"
        bpy.ops.render.render(write_still=True)
        os.replace(out + ".tmp", out)
        print("FRAME t=%.3f %s render %.1fs" % (t, os.path.basename(out), time.time() - t1), flush=True)
