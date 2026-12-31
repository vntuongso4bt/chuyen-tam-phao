"""Chạy một tập: chọn bộ → viết → kiểm chứng → dựng → đăng. python -m tp.run --slot 0 [--no-publish]"""
import argparse, datetime, json, os, sys, time
from . import scriptgen, make, publish

STATE = "state.json"


def load():
    return json.load(open(STATE)) if os.path.exists(STATE) else {"used": [], "history": [], "count": 0}


def tags_of(title, names=()):
    """Thẻ theo đúng chủ đề tập, thay cho 3 thẻ chung chung giống nhau ở mọi tập."""
    return [title.rstrip("?").strip()[:90]] + [n.lower() for n in names] + ["khoa học vui", "giải thích khoa học", "kiến thức thú vị", "chuyện tầm phào"]


def save(st): json.dump(st, open(STATE, "w"), ensure_ascii=False, indent=1)


def run_short(st, now, pub, sid=None):
    """Đăng một video dọc ngắn; YouTube kèm link tập đầy đủ."""
    from . import short
    if pub and st.get("shorts") and (now - datetime.datetime.strptime(st["shorts"][-1]["t"], "%Y-%m-%d %H:%M")).total_seconds() < 3 * 3600: print("Vừa đăng video ngắn trong 3 giờ, bỏ qua."); return
    sp = next((x for x in short.kho() if x["id"] == sid), None) if sid else short.pick(st)
    if not sp: print("Hết kịch bản video ngắn, cần bổ sung", short.FN); return
    final, total = short.build(sp, f"out/tap_s_{sp['id']}"); print("Video ngắn", sp["id"], round(total, 1), "giây")
    if not pub: return
    full = next((x.get("yt") for x in reversed(st["history"]) if x["title"] == sp.get("full") and x.get("yt")), None)
    names = [c["name"] for c in sp["characters"]]; ht = "#khoahocvui #kienthuc #chuyentamphao"
    rec = {"id": sp["id"], "title": sp["title"], "t": now.strftime("%Y-%m-%d %H:%M"), "sec": round(total)}
    try: rec["yt"] = publish.post_youtube(final, None, sp["title"], f"{sp['title']}\n\n" + (f"Xem tập đầy đủ: https://youtu.be/{full}\n\n" if full else "") + ht, tags_of(sp["title"], names))
    except Exception as e: print("YouTube lỗi:", str(e)[:200])
    try: rec["fb"] = publish.post_facebook(final, f"out/tap_s_{sp['id']}/thumb.jpg", sp["title"], f"{sp['title']}\n\n{ht}")
    except Exception as e: print("Facebook lỗi:", str(e)[:200])
    if rec.get("yt") or rec.get("fb"): st.setdefault("shorts_done", []).append(sp["id"]); st.setdefault("shorts", []).append(rec); save(st)
    print(rec); thu_bia(st)
    if not (rec.get("yt") and rec.get("fb")): sys.exit(1)


def thu_bia(st):
    """Sau mỗi lần đăng: tự bù ảnh bìa cho các tập chưa có (dừng ngay khi YouTube từ chối)."""
    try: fix_thumbs(st)
    except Exception as e: print("Bù ảnh bìa lỗi:", str(e)[:200])


def fix_thumbs(st):
    """Vẽ lại và đặt ảnh bìa cho các tập đã đăng (chạy sau khi kênh được xác minh)."""
    from . import render
    eps = {}
    for f in os.listdir("data/queue"): e = json.load(open("data/queue/" + f)); eps[e["title"]] = e
    from . import hieuung
    for e in hieuung.load(hieuung.TAP): eps[e["title"]] = e
    for f in ("ep_trend_01", "ep_mau_01"): e = json.load(open(f"data/{f}.json")); eps[e["title"]] = e
    os.makedirs("out", exist_ok=True); n = 0
    for x in reversed(st["history"]):
        if x.get("yt") and x["title"] in eps and not x.get("thumb"):
            render.thumbnail(eps[x["title"]], "out/t.jpg")
            if not publish.set_thumb(x["yt"], "out/t.jpg"): break
            x["thumb"] = 1; n += 1; time.sleep(2)
    save(st); print("Đã đặt ảnh bìa:", n)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--slot", type=int, default=0); ap.add_argument("--no-publish", action="store_true"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--episode"); ap.add_argument("--short", action="store_true"); ap.add_argument("--short-id"); ap.add_argument("--fix-thumbs", action="store_true"); ap.add_argument("--yt-only", action="store_true")
    a = ap.parse_args(); st = load(); now = datetime.datetime.utcnow()
    if a.fix_thumbs: return fix_thumbs(st)
    if a.short or a.short_id: return run_short(st, now, not a.no_publish, a.short_id)
    if a.yt_only:       # bù tập bị lỗi YouTube, không đăng lại Facebook
        ep = json.load(open(a.episode)); old = next(x for x in reversed(st["history"]) if x["title"] == ep["title"] and x.get("fb"))
        if old.get("yt"): print("Tập này đã có trên YouTube."); return
        ep["no"] = old["no"]; [l.setdefault("react", {}) for l in ep["lines"]]; out = f"out/tap{old['no']}"; final, _ = make.build(ep, out)
        old["yt"] = publish.post_youtube(final, f"{out}/thumb.jpg", ep["title"], open(f"{out}/caption.txt").read(), tags_of(ep["title"], [c["name"] for c in ep["characters"]])); save(st); return
    if not a.force and st["history"]:
        last = datetime.datetime.strptime(st["history"][-1]["t"], "%Y-%m-%d %H:%M")
        if (now - last).total_seconds() < 40 * 60: print("Vừa đăng trong 40 phút, bỏ qua."); return
    day = (now.date() - datetime.date(2026, 12, 21)).days
    no = st["count"] + 1
    qdir = "data/queue"; qfiles = sorted(f for f in os.listdir(qdir) if f.endswith(".json")) if os.path.isdir(qdir) else []
    from . import hieuung
    BO = {"q29.json", "q33.json", "q35.json", "q41.json", "q42.json", "q44.json"}      # trùng chủ đề hoặc đã có bản viết lại
    qnext = next((f for f in qfiles if f not in st.get("queue_done", []) and f not in BO), None); moi = next((x for x in hieuung.load(hieuung.TAP) if x["id"] not in st.get("queue_done", [])), None)
    if a.episode:
        ep = next(x for x in hieuung.load(hieuung.TAP) if x["id"] == a.episode) if not a.episode.endswith(".json") else json.load(open(a.episode)); ep["no"] = no; [l.setdefault("react", {}) for l in ep["lines"]]
        bn = os.path.basename(a.episode)
        if a.episode.replace("\\","/").startswith("data/queue/") and bn not in st.get("queue_done", []): st.setdefault("queue_done", []).append(bn)
    elif moi: ep = moi; ep["no"] = no; st.setdefault("queue_done", []).append(ep["id"]); print("Dùng tập mới:", ep["id"])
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
    cap = open(f"{out}/caption.txt").read(); title = ep["title"]
    rec = {"no": no, "title": ep["title"], "t": now.strftime("%Y-%m-%d %H:%M"), "sec": round(total)}
    if not a.no_publish:
        try: rec["yt"] = publish.post_youtube(final, f"{out}/thumb.jpg", title, cap, tags_of(title, [c["name"] for c in ep["characters"]]))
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
    if not a.no_publish: thu_bia(st)


if __name__ == "__main__": main()
