"""Hiệu ứng dùng chung cho tập dài kiểu mới và video ngắn: hình/con số bật đúng từ đang nói, rung, chớp, cận cảnh.
Dòng thoại gọn: [ai, cảm xúc, cảnh, lời, [[từ khóa, hình hoặc chữ], ...], tiếng động, 1 = khoảng lặng + cận cảnh]"""
import json, math, os, re
from PIL import Image, ImageDraw
from . import render, audio

E_RE = re.compile("(?:[\U0001F1E6-\U0001F1FF]{2}|[0-9]\ufe0f?\u20e3|[\u2190-\u2bff\U0001F000-\U0001FAFF]\ufe0f?(?:\u200d[\u2190-\u2bff\U0001F000-\U0001FAFF]\ufe0f?)*)")
VO = ["namminh_nhanh", "hoaimy_cao", "namminh_tram", "hoaimy_tram"]
TAP, NGAN = "data/tap_moi.json", "data/shorts/viral.json"
_img = {}


def expand(x):
    """Đổi kịch bản gọn thành cấu trúc đầy đủ."""
    ls = []
    for l in x["lines"]:
        l = list(l) + [None] * (7 - len(l))
        ls.append(dict(who=l[0], emo=l[1], scene=l[2] or 0, text=l[3], show=l[4] or [], sfx=l[5], stop=bool(l[6]), react={}))
    e = {k: v for k, v in x.items() if k not in ("chars", "lines")}
    e["characters"] = [dict(id=c[0], name=c[1], emoji=c[2], color="#00b4ff", voice=c[3] if len(c) > 3 else VO[i % 4], face=[0, 0.05, 1]) for i, c in enumerate(x["chars"])]
    e["lines"] = ls; e.setdefault("narrator_voice", "hoaimy"); e["moi"] = 1; return e


def load(fn):
    return [expand(x) for x in json.load(open(fn))] if os.path.exists(fn) else []


def picture(s, size):
    """Ảnh của một cụm hình/chữ; chữ có nền nghiêng nổi bật."""
    if (s, size) in _img: return _img[(s, size)]
    parts = []; p = 0
    for m in E_RE.finditer(s):
        if s[p:m.start()].strip(): parts.append(("t", s[p:m.start()].strip()))
        parts.append(("e", m.group())); p = m.end()
    if s[p:].strip(): parts.append(("t", s[p:].strip()))
    has = any(k == "t" for k, _ in parts); n = sum(k == "e" for k, _ in parts); es = int(size * (0.62 if has or n > 2 else 0.8 if n == 2 else 1)); ims = []
    for k, v in parts:
        if k == "e": ims.append(render.emoji_big(v, es))
        else:
            f = render.font(int(size * 0.5)); d0 = ImageDraw.Draw(Image.new("L", (1, 1))); w = int(d0.textlength(v, font=f)); im = Image.new("RGBA", (w + 24, int(size * 0.72)), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((12, size * 0.05), v, font=f, fill=(255, 255, 255), stroke_width=max(3, size // 40), stroke_fill=(20, 10, 45)); ims.append(im)
    W = sum(i.width for i in ims) + 14 * (len(ims) - 1); H = max(i.height for i in ims); pad = 26 if has else 6
    out = Image.new("RGBA", (W + 2 * pad, H + 2 * pad), (0, 0, 0, 0))
    if has: ImageDraw.Draw(out).rounded_rectangle([3, 3, out.width - 4, out.height - 4], 30, fill=(255, 45, 95, 245), outline=(255, 255, 255), width=6)
    x = pad
    for i in ims: out.alpha_composite(i, (x, pad + (H - i.height) // 2)); x += i.width + 14
    _img[(s, size)] = out; return out


def cues(L):
    """[(giây trong câu, hình)] theo vị trí từ khóa trong lời thoại."""
    t = L["text"].lower(); n = max(1, len(t)); return [(max(0.0, t.find(k.lower()) / n * L["dur"] - 0.05), v) for k, v in L.get("show") or []]


def draw(img, L, lt, spots, size, maxw):
    """Vẽ hình đang bật; đổi chỗ trái/phải theo từng hình."""
    cs = cues(L)
    for i, (a, v) in enumerate(cs):
        b = min(cs[i + 1][0] if i + 1 < len(cs) else 99, max(a + 1.0, L["dur"] + 0.1))
        if not a <= lt < b: continue
        x = (lt - a) / 0.22; s = 1 if x >= 1 else 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2; s = max(0.05, s) * (1 + 0.03 * math.sin(lt * 8))
        im = picture(v, size); s *= min(1, maxw / im.width); im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
        im = im.rotate(5 * math.sin(lt * 5) + (-4 if (L["i"] + i) % 2 else 4), expand=True, resample=Image.BILINEAR)
        cx, cy = spots[(L["i"] + i) % len(spots)]; cx = min(max(cx, im.width // 2 + 14), img.width - im.width // 2 - 14)
        img.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)


def sounds(L, t):
    """Tiếng động của câu + tiếng 'pop' nhỏ khi hình bật."""
    ev = [(t + a, "bup") for a, _ in cues(L)]
    if L.get("sfx"): ev.append((t + (L["dur"] + 0.02 if L["sfx"] in ("drum", "gasp") else 0.0), L["sfx"]))
    return ev


def shake(L, lt):
    """Độ rung khung hình và độ chớp sáng."""
    if L.get("sfx") in ("thud", "thunder", "gavel") and lt < 0.45:
        k = 1 - lt / 0.45; return (14 * k * math.sin(lt * 90), 10 * k * math.cos(lt * 77), 0.75 * max(0, 1 - lt / 0.18) if L["sfx"] == "thunder" else 0)
    return 0, 0, 0
