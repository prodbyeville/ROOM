#!/usr/bin/env python3
"""WARP "free until Dec 20" lower third (16:9) with a live-looking countdown.

The WARP icon spins in with lime ripples, the wordmark melts into place with a wobble,
then the wordmark warps away and a panel slides out of the icon with four coloured
cards (DAYS / HRS / MIN / SEC in the plugin's card colours). The timer ticks down,
rolling 07:00:00:00 over to 06:23:59:59, then everything folds back into the icon.

Black background, grain only on the graphics.
Usage: python3 warp_lower_third.py [--out DIR] [--grain 0.8] [--preview]
Writes warp_black.mp4, warp_alpha.mov (ProRes 4444) and warp_still.png.
"""
import argparse, math, os, shutil, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
LOGO = os.path.join(REPO, "ROOM_Renders_Final/00_Source/warp_logo_lime.webp")
FD = os.path.join(REPO, "plugin/Resources/Ui")
W, H, FPS, DUR, SS = 1920, 1080, 24, 9.5, 2

LIME = (200, 255, 30); TEXT = (244, 243, 239); PANEL = (19, 21, 24); CHIP = (35, 38, 43)
INK = (28, 28, 30); GREY = (150, 152, 158)
CARDS = [  # label, fill, glow, label colour, number colour
    ("DAYS", (232, 223, 204), (232, 207, 138), (60, 58, 52), INK),
    ("HRS", (35, 179, 138), (31, 208, 143), (226, 248, 238), TEXT),
    ("MIN", (223, 63, 109), (240, 48, 106), (252, 230, 236), TEXT),
    ("SEC", (43, 139, 224), (31, 134, 255), (228, 240, 252), TEXT),
]

IX, IY = 190, 868                     # icon centre
PX0, PY0, PY1 = 292, 783, 953         # panel box (right edge derived below)
CW, CH, CG = 136, 136, 14             # card size and gap
TICKS = [4.0, 5.0, 6.0, 7.0, 8.0]
START = 7 * 86400 + 2                 # 07d 00:00:02, rolls to 06d 23:59:59 at the third tick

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

CX0 = round(PX0 + 40 + ImageFont.truetype(os.path.join(FD, "Satoshi-Black.otf"), 50).getlength("GET WARP NOW") + 34)
PX1 = CX0 + 4 * CW + 3 * CG + 18

_logo = Image.open(LOGO).convert("RGBA")
ICON = _logo.crop((100, 100, 646, 651))
WORD = _logo.crop((690, 206, 1900, 587))

def tracked(d, x, y, s, f, fill, tr=0):
    top = f.getbbox("H")[1]
    for c in s:
        d.text((x, y - top), c, font=f, fill=fill); x += f.getlength(c) + tr
    return x
def tw(s, f, tr=0): return sum(f.getlength(c) for c in s) + tr * (len(s) - 1)

def displace(im, amp_x, amp_y, freq, phase):
    """Sine wobble: rows shift sideways, columns shift up/down (bilinear)."""
    a = np.asarray(im, np.float32); h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sx = xx + amp_x * np.sin(yy / h * freq * 2 * math.pi + phase)
    sy = yy + amp_y * np.sin(xx / w * freq * 2 * math.pi + phase * 1.3)
    x0 = np.floor(sx).astype(int); y0 = np.floor(sy).astype(int); fx = (sx - x0)[..., None]; fy = (sy - y0)[..., None]
    def at(y, x):
        ok = ((x >= 0) & (x < w) & (y >= 0) & (y < h))[..., None]
        return np.where(ok, a[np.clip(y, 0, h - 1), np.clip(x, 0, w - 1)], 0)
    o = (at(y0, x0) * (1 - fx) + at(y0, x0 + 1) * fx) * (1 - fy) + (at(y0 + 1, x0) * (1 - fx) + at(y0 + 1, x0 + 1) * fx) * fy
    return Image.fromarray(np.clip(o, 0, 255).astype(np.uint8), "RGBA")

def fade(im, a):
    if a >= 1: return im
    arr = np.asarray(im).copy(); arr[..., 3] = (arr[..., 3] * clamp(a)).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")

def paste_c(canvas, im, cx, cy):
    canvas.alpha_composite(im, (round(cx - im.width / 2), round(cy - im.height / 2)))

def value_at(t):
    return START - sum(1 for k in TICKS if t >= k)
def units(v): return [v // 86400, v // 3600 % 24, v // 60 % 60, v % 60]
def last_change(t, i):
    cur = units(value_at(t))[i]; lc, prev = None, None
    for k in TICKS:
        if t >= k and units(value_at(k - 1e-3))[i] != units(value_at(k))[i]: lc = k
    return lc

def card(t, i):
    """One card as RGBA at SS, number rolling when it changes."""
    S = SS; lab, fill, _, lc, nc = CARDS[i]
    im = Image.new("RGBA", (CW * S, CH * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, CW * S - 1, CH * S - 1], radius=20 * S, fill=fill + (255,))
    # paper speckle, like the plugin cards
    rng = np.random.default_rng(100 + i)
    for _ in range(60):
        x, y = rng.uniform(8, CW - 8) * S, rng.uniform(8, CH - 8) * S; r = rng.uniform(0.6, 1.6) * S
        c = tuple(int(min(255, ch * 1.12 + 10)) for ch in fill) if i else tuple(int(ch * 0.9) for ch in fill)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (255,))
    tracked(d, 16 * S, 18 * S, lab, F("Bold", 17 * S), lc, 4 * S)
    nf = F("Black", 72 * S)
    v = units(value_at(t))[i]; k = last_change(t, i)
    num = Image.new("RGBA", im.size, (0, 0, 0, 0)); dn = ImageDraw.Draw(num)
    base_y = 58 * S
    if k is not None and t < k + 0.4:
        p = eo(seg(t, k, k + 0.4)); old = units(value_at(k - 1e-3))[i]
        tracked(dn, 14 * S, base_y - 70 * S * p, f"{old:02d}", nf, nc, -1 * S)
        tracked(dn, 14 * S, base_y + 70 * S * (1 - p), f"{v:02d}", nf, nc, -1 * S)
    else:
        tracked(dn, 14 * S, base_y, f"{v:02d}", nf, nc, -1 * S)
    clip = Image.new("L", im.size, 0); ImageDraw.Draw(clip).rounded_rectangle([0, 46 * S, CW * S, CH * S - 6 * S], radius=10 * S, fill=255)
    im.paste(num, (0, 0), Image.fromarray(np.minimum(np.asarray(num)[..., 3], np.asarray(clip)).astype(np.uint8)))
    bump = 0.0 if k is None else math.sin(seg(t, k, k + 0.3) * math.pi) * 0.05
    return im, bump

def render(t):
    """Returns (rgb float, solid alpha) pre-finish."""
    S = SS; big = (W * S, H * S)
    can = Image.new("RGBA", big, (0, 0, 0, 0)); d = ImageDraw.Draw(can)
    glow = Image.new("RGB", big, (0, 0, 0)); dg = ImageDraw.Draw(glow)

    out = seg(t, 8.45, 9.25)                                  # outro progress
    panel = eo(seg(t, 2.95, 3.55)) * (1 - eio(seg(t, 8.6, 9.05)))

    # ---------- ripple rings from the icon (intro, transition, outro) ----------
    for t0, n, col in ((0.05, 3, LIME), (2.85, 2, LIME), (8.95, 3, LIME)):
        for j in range(n):
            rp = seg(t, t0 + j * 0.11, t0 + j * 0.11 + 0.75)
            if 0 < rp < 1:
                rr = (70 + 260 * eo(rp)) * S
                c = tuple(int(ch * (1 - rp) ** 1.5) for ch in col)
                dg.ellipse([IX * S - rr, IY * S - rr, IX * S + rr, IY * S + rr], outline=c, width=round(4 * S))

    # ---------- panel with countdown ----------
    if panel > 0.002:
        x1 = PX0 + (PX1 - PX0) * panel
        box = [PX0 * S, PY0 * S, x1 * S, PY1 * S]
        d.rounded_rectangle(box, radius=22 * S, fill=PANEL + (255,), outline=CHIP + (255,), width=2 * S)
        lay = Image.new("RGBA", big, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
        # lime stripe on the left edge, like the Advanced panel
        dl.rounded_rectangle([(PX0 + 10) * S, (PY0 + 22) * S, (PX0 + 16) * S, (PY1 - 22) * S], radius=3 * S, fill=LIME + (255,))
        dg.rounded_rectangle([(PX0 + 10) * S, (PY0 + 22) * S, (PX0 + 16) * S, (PY1 - 22) * S], radius=3 * S, fill=(120, 160, 10))
        # text column
        tx = PX0 + 40
        for k, (s, f, col, tr, y, t0) in enumerate((
                ("FREE UNTIL DEC 20", F("Bold", 21 * S), LIME, 4 * S, PY0 + 30, 3.25),
                ("GET WARP NOW", F("Black", 50 * S), TEXT, 0, PY0 + 66, 3.35),
                ("PRODBYEVILLE.COM", F("Medium", 18 * S), GREY, 5 * S, PY0 + 132, 3.45))):
            p = eo(seg(t, t0, t0 + 0.45))
            if p > 0:
                lay2 = Image.new("RGBA", big, (0, 0, 0, 0))
                tracked(ImageDraw.Draw(lay2), (tx - 24 * (1 - p)) * S, y * S, s, f, col, tr)
                lay.alpha_composite(fade(lay2, p))
                if k == 0:
                    tracked(dg, (tx - 24 * (1 - p)) * S, y * S, s, f, tuple(int(c * 0.35 * p) for c in LIME), tr)
        # cards
        for i in range(4):
            sp = spring(seg(t, 3.35 + i * 0.09, 4.05 + i * 0.09), zeta=0.42)
            so = 1 - ei(seg(t, 8.45 + (3 - i) * 0.05, 8.75 + (3 - i) * 0.05))
            sc = sp * so
            if sc < 0.01: continue
            im, bump = card(t, i)
            sc *= 1 + bump
            im = im.resize((max(2, round(im.width * sc)), max(2, round(im.height * sc))), Image.LANCZOS)
            cx = CX0 + i * (CW + CG) + CW / 2; cy = IY
            paste_c(lay, im, cx * S, cy * S)
            gx, gy = CW / 2 * sc * 0.92, CH / 2 * sc * 0.92
            g = tuple(int(c * 0.55 * min(1, sc)) for c in CARDS[i][2])
            dg.rounded_rectangle([(cx - gx) * S, (cy - gy + 10) * S, (cx + gx) * S, (cy + gy + 10) * S], radius=20 * S, fill=g)
        clip = Image.new("L", big, 0); ImageDraw.Draw(clip).rounded_rectangle(box, radius=22 * S, fill=255)
        la = np.asarray(lay).copy(); la[..., 3] = np.minimum(la[..., 3], np.asarray(clip)); can.alpha_composite(Image.fromarray(la, "RGBA"))

    # ---------- wordmark + tagline (intro), warps away at the transition ----------
    wi = seg(t, 0.35, 1.25); wo = seg(t, 2.55, 3.05)
    if wi > 0 and wo < 1:
        hgt = 112 * S
        sq = 1 - eio(wo)                                           # squash toward the icon
        wim = WORD.resize((max(2, round(WORD.width * hgt / WORD.height * (0.25 + 0.75 * sq))), hgt), Image.LANCZOS)
        amp = (26 * (1 - eo(wi)) + 30 * eio(wo)) * S
        if amp > 0.3:
            wim = displace(wim, amp, amp * 0.6, 1.6, t * 9)
        wim = fade(wim, eo(seg(t, 0.35, 0.7)) * (1 - eio(wo)))
        wx = 302 * S + (1 - eo(wi)) * 40 * S - (1 - sq) * 60 * S
        can.alpha_composite(wim, (round(wx), round(850 * S - hgt / 2)))
        g = wim.getchannel("A").point(lambda a: a * 0.4)
        glow.paste((150, 200, 20), (round(wx), round(850 * S - hgt / 2)), g)
        # tagline
        tp = eo(seg(t, 1.0, 1.5)) * (1 - eio(seg(t, 2.45, 2.8)))
        if tp > 0:
            lay2 = Image.new("RGBA", big, (0, 0, 0, 0)); d2 = ImageDraw.Draw(lay2)
            f = F("Bold", 22 * S)
            x = tracked(d2, 306 * S, 932 * S, "GET WARP NOW", f, TEXT, 6 * S)
            d2.ellipse([x + 14 * S, 940 * S, x + 22 * S, 948 * S], fill=LIME)
            tracked(d2, x + 36 * S, 932 * S, "FREE UNTIL DEC 20", f, LIME, 6 * S)
            can.alpha_composite(fade(lay2, tp))

    # ---------- icon ----------
    ia = spring(seg(t, 0.0, 0.85), zeta=0.38) * (1 - ei(seg(t, 9.0, 9.35)))
    if ia > 0.01:
        size = 172 - 22 * eio(seg(t, 2.7, 3.3)) + 22 * eio(seg(t, 8.5, 8.95))
        rot = -140 * (1 - eo(seg(t, 0.0, 0.9))) - 360 * eio(seg(t, 2.7, 3.4)) + 300 * ei(seg(t, 8.9, 9.35))
        wob = (14 * (1 - eo(seg(t, 0.0, 1.1))) + 12 * math.sin(seg(t, 2.7, 3.4) * math.pi)
               + 16 * seg(t, 8.8, 9.35)) * S
        s = max(4, round(size * ia * S))
        im = ICON.resize((s, s), Image.LANCZOS)
        if wob > 0.3: im = displace(im, wob, wob, 1.3, t * 11)
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
        paste_c(can, im, IX * S, IY * S)
        g = Image.new("RGBA", im.size, (150, 200, 20, 0)); g.putalpha(im.getchannel("A").point(lambda a: a * 0.55))
        glow.paste((150, 200, 20), (round(IX * S - im.width / 2), round(IY * S - im.height / 2)), g.getchannel("A"))

    def down(im): return im.resize((W, H), Image.LANCZOS)
    c = np.asarray(down(can), np.float32) / 255
    solid = c[..., 3]
    rgb = c[..., :3] * solid[..., None]
    gd = down(glow)
    gl = (np.asarray(gd.filter(ImageFilter.GaussianBlur(12)), np.float32) / 255 * 0.55
          + np.asarray(gd.filter(ImageFilter.GaussianBlur(36)), np.float32) / 255 * 0.6)
    rgb = rgb + gl * (1 - solid[..., None] * 0.85)
    return rgb, solid

class Film:
    def __init__(self, grain, seed=31):
        self.g = grain; self.rng = np.random.default_rng(seed); self.solid = None
    def noise(self):
        co = self.rng.standard_normal((H // 2, W // 2)).astype(np.float32)
        co = np.asarray(Image.fromarray(((co * 40 + 128).clip(0, 255)).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)
        return ((co - 128) / 40 * 0.7 + self.rng.standard_normal((H, W)).astype(np.float32) * 0.45)[..., None]
    def apply(self, img, t):
        lum = img.mean(2)
        hal = Image.fromarray((np.clip(lum - 0.6, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(20))
        img = img + (np.asarray(hal, np.float32) / 255)[..., None] * np.array([0.35, 0.45, 0.08]) * 0.45 * (1 - self.solid[..., None] * 0.7)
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
    ap.add_argument("--out", default=os.path.join(REPO, "ROOM_Renders_Final/13_Warp_Lower_Third"))
    ap.add_argument("--grain", type=float, default=0.8)
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    film = Film(a.grain); n = int(DUR * FPS)
    frames = [5, 12, 22, 40, 64, 70, 76, 86, 100, 145, 150, 170, 205, 214, 222] if a.preview else range(n)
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
    shutil.copy(f"{tmp}/b_{150:04d}.png", os.path.join(a.out, "warp_still.png"))
    ff = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS)]
    subprocess.run(ff + ["-i", f"{tmp}/b_%04d.png", "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-tune", "grain",
                         "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(a.out, "warp_black.mp4")], check=True)
    subprocess.run(ff + ["-i", f"{tmp}/a_%04d.png", "-c:v", "prores_ks", "-profile:v", "4444", "-qscale:v", "13",
                         "-pix_fmt", "yuva444p10le", "-vendor", "apl0", os.path.join(a.out, "warp_alpha.mov")], check=True)
    shutil.rmtree(tmp); print("done:", a.out)

if __name__ == "__main__":
    main()
