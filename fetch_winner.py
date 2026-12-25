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

def parse_yt(items, smap, src, use_6factor=True, hourly=False, min_views=5000, max_hrs=None):
    out, now = [], datetime.datetime.now(datetime.timezone.utc)
    for it in items:
        st, sn, status = it.get("statistics", {}), it.get("snippet", {}), it.get("status", {})
        if status and not status.get("embeddable", True):
            continue
        if sn.get("liveBroadcastContent", "none") != "none":
            continue
        v, l, c = int(st.get("viewCount", 0)), int(st.get("likeCount", 0)), int(st.get("commentCount", 0))
        if v < min_views:
            continue
        pub = datetime.datetime.fromisoformat(sn.get("publishedAt", "").replace("Z", "+00:00"))
        hrs = max((now - pub).total_seconds() / 3600.0, 0.1)
        if max_hrs and hrs > max_hrs:
            continue
        mins = max((now - pub).total_seconds() / 60.0, 5.0)
        sub = smap.get(sn.get("channelId", ""), 50000)

        vel = ((v + 20 * l + 50 * c) / mins) * 60 if hourly else (v + 20 * l + 50 * c) / (max(hrs, 1.0) ** 1.2)
        if use_6factor:
            baseline = max(sub ** 0.75, 10.0)
            surprise = max(v / baseline, 0.1) ** 0.30
            conviction = (1.0 + ((l + 3.0 * c) / max(v, 1))) ** 2
            sc = round(vel * surprise * conviction, 2)
        else:
            sc = round(vel, 2)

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
            "thumbnail": f"{THM}{vid}/mqdefault.jpg", "embed_url": f"{EMB}{vid}", "original_url": f"{WCH}{vid}"
        })
    return out

def yt_search_window(minutes, src_label, min_views=5000, max_hrs=None, hourly=False):
    if not KEY:
        return []
    ago = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = [i["id"]["videoId"] for i in get_json(f"{YT_SCH}?part=id&type=video&videoEmbeddable=true&order=viewCount&publishedAfter={ago}&relevanceLanguage=en&maxResults=25&key={KEY}").get("items", []) if "videoId" in i.get("id", {})]
    if not ids:
        return []
    items = get_json(f"{YT_VID}?part=snippet,statistics,status&id={','.join(ids)}&key={KEY}").get("items", [])
    return parse_yt(items, get_subs([i.get("snippet", {}).get("channelId", "") for i in items]), src_label, True, hourly, min_views, max_hrs)

def yt_trend(cid=None, n=12, use_6factor=False, min_views=5000):
    if not KEY:
        return []
    url = f"{YT_VID}?part=snippet,statistics,status&chart=mostPopular&regionCode=US&maxResults={n}&key={KEY}" + (f"&videoCategoryId={cid}" if cid else "")
    items = get_json(url).get("items", [])
    smap = get_subs([i.get("snippet", {}).get("channelId", "") for i in items]) if use_6factor else {}
    return parse_yt(items, smap, "YouTube", use_6factor, False, min_views, None)

def reddit_vids(tf="day"):
    posts, now = {}, datetime.datetime.now(datetime.timezone.utc).timestamp()
    for s in SUBS:
        for ch in get_json(f"{RED}/r/{s}/top.json?t={tf}&limit=10", {"User-Agent": "Mozilla/5.0 VIBV/1.0"}).get("data", {}).get("children", []):
            p = ch.get("data", {})
            u = p.get("url", "")
            if "youtube." in u or "youtu." in u:
                vid = u.split("v=")[-1].split("&")[0] if "v=" in u else u.split("/")[-1].split("?")[0]
                up, cm = int(p.get("ups", 0)), int(p.get("num_comments", 0))
                hrs = max((now - p.get("created_utc", now)) / 3600.0, 0.25)
                if vid and (vid not in posts or up > posts[vid]["up"]):
                    posts[vid] = {"sub": s, "up": up, "cm": cm, "hrs": hrs, "title": p.get("title", ""), "author": p.get("author", "redditor"), "permalink": p.get("permalink", "")}
    if not posts or not KEY:
        return []
    items = get_json(f"{YT_VID}?part=snippet,statistics,status&id={','.join(list(posts.keys())[:40])}&key={KEY}").get("items", [])
    yt_parsed = {x["id"]: x for x in parse_yt(items, get_subs([i.get("snippet", {}).get("channelId", "") for i in items]), "Reddit", True, tf == "hour", 5000, 48)}
    out = []
    for vid, rp in posts.items():
        if vid not in yt_parsed:
            continue
        base = dict(yt_parsed[vid])
        r_vel = ((rp["up"] * 85) + (rp["cm"] * 250)) / (max(rp["hrs"], 0.5) ** 1.2)
        base["score"] = round(max(base["score"], r_vel) * 1.25, 2)
        base["score_fmt"] = f"{fmt_num(base['score'])} pts"
        base["source"] = f"r/{rp['sub']} + YT"
        base["original_url"] = f"{RED}{rp['permalink']}"
        out.append(base)
    return out

def dedup_merge(yt_list, red_list):
    red_ids = {x["id"] for x in red_list}
    merged = {}
    for x in yt_list + red_list:
        vid = x["id"]
        if vid in red_ids and not x["source"].startswith("r/"):
            x = dict(x)
            x["score"] = round(x["score"] * 1.5, 2)
            x["score_fmt"] = f"{fmt_num(x['score'])} pts"
            x["source"] = f"{x['source']} + Reddit"
        if vid not in merged or x["score"] > merged[vid]["score"]:
            merged[vid] = x
    return sorted(merged.values(), key=lambda x: x["score"], reverse=True)

def main():
    yt_24 = yt_search_window(1440, "YouTube Breakout", 5000, 36, False) or yt_trend(None, 25, True, 5000)
    cands = dedup_merge(yt_24, reddit_vids("day"))
    if not cands:
        return

    print("=== TOP 10 DAILY CANDIDATES (6-FACTOR VIBV) ===")
    for idx, c in enumerate(cands[:10], 1):
        print(f"#{idx}: {c['title'][:55]} | {c['channel']} ({c['subs']} subs) | {c['views']} | {c['age']} | Score: {c['score']:,}")

    now = datetime.datetime.now(TZ)
    today, tstr = now.strftime("%B %d, %Y"), now.strftime("%I:%M %p %Z")
    hist, seen = [], set()
    keep_keys = ["updated_date", "badge_label", "title", "channel", "subs", "views", "raw_views", "speed", "boost", "likes", "comments", "engagement", "age", "score", "score_fmt", "source", "thumbnail", "embed_url", "original_url"]

    if os.path.exists("winner.json"):
        try:
            old = json.load(open("winner.json", "r", encoding="utf-8"))
            od = old.get("updated_date", "")
            if od and od != today:
                if "title" in old:
                    item = {k: old.get(k, "") for k in keep_keys}
                    item["badge_label"] = "🏆 Daily #1"
                    hist.append(item)
                    seen.add((od, "🏆 Daily #1"))
                for oc in old.get("categories", []):
                    lbl = f"{oc.get('category_icon', '🏆')} {oc.get('category_name', 'Category')}"
                    if (od, lbl) not in seen:
                        c_item = {k: oc.get(k, "") for k in keep_keys}
                        c_item["updated_date"] = od
                        c_item["badge_label"] = lbl
                        hist.append(c_item)
                        seen.add((od, lbl))
            for h in old.get("history", []):
                hd, hlbl = h.get("updated_date", ""), h.get("badge_label", "🏆 Daily #1")
                if hd and hd != today and (hd, hlbl) not in seen:
                    h["badge_label"] = hlbl
                    hist.append(h)
                    seen.add((hd, hlbl))
        except Exception:
            pass

    w = dict(cands[0])
    w.update({"updated_date": today, "last_checked": tstr, "daily_top3": cands[:3], "history": hist})

    h60 = dedup_merge(yt_search_window(60, "YouTube (60m)", 500, 1.5, True), reddit_vids("hour"))
    w["hot_60m_top3"] = h60[:3]

    used_ids = {x["id"] for x in cands[:3]}
    cats = []
    for cid, cname, cicon in CATS:
        cv = [v for v in yt_trend(cid, 12, False, 5000) if v["id"] not in used_ids]
        if cv:
            tc = max(cv, key=lambda x: x["score"])
            used_ids.add(tc["id"])
            tc.update({"category_name": cname, "category_icon": cicon, "updated_date": f"Top {cname} • {today}"})
            cats.append(tc)
    w["categories"] = cats
    json.dump(w, open("winner.json", "w", encoding="utf-8"), indent=2)

if __name__ == "__main__":
    main()
