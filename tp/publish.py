import json, os, requests

GRAPH = "v23.0"


def post_facebook(video, thumb, title, desc):
    page, tok = os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"]
    with open(video, "rb") as f, open(thumb, "rb") as t:
        r = requests.post(f"https://graph-video.facebook.com/{GRAPH}/{page}/videos", data={"access_token": tok, "title": title, "description": desc, "published": "true"},
                          files={"source": f, "thumb": t}, timeout=1800)
    r.raise_for_status(); return r.json().get("id")


def comment_facebook(post_id, text):
    r = requests.post(f"https://graph.facebook.com/{GRAPH}/{post_id}/comments", data={"access_token": os.environ["FB_PAGE_TOKEN"], "message": text}, timeout=60)
    return r.ok


def _yt_token():
    r = requests.post("https://oauth2.googleapis.com/token", data={"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                      "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=60)
    r.raise_for_status(); return r.json()["access_token"]


def post_youtube(video, thumb, title, desc, tags):
    tok = _yt_token(); h = {"Authorization": "Bearer " + tok}
    meta = {"snippet": {"title": title[:100], "description": desc[:4900], "tags": tags, "categoryId": "27", "defaultLanguage": "vi"}, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status", headers={**h, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4"}, data=json.dumps(meta), timeout=60)
    r.raise_for_status(); url = r.headers["Location"]
    with open(video, "rb") as f: up = requests.put(url, headers={"Content-Type": "video/mp4"}, data=f, timeout=3600)
    up.raise_for_status(); vid = up.json()["id"]; st = up.json().get("status", {}).get("privacyStatus")
    try:
        with open(thumb, "rb") as t: requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}", headers={**h, "Content-Type": "image/jpeg"}, data=t, timeout=120)
    except Exception as e: print("thumb lỗi", e)
    print(f"YouTube {vid}: yêu cầu public → thực tế {st}"); return vid


def comment_youtube(video_id, text):
    """Bình luận đáp án dưới video YouTube (cần quyền youtube.force-ssl; lỗi thì bỏ qua)."""
    h = {"Authorization": "Bearer " + _yt_token(), "Content-Type": "application/json"}
    body = {"snippet": {"videoId": video_id, "topLevelComment": {"snippet": {"textOriginal": text}}}}
    r = requests.post("https://www.googleapis.com/youtube/v3/commentThreads?part=snippet", headers=h, data=json.dumps(body), timeout=60)
    if not r.ok: print("YT comment", r.status_code, r.text[:150])
    return r.ok
