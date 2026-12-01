#!/usr/bin/env python3
"""EVILLE HOLIDAY: 9:16 centre-screen pop-up / logo reveal, in the ROOM lower third's
glowing, grainy look. A wireframe snowflake draws on, snow bursts out, the (e) logo pops
in the middle, EVILLE bounces up letter by letter, HOLIDAY and ALL OF DECEMBER wipe in.

Usage:
  python3 eville_holiday.py [--out DIR] [--grain 0.8] [--preview]

Writes (1080x1920, 24 fps, 5.5 s):
  eville_holiday_alpha.mov   ProRes 4444 with alpha (transparent background)
  eville_holiday_black.mp4   on black with full-frame grain (use Screen/Add blend)
  eville_holiday_still.png   hold frame
"""
import argparse, math, os, shutil, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
FD = os.path.join(REPO, "plugin/Resources/Ui")
LOGO = os.path.join(REPO, "ROOM_Renders_Final/00_Source/eville_logo_white.png")
W, H, FPS, DUR, SS = 1080, 1920, 24, 5.5, 2
OFF = (245, 243, 239); RED = (226, 74, 74); DEEP = (186, 39, 39)
CX, CY, R = W / 2, 800, 300                # snowflake centre and radius

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def seg(t, a, b): return clamp((t - a) / (b - a))
def eo(x): return 1 - (1 - x) ** 3
def eio(x): return x * x * (3 - 2 * x)
def ei(x): return x ** 3
def spring(x, zeta=0.38, freq=1.9):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    w = freq * 2 * math.pi
    return 1 - math.exp(-zeta * w * x) * math.cos(w * math.sqrt(1 - zeta ** 2) * x) * (1 - x ** 6)

def F(weight, size): return ImageFont.truetype(os.path.join(FD, f"Satoshi-{weight}.otf"), size)

# ---------- snowflake geometry (unit radius, centre-relative) ----------
def snowflake_segments():
    """List of (start_r, (x0,y0,x1,y1)) in unit coords; start_r orders the draw-on."""
    segs = []
    for k in range(6):
        a = math.radians(90 + k * 60)
        ux, uy = math.cos(a), -math.sin(a)
        r0, r1 = 0.46, 1.0
        segs.append((r0, (ux * r0, uy * r0, ux * r1, uy * r1)))
        for rb, lb in ((0.62, 0.20), (0.80, 0.14)):          # branches
            bx, by = ux * rb, uy * rb
            for s in (-1, 1):
                b = a + s * math.radians(55)
                segs.append((rb, (bx, by, bx + math.cos(b) * lb, by - math.sin(b) * lb)))
        # small diamond tip
        tx, ty = ux * 1.0, uy * 1.0
        px, py = -uy * 0.035, ux * 0.035
        for (x0, y0, x1, y1) in ((tx - ux * .06 + px, ty - uy * .06 + py, tx + ux * .04, ty + uy * .04),
                                 (tx - ux * .06 - px, ty - uy * .06 - py, tx + ux * .04, ty + uy * .04)):
            segs.append((0.98, (x0, y0, x1, y1)))
    # hexagon ring around the logo
    for k in range(6):
        a0, a1 = math.radians(90 + k * 60), math.radians(150 + k * 60)
        segs.append((0.40, (math.cos(a0) * .46, -math.sin(a0) * .46, math.cos(a1) * .46, -math.sin(a1) * .46)))
    return segs

SEGS = snowflake_segments()

# ---------- snow particles ----------
rngp = np.random.default_rng(5)
NP = 170
P_ANG = rngp.uniform(0, 2 * np.pi, NP)
P_SPD = rngp.uniform(250, 900, NP)
P_SIZE = rngp.uniform(1.4, 4.2, NP)
P_FALL = rngp.uniform(25, 70, NP)
P_PH = rngp.uniform(0, 2 * np.pi, NP)
P_T0 = rngp.uniform(0.45, 0.65, NP)

def particles(t):
    out = []
    for i in range(NP):
        tt = t - P_T0[i]
        if tt <= 0: continue
        k = 2.6
        d = P_SPD[i] * (1 - math.exp(-k * tt)) / k
        x = CX + math.cos(P_ANG[i]) * d + 14 * math.sin(tt * 1.7 + P_PH[i])
        y = CY + math.sin(P_ANG[i]) * d * 1.15 + P_FALL[i] * tt
        tw = 0.65 + 0.35 * math.sin(t * 6 + P_PH[i] * 3)
        a = min(1, tt * 6) * tw * (1 - eio(seg(t, 4.7, 5.4)))
        out.append((x, y, P_SIZE[i], a))
    return out

# ---------- text / logo (built once) ----------
def tracked(s, font, track, fill):
    ws = [font.getlength(c) for c in s]
    tw = sum(ws) + track * (len(s) - 1)
    asc, desc = font.getmetrics()
    im = Image.new("RGBA", (math.ceil(tw) + 8, asc + desc + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im); x = 4
    for c, w in zip(s, ws):
        d.text((x, 4), c, font=font, fill=fill + (255,)); x += w + track
    return im

def letter_images(s, font, track, fill):
    ims, xs, x = [], [], 0.0
    for c in s:
        w = font.getlength(c)
        asc, desc = font.getmetrics()
        im = Image.new("RGBA", (math.ceil(w) + 8, asc + desc + 8), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((4, 4), c, font=font, fill=fill + (255,))
        ims.append(im); xs.append(x); x += w + track
    return ims, xs, x - track

LOGO_IM = None
def logo_im(h):
    global LOGO_IM
    if LOGO_IM is None:
        m = Image.open(LOGO).convert("RGBA").getchannel("A"); m = m.crop(m.getbbox())
        LOGO_IM = m
    m = LOGO_IM
    return m.resize((max(1, round(h * m.width / m.height)), max(1, round(h))), Image.LANCZOS)

EV_IMS, EV_XS, EV_W = letter_images("EVILLE", F("Black", 168), 6, OFF)
HOL = tracked("HOLIDAY", F("Bold", 76), 34, RED)
SUB = tracked("ALL OF DECEMBER", F("Medium", 30), 14, OFF)

def wipe(im, p, soft=0.22):
    a = np.asarray(im, np.float32).copy()
    xs = np.linspace(0, 1, a.shape[1])
    a[..., 3] *= np.clip((p * (1 + soft) - xs) / soft, 0, 1)[None, :]
    return Image.fromarray(a.astype(np.uint8))

# ---------- frame ----------
def blur(a, r):
    return np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255

def render(t):
    out_p = ei(seg(t, 4.75, 5.35))
    draw = eio(seg(t, 0.0, 1.0))
    sc = (0.55 + 0.45 * spring(seg(t, 0.05, 1.25))) * (1 - 0.35 * out_p)
    rot = math.radians(-40 * (1 - eo(seg(t, 0.05, 1.3))) + 6 * t + 160 * out_p)
    fade = 1 - eio(seg(t, 5.0, 5.45))

    big = (W * SS, H * SS)
    lines = Image.new("L", big, 0); dl = ImageDraw.Draw(lines)
    snow = Image.new("L", big, 0); ds = ImageDraw.Draw(snow)
    lw = round(3 * SS)
    cr, sr = math.cos(rot), math.sin(rot)
    def P(x, y):
        X, Y = (x * cr - y * sr) * R * sc, (x * sr + y * cr) * R * sc
        return ((CX + X) * SS, (CY + Y) * SS)
    for r0, (x0, y0, x1, y1) in SEGS:
        # each segment starts drawing when the sweep reaches its radius
        p = clamp((draw * 1.3 - (r0 - 0.40) * 1.2) / 0.3)
        if p <= 0: continue
        dl.line([P(x0, y0), P(x0 + (x1 - x0) * p, y0 + (y1 - y0) * p)], fill=255, width=lw)
    for x, y, s, a in particles(t):
        rr = s * SS
        ds.ellipse([x * SS - rr, y * SS - rr, x * SS + rr, y * SS + rr], fill=int(255 * a))

    L = np.asarray(lines.resize((W, H), Image.LANCZOS), np.float32) / 255
    S = np.asarray(snow.resize((W, H), Image.LANCZOS), np.float32) / 255
    off = np.array(OFF, np.float32) / 255; red = np.array(RED, np.float32) / 255; deep = np.array(DEEP, np.float32) / 255
    breathe = 0.9 + 0.1 * math.sin(t * 2.4)

    img = np.zeros((H, W, 3), np.float32)
    # red core glow behind the flake
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    core = np.exp(-(((xx - CX) ** 2 + (yy - CY) ** 2) / (2 * (R * 0.85 * sc) ** 2)))
    img += core[..., None] * deep * 0.55 * eo(seg(t, 0.1, 0.9)) * breathe
    flash = math.exp(-((t - 1.0) / 0.12) ** 2) * 0.9
    img += np.exp(-(((xx - CX) ** 2 + (yy - CY) ** 2) / (2 * 110 ** 2)))[..., None] * off * flash
    img += (blur(L, 5) * 0.8 + blur(L, 16) * 0.5)[..., None] * (off * 0.5 + red * 0.35)
    img += L[..., None] * off
    img += (S * 0.95 + blur(S, 4) * 0.6)[..., None] * off

    # ----- logo + text -----
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lp = spring(seg(t, 0.9, 1.75), zeta=0.32, freq=2.0) * (1 - out_p)
    if lp > 0.01:
        lh = 150 * lp * sc / max(sc, 1e-3) * (1 - 0.35 * out_p)
        lm = logo_im(lh)
        layer = Image.new("RGBA", lm.size, OFF + (0,)); layer.putalpha(lm)
        txt.alpha_composite(layer, (round(CX - lm.width / 2), round(CY - lm.height / 2)))
    ey = 1160
    x0 = CX - EV_W / 2
    for i, (im, x) in enumerate(zip(EV_IMS, EV_XS)):
        p = spring(seg(t, 1.35 + i * 0.07, 2.25 + i * 0.07), zeta=0.36, freq=1.8)
        po = ei(seg(t, 4.6 + i * 0.03, 5.0 + i * 0.03))
        if p <= 0.001 or po >= 1: continue
        a = np.asarray(im, np.float32).copy(); a[..., 3] *= min(1, p * 1.6) * (1 - po)
        dy = round(70 * (1 - p) + 40 * po)
        txt.alpha_composite(Image.fromarray(a.astype(np.uint8)), (round(x0 + x - 4), ey + dy))
    hp = eo(seg(t, 2.0, 2.7)); ho = ei(seg(t, 4.55, 4.95))
    if hp > 0 and ho < 1:
        txt.alpha_composite(wipe(HOL, hp if ho == 0 else 1 - ho), (round(CX - HOL.width / 2), 1370))
    sp = eo(seg(t, 2.4, 3.1)); so = ei(seg(t, 4.5, 4.9))
    if sp > 0 and so < 1:
        s_ = wipe(SUB, sp if so == 0 else 1 - so)
        a = np.asarray(s_, np.float32).copy(); a[..., 3] *= 0.8
        txt.alpha_composite(Image.fromarray(a.astype(np.uint8)), (round(CX - SUB.width / 2), 1492))
    # red rules either side of ALL OF DECEMBER
    rp = eo(seg(t, 2.5, 3.1)) * (1 - ei(seg(t, 4.5, 4.9)))
    if rp > 0:
        d = ImageDraw.Draw(txt); y = 1492 + SUB.height / 2 - 1; half = SUB.width / 2 + 24
        d.rectangle([CX - half - 60 * rp, y, CX - half, y + 2], fill=RED + (255,))
        d.rectangle([CX + half, y, CX + half + 60 * rp, y + 2], fill=RED + (255,))

    ta = np.asarray(txt, np.float32) / 255
    al = ta[..., 3:4]
    tg = blur(ta[..., 3], 12)[..., None] * 0.5 + blur(ta[..., 3], 34)[..., None] * 0.35
    rgbcol = ta[..., :3]
    img += tg * (off * 0.35 + red * 0.35) * breathe
    img = img * (1 - al) + rgbcol * al
    return img * fade

# ---------- film finish ----------
class Film:
    def __init__(self, grain, seed=9):
        self.g = grain; self.rng = np.random.default_rng(seed)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        self.vig = (1 - 0.4 * np.clip(r - 0.5, 0, None) ** 1.5)[..., None]

    def noise(self):
        co = self.rng.standard_normal((H // 2, W // 2)).astype(np.float32)
        co = np.asarray(Image.fromarray(((co * 40 + 128).clip(0, 255)).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)
        return ((co - 128) / 40 * 0.7 + self.rng.standard_normal((H, W)).astype(np.float32) * 0.45)[..., None]

    def apply(self, img, t, full):
        lum = img.mean(2)
        hal = blur(np.clip(lum - 0.55, 0, 1), 20)
        img = img + hal[..., None] * np.array([0.55, 0.12, 0.08]) * 0.7
        img[..., 0] = np.roll(img[..., 0], 1, 1); img[..., 2] = np.roll(img[..., 2], -1, 1)
        wx = 0.6 * math.sin(t * 7.3) + 0.3 * math.sin(t * 17.1); wy = 0.5 * math.sin(t * 5.9 + 1)
        im8 = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
        img = np.asarray(im8.transform((W, H), Image.AFFINE, (1, 0, wx, 0, 1, wy), resample=Image.BILINEAR), np.float32) / 255
        img *= 1 + 0.02 * math.sin(t * 23.0) * math.sin(t * 3.7)
        img = img / (1 + img * 0.35) * 1.35
        n = self.noise() * self.g
        l = np.clip(img.mean(2, keepdims=True), 0, 1)
        if full:
            img = img * 0.97 + np.array([0.016, 0.012, 0.012])
            img = (img + n * (0.05 + 0.2 * l * (1 - l) * 2.2)) * self.vig
        else:
            img = img + n * (0.03 + 0.2 * l * (1 - l) * 2.2) * (img.max(2, keepdims=True) > 0.01)
        return np.clip(img, 0, 1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "ROOM_Renders_Final/10_Eville_Holiday"))
    ap.add_argument("--grain", type=float, default=0.8)
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    film = Film(a.grain)
    n = int(DUR * FPS)
    frames = [6, 14, 24, 34, 48, 80, 118] if a.preview else range(n)
    tmp = tempfile.mkdtemp()
    for i in frames:
        t = i / FPS
        g = render(t)
        blk = film.apply(g.copy(), t, True)
        Image.fromarray((blk * 255 + 0.5).astype(np.uint8)).save(f"{tmp}/b_{i:04d}.png")
        if a.preview:
            shutil.copy(f"{tmp}/b_{i:04d}.png", os.path.join(a.out, f"preview_{i:04d}.png")); continue
        fg = film.apply(g.copy(), t, False)
        al = np.clip(g.max(2) * 1.6, 0, 1)
        rgb = np.where(al[..., None] > 1e-3, fg / np.maximum(al[..., None], 1e-3), 0)
        Image.fromarray((np.dstack([np.clip(rgb, 0, 1), al]) * 255 + 0.5).astype(np.uint8), "RGBA").save(f"{tmp}/a_{i:04d}.png")
        if i % 24 == 0: print(f"frame {i}/{n}", flush=True)
    if a.preview: return
    shutil.copy(f"{tmp}/b_{80:04d}.png", os.path.join(a.out, "eville_holiday_still.png"))
    ff = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS)]
    subprocess.run(ff + ["-i", f"{tmp}/b_%04d.png", "-c:v", "libx264", "-preset", "slow", "-crf", "22", "-tune", "grain",
                         "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(a.out, "eville_holiday_black.mp4")], check=True)
    subprocess.run(ff + ["-i", f"{tmp}/a_%04d.png", "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le",
                         "-qscale:v", "10", "-vendor", "apl0", os.path.join(a.out, "eville_holiday_alpha.mov")], check=True)
    shutil.rmtree(tmp); print("done:", a.out)

if __name__ == "__main__":
    main()
