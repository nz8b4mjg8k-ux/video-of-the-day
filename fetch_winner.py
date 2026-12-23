import os
import json
import datetime
from zoneinfo import ZoneInfo
import urllib.request

YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY")
LOCAL_TZ = ZoneInfo("America/New_York")

VIRAL_SUBREDDITS = [
    "Unexpected",
    "PublicFreakout",
    "nextfuckinglevel",
    "ContagiousLaughter",
    "Damnthatsinteresting",
    "videos"
]

CATEGORIES = [
    {"id": "10", "name": "Music", "icon": "🎵"},
    {"id": "20", "name": "Gaming", "icon": "🎮"},
    {"id": "24", "name": "Entertainment", "icon": "🎬"},
    {"id": "23", "name": "Comedy", "icon": "😂"},
    {"id": "17", "name": "Sports", "icon": "⚽"},
    {"id": "28", "name": "Tech & Science", "icon": "💻"}
]

def get_channel_subs(channel_ids):
    if not YOUTUBE_API_KEY or not channel_ids:
        return {}
    unique_ids = list(set(channel_ids))[:50]
    base = "".join(["https://", "www.googleapis.", "com/youtube/v3/channels"])
    url = f"{base}?part=statistics&id={','.join(unique_ids)}&key={YOUTUBE_API_KEY}"
    try:
        req = urllib.request.urlopen(url)
        data = json.loads(req.read().decode("utf-8"))
        subs_map = {}
        for item in data.get("items", []):
            stats = item.get("statistics", {})
            subs = int(stats.get("subscriberCount", 10000))
            subs_map[item["id"]] = max(subs, 100)
        return subs_map
    except Exception:
        return {}

def parse_yt_items(items, subs_map, source_label="YouTube", use_outlier=False, max_subs=None):
    results = []
    now = datetime.datetime.now(datetime.timezone.utc)
    embed_base = "".join(["https://", "www.youtube.", "com/embed/"])
    watch_base = "".join(["https://", "www.youtube.", "com/watch?v="])
    thumb_base = "".join(["https://", "i.ytimg.", "com/vi/"])

    for item in items:
        stats = item.get("statistics", {})
        snippet = item.get("snippet", {})
        chan_id = snippet.get("channelId", "")
        subs = subs_map.get(chan_id, 50000)

        if max_subs and subs > max_subs:
            continue

        views = int(stats.get("viewCount", 0))
        likes = int(stats.get("likeCount", 0))
        comments = int(stats.get("commentCount", 0))
        pub_str = snippet.get("publishedAt", "").replace("Z", "+00:00")
        pub_time = datetime.datetime.fromisoformat(pub_str)
        hours_old = max((now - pub_time).total_seconds() / 3600.0, 1.0)

        velocity = (views + (likes * 15) + (comments * 30)) / (hours_old ** 1.15)
        if use_outlier:
            outlier_mult = max(views / subs, 0.1) ** 0.45
            score = round(velocity * outlier_mult, 2)
            ratio = round(views / subs, 1)
            views_label = f"{views:,} ({ratio}x subs)"
            chan_label = f"{snippet.get('channelTitle', 'Unknown')} ({subs:,} subs)"
        else:
            score = round(velocity, 2)
            views_label = f"{views:,}"
            chan_label = snippet.get("channelTitle", "Unknown")

        vid_id = item["id"]
        results.append({
            "source": source_label,
            "id": vid_id,
            "title": snippet.get("title", "Untitled Video"),
            "channel": chan_label,
            "views": views_label,
            "likes": f"{likes:,}",
            "hours_old": round(hours_old, 1),
            "score": score,
            "thumbnail": f"{thumb_base}{vid_id}/hqdefault.jpg",
            "embed_url": f"{embed_base}{vid_id}",
            "original_url": f"{watch_base}{vid_id}"
        })
    return results

def get_youtube_trending(category_id=None, max_results=25, use_outlier=False, max_subs=None):
    if not YOUTUBE_API_KEY:
        return []
    base = "".join(["https://", "www.googleapis.", "com/youtube/v3/videos"])
    url = f"{base}?part=snippet,statistics&chart=mostPopular&regionCode=US&maxResults={max_results}&key={YOUTUBE_API_KEY}"
    if category_id:
        url += f"&videoCategoryId={category_id}"
    try:
        req = urllib.request.urlopen(url)
        data = json.loads(req.read().decode("utf-8"))
        items = data.get("items", [])
        subs_map = get_channel_subs([i.get("snippet", {}).get("channelId", "") for i in items]) if use_outlier else {}
        return parse_yt_items(items, subs_map, "YouTube Breakout" if use_outlier else "YouTube", use_outlier, max_subs)
    except Exception:
        return []
        def get_youtube_last_hour():
    if not YOUTUBE_API_KEY:
        return []
    now = datetime.datetime.now(datetime.timezone.utc)
    one_hour_ago = (now - datetime.timedelta(minutes=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
    search_base = "".join(["https://", "www.googleapis.", "com/youtube/v3/search"])
    search_url = f"{search_base}?part=id&type=video&order=viewCount&publishedAfter={one_hour_ago}&regionCode=US&maxResults=10&key={YOUTUBE_API_KEY}"
    try:
        s_req = urllib.request.urlopen(search_url)
        s_data = json.loads(s_req.read().decode("utf-8"))
        vid_ids = [item["id"]["videoId"] for item in s_data.get("items", []) if "videoId" in item.get("id", {})]
        if not vid_ids:
            return []
        vid_base = "".join(["https://", "www.googleapis.", "com/youtube/v3/videos"])
        vid_url = f"{vid_base}?part=snippet,statistics&id={','.join(vid_ids)}&key={YOUTUBE_API_KEY}"
        v_req = urllib.request.urlopen(vid_url)
        v_data = json.loads(v_req.read().decode("utf-8"))
    except Exception:
        return []

    items = v_data.get("items", [])
    subs_map = get_channel_subs([i.get("snippet", {}).get("channelId", "") for i in items])
    results = []
    embed_base = "".join(["https://", "www.youtube.", "com/embed/"])
    watch_base = "".join(["https://", "www.youtube.", "com/watch?v="])
    thumb_base = "".join(["https://", "i.ytimg.", "com/vi/"])

    for item in items:
        stats = item.get("statistics", {})
        snippet = item.get("snippet", {})
        chan_id = snippet.get("channelId", "")
        subs = subs_map.get(chan_id, 50000)
        views = int(stats.get("viewCount", 0))
        likes = int(stats.get("likeCount", 0))
        comments = int(stats.get("commentCount", 0))
        pub_str = snippet.get("publishedAt", "").replace("Z", "+00:00")
        pub_time = datetime.datetime.fromisoformat(pub_str)
        mins_old = max((now - pub_time).total_seconds() / 60.0, 5.0)

        velocity = ((views + (likes * 15) + (comments * 30)) / mins_old) * 60
        outlier_mult = max(views / subs, 0.1) ** 0.45
        score = round(velocity * outlier_mult, 2)
        vid_id = item["id"]

        results.append({
            "source": "YouTube (Last 60m)",
            "id": item["id"],
            "title": snippet.get("title", "Untitled Video"),
            "channel": f"{snippet.get('channelTitle', 'Unknown')} ({subs:,} subs)",
            "views": f"{views:,}",
            "likes": f"{likes:,}",
            "mins_old": round(mins_old),
            "score": score,
            "thumbnail": f"{thumb_base}{vid_id}/hqdefault.jpg",
            "embed_url": f"{embed_base}{vid_id}",
            "original_url": f"{watch_base}{vid_id}"
        })
    return results

def get_reddit_videos(timeframe="day"):
    results = []
    now_ts = datetime.datetime.now(datetime.timezone.utc).timestamp()
    embed_base = "".join(["https://", "www.youtube.", "com/embed/"])
    reddit_base = "".join(["https://", "www.reddit.", "com"])
    thumb_base = "".join(["https://", "i.ytimg.", "com/vi/"])

    for sub in VIRAL_SUBREDDITS:
        url = "".join(["https://", "www.reddit.", f"com/r/{sub}/top.json?t={timeframe}&limit=10"])
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 VIBVBot/1.0"})
        try:
            res = urllib.request.urlopen(req)
            data = json.loads(res.read().decode("utf-8"))
        except Exception:
            continue

        for post in data.get("data", {}).get("children", []):
            p = post.get("data", {})
            post_url = p.get("url", "")
            if "youtube." in post_url or "youtu." in post_url:
                vid_id = post_url.split("v=")[-1].split("&")[0] if "v=" in post_url else post_url.split("/")[-1].split("?")[0]
                upvotes = int(p.get("ups", 0))
                comments = int(p.get("num_comments", 0))
                hours_old = max((now_ts - p.get("created_utc", now_ts)) / 3600.0, 0.25)

                score = round(((upvotes * 250) + (comments * 500)) / (hours_old ** 1.15), 2)

                results.append({
                    "source": f"r/{sub}",
                    "id": vid_id,
                    "title": p.get("title", "Untitled Reddit Pick"),
                    "channel": f"u/{p.get('author', 'redditor')}",
                    "views": f"{upvotes:,} upvotes",
                    "likes": f"{comments:,} comments",
                    "hours_old": round(hours_old, 1),
                    "mins_old": round(hours_old * 60),
                    "score": score,
                    "thumbnail": f"{thumb_base}{vid_id}/hqdefault.jpg",
                    "embed_url": f"{embed_base}{vid_id}",
                    "original_url": f"{reddit_base}{p.get('permalink', '')}"
                })
    return results

def main():
    daily_candidates = get_reddit_videos("day") + get_youtube_trending(max_results=25, use_outlier=True, max_subs=500000)
    if not daily_candidates:
        daily_candidates = get_youtube_trending(max_results=15, use_outlier=True)
    if not daily_candidates:
        print("No videos fetched.")
        return

    now_local = datetime.datetime.now(LOCAL_TZ)
    today_str = now_local.strftime("%B %d, %Y")
    time_str = now_local.strftime("%I:%M %p %Z")
    clean_history = list()
    seen_dates = {today_str}

    if os.path.exists("winner.json"):
        try:
            with open("winner.json", "r", encoding="utf-8") as f:
                old_data = json.load(f)

            old_date = old_data.get("updated_date", "")
            if "title" in old_data and old_date and old_date not in seen_dates:
                seen_dates.add(old_date)
                clean_history.append({
                    "updated_date": old_date,
                    "title": old_data["title"],
                    "channel": old_data.get("channel", ""),
                    "score": old_data.get("score", 0),
                    "views": old_data.get("views", ""),
                    "source": old_data.get("source", ""),
                    "thumbnail": old_data.get("thumbnail", ""),
                    "embed_url": old_data.get("embed_url", ""),
                    "original_url": old_data.get("original_url", "")
                })

            for item in old_data.get("history", list()):
                h_date = item.get("updated_date", "")
                if h_date and h_date not in seen_dates:
                    seen_dates.add(h_date)
                    clean_history.append(item)
        except Exception:
            pass

    winner = max(daily_candidates, key=lambda x: x["score"])
    winner["updated_date"] = today_str
    winner["last_checked"] = time_str
    winner["summary"] = (
        f"Selected as today's #1 breakout viral video with an Outlier Velocity Score of {winner['score']:,}. "
        f"Posted by {winner['channel']} just {winner['hours_old']} hours ago, reaching "
        f"{winner['views']} across {winner['source']}."
    )

    hourly_candidates = get_youtube_last_hour() + get_reddit_videos("hour")
    if hourly_candidates:
        hot_60 = max(hourly_candidates, key=lambda x: x["score"])
        mins_label = hot_60.get("mins_old", 60)
        hot_60["updated_date"] = f"Last 60 Mins (as of {time_str})"
        hot_60["summary"] = (
            f"Fastest-accelerating upload of the past hour ({mins_label} mins ago) by {hot_60['channel']} "
            f"with {hot_60['views']} and a 60-Minute Breakout Score of {hot_60['score']:,}."
        )
        winner["hot_60m"] = hot_60

    category_winners = list()
    for cat in CATEGORIES:
        cat_videos = get_youtube_trending(category_id=cat["id"], max_results=10, use_outlier=False)
        if cat_videos:
            top_cat = max(cat_videos, key=lambda x: x["score"])
            top_cat["category_name"] = cat["name"]
            top_cat["category_icon"] = cat["icon"]
            top_cat["updated_date"] = f"Top {cat['name']} • {today_str}"
            top_cat["summary"] = (
                f"#1 in {cat['name']} today with a Viral Velocity Score of {top_cat['score']:,}. "
                f"Uploaded by {top_cat['channel']} ({top_cat['hours_old']}h ago), hitting {top_cat['views']} views."
            )
            category_winners.append(top_cat)

    winner["categories"] = category_winners
    winner["history"] = clean_history

    with open("winner.json", "w", encoding="utf-8") as f:
        json.dump(winner, f, indent=2)
    print(f"Saved Breakout Winner: {winner['title']} ({winner['score']})")

if __name__ == "__main__":
    main()
