import os, json, datetime, urllib.request
from zoneinfo import ZoneInfo

KEY = os.environ.get("YOUTUBE_API_KEY")
TZ = ZoneInfo("America/New_York")
SUBS = ["Unexpected", "PublicFreakout", "nextfuckinglevel", "ContagiousLaughter", "Damnthatsinteresting", "videos"]
CATS = [("10", "Music", "🎵"), ("20", "Gaming", "🎮"), ("24", "Entertainment", "🎬"), ("23", "Comedy", "😂"), ("17", "Sports", "⚽"), ("28", "Tech & Science", "💻")]

YT_VID = "".join(["https://", "www.googleapis.", "com/youtube/v3/videos"])
YT_SCH = "".join(["https://", "www.googleapis.", "com/youtube/v3/search"])
YT_CHN = "".join(["https://", "www.googleapis.", "com/youtube/v3/channels"])
EMB = "".join(["https://", "www.youtube.", "com/embed/"])
WCH = "".join(["https://", "www.youtube.", "com/watch?v="])
THM = "".join(["https://", "i.ytimg.", "com/vi/"])
RED = "".join(["https://", "www.reddit.", "com"])

def get_json(url, headers=None):
    try:
        req = urllib.request.Request(url, headers=headers or {})
        return json.loads(urllib.request.urlopen(req).read().decode("utf-8"))
    except Exception:
        return {}

def get_subs(cids):
    u = list(set(cids))[:50]
    if not KEY or not u:
        return {}
    d = get_json(f"{YT_CHN}?part=statistics&id={','.join(u)}&key={KEY}")
    return {i["id"]: max(int(i.get("statistics", {}).get("subscriberCount", 10000)), 100) for i in d.get("items", [])}

def fmt_num(n):
    if n >= 1_000_000:
        return f"{round(n / 1_000_000, 1)}M"
    if n >= 1_000:
        return f"{round(n / 1_000, 1)}K"
    return str(int(n))

def parse_yt(items, smap, src, outlier=False, max_sub=None, hourly=False, skip_live=False):
    out, now = [], datetime.datetime.now(datetime.timezone.utc)
    for it in items:
        st, sn = it.get("statistics", {}), it.get("snippet", {})
        if skip_live and sn.get("liveBroadcastContent", "none") != "none":
            continue
        sub = smap.get(sn.get("channelId", ""), 50000)
        if max_sub and sub > max_sub:
            continue
        v, l, c = int(st.get("viewCount", 0)), int(st.get("likeCount", 0)), int(st.get("commentCount", 0))
        pub = datetime.datetime.fromisoformat(sn.get("publishedAt", "").replace("Z", "+00:00"))
        hrs = max((now - pub).total_seconds() / 3600.0, 0.1)
        mins = max((now - pub).total_seconds() / 60.0, 5.0)
        vel = ((v + l * 15 + c * 30) / mins) * 60 if hourly else (v + l * 15 + c * 30) / (max(hrs, 1.0) ** 1.15)
        sc = round(vel * (max(v / sub, 0.1) ** 0.45), 2) if outlier else round(vel, 2)
        speed_hr = round(v / max(hrs, 0.25))
        boost = f"{round(v / sub, 1)}x normal" if sub > 0 else "N/A"
        eng = f"{round(((l + c) / max(v, 1)) * 100, 1)}%"
        age_txt = f"{round(mins)}m ago" if hrs < 1.5 else f"{round(hrs, 1)}h ago"
        vid = it["id"]
        out.append({
            "source": src, "id": vid, "title": sn.get("title", "Untitled"),
            "channel": sn.get("channelTitle", "Unknown"), "subs": f"{sub:,}",
            "views": f"{fmt_num(v)} views", "raw_views": f"{v:,}",
            "speed": f"{fmt_num(speed_hr)}/hr", "boost": boost,
            "likes": f"{l:,}", "comments": f"{c:,}", "engagement": eng,
            "age": age_txt, "score": sc, "score_fmt": f"{fmt_num(sc)} pts",
            "thumbnail": f"{THM}{vid}/hqdefault.jpg", "embed_url": f"{EMB}{vid}", "original_url": f"{WCH}{vid}"
        })
    return out

def yt_trend(cid=None, n=25, outlier=False, max_sub=None):
    if not KEY:
        return []
    url = f"{YT_VID}?part=snippet,statistics&chart=mostPopular&regionCode=US&maxResults={n}&key={KEY}" + (f"&videoCategoryId={cid}" if cid else "")
    items = get_json(url).get("items", [])
    smap = get_subs([i.get("snippet", {}).get("channelId", "") for i in items]) if outlier else {}
    return parse_yt(items, smap, "YouTube Breakout" if outlier else "YouTube", outlier, max_sub, False, False)

def yt_hour():
    if not KEY:
        return []
    ago = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = [i["id"]["videoId"] for i in get_json(f"{YT_SCH}?part=id&type=video&order=viewCount&publishedAfter={ago}&relevanceLanguage=en&maxResults=20&key={KEY}").get("items", []) if "videoId" in i.get("id", {})]
    if not ids:
        return []
    items = get_json(f"{YT_VID}?part=snippet,statistics&id={','.join(ids)}&key={KEY}").get("items", [])
    return parse_yt(items, get_subs([i.get("snippet", {}).get("channelId", "") for i in items]), "YouTube (60m)", True, 500000, True, True)

def reddit_vids(tf="day"):
    out, now = [], datetime.datetime.now(datetime.timezone.utc).timestamp()
    for s in SUBS:
        for ch in get_json(f"{RED}/r/{s}/top.json?t={tf}&limit=10", {"User-Agent": "Mozilla/5.0 VIBV/1.0"}).get("data", {}).get("children", []):
            p = ch.get("data", {})
            u = p.get("url", "")
            if "youtube." in u or "youtu." in u:
                vid = u.split("v=")[-1].split("&")[0] if "v=" in u else u.split("/")[-1].split("?")[0]
                up, cm = int(p.get("ups", 0)), int(p.get("num_comments", 0))
                hrs = max((now - p.get("created_utc", now)) / 3600.0, 0.25)
                sc = round(((up * 250) + (cm * 500)) / (hrs ** 1.15), 2)
                age_txt = f"{round(hrs * 60)}m ago" if hrs < 1.5 else f"{round(hrs, 1)}h ago"
                out.append({
                    "source": f"r/{s}", "id": vid, "title": p.get("title", "Untitled"),
                    "channel": f"u/{p.get('author', 'redditor')}", "subs": "Reddit Post",
                    "views": f"{fmt_num(up)} upvotes", "raw_views": f"{up:,} upvotes",
                    "speed": f"{fmt_num(round(up / hrs))}/hr", "boost": f"{round(up / max(hrs, 0.5), 1)}x pace",
                    "likes": f"{up:,} upvotes", "comments": f"{cm:,}", "engagement": f"{round((cm / max(up, 1)) * 100, 1)}%",
                    "age": age_txt, "score": sc, "score_fmt": f"{fmt_num(sc)} pts",
                    "thumbnail": f"{THM}{vid}/hqdefault.jpg", "embed_url": f"{EMB}{vid}", "original_url": f"{RED}{p.get('permalink', '')}"
                })
    return out

def dedup(items):
    res, seen = [], set()
    for x in items:
        vid = x.get("id", "")
        if vid and vid not in seen:
            seen.add(vid)
            res.append(x)
    return res

def main():
    cands = dedup(sorted(reddit_vids("day") + (yt_trend(None, 25, True, 500000) or yt_trend(None, 15, True)), key=lambda x: x["score"], reverse=True))
    if not cands:
        return
    now = datetime.datetime.now(TZ)
    today, tstr = now.strftime("%B %d, %Y"), now.strftime("%I:%M %p %Z")
    hist, seen = [], {today}
    if os.path.exists("winner.json"):
        try:
            old = json.load(open("winner.json", "r", encoding="utf-8"))
            od = old.get("updated_date", "")
            if "title" in old and od and od not in seen:
                seen.add(od)
                hist.append({k: old.get(k, "") for k in ["updated_date", "title", "channel", "subs", "views", "raw_views", "speed", "boost", "likes", "comments", "engagement", "age", "score", "score_fmt", "source", "thumbnail", "embed_url", "original_url"]})
            for h in old.get("history", []):
                if h.get("updated_date") and h["updated_date"] not in seen:
                    seen.add(h["updated_date"])
                    hist.append(h)
        except Exception:
            pass
    w = dict(cands[0])
    w.update({"updated_date": today, "last_checked": tstr, "daily_top3": cands[:3], "history": hist})
    h60 = dedup(sorted(yt_hour() + reddit_vids("hour"), key=lambda x: x["score"], reverse=True))
    w["hot_60m_top3"] = h60[:3]
    cats = []
    for cid, cname, cicon in CATS:
        cv = yt_trend(cid, 10, False)
        if cv:
            tc = max(cv, key=lambda x: x["score"])
            tc.update({"category_name": cname, "category_icon": cicon, "updated_date": f"Top {cname} • {today}"})
            cats.append(tc)
    w["categories"] = cats
    json.dump(w, open("winner.json", "w", encoding="utf-8"), indent=2)

if __name__ == "__main__":
    main()
