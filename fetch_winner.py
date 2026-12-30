import os, re, html, json, math, datetime, urllib.request
from zoneinfo import ZoneInfo

KEY = os.environ.get("YOUTUBE_API_KEY")
TZ = ZoneInfo("America/New_York")
SUBS = ["Unexpected", "PublicFreakout", "nextfuckinglevel", "ContagiousLaughter", "Damnthatsinteresting", "videos", "canada", "interestingasfuck", "funny", "gaming", "Music", "sports", "aww", "BeAmazed", "oddlysatisfying"]
CATS = [("10", "Music", "🎵"), ("20", "Gaming", "🎮"), ("24", "Pop Culture", "🎬"), ("23", "Comedy", "😂"), ("17", "Sports", "⚽"), ("28", "Tech & Future", "🚀"), ("15", "Animals", "🐾"), ("22", "Creators", "🔥")]
ALLOWED_COUNTRIES = {"", "US", "CA", "GB", "AU", "NZ"}
FOREIGN_RE = re.compile(r"(netflix india|bollywood|tollywood|kollywood|mollywood|sandalwood|box office collection|\bhindi\b|\btamil\b|\btelugu\b|\bmalayalam\b|\bkannada\b|\bpunjabi\b|\bbhojpuri\b|\bmarathi\b|t-series|zee music|sony music india|yrf|saregama|set india|colors tv|ary digital|geo entertainment|hum tv|ndtv|aaj tak|manorama|asianet|sun tv|manju warrier|nithiin|nani)", re.I)
NO_EMBED_RE = re.compile(r"\b(nfl|nba|mlb|nhl|ufc|wwe|espn|fox sports|cbs sports|nbc sports|sky sports|premier league|champions league|fifa|formula 1|f1|nascar|pga tour|bleacher report|house of highlights|sportscenter|undisputed|first take|pat mcafee|jimmy kimmel|jimmy fallon|stephen colbert|seth meyers|saturday night live|snl|the tonight show|late show|comedy central|adult swim|cartoon network|disney|marvel|star wars|warner bros|universal pictures|paramount|sony pictures|lionsgate)\b", re.I)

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

def get_chan_stats(cids):
    u = list(set(cids))[:50]
    if not KEY or not u:
        return {}
    d = get_json(f"{YT_CHN}?part=statistics,snippet&id={','.join(u)}&key={KEY}")
    out = {}
    for i in d.get("items", []):
        st, sn = i.get("statistics", {}), i.get("snippet", {})
        out[i["id"]] = {
            "subs": max(int(st.get("subscriberCount", 10000)), 100),
            "tot_views": max(int(st.get("viewCount", 100000)), 1000),
            "country": (sn.get("country") or "").upper()
        }
    return out

def parse_dur(iso):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    return (int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)) if m else 60

def fmt_num(n):
    if n >= 1_000_000:
        return f"{round(n / 1_000_000, 1)}M"
    if n >= 1_000:
        return f"{round(n / 1_000, 1)}K"
    return str(int(n))

def fmt_age(hrs, mins):
    if hrs < 1.5:
        return f"{round(mins)}m ago"
    if hrs < 48.0:
        return f"{round(hrs, 1)}h ago"
    return f"{round(hrs / 24.0, 1)}d ago"

def parse_yt(items, cmap, src, prev_speeds, use_15=True, min_views=5000, max_hrs=None, cat_label="Breakout"):
    out, now = [], datetime.datetime.now(datetime.timezone.utc)
    for it in items:
        st, sn, status, cd = it.get("statistics", {}), it.get("snippet", {}), it.get("status", {}), it.get("contentDetails", {})
        if status and not status.get("embeddable", True):
            continue
        if sn.get("liveBroadcastContent", "none") != "none" or "liveStreamingDetails" in it:
            continue
        title = sn.get("title", "Untitled")
        if re.search(r"\b(live|24/7)\b", title, re.I) or "🔴" in title:
            continue
        lang = (sn.get("defaultAudioLanguage") or sn.get("defaultLanguage") or "").lower()
        if lang and (not lang.startswith("en") or lang == "en-in"):
            continue
        if re.search(r"[^\x00-\x7F\u2010-\u205F\u2600-\u27BF\U0001F000-\U0001FFFF]", title + sn.get("channelTitle", "")):
            continue
        if re.search(r"\b(el|la|los|las|del|con|por|para|una|como|que|mais|nao|avec|dans|pour|und|der|die|das|kaise|mein|kya|hai|aur)\b", title, re.I):
            continue
        v, l, c = int(st.get("viewCount", 0)), int(st.get("likeCount", 0)), int(st.get("commentCount", 0))
        if v < min_views or (c / max(v, 1)) < 0.0005:
            continue
        blob = f"{title} {sn.get('description', '')[:400]}".lower()
        if re.search(r"(#ai\b|#aigenerated|#aishorts|#aiart|#sora|#kling|#runway|#midjourney|#ghibli|#ghibili|ai drama|ai soap|ai short film|ai story|ai movie|veo\s*[23]|hailuo)", blob):
            continue
        if re.search(r"\b(ep|episode|part)\s*\d+\b", title, re.I) and (c / max(v, 1)) < 0.0012:
            continue
        if FOREIGN_RE.search(f"{blob} {sn.get('channelTitle', '')}"):
            continue
        if NO_EMBED_RE.search(f"{title} {sn.get('channelTitle', '')}"):
            continue

        cinfo = cmap.get(sn.get("channelId", ""), {"subs": 50000, "tot_views": 500000, "country": ""})
        if cinfo.get("country", "") not in ALLOWED_COUNTRIES:
            continue

        pub = datetime.datetime.fromisoformat(sn.get("publishedAt", "").replace("Z", "+00:00"))
        hrs = max((now - pub).total_seconds() / 3600.0, 0.15)
        if max_hrs and hrs > max_hrs:
            continue
        mins = max((now - pub).total_seconds() / 60.0, 5.0)
        sub, tot_v = cinfo["subs"], cinfo["tot_views"]
        dur_sec = max(parse_dur(cd.get("duration", "PT1M")), 5)

        if re.search(r"\b(official trailer|official teaser|teaser trailer|first look|motion poster|lyrical video|full video song)\b", title, re.I) and sub < 5_000_000:
            continue
        if min_views >= 5000 and dur_sec < 30:
            continue
        if min_views >= 5000 and (v / max(sub, 1)) < 0.08:
            continue

        is_hd = cd.get("definition", "hd") == "hd"
        speed_hr = round(v / max(hrs, 0.25))
        prev_sp = prev_speeds.get(it["id"], 0)
        accel = min(max(speed_hr / prev_sp, 0.75), 1.60) if prev_sp > 0 else 1.0
        vel = (v + 20 * l + 60 * c) / (max(hrs, 1.0) ** 1.25)

        if use_15:
            surprise = max(v / max(sub ** 0.72, 10.0), 0.1) ** 0.28
            cat_share = 1.0 + min(v / max(tot_v, v), 0.50)
            conviction = (1.0 + ((l + 4.0 * c) / max(v, 1))) ** 2
            polar = 1.0 + min(c / max(l, 1), 0.50)
            watch_mult = min(max(math.log10(max(dur_sec, 10)) / 2.0, 0.55), 1.35)
            hd_mult = 1.08 if is_hd else 1.0
            sc = round(vel * accel * surprise * cat_share * conviction * polar * watch_mult * hd_mult, 2)
        else:
            sc = round(vel, 2)

        tier = "🔥 Historic Anomaly" if sc >= 5_000_000 else ("⚡ Breakout Surge" if sc >= 500_000 else "📈 High Velocity")
        boost_val = round(v / sub, 1)
        sub_tag = "Hidden Gem" if (sub < 100_000 and boost_val >= 2.0) else ("Fast Rising" if hrs <= 6.0 else "Viral Hit")
        vid = it["id"]
        out.append({
            "source": src, "id": vid, "title": title, "tier": tier, "cat_tag": cat_label, "sub_tag": sub_tag,
            "channel": sn.get("channelTitle", "Unknown"), "subs": f"{sub:,}",
            "cat_share": f"{round(min((v / max(tot_v, v)) * 100, 100.0), 1)}%",
            "cross_platform": "Single Platform",
            "views": f"{fmt_num(v)} views", "raw_views": f"{v:,}",
            "speed": f"{fmt_num(speed_hr)}/hr", "raw_speed": speed_hr,
            "accel": f"{round(accel, 2)}x", "boost": f"{boost_val}x normal", "raw_boost": boost_val,
            "likes": f"{l:,}", "comments": f"{c:,}",
            "engagement": f"{round(((l + c) / max(v, 1)) * 100, 1)}%",
            "polarization": f"{round((c / max(l, 1)) * 100, 1)}%",
            "duration": f"{dur_sec // 60}:{dur_sec % 60:02d}", "hd": "HD (1080p+)" if is_hd else "SD",
            "age": fmt_age(hrs, mins),
            "score": sc, "score_fmt": f"{fmt_num(sc)} pts",
            "thumbnail": f"{THM}{vid}/mqdefault.jpg", "embed_url": f"{EMB}{vid}", "original_url": f"{WCH}{vid}"
        })
    return out
def yt_search_window(minutes, src_label, prev_speeds, min_views=5000, max_hrs=None):
    if not KEY:
        return []
    ago = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = [i["id"]["videoId"] for i in get_json(f"{YT_SCH}?part=id&type=video&videoEmbeddable=true&order=viewCount&publishedAfter={ago}&regionCode=US&relevanceLanguage=en&maxResults=50&key={KEY}").get("items", []) if "videoId" in i.get("id", {})]
    if not ids:
        return []
    items = get_json(f"{YT_VID}?part=snippet,statistics,status,contentDetails,liveStreamingDetails&id={','.join(ids)}&key={KEY}").get("items", [])
    return parse_yt(items, get_chan_stats([i.get("snippet", {}).get("channelId", "") for i in items]), src_label, prev_speeds, True, min_views, max_hrs, "Breakout")

def yt_trend(cid=None, cname="General", n=50, prev_speeds=None, use_15=False, min_views=5000, region="US"):
    if not KEY:
        return []
    url = f"{YT_VID}?part=snippet,statistics,status,contentDetails,liveStreamingDetails&chart=mostPopular&regionCode={region}&maxResults={n}&key={KEY}" + (f"&videoCategoryId={cid}" if cid else "")
    items = get_json(url).get("items", [])
    cmap = get_chan_stats([i.get("snippet", {}).get("channelId", "") for i in items])
    return parse_yt(items, cmap, f"YouTube ({region})", prev_speeds or {}, use_15, min_views, None, cname)

def reddit_vids(tf="day", prev_speeds=None):
    posts, now = {}, datetime.datetime.now(datetime.timezone.utc).timestamp()
    for s in SUBS:
        for ch in get_json(f"{RED}/r/{s}/top.json?t={tf}&limit=25", {"User-Agent": "Mozilla/5.0 VIBV/1.0"}).get("data", {}).get("children", []):
            p = ch.get("data", {})
            u = p.get("url", "")
            if "youtube." in u or "youtu." in u:
                vid = u.split("v=")[-1].split("&")[0] if "v=" in u else u.split("/")[-1].split("?")[0]
                up, cm = int(p.get("ups", 0)), int(p.get("num_comments", 0))
                ratio = float(p.get("upvote_ratio", 0.9))
                hrs = max((now - p.get("created_utc", now)) / 3600.0, 0.25)
                if vid:
                    if vid not in posts:
                        posts[vid] = {"subs": [s], "up": up, "cm": cm, "ratio": ratio, "hrs": hrs, "permalink": p.get("permalink", "")}
                    else:
                        if s not in posts[vid]["subs"]:
                            posts[vid]["subs"].append(s)
                        if up > posts[vid]["up"]:
                            posts[vid].update({"up": up, "cm": cm, "ratio": ratio, "hrs": hrs, "permalink": p.get("permalink", "")})
    if not posts or not KEY:
        return []
    out = []
    vid_keys = list(posts.keys())[:100]
    for idx in range(0, len(vid_keys), 50):
        chunk = vid_keys[idx:idx + 50]
        items = get_json(f"{YT_VID}?part=snippet,statistics,status,contentDetails,liveStreamingDetails&id={','.join(chunk)}&key={KEY}").get("items", [])
        yt_parsed = {x["id"]: x for x in parse_yt(items, get_chan_stats([i.get("snippet", {}).get("channelId", "") for i in items]), "Reddit", prev_speeds or {}, True, 5000, 48, "Reddit Viral")}
        for vid in chunk:
            if vid not in yt_parsed:
                continue
            rp = posts[vid]
            base = dict(yt_parsed[vid])
            spread_mult = 1.0 + (len(rp["subs"]) - 1) * 0.12
            social_mult = (0.85 + 0.30 * rp["ratio"]) * spread_mult
            r_vel = (((rp["up"] * 85) + (rp["cm"] * 250)) / (max(rp["hrs"], 1.0) ** 1.25)) * social_mult
            base["score"] = round(max(base["score"], r_vel) * 1.25, 2)
            base["score_fmt"] = f"{fmt_num(base['score'])} pts"
            base["source"] = f"r/{'+'.join(rp['subs'][:2])} + YT"
            base["cross_platform"] = f"Reddit ({len(rp['subs'])} sub{'s' if len(rp['subs']) > 1 else ''})"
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
            x["cross_platform"] = "1.50x Synergy (YT + Reddit)"
        if vid not in merged or x["score"] > merged[vid]["score"]:
            merged[vid] = x
    return sorted(merged.values(), key=lambda x: x["score"], reverse=True)

def is_clean_item(item):
    txt = f"{item.get('title', '')} {item.get('channel', '')}"
    if FOREIGN_RE.search(txt) or NO_EMBED_RE.search(txt):
        return False
    if re.search(r"[^\x00-\x7F\u2010-\u205F\u2600-\u27BF\U0001F000-\U0001FFFF]", txt):
        return False
    if re.search(r"\b(official trailer|official teaser|teaser trailer|first look|motion poster|lyrical video|full video song)\b", item.get("title", ""), re.I):
        return False
    return True

def _build_static_card(v, tag, ribbon_mode=None, rank_num=None, stroke="#595959"):
    t = html.escape(v.get("title", ""))
    vid = v.get("id", "")
    thm = html.escape(v.get("thumbnail") or (f"{THM}{vid}/mqdefault.jpg" if vid else ""))
    rs = int(v.get("raw_speed", 0))
    sp = f"{round(rs / 1000)}K/hr" if rs >= 1000 else f"{rs}/hr"
    rb = float(v.get("raw_boost", 0))
    stats = f"{html.escape(v.get('views', '0 views'))} • {sp}" + (f" • {round(rb)}x views vs subs" if rb >= 0.95 else "")
    badge = f'<span class="cat-pill">{html.escape(tag)}</span>'
    if ribbon_mode == "today":
        badge = '<div class="ribbon">TOP 10<br>TODAY</div>'
    elif ribbon_mode == "hot60":
        badge = '<div class="ribbon hot">HOT 10<br>60 MIN</div>'
    card = f'<div class="v-card"><div class="thumb-wrap"><img loading="lazy" src="{thm}" alt="{t}" />{badge}</div><div class="hover-panel"><div class="circle-row"><div class="c-btns"><button class="c-btn play">▶</button><button class="c-btn">⛶</button></div><button class="c-btn">⌄</button></div><div class="v-title" title="{t}">{t}</div><div class="mini-line">{stats}</div></div></div>'
    if rank_num:
        svg = f'<svg class="rank-svg" viewBox="0 0 70 130"><text x="35" y="112" text-anchor="middle" font-size="115" font-weight="900" font-family="Arial Black, Impact, sans-serif" fill="#141414" stroke="{stroke}" stroke-width="4">{rank_num}</text></svg>'
        return f'<div class="rank-item">{svg}{card}</div>'
    return card

def prerender_index(w):
    if not os.path.exists("index.html"):
        return
    try:
        src = open("index.html", "r", encoding="utf-8").read()
        t_esc = html.escape(w.get("title", "VIBV #1 Viral Video"))
        c_esc = html.escape(w.get("channel", "-"))
        a_esc = html.escape(w.get("age", "-"))
        s_esc = html.escape(w.get("source", "-"))
        d_esc = html.escape(w.get("updated_date", ""))
        v_esc = html.escape(w.get("views", "-"))
        thm_esc = html.escape(w.get("thumbnail", ""))
        rs = int(w.get("raw_speed", 0))
        sp_esc = f"{round(rs / 1000)}K/hr" if rs >= 1000 else f"{rs}/hr"
        rb = float(w.get("raw_boost", 0))
        b_esc = f"{round(rb)}x views vs subs" if rb >= 0.95 else "Top Trending"
        emb_esc = html.escape(w.get("embed_url", "")) + "?playsinline=1&rel=0&cc_load_policy=0&cc_lang_pref=none&iv_load_policy=3"
        orig_esc = html.escape(w.get("original_url", "#"))

        seo = (
            f'<meta name="description" content="VIBV #1 Viral Video Today: {t_esc} by {c_esc} ({v_esc}, {sp_esc}). Live North American Viral Index." />\n'
            f'  <meta property="og:title" content="VIBV #1 Today: {t_esc}" />\n'
            f'  <meta property="og:description" content="By {c_esc} • {v_esc} • {sp_esc}" />\n'
            f'  <meta property="og:image" content="{thm_esc}" />'
        )
        src = re.sub(r'<meta name="description"[^>]*>(?:\s*<meta property="og:[^>]*>)*', seo, src, count=1)
        src = re.sub(r'(<span id="date">)[^<]*(</span>)', rf'\g<1>{d_esc}\g<2>', src, count=1)
        src = re.sub(r'(<iframe id="main-player" src=")[^"]*(")', rf'\g<1>{emb_esc}\g<2>', src, count=1)
        src = re.sub(r'(<h2 id="main-title"[^>]*>)[^<]*(</h2>)', rf'\g<1>{t_esc}\g<2>', src, count=1)
        src = re.sub(r'(<strong id="main-chan"[^>]*>)[^<]*(</strong>)', rf'\g<1>{c_esc}\g<2>', src, count=1)
        src = re.sub(r'(<span id="main-age">)[^<]*(</span>)', rf'\g<1>{a_esc}\g<2>', src, count=1)
        src = re.sub(r'(<span id="main-src">)[^<]*(</span>)', rf'\g<1>{s_esc}\g<2>', src, count=1)
        src = re.sub(r'(<a id="main-orig" href=")[^"]*(")', rf'\g<1>{orig_esc}\g<2>', src, count=1)
        src = re.sub(r'(<strong id="main-views">)[^<]*(</strong>)', rf'\g<1>{v_esc}\g<2>', src, count=1)
        src = re.sub(r'(<strong id="main-speed">)[^<]*(</strong>)', rf'\g<1>{sp_esc}\g<2>', src, count=1)
        src = re.sub(r'(<strong id="main-boost">)[^<]*(</strong>)', rf'\g<1>{b_esc}\g<2>', src, count=1)

        d10 = w.get("daily_top10", [])
        if d10:
            d_html = "".join(_build_static_card(v, f"#{i+1} Today", "today", i+1, "#595959") for i, v in enumerate(d10))
            src = re.sub(r'(<div class="lane" id="daily-race-sec" style=")display:none;(")', rf'\g<1>display:block;\g<2>', src, count=1)
            src = re.sub(r'(<div class="swimlane" id="daily-race-grid">).*?(</div><!--DAILY_END-->)', rf'\g<1>{d_html}\g<2>', src, count=1, flags=re.S)

        h60 = w.get("hot_60m_top10", [])
        if h60:
            h_html = "".join(_build_static_card(v, f"#{i+1} (60m)", "hot60", i+1, "#e50914") for i, v in enumerate(h60))
            src = re.sub(r'(<div class="lane" id="hot60-sec" style=")display:none;(")', rf'\g<1>display:block;\g<2>', src, count=1)
            src = re.sub(r'(<div class="swimlane" id="hot60-grid">).*?(</div><!--HOT60_END-->)', rf'\g<1>{h_html}\g<2>', src, count=1, flags=re.S)

        cats = w.get("categories", [])
        if cats:
            c_html = "".join(_build_static_card(v, f"{v.get('category_icon', '🏆')} {v.get('category_name', '')}") for v in cats)
            src = re.sub(r'(<div class="lane" id="cat-sec" style=")display:none;(")', rf'\g<1>display:block;\g<2>', src, count=1)
            src = re.sub(r'(<div class="swimlane" id="cat-grid">).*?(</div><!--CAT_END-->)', rf'\g<1>{c_html}\g<2>', src, count=1, flags=re.S)

        pool = w.get("discovery_pool", [])[:12]
        if pool:
            e_html = "".join(_build_static_card(v, v.get("category_name") or v.get("cat_tag") or "Viral") for v in pool)
            src = re.sub(r'(<div class="feed-grid" id="endless-grid">).*?(</div><!--ENDLESS_END-->)', rf'\g<1>{e_html}\g<2>', src, count=1, flags=re.S)

        open("index.html", "w", encoding="utf-8").write(src)
    except Exception:
        pass


def main():
    prev_speeds, old = {}, {}
    if os.path.exists("winner.json"):
        try:
            old = json.load(open("winner.json", "r", encoding="utf-8"))
            for item in [old] + old.get("daily_top10", []) + old.get("hot_60m_top10", []) + old.get("categories", []):
                if item.get("id") and item.get("raw_speed"):
                    prev_speeds[item["id"]] = item["raw_speed"]
        except Exception:
            pass

    h60 = dedup_merge(yt_search_window(90, "YouTube (60m)", prev_speeds, 400, 2.0), reddit_vids("hour", prev_speeds))
    yt_24 = yt_search_window(1440, "YouTube Breakout", prev_speeds, 5000, 36) + yt_trend(None, "Trending US", 50, prev_speeds, True, 5000, "US") + yt_trend(None, "Trending CA", 50, prev_speeds, True, 5000, "CA")
    promoted_h60 = [x for x in h60 if int(x["raw_views"].replace(",", "").split()[0]) >= 5000]
    cands = dedup_merge(yt_24 + promoted_h60, reddit_vids("day", prev_speeds))
    if not cands:
        return

    now = datetime.datetime.now(TZ)
    today, tstr = now.strftime("%B %d, %Y"), now.strftime("%I:%M %p %Z")
    hist, seen = [], set()
    keep_keys = ["id", "updated_date", "badge_label", "cat_tag", "sub_tag", "tier", "title", "channel", "subs", "cat_share", "cross_platform", "views", "raw_views", "speed", "accel", "boost", "raw_boost", "likes", "comments", "engagement", "polarization", "duration", "hd", "age", "score", "score_fmt", "source", "thumbnail", "embed_url", "original_url"]

    od = old.get("updated_date", "")
    if od and od != today:
        if "title" in old and is_clean_item(old):
            item = {k: old.get(k, "") for k in keep_keys}
            item["badge_label"] = "🏆 Daily #1"
            hist.append(item)
            seen.add((od, "🏆 Daily #1"))
        for oc in old.get("categories", []):
            lbl = f"{oc.get('category_icon', '🏆')} {oc.get('category_name', 'Category')}"
            if (od, lbl) not in seen and is_clean_item(oc):
                c_item = {k: oc.get(k, "") for k in keep_keys}
                c_item["updated_date"] = od
                c_item["badge_label"] = lbl
                hist.append(c_item)
                seen.add((od, lbl))
    for h in old.get("history", []):
        hd, hlbl = h.get("updated_date", ""), h.get("badge_label", "🏆 Daily #1")
        if hd and hd != today and (hd, hlbl) not in seen and is_clean_item(h):
            h["badge_label"] = hlbl
            hist.append(h)
            seen.add((hd, hlbl))

    h60_top = h60[:10]
    h60_ids = {x["id"] for x in h60_top}
    daily_unique = [x for x in cands if x["id"] not in h60_ids][:10]
    if not daily_unique:
        daily_unique = cands[:10]

    w = dict(daily_unique[0])
    used_ids = h60_ids | {x["id"] for x in daily_unique}
    cats, all_cat_pool = [], []
    for cid, cname, cicon in CATS:
        raw_us = yt_trend(cid, cname, 50, prev_speeds, True, 5000, "US")
        raw_ca = yt_trend(cid, cname, 50, prev_speeds, True, 5000, "CA")
        raw_cv = dedup_merge(raw_us + raw_ca, [])
        all_cat_pool.extend(raw_cv)
        cv = [v for v in raw_cv if v["id"] not in used_ids]
        if cv:
            tc = max(cv, key=lambda x: x["score"])
            used_ids.add(tc["id"])
            tc.update({"category_name": cname, "category_icon": cicon, "cat_tag": cname, "updated_date": f"Top {cname} • {today}"})
            cats.append(tc)

    extra_pool = [x for x in (cands + h60 + all_cat_pool) if x["id"] not in used_ids][:80]
    w.update({"updated_date": today, "last_checked": tstr, "daily_top10": daily_unique, "hot_60m_top10": h60_top, "categories": cats, "discovery_pool": extra_pool, "history": hist})
    json.dump(w, open("winner.json", "w", encoding="utf-8"), indent=2)
    prerender_index(w)

    vault_map = {}
    if os.path.exists("vault.json"):
        try:
            for item in json.load(open("vault.json", "r", encoding="utf-8")):
                if item.get("id") and is_clean_item(item):
                    vault_map[item["id"]] = item
        except Exception:
            pass
    for item in (cands + h60 + cats + all_cat_pool):
        if item.get("id") and is_clean_item(item):
            item["vault_date"] = today
            vault_map[item["id"]] = item
    vault_list = sorted(vault_map.values(), key=lambda x: x.get("score", 0), reverse=True)[:5000]
    json.dump(vault_list, open("vault.json", "w", encoding="utf-8"))

if __name__ == "__main__":
    main()
