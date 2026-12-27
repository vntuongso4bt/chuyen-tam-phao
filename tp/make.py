"""python -m tp.make --episode data/ep.json --out out/ep [--fake-tts] [--limit N]"""
import argparse, json, os, shutil, subprocess, tempfile
import numpy as np
from . import audio, render


def build(ep, out, fake=False, limit=None):
    os.makedirs(out, exist_ok=True); tmp = tempfile.mkdtemp(prefix="tp_")
    voices = {c["id"]: c.get("voice", "hoaimy") for c in ep["characters"]}; voices["dan"] = ep.get("narrator_voice", "hoaimy")
    lines = ep["lines"][:limit] if limit else ep["lines"]
    t = 3.4; tl = []; speech = []; events = []; prev = None
    hook = (ep.get("thumb") or {}).get("text") or ep.get("title", "")
    hw = os.path.join(tmp, "hook.wav"); audio.tts_line(hook, voices["dan"], hw, tmp, fake); speech.append((0.55, audio.read_wav(hw))); events.append((0.3, "whoosh"))
    for i, l in enumerate(lines):
        wav = os.path.join(tmp, f"l{i}.wav"); audio.tts_line(l["text"], voices[l["who"]], wav, tmp, fake)
        w = audio.read_wav(wav); dur = len(w) / audio.SR
        item = dict(i=i, t0=t, dur=dur, who=l["who"], text=l["text"], emo=l.get("emo", "neutral"), card=l.get("card"), scene=l.get("scene", 0),
                    react=l.get("react", {}), narr=l["who"] == "dan", cut=prev is not None and l.get("scene", 0) != prev, env=render.envelope(w, int(dur * render.FPS) + 3))
        tl.append(item); speech.append((t, w)); prev = item["scene"]
        if l["who"] != "dan" and item["emo"] in audio.EMO_SFX: events.append((t + 0.02, audio.EMO_SFX[item["emo"]]))
        if l.get("card"): events.append((t + 0.15, "whoosh"))
        elif item["cut"]: events.append((t - 0.05, "whoosh"))
        t += dur + 0.10 + (0.30 if l.get("card") else 0)
    total = t + 1.4
    mix = audio.mix(total, speech, events)
    wav_out = os.path.join(tmp, "mix.wav"); audio.write_wav(wav_out, mix)
    silent = os.path.join(tmp, "v.mp4"); render.build_frames(ep, tl, silent, total)
    final = os.path.join(out, "final.mp4")
    subprocess.run(["ffmpeg", "-y", "-i", silent, "-i", wav_out, "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", final], check=True, stderr=subprocess.DEVNULL)
    render.thumbnail(ep, os.path.join(out, "thumb.jpg"))
    take = [l["card"]["s"] for l in ep["lines"] if l.get("card", {}) and l["card"].get("k")]
    tags = "#ChuyenTamPhao #KienThucVui #HocMoiNgay"
    cap = f"{ep['title']}\n\n" + "\n".join(f"• {x}" for x in take) + f"\n\n❓ {ep.get('question','')}\n\n{tags}"
    open(os.path.join(out, "caption.txt"), "w").write(cap)
    json.dump({"title": ep["title"], "seconds": round(total, 1), "words": sum(len(l['text'].split()) for l in lines)}, open(os.path.join(out, "meta.json"), "w"), ensure_ascii=False)
    shutil.rmtree(tmp, ignore_errors=True); return final, total


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--episode", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--fake-tts", action="store_true"); ap.add_argument("--limit", type=int)
    a = ap.parse_args(); print(build(json.load(open(a.episode)), a.out, a.fake_tts, a.limit))
