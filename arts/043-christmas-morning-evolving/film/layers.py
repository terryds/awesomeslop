# layers.py: denoise the light layers that blend.py wrote with the option "layers", one by one, and store them as numpy
#   blender -b -P layers.py -- in.exr out.npz          one picture
#   blender -b -P layers.py -- dir name name ...       dir/name.exr -> dir/name.npz, those that are not there yet
# out.npz holds sun, fire, bulbs, sky (float16, linear, H x W x 3); their sum is the picture (develop it with comp.py)
import bpy, sys, os, glob, numpy as np
import OpenImageIO as oiio
args = sys.argv[sys.argv.index("--") + 1:]
LG = ("sun", "fire", "bulbs", "sky")
scn = bpy.context.scene
scn.use_nodes = True
nt = scn.node_tree
tmp = "/tmp/layers-%d" % os.getpid()


def denoise(src, dst):
    img = bpy.data.images.load(os.path.abspath(src))
    scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage = img.size[0], img.size[1], 100
    nt.nodes.clear()
    src_n = nt.nodes.new("CompositorNodeImage")
    src_n.image = img
    out_n = nt.nodes.new("CompositorNodeOutputFile")
    out_n.base_path = tmp + "/l"
    out_n.format.file_format, out_n.format.color_depth, out_n.format.exr_codec = "OPEN_EXR_MULTILAYER", "32", "ZIP"
    out_n.layer_slots.clear()
    for g in LG + ("all",):                                  # "all": the undivided picture, to check the sum against
        dn = nt.nodes.new("CompositorNodeDenoise")
        dn.use_hdr, dn.prefilter = True, "ACCURATE"
        nt.links.new(src_n.outputs["Combined_" + g if g != "all" else "Combined"], dn.inputs["Image"])
        nt.links.new(src_n.outputs["Denoising Normal"], dn.inputs["Normal"])
        nt.links.new(src_n.outputs["Denoising Albedo"], dn.inputs["Albedo"])
        out_n.layer_slots.new(g)
        nt.links.new(dn.outputs[0], out_n.inputs[g])
    bpy.ops.render.render()
    f = sorted(glob.glob(tmp + "/*.exr"))[0]
    i = oiio.ImageInput.open(f)
    names = list(i.spec().channelnames)
    px = i.read_image("float")
    i.close()
    res = {g: np.stack([px[..., names.index("%s.%s" % (g, c))] for c in "RGB"], -1).astype(np.float16) for g in LG + ("all",)}
    np.savez_compressed(dst + ".part.npz", **res)
    os.replace(dst + ".part.npz", dst)
    for f in glob.glob(tmp + "/*"):
        os.remove(f)
    os.rmdir(tmp)
    bpy.data.images.remove(img)
    print("layers", dst, {g: round(float(res[g].astype(np.float32).mean()), 4) for g in LG}, flush=True)


if args[1].endswith(".npz"):
    denoise(args[0], args[1])
else:
    for name in args[1:]:
        if not os.path.exists(os.path.join(args[0], name + ".npz")):
            denoise(os.path.join(args[0], name + ".exr"), os.path.join(args[0], name + ".npz"))
