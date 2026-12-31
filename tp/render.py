"""Dựng khung hình 1280x720: nền vẽ bằng mã, nhân vật = sự vật + mặt vẽ đè (nhép miệng theo âm lượng),
máy quay giả, thẻ kiến thức, phụ đề karaoke."""
import math, os, random, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from . import fx

W, H, FPS = 1280, 720, 24
EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
FONT_CANDS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"]
FONT_PATH = next(p for p in FONT_CANDS if os.path.exists(p))
_fc = {}


def font(size):
    if size not in _fc: _fc[size] = ImageFont.truetype(FONT_PATH, size)
    return _fc[size]


def hexrgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def ease(x):
    x = max(0, min(1, x)); return x * x * (3 - 2 * x)


# ---------------- nền ----------------
def grad(w, h, c1, c2):
    a = np.linspace(0, 1, h)[:, None, None]
    arr = np.array(c1)[None, None, :] * (1 - a) + np.array(c2)[None, None, :] * a
    return Image.fromarray(np.repeat(arr, w, axis=1).astype(np.uint8))


def _buildings(d, rnd, y0, col, win, w, light):
    x = -20
    while x < w:
        bw = rnd.randint(70, 150); bh = rnd.randint(110, 280)
        d.rectangle([x, y0 - bh, x + bw, y0 + 200], fill=col)
        for wy in range(y0 - bh + 14, y0 - 8, 26):
            for wx in range(x + 10, x + bw - 14, 24):
                if rnd.random() < light: d.rectangle([wx, wy, wx + 10, wy + 14], fill=win)
        x += bw + rnd.randint(-10, 14)


def make_bg(theme, seed=1):
    rnd = random.Random(seed); BW, BH = W + 100, H + 50
    t = theme if isinstance(theme, str) else theme.get("theme", "ban_cong_trua")
    if t in fx.NEWBG:
        return fx.bg(t, BW, BH, rnd)
    if t in ("ban_cong_trua", "ban_cong_chieu", "dem"):
        sky = {"ban_cong_trua": ((110, 195, 255), (220, 244, 255)), "ban_cong_chieu": ((255, 150, 90), (255, 220, 150)), "dem": ((15, 20, 60), (60, 60, 120))}[t]
        im = grad(BW, BH, *sky); d = ImageDraw.Draw(im, "RGBA")
        if t == "dem":
            for _ in range(70):
                x, y = rnd.randint(0, BW), rnd.randint(0, 300); r = rnd.choice([1, 1, 2]); d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 220, 230))
            d.ellipse([1000, 60, 1090, 150], fill=(255, 250, 220, 255)); d.ellipse([1025, 50, 1110, 135], fill=(40, 45, 100, 255))
        else:
            gx, gy = (1050, 90) if t == "ban_cong_trua" else (240, 330)
            glow = Image.new("RGBA", (BW, BH), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
            for r, a in [(260, 40), (170, 70), (90, 130)]: gd.ellipse([gx - r, gy - r, gx + r, gy + r], fill=(255, 245, 190, a))
            im = Image.alpha_composite(im.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(30))).convert("RGB"); d = ImageDraw.Draw(im, "RGBA")
            for _ in range(5):
                cx, cy = rnd.randint(50, BW - 100), rnd.randint(40, 230)
                for k in range(4): d.ellipse([cx + k * 38, cy - (k % 2) * 14, cx + k * 38 + 95, cy + 45 - (k % 2) * 14], fill=(255, 255, 255, 190))
        bcol = {"ban_cong_trua": (150, 175, 205), "ban_cong_chieu": (150, 100, 110), "dem": (28, 34, 70)}[t]
        wcol = {"ban_cong_trua": (255, 255, 255, 170), "ban_cong_chieu": (255, 230, 150, 220), "dem": (255, 225, 120, 255)}[t]
        _buildings(d, rnd, 430, bcol + (255,), wcol, BW, 0.25 if t != "dem" else 0.6)
        d.rectangle([0, 415, BW, 435], fill=(70, 70, 85, 255))   # lan can
        for x in range(0, BW, 38): d.rectangle([x, 435, x + 7, 500], fill=(60, 60, 75, 255))
        d.rectangle([0, 480, BW, 505], fill=(70, 70, 85, 255))
        top = {"ban_cong_trua": (190, 135, 85), "ban_cong_chieu": (170, 105, 70), "dem": (95, 70, 60)}[t]
        d.rectangle([0, 500, BW, BH], fill=top)
        for y in range(515, BH, 26): d.line([0, y, BW, y], fill=(0, 0, 0, 30), width=2)
        d.polygon([(40, 500), (50, 425), (110, 425), (120, 500)], fill=(180, 90, 60, 255))   # chậu cây
        for a in (-40, 0, 40): d.ellipse([80 + a - 28, 355, 80 + a + 28, 435], fill=(60, 160, 80, 255))
        return im
    if t == "trong_ly":
        im = grad(BW, BH, (170, 235, 250), (60, 150, 190)); d = ImageDraw.Draw(im, "RGBA")
        for x in (150, 420, 760, 1000): d.polygon([(x, 0), (x + 90, 0), (x + 260, BH), (x + 120, BH)], fill=(255, 255, 255, 28))
        for _ in range(60):
            x, y, r = rnd.randint(0, BW), rnd.randint(0, BH), rnd.randint(6, 26)
            d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255, 120), width=2); d.ellipse([x - r // 2, y - r // 2, x - r // 4, y - r // 4], fill=(255, 255, 255, 170))
        d.rectangle([0, 500, BW, BH], fill=(120, 190, 210, 255)); d.line([0, 500, BW, 500], fill=(255, 255, 255, 160), width=4)
        return im
    if t == "bep":
        im = Image.new("RGB", (BW, BH), (245, 240, 230)); d = ImageDraw.Draw(im, "RGBA")
        for x in range(0, BW, 90):
            for y in range(0, 470, 90): d.rectangle([x + 3, y + 3, x + 87, y + 87], outline=(200, 195, 185, 255), width=3, fill=(250, 247, 240, 255))
        d.rectangle([780, 70, 1130, 330], fill=(150, 215, 245, 255), outline=(120, 85, 55, 255), width=14); d.line([955, 70, 955, 330], fill=(120, 85, 55, 255), width=10)
        d.rectangle([0, 430, BW, 500], fill=(210, 205, 195, 255)); d.rectangle([0, 500, BW, BH], fill=(130, 90, 60, 255))
        for y in range(515, BH, 26): d.line([0, y, BW, y], fill=(0, 0, 0, 30), width=2)
        return im
    c1, c2 = (theme.get("sky", [(120, 200, 255), (230, 245, 255)]) if isinstance(theme, dict) else [(120, 200, 255), (230, 245, 255)])
    im = grad(BW, BH, tuple(c1), tuple(c2)); d = ImageDraw.Draw(im, "RGBA"); d.rectangle([0, 500, BW, BH], fill=(150, 120, 90, 255)); return im


# ---------------- sprite nhân vật ----------------
_emo = {}


HD = "https://raw.githubusercontent.com/googlefonts/noto-emoji/v2.047/png/512/emoji_u%s.png"
_hd = {}


def emoji_hd(ch):
    """Bản 512px của emoji cho hình to, nét; lỗi mạng thì trả None để dùng phông."""
    if ch not in _hd:
        im = None
        try:
            import io, requests
            r = requests.get(HD % "_".join("%04x" % ord(c) for c in ch if ord(c) != 0xFE0F), timeout=20); r.raise_for_status()
            im = Image.open(io.BytesIO(r.content)).convert("RGBA"); im = im.crop(im.getbbox())
        except Exception as e: print("Emoji nét lỗi, dùng phông:", ch, str(e)[:60])
        _hd[ch] = im
    return _hd[ch]


def emoji_img(ch, size):
    key = (ch, size)
    if key in _emo: return _emo[key]
    if size >= 180 and emoji_hd(ch) is not None:
        c = emoji_hd(ch); r = size / max(c.size); _emo[key] = c.resize((max(1, int(c.width * r)), max(1, int(c.height * r))), Image.LANCZOS); return _emo[key]
    f = ImageFont.truetype(EMOJI_FONT, 109); c = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    ImageDraw.Draw(c).text((10, 5), ch, font=f, embedded_color=True)
    c = c.crop(c.getbbox()); r = size / max(c.size)
    im = c.resize((max(1, int(c.width * r)), max(1, int(c.height * r))), Image.LANCZOS); _emo[key] = im; return im


def emoji_big(ch, size):
    """Emoji nét ở mọi cỡ (dùng cho hình bật lên)."""
    im = emoji_hd(ch)
    if im is None: return emoji_img(ch, size)
    r = size / max(im.size); return im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))), Image.LANCZOS)


def sticker(ch, size, color):
    """emoji + viền trắng như miếng dán + bóng đổ"""
    e = emoji_img(ch, size); pad = 22
    a = np.zeros((e.height + 2 * pad, e.width + 2 * pad), np.uint8); a[pad:pad + e.height, pad:pad + e.width] = np.array(e.split()[3])
    out = cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
    out = cv2.GaussianBlur(out, (5, 5), 0)
    base = np.zeros((a.shape[0], a.shape[1], 4), np.uint8); base[..., :3] = hexrgb(color) if color else (255, 255, 255); base[..., 3] = out
    im = Image.fromarray(base, "RGBA"); im.alpha_composite(e, (pad, pad)); return im


def draw_face(im, cx, cy, r, emo, o, blink, look, t, tone=(30, 20, 30)):
    """Vẽ mặt trên bản phóng 2x rồi thu nhỏ để nét mịn."""
    S = 2; w, h = im.size; L = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    cx, cy, r = cx * S, cy * S, r * S; e = r * 2.0
    ink = tone + (255,)
    for sgn in (-1, 1):
        ex = cx + sgn * e * 0.5 * 1.15
        if emo == "happy" and o < 0.25 and not blink:
            d.arc([ex - r, cy - r * .5, ex + r, cy + r * 1.1], 200, 340, fill=ink, width=int(r * .25))
        else:
            k = 0.12 if blink else {"shock": 1.35, "smug": 0.75, "angry": 0.85}.get(emo, 1.0)
            rx, ry = r * (1.2 if emo == "shock" else 1.0), r * 1.15 * k
            d.ellipse([ex - rx, cy - ry, ex + rx, cy + ry], fill=(255, 255, 255, 255), outline=ink, width=int(r * .12))
            if not blink:
                pr = r * (0.28 if emo == "shock" else 0.5)
                px, py = ex + look[0] * r * .45, cy + look[1] * r * .3
                d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=ink); d.ellipse([px - pr * .1, py - pr * .7, px + pr * .5, py - pr * .1], fill=(255, 255, 255, 255))
                if emo == "smug": d.rectangle([ex - rx - 2, cy - ry - 2, ex + rx + 2, cy - ry * .15], fill=(0, 0, 0, 0)); d.line([ex - rx, cy - ry * .15, ex + rx, cy - ry * .15], fill=ink, width=int(r * .2))
        by = cy - r * 1.5 - (r * .35 if emo == "shock" else 0)
        if emo == "angry": d.line([ex - sgn * r * 1.1, by - r * .45, ex + sgn * r * .9, by + r * .35], fill=ink, width=int(r * .28))
        elif emo == "sad": d.line([ex - sgn * r * 1.0, by + r * .35, ex + sgn * r * 1.0, by - r * .3], fill=ink, width=int(r * .22))
        elif emo in ("smug", "shock", "sweat"): d.line([ex - r, by, ex + r, by - (r * .25 if sgn > 0 and emo == "smug" else 0)], fill=ink, width=int(r * .2))
        if emo in ("happy", "love"): d.ellipse([ex - r * 1.1, cy + r * .9, ex + r * 1.1, cy + r * 1.6], fill=(255, 120, 140, 110))
    my = cy + r * 2.5; mw = r * (1.0 + 0.9 * o)
    if emo == "shock": o = max(o, 0.7)
    if o > 0.12:
        mh = r * (0.25 + 1.5 * o) * (0.9 if emo != "shock" else 1.15)
        d.ellipse([cx - mw, my - mh * .4, cx + mw, my + mh * .8], fill=(90, 25, 35, 255), outline=ink, width=int(r * .14))
        d.ellipse([cx - mw * .6, my + mh * .25, cx + mw * .6, my + mh * .8], fill=(240, 110, 130, 255))
    elif emo == "angry" or emo == "sad": d.arc([cx - mw, my - r * .4, cx + mw, my + r * .9], 200, 340, fill=ink, width=int(r * .2))
    elif emo == "smug": d.arc([cx - mw, my - r * .9, cx + mw, my + r * .4], 20, 160, fill=ink, width=int(r * .2)); d.line([cx + mw, my - r * .1, cx + mw * 1.25, my - r * .45], fill=ink, width=int(r * .2))
    else: d.arc([cx - mw, my - r * .9, cx + mw, my + r * .5], 20, 160, fill=ink, width=int(r * .2))
    L = L.resize((w, h), Image.LANCZOS); im.alpha_composite(L)


FX = {"angry": "💢", "shock": "❗", "sweat": "💦", "happy": "✨", "sad": "💧", "love": "💖", "smug": "😏"}


class Char:
    def __init__(s, c, idx, n):
        s.id, s.name, s.color = c["id"], c["name"], fx.VIV[idx % len(fx.VIV)]
        s.size = c.get("size", 250); s.base = fx.vivid(sticker(c["emoji"], s.size, "#ffffff"), 1.35); s.aura = fx.aura(s.color, s.base.width, s.base.height, 150)
        s.face = c.get("face", [0, 0.05, 1.0]); s.idx = idx
        xs = {3: [280, 640, 1000], 4: [215, 485, 800, 1065], 2: [380, 900]}.get(n) or [int(W * (i + .5) / n) for i in range(n)]
        s.x = xs[idx]; s.y = 520; s.k = 1.0; s.phi = 0.0
        a = np.asarray(s.base).copy(); a[..., :3] = (a[..., :3] * 0.5).astype(np.uint8); s.back = Image.fromarray(a, "RGBA").transpose(Image.FLIP_LEFT_RIGHT)

    def render(s, emo, o, t, speaking, look, blink):
        im = s.base.copy(); w, h = im.size
        draw_face(im, w * (0.5 + s.face[0]), h * (0.5 + s.face[1]), w * 0.085 * s.face[2], emo, o, blink, look, t)
        return im


# ---------------- thẻ, phụ đề ----------------
def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for wd in words:
        tr = (cur + " " + wd).strip()
        if d.textlength(tr, font=f) <= maxw: cur = tr
        else:
            if cur: lines.append(cur)
            cur = wd
    if cur: lines.append(cur)
    return lines


def draw_subtitle(img, text, prog, who_name, color, narr):
    d = ImageDraw.Draw(img, "RGBA"); f = font(38); lines = wrap(d, text, f, 1120)[:4]
    lh = 46; bh = lh * len(lines) + 20; y0 = H - bh - 14
    d.rounded_rectangle([60, y0, W - 60, y0 + bh], 22, fill=(15, 15, 30, 205))
    if who_name:
        tw = d.textlength(who_name, font=font(26)) + 36; d.rounded_rectangle([60, y0 - 38, 60 + tw, y0 + 2], 16, fill=hexrgb(color) + (255,)); d.text((78, y0 - 36), who_name, font=font(26), fill=(255, 255, 255, 255))
    total = sum(len(l.split()) for l in lines); done = int(prog * total + 0.5); k = 0
    for i, ln in enumerate(lines):
        x = (W - d.textlength(ln, font=f)) / 2
        for wd in ln.split():
            col = (255, 224, 90, 255) if k < done else ((200, 215, 230, 255) if narr else (255, 255, 255, 255))
            d.text((x, y0 + 10 + i * lh), wd, font=f, fill=col, stroke_width=2, stroke_fill=(10, 10, 25, 255)); x += d.textlength(wd + " ", font=f); k += 1


def draw_card(img, card, p):
    d = ImageDraw.Draw(img, "RGBA"); big = font(44); sm = font(26)
    lines = wrap(d, card.get("s", ""), big, 760)[:3]; h = 70 + 54 * len(lines); w = 860
    y = int(-h + (h + 36) * ease(p)); x = (W - w) // 2
    d.rounded_rectangle([x + 6, y + 8, x + w + 6, y + h + 8], 28, fill=(0, 0, 0, 70))
    d.rounded_rectangle([x, y, x + w, y + h], 28, fill=(255, 255, 255, 245))
    d.rounded_rectangle([x, y, x + w, y + 46], 28, fill=hexrgb(card.get("c", "#ff7a3d")) + (255,)); d.rectangle([x, y + 30, x + w, y + 46], fill=hexrgb(card.get("c", "#ff7a3d")) + (255,))
    d.text((x + 24, y + 8), card.get("t", "Kiến thức"), font=sm, fill=(255, 255, 255, 255))
    for i, ln in enumerate(lines): d.text((x + 30, y + 58 + i * 54), ln, font=big, fill=(30, 35, 60, 255))


# ---------------- dựng tập ----------------
def envelope(wav, n):
    seg = np.abs(wav); k = max(1, len(wav) // max(1, n))
    e = np.array([seg[i * k:(i + 1) * k].mean() if i * k < len(seg) else 0 for i in range(n)])
    e = e / (np.percentile(e, 92) + 1e-6); return np.clip(e, 0, 1)


def ring_pos(phi):
    """Vòng quay 3D giả: phi=0 là điểm gần khán giả nhất. Trả (x, độ gần k 0..1)."""
    phi %= 2 * math.pi
    return W / 2 + 430 * math.sin(phi) + 150 * math.sin(phi / 2), (math.cos(phi) + 1) / 2


def cast_focus(L, chars, lt):
    """Câu dẫn 'Bốn nhân vật hôm nay: A, B, C, D': đọc tên ai thì zoom vào người đó. Trả (nhân vật, độ zoom 0..1, tiến độ)."""
    if not L.get("narr") or "nhân vật hôm nay" not in L["text"]: return None, 0.0, 0.0
    tx = L["text"]; n = max(1, len(tx)); dur = max(0.5, L["dur"]); base = tx.find("hôm nay")
    pos = []
    for c in chars:
        p = tx.find(c.name, base)
        if p >= 0: pos.append((p, c))
    pos.sort(key=lambda x: x[0])
    for k, (p, c) in enumerate(pos):
        a = p / n * dur - 0.15
        b = (pos[k + 1][0] / n * dur - 0.15) if k + 1 < len(pos) else (p + len(c.name)) / n * dur + 0.9
        if a <= lt < b:
            h = min(1.0, (lt - a) / 0.25, (b - lt) / 0.2 + 0.0)
            return c, max(0.0, min(1.0, h)), (lt - a) / max(0.3, b - a)
    return None, 0.0, 0.0


def build_frames(ep, timeline, out_video, total, progress=True):
    """timeline: list dict {i, t0, dur, env(np), who, text, emo, card, scene, react, narr}"""
    chars = [Char(c, i, len(ep["characters"])) for i, c in enumerate(ep["characters"])]
    byid = {c.id: c for c in chars}
    scenes = ep["scenes"]; bgs = [make_bg(s, seed=i + 7) for i, s in enumerate(scenes)]
    nf = int(total * FPS) + 1
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", out_video]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    cam = np.array([W / 2, H / 2, 1.0]); li = 0; rot = 0.0; tw0 = {}; rnd = random.Random(5); blink_at = {c.id: rnd.uniform(1, 3) for c in chars}
    ev = fx.season()
    if ep.get("moi"): ev = {**ev, "rate": 0.0, "badge": None}      # bỏ hạt rơi, nhãn lễ để không che mặt nhân vật
    parts = fx.Parts(ev); lastli = -1
    for f in range(nf):
        t = f / FPS
        while li + 1 < len(timeline) and t >= timeline[li + 1]["t0"]: li += 1
        L = timeline[li]; lt = t - L["t0"]; speaking = lt <= L["dur"]; newl = li != lastli; lastli = li
        sc = L["scene"]; ox = int(40 + 30 * math.sin(t / 7)); oy = int(15 + 8 * math.sin(t / 5))
        base = bgs[sc].crop((ox, oy, ox + W, oy + H)).convert("RGBA"); moi = ep.get("moi")
        e = float(L["env"][min(len(L["env"]) - 1, max(0, int(lt * FPS)))]) if speaking and len(L["env"]) else 0.0
        spk = byid.get(L["who"]); feat, hl, fp = cast_focus(L, chars, lt); parts.step(spk, e, L["emo"], newl); parts.draw(parts.amb, base, emoji_img); fx.decor(base, ev, t, emoji_img)
        foc = feat or spk
        if foc is not None:
            tgt = -2 * math.pi * foc.idx / len(chars); dd = (tgt - rot + math.pi) % (2 * math.pi) - math.pi; rot += dd * 0.14
        for c in chars:
            c.phi = 2 * math.pi * c.idx / len(chars) + rot; c.x, c.k = ring_pos(c.phi); c.y = 520 - 70 * (1 - c.k)
        for c in sorted(chars, key=lambda c: c.k):
            emo = L["emo"] if c is spk else L.get("react", {}).get(c.id, "neutral")
            if t > blink_at[c.id]: blink_at[c.id] = t + rnd.uniform(2, 4.5)
            blink = abs(((t * 1.0) + c.idx * 1.3) % 3.7) < 0.12
            o = e * (1.0 if emo != "shock" else 0.8) if c is spk else 0.0
            look = (0.0, 0.0)
            if spk is not None and c is not spk: look = (1.0 if spk.x > c.x else -1.0, 0.2)
            spr = c.render(emo, o, t, c is spk, look, blink)
            sc_ = (1.0 + (0.06 + 0.05 * e) * (1 if c is spk else 0) + (0.08 * hl if c is feat else 0)) * (0.64 + 0.48 * c.k)
            th = 0.0
            if c is feat: th = 2 * math.pi * ease(min(1.0, max(0.0, fp)))
            elif c is spk and not L["narr"]:
                tw0.setdefault(c.id, t)
                if t - tw0[c.id] < 0.6: th = 2 * math.pi * ease((t - tw0[c.id]) / 0.6)
            wx = math.cos(th); yaw = math.cos(min(0.65, 0.65 * abs(math.sin(c.phi))))
            bob = math.sin(t * 3 + c.idx) * (6 if c is spk else 3)
            if c is spk: bob -= abs(math.sin(lt * 7)) * (10 + 22 * e) * (1.6 if emo == "happy" else 1)
            if emo == "sad" and c is spk: bob += 8
            if not moi: bob += fx.enter(t - 1.0, c.idx)      # tập kiểu mới: nhân vật có mặt từ khung đầu
            if emo == "angry" and c is spk: bob += math.sin(t * 40) * 4
            if emo == "shock" and c is not spk: bob -= 8
            w2, h2 = int(spr.width * sc_), int(spr.height * sc_)
            if wx < -0.02: spr = c.back
            w2 = max(6, int(w2 * yaw * max(0.05, abs(wx))))
            spr2 = spr.resize((w2, h2), Image.BILINEAR)
            px, py = int(c.x - w2 / 2), int(c.y - h2 + bob + 24)
            sh = Image.new("RGBA", (w2, 40), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse([w2 // 6, 4, w2 - w2 // 6, 36], fill=(0, 0, 0, 70)); base.alpha_composite(sh, (px, int(c.y - 10)))
            ag = c.aura; base.alpha_composite(ag, (int(c.x - ag.width / 2), int(py + h2 / 2 - ag.height / 2))) if (c is spk or c is feat) else None
            base.paste(spr2, (px, py), spr2)
            if emo in FX and (c is spk or emo in ("shock", "sweat", "sad")):
                pulse = 1 + 0.15 * math.sin(t * 10); fe = emoji_img(FX[emo], int(70 * pulse)); base.paste(fe, (int(c.x + spr.width * .28), int(py + 6)), fe)
            d = ImageDraw.Draw(base, "RGBA"); nm = c.name; tw = d.textlength(nm, font=font(24)) + 28
            d.rounded_rectangle([c.x - tw / 2, c.y + 4, c.x + tw / 2, c.y + 40], 14, fill=hexrgb(c.color) + (235,)); d.text((c.x - tw / 2 + 14, c.y + 6), nm, font=font(24), fill=(255, 255, 255, 255))
        parts.draw(parts.fg, base, emoji_img)
        frame = np.asarray(base.convert("RGB"))
        # máy quay giả
        if spk is not None:
            tz = 1.02 + 0.03 * e + (0.05 if L["emo"] in ("shock", "angry") else 0); tx, ty = spk.x * .6 + W / 2 * .4, 400
        else: tz, tx, ty = 1.0, W / 2, H / 2
        if feat is not None: tz, tx, ty = 1.0 + 0.6 * hl, feat.x, 410
        else: tz += 0.08 * max(0.0, 1 - lt / 0.35) + 0.02 * math.sin(t * 0.9)
        if moi and spk is not None and feat is None:      # đổi cỡ cảnh theo câu: rộng, vừa, cận
            tz += 0.42 if L.get("stop") else 0.26 if L["emo"] in ("shock", "angry") else (0.0, 0.15, 0.06)[L["i"] % 3]; tx, ty = spk.x, 395
            if newl: cam = np.array([cam[0] * .35 + tx * .65, cam[1] * .35 + ty * .65, tz + 0.05])
        cam += (np.array([tx, ty, tz]) - cam) * (0.22 if feat is not None else 0.08); z = cam[2]
        cx = min(max(cam[0], W / (2 * z)), W - W / (2 * z)); cy = min(max(cam[1], H / (2 * z)), H - H / (2 * z))
        from . import hieuung
        qx, qy, fl = hieuung.shake(L, lt) if moi else (0, 0, 0)
        M = np.float32([[z, 0, W / 2 - z * cx + qx], [0, z, H / 2 - z * cy + qy]])
        frame = cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        if fl: frame = (frame * (1 - fl) + 255 * fl).astype(np.uint8)
        # chuyển cảnh: tối nhanh quanh điểm cắt
        fade = 1.0
        if L.get("cut"):
            if lt < 0.18: fade = 0.35 + 0.65 * (lt / 0.18)
        if t > total - 0.8: fade = min(fade, max(0, (total - t) / 0.8))
        if t < 0.3: fade = min(fade, 0.3 + t / 0.3 * .7)
        if fade < 0.999: frame = (frame * fade).astype(np.uint8)
        frame = fx.vig(frame); img = Image.fromarray(frame); ui = ImageDraw.Draw(img, "RGBA"); fx.badge(img, ev, font, emoji_img)
        intro = t < ep.get("intro_len", fx.INTRO)
        if False:
            ui.rounded_rectangle([30, 26, 30 + ui.textlength(ep["title"], font=font(30)) + 120, 82], 20, fill=(15, 15, 30, 215)); ui.text((48, 34), f"TẬP {ep.get('no', 1)}", font=font(24), fill=(255, 200, 80, 255)); ui.text((148, 36), ep["title"], font=font(30), fill=(255, 255, 255, 255))
        if L.get("card") and lt > 0.15:
            span = max(2.5, L["dur"] + 1.5) if not L["card"].get("k") else L["dur"] + 0.4
            p = min(lt - 0.15, 0.5) / 0.5 if lt - 0.15 < span - 0.5 else max(0, (span - (lt - 0.15)) / 0.5)
            if lt - 0.15 < span: draw_card(img, L["card"], p)
        prog = min(1.0, lt / max(0.1, L["dur"])) if speaking else 1.0
        if moi and t < timeline[0]["t0"]:      # câu hỏi đập vào mắt ngay khung đầu, không màn chào
            dd = ImageDraw.Draw(img); f0, ls0 = font(112), wrap(dd, ep["big"], font(112), 1180); k0 = 1 + 0.25 * max(0, 1 - t / 0.2)
            f0 = font(int(112 * k0)); y0 = 110 - 40 * (len(ls0) > 1)
            for q, ln in enumerate(ls0): dd.text(((W - dd.textlength(ln, font=f0)) / 2, y0 + q * 128), ln, font=f0, fill=[(255, 230, 60), (255, 255, 255)][q % 2], stroke_width=12, stroke_fill=(20, 10, 45))
        elif moi:
            draw_subtitle(img, L["text"], prog, None if L["narr"] else spk.name, spk.color if spk else "#555", L["narr"]); hieuung.draw(img, L, lt, [(1010, 175), (270, 175)], 190, 560)
        elif intro: fx.intro(img, t, ep, font, emoji_img, wrap)
        else: draw_subtitle(img, L["text"], prog, None if L["narr"] else spk.name, spk.color if spk else "#555", L["narr"])
        pr.stdin.write(np.asarray(img).tobytes())
    pr.stdin.close(); pr.wait()


def thumbnail(ep, path):
    """Ảnh bìa: 2 mặt to đối nhau + tối đa 2 dòng chữ rất to, đọc được trên điện thoại."""
    chars = {c["id"]: c for c in ep["characters"]}; t = ep.get("thumb", {}); ids = t.get("ids", [c["id"] for c in ep["characters"][:2]])[:2]
    bg = make_bg(ep["scenes"][0], 3).crop((50, 20, 50 + W, 20 + H)).filter(ImageFilter.GaussianBlur(5)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(ov).rectangle([0, 0, W, 300], fill=(15, 8, 45, 150)); bg.alpha_composite(ov.filter(ImageFilter.GaussianBlur(50)))
    xs = [300, 980] if len(ids) == 2 else [640]
    for i, cid in enumerate(ids):
        c = Char({**chars[cid], "size": 440}, i, 2); emo = t.get("emo", ["angry", "shock"])[i % 2]
        spr = c.render(emo, 0.9, 0, True, (1 if i == 0 else -1, 0), False).rotate(7 if i == 0 else -7, expand=True, resample=Image.BICUBIC)
        a = fx.aura(c.color, spr.width, spr.height, 200); bg.paste(a, (int(xs[i] - a.width / 2), int(480 - a.height / 2)), a); bg.paste(spr, (int(xs[i] - spr.width / 2), int(480 - spr.height / 2)), spr)
    d = ImageDraw.Draw(bg); title = t.get("text", ep["title"])
    for sz in (128, 116, 104, 92, 80, 70):
        f = font(sz); lines = wrap(d, title, f, 1200)
        if len(lines) <= 2 and all(d.textlength(x, font=f) <= 1200 for x in lines): break
    for i, ln in enumerate(lines[:3]):
        d.text(((W - d.textlength(ln, font=f)) / 2, 22 + i * (sz + 14)), ln, font=f, fill=[(255, 230, 60), (255, 255, 255)][i % 2], stroke_width=11, stroke_fill=(20, 10, 45))
    bg.convert("RGB").save(path, quality=92)
