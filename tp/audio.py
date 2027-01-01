"""Âm thanh: TTS nhiều giọng, SFX và nhạc nền tạo bằng mã, trộn có hạ nhạc khi có thoại."""
import asyncio, os, subprocess, wave, math, random
import numpy as np

SR = 24000
VOICES = {  # id giọng -> (voice edge-tts, rate, pitch)
    "hoaimy_cao": ("vi-VN-HoaiMyNeural", "+26%", "+18Hz"),
    "hoaimy_tram": ("vi-VN-HoaiMyNeural", "+17%", "+5Hz"),
    "hoaimy": ("vi-VN-NamMinhNeural", "+6%", "-9Hz"),  # giọng dẫn: nam Bắc trầm, chắc, mạnh mẽ
    "namminh_tram": ("vi-VN-NamMinhNeural", "+14%", "-1Hz"),
    "namminh_nhanh": ("vi-VN-NamMinhNeural", "+28%", "+14Hz"),
    "namminh": ("vi-VN-NamMinhNeural", "+18%", "+6Hz"),
}


def _run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def read_wav(path):
    with wave.open(path, "rb") as w:
        n = w.getnframes(); ch = w.getnchannels()
        a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768
        if ch > 1:
            a = a.reshape(-1, ch).mean(axis=1)
    return a


def trim(w):
    """Cắt khoảng lặng đầu/cuối của giọng đọc để nhịp nhanh."""
    nz = np.where(np.abs(w) > 0.012)[0]
    return w[max(0, nz[0] - 600):min(len(w), nz[-1] + 1400)] if len(nz) else w


def write_wav(path, a):
    a = np.clip(a, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((a * 32767).astype(np.int16).tobytes())


async def _edge(text, voice, rate, pitch, out):
    import edge_tts
    last = None
    for _ in range(4):
        try:
            await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(out)
            if os.path.getsize(out) > 800:
                return
        except Exception as e:  # "No audio was received" hay gặp
            last = e
        await asyncio.sleep(1.5)
    raise RuntimeError(f"edge-tts lỗi: {last}")


def fake_tts(text, wav):
    """Giọng giả (chỉ để thử khung hình khi không có mạng tới edge-tts)."""
    rnd = random.Random(len(text) * 31 + sum(map(ord, text[:20])))
    words = text.split(); out = []
    f0 = rnd.choice([110, 130, 190, 210])
    for wd in words:
        for _ in range(max(1, len(wd) // 3)):
            d = rnd.uniform(0.07, 0.14); n = int(d * SR); t = np.arange(n) / SR
            f = f0 * rnd.uniform(0.9, 1.25)
            s = np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t) + 0.25 * np.sin(6 * np.pi * f * t)
            s *= np.hanning(n) * 0.28
            out.append(s)
        out.append(np.zeros(int(0.07 * SR)))
    write_wav(wav, np.concatenate(out).astype(np.float32))


# cảm xúc -> (cộng tốc độ %, cộng cao độ Hz, mức to của câu so với mức chuẩn dB): giọng gắt, có lên xuống
GAT = {"angry": (10, 12, 2.5), "shock": (9, 16, 2.0), "happy": (6, 8, 1.0), "smug": (1, -5, 0.5), "sweat": (9, 7, 0.5), "sad": (-5, -7, -0.5), "neutral": (4, 0, 0.5)}
MUC_GIONG = 0.17      # RMS chuẩn của mỗi câu thoại


def lam_gat(wav, emo):
    """Giọng dày và gắt hơn: cắt ù, tăng độ rõ vùng 2-5 kHz, nén mạnh, rồi đưa mọi câu về cùng độ to."""
    t = wav + ".g.wav"
    nen = "acompressor=threshold=0.07:ratio=5:attack=4:release=70:makeup=2"
    _run(["ffmpeg", "-y", "-i", wav, "-af", f"highpass=f=95,equalizer=f=300:t=q:w=1:g=-2,equalizer=f=3000:t=q:w=0.9:g=5,equalizer=f=5200:t=q:w=1.2:g=2.5,{nen}", "-ar", str(SR), "-ac", "1", t])
    a = read_wav(t); on = a[np.abs(a) > 0.02]; r = float(np.sqrt((on ** 2).mean())) if len(on) else 0
    if r > 0: a = a * (MUC_GIONG * 10 ** (GAT.get(emo, GAT["neutral"])[2] / 20) / r)
    k = 1.5 if emo in ("angry", "shock") else 1.15
    write_wav(wav, (np.tanh(a * k) / k * 0.98).astype(np.float32)); os.remove(t)


def tts_line(text, voice_id, wav, tmp_dir, fake=False, emo="neutral"):
    if fake:
        fake_tts(text, wav); lam_gat(wav, emo); return
    v, rate, pitch = VOICES.get(voice_id, VOICES["hoaimy"]); g = GAT.get(emo, GAT["neutral"])
    rate = "%+d%%" % (int(rate.strip("%")) + g[0]); pitch = "%+dHz" % (int(pitch.replace("Hz", "")) + g[1])
    mp3 = os.path.join(tmp_dir, os.path.basename(wav) + ".mp3")
    ok = False
    for vv, rr, pp in ((v, rate, pitch), (v, "+0%", "+0Hz"), ("vi-VN-HoaiMyNeural", "+0%", "+0Hz"), ("vi-VN-NamMinhNeural", "+0%", "+0Hz")):
        try:
            asyncio.run(_edge(text, vv, rr, pp, mp3)); ok = True; break
        except Exception as e:
            print("edge-tts lỗi, thử cấu hình khác:", vv, rr, pp, str(e)[:80])
    if not ok:
        raise RuntimeError("edge-tts lỗi ở mọi cấu hình")
    _run(["ffmpeg", "-y", "-i", mp3, "-ar", str(SR), "-ac", "1", wav]); lam_gat(wav, emo)


# ---------- SFX tạo bằng mã ----------
def _env(n, a=0.005, d=0.3):
    t = np.arange(n) / SR
    return np.minimum(t / a, 1) * np.exp(-t / d)


def sfx(name):
    t = lambda d: np.arange(int(d * SR)) / SR
    if name == "ting":
        x = t(0.8); return (np.sin(2 * np.pi * 1568 * x) + 0.4 * np.sin(2 * np.pi * 2349 * x)) * _env(len(x), .002, .18) * 0.35
    if name == "pop":
        x = t(0.15); f = 700 - 3000 * x; return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(x), .001, .04) * 0.5
    if name == "boing":
        x = t(0.5); f = 300 + 250 * np.sin(2 * np.pi * 9 * x) * np.exp(-x * 5); return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(x), .003, .25) * 0.4
    if name == "thud":
        x = t(0.4); f = 110 * np.exp(-x * 9) + 45; return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(x), .002, .12) * 0.8
    if name == "whoosh":
        x = t(0.45); n = np.random.RandomState(1).randn(len(x)); k = np.hanning(len(x)); c = np.cumsum(n); c -= np.convolve(c, np.ones(60) / 60, mode="same"); return c / (np.abs(c).max() + 1e-6) * k * 0.25
    if name == "sparkle":
        out = np.zeros(int(0.7 * SR))
        for i, f in enumerate([1319, 1568, 1976, 2637]):
            s = int(i * 0.07 * SR); x = t(0.35); seg = np.sin(2 * np.pi * f * x) * _env(len(x), .002, .1) * 0.22; out[s:s + len(seg)] += seg[:len(out) - s]
        return out
    if name == "buzz":
        x = t(0.35); return (np.sign(np.sin(2 * np.pi * 95 * x)) * 0.5 + np.sin(2 * np.pi * 190 * x) * 0.3) * _env(len(x), .003, .2) * 0.3
    if name == "gasp":
        x = t(0.3); n = np.random.RandomState(2).randn(len(x)); return n * np.hanning(len(x)) * 0.12
    if name == "bup":
        x = t(0.12); f = 420 + 2600 * x; return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(x), .002, .05) * 0.28
    if name == "tick":
        out = np.zeros(int(1.25 * SR))
        for i in range(4): x = t(0.05); s = int(i * 0.3 * SR); out[s:s + len(x)] += np.sin(2 * np.pi * (1900 if i % 2 else 1500) * x) * _env(len(x), .001, .012) * 0.4
        return out
    if name == "drum":      # ba-đùm-tss
        out = np.zeros(int(0.95 * SR))
        for at, f0 in ((0, 170), (0.16, 120)): x = t(0.25); s = int(at * SR); out[s:s + len(x)] += np.sin(2 * np.pi * np.cumsum(f0 * np.exp(-x * 6) + 40) / SR) * _env(len(x), .001, .09) * 0.8
        x = t(0.5); n = np.random.RandomState(4).randn(len(x)); n = np.diff(n, prepend=0); s = int(0.36 * SR); out[s:s + len(x)] += n * _env(len(x), .001, .12) * 0.16; return out
    if name == "gavel":
        out = np.zeros(int(0.8 * SR))
        for at in (0, 0.2, 0.4): x = t(0.18); s = int(at * SR); out[s:s + len(x)] += (np.sin(2 * np.pi * 330 * x) + 0.6 * np.sin(2 * np.pi * 610 * x)) * _env(len(x), .001, .035) * 0.6
        return out
    if name == "thunder":
        x = t(1.7); n = np.random.RandomState(7).randn(len(x)); c = np.convolve(n, np.ones(90) / 90, mode="same"); c /= np.abs(c).max(); return (c * np.exp(-x * 2.2) * (1 + 0.5 * np.sin(2 * np.pi * 7 * x)) + n * 0.12 * np.exp(-x * 25)) * 0.75
    if name == "fall":
        x = t(0.9); f = 1500 * np.exp(-x * 1.9); return np.sin(2 * np.pi * np.cumsum(f * (1 + .02 * np.sin(2 * np.pi * 14 * x))) / SR) * np.minimum(x / .02, 1) * np.minimum((0.9 - x) / .1, 1) * 0.26
    if name == "siren":
        x = t(0.9); f = 760 + 230 * np.sign(np.sin(2 * np.pi * 3.4 * x)); return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(x / .02, 1) * np.minimum((0.9 - x) / .15, 1) * 0.17
    if name == "ring":
        x = t(0.8); return (np.sin(2 * np.pi * 1050 * x) + np.sin(2 * np.pi * 1320 * x)) * (np.sin(2 * np.pi * 20 * x) > 0) * np.minimum((0.8 - x) / .1, 1) * 0.12
    return np.zeros(10)


EMO_SFX = {"angry": "thud", "shock": "boing", "happy": "ting", "smug": "pop", "sad": "gasp", "sweat": "pop", "love": "sparkle"}


# ---------- nhạc nền ----------
def music(seconds, seed=0):
    rnd = random.Random(seed)
    bpm = rnd.choice([88, 96, 104]); beat = 60 / bpm
    root = rnd.choice([0, 2, 3, 5])  # dịch tông
    prog = [(0, [0, 4, 7]), (9, [0, 3, 7]), (5, [0, 4, 7]), (7, [0, 4, 7])]  # C Am F G
    n = int(seconds * SR); out = np.zeros(n + SR)
    bar = beat * 4; nb = int(seconds / bar) + 1
    midi = lambda m: 440 * 2 ** ((m - 69) / 12)
    for b in range(nb):
        r, ch = prog[b % 4]; base = 48 + root + r
        t0 = b * bar
        for i, iv in enumerate(ch):  # pad
            f = midi(base + 12 + iv); s = int(t0 * SR); L = int(bar * SR); x = np.arange(L) / SR
            seg = (np.sin(2 * np.pi * f * x)) * np.minimum(x / .3, 1) * np.minimum((bar - x) / .4, 1) * 0.05
            out[s:s + L] += seg[:max(0, len(out) - s)]
        f = midi(base - 12); s = int(t0 * SR); L = int(bar * SR); x = np.arange(L) / SR  # bass
        out[s:s + L] += (np.sin(2 * np.pi * f * x) * np.minimum(x / .05, 1) * np.exp(-x * 0.8) * 0.12)[:max(0, len(out) - s)]
        for k in range(8):  # arpeggio nốt tám
            note = base + 12 + (ch + [12])[k % 4] + (12 if k % 5 == 4 else 0)
            if rnd.random() < 0.8:
                f = midi(note); s = int((t0 + k * beat / 2) * SR); x = np.arange(int(0.5 * SR)) / SR
                seg = (np.sin(2 * np.pi * f * x) + 0.3 * np.sin(4 * np.pi * f * x)) * np.exp(-x * 7) * 0.07
                out[s:s + len(seg)] += seg[:max(0, len(out) - s)]
    return out[:n].astype(np.float32)


MOOD = {"hai": (116, [(0, [0, 4, 7]), (5, [0, 4, 7]), (7, [0, 4, 7]), (0, [0, 4, 7])]), "bian": (96, [(9, [0, 3, 7]), (5, [0, 4, 7]), (2, [0, 3, 7]), (4, [0, 4, 7])]),
        "gaycan": (124, [(9, [0, 3, 7]), (9, [0, 3, 7]), (5, [0, 4, 7]), (7, [0, 4, 7])])}


def beat_music(seconds, mood, seed=0):
    """Nhạc có nhịp trống theo không khí tập: hài, bí ẩn, gay cấn."""
    bpm, prog = MOOD.get(mood, MOOD["hai"]); rnd = random.Random(seed); b = 60 / bpm; n = int(seconds * SR); o = np.zeros(n + 2 * SR); root = rnd.choice([0, 2, 3]); m = lambda k: 440 * 2 ** ((k - 69) / 12)
    def put(at, w): s = int(at * SR); o[s:s + len(w)] += w[:max(0, len(o) - s)]
    X = lambda d: np.arange(int(d * SR)) / SR
    x = X(.2); kick = np.sin(2 * np.pi * np.cumsum(110 * np.exp(-x * 22) + 45) / SR) * np.exp(-x * 16) * 0.34
    x = X(.05); hat = np.diff(np.random.RandomState(3).randn(len(x)), prepend=0) * np.exp(-x * 90) * 0.045
    x = X(.13); clap = np.random.RandomState(5).randn(len(x)) * np.exp(-x * 34) * 0.07
    pat = [0, 2, 1, 2, 3, 2, 1, 2] if mood != "bian" else [0, 3, 1, 3, 2, 3, 1, 0]
    for bar in range(int(seconds / (4 * b)) + 1):
        r, ch = prog[bar % 4]; base = 48 + root + r; t0 = bar * 4 * b
        for k in range(8):
            at = t0 + k * b / 2; f = m(base + 12 + (ch + [12])[pat[k]]); x = X(.32)
            put(at, (np.sin(2 * np.pi * f * x) + .35 * np.sin(4 * np.pi * f * x) + .15 * np.sin(6 * np.pi * f * x)) * np.exp(-x * 11) * 0.085)
            if k % 2 or mood == "gaycan": put(at, hat)
        for k in range(4):
            x = X(.4); f = m(base - 12 + (7 if k == 3 else 0)); put(t0 + k * b, np.sin(2 * np.pi * f * x) * np.exp(-x * 5) * 0.17)
            if k % 2 == 0 or mood == "gaycan": put(t0 + k * b, kick)
            elif mood != "bian": put(t0 + k * b, clap)
    return o[:n].astype(np.float32)


def mix(total, speech, events, music_gain=0.55, mood=None, stops=()):
    """speech: [(start, np.array)], events: [(t, sfxname)]"""
    n = int((total + 1.0) * SR); a = np.zeros(n, np.float32); duck = np.ones(n, np.float32)
    for st, w in speech:
        s = int(st * SR); a[s:s + len(w)] += w[:max(0, n - s)]
        d0 = max(0, s - int(.15 * SR)); d1 = min(n, s + len(w) + int(.25 * SR)); duck[d0:d1] = 0.35
    for a0, a1 in stops: duck[max(0, int((a0 - .25) * SR)):int(a1 * SR)] = 0.0      # khoảng lặng trước câu chốt
    k = np.ones(int(.12 * SR)) / int(.12 * SR); duck = np.convolve(duck, k, mode="same")
    m = beat_music(total + 2, mood, int(total)) if mood else music(total + 2, seed=int(total)); m = m[:n] if len(m) >= n else np.pad(m, (0, n - len(m)))
    a += m * duck * music_gain
    for t, name in events:
        s = int(t * SR); w = sfx(name)
        if len(w) > 20 and s < n: a[s:s + len(w)] += w[:n - s] * 0.9
    return to_len(a)


def to_len(a, dich=-13.0):
    """Đưa cả video về độ to chuẩn của YouTube/Facebook (LUFS) và chặn đỉnh, thay vì chỉ chia theo đỉnh (làm tiếng bị nhỏ)."""
    import re, tempfile
    d = tempfile.mkdtemp(prefix="to_"); f0, f1 = d + "/0.wav", d + "/1.wav"; a = a / (np.abs(a).max() or 1) * 0.92; write_wav(f0, a.astype(np.float32)); g = 0.0
    def do(p):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", p, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
        return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1])
    try:
        g = dich - do(f0)
        for _ in range(3):
            _run(["ffmpeg", "-y", "-i", f0, "-af", f"volume={g:.2f}dB,alimiter=limit=0.89:attack=3:release=60:level=false", "-ar", str(SR), "-ac", "1", f1]); x = do(f1)
            if abs(x - dich) < 0.4: break
            g += dich - x
        print("Độ to:", round(x, 1), "LUFS"); return read_wav(f1)
    except Exception as e: print("Chuẩn hóa độ to lỗi:", str(e)[:120]); return a
