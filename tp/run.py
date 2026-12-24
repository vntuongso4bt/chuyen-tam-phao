"""Chạy một tập: chọn bộ → viết → kiểm chứng → dựng → đăng. python -m tp.run --slot 0 [--no-publish]"""
import argparse, datetime, json, os, sys, time
from . import scriptgen, make, publish

STATE = "state.json"


def load():
    return json.load(open(STATE)) if os.path.exists(STATE) else {"used": [], "history": [], "count": 0}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--slot", type=int, default=0); ap.add_argument("--no-publish", action="store_true"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--episode"); a = ap.parse_args(); st = load()
    now = datetime.datetime.utcnow()
    if not a.force and st["history"]:
        last = datetime.datetime.strptime(st["history"][-1]["t"], "%Y-%m-%d %H:%M")
        if (now - last).total_seconds() < 40 * 60: print("Vừa đăng trong 40 phút, bỏ qua."); return
    day = (now.date() - datetime.date(2026, 12, 21)).days
    no = st["count"] + 1
    qdir = "data/queue"; qfiles = sorted(f for f in os.listdir(qdir) if f.endswith(".json")) if os.path.isdir(qdir) else []
    qnext = next((f for f in qfiles if f not in st.get("queue_done", [])), None)
    if a.episode:
        ep = json.load(open(a.episode)); ep["no"] = no; [l.setdefault("react", {}) for l in ep["lines"]]
        bn = os.path.basename(a.episode)
        if a.episode.replace("\\","/").startswith("data/queue/") and bn not in st.get("queue_done", []): st.setdefault("queue_done", []).append(bn)
    elif qnext:
        ep = json.load(open(os.path.join(qdir, qnext))); ep["no"] = no; [l.setdefault("react", {}) for l in ep["lines"]]; st.setdefault("queue_done", []).append(qnext); print("Dùng tập có sẵn:", qnext)
    else:
        bo = json.load(open("data/bo.json")); ep = None
        for _ in range(4):
            item = scriptgen.pick_set(st, bo, day, a.slot)
            if not item: print("Hết bộ trong kho, cần bổ sung data/bo.json"); sys.exit(1)
            st["used"].append(item["ten"]); ep = scriptgen.generate(item, no)
            if ep: break
        if not ep: print("Không có kịch bản nào qua kiểm chứng"); json.dump(st, open(STATE, "w"), ensure_ascii=False, indent=1); sys.exit(1)
    out = f"out/tap{no}"; final, total = make.build(ep, out)
    json.dump(ep, open(os.path.join(out, "episode.json"), "w"), ensure_ascii=False, indent=1)
    cap = open(f"{out}/caption.txt").read(); title = f"{ep['title']} | Chuyện tầm phào #{no}"
    rec = {"no": no, "title": ep["title"], "t": now.strftime("%Y-%m-%d %H:%M"), "sec": round(total)}
    if not a.no_publish:
        try: rec["yt"] = publish.post_youtube(final, f"{out}/thumb.jpg", title, cap, ["chuyện tầm phào", "kiến thức vui", "khoa học vui"])
        except Exception as e: print("YouTube lỗi:", str(e)[:200])
        try:
            rec["fb"] = publish.post_facebook(final, f"{out}/thumb.jpg", title, cap)
            st.setdefault("pending", []).append({"fb": rec["fb"], "ans": f"💡 Đáp án câu hỏi tập {no}: {ep.get('answer','')}", "after": no + 1, "yt": rec.get("yt")})
        except Exception as e: print("Facebook lỗi:", str(e)[:200])
        for p in list(st.get("pending", [])):
            if no >= p["after"] and p["fb"] != rec.get("fb"):
                ok = publish.comment_facebook(p["fb"], p["ans"])
                if p.get("yt") and not p.get("yt_done"):
                    try: p["yt_done"] = publish.comment_youtube(p["yt"], p["ans"])
                    except Exception as e: print("YT bình luận lỗi:", str(e)[:150]); p["yt_done"] = True
                if ok: st["pending"].remove(p)
    st["count"] = no; st["history"].append(rec); st["history"] = st["history"][-120:]
    json.dump(st, open(STATE, "w"), ensure_ascii=False, indent=1); print(rec)


if __name__ == "__main__": main()
