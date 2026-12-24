"""Freeze the scene at time T into the plain arrays the blender layer needs.
usage: state.py T out.npz"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw
import show, comp

HI_N, HI_R = 14, 10.0        # this many nearest drones, within this range, get the detailed model
LIGHTS = 7                   # and this many get a real lamp; the rest light themselves in the shader and the deck by a light map
PPM = 40                     # deck paint, pixels per metre
LPM = 10                     # deck light map


def deck_paint():
    p = os.path.join(show.CACHE, "deck.png")
    if os.path.exists(p):
        return p
    x0, x1, y0, y1 = show.DECK
    w, h = int((x1 - x0) * PPM), int((y1 - y0) * PPM)
    rng = np.random.default_rng(1)
    yy, xx = np.mgrid[0:h, 0:w]
    base = 0.10 + 0.04 * comp.fbm(xx / 37.0, yy / 37.0) + 0.03 * comp.fbm(xx / 5.0, yy / 5.0, 2) + rng.normal(0, 0.012, (h, w))
    im = Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8)).convert("RGB")
    d = ImageDraw.Draw(im)
    def px(x, y):
        return (x - x0) * PPM, (y1 - y) * PPM
    q = show.S()["Q0"]
    for x, y, _ in q[1:]:
        cx, cy = px(x, y)
        r = 0.36 * PPM
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(78, 78, 76), width=2)
        d.line([cx - 4, cy, cx + 4, cy], fill=(78, 78, 76), width=1); d.line([cx, cy - 4, cx, cy + 4], fill=(78, 78, 76), width=1)
    cx, cy = px(q[0, 0], q[0, 1])
    for r, wd, col in ((1.05, 5, (205, 160, 40)), (0.62, 3, (190, 190, 185))):
        r *= PPM
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=wd)
    for a in range(0, 360, 30):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        d.line([cx + ca * 46, cy + sa * 46, cx + ca * 52, cy + sa * 52], fill=(205, 160, 40), width=3)
    m = 0.7 * PPM
    d.rectangle([m, m, w - m, h - m], outline=(110, 110, 106), width=5)
    a = np.asarray(im).astype(np.float32)
    wear = 0.75 + 0.5 * comp.fbm(xx / 11.0 + 50, yy / 11.0)                   # paint is worn, never clean
    a = base[..., None] * 255 + (a - base[..., None] * 255) * np.clip(wear, 0, 1)[..., None]
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(p)
    return p


def sticker_img():
    """the hero's fleet number: off-white paper, black "27", a little crooked, grimy, scuffed, edges nibbled, one corner torn"""
    p = os.path.join(show.CACHE, "sticker.npy")
    if os.path.exists(p):
        return p
    from PIL import ImageFont, ImageFilter
    w, h, ss = 640, 384, 3
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([22 * ss, 22 * ss, (w - 22) * ss, (h - 22) * ss], radius=26 * ss, fill=(205, 198, 180, 255))
    d.rounded_rectangle([36 * ss, 36 * ss, (w - 36) * ss, (h - 36) * ss], radius=16 * ss, outline=(25, 25, 28, 255), width=5 * ss)
    font = ImageFont.truetype("/usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf", 290 * ss)
    d.text((w * ss // 2, h * ss // 2 + 6 * ss), "27", font=font, fill=(18, 18, 22, 255), anchor="mm")
    im = im.rotate(STK_ROT, resample=Image.BICUBIC).resize((w, h), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    rng = np.random.default_rng(27)
    yy, xx = np.mgrid[0:h, 0:w]
    n1 = np.asarray(Image.fromarray((rng.random((h // 8, w // 8)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
    n2 = np.asarray(Image.fromarray((rng.random((h // 2, w // 2)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
    rgb = a[..., :3] * (0.82 + 0.3 * n1[..., None])                         # grime
    for _ in range(26):                                                   # scuffs rubbed through the print
        x0, y0, ang, ln = rng.uniform(40, w - 40), rng.uniform(40, h - 40), rng.uniform(-0.5, 0.5), rng.uniform(30, 150)
        dd = np.abs((xx - x0) * math.sin(ang) - (yy - y0) * math.cos(ang)); al = np.abs((xx - x0) * math.cos(ang) + (yy - y0) * math.sin(ang))
        m = np.clip(1.6 - dd / 1.3, 0, 1) * (al < ln / 2) * 0.5
        rgb = rgb * (1 - m[..., None]) + 0.62 * m[..., None]
    al = a[..., 3]
    edge = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), np.float32) / 255
    al = al * (edge + 0.5 * n2 > 0.72)                                      # nibbled edges
    al = al * ~((xx > w - 150) & (yy < 120) & (xx - (w - 150) + (120 - yy) > 150))   # a torn corner
    np.save(p, np.dstack([rgb ** 2.2, al])[::-1].astype(np.float32))
    return p


STK_ROT = 6.5                # degrees the label is off straight


def env_map():
    p = os.path.join(show.CACHE, "env.npy")
    if os.path.exists(p):
        return p
    h, w = 256, 512
    v, u = np.mgrid[0:h, 0:w]
    lat = ((v + 0.5) / h - 0.5) * math.pi
    lon = (0.5 - (u + 0.5) / w) * 2 * math.pi
    d = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], 2).astype(np.float32)
    e = comp.sky(d)
    e = np.where(d[..., 2:3] < 0, e * 0.3, e)
    rng = np.random.default_rng(4)                                             # the city: a low band of sparks, for the glass and metal to catch
    band = (lat > 0.0) & (lat < 0.06) & (d[..., 1] > 0.3)
    sp = (rng.random((h, w)) < 0.5) & band
    e[sp] += np.array([1.0, 0.7, 0.4]) * rng.uniform(1, 5, (sp.sum(), 1))
    np.save(p, e.astype(np.float32))
    return p


def light_map(P, col, inten, skip):
    x0, x1, y0, y1 = show.DECK
    w, h = int((x1 - x0) * LPM), int((y1 - y0) * LPM)
    out = np.zeros((h, w, 3), np.float32)
    R = 30
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1] / LPM
    for i in np.where((inten > 0.01) & ~skip & (P[:, 2] < show.DECK_Z + 12))[0]:
        hh = P[i, 2] - 0.05 - show.DECK_Z
        cx, cy = (P[i, 0] - x0) * LPM, (y1 - P[i, 1]) * LPM
        ix, iy = int(round(cx)), int(round(cy))
        if ix < R or iy < R or ix >= w - R or iy >= h - R:
            continue
        r2 = (xx - (cx - ix) / LPM) ** 2 + (yy - (cy - iy) / LPM) ** 2 + hh * hh
        k = hh / r2 ** 1.5 * np.clip(1 - np.sqrt(r2) / 3.0, 0, 1)
        k = np.minimum(k, 40.0)
        out[iy - R:iy + R + 1, ix - R:ix + R + 1] += k[..., None] * col[i] * inten[i]
    return out


def main(t, out, mb=True):
    c = comp.Cam(t)
    h = comp.SHUTTER / 2
    ta, tb = max(t - h, 0.0), min(t + h, show.DUR)
    ca, cb = comp.Cam(ta), comp.Cam(tb)
    P, Pa, Pb = show.drone_pos(t), show.drone_pos(ta), show.drone_pos(tb)
    col, inten, standby = show.drone_led(t)
    yaw, up = show.drone_pose(t)
    spin = show.spinning(t)
    dist = np.linalg.norm(P - c.pos, axis=1)
    sel = np.where(dist <= comp.RB)[0]
    sel = sel[np.argsort(dist[sel])]
    lod = np.where(spin[sel], 1, 2)
    hi = (np.arange(len(sel)) < HI_N) & (dist[sel] < HI_R)
    lod[hi & spin[sel]] = 0
    lod[0 == sel] = 0
    lit = [i for i in sel[:40] if inten[i] > 0.01][:LIGHTS]
    if inten[0] > 0.01 and 0 in sel and 0 not in lit:
        lit = [0] + lit[:-1]
    lit = np.array(lit, int)
    real = np.zeros(len(P), bool); real[lit] = True
    deck = bool(c.pos[2] < 60 and show.deck_visible(t))
    dark = show.ambient(t) < 0.5
    lm = light_map(P, col, inten, real) if deck else np.zeros((2, 2, 3), np.float32)
    hs, ha = show.hero_spin(t)
    size = 1 - show.smooth(comp.RB - comp.RB_FADE, comp.RB, dist[sel])
    np.savez(out, t=t, cam_pos=c.pos, cam_tgt=c.tgt, cam_pos_a=ca.pos, cam_tgt_a=ca.tgt, cam_pos_b=cb.pos, cam_tgt_b=cb.tgt,
             vfov=show.VFOV, fstop=c.fstop, focus=c.focus, mb=mb, amb=show.ambient(t), hero_spin=hs, hero_ang=ha, seed=0 if dark else int(round(t * 30)) % 7, roll=c.roll, roll_a=ca.roll, roll_b=cb.roll,
             pos=P[sel], pos_a=Pa[sel], pos_b=Pb[sel], keyed=dist[sel] < 32.0, size=size, yaw=yaw[sel], up=up[sel],
             col=np.hstack([col[sel], inten[sel, None]]), lod=lod,
             fake=~real[sel], l_pos=P[lit] - up[lit] * 0.078, l_up=up[lit], l_col=col[lit] * inten[lit, None],
             deck=deck, deck_rect=np.array(show.DECK), deck_z=show.DECK_Z, deck_png=deck_paint(), env=env_map(), lm=lm,
             led_e=comp.LED_E, sticker=sticker_img(), idx=sel, hero=P[0], hero_dist=dist[0], cam_r=c.r, cam_u=c.u)
    return len(sel), int((lod == 0).sum()), len(lit), deck


if __name__ == "__main__":
    print("state t=%.2f: %d drones for blender (%d detailed, %d lamps), deck %s" % ((float(sys.argv[1]),) + main(float(sys.argv[1]), sys.argv[2])))
