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


def tts_line(text, voice_id, wav, tmp_dir, fake=False):
    if fake:
        fake_tts(text, wav); return
    v, rate, pitch = VOICES.get(voice_id, VOICES["hoaimy"])
    mp3 = os.path.join(tmp_dir, os.path.basename(wav) + ".mp3")
    ok = False
    for vv, rr, pp in ((v, rate, pitch), (v, "+0%", "+0Hz"), ("vi-VN-HoaiMyNeural", "+0%", "+0Hz"), ("vi-VN-NamMinhNeural", "+0%", "+0Hz")):
        try:
            asyncio.run(_edge(text, vv, rr, pp, mp3)); ok = True; break
        except Exception as e:
            print("edge-tts lỗi, thử cấu hình khác:", vv, rr, pp, str(e)[:80])
    if not ok:
        raise RuntimeError("edge-tts lỗi ở mọi cấu hình")
    _run(["ffmpeg", "-y", "-i", mp3, "-ar", str(SR), "-ac", "1", wav])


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


def mix(total, speech, events, music_gain=0.55):
    """speech: [(start, np.array)], events: [(t, sfxname)]"""
    n = int((total + 1.0) * SR); a = np.zeros(n, np.float32); duck = np.ones(n, np.float32)
    for st, w in speech:
        s = int(st * SR); a[s:s + len(w)] += w[:max(0, n - s)]
        d0 = max(0, s - int(.15 * SR)); d1 = min(n, s + len(w) + int(.25 * SR)); duck[d0:d1] = 0.35
    k = np.ones(int(.2 * SR)) / int(.2 * SR); duck = np.convolve(duck, k, mode="same")
    m = music(total + 2, seed=int(total)); m = m[:n] if len(m) >= n else np.pad(m, (0, n - len(m)))
    a += m * duck * music_gain
    for t, name in events:
        s = int(t * SR); w = sfx(name)
        if len(w) > 20 and s < n: a[s:s + len(w)] += w[:n - s] * 0.9
    peak = np.abs(a).max() or 1
    return a / peak * 0.92
