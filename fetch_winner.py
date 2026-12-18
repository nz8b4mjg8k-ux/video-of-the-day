import os
import json
import datetime
from zoneinfo import ZoneInfo
import urllib.request

YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY")
LOCAL_TZ = ZoneInfo("America/New_York")

def get_youtube_videos():
    if not YOUTUBE_API_KEY:
        return []
    base = "".join(["https://", "www.googleapis.", "com/youtube/v3/videos"])
    url = f"{base}?part=snippet,statistics&chart=mostPopular&regionCode=US&maxResults=15&key={YOUTUBE_API_KEY}"
    req = urllib.request.urlopen(url)
    data = json.loads(req.read().decode("utf-8"))
    results = []
    now = datetime.datetime.now(datetime.timezone.utc)

    for item in data.get("items", []):
        stats = item.get("statistics", {})
        snippet = item.get("snippet", {})
        views = int(stats.get("viewCount", 0))
        likes = int(stats.get("likeCount", 0))
        comments = int(stats.get("commentCount", 0))
        pub_str = snippet.get("publishedAt", "").replace("Z", "+00:00")
        pub_time = datetime.datetime.fromisoformat(pub_str)
        hours_old = max((now - pub_time).total_seconds() / 3600.0, 1.0)

        score = round((views + (likes * 15) + (comments * 30)) / (hours_old ** 1.15), 2)
        embed_base = "".join(["https://", "www.youtube.", "com/embed/"])
        watch_base = "".join(["https://", "www.youtube.", "com/watch?v="])

        results.append({
            "source": "YouTube",
            "id": item["id"],
            "title": snippet.get("title", "Untitled Video"),
            "channel": snippet.get("channelTitle", "Unknown Creator"),
            "views": f"{views:,}",
            "likes": f"{likes:,}",
            "hours_old": round(hours_old, 1),
            "score": score,
            "embed_url": f"{embed_base}{item['id']}",
            "original_url": f"{watch_base}{item['id']}"
        })
    return results

def get_reddit_videos():
    url = "".join(["https://", "www.reddit.", "com/r/videos/top.json?t=day&limit=15"])
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 VideoOfTheDayBot/1.0"})
    try:
        res = urllib.request.urlopen(req)
        data = json.loads(res.read().decode("utf-8"))
    except Exception:
        return []

    results = []
    now_ts = datetime.datetime.now(datetime.timezone.utc).timestamp()

    for post in data.get("data", {}).get("children", []):
        p = post.get("data", {})
        post_url = p.get("url", "")
        if "youtube." in post_url or "youtu." in post_url:
            vid_id = post_url.split("v=")[-1].split("&")[0] if "v=" in post_url else post_url.split("/")[-1].split("?")[0]
            upvotes = int(p.get("ups", 0))
            comments = int(p.get("num_comments", 0))
            hours_old = max((now_ts - p.get("created_utc", now_ts)) / 3600.0, 1.0)

            score = round(((upvotes * 120) + (comments * 250)) / (hours_old ** 1.15), 2)
            embed_base = "".join(["https://", "www.youtube.", "com/embed/"])
            reddit_base = "".join(["https://", "www.reddit.", "com"])

            results.append({
                "source": "Reddit (r/videos)",
                "id": vid_id,
                "title": p.get("title", "Untitled Reddit Pick"),
                "channel": f"u/{p.get('author', 'redditor')}",
                "views": f"{upvotes:,} upvotes",
                "likes": f"{comments:,} comments",
                "hours_old": round(hours_old, 1),
                "score": score,
                "embed_url": f"{embed_base}{vid_id}",
                "original_url": f"{reddit_base}{p.get('permalink', '')}"
            })
    return results

def main():
    candidates = get_youtube_videos() + get_reddit_videos()
    if not candidates:
        print("No videos fetched.")
        return

    today_str = datetime.datetime.now(LOCAL_TZ).strftime("%B %d, %Y")
    history = []

    if os.path.exists("winner.json"):
        try:
            with open("winner.json", "r", encoding="utf-8") as f:
                old_data = json.load(f)
            history = old_data.get("history", [])
            old_date = old_data.get("updated_date", "")
            if "title" in old_data and old_date and old_date != today_str:
                if not any(h.get("updated_date") == old_date for h in history):
                    history.insert(0, {
                        "updated_date": old_date,
                        "title": old_data["title"],
                        "channel": old_data.get("channel", ""),
                        "score": old_data.get("score", 0),
                        "views": old_data.get("views", ""),
                        "source": old_data.get("source", ""),
                        "original_url": old_data.get("original_url", "")
                    })
        except Exception:
            pass

    winner = max(candidates, key=lambda x: x["score"])
    winner["updated_date"] = today_str
    winner["summary"] = (
        f"Selected as today's #1 viral video with a Viral Velocity Score of {winner['score']:,}. "
        f"Posted by {winner['channel']} just {winner['hours_old']} hours ago, it surged to "
        f"{winner['views']} and {winner['likes']} across {winner['source']}."
    )
    winner["history"] = history[:30]

    with open("winner.json", "w", encoding="utf-8") as f:
        json.dump(winner, f, indent=2)
    print(f"Winner saved for {today_str}: {winner['title']} ({winner['score']})")

if __name__ == "__main__":
    main()
