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

def parse_yt(items, smap, src, outlier=False, max_sub=None, hourly=False):
    out, now = [], datetime.datetime.now(datetime.timezone.utc)
    for it in items:
        st, sn = it.get("statistics", {}), it.get("snippet", {})
        sub = smap.get(sn.get("channelId", ""), 50000)
        if max_sub and sub > max_sub:
            continue
        v, l, c = int(st.get("viewCount", 0)), int(st.get("likeCount", 0)), int(st.get("commentCount", 0))
        pub = datetime.datetime.fromisoformat(sn.get("publishedAt", "").replace("Z", "+00:00"))
        age = max((now - pub).total_seconds() / (60.0 if hourly else 3600.0), 5.0 if hourly else 1.0)
        vel = ((v + l * 15 + c * 30) / age) * 60 if hourly else (v + l * 15 + c * 30) / (age ** 1.15)
        sc = round(vel * (max(v / sub, 0.1) ** 0.45), 2) if outlier else round(vel, 2)
        vid = it["id"]
        out.append({
            "source": src, "id": vid, "title": sn.get("title", "Untitled"),
            "channel": f"{sn.get('channelTitle', 'Unknown')} ({sub:,} subs)" if outlier else sn.get("channelTitle", "Unknown"),
            "views": f"{v:,} ({round(v / sub, 1)}x subs)" if outlier else f"{v:,}",
            "likes": f"{l:,}", "hours_old": round(age, 1), "mins_old": round(age),
            "score": sc, "thumbnail": f"{THM}{vid}/hqdefault.jpg",
            "embed_url": f"{EMB}{vid}", "original_url": f"{WCH}{vid}"
        })
    return out

def yt_trend(cid=None, n=25, outlier=False, max_sub=None):
    if not KEY:
        return []
    url = f"{YT_VID}?part=snippet,statistics&chart=mostPopular&regionCode=US&maxResults={n}&key={KEY}" + (f"&videoCategoryId={cid}" if cid else "")
    items = get_json(url).get("items", [])
    smap = get_subs([i.get("snippet", {}).get("channelId", "") for i in items]) if outlier else {}
    return parse_yt(items, smap, "YouTube Breakout" if outlier else "YouTube", outlier, max_sub, False)

def yt_hour():
    if not KEY:
        return []
    ago = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = [i["id"]["videoId"] for i in get_json(f"{YT_SCH}?part=id&type=video&order=viewCount&publishedAfter={ago}&regionCode=US&maxResults=10&key={KEY}").get("items", []) if "videoId" in i.get("id", {})]
    if not ids:
        return []
    items = get_json(f"{YT_VID}?part=snippet,statistics&id={','.join(ids)}&key={KEY}").get("items", [])
    return parse_yt(items, get_subs([i.get("snippet", {}).get("channelId", "") for i in items]), "YouTube (Last 60m)", True, None, True)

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
                out.append({
                    "source": f"r/{s}", "id": vid, "title": p.get("title", "Untitled"),
                    "channel": f"u/{p.get('author', 'redditor')}", "views": f"{up:,} upvotes",
                    "likes": f"{cm:,} comments", "hours_old": round(hrs, 1), "mins_old": round(hrs * 60),
                    "score": round(((up * 250) + (cm * 500)) / (hrs ** 1.15), 2),
                    "thumbnail": f"{THM}{vid}/hqdefault.jpg", "embed_url": f"{EMB}{vid}",
                    "original_url": f"{RED}{p.get('permalink', '')}"
                })
    return out

def main():
    cands = reddit_vids("day") + yt_trend(None, 25, True, 500000) or yt_trend(None, 15, True)
    if not cands:
        return
    now = datetime.datetime.now(TZ)
    today, tstr = now.strftime("%B %d, %Y"), now.strftime("%I:%M %p %Z")
    hist, seen = [], {today}
    if os.path.exists("winner.json"):
        old = get_json("file://") if False else json.load(open("winner.json", "r", encoding="utf-8"))
        od = old.get("updated_date", "")
        if "title" in old and od and od not in seen:
            seen.add(od)
            hist.append({k: old.get(k, "") for k in ["updated_date", "title", "channel", "score", "views", "source", "thumbnail", "embed_url", "original_url"]})
        for h in old.get("history", []):
            if h.get("updated_date") and h["updated_date"] not in seen:
                seen.add(h["updated_date"])
                hist.append(h)
    w = max(cands, key=lambda x: x["score"])
    w.update({"updated_date": today, "last_checked": tstr, "history": hist, "summary": f"Selected as today's #1 breakout viral video with an Outlier Velocity Score of {w['score']:,}. Posted by {w['channel']} {w['hours_old']}h ago, reaching {w['views']} across {w['source']}."})
    h60 = yt_hour() + reddit_vids("hour")
    if h60:
        top60 = max(h60, key=lambda x: x["score"])
        top60.update({"updated_date": f"Last 60 Mins ({tstr})", "summary": f"Fastest upload of the past hour ({top60['mins_old']}m ago) by {top60['channel']} with {top60['views']} and a 60m Score of {top60['score']:,}."})
        w["hot_60m"] = top60
    cats = []
    for cid, cname, cicon in CATS:
        cv = yt_trend(cid, 10, False)
        if cv:
            tc = max(cv, key=lambda x: x["score"])
            tc.update({"category_name": cname, "category_icon": cicon, "updated_date": f"Top {cname} • {today}", "summary": f"#1 in {cname} today with a Viral Velocity Score of {tc['score']:,} ({tc['views']} views)."})
            cats.append(tc)
    w["categories"] = cats
    json.dump(w, open("winner.json", "w", encoding="utf-8"), indent=2)

if __name__ == "__main__":
    main()
