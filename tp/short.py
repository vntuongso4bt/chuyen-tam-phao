"""Video dọc 1080x1920 dưới 60 giây (YouTube Shorts + Facebook Reel), lấy kịch bản từ data/shorts/all.json.
Không màn chào: nhân vật nói ngay giây đầu. python -m tp.short --id ot --out out/s [--fake-tts]"""
import argparse, json, math, os, random, shutil, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from . import audio, render, fx, hieuung
from .render import font, wrap, hexrgb, ease

W, H, FPS = 1080, 1920, 24
FLOOR = 1190          # chân nhân vật; phía dưới dành cho phụ đề và nút của ứng dụng
FN = "data/shorts/all.json"


def big_emoji(ch, size):
    im = render.emoji_hd(ch)
    if im is None: return render.emoji_img(ch, size)
    r = size / max(im.size); return im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))), Image.BILINEAR)


def sticker(ch, size):
    import cv2
    e = big_emoji(ch, size); pad = 30
    a = np.zeros((e.height + 2 * pad, e.width + 2 * pad), np.uint8); a[pad:pad + e.height, pad:pad + e.width] = np.array(e.split()[3])
    m = cv2.GaussianBlur(cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (37, 37))), (5, 5), 0)
    base = np.full((*a.shape, 4), 255, np.uint8); base[..., 3] = m
    im = Image.fromarray(base, "RGBA"); im.alpha_composite(e, (pad, pad)); return im


class Ch:
    def __init__(s, c, i):
        s.id, s.name, s.color, s.face, s.idx = c["id"], c["name"], fx.VIV[i % len(fx.VIV)], c.get("face", [0, 0.05, 1]), i
        s.base = sticker(c["emoji"], 560); s.aura = fx.aura(s.color, 560, 560, 170); s.x = s.k = None; s.cache = {}

    def draw(s, emo, o, look, blink, size):
        key = (emo, round(o * 5), round(look[0]), blink, size // 6)
        if key not in s.cache:
            im = s.base.copy(); w, h = im.size
            render.draw_face(im, w * (0.5 + s.face[0]), h * (0.47 + s.face[1]), w * 0.085 * s.face[2], emo, round(o * 5) / 5, blink, look, 0)
            r = size / max(w, h); s.cache[key] = im.resize((int(w * r), int(h * r)), Image.BILINEAR)
        return s.cache[key]


def chunks(text, n=4):
    """Chia câu thành cụm ngắn, ngắt ở dấu câu; trả danh sách danh sách từ."""
    out, cur = [], []
    for w in text.split():
        cur.append(w)
        if len(cur) >= n or (w[-1] in ".,!?:" and len(cur) >= 2): out.append(cur); cur = []
    if cur:
        if len(cur) == 1 and out: out[-1] += cur
        else: out.append(cur)
    return out


def outlined(d, xy, s, f, fill, sw=7):
    d.text(xy, s, font=f, fill=fill, stroke_width=sw, stroke_fill=(20, 12, 45, 255))


def fit(d, text, maxw, sizes, maxl):
    for sz in sizes:
        f = font(sz); ls = wrap(d, text, f, maxw)
        if len(ls) <= maxl and all(d.textlength(l, font=f) <= maxw for l in ls): break
    return f, sz, ls


def frames(sp, tl, total, path):
    cs = [Ch(c, i) for i, c in enumerate(sp["characters"])]; by = {c.id: c for c in cs}
    def scene(nm):
        b = render.make_bg(nm, 7); k = H / b.height; b = b.resize((int(b.width * k), H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(3))
        sh = Image.new("RGBA", b.size, (10, 5, 40, 0)); sd = ImageDraw.Draw(sh)
        sd.rectangle([0, 0, b.width, 470], fill=(10, 5, 40, 90)); sd.rectangle([0, 1330, b.width, H], fill=(10, 5, 40, 110)); b = b.convert("RGBA"); b.alpha_composite(sh.filter(ImageFilter.GaussianBlur(60))); return b
    bgs = [scene(x) for x in sp.get("scenes") or [sp["scene"]]]; z = 1.55
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", path]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    li = 0; pan = None; n = len(cs)
    for fi in range(int(total * FPS)):
        t = fi / FPS
        while li + 1 < len(tl) and t >= tl[li + 1]["t0"]: li += 1
        L = tl[li]; lt = t - L["t0"]; talk = 0 <= lt <= L["dur"] or fi < 2; spk = by[L["who"]]
        e = float(L["env"][min(len(L["env"]) - 1, max(0, int(lt * FPS)))]) if talk else 0.0
        if fi < 2: e = 0.9      # khung đầu: miệng mở to, không đứng im
        b = bgs[L.get("scene", 0) % len(bgs)]; tp = (b.width - W) * (0.2 + 0.6 * spk.idx / max(1, n - 1)); pan = tp if pan is None else pan + (tp - pan) * 0.12
        fr = b.crop((int(pan), 0, int(pan) + W, H)).convert("RGB")
        others = [c for c in cs if c is not spk]; pos = {spk.id: (W / 2, 1.0)}
        for j, c in enumerate(others): pos[c.id] = ((155 if j == 0 else W - 155), 0.0)
        if len(others) == 1: pos[others[0].id] = (210 if others[0].idx < spk.idx else W - 210, 0.0)
        for c in cs:
            x, kk = pos[c.id]
            if c.x is None: c.x, c.k = x, kk
            c.x += (x - c.x) * 0.24; c.k += (kk - c.k) * 0.24
        punch = 0.10 * max(0.0, 1 - lt / 0.3) if lt >= 0 else 0
        for c in sorted(cs, key=lambda c: c.k):
            me = c is spk; emo = L["emo"] if me else ("sweat" if L["emo"] == "angry" else "shock" if L["emo"] == "shock" else "neutral")
            blink = ((t + c.idx * 1.3) % 3.4) < 0.1 and t > 1
            size = int((270 + 370 * c.k) * (1 + (0.05 * e + punch if me else 0)))
            im = c.draw(emo, e if me else 0, (0, 0) if me else ((1 if spk.x > c.x else -1), 0.2), blink, size)
            hop = abs(math.sin(lt * 7)) * (12 + 26 * e) if me and talk else 5 * math.sin(t * 3 + c.idx)
            dx = 7 * math.sin(t * 45) if me and emo == "angry" else 0
            by_ = FLOOR - 330 * (1 - c.k); x, y = int(c.x - im.width / 2 + dx), int(by_ - im.height - hop)
            d = ImageDraw.Draw(fr, "RGBA"); d.ellipse([c.x - im.width * .35, by_ - 16, c.x + im.width * .35, by_ + 24], fill=(0, 0, 0, 80))
            if me: a = c.aura.resize((int(im.width * 1.22), int(im.height * 1.22))); fr.paste(a, (int(c.x - a.width / 2), int(y + im.height / 2 - a.height / 2)), a)
            fr.paste(im, (x, y), im)
            if me and emo in render.FX: q = big_emoji(render.FX[emo], int(120 * (1 + 0.12 * math.sin(t * 10)))); fr.paste(q, (int(c.x + im.width * .30), y - 10), q)
            f = font(38 if me else 28); tw = d.textlength(c.name, font=f); hh = 58 if me else 44; ny = by_ + 14
            d.rounded_rectangle([c.x - tw / 2 - 22, ny, c.x + tw / 2 + 22, ny + hh], hh // 2, fill=hexrgb(c.color) + (245,)); d.text((c.x - tw / 2, ny + (5 if me else 5)), c.name, font=f, fill="white")
        if sp.get("moi"):      # cận cảnh, rung, chớp
            tz = 1.30 if L["stop"] else 1.14 if L["emo"] in ("shock", "angry") else 1.0; z += (tz - z) * (0.5 if lt < 0.2 else 0.12); qx, qy, fl = hieuung.shake(L, max(0, lt)); cw, chh = W / z, H / z; x0, y0_ = (W - cw) / 2 - qx * 1.5, 860 - chh * 0.45 - qy * 1.5
            fr = fr.transform((W, H), Image.AFFINE, (1 / z, 0, x0, 0, 1 / z, y0_), Image.BILINEAR)
            if fl: fr = Image.blend(fr, Image.new("RGB", (W, H), "white"), fl)
        d = ImageDraw.Draw(fr, "RGBA")
        f, sz, ls = fit(d, sp["hook"], 940, (92, 84, 76, 68), 2)     # câu hỏi giữ trên màn hình suốt video
        if t < 0.3: f = font(int(sz * (1 + 0.12 * (1 - t / 0.3))))      # chữ đập vào ở khung đầu
        y0 = 190
        for i, ln in enumerate(ls): outlined(d, ((W - d.textlength(ln, font=f)) / 2, y0 + i * (sz + 18)), ln, f, (255, 226, 70, 255) if i % 2 == 0 else (120, 230, 255, 255), 9)
        if sp.get("moi"): hieuung.draw(fr, L, lt, [(800, 515), (280, 515)], 250, 640); d = ImageDraw.Draw(fr, "RGBA")
        if talk:      # phụ đề từng cụm, từ đang đọc nổi màu
            cc = L["ch"]; tot = sum(len(w) + 1 for c_ in cc for w in c_); at = lt / L["dur"] * tot; acc = 0
            for c_ in cc:
                ln_ = sum(len(w) + 1 for w in c_)
                if at < acc + ln_ or c_ is cc[-1]: break
                acc += ln_
            f, sz, ls = fit(d, " ".join(c_), 940, (80, 74, 68, 62), 1); y = 1425 if sp.get("moi") else 1370; a = acc
            for ln in ls:
                x = (W - d.textlength(ln, font=f)) / 2
                for w in ln.split():
                    on = a <= at < a + len(w) + 1; outlined(d, (x, y), w, f, (255, 226, 70, 255) if on else (255, 255, 255, 255), 8); a += len(w) + 1; x += d.textlength(w + " ", font=f)
                y += sz + 16
        d.rectangle([0, 0, int(W * t / total), 10], fill=(255, 90, 60, 255))
        pr.stdin.write(fr.convert("RGB").tobytes())
        if fi == 12: fr.convert("RGB").save(os.path.join(os.path.dirname(path), "cover.jpg"), quality=92)
    pr.stdin.close(); pr.wait()


def build(sp, out, fake=False):
    os.makedirs(out, exist_ok=True); tmp = tempfile.mkdtemp(prefix="ts_"); vo = {c["id"]: c["voice"] for c in sp["characters"]}
    t = 0.05; tl = []; speech = []; ev = []
    for i, l in enumerate(sp["lines"]):
        wav = f"{tmp}/l{i}.wav"; audio.tts_line(l["text"], vo[l["who"]], wav, tmp, fake, l["emo"]); w = audio.read_wav(wav)
        w = audio.trim(w)
        dur = len(w) / audio.SR
        tl.append(dict(i=i, text=l["text"], show=l.get("show"), sfx=l.get("sfx"), stop=l.get("stop"), scene=l.get("scene", 0), t0=t, dur=dur, who=l["who"], emo=l["emo"], ch=chunks(l["text"]), env=render.envelope(w, int(dur * FPS) + 3))); speech.append((t, w))
        if sp.get("moi"): ev += hieuung.sounds(tl[-1], t)
        elif l["emo"] in audio.EMO_SFX: ev.append((t + .02, audio.EMO_SFX[l["emo"]]))
        t += dur + 0.05 + (0.22 if l.get("stop") else 0)
    total = t + 0.15
    if sp.get("moi") and not sp["lines"][0].get("sfx"): ev.append((0.0, "thud"))
    mix = audio.mix(total, speech, ev, mood=sp.get("mood"), stops=[(x["t0"], x["t0"] + x["dur"]) for x in tl if x.get("stop")]); audio.write_wav(f"{tmp}/m.wav", mix); frames(sp, tl, total, f"{tmp}/v.mp4")
    final = f"{out}/final.mp4"
    subprocess.run(["ffmpeg", "-y", "-i", f"{tmp}/v.mp4", "-i", f"{tmp}/m.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", final], check=True, stderr=subprocess.DEVNULL)
    shutil.copy(f"{tmp}/cover.jpg", f"{out}/thumb.jpg"); shutil.rmtree(tmp, ignore_errors=True); return final, total


def kho():
    """Kịch bản viral mới đứng trước, rồi tới kho cũ."""
    return hieuung.load(hieuung.NGAN) + (json.load(open(FN)) if os.path.exists(FN) else [])


GIU = {"v1"}      # tạm giữ lại, không tự đăng (thầy yêu cầu 31/12)


def pick(st):
    return next((s for s in kho() if s["id"] not in st.get("shorts_done", []) and s["id"] not in GIU), None)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--id"); ap.add_argument("--out", default="out/s"); ap.add_argument("--fake-tts", action="store_true"); a = ap.parse_args()
    print(build(next(s for s in kho() if not a.id or s["id"] == a.id), a.out, a.fake_tts))
