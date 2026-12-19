#!/usr/bin/env python3
"""WARP "GET WARP NOW" lower third (16:9), faux-3D and textured, transparent background.

The WARP icon flips in as a thick lime coin, a lime slab hinges down like a sign reading
GET WARP NOW, the plugin's four module cards (Repeat, Feedback, Glide, Echo) fan up behind
it like a deck, and a dark tab slides out underneath with PRODBYEVILLE.COM. It floats, a
sheen sweeps the slab, then it all folds away.

Each object is a textured plane, rotated in 3D and drawn with perspective; depth is a stack
of darker copies behind it (the extrusion).

Usage: python3 warp_get_now.py [--out DIR] [--grain 0.8] [--preview]
Writes warp_get_now_alpha.mov (ProRes 4444), warp_get_now_alpha.webm, warp_get_now_black.mp4
and warp_get_now_still.png.
"""
import argparse, math, os, shutil, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
LOGO = os.path.join(REPO, "ROOM_Renders_Final/00_Source/warp_logo_lime.webp")
FD = os.path.join(REPO, "plugin/Resources/Ui")
W, H, FPS, DUR, SS = 1920, 1080, 24, 7.0, 2

LIME = (200, 255, 30); TEXT = (244, 243, 239); PANEL = (19, 21, 24); CHIP = (35, 38, 43); INK = (24, 24, 26)
CARDS = [  # label, value, fill, label colour, value colour
    ("REPEAT", "1/2", (232, 223, 204), (70, 66, 58), INK),
    ("FEEDBACK", "70", (35, 179, 138), (226, 248, 238), TEXT),
    ("GLIDE", "350", (223, 63, 109), (252, 230, 236), TEXT),
    ("ECHO", "80", (43, 139, 224), (228, 240, 252), TEXT),
]
IX, IY, ISZ = 196, 856, 176          # icon centre and size
SX, SY, SH = 330, 800, 112           # slab left, top, height
FOC = 1500.0                         # focal length (px) for the perspective

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def seg(t, a, b): return clamp((t - a) / (b - a))
def eo(x): return 1 - (1 - x) ** 3
def eio(x): return x * x * (3 - 2 * x)
def ei(x): return x ** 3
def spring(x, zeta=0.4, freq=1.9):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    w = freq * 2 * math.pi
    return 1 - math.exp(-zeta * w * x) * math.cos(w * math.sqrt(1 - zeta ** 2) * x) * (1 - x ** 6)
def F(wt, s): return ImageFont.truetype(os.path.join(FD, f"Satoshi-{wt}.otf"), max(1, round(s)))
def tracked(d, x, y, s, f, fill, tr=0):
    top = f.getbbox("H")[1]
    for c in s:
        d.text((x, y - top), c, font=f, fill=fill); x += f.getlength(c) + tr
    return x
def tw(s, f, tr=0): return sum(f.getlength(c) for c in s) + tr * (len(s) - 1)

# ---------------------------------------------------------------- 3D plane helpers
def rot(rx, ry, rz):
    rx, ry, rz = map(math.radians, (rx, ry, rz))
    X = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
    Y = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
    Z = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
    return Z @ Y @ X

def quad(w, h, ax, ay, R, px, py, z):
    """Screen quad (SS px) of a w x h plane anchored at (ax, ay), rotated by R, pushed back by z."""
    pts = np.array([[-ax, -ay, z], [w - ax, -ay, z], [w - ax, h - ay, z], [-ax, h - ay, z]], float) @ R.T
    s = FOC * SS / (FOC * SS + pts[:, 2])
    return [(px + p[0] * k, py + p[1] * k) for p, k in zip(pts, s)]

def coeffs(dst, src):
    A, b = [], []
    for (dx, dy), (sx, sy) in zip(dst, src):
        A.append([dx, dy, 1, 0, 0, 0, -sx * dx, -sx * dy]); b.append(sx)
        A.append([0, 0, 0, dx, dy, 1, -sy * dx, -sy * dy]); b.append(sy)
    return np.linalg.solve(np.array(A, float), np.array(b, float)).tolist()

def warp(tex, q, canvas):
    xs = [p[0] for p in q]; ys = [p[1] for p in q]
    bx, by = math.floor(min(xs)) - 2, math.floor(min(ys)) - 2
    bw, bh = math.ceil(max(xs)) - bx + 3, math.ceil(max(ys)) - by + 3
    if bw < 2 or bh < 2 or bw > 6 * W * SS: return None
    src = [(0, 0), (tex.width, 0), (tex.width, tex.height), (0, tex.height)]
    try:
        c = coeffs([(x - bx, y - by) for x, y in q], src)
    except np.linalg.LinAlgError:
        return None
    out = tex.transform((bw, bh), Image.PERSPECTIVE, c, Image.BICUBIC)
    canvas.alpha_composite(out, (bx, by))
    return out, (bx, by)

def solid_object(canvas, glow, tex, side, depth, ax, ay, R, px, py, layers=9, glow_col=None):
    """Extruded plane: darker silhouettes stacked behind the textured front face."""
    w, h = tex.size
    a = tex.getchannel("A")
    for k in range(layers, 0, -1):
        z = depth * k / layers
        shade = 0.42 + 0.4 * (1 - k / layers)
        sil = Image.new("RGBA", tex.size, tuple(int(c * shade) for c in side) + (0,)); sil.putalpha(a)
        warp(sil, quad(w, h, ax, ay, R, px, py, z), canvas)
    r = warp(tex, quad(w, h, ax, ay, R, px, py, 0), canvas)
    if r and glow_col:
        out, (bx, by) = r
        glow.paste(glow_col, (bx, by), out.getchannel("A"))

# ---------------------------------------------------------------- textures
_logo = Image.open(LOGO).convert("RGBA")
ICON = _logo.crop((100, 100, 646, 651)).resize((ISZ * SS, ISZ * SS), Image.LANCZOS)

def speckle(d, w, h, fill, n, seed, light=True):
    rng = np.random.default_rng(seed)
    for _ in range(n):
        x, y = rng.uniform(4, w - 4), rng.uniform(4, h - 4); r = rng.uniform(0.6, 1.8) * SS
        c = tuple(int(min(255, ch * 1.12 + 12)) for ch in fill) if light else tuple(int(ch * 0.86) for ch in fill)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (255,))

SLAB_F = F("Black", 70 * SS)
SLAB_W = round(tw("GET WARP NOW", SLAB_F, -1 * SS) / SS + 2 * 40)

def slab_tex(shine):
    w, h = SLAB_W * SS, SH * SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=24 * SS, fill=LIME + (255,))
    speckle(d, w, h, LIME, 260, 7, light=False)
    # top bevel highlight and bottom shade
    d.rounded_rectangle([6 * SS, 4 * SS, w - 6 * SS, 10 * SS], radius=3 * SS, fill=(230, 255, 140, 255))
    tracked(d, 40 * SS, 30 * SS, "GET WARP NOW", SLAB_F, INK, -1 * SS)
    if 0 < shine < 1:                                   # diagonal sheen sweep
        sh = Image.new("L", (w, h), 0); ds = ImageDraw.Draw(sh)
        x0 = -0.3 * w + 1.6 * w * shine
        ds.polygon([(x0, 0), (x0 + 70 * SS, 0), (x0 + 10 * SS, h), (x0 - 60 * SS, h)], fill=150)
        sh = sh.filter(ImageFilter.GaussianBlur(8 * SS))
        sh = Image.fromarray(np.minimum(np.asarray(sh), np.asarray(im.getchannel("A"))))
        im.paste((255, 255, 235), (0, 0), sh)
    return im

def card_tex(i):
    lab, val, fill, lc, vc = CARDS[i]
    w = h = 132 * SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=18 * SS, fill=fill + (255,))
    speckle(d, w, h, fill, 90, 40 + i, light=i > 0)
    tracked(d, 14 * SS, 16 * SS, lab, F("Bold", 14 * SS), lc, 3 * SS)
    tracked(d, 14 * SS, 44 * SS, val, F("Black", 50 * SS), vc, -1 * SS)
    # little knob, like the plugin cards
    cx, cy, r = w - 34 * SS, h - 32 * SS, 20 * SS
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(int(c * 0.82) for c in fill) + (255,))
    d.ellipse([cx - r + 5 * SS, cy - r + 5 * SS, cx + r - 5 * SS, cy + r - 5 * SS], fill=(240, 238, 232, 255) if i == 0 else tuple(min(255, int(c * 1.15)) for c in fill) + (255,))
    d.line([(cx, cy), (cx + 10 * SS, cy - 9 * SS)], fill=INK if i == 0 else (250, 250, 250), width=3 * SS)
    return im
CARD_TEX = [card_tex(i) for i in range(4)]

TAB_F = F("Bold", 22 * SS)
TAB_W = round(tw("PRODBYEVILLE.COM", TAB_F, 6 * SS) / SS + 2 * 24 + 34)
def tab_tex():
    w, h = TAB_W * SS, 54 * SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=16 * SS, fill=PANEL + (255,), outline=CHIP + (255,), width=2 * SS)
    speckle(d, w, h, PANEL, 70, 3)
    x = tracked(d, 24 * SS, 22 * SS, "PRODBYEVILLE.COM", TAB_F, TEXT, 6 * SS)
    ax, ay = x + 12 * SS, 37 * SS                       # arrow ↗ in lime
    d.line([(ax, ay), (ax + 15 * SS, ay - 15 * SS)], fill=LIME, width=3 * SS)
    d.line([(ax + 4 * SS, ay - 15 * SS), (ax + 15 * SS, ay - 15 * SS), (ax + 15 * SS, ay - 4 * SS)], fill=LIME, width=3 * SS, joint="curve")
    return im
TAB = tab_tex()

# ---------------------------------------------------------------- frame
def render(t):
    big = (W * SS, H * SS)
    can = Image.new("RGBA", big, (0, 0, 0, 0))
    glow = Image.new("RGB", big, (0, 0, 0)); dg = ImageDraw.Draw(glow)
    S = SS
    sr = SX + SLAB_W                                    # slab right edge

    # ripple rings from the icon
    for t0 in (0.08, 6.15):
        for j in range(3):
            rp = seg(t, t0 + j * 0.1, t0 + j * 0.1 + 0.8)
            if 0 < rp < 1:
                rr = (80 + 280 * eo(rp)) * S
                c = tuple(int(ch * 0.8 * (1 - rp) ** 1.6) for ch in LIME)
                dg.ellipse([IX * S - rr, IY * S - rr, IX * S + rr, IY * S + rr], outline=c, width=round(4 * S))

    # cards fan up behind the slab (drawn first, so the slab covers their bottoms)
    for i in range(4):
        up = spring(seg(t, 1.15 + i * 0.08, 1.95 + i * 0.08), zeta=0.45)
        down = ei(seg(t, 5.0 + (3 - i) * 0.06, 5.45 + (3 - i) * 0.06))
        p = up * (1 - down)
        if p < 0.01: continue
        cx = SX + 74 + i * 126
        cy = SY + 6 - 88 * p + 3 * math.sin(t * 2.1 + i)
        rz = (-9 + i * 6) * p
        ry = 10 * math.sin(t * 1.3 + i * 0.8)
        rx = 14 * (1 - p)
        solid_object(can, glow, CARD_TEX[i], CARDS[i][2], 14 * S, 66 * S, 66 * S, rot(rx, ry, rz), cx * S, cy * S, layers=6)

    # URL tab slides out from under the slab
    tp = eo(seg(t, 1.25, 1.75)) * (1 - eio(seg(t, 5.2, 5.6)))
    if tp > 0.01:
        ty = SY + SH - 50 + 60 * tp
        R = rot(0, 6 * math.sin(t * 1.3 + 1.0), 0)
        solid_object(can, glow, TAB, PANEL, 8 * S, 0, 0, R, (SX + 22) * S, ty * S, layers=4)

    # slab hinges down from its top edge
    hin = spring(seg(t, 0.45, 1.3), zeta=0.36)
    out = eio(seg(t, 5.45, 6.0))
    if hin > 0.01 and out < 0.999:
        rx = -92 * (1 - hin) - 92 * out
        ry = 5 * math.sin(t * 1.3 + 1.0)
        shine = seg(t, 1.6, 2.3) if t < 3 else seg(t, 3.9, 4.6)
        tex = slab_tex(shine)
        solid_object(can, glow, tex, (110, 150, 10), 20 * S, 0, 0, rot(rx, ry, 0), SX * S, SY * S,
                     layers=10, glow_col=(120, 170, 15))

    # icon: a thick lime coin flipping in
    ia = spring(seg(t, 0.0, 0.9), zeta=0.42) * (1 - ei(seg(t, 6.1, 6.55)))
    if ia > 0.01:
        ry = -200 * (1 - eo(seg(t, 0.0, 1.0))) + 14 * math.sin(t * 1.6) + 110 * ei(seg(t, 6.0, 6.55))
        rx = 7 * math.sin(t * 1.1)
        sc = ia
        tex = ICON if sc > 0.98 else ICON.resize((max(4, round(ICON.width * sc)), max(4, round(ICON.height * sc))), Image.LANCZOS)
        # show the back (darker) when it's facing away
        if math.cos(math.radians(ry)) < 0:
            b = Image.new("RGBA", tex.size, (120, 160, 10, 0)); b.putalpha(tex.getchannel("A")); tex = b
        solid_object(can, glow, tex, (110, 150, 10), 26 * S * sc, tex.width / 2, tex.height / 2,
                     rot(rx, ry, 0), IX * S, IY * S, layers=10, glow_col=(120, 170, 15))

    def down(im): return im.resize((W, H), Image.LANCZOS)
    c = np.asarray(down(can), np.float32) / 255
    solid = c[..., 3]
    rgb = c[..., :3] * solid[..., None]
    gd = down(glow)
    gl = (np.asarray(gd.filter(ImageFilter.GaussianBlur(14)), np.float32) / 255 * 0.45
          + np.asarray(gd.filter(ImageFilter.GaussianBlur(40)), np.float32) / 255 * 0.55)
    rgb = rgb + gl * (1 - solid[..., None] * 0.9)
    return rgb, solid

class Film:
    def __init__(self, grain, seed=37):
        self.g = grain; self.rng = np.random.default_rng(seed); self.solid = None
    def noise(self):
        co = self.rng.standard_normal((H // 2, W // 2)).astype(np.float32)
        co = np.asarray(Image.fromarray(((co * 40 + 128).clip(0, 255)).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)
        return ((co - 128) / 40 * 0.7 + self.rng.standard_normal((H, W)).astype(np.float32) * 0.45)[..., None]
    def apply(self, img, t):
        lum = img.mean(2)
        hal = Image.fromarray((np.clip(lum - 0.6, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(20))
        img = img + (np.asarray(hal, np.float32) / 255)[..., None] * np.array([0.35, 0.45, 0.08]) * 0.4 * (1 - self.solid[..., None] * 0.75)
        wx = 0.5 * math.sin(t * 7.3) + 0.3 * math.sin(t * 17.1); wy = 0.4 * math.sin(t * 5.9 + 1)
        def weave(a):
            im8 = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
            return np.asarray(im8.transform((W, H), Image.AFFINE, (1, 0, wx, 0, 1, wy), resample=Image.BILINEAR), np.float32) / 255
        img = weave(img); sol = weave(self.solid[..., None].repeat(3, 2))[..., 0]
        img *= 1 + 0.02 * math.sin(t * 23.0) * math.sin(t * 3.7)
        img = img / (1 + img * 0.25) * 1.25
        n = self.noise() * self.g
        l = np.clip(img.mean(2, keepdims=True), 0, 1)
        mask = np.clip(np.maximum(img.max(2, keepdims=True) * 6, sol[..., None]), 0, 1)   # grain only on the graphics
        img = img + n * (0.045 + 0.2 * l * (1 - l) * 2.2) * mask
        return np.clip(img, 0, 1), sol

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "ROOM_Renders_Final/14_Warp_Get_Now"))
    ap.add_argument("--grain", type=float, default=0.8)
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    film = Film(a.grain); n = int(DUR * FPS)
    frames = [4, 10, 16, 22, 28, 34, 42, 50, 60, 80, 100, 124, 134, 142, 150] if a.preview else range(n)
    tmp = tempfile.mkdtemp()
    for i in frames:
        t = i / FPS
        g, solid = render(t); film.solid = solid
        fg, sol = film.apply(g, t)
        Image.fromarray((fg * 255 + 0.5).astype(np.uint8)).save(f"{tmp}/b_{i:04d}.png")
        if a.preview:
            shutil.copy(f"{tmp}/b_{i:04d}.png", os.path.join(a.out, f"preview_{i:04d}.png")); continue
        al = np.maximum(np.clip(fg.max(2) * 1.6, 0, 1), np.clip(sol, 0, 1))
        rgb = np.where(al[..., None] > 1e-3, fg / np.maximum(al[..., None], 1e-3), 0)
        Image.fromarray((np.dstack([np.clip(rgb, 0, 1), al]) * 255 + 0.5).astype(np.uint8), "RGBA").save(f"{tmp}/a_{i:04d}.png")
        if i % 24 == 0: print(f"frame {i}/{n}", flush=True)
    if a.preview: return
    shutil.copy(f"{tmp}/a_{80:04d}.png", os.path.join(a.out, "warp_get_now_still.png"))
    ff = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS)]
    subprocess.run(ff + ["-i", f"{tmp}/b_%04d.png", "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-tune", "grain",
                         "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(a.out, "warp_get_now_black.mp4")], check=True)
    subprocess.run(ff + ["-i", f"{tmp}/a_%04d.png", "-c:v", "prores_ks", "-profile:v", "4444", "-qscale:v", "20",
                         "-pix_fmt", "yuva444p10le", "-vendor", "apl0", os.path.join(a.out, "warp_get_now_alpha.mov")], check=True)
    subprocess.run(ff + ["-i", f"{tmp}/a_%04d.png", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "30",
                         "-row-mt", "1", "-auto-alt-ref", "0", os.path.join(a.out, "warp_get_now_alpha.webm")], check=True)
    shutil.rmtree(tmp); print("done:", a.out)

if __name__ == "__main__":
    main()
