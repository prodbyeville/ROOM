#!/usr/bin/env python3
"""LACUNA (analog lab bank) lower third, in the cover's cold blue X-ray look.

The cover switches on like a CRT (a line opens into the square, with glitch slices),
ANALOG LAB BANK types on in mono, "lacuna" flickers in letter by letter like a signal
tuning in, then a 154 SOUNDS pill and PRODBYEVILLE.COM. Heavy grain, blue halation.

Usage: python3 lacuna_lower_third.py [--out DIR] [--grain 1.0] [--preview]
Writes lacuna_lower_third_black.mp4, lacuna_lower_third_alpha.mov (ProRes 4444) and a still.
"""
import argparse, math, os, shutil, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COVER = os.path.join(REPO, "ROOM_Renders_Final/00_Source/lacuna_cover.png")
SAT = os.path.join(REPO, "plugin/Resources/Ui/Satoshi-Black.otf")
MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Medium.ttf"
W, H, FPS, DUR = 1920, 1080, 24, 6.0
WHITE = (238, 244, 250); ICE = (196, 218, 250); MUTED = (128, 140, 158); BLUE = (80, 130, 225)

S = 172; CX0, CY0 = 110, 788            # cover box (top-left) and size
TX = CX0 + S + 38                        # text column

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def seg(t, a, b): return clamp((t - a) / (b - a))
def eo(x): return 1 - (1 - x) ** 3
def ei(x): return x ** 3
def spring(x, zeta=0.45, freq=1.8):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    w = freq * 2 * math.pi
    return 1 - math.exp(-zeta * w * x) * math.cos(w * math.sqrt(1 - zeta ** 2) * x) * (1 - x ** 6)

COVER_IM = Image.open(COVER).convert("RGB")
FM = lambda s: ImageFont.truetype(MONO, s)
LAB_F, PILL_F, URL_F = FM(22), FM(18), FM(19)
TITLE_F = ImageFont.truetype(SAT, 106)

def tracked_width(s, f, tr): return sum(f.getlength(c) for c in s) + tr * (len(s) - 1)
def draw_tracked(d, x, y, s, f, fill, tr):
    top = f.getbbox("H")[1]
    for c in s:
        d.text((x, y - top), c, font=f, fill=fill); x += f.getlength(c) + tr
    return x

def hsh(*v):
    """Deterministic pseudo-random 0..1 from ints."""
    x = 0
    for k in v: x = (x * 1000003 + int(k) * 9176 + 12345) & 0xFFFFFFFF
    x ^= x >> 13; x = (x * 0x5bd1e995) & 0xFFFFFFFF; x ^= x >> 15
    return (x & 0xFFFF) / 0xFFFF

def glitch(im, amount, fi):
    """Shift random horizontal bands and split channels."""
    if amount <= 0: return im
    a = np.asarray(im).copy(); h, w = a.shape[:2]
    for k in range(int(3 + 8 * amount)):
        y0 = int(hsh(fi, k, 1) * h); bh = int(2 + hsh(fi, k, 2) * h * 0.12 * amount)
        dx = int((hsh(fi, k, 3) - 0.5) * w * 0.35 * amount)
        a[y0:y0 + bh] = np.roll(a[y0:y0 + bh], dx, axis=1)
    sp = int(1 + 6 * amount)
    a[..., 0] = np.roll(a[..., 0], sp, 1); a[..., 2] = np.roll(a[..., 2], -sp, 1)
    return Image.fromarray(a)

def render(t, fi):
    """Returns (rgb float HxWx3, solid alpha HxW) before film finish."""
    img = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(img)
    solid = Image.new("L", (W, H), 0); ds = ImageDraw.Draw(solid)
    glow = Image.new("RGB", (W, H), (0, 0, 0)); dg = ImageDraw.Draw(glow)

    # ----- cover: CRT on / off -----
    on_w = eo(seg(t, 0.08, 0.30)); on_h = spring(seg(t, 0.28, 0.85))
    off_h = 1 - eo(seg(t, 5.10, 5.32)); off_w = 1 - eo(seg(t, 5.30, 5.50))
    cw = S * on_w * off_w
    chh = max(2.0, S * on_h * off_h) if on_w > 0 and off_w > 0 else 0
    if cw >= 2 and chh >= 2:
        zoom = 1.0 + 0.04 * seg(t, 0.8, 5.1)
        src = COVER_IM.resize((round(S * zoom), round(S * zoom)), Image.LANCZOS)
        o = (src.width - S) // 2
        tile = src.crop((o, o, o + S, o + S)).resize((max(2, round(cw)), max(2, round(chh))), Image.BILINEAR)
        g_amt = max(0.0, 1 - seg(t, 0.3, 0.9)) * 0.9 + (0.6 if 5.0 < t < 5.5 else 0)
        for tt in (2.55, 3.95):                       # little signal hiccups during the hold
            if abs(t - tt) < 0.05: g_amt = max(g_amt, 0.5)
        tile = glitch(tile, g_amt, fi)
        flash = math.exp(-((t - 0.45) / 0.10) ** 2) * 0.8 + math.exp(-((t - 5.2) / 0.06) ** 2) * 0.8
        if flash > 0.01:
            tile = Image.blend(tile, Image.new("RGB", tile.size, ICE), min(0.9, flash))
        x = CX0 + (S - tile.width) / 2; y = CY0 + (S - tile.height) / 2
        img.paste(tile, (round(x), round(y))); ds.rectangle([round(x), round(y), round(x) + tile.width - 1, round(y) + tile.height - 1], fill=255)
        dg.rectangle([round(x), round(y), round(x) + tile.width, round(y) + tile.height], fill=(30, 60, 120))
        # thin frame
        d.rectangle([round(x) - 1, round(y) - 1, round(x) + tile.width, round(y) + tile.height], outline=(70, 85, 110))

    # ----- ANALOG LAB BANK typing -----
    lab = "ANALOG LAB BANK"
    tp = seg(t, 0.55, 1.15); tout = seg(t, 4.85, 5.05)
    n = int(len(lab) * tp) if tout == 0 else int(len(lab) * (1 - tout))
    if n > 0 or (0.5 < t < 4.85):
        x = draw_tracked(d, TX, 796, lab[:n], LAB_F, MUTED, 6)
        if t < 2.4 and int(t * 4) % 2 == 0 and t > 0.5:
            d.rectangle([x + 2, 793, x + 14, 818], fill=ICE); ds.rectangle([x + 2, 793, x + 14, 818], fill=0)

    # ----- lacuna: letters tune in -----
    word = "lacuna"; tr = -4
    order = [3, 0, 5, 2, 4, 1]
    top = TITLE_F.getbbox("l")[1]
    x = TX - 4
    for i, c in enumerate(word):
        on = 0.85 + order[i] * 0.07; off = 4.95 - order[i] * 0.03
        vis = t > on + 0.16 or (t > on and hsh(fi, i, 7) > 0.45)
        if t > off: vis = t < off + 0.12 and hsh(fi, i, 9) > 0.5
        if vis:
            jit = round((hsh(fi, i, 11) - 0.5) * 10) if t < on + 0.16 else 0
            for layer, col in ((d, WHITE), (dg, BLUE)):
                layer.text((x + jit, 828 - top), c, font=TITLE_F, fill=col)
        x += TITLE_F.getlength(c) + tr

    # ----- pill + url -----
    pp = eo(seg(t, 1.45, 1.95)) * (1 - ei(seg(t, 4.8, 5.05)))
    if pp > 0:
        pill = "154 SOUNDS"; pw = tracked_width(pill, PILL_F, 3) + 36
        x0, y0 = TX, 936; x1 = x0 + pw * pp
        d.rounded_rectangle([x0, y0, max(x0 + 38, x1), y0 + 38], radius=19, outline=(150, 162, 180), width=2)
        k = int(len(pill) * seg(t, 1.6, 2.0))
        draw_tracked(d, x0 + 18, y0 + 12, pill[:k], PILL_F, ICE, 3)
        up = eo(seg(t, 1.85, 2.45)) * (1 - ei(seg(t, 4.75, 5.0)))
        if up > 0:
            ux = x0 + pw + 26
            layer = Image.new("L", (W, H), 0); dl = ImageDraw.Draw(layer)
            draw_tracked(dl, ux, y0 + 11, "PRODBYEVILLE.COM", URL_F, 255, 5)
            m = np.asarray(layer, np.float32) / 255
            edge = ux + (tracked_width("PRODBYEVILLE.COM", URL_F, 5) + 40) * up
            ramp = np.clip((edge - np.arange(W)) / 40, 0, 1)[None, :]
            a = np.asarray(img, np.float32)
            a = a * (1 - (m * ramp)[..., None]) + (m * ramp)[..., None] * np.array(WHITE, np.float32)
            img = Image.fromarray(a.astype(np.uint8)); d = ImageDraw.Draw(img)

    rgb = np.asarray(img, np.float32) / 255
    g = glow.filter(ImageFilter.GaussianBlur(10)); g2 = glow.filter(ImageFilter.GaussianBlur(32))
    sol = np.asarray(solid, np.float32) / 255
    gl = (np.asarray(g, np.float32) / 255) * 0.55 + (np.asarray(g2, np.float32) / 255) * 0.6
    rgb = rgb + gl * (1 - sol[..., None])          # glow spills around the cover, never over it
    return rgb, sol

class Film:
    def __init__(self, grain, seed=17):
        self.g = grain; self.rng = np.random.default_rng(seed)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        self.vig = (1 - 0.38 * np.clip(r - 0.35, 0, None) ** 1.6)[..., None]
        self.solid = None

    def noise(self):
        co = self.rng.standard_normal((H // 2, W // 2)).astype(np.float32)
        co = np.asarray(Image.fromarray(((co * 40 + 128).clip(0, 255)).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)
        return ((co - 128) / 40 * 0.7 + self.rng.standard_normal((H, W)).astype(np.float32) * 0.5)[..., None]

    def apply(self, img, t, full, solid=None):
        lum = img.mean(2)
        hal = Image.fromarray((np.clip(lum - 0.55, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(18))
        keep = 1 - 0.75 * self.solid[..., None] if self.solid is not None else 1
        img = img + (np.asarray(hal, np.float32) / 255)[..., None] * np.array([0.25, 0.42, 0.75]) * 0.7 * keep
        if full:   # colour fringe only on the black version; on alpha it tints thin text green
            img[..., 0] = np.roll(img[..., 0], 1, 1); img[..., 2] = np.roll(img[..., 2], -1, 1)
        wx = 0.6 * math.sin(t * 7.3) + 0.4 * math.sin(t * 17.1); wy = 0.5 * math.sin(t * 5.9 + 1)
        im8 = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
        img = np.asarray(im8.transform((W, H), Image.AFFINE, (1, 0, wx, 0, 1, wy), resample=Image.BILINEAR), np.float32) / 255
        img *= 1 + 0.03 * math.sin(t * 23.0) * math.sin(t * 3.7)
        img = img / (1 + img * 0.3) * 1.3
        n = self.noise() * self.g
        l = np.clip(img.mean(2, keepdims=True), 0, 1)
        if full:
            img = img * 0.96 + np.array([0.012, 0.018, 0.030])
            img = (img + n * (0.06 + 0.22 * l * (1 - l) * 2.2)) * self.vig
        else:
            mask = (img.max(2, keepdims=True) > 0.01) | (solid[..., None] > 0)
            img = img + n * (0.04 + 0.22 * l * (1 - l) * 2.2) * mask
        return np.clip(img, 0, 1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "ROOM_Renders_Final/11_Lacuna_Lower_Third"))
    ap.add_argument("--grain", type=float, default=1.0)
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    film = Film(a.grain); n = int(DUR * FPS)
    frames = [5, 9, 14, 20, 26, 34, 48, 96, 124] if a.preview else range(n)
    tmp = tempfile.mkdtemp()
    for i in frames:
        t = i / FPS
        g, solid = render(t, i)
        film.solid = solid
        blk = film.apply(g.copy(), t, True)
        Image.fromarray((blk * 255 + 0.5).astype(np.uint8)).save(f"{tmp}/b_{i:04d}.png")
        if a.preview:
            shutil.copy(f"{tmp}/b_{i:04d}.png", os.path.join(a.out, f"preview_{i:04d}.png")); continue
        fg = film.apply(g.copy(), t, False, solid)
        al = np.maximum(np.clip(g.max(2) * 1.6, 0, 1), solid)
        rgb = np.where(solid[..., None] > 0.5, fg, np.where(al[..., None] > 1e-3, fg / np.maximum(al[..., None], 1e-3), 0))
        Image.fromarray((np.dstack([np.clip(rgb, 0, 1), al]) * 255 + 0.5).astype(np.uint8), "RGBA").save(f"{tmp}/a_{i:04d}.png")
        if i % 24 == 0: print(f"frame {i}/{n}", flush=True)
    if a.preview: return
    shutil.copy(f"{tmp}/b_{80:04d}.png", os.path.join(a.out, "lacuna_lower_third_still.png"))
    ff = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS)]
    subprocess.run(ff + ["-i", f"{tmp}/b_%04d.png", "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-tune", "grain",
                         "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(a.out, "lacuna_lower_third_black.mp4")], check=True)
    subprocess.run(ff + ["-i", f"{tmp}/a_%04d.png", "-c:v", "prores_ks", "-profile:v", "4444", "-qscale:v", "13",
                         "-pix_fmt", "yuva444p10le", "-vendor", "apl0", os.path.join(a.out, "lacuna_lower_third_alpha.mov")], check=True)
    shutil.rmtree(tmp); print("done:", a.out)

if __name__ == "__main__":
    main()
