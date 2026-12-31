"""Hiệu ứng thêm cho video: nền mới, mùa/sự kiện, hạt emoji, chuyển động nhân vật, màu rực."""
import math, os, random, datetime
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

W, H = 1280, 720
VIV = ["#ff2d6f", "#00b4ff", "#ffb100", "#2fd600", "#a64dff", "#ff6a00"]
NEWBG = ("phong_khach", "san_truong", "vuon", "bien", "phong_hoc", "nui", "pho", "vu_tru", "long_dat", "loi_dat", "giong", "duoi_bien", "phong_tam")


def vivid(im, k=1.3):
    a = im.getchannel("A"); rgb = ImageEnhance.Color(im.convert("RGB")).enhance(k)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.06); rgb.putalpha(a); return rgb


def aura(color, w, h, alpha):
    pad = 90; im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    c = tuple(int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    d.ellipse([pad * .5, pad * .5, w + pad * 1.5, h + pad * 1.5], fill=c + (alpha,))
    return im.filter(ImageFilter.GaussianBlur(38))


def enter(t, idx):
    s = (t - 0.15 - 0.2 * idx) / 0.55
    if s <= 0: return 600
    if s >= 1: return 0
    x = s - 1; v = 1 + 2.70158 * x ** 3 + 1.70158 * x ** 2
    return (1 - v) * 500


def today():
    s = os.environ.get("TP_DATE")
    if s: return datetime.date.fromisoformat(s)
    return (datetime.datetime.utcnow() + datetime.timedelta(hours=7)).date()


_TET = {2027: (2, 6), 2028: (1, 26), 2029: (2, 13), 2030: (2, 3), 2031: (1, 23)}
_TT = {2027: (9, 15), 2028: (10, 3), 2029: (9, 22), 2030: (9, 12)}


def season(d=None):
    d = d or today(); y = d.year
    def win(m1, d1, m2, d2):
        a = datetime.date(y, m1, d1); b = datetime.date(y, m2, d2); return a <= d <= b if a <= b else (d >= a or d <= b)
    def mk(name, chars, rate, deco=None, badge=None): return dict(name=name, chars=chars, rate=rate, deco=deco, badge=badge)
    if win(12, 15, 12, 26): return mk("noel", ["❄️", "❄️", "🎄", "⭐", "🎁"], .24, "noel", ("🎄", "Giáng sinh vui vẻ"))
    if win(12, 27, 12, 31) or win(1, 1, 1, 3): return mk("nam", ["🎆", "🎉", "✨", "🎊"], .22, None, ("🎉", "Chào năm mới"))
    if y in _TET and -7 <= (d - datetime.date(y, *_TET[y])).days <= 14 or (y - 1 in _TET and 0 <= (d - datetime.date(y - 1, *_TET[y - 1])).days <= 0): return mk("tet", ["🌸", "🌼", "🧧", "🏮", "🌸"], .24, "tet", ("🧧", "Chúc mừng năm mới"))
    if y in _TET and 14 < -(d - datetime.date(y, *_TET[y])).days <= 24: return mk("saptet", ["🌸", "🌼", "🏮"], .14, "tet", ("🏮", "Sắp Tết rồi"))
    if win(2, 10, 2, 14): return mk("valentine", ["💖", "💕", "🌹", "💗"], .22, "valentine", ("💖", "Valentine"))
    if win(3, 5, 3, 8): return mk("83", ["🌸", "💐", "🌷", "🌺"], .22, None, ("💐", "Mùng 8 tháng 3"))
    if win(4, 27, 5, 1): return mk("304", ["🎆", "✨", "🎉"], .2, None, ("🎆", "30/4 - 1/5"))
    if win(5, 29, 6, 1): return mk("thieunhi", ["🎈", "🍭", "🧸", "🌈"], .22, None, ("🎈", "Quốc tế Thiếu nhi"))
    if y in _TT and -7 <= (d - datetime.date(y, *_TT[y])).days <= 0: return mk("trungthu", ["🏮", "🥮", "🌕", "⭐"], .2, "tet", ("🥮", "Tết Trung thu"))
    if win(8, 30, 9, 2): return mk("29", ["🎆", "✨", "⭐"], .2, None, ("🇻🇳", "Quốc khánh 2/9"))
    if win(9, 3, 9, 6): return mk("khaigiang", ["📚", "🎒", "✏️", "🌟"], .2, None, ("🎒", "Năm học mới"))
    if win(10, 24, 10, 31): return mk("halloween", ["🎃", "🦇", "👻", "🍬"], .22, "halloween", ("🎃", "Halloween"))
    if win(11, 15, 11, 20): return mk("2011", ["🌹", "📖", "💐", "🌟"], .2, None, ("🌹", "Ngày Nhà giáo VN"))
    m = d.month
    if m in (2, 3, 4): return mk("xuan", ["🌸", "🍃", "🌼"], .08)
    if m in (5, 6, 7, 8): return mk("ha", ["🍃", "☀️", "🌺"], .05)
    if m in (9, 10, 11): return mk("thu", ["🍂", "🍁", "🍃"], .09)
    return mk("dong", ["🍂", "🌬️", "🍃"], .06)


BURST = {"happy": ["✨", "🎉", "⭐", "💫"], "angry": ["💢", "🔥"], "love": ["💖", "💕"], "shock": ["❗", "⁉️"], "smug": ["😎", "✨"], "sad": ["💧"], "sweat": ["💦"]}


class Parts:
    def __init__(s, ev, seed=3):
        s.ev = ev; s.r = random.Random(seed); s.amb = []; s.fg = []

    def _mk(s, c, x, y, vx, vy, sz, life, rot=0, vr=0, sw=0):
        return dict(c=c, x=x, y=y, vx=vx, vy=vy, sz=sz, life=life, age=0.0, rot=rot, vr=vr, sw=sw, ph=s.r.random() * 6)

    def step(s, spk, e, emo, new_line):
        r = s.r; dt = 1 / 24
        if r.random() < s.ev["rate"] * 0.6:
            s.amb.append(s._mk(r.choice(s.ev["chars"]), r.uniform(-20, W + 20), -50, r.uniform(-14, 14), r.uniform(50, 105), r.choice([30, 38, 46, 54]), 30, r.uniform(0, 360), r.uniform(-90, 90), r.uniform(15, 45)))
        if spk is not None and emo in BURST and (new_line or (e > 0.4 and r.random() < 0.16)):
            for _ in range(3 if new_line else 1):
                c = r.choice(BURST[emo]); x = spk.x + r.uniform(-90, 90); y = spk.y - r.uniform(170, 280)
                down = emo in ("sad", "sweat")
                s.fg.append(s._mk(c, x, y, r.uniform(-30, 30), (45 if down else -r.uniform(60, 120)), 46, 1.2, 0, r.uniform(-60, 60)))
        for lst in (s.amb, s.fg):
            for p in lst:
                p["age"] += dt; p["x"] += p["vx"] * dt + p["sw"] * math.sin(p["age"] * 3 + p["ph"]) * dt; p["y"] += p["vy"] * dt
            lst[:] = [p for p in lst if p["y"] < H + 60 and p["age"] < p["life"]]

    def draw(s, lst, base, E):
        for p in lst:
            im = E(p["c"], p["sz"])
            if p["rot"] or p["vr"]: im = im.rotate(p["rot"] + p["vr"] * p["age"], expand=True, resample=Image.BILINEAR)
            left = p["life"] - p["age"]
            if lst is s.fg and left < 0.4:
                im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v, k=max(0, left / 0.4): int(v * k)))
            base.paste(im, (int(p["x"] - im.width / 2), int(p["y"] - im.height / 2)), im)


def decor(base, ev, t, E):
    k = ev.get("deco")
    if not k: return
    d = ImageDraw.Draw(base, "RGBA")
    if k in ("noel", "valentine"):
        cols = [(255, 60, 60), (255, 200, 40), (60, 220, 90), (70, 170, 255)] if k == "noel" else [(255, 70, 130), (255, 150, 190)]
        pts = [(x, 12 + 20 * math.sin(x / W * math.pi * 5)) for x in range(-10, W + 20, 8)]
        d.line(pts, fill=(40, 70, 40, 255) if k == "noel" else (150, 60, 90, 255), width=3)
        for i, x in enumerate(range(10, W, 60)):
            y = 12 + 20 * math.sin(x / W * math.pi * 5) + 10; on = (int(t * 3) + i) % 3 != 0; c = cols[i % len(cols)]
            d.ellipse([x - 18, y - 18, x + 18, y + 18], fill=c + ((70 if on else 20),)); d.ellipse([x - 7, y - 4, x + 7, y + 12], fill=c + ((255 if on else 120),))
    elif k == "tet":
        for i, x in enumerate((70, 640, 1210)):
            a = 8 * math.sin(t * 1.4 + i * 2); im = E("🏮", 96).rotate(a, expand=True, resample=Image.BILINEAR)
            d.line([x, 0, x, 40], fill=(120, 20, 20, 255), width=3); base.paste(im, (int(x - im.width / 2), 36), im)
    elif k == "halloween":
        for i in range(3):
            x = (t * 110 + i * 460) % (W + 200) - 100; y = 70 + 30 * math.sin(t * 3 + i)
            im = E("🦇", 60); base.paste(im, (int(x), int(y)), im)


def badge(img, ev, font, E):
    b = ev.get("badge")
    if not b: return
    d = ImageDraw.Draw(img, "RGBA"); f = font(24); tw = d.textlength(b[1], font=f) + 86
    d.rounded_rectangle([W - 30 - tw, 28, W - 30, 78], 24, fill=(15, 15, 30, 200)); em = E(b[0], 34)
    img.paste(em, (int(W - 30 - tw + 16), 36), em); d.text((W - 30 - tw + 58, 39), b[1], font=f, fill=(255, 235, 140, 255))


_V = None


def vig(frame):
    global _V
    if _V is None:
        y, x = np.mgrid[0:H, 0:W].astype(np.float32); r = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
        _V = (1 - 0.30 * np.clip(r - 0.55, 0, 1) ** 1.5)[..., None].astype(np.float32)
    return (frame * _V).astype(np.uint8)


def _grad(BW, BH, c1, c2):
    a = np.linspace(0, 1, BH)[:, None, None]; arr = np.array(c1)[None, None, :] * (1 - a) + np.array(c2)[None, None, :] * a
    return Image.fromarray(np.repeat(arr, BW, axis=1).astype(np.uint8))


def _clouds(d, r, BW, n=5, ymax=220, a=215):
    for _ in range(n):
        cx, cy = r.randint(40, BW - 140), r.randint(30, ymax)
        for k in range(4): d.ellipse([cx + k * 38, cy - (k % 2) * 14, cx + k * 38 + 95, cy + 45 - (k % 2) * 14], fill=(255, 255, 255, a))


def _tree(d, x, y, s=1.0, col=(46, 170, 80)):
    d.rectangle([x - 8 * s, y - 70 * s, x + 8 * s, y], fill=(120, 80, 45, 255))
    for dx, dy, rr in [(0, -110, 50), (-34, -82, 38), (34, -82, 38), (0, -70, 40)]:
        d.ellipse([x + (dx - rr) * s, y + (dy - rr) * s, x + (dx + rr) * s, y + (dy + rr) * s], fill=col + (255,))


def _planks(d, BW, BH, y0, col, line=(0, 0, 0, 38), step=26):
    d.rectangle([0, y0, BW, BH], fill=col + (255,))
    for y in range(y0 + 15, BH, step): d.line([0, y, BW, y], fill=line, width=2)


def bg(t, BW, BH, r):
    if t == "phong_khach":
        im = _grad(BW, BH, (255, 226, 185), (250, 196, 150)); d = ImageDraw.Draw(im, "RGBA")
        for x in range(0, BW, 70): d.rectangle([x, 0, x + 28, 470], fill=(255, 255, 255, 28))
        d.rectangle([780, 70, 1130, 330], fill=(140, 215, 255, 255), outline=(255, 255, 255, 255), width=14); d.line([955, 70, 955, 330], fill=(255, 255, 255, 255), width=10)
        d.polygon([(745, 55), (800, 55), (840, 345), (745, 345)], fill=(230, 70, 110, 255)); d.polygon([(1110, 55), (1165, 55), (1165, 345), (1090, 345)], fill=(230, 70, 110, 255))
        for x, y, w, h, c in [(120, 90, 150, 110, (90, 180, 240)), (300, 120, 90, 120, (250, 190, 70)), (440, 80, 120, 90, (120, 210, 150))]:
            d.rectangle([x, y, x + w, y + h], fill=(120, 80, 50, 255)); d.rectangle([x + 10, y + 10, x + w - 10, y + h - 10], fill=c + (255,))
        d.rectangle([0, 395, 640, 500], fill=(70, 120, 210, 255)); d.rounded_rectangle([20, 340, 620, 430], 40, fill=(90, 140, 230, 255))
        d.rectangle([1050, 330, 1062, 470], fill=(90, 60, 40, 255)); d.polygon([(1000, 340), (1112, 340), (1090, 270), (1022, 270)], fill=(255, 215, 90, 255))
        _planks(d, BW, BH, 480, (190, 125, 75)); d.ellipse([260, 540, 1000, 640], fill=(235, 90, 120, 160)); d.ellipse([330, 555, 930, 625], fill=(255, 215, 120, 150))
        return im
    if t == "san_truong":
        im = _grad(BW, BH, (110, 195, 255), (215, 242, 255)); d = ImageDraw.Draw(im, "RGBA"); _clouds(d, r, BW, 5)
        d.rectangle([120, 150, 1040, 430], fill=(255, 225, 120, 255)); d.polygon([(90, 150), (1070, 150), (980, 100), (180, 100)], fill=(220, 70, 60, 255))
        for x in range(150, 1010, 90):
            for y in (180, 280, 365):
                d.rectangle([x, y, x + 56, y + 62], fill=(120, 200, 245, 255), outline=(255, 255, 255, 255), width=5)
        d.rectangle([530, 340, 640, 430], fill=(150, 90, 60, 255)); d.rectangle([1100, 70, 1108, 430], fill=(220, 220, 225, 255)); d.polygon([(1108, 76), (1210, 76), (1210, 140), (1108, 140)], fill=(218, 37, 29, 255))
        d.polygon([(1159, 88), (1166, 108), (1186, 108), (1170, 120), (1177, 140), (1159, 128), (1141, 140), (1148, 120), (1132, 108), (1152, 108)], fill=(255, 220, 0, 255))
        _tree(d, 60, 440, 1.3); _tree(d, 1200, 440, 1.2, (255, 130, 160))
        d.rectangle([0, 430, BW, BH], fill=(215, 195, 165, 255))
        for x in range(0, BW, 100): d.line([x, 430, x - 60, BH], fill=(0, 0, 0, 28), width=2)
        d.rectangle([0, 500, BW, 515], fill=(255, 255, 255, 70)); return im
    if t == "vuon":
        im = _grad(BW, BH, (120, 205, 255), (235, 250, 255)); d = ImageDraw.Draw(im, "RGBA"); d.ellipse([1020, 40, 1130, 150], fill=(255, 235, 120, 255)); _clouds(d, r, BW, 4)
        for cx, col in [(250, (110, 200, 120)), (800, (80, 180, 110)), (1150, (120, 210, 130))]: d.ellipse([cx - 420, 300, cx + 420, 760], fill=col + (255,))
        for x in (120, 520, 980): _tree(d, x, 460, 1.4)
        d.rectangle([0, 420, BW, 436], fill=(255, 255, 255, 255)); d.rectangle([0, 455, BW, 468], fill=(255, 255, 255, 255))
        for x in range(10, BW, 60): d.rectangle([x, 405, x + 14, 480], fill=(255, 255, 255, 255))
        d.rectangle([0, 480, BW, BH], fill=(86, 190, 80, 255))
        for _ in range(110):
            x, y = r.randint(0, BW), r.randint(485, BH - 6); c = r.choice([(255, 80, 120), (255, 210, 50), (255, 255, 255), (170, 100, 255)])
            d.line([x, y + 10, x, y + 22], fill=(40, 130, 50, 255), width=2); d.ellipse([x - 6, y, x + 6, y + 12], fill=c + (255,))
        return im
    if t == "bien":
        im = _grad(BW, BH, (255, 190, 120), (255, 238, 190)); d = ImageDraw.Draw(im, "RGBA"); d.ellipse([160, 130, 300, 270], fill=(255, 245, 160, 255))
        for k in range(8):
            y = 300 + k * 22; d.rectangle([0, y, BW, 500], fill=(30 + k * 12, 150 + k * 9, 215 - k * 4, 255))
            for x in range(-r.randint(0, 80), BW, 90): d.arc([x, y - 8, x + 60, y + 10], 200, 340, fill=(255, 255, 255, 150), width=3)
        d.polygon([(820, 300), (820, 230), (880, 300)], fill=(255, 255, 255, 255)); d.polygon([(780, 305), (900, 305), (880, 330), (800, 330)], fill=(210, 80, 60, 255))
        d.rectangle([0, 480, BW, BH], fill=(244, 218, 160, 255)); d.line([0, 480, BW, 482], fill=(255, 255, 255, 200), width=8)
        d.rectangle([1090, 190, 1106, 470], fill=(130, 90, 55, 255))
        for a in (-70, -35, 0, 35, 70): d.polygon([(1098, 195), (1098 + a * 2.4, 170 + abs(a) * .5), (1098 + a * 2.4 + 20, 190 + abs(a) * .5)], fill=(50, 170, 80, 255))
        for _ in range(14): x, y = r.randint(0, BW), r.randint(520, BH - 10); d.ellipse([x, y, x + 16, y + 9], fill=(255, 190, 200, 255))
        return im
    if t == "phong_hoc":
        im = Image.new("RGB", (BW, BH), (205, 235, 225)); d = ImageDraw.Draw(im, "RGBA")
        d.rectangle([170, 70, 910, 330], fill=(120, 80, 50, 255)); d.rectangle([186, 86, 894, 314], fill=(40, 100, 80, 255))
        for k in range(5): d.line([220 + k * 20, 130 + k * 36, 520 + k * 60, 126 + k * 36 + r.randint(-6, 6)], fill=(255, 255, 255, 190), width=4)
        d.ellipse([700, 120, 800, 220], outline=(255, 235, 120, 230), width=5); d.rectangle([186, 300, 894, 314], fill=(110, 70, 45, 255))
        d.rectangle([980, 80, 1200, 300], fill=(150, 215, 255, 255), outline=(255, 255, 255, 255), width=12); d.line([1090, 80, 1090, 300], fill=(255, 255, 255, 255), width=8)
        for x, c in [(940, (255, 120, 120)), (60, (255, 200, 90)), (110, (120, 190, 255))]: d.rectangle([x, 120, x + 46, 190], fill=c + (255,))
        for x in range(60, BW, 330): d.rectangle([x, 395, x + 230, 420], fill=(190, 140, 90, 255)); d.rectangle([x + 10, 420, x + 24, 500], fill=(120, 90, 60, 255)); d.rectangle([x + 200, 420, x + 214, 500], fill=(120, 90, 60, 255))
        _planks(d, BW, BH, 500, (222, 185, 135)); return im
    if t == "nui":
        im = _grad(BW, BH, (140, 190, 255), (255, 235, 215)); d = ImageDraw.Draw(im, "RGBA"); d.ellipse([1000, 80, 1100, 180], fill=(255, 245, 190, 255)); _clouds(d, r, BW, 4, 200, 200)
        d.polygon([(0, 420), (200, 170), (380, 360), (560, 150), (760, 380), (960, 210), (1180, 400), (BW, 300), (BW, 500), (0, 500)], fill=(130, 140, 200, 255))
        for px, py in [(200, 170), (560, 150), (960, 210)]: d.polygon([(px, py), (px - 52, py + 62), (px - 18, py + 52), (px + 8, py + 70), (px + 36, py + 50), (px + 56, py + 62)], fill=(255, 255, 255, 255))
        d.polygon([(0, 470), (300, 300), (620, 440), (900, 320), (BW, 450), (BW, 520), (0, 520)], fill=(70, 160, 110, 255))
        for x in range(30, BW, 120): _tree(d, x + r.randint(-20, 20), 505, 0.8, (30, 130, 80))
        d.rectangle([0, 500, BW, BH], fill=(105, 195, 100, 255)); d.ellipse([300, 560, 900, 640], fill=(110, 200, 240, 220)); return im
    if t == "pho":
        im = _grad(BW, BH, (255, 140, 110), (255, 215, 160)); d = ImageDraw.Draw(im, "RGBA"); x = -10
        while x < BW:
            w = r.randint(150, 230); h = r.randint(200, 300); c = r.choice([(255, 215, 120), (140, 205, 235), (250, 150, 150), (170, 220, 160)])
            d.rectangle([x, 470 - h, x + w, 480], fill=c + (255,)); d.rectangle([x, 395, x + w, 440], fill=r.choice([(230, 60, 60), (60, 140, 230)]) + (255,))
            for sx in range(x, x + w, 26): d.rectangle([sx, 395, sx + 13, 440], fill=(255, 255, 255, 190))
            for wx in range(x + 18, x + w - 30, 50): d.rectangle([wx, 470 - h + 24, wx + 30, 470 - h + 70], fill=(255, 245, 190, 230))
            x += w + 12
        d.rectangle([0, 480, BW, 520], fill=(200, 190, 180, 255)); d.rectangle([0, 520, BW, BH], fill=(90, 90, 105, 255))
        for sx in range(0, BW, 140): d.rectangle([sx, 610, sx + 70, 622], fill=(255, 235, 150, 255))
        for lx in (260, 780, 1180): d.rectangle([lx, 250, lx + 8, 480], fill=(60, 60, 75, 255)); d.ellipse([lx - 14, 230, lx + 22, 266], fill=(255, 240, 160, 255))
        return im
    if t == "vu_tru":
        im = _grad(BW, BH, (12, 10, 45), (70, 30, 110)); g = Image.new("RGBA", (BW, BH), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        for x, y, w, c in [(200, 150, 420, (255, 80, 170, 80)), (900, 300, 520, (60, 150, 255, 80)), (600, 60, 380, (150, 90, 255, 80))]: gd.ellipse([x - w / 2, y - w / 4, x + w / 2, y + w / 4], fill=c)
        im = Image.alpha_composite(im.convert("RGBA"), g.filter(ImageFilter.GaussianBlur(60))).convert("RGB"); d = ImageDraw.Draw(im, "RGBA")
        for _ in range(170): x, y, q = r.randint(0, BW), r.randint(0, BH), r.choice([1, 1, 2, 3]); d.ellipse([x - q, y - q, x + q, y + q], fill=(255, 255, r.randint(200, 255), 235))
        d.ellipse([1080, 60, 1230, 210], fill=(255, 170, 90, 255)); d.ellipse([1080, 60, 1200, 180], fill=(255, 200, 130, 255)); d.arc([1030, 100, 1280, 175], 0, 360, fill=(255, 235, 190, 255), width=9)
        d.ellipse([-200, 500, BW + 200, 1500], fill=(120, 115, 150, 255))
        for _ in range(24): x, y, q = r.randint(0, BW), r.randint(545, BH - 10), r.randint(12, 44); d.ellipse([x - q, y - q / 3, x + q, y + q / 3], fill=(92, 88, 122, 255)); d.arc([x - q, y - q / 3, x + q, y + q / 3], 180, 360, fill=(160, 155, 190, 255), width=3)
        return im
    if t in ("long_dat", "loi_dat"):
        core = t == "loi_dat"; im = _grad(BW, BH, (255, 120, 20) if core else (75, 40, 30), (255, 225, 90) if core else (190, 60, 20)); d = ImageDraw.Draw(im, "RGBA")
        for k in range(7):      # các lớp đất đá, hố xuyên ở giữa
            y = k * 112; c = [(255, 190, 50), (255, 160, 30)][k % 2] if core else (95 + k * 14, 55 + k * 3, 40); d.polygon([(0, y)] + [(x, y + 16 * math.sin(x / 70 + k * 2)) for x in range(0, BW + 40, 40)] + [(BW, y + 112), (0, y + 112)], fill=c + (255,))
        for _ in range(46):
            x, y, q = r.randint(0, BW), r.randint(0, BH), r.randint(12, 40); d.polygon([(x + q * math.cos(a / 6 * 6.283) * r.uniform(.7, 1.1), y + q * .7 * math.sin(a / 6 * 6.283)) for a in range(6)], fill=((255, 240, 150, 150) if core else (60, 34, 28, 170)))
        g = Image.new("RGBA", (BW, BH), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        for _ in range(9):      # mạch dung nham
            x, y = r.randint(0, BW), r.randint(0, BH); pts = [(x, y)]
            for _ in range(5): x += r.randint(-80, 80); y += r.randint(20, 80); pts.append((x, y))
            gd.line(pts, fill=(255, 245, 160, 230) if core else (255, 130, 30, 230), width=11)
        im = Image.alpha_composite(im.convert("RGBA"), g.filter(ImageFilter.GaussianBlur(7))); im.alpha_composite(g.filter(ImageFilter.GaussianBlur(1))); d = ImageDraw.Draw(im, "RGBA")
        sh = Image.new("RGBA", (BW, BH), (0, 0, 0, 0)); ImageDraw.Draw(sh).rectangle([330, 0, 1050, BH], fill=(255, 250, 200, 150) if core else (20, 10, 14, 190)); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
        for _ in range(26): x = r.randint(350, 1030); y = r.randint(0, BH); d.line([x, y, x, y + r.randint(50, 150)], fill=(255, 255, 255, 60), width=4)
        return im.convert("RGB")
    if t == "giong":
        im = _grad(BW, BH, (28, 30, 58), (92, 98, 135)); d = ImageDraw.Draw(im, "RGBA")
        for _ in range(16):
            cx, cy = r.randint(-60, BW), r.randint(-30, 130); c = r.randint(45, 85)
            for k in range(5): d.ellipse([cx + k * 46, cy - (k % 2) * 22, cx + k * 46 + 130, cy + 80 - (k % 2) * 22], fill=(c, c + 4, c + 28, 235))
        for x0 in (170, 1130):
            pts = [(x0, 150)]
            for k in range(6): pts.append((pts[-1][0] + (34 if k % 2 else -44), pts[-1][1] + 48))
            d.line(pts, fill=(170, 190, 255, 120), width=20); d.line(pts, fill=(255, 255, 225, 255), width=7)
        for cx in (150, 640, 1100): d.ellipse([cx - 380, 400, cx + 380, 760], fill=(46, 82, 72, 255))
        d.rectangle([0, 500, BW, BH], fill=(52, 92, 74, 255))
        for _ in range(9): x, y = r.randint(0, BW), r.randint(530, BH - 20); d.ellipse([x - 70, y - 9, x + 70, y + 9], fill=(120, 150, 180, 150))
        for _ in range(210): x, y = r.randint(0, BW), r.randint(0, BH); d.line([x, y, x - 9, y + 30], fill=(200, 215, 255, 95), width=2)
        return im
    if t == "duoi_bien":
        im = _grad(BW, BH, (60, 200, 235), (8, 60, 130)); g = Image.new("RGBA", (BW, BH), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        for x in range(60, BW, 230): gd.polygon([(x, 0), (x + 70, 0), (x + 230, BH), (x + 40, BH)], fill=(255, 255, 255, 46))
        im = Image.alpha_composite(im.convert("RGBA"), g.filter(ImageFilter.GaussianBlur(14))).convert("RGB"); d = ImageDraw.Draw(im, "RGBA"); d.ellipse([-200, 500, BW + 200, 1300], fill=(235, 208, 150, 255))
        for x in range(30, BW, 95):
            c = r.choice([(255, 100, 130), (255, 160, 70), (170, 100, 255), (60, 200, 130)]); h = r.randint(60, 170)
            for k in (-1, 0, 1): d.line([(x, 540), (x + k * 26, 540 - h * .6), (x + k * 34, 540 - h)], fill=c + (255,), width=14, joint="curve"); d.ellipse([x + k * 34 - 11, 529 - h, x + k * 34 + 11, 551 - h], fill=c + (255,))
        for _ in range(46): x, y, q = r.randint(0, BW), r.randint(0, 480), r.randint(4, 17); d.ellipse([x - q, y - q, x + q, y + q], outline=(255, 255, 255, 190), width=3)
        return im
    if t == "phong_tam":
        im = Image.new("RGB", (BW, BH), (175, 232, 235)); d = ImageDraw.Draw(im, "RGBA")
        for y in range(0, 490, 62):
            for x in range(-40, BW, 124): d.rounded_rectangle([x + (62 if (y // 62) % 2 else 0) + 3, y + 3, x + (62 if (y // 62) % 2 else 0) + 121, y + 59], 7, fill=(202, 245, 246, 255))
        d.rounded_rectangle([140, 70, 380, 330], 30, fill=(255, 255, 255, 255)); d.rounded_rectangle([156, 86, 364, 314], 22, fill=(165, 215, 240, 255)); d.line([190, 200, 280, 110], fill=(255, 255, 255, 190), width=12)
        d.rectangle([860, 120, 1180, 134], fill=(150, 160, 175, 255)); d.rectangle([900, 128, 1040, 300], fill=(255, 130, 150, 255)); d.rectangle([900, 262, 1040, 278], fill=(255, 255, 255, 255)); d.rectangle([1070, 128, 1150, 250], fill=(120, 180, 255, 255))
        d.rectangle([0, 482, BW, BH], fill=(125, 175, 195, 255))
        for x in range(0, BW, 90): d.line([x, 482, x - 80, BH], fill=(255, 255, 255, 90), width=3)
        for y in range(530, BH, 60): d.line([0, y, BW, y], fill=(255, 255, 255, 90), width=3)
        return im
    return None


INTRO = 3.3


def intro(img, t, ep, font, E, wrap):
    if t >= INTRO: return
    img0 = img; img = img0.convert("RGBA")
    fade = 1.0 if t < 2.8 else max(0.0, (INTRO - t) / 0.5)
    ov = Image.new("RGBA", (W, H), (20, 10, 50, int(150 * fade))); img.alpha_composite(ov)
    d = ImageDraw.Draw(img, "RGBA")
    rl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); rd = ImageDraw.Draw(rl)
    for k in range(12):
        a = t * 0.5 + k * math.pi / 6; a2 = a + 0.13
        rd.polygon([(W / 2, 330), (W / 2 + 1400 * math.cos(a), 330 + 1400 * math.sin(a)), (W / 2 + 1400 * math.cos(a2), 330 + 1400 * math.sin(a2))], fill=(255, 220, 90, int(46 * fade)))
    img.alpha_composite(rl); d = ImageDraw.Draw(img, "RGBA")
    txt = (ep.get("thumb", {}) or {}).get("text") or ep.get("title", "")
    s = (t - 0.25) / 0.5
    sc = 0 if s <= 0 else (1 if s >= 1 else 1 + 2.70158 * (s - 1) ** 3 + 1.70158 * (s - 1) ** 2)
    if sc > 0.02:
        f = font(86); lines = wrap(d, txt, f, 1100)[:3]; lh = 100; hh = lh * len(lines) + 30
        lay = Image.new("RGBA", (1200, hh), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        cols = [(255, 226, 70), (255, 140, 190), (120, 230, 255)]
        for i, ln in enumerate(lines):
            x = (1200 - ld.textlength(ln, font=f)) / 2; y = 10 + i * lh
            for dx in range(-6, 7, 2):
                for dy in range(-6, 7, 2): ld.text((x + dx, y + dy), ln, font=f, fill=(25, 15, 55, 255))
            ld.text((x, y), ln, font=f, fill=cols[i % 3] + (255,))
        w2, h2 = max(1, int(1200 * sc)), max(1, int(hh * sc)); lay = lay.resize((w2, h2), Image.BILINEAR)
        if fade < 1: lay.putalpha(lay.getchannel("A").point(lambda v: int(v * fade)))
        wob = 3 * math.sin(t * 6); lay = lay.rotate(wob, expand=True, resample=Image.BILINEAR)
        img.alpha_composite(lay, (int(W / 2 - lay.width / 2), int(300 - lay.height / 2)))
    bs = min(1, max(0, (t - 0.05) / 0.35)); by = int(-70 + 100 * (1 - (1 - bs) ** 3))
    tag = "CHUYỆN TẦM PHÀO  •  TẬP %s" % ep.get("no", 1); f2 = font(30); tw = d.textlength(tag, font=f2) + 60
    d.rounded_rectangle([W / 2 - tw / 2, by - 30, W / 2 + tw / 2, by + 22], 26, fill=(255, 90, 60, int(255 * fade))); d.text((W / 2 - tw / 2 + 30, by - 22), tag, font=f2, fill=(255, 255, 255, int(255 * fade)))
    if t > 1.2:
        p = 1 + 0.06 * math.sin(t * 9); f3 = font(int(40 * p)); sub = "Cả nhóm cãi nhau, ai đúng đây?"
        sw = d.textlength(sub, font=f3); d.text((W / 2 - sw / 2, 500), sub, font=f3, fill=(255, 255, 255, int(255 * fade)), stroke_width=4, stroke_fill=(25, 15, 55, int(255 * fade)))
    em = ["✨", "⭐", "💫", "❓", "❗", "🎉"]
    for i in range(10):
        a = t * 1.3 + i * 0.63; r = 470 + 40 * math.sin(t * 2 + i); x = W / 2 + r * math.cos(a) * 1.2; y = 330 + 250 * math.sin(a)
        im = E(em[i % 6], int(46 + 12 * math.sin(t * 5 + i)))
        if fade < 1: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * fade)))
        img.paste(im, (int(x - im.width / 2), int(y - im.height / 2)), im)
    if t < 0.18: img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(200 * (1 - t / 0.18)))))
    img0.paste(img.convert("RGB"))
