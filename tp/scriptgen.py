"""Chọn bộ nhân vật, viết kịch bản (AI 1), kiểm chứng (AI 2), kiểm tra cấu trúc."""
import json, os, random, requests

THEMES = ["ban_cong_trua", "ban_cong_chieu", "dem", "trong_ly", "bep", "phong_khach", "san_truong", "vuon", "bien", "phong_hoc", "nui", "pho"]
EMOS = ["neutral", "happy", "angry", "shock", "smug", "sad", "sweat"]
COLORS = ["#2b8fd6", "#d9427f", "#e8820c", "#1fa08e"]
VOICES = ["namminh_tram", "hoaimy_cao", "namminh_nhanh", "hoaimy_tram"]
CATS = ["Bếp & đồ dùng", "Thiên nhiên & thời tiết", "Cơ thể & dinh dưỡng", "Công nghệ & điện", "Vũ trụ & địa lý", "Vật liệu & môi trường"]


def call_ai(prompt, kind="write"):
    """Gemini là chính; Groq dự phòng/kiểm chứng nếu có khóa. Trả về JSON (dict)."""
    gk, qk = os.environ.get("GEMINI_API_KEY"), os.environ.get("GROQ_API_KEY")
    errs = []
    order = ["groq", "gemini"] if (kind == "verify" and qk) else ["gemini", "groq"]
    for prov in order:
        try:
            if prov == "gemini" and gk:
                m = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", params={"key": gk}, timeout=180,
                                  json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9 if kind == "write" else 0.1}})
                r.raise_for_status(); return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            if prov == "groq" and qk:
                r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": "Bearer " + qk}, timeout=180,
                                  json={"model": os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"), "response_format": {"type": "json_object"}, "temperature": 0.9 if kind == "write" else 0.1,
                                        "messages": [{"role": "user", "content": prompt}]})
                r.raise_for_status(); return json.loads(r.json()["choices"][0]["message"]["content"])
        except Exception as e:
            errs.append(f"{prov}: {str(e)[:120]}")
    raise RuntimeError("AI lỗi: " + "; ".join(errs))


def pick_set(state, bo, day, slot):
    used = state.get("used", []); want = CATS[(day * 3 + slot) % len(CATS)]
    pool = [b for b in bo if b["ten"] not in used]
    if not pool: return None
    pref = [b for b in pool if b["chu_de"] == want]
    return random.choice(pref or pool)


PROMPT = """Bạn là biên kịch cho kênh "Chuyện tầm phào": mỗi tập ~4 phút, 3-4 sự vật/hiện tượng sống chung trong một không gian THẬT, nói chuyện và cãi nhau rất vui, nhưng MỌI lời cãi đều đúng bản chất khoa học (cãi nhau không ra khỏi quỹ đạo hiện thực), và cuối tập người xem rút ra kiến thức đúng.

BỘ NHÂN VẬT (bắt buộc dùng): {bo}
SỰ THẬT GỐC (chỉ được dựa trên đây và kiến thức phổ thông chắc chắn): {facts}
{loi}
YÊU CẦU:
- GIỌNG: đối thoại thoải mái, tự nhiên như bạn bè trêu nhau, có thể tự giễu, bất ngờ, đời thường. TRÁNH giọng thuyết giảng, giáo điều, lên lớp, "các bạn nên...". Kiến thức lộ ra qua lời cãi và bằng chứng của nhân vật; phần nhớ nhanh cuối tập chỉ tóm gọn ngắn, nhẹ nhàng.
- 30-40 câu thoại, tổng 760-860 tiếng (tính theo khoảng trắng; giọng đọc nhanh nên cần đúng chừng đó để tập dài ~4 phút), mỗi câu thoại ≤ 28 tiếng, khoa học vừa phải: chỉ 2-3 ý chính, lồng vào lời cãi, không giảng giải, tiếng Việt tự nhiên, hài hước, nhân vật có tính cách bắt nguồn từ đặc tính thật.
- Cấu trúc: mở bằng cảnh đang cãi nhau (hook, KHÔNG chào hỏi) → dẫn truyện (who="dan") giới thiệu không gian và nhân vật → 3 hiệp cãi nhau, mỗi hiệp có bằng chứng, bị bẻ lại, đảo thế → giải hòa mỗi bên đúng một phần → 3 điều rút ra (thẻ k=1) → 1 câu hỏi cho khán giả → lời mời theo dõi.
- Số liệu chỉ dùng loại học phổ thông, làm tròn; KHÔNG bịa; không y học/chữa bệnh, không chính trị, không người thật.
- Mỗi lần nhắc kiến thức quan trọng đặt "card": {{"t":"KIẾN THỨC","s":"một câu ngắn ≤ 90 ký tự"}} (có 4-7 thẻ). 3 thẻ rút ra có "k":1 và t là "RÚT RA 1/2/3".
- who là id nhân vật hoặc "dan" (người dẫn truyện, không phải nhân vật vẽ). emo thuộc {emos}. "react": {{id_nhân_vật: emo}} cho người nghe ở câu quan trọng. "scene": chỉ số trong "scenes" (2-3 cảnh; nên đổi cảnh khi giải thích sâu hoặc cuối tập).
- scenes: danh sách theme thuộc {themes}; cảnh đầu là theme gợi ý: {theme}.
- Id nhân vật viết thường không dấu, ngắn (vd "da","muoi"). Mỗi nhân vật: id, name, emoji (giữ đúng emoji của bộ), face [0,0.05,1].
TRẢ VỀ JSON DUY NHẤT dạng:
{{"title":"≤ 55 ký tự, dạng câu hỏi gây tò mò","characters":[{{"id":"","name":"","emoji":"","face":[0,0.05,1]}}],"scenes":["{theme}"],"lines":[{{"who":"","text":"","emo":"neutral","scene":0,"react":{{}},"card":null}}],"thumb":{{"ids":["id1","id2"],"emo":["angry","smug"],"text":"≤ 40 ký tự"}},"question":"câu hỏi cho khán giả","answer":"đáp án 1-2 câu","facts":["mỗi sự thật được dùng trong tập, 1 câu"]}}"""

VERIFY = """Bạn là người kiểm chứng khoa học nghiêm khắc (kiến thức phổ thông). Dưới đây là kịch bản hoạt hình giáo dục. Kiểm tra TỪNG câu thoại và từng thẻ kiến thức: có câu nào trái bản chất khoa học, sai số liệu, hoặc gây hiểu lầm không? Lời nói đùa, cường điệu của nhân vật được phép NẾU kết luận của tập vẫn đúng. Nghiêm cấm số liệu bịa.
KỊCH BẢN:
{kb}
Trả JSON: {{"ok": true/false, "sai": ["câu số N: lý do ngắn"]}}. ok=false nếu còn BẤT KỲ chỗ sai."""


def check_structure(ep, n_chars):
    ids = {c["id"] for c in ep["characters"]}
    assert 3 <= len(ep["characters"]) <= 4, "số nhân vật"
    L = ep["lines"]; words = sum(len(l["text"].split()) for l in L)
    assert 28 <= len(L) <= 50, f"số câu {len(L)}"; assert 680 <= words <= 1000, f"số từ {words}"
    for l in L:
        assert l["who"] in ids or l["who"] == "dan", "who sai " + str(l["who"])
        assert l.get("emo", "neutral") in EMOS, "emo sai"; assert 0 <= l.get("scene", 0) < len(ep["scenes"]), "scene sai"
    assert sum(1 for l in L if (l.get("card") or {}).get("k")) >= 3, "thiếu 3 thẻ rút ra"
    assert all(s in THEMES for s in ep["scenes"]), "theme sai"
    return words


def generate(bo_item, no, tries=3):
    loi = ""
    for k in range(tries):
        p = PROMPT.format(bo=json.dumps(bo_item["nhan_vat"], ensure_ascii=False), facts=json.dumps(bo_item["facts_goc"], ensure_ascii=False) + " | Không gian: " + bo_item["khong_gian"],
                          loi=loi, emos=EMOS, themes=THEMES, theme=bo_item["theme"])
        try:
            ep = call_ai(p, "write")
            for l in ep["lines"]:
                l["react"] = l.get("react") or {}
                if not l.get("card"): l.pop("card", None)
            check_structure(ep, len(bo_item["nhan_vat"]))
            ver = call_ai(VERIFY.format(kb=json.dumps([{"n": i + 1, "who": l["who"], "text": l["text"], "card": (l.get("card") or {}).get("s")} for i, l in enumerate(ep["lines"])], ensure_ascii=False)), "verify")
            if ver.get("ok"):
                for i, c in enumerate(ep["characters"]): c["color"] = COLORS[i % 4]; c["voice"] = VOICES[i % 4]
                ep["no"] = no; ep["narrator_voice"] = "hoaimy"; ep["bo"] = bo_item["ten"]; return ep
            loi = "LẦN TRƯỚC BỊ BÁC VÌ: " + "; ".join(ver.get("sai", [])[:6]) + ". Hãy viết lại, sửa đúng các điểm này."
        except Exception as e:
            loi = f"LẦN TRƯỚC LỖI: {str(e)[:150]}. Viết lại đúng yêu cầu."
    return None
