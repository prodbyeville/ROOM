#!/usr/bin/env python3
"""The Art of Texture: chapter title reveals (16:9), 2D, textured, glowy and grainy.

Centred: a big lime chapter number, the chapter title in off-white, a thin rule and
THE ART OF TEXTURE in small tracked caps. The number punches in out of a blur, the title
rises in letter by letter with a flicker, the rule draws out from the centre, the small
line settles its tracking, then the whole block blurs away. Letters are filled with a
distressed print texture (speckle and worn holes), so they read like ink, not vector.

Usage: python3 aot_titles.py [CHAPTER ...] [--all] [--out DIR] [--preview]
Writes aot_NN_alpha.mov (ProRes 4444), aot_NN_black.mp4 and aot_NN_still.png per chapter.
"""
import argparse, math, os, shutil, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
FD = os.path.join(REPO, "plugin/Resources/Ui")
W, H, FPS, DUR, SS = 1920, 1080, 24, 4.5, 2

CHAPTERS = [
    "Delay Automation Texture",
    "Layer and Effect",
    "Melodyne Texture Loop",
    "Variations of One Shots",
    "Record Speakers / Re-Mic",
    "The OG Method",
    "Best Plugins for Texture",
]
LIME = (200, 255, 30); TEXT = (244, 243, 239); GREY = (170, 170, 164)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def seg(t, a, b): return clamp((t - a) / (b - a))
def eo(x): return 1 - (1 - x) ** 3
def eio(x): return x * x * (3 - 2 * x)
def ei(x): return x ** 3
def spring(x, zeta=0.45, freq=1.7):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    w = freq * 2 * math.pi
    return 1 - math.exp(-zeta * w * x) * math.cos(w * math.sqrt(1 - zeta ** 2) * x) * (1 - x ** 6)
def F(wt, s): return ImageFont.truetype(os.path.join(FD, f"Satoshi-{wt}.otf"), max(1, round(s)))

def distress(mask, seed, holes=0.10, speck=0.22):
    """Ink texture: tonal variation inside the letters plus small worn-away holes."""
    rng = np.random.default_rng(seed)
    h, w = mask.shape
    co = rng.standard_normal((h // 6 + 1, w // 6 + 1)).astype(np.float32)
    co = np.asarray(Image.fromarray(((co * 40 + 128).clip(0, 255)).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
    fine = rng.random((h, w)).astype(np.float32)
    tone = 0.86 + 0.14 * co - speck * (fine > 0.93)
    a = mask * np.where((co < 0.5 - holes * 2.2) & (fine > 0.35), 0.15, 1.0)
    return tone, a

class Block:
    """One chapter's text, laid out once at SS; frames just move and fade its parts."""
    def __init__(self, n):
        S = SS
        self.num = f"{n:02d}"
        self.title = CHAPTERS[n - 1].upper()
        self.nf = F("Black", 210 * S)
        size = 92
        while F("Black", size * S).getlength(self.title) > 1600 * S: size -= 4
        self.tf = F("Black", size * S)
        self.sf = F("Bold", 24 * S)
        self.cy_num, self.cy_title, self.cy_rule, self.cy_small = 420, 600, 690, 740
        # each letter of the title as its own textured sprite
        self.letters = []
        x = W * S / 2 - self.tf.getlength(self.title) / 2
        for k, c in enumerate(self.title):
            adv = self.tf.getlength(c)
            if c.strip():
                self.letters.append((k, x, self.sprite(c, self.tf, TEXT, 100 + k)))
            x += adv
        self.number = self.sprite(self.num, self.nf, LIME, 7, holes=0.12)

    def sprite(self, s, f, col, seed, holes=0.09):
        l, t, r, b = f.getbbox(s)
        pad = 4 * SS
        m = Image.new("L", (r - l + 2 * pad, b - t + 2 * pad), 0)
        ImageDraw.Draw(m).text((pad - l, pad - t), s, font=f, fill=255)
        mask = np.asarray(m, np.float32) / 255
        tone, a = distress(mask, seed, holes)
        rgb = np.dstack([np.full_like(mask, c / 255) for c in col]) * tone[..., None]
        im = Image.fromarray((np.dstack([np.clip(rgb, 0, 1), a]) * 255).astype(np.uint8), "RGBA")
        return im, (l - pad, t - pad)

def fade(im, a):
    if a >= 0.999: return im
    arr = np.asarray(im).copy(); arr[..., 3] = (arr[..., 3] * clamp(a)).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")

def render(B, t):
    S = SS; big = (W * S, H * S)
    can = Image.new("RGBA", big, (0, 0, 0, 0)); d = ImageDraw.Draw(can)
    out = eio(seg(t, 3.55, 4.2))                       # exit
    lift = -18 * out

    # number: punches in out of a blur, with a flicker
    np_ = spring(seg(t, 0.0, 0.8))
    if np_ > 0.01:
        (im, (ox, oy)) = B.number
        sc = (1.35 - 0.35 * np_) * (1 + 0.06 * out)
        im2 = im.resize((max(2, round(im.width * sc)), max(2, round(im.height * sc))), Image.LANCZOS)
        blur = 10 * (1 - eo(seg(t, 0.0, 0.5))) + 14 * out
        if blur > 0.3: im2 = im2.filter(ImageFilter.GaussianBlur(blur * S))
        flick = 1.0 if t > 0.45 else (0.35 if int(t * 40) % 3 == 0 else 1.0)
        a = clamp(seg(t, 0.0, 0.25) * flick) * (1 - out)
        w0 = B.nf.getlength(B.num)
        cx = W * S / 2 + (ox + im.width / 2 - w0 / 2) * sc
        can.alpha_composite(fade(im2, a), (round(cx - im2.width / 2), round((B.cy_num + lift) * S - im2.height / 2)))

    # title: letters rise in one by one
    n = len(B.letters)
    for j, (k, x, (im, (ox, oy))) in enumerate(B.letters):
        t0 = 0.35 + j * (0.55 / max(1, n - 1))
        p = eo(seg(t, t0, t0 + 0.45))
        if p <= 0: continue
        flick = 1.0 if t > t0 + 0.2 else (0.3 if (int(t * 48) + j) % 4 == 0 else 1.0)
        a = p * flick * (1 - out)
        im2 = im
        blur = 6 * (1 - p) + 10 * out
        if blur > 0.3: im2 = im.filter(ImageFilter.GaussianBlur(blur * S))
        y = (B.cy_title + 26 * (1 - p) + lift) * S - B.tf.getbbox("H")[3] / 2
        can.alpha_composite(fade(im2, a), (round(x + ox), round(y + oy)))

    # rule draws out from the centre
    rp = eo(seg(t, 0.85, 1.45)) * (1 - out)
    if rp > 0.01:
        half = 170 * rp * S; y = (B.cy_rule + lift) * S
        d.rounded_rectangle([W * S / 2 - half, y - 1.5 * S, W * S / 2 + half, y + 1.5 * S], radius=2 * S,
                            fill=LIME + (int(255 * min(1, rp * 1.5)),))

    # THE ART OF TEXTURE: tracking settles
    sp = eo(seg(t, 1.0, 1.7))
    if sp > 0.01:
        tr = (10 + 22 * (1 - sp)) * S
        s = "THE ART OF TEXTURE"
        lay = Image.new("RGBA", big, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
        wtot = sum(B.sf.getlength(c) for c in s) + tr * (len(s) - 1)
        x = W * S / 2 - wtot / 2; top = B.sf.getbbox("H")[1]
        for c in s:
            dl.text((x, (B.cy_small + lift) * S - top), c, font=B.sf, fill=GREY); x += B.sf.getlength(c) + tr
        if out > 0.01: lay = lay.filter(ImageFilter.GaussianBlur(8 * out * S))
        can.alpha_composite(fade(lay, sp * (1 - out)))

    small = can.resize((W, H), Image.LANCZOS)
    c = np.asarray(small, np.float32) / 255
    solid = c[..., 3]
    rgb = c[..., :3] * solid[..., None]
    # glow: lime around the number and rule, a soft white bloom around the title
    gl = (np.asarray(small.filter(ImageFilter.GaussianBlur(10)), np.float32) / 255 * 0.55
          + np.asarray(small.filter(ImageFilter.GaussianBlur(34)), np.float32) / 255 * 0.6)
    glow = gl[..., :3] * gl[..., 3:4]
    rgb = rgb + glow * (1 - solid[..., None] * 0.8)
    return rgb, solid

class Film:
    def __init__(self, grain, seed=41):
        self.g = grain; self.rng = np.random.default_rng(seed); self.solid = None
    def noise(self):
        co = self.rng.standard_normal((H // 2, W // 2)).astype(np.float32)
        co = np.asarray(Image.fromarray(((co * 40 + 128).clip(0, 255)).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)
        return ((co - 128) / 40 * 0.7 + self.rng.standard_normal((H, W)).astype(np.float32) * 0.45)[..., None]
    def apply(self, img, t):
        lum = img.mean(2)
        hal = Image.fromarray((np.clip(lum - 0.55, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(18))
        img = img + (np.asarray(hal, np.float32) / 255)[..., None] * np.array([0.42, 0.48, 0.16]) * 0.45
        wx = 0.5 * math.sin(t * 7.3) + 0.3 * math.sin(t * 17.1); wy = 0.4 * math.sin(t * 5.9 + 1)
        def weave(a):
            im8 = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
            return np.asarray(im8.transform((W, H), Image.AFFINE, (1, 0, wx, 0, 1, wy), resample=Image.BILINEAR), np.float32) / 255
        img = weave(img); sol = weave(self.solid[..., None].repeat(3, 2))[..., 0]
        img *= 1 + 0.03 * math.sin(t * 23.0) * math.sin(t * 3.7)
        img = img / (1 + img * 0.25) * 1.25
        n = self.noise() * self.g
        l = np.clip(img.mean(2, keepdims=True), 0, 1)
        mask = np.clip(np.maximum(img.max(2, keepdims=True) * 6, sol[..., None]), 0, 1)   # grain only on the graphics
        img = img + n * (0.05 + 0.22 * l * (1 - l) * 2.2) * mask
        return np.clip(img, 0, 1), sol

def build(n, out_dir, grain, preview):
    B = Block(n); film = Film(grain, seed=41 + n)
    frames = [3, 8, 14, 20, 26, 34, 44, 60, 84, 90, 96, 102] if preview else range(int(DUR * FPS))
    tmp = tempfile.mkdtemp(); tag = f"aot_{n:02d}"
    for i in frames:
        t = i / FPS
        g, solid = render(B, t); film.solid = solid
        fg, sol = film.apply(g, t)
        Image.fromarray((fg * 255 + 0.5).astype(np.uint8)).save(f"{tmp}/b_{i:04d}.png")
        if preview:
            shutil.copy(f"{tmp}/b_{i:04d}.png", os.path.join(out_dir, f"preview_{tag}_{i:04d}.png")); continue
        al = np.maximum(np.clip(fg.max(2) * 1.6, 0, 1), np.clip(sol, 0, 1))
        rgb = np.where(al[..., None] > 1e-3, fg / np.maximum(al[..., None], 1e-3), 0)
        Image.fromarray((np.dstack([np.clip(rgb, 0, 1), al]) * 255 + 0.5).astype(np.uint8), "RGBA").save(f"{tmp}/a_{i:04d}.png")
    if preview: return
    shutil.copy(f"{tmp}/b_{60:04d}.png", os.path.join(out_dir, f"{tag}_still.png"))
    ff = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS)]
    subprocess.run(ff + ["-i", f"{tmp}/b_%04d.png", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-tune", "grain",
                         "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(out_dir, f"{tag}_black.mp4")], check=True)
    subprocess.run(ff + ["-i", f"{tmp}/a_%04d.png", "-c:v", "prores_ks", "-profile:v", "4444", "-qscale:v", "20",
                         "-pix_fmt", "yuva444p10le", "-vendor", "apl0", os.path.join(out_dir, f"{tag}_alpha.mov")], check=True)
    shutil.rmtree(tmp); print("done:", tag, flush=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chapters", nargs="*", type=int)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--out", default=os.path.join(REPO, "ROOM_Renders_Final/15_Art_Of_Texture_Titles"))
    ap.add_argument("--grain", type=float, default=0.9)
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for n in (range(1, len(CHAPTERS) + 1) if a.all else (a.chapters or [1])):
        build(n, a.out, a.grain, a.preview)

if __name__ == "__main__":
    main()
