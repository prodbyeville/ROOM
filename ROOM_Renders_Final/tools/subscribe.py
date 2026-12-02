#!/usr/bin/env python3
"""Subscribe-to-Eville lower third (16:9) in the ROOM grainy red look.

The profile photo pops in with a red ring drawing around it, a dark bar slides out with
"Eville", a red SUBSCRIBE button appears, a cursor clicks it, it flips to SUBSCRIBED with
a check and the bell rings. Then it all folds back into the avatar.

Usage: python3 subscribe.py [--out DIR] [--grain 0.8] [--preview]
Writes subscribe_black.mp4, subscribe_alpha.mov (ProRes 4444) and subscribe_still.png.
"""
import argparse, math, os, shutil, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
PHOTO = os.path.join(REPO, "ROOM_Renders_Final/00_Source/eville_pfp_photo.jpg")
FD = os.path.join(REPO, "plugin/Resources/Ui")
W, H, FPS, DUR, SS = 1920, 1080, 24, 6.0, 2
OFF = (245, 243, 239); RED = (186, 39, 39); RED_HI = (226, 74, 74); BAR = (14, 13, 13); GREY = (150, 145, 138)

AX, AY, AR = 214, 868, 78          # avatar centre and radius
BAR_H = 128; BAR_X1 = 1110         # bar height and full right edge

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
def F(wt, s): return ImageFont.truetype(os.path.join(FD, f"Satoshi-{wt}.otf"), s)

_ph = Image.open(PHOTO).convert("RGB").crop((240, 380, 1300, 1440))
NAME_F, SUB_F, BTN_F = F("Black", 64), F("Medium", 24), F("Bold", 30)

def tracked(d, x, y, s, f, fill, tr=0):
    top = f.getbbox("H")[1]
    for c in s:
        d.text((x, y - top), c, font=f, fill=fill); x += f.getlength(c) + tr
    return x
def tw(s, f, tr=0): return sum(f.getlength(c) for c in s) + tr * (len(s) - 1)

def bell(d, cx, cy, s, ang, fill):
    """Simple bell icon of size s, rotated by ang (radians) around its top."""
    pts = []
    for k in range(25):                                   # bell body outline
        u = k / 24
        x = -0.5 + u
        y = -0.42 + 0.9 * (abs(x) * 2) ** 3 * 0 + (0.55 * (1 - (1 - abs(x) * 2) ** 0.5) if abs(x) > 0.36 else 0)
        pts.append((x * 0.9, 0.30 if abs(x) > 0.48 else (0.30 if abs(x) > 0.4 else 0.30)))
    body = [(-0.46, 0.28), (-0.34, 0.12), (-0.32, -0.12), (-0.22, -0.32), (0, -0.40), (0.22, -0.32),
            (0.32, -0.12), (0.34, 0.12), (0.46, 0.28)]
    c, s_ = math.cos(ang), math.sin(ang)
    def T(x, y):
        y0 = y + 0.48
        return (cx + (x * c - y0 * s_) * s, cy - 0.48 * s + (x * s_ + y0 * c) * s)
    d.polygon([T(x, y) for x, y in body], fill=fill)
    cl = T(0, 0.40); r = 0.09 * s
    d.ellipse([cl[0] - r, cl[1] - r, cl[0] + r, cl[1] + r], fill=fill)
    tp = T(0, -0.44); r2 = 0.06 * s
    d.ellipse([tp[0] - r2, tp[1] - r2, tp[0] + r2, tp[1] + r2], fill=fill)

def cursor(d, x, y, s, press):
    k = s * (0.9 if press else 1.0)
    pts = [(0, 0), (0, 1.0), (0.26, 0.76), (0.44, 1.12), (0.58, 1.05), (0.40, 0.70), (0.74, 0.70)]
    P = [(x + px * k, y + py * k) for px, py in pts]
    d.polygon(P, fill=(250, 250, 250), outline=(10, 10, 10))
    d.line(P + [P[0]], fill=(10, 10, 10), width=max(2, round(k * 0.06)))

def render(t):
    """Returns (rgb float, solid alpha) pre-finish."""
    big = (W * SS, H * SS)
    img = Image.new("RGB", big, (0, 0, 0)); d = ImageDraw.Draw(img)
    sol = Image.new("L", big, 0); ds = ImageDraw.Draw(sol)
    glow = Image.new("RGB", big, (0, 0, 0)); dg = ImageDraw.Draw(glow)
    S = SS

    out = ei(seg(t, 5.15, 5.55))
    bar_p = eo(seg(t, 0.45, 1.05)) * (1 - eio(seg(t, 4.75, 5.2)))
    av = spring(seg(t, 0.0, 0.8)) * (1 - out)

    # ----- bar (behind the avatar) -----
    if bar_p > 0.002:
        x1 = AX + (BAR_X1 - AX) * bar_p
        box = [AX * S, (AY - BAR_H / 2) * S, x1 * S, (AY + BAR_H / 2) * S]
        d.rounded_rectangle(box, radius=BAR_H / 2 * S, fill=BAR, outline=(60, 30, 30), width=2 * S)
        ds.rounded_rectangle(box, radius=BAR_H / 2 * S, fill=int(235 * min(1, bar_p * 3)))
        clip = Image.new("L", big, 0); ImageDraw.Draw(clip).rounded_rectangle(box, radius=BAR_H / 2 * S, fill=255)
        # contents drawn on a layer, then clipped to the bar
        lay = Image.new("RGB", big, BAR); dl = ImageDraw.Draw(lay)
        nx = AX + AR + 30
        np_ = eo(seg(t, 0.75, 1.25))
        tracked(dl, (nx + 30 * (1 - np_)) * S, (AY - 40) * S, "Eville", F("Black", 64 * S), tuple(int(c * np_ + 14 * (1 - np_)) for c in OFF), -1 * S)
        tracked(dl, (nx + 30 * (1 - np_)) * S, (AY + 22) * S, "PRODBYEVILLE.COM", F("Medium", 22 * S), tuple(int(c * np_ + 14 * (1 - np_)) for c in GREY), 5 * S)
        # button
        bp = spring(seg(t, 1.05, 1.7), zeta=0.45)
        if bp > 0:
            click = 2.45
            pressed = abs(t - click) < 0.08
            subbed = t >= click
            label = "SUBSCRIBED" if subbed else "SUBSCRIBE"
            bw = 300 if subbed else 280
            bh = 66
            bx = BAR_X1 - 40 - bw - 74; by = AY - bh / 2
            sc = bp * (0.93 if pressed else 1.0)
            cx, cy = bx + bw / 2, AY
            rb = [(cx - bw / 2 * sc) * S, (cy - bh / 2 * sc) * S, (cx + bw / 2 * sc) * S, (cy + bh / 2 * sc) * S]
            col = (48, 46, 45) if subbed else RED
            dl.rounded_rectangle(rb, radius=bh / 2 * sc * S, fill=col)
            if not subbed:
                dg.rounded_rectangle(rb, radius=bh / 2 * sc * S, fill=(150, 30, 30))
            f = F("Bold", round(28 * sc * S))
            lw = tw(label, f, 3 * S) + (34 * sc * S if subbed else 0)
            lx = cx * S - lw / 2
            if subbed:                                     # check mark
                ck = 1 - (1 - seg(t, click, click + 0.25)) ** 2
                p0 = (lx, cy * S + 2 * S); p1 = (lx + 9 * sc * S, cy * S + 11 * S * sc); p2 = (lx + 24 * sc * S, cy * S - 9 * S * sc)
                pts = [p0, p1] if ck < 0.4 else [p0, p1, (p1[0] + (p2[0] - p1[0]) * (ck - 0.4) / 0.6, p1[1] + (p2[1] - p1[1]) * (ck - 0.4) / 0.6)]
                dl.line(pts, fill=OFF, width=round(4 * S), joint="curve")
                lx += 34 * sc * S
            tracked(dl, lx, cy * S - 10 * sc * S, label, f, OFF, 3 * S)
            # click ripple
            rp = seg(t, click, click + 0.5)
            if 0 < rp < 1:
                rr = (30 + 160 * eo(rp)) * S
                dg.ellipse([cx * S - rr, cy * S - rr, cx * S + rr, cy * S + rr], outline=tuple(int(c * (1 - rp)) for c in RED_HI), width=round(5 * S))
            # bell
            bxp = BAR_X1 - 40 - 46
            bring = seg(t, click + 0.15, click + 1.0)
            ang = math.sin(bring * math.pi * 6) * 0.45 * (1 - bring) if 0 < bring < 1 else 0
            bcol = OFF if t >= click + 0.15 else GREY
            bell(dl, bxp * S, (AY + 2) * S, 46 * bp * S, ang, bcol)
            if 0 < bring < 1:
                bell(dg, bxp * S, (AY + 2) * S, 46 * S, ang, (200, 60, 50))
        img.paste(lay, (0, 0), clip)
        d = ImageDraw.Draw(img)

    # ----- avatar -----
    if av > 0.01:
        r = AR * av
        ph = _ph.resize((max(2, round(2 * r * S)), max(2, round(2 * r * S))), Image.LANCZOS)
        m = Image.new("L", ph.size, 0); ImageDraw.Draw(m).ellipse([0, 0, ph.width - 1, ph.height - 1], fill=255)
        img.paste(ph, (round((AX - r) * S), round((AY - r) * S)), m)
        ds.ellipse([(AX - r) * S, (AY - r) * S, (AX + r) * S, (AY + r) * S], fill=255)
        # ring draws around
        rp = eo(seg(t, 0.2, 0.9)) * (1 - out)
        if rp > 0:
            rr = r + 9
            bb = [(AX - rr) * S, (AY - rr) * S, (AX + rr) * S, (AY + rr) * S]
            for layer, col in ((d, RED_HI), (dg, (210, 50, 40))):
                layer.arc(bb, -90, -90 + 360 * rp, fill=col, width=round(4 * S))
            ds.arc(bb, -90, -90 + 360 * rp, fill=255, width=round(4 * S))

    # ----- cursor -----
    cp = seg(t, 1.75, 2.4); cl = seg(t, 2.9, 3.5)
    if cp > 0 and cl < 1:
        tx, ty = BAR_X1 - 40 - 280 - 74 + 140 + 24, AY + 8
        sx, sy = tx + 260, ty + 210
        e = eio(cp)
        x = sx + (tx - sx) * e; y = sy + (ty - sy) * e
        x += 160 * eio(cl); y += 140 * eio(cl)
        a_ = 1 - cl
        lay = Image.new("RGBA", big, (0, 0, 0, 0))
        cursor(ImageDraw.Draw(lay), x * S, y * S, 40 * S, abs(t - 2.45) < 0.08)
        if a_ < 1:
            al = np.asarray(lay).copy(); al[..., 3] = (al[..., 3] * a_).astype(np.uint8); lay = Image.fromarray(al)
        img.paste(lay, (0, 0), lay)
        ds.bitmap((0, 0), lay.getchannel("A"), fill=255)

    def down(im): return im.resize((W, H), Image.LANCZOS)
    rgb = np.asarray(down(img), np.float32) / 255
    solid = np.asarray(down(sol), np.float32) / 255
    g = down(glow)
    gl = np.asarray(g.filter(ImageFilter.GaussianBlur(10)), np.float32) / 255 * 0.6 + np.asarray(g.filter(ImageFilter.GaussianBlur(30)), np.float32) / 255 * 0.6
    rgb = rgb + gl
    return rgb, solid

class Film:
    def __init__(self, grain, seed=23):
        self.g = grain; self.rng = np.random.default_rng(seed); self.solid = None
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        self.vig = (1 - 0.38 * np.clip(r - 0.35, 0, None) ** 1.6)[..., None]
    def noise(self):
        co = self.rng.standard_normal((H // 2, W // 2)).astype(np.float32)
        co = np.asarray(Image.fromarray(((co * 40 + 128).clip(0, 255)).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)
        return ((co - 128) / 40 * 0.7 + self.rng.standard_normal((H, W)).astype(np.float32) * 0.45)[..., None]
    def apply(self, img, t, full):
        lum = img.mean(2)
        hal = Image.fromarray((np.clip(lum - 0.55, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(20))
        img = img + (np.asarray(hal, np.float32) / 255)[..., None] * np.array([0.55, 0.12, 0.08]) * 0.6
        if full:
            img[..., 0] = np.roll(img[..., 0], 1, 1); img[..., 2] = np.roll(img[..., 2], -1, 1)
        wx = 0.5 * math.sin(t * 7.3) + 0.3 * math.sin(t * 17.1); wy = 0.4 * math.sin(t * 5.9 + 1)
        im8 = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
        img = np.asarray(im8.transform((W, H), Image.AFFINE, (1, 0, wx, 0, 1, wy), resample=Image.BILINEAR), np.float32) / 255
        img *= 1 + 0.02 * math.sin(t * 23.0) * math.sin(t * 3.7)
        img = img / (1 + img * 0.3) * 1.3
        n = self.noise() * self.g
        l = np.clip(img.mean(2, keepdims=True), 0, 1)
        if full:
            img = img * 0.97 + np.array([0.016, 0.012, 0.012])
            img = (img + n * (0.05 + 0.2 * l * (1 - l) * 2.2)) * self.vig
        else:
            mask = (img.max(2, keepdims=True) > 0.01) | (self.solid[..., None] > 0)
            img = img + n * (0.04 + 0.2 * l * (1 - l) * 2.2) * mask
        return np.clip(img, 0, 1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "ROOM_Renders_Final/12_Subscribe"))
    ap.add_argument("--grain", type=float, default=0.8)
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    film = Film(a.grain); n = int(DUR * FPS)
    frames = [6, 14, 24, 34, 50, 58, 62, 70, 96, 128] if a.preview else range(n)
    tmp = tempfile.mkdtemp()
    for i in frames:
        t = i / FPS
        g, solid = render(t); film.solid = solid
        blk = film.apply(g.copy(), t, True)
        Image.fromarray((blk * 255 + 0.5).astype(np.uint8)).save(f"{tmp}/b_{i:04d}.png")
        if a.preview:
            shutil.copy(f"{tmp}/b_{i:04d}.png", os.path.join(a.out, f"preview_{i:04d}.png")); continue
        fg = film.apply(g.copy(), t, False)
        al = np.maximum(np.clip(g.max(2) * 1.6, 0, 1), solid)
        rgb = np.where(solid[..., None] > 0.5, fg, np.where(al[..., None] > 1e-3, fg / np.maximum(al[..., None], 1e-3), 0))
        Image.fromarray((np.dstack([np.clip(rgb, 0, 1), al]) * 255 + 0.5).astype(np.uint8), "RGBA").save(f"{tmp}/a_{i:04d}.png")
        if i % 24 == 0: print(f"frame {i}/{n}", flush=True)
    if a.preview: return
    shutil.copy(f"{tmp}/b_{96:04d}.png", os.path.join(a.out, "subscribe_still.png"))
    ff = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS)]
    subprocess.run(ff + ["-i", f"{tmp}/b_%04d.png", "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-tune", "grain",
                         "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(a.out, "subscribe_black.mp4")], check=True)
    subprocess.run(ff + ["-i", f"{tmp}/a_%04d.png", "-c:v", "prores_ks", "-profile:v", "4444", "-qscale:v", "13",
                         "-pix_fmt", "yuva444p10le", "-vendor", "apl0", os.path.join(a.out, "subscribe_alpha.mov")], check=True)
    shutil.rmtree(tmp); print("done:", a.out)

if __name__ == "__main__":
    main()
