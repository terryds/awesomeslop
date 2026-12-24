# lut.py: blender's own Filmic view transform as a table, so that comp.py can develop summed light layers outside blender
#   blender -b -P lut.py          -> filmic.npz (N^3 colours over log2 scene values LO..HI)
import bpy, numpy as np, os
HERE = os.path.dirname(os.path.abspath(__file__))
N, LO, HI = 49, -11.0, 5.0
scn = bpy.context.scene
scn.view_settings.view_transform, scn.view_settings.look, scn.view_settings.exposure, scn.view_settings.gamma = "Filmic", "High Contrast", 0.0, 1.0
scn.display_settings.display_device = "sRGB"
g = (2.0 ** np.linspace(LO, HI, N)).astype(np.float32)
px = np.ones((N, N * N, 4), np.float32)                      # rows: green; along a row: N blocks of blue, red inside each
px[..., 0] = np.tile(g, N)[None, :]
px[..., 1] = g[:, None]
px[..., 2] = np.repeat(g, N)[None, :]
im = bpy.data.images.new("lattice", N * N, N, float_buffer=True, alpha=False)
im.colorspace_settings.name = "Linear Rec.709"
im.pixels.foreach_set(px.reshape(-1))
scn.render.image_settings.file_format, scn.render.image_settings.color_depth, scn.render.image_settings.color_mode = "PNG", "16", "RGB"
im.save_render("/tmp/lattice.png", scene=scn)
import OpenImageIO as oiio
i = oiio.ImageInput.open("/tmp/lattice.png")
out = i.read_image("float")[..., :3]
i.close()
out = out[::-1] if False else out                           # OIIO reads top row first; blender's pixel row 0 is the bottom row
out = out[::-1].reshape(N, N, N, 3)                          # [green, blue, red]
lut = np.transpose(out, (2, 0, 1, 3))                        # [red, green, blue]
np.savez(os.path.join(HERE, "filmic.npz"), lut=lut.astype(np.float32), lo=LO, hi=HI)
print("LUT grey 0.18 ->", lut[np.abs(np.log2(g) - np.log2(0.18)).argmin()][np.abs(np.log2(g) - np.log2(0.18)).argmin()][np.abs(np.log2(g) - np.log2(0.18)).argmin()],
      "white 16 ->", lut[-10, -10, -10], "red ->", lut[30, 5, 5])
