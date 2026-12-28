#!/usr/bin/env python3
"""把 YouTube 频道的视频写进 index.html 的「科技情报局」。

最新 3 个直接显示，其余的收进「更多」。
连接 Facebook 之后（python3 facebook_setup.py），主页贴文会写进「最新贴文」。

python3 update.py          更新一次
python3 update.py --serve  打开本地预览，并且每 10 分钟自动检查新视频
"""
import functools
import hashlib
import html
import http.server
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

COUNT = 3            # 直接显示几个视频，其余的收进「更多」
EVERY_MINUTES = 10   # 多久检查一次
PORT = 3000

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "index.html"
ARCHIVE = ROOT / "videos.json"  # 最新 60 个视频的原文，写介绍时用
CONTENT = ROOT / "content.json"  # 每期的原创摘要和产品链接
LOG = ROOT / "update.log"  # 运行记录，出问题时看这里
THUMBS = ROOT / "assets" / "thumbs"
START, END = "<!-- videos:start -->", "<!-- videos:end -->"
POSTS = ROOT / "posts.json"  # 已经收集到的 Facebook 贴文
FB_VIDEOS = ROOT / "fb_videos.json"  # 主页影片清单，用来找每款手机有没有拍过
FB_DATE = ROOT / "fb_videos.date"  # 上一次读主页影片清单的时间
SMALL = ROOT / "assets" / "small"
POST_PICS = ROOT / "assets" / "posts"
FB_KEY = Path.home() / ".config" / "bojio" / "facebook.json"  # 放在网站文件夹外面，不会被发布
FB_API = os.environ.get("BOJIO_FB_API") or "https://graph.facebook.com/v26.0"
RANKING = ROOT / "ranking.json"  # 榜单：手机、官方价、优点和链接
PRICES = ROOT / "prices.json"    # 每天记录的 Shopee 价格
SHOPEE_KEY = FB_KEY.with_name("shopee.json")  # python3 shopee_setup.py
SHOPEE_API = os.environ.get("BOJIO_SHOPEE_API") or "https://open-api.affiliate.shopee.com.my/graphql"
SHOPEE_HOURS = 6     # 每隔几小时查一次 Shopee 价格，记录当天最低的
G_START, G_END = "<!-- gear:start -->", "<!-- gear:end -->"
RECENT = 30          # 最新的几个视频会自动抓产品链接，更旧的不会
COVERS = 150         # 每次最多下载几张影片封面
INLINE = 48          # 「更多」里直接写进网页的视频数，其余的按「再看更多」才读取
OLDER = ROOT / "more-videos.json"
YT_LINKS = ROOT / "yt_links.json"  # 早期从 YouTube 写好的视频，编号对应
PAGE_SIZE = 24       # 「更多」每次显示几个
M_START, M_END = "<!-- more:start -->", "<!-- more:end -->"
P_START, P_END = "<!-- posts:start -->", "<!-- posts:end -->"
MYT = timezone(timedelta(hours=8))


def say(text):
    print(text)
    try:
        lines = LOG.read_text(encoding="utf-8").splitlines() if LOG.exists() else []
        lines.append(f"{datetime.now():%Y-%m-%d} {text}")
        LOG.write_text("\n".join(lines[-200:]) + "\n", encoding="utf-8")
    except OSError:
        pass


def get(url, **headers):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", **headers})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def save(path, data):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def auto_products(video, videos):
    """还没写进 content.json 的新视频：从说明栏抓产品链接。

    很多期都出现的行（Rock Space、店铺清单、联络方式）是固定内容，不要。
    """
    raws = [v["raw"] for v in videos[:RECENT] if v.get("raw")]
    seen = Counter(line for raw in raws for line in {x.strip() for x in raw.splitlines()})
    limit = max(4, len(raws) / 3)
    found, name = [], ""
    for line in map(str.strip, video.get("raw", "").splitlines()):
        if not line or seen[line] >= limit:
            continue
        shop = re.match(r"\W*(Shopee|Lazada)\W*?(https://\S+)$", line, re.I)
        if shop and name and not re.search(r"rock ?space", name, re.I):
            found.append({"name": name, "url": shop[2], "store": shop[1].title()})
        elif not shop and "http" not in line and re.match(r"[^\w#＃@•（(\s]", line) and line[0] not in "🛒🛍🔥📌✨":
            name = re.sub(r"^\W+|[^\w)）+]+$", "", line.replace("*", ""))[:60]
    return found


def short(text, size):
    return text if len(text) <= size else text[:size].rstrip(" ，、,.。") + "…"


def plain_post(raw):
    """还没写进 content.json 的新贴文：先用原文，去掉网址和 hashtag。"""
    lines = [re.sub(r"https?://\S+|[#＃]\S+", "", x).strip() for x in raw.splitlines()]
    lines = [x for x in lines if re.search(r"\w", x)]
    if not lines:
        return "", ""
    rest = " ".join(lines[1:])
    if len(lines[0]) > 40:
        rest = short(lines[0], 110)
    return short(lines[0], 40), short(rest, 110)


def read_posts():
    """读 Facebook 主页贴文。影片和 Reels 不要，因为影片区已经有了。"""
    key = json.loads(FB_KEY.read_text(encoding="utf-8"))
    query = urllib.parse.urlencode({
        "fields": "id,message,created_time,permalink_url,full_picture,attachments{media_type}",
        "limit": 50, "access_token": key["token"]})
    try:
        data = json.loads(get(f"{FB_API}/{key['page_id']}/published_posts?{query}"))
    except urllib.error.HTTPError as err:
        try:
            reason = json.loads(err.read())["error"]["message"]
        except (ValueError, KeyError, TypeError):
            reason = f"HTTP {err.code}"
        raise OSError(reason.replace(key["token"], "***")) from None
    posts = []
    for p in data.get("data", []):
        kinds = {a.get("media_type", "") for a in p.get("attachments", {}).get("data", [])}
        link = p.get("permalink_url", "")
        if (any("video" in k for k in kinds) or re.search(r"/(reel|videos)/", link)
                or not link.startswith("https://www.facebook.com/") or not plain_post(p.get("message", ""))[0]):
            continue
        pic = p.get("full_picture", "")
        posts.append({
            "id": p["id"], "link": link, "raw": p["message"],
            "date": datetime.strptime(p["created_time"], "%Y-%m-%dT%H:%M:%S%z").astimezone(MYT).isoformat(),
            "pic": post_picture(p["id"], pic) if pic.startswith(("https://", "file://")) else "",
        })
    return posts


def read_fb_videos(now):
    """返回（主页影片清单, 是否成功）。每次读最新 50 个，每天重读一次完整清单。"""
    old = load(FB_VIDEOS, [])
    if not FB_KEY.exists():
        return old, True
    full = not old or "time" not in old[0] or time.time() - float(load(FB_DATE, 0)) > 86400
    key = json.loads(FB_KEY.read_text(encoding="utf-8"))
    found, after = [], ""
    try:
        while True:
            query = urllib.parse.urlencode({"fields": "id,title,description,created_time,permalink_url,published",
                                            "limit": 100 if full else 50, "access_token": key["token"],
                                            **({"after": after} if after else {})})
            try:
                data = json.loads(get(f"{FB_API}/{key['page_id']}/videos?{query}"))
            except urllib.error.HTTPError as err:
                try:
                    reason = json.loads(err.read())["error"]["message"]
                except (ValueError, KeyError, TypeError):
                    reason = f"HTTP {err.code}"
                raise OSError(reason.replace(key["token"], "***")) from None
            for v in data.get("data", []):
                link = v.get("permalink_url", "")
                if v.get("published") is False or not link:
                    continue
                found.append({"id": v["id"], "date": v["created_time"][:10], "time": v["created_time"],
                              "link": link if link.startswith("https://www.facebook.com/") else "https://www.facebook.com" + link,
                              "text": (v.get("title", "") + "\n" + v.get("description", "")).strip()})
            after = data.get("paging", {}).get("cursors", {}).get("after", "")
            if not full or not after or "next" not in data.get("paging", {}):
                break
    except (OSError, ValueError, KeyError) as err:
        say(f"[{now}] 读不到 Facebook 影片。原因：{type(err).__name__}: {err}")
        return old, False
    if not found:
        return old, True
    if full:
        save(FB_DATE, str(int(time.time())).encode())
        say(f"[{now}] Facebook 影片清单共 {len(found)} 个")
    else:
        oldest = min(v["time"] for v in found)
        found += [v for v in old if v["time"] < oldest]
    save_records(FB_VIDEOS, found)
    return found, True


def post_picture(pid, url):
    """Facebook 的图片网址会过期，所以要存下来。"""
    name = re.sub(r"\W", "", pid) + ".jpg"
    if not (POST_PICS / name).exists():
        try:
            data = get(url)
        except OSError:
            return ""
        POST_PICS.mkdir(parents=True, exist_ok=True)
        save(POST_PICS / name, data)
    return f"assets/posts/{name}"


def load(path, empty):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


PHONE = re.compile(r"(?:https?://)?wa\.me/\+?\d+\S*|(?<![\w/=.\-])\+?(?:6?01\d)[- ]?\d{3,4}[- ]?\d{4}(?![\w-])")


def save_records(path, items):
    """存档会公开在 GitHub，所以先去掉原文里的电话号码。"""
    items = [{k: PHONE.sub("", v) if k in ("raw", "text") else v for k, v in x.items()} for x in items]
    save(path, json.dumps(items, ensure_ascii=False, indent=1).encode("utf-8"))


def merge(fresh, archive, full=False):
    """来源只给最近的内容，更旧的从记录里补回来。"""
    old = load(archive, [])
    if not fresh:
        return old
    if full:
        old = []
    oldest = min(v["date"] for v in fresh)
    # 比更新源最旧的还新、却不在更新源里：已经被删除或设为私人，不再显示
    videos = fresh + [v for v in old if v["date"] < oldest]
    return sorted(videos, key=lambda v: v["date"], reverse=True)


def build_videos(fb):
    """视频区的清单：主页全部有标题的影片。早期写好的 16 个沿用原来的编号。"""
    old = load(YT_LINKS, {})
    videos = []
    for v in fb:
        if v["id"] in old:
            videos.append({**old[v["id"]], "link": v["link"]})
            continue
        lines = [re.sub(r"https?://\S+|[#＃]\S+", "", x).strip() for x in v["text"].splitlines()]
        title = next((x for x in lines if re.search(r"\w", x)), "")
        if title:
            when = datetime.strptime(v.get("time") or v["date"] + "T04:00:00+0000", "%Y-%m-%dT%H:%M:%S%z").astimezone(MYT)
            videos.append({"id": v["id"], "link": v["link"], "title": short(title, 70), "raw": v["text"], "date": when.isoformat()})
    return sorted(videos, key=lambda v: v["date"], reverse=True)


def small(path, width):
    """网页用的小图（WebP），第一次用到时才制作，原图留着。"""
    source = ROOT / path
    target = SMALL / f"{source.stem}.webp" if width == 420 else SMALL / f"{source.stem}-{width}.webp"
    if not target.exists():
        try:
            from PIL import Image
            image = Image.open(source).convert("RGB")
        except (ImportError, OSError):
            return path
        if image.width > width:
            image = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
        out = io.BytesIO()
        image.save(out, "WEBP", quality=68, method=6)
        SMALL.mkdir(parents=True, exist_ok=True)
        save(target, out.getvalue())
    return target.relative_to(ROOT).as_posix()


def cover_file(vid):
    """封面文件。-v 结尾的是直式影片。"""
    for name in (f"{vid}.jpg", f"{vid}-v.jpg"):
        if (THUMBS / name).exists():
            return f"assets/thumbs/{name}"
    return ""


def fetch_covers(videos, now):
    """下载还没有的封面，缩小后存起来（Facebook 的图片网址会过期）。每次最多 COVERS 张，由新到旧。"""
    todo = [v for v in videos if not cover_file(v["id"])][:COVERS]
    if not todo or not FB_KEY.exists():
        return
    from PIL import Image
    token = json.loads(FB_KEY.read_text(encoding="utf-8"))["token"]
    THUMBS.mkdir(parents=True, exist_ok=True)
    done, failed = 0, {}
    for v in todo:
        try:
            query = urllib.parse.urlencode({"fields": "thumbnails{uri,is_preferred},picture", "access_token": token})
            data = json.loads(get(f"{FB_API}/{v['id']}?{query}"))
            pics = data.get("thumbnails", {}).get("data", [])
            uri = next((p["uri"] for p in pics if p.get("is_preferred")), pics[0]["uri"] if pics else data["picture"])
            image = Image.open(io.BytesIO(get(uri))).convert("RGB")
        except (OSError, ValueError, KeyError) as err:
            reason = f"{type(err).__name__} {getattr(err, 'code', '')}".strip()
            failed[reason] = failed.get(reason, 0) + 1
            continue
        tall = image.height > image.width
        image.thumbnail((640, 640))
        out = io.BytesIO()
        image.save(out, "JPEG", quality=80, optimize=True, progressive=True)
        save(THUMBS / f"{v['id']}{'-v' if tall else ''}.jpg", out.getvalue())
        done += 1
    say(f"[{now}] 新存了 {done} 张影片封面" + (f"，存不到：{failed}" if failed else ""))


def cover(pic):
    """直式封面完整显示，两边用同一张图模糊后补满。"""
    e = html.escape
    big = small(pic, 640)
    pic, tall = small(pic, 420), pic.endswith("-v.jpg")
    if not tall:
        if big != pic:
            return (f'<img src="{e(pic)}" srcset="{e(pic)} 420w, {e(big)} 640w" sizes="(width < 48rem) 8.5rem, 23rem" alt="" '
                    f'loading="lazy" decoding="async" class="absolute inset-0 h-full w-full object-cover">')
        return f'<img src="{e(pic)}" alt="" loading="lazy" decoding="async" class="absolute inset-0 h-full w-full object-cover">'
    return (f'<img src="{e(pic)}" alt="" loading="lazy" decoding="async" class="absolute inset-0 h-full w-full scale-125 object-cover opacity-50 blur-lg">'
            f'<img src="{e(pic)}" alt="" loading="lazy" decoding="async" class="absolute inset-0 h-full w-full object-contain">')


def product_list(products):
    """同一个产品有几家店时，合成一行。"""
    e = html.escape
    groups = {}
    for p in products:
        if p["url"].startswith("https://"):
            groups.setdefault(p["name"], []).append(p)
    rows = []
    for name, links in groups.items():
        look = "flex min-h-12 items-center justify-between gap-3 bg-volt font-bold text-night"
        out = 'target="_blank" rel="noopener sponsored"'
        if len(links) == 1:
            p = links[0]
            rows.append(f'''
                  <li><a href="{e(p["url"])}" {out} class="relative z-1 {look} px-4 py-2 hover:bg-snow"><span class="wrap-anywhere">{e(name)}</span><span class="shrink-0 underline underline-offset-4">{e(p["store"])}</span></a></li>''')
        else:
            shops = "".join(f'<a href="{e(p["url"])}" {out} class="flex min-h-12 items-center px-2 underline underline-offset-4 hover:bg-snow">{e(p["store"])}</a>' for p in links)
            rows.append(f'''
                  <li class="relative z-1 {look} flex-wrap gap-y-0 pl-4 pr-2"><span class="wrap-anywhere py-2.5">{e(name)}</span><span class="ml-auto flex">{shops}</span></li>''')
    if not rows:
        return ""
    rest = f'''
                <details class="group/p relative z-1 mt-2">
                  <summary class="flex min-h-11 cursor-pointer list-none items-center font-bold text-volt underline decoration-2 underline-offset-4 hover:text-snow [&::-webkit-details-marker]:hidden"><span class="group-open/p:hidden">还有 {len(rows) - 4} 个产品</span><span class="hidden group-open/p:inline">收起产品</span></summary>
                  <ul class="mt-2 grid gap-2">{"".join(rows[4:])}
                  </ul>
                </details>''' if len(rows) > 5 else ""
    shown = rows[:4] if rest else rows
    return f'''
              <div class="c-shop mt-auto border-t border-line pt-4">
                <h4 class="font-bold">相关产品</h4>
                <ul class="mt-2 grid gap-2">{"".join(shown)}
                </ul>{rest}
              </div>'''


def card(v, videos, content, with_year=False):
    e = html.escape
    d = datetime.fromisoformat(v["date"])
    date = f"{d.year}年{d.month}月{d.day}日" if with_year else f"{d.month}月{d.day}日"
    info = content.get(v["id"], {})
    recent = v in videos[:RECENT]
    products = info["products"] if "products" in info else auto_products(v, videos) if recent else []
    pic = cover_file(v["id"])
    text = f'\n              <p class="c-text leading-relaxed">{e(info["summary"])}</p>' if info.get("summary") else ""
    shop = product_list([x for x in products if x["url"] in urls(v.get("raw", ""))])
    push = "" if shop else "mt-auto "
    return f'''
          <article class="c-card relative flex flex-col border-2 border-line bg-panel">
            <div class="c-pic c-day{" c-tall" if pic.endswith("-v.jpg") else ""} relative aspect-video overflow-hidden bg-raised">
              {cover(pic)}
              <span class="absolute left-3 top-3 rounded bg-night px-2 py-0.5 text-sm font-bold text-snow">{date}</span>
            </div>
            <div class="c-body flex grow flex-col gap-3 p-5">
              <h3 class="wrap-anywhere text-xl font-bold leading-snug">{e(v["title"])}</h3>{text}{shop}
              <a href="{e(v["link"])}" target="_blank" rel="noopener" class="after:absolute after:inset-0 {push}inline-flex min-h-11 items-center self-start font-bold text-volt underline decoration-2 underline-offset-4 hover:text-snow">看完整快讯</a>
            </div>
          </article>'''


def post_card(p, content, with_year=False):
    e = html.escape
    d = datetime.fromisoformat(p["date"])
    date = f"{d.year}年{d.month}月{d.day}日" if with_year else f"{d.month}月{d.day}日"
    title, text = plain_post(p["raw"])
    info = content.get(p["id"], {})
    title, text = info.get("title", title), info.get("summary", text)
    badge = "rounded bg-night px-2 py-0.5 text-sm font-bold text-snow"
    pic = f'''
            <div class="c-pic relative aspect-square bg-raised">
              <img src="{e(small(p["pic"], 420))}" srcset="{e(small(p["pic"], 420))} 420w, {e(small(p["pic"], 720))} 720w" sizes="(width < 48rem) 8.5rem, 23rem" alt="" loading="lazy" decoding="async" class="absolute inset-0 h-full w-full object-cover">
            </div>''' if p["pic"] else ""
    day = f'\n              <p><span class="{badge}">{date}</span></p>'
    shop = product_list([x for x in info.get("products", []) if x["url"] in urls(p["raw"])])
    push = "" if shop else "mt-auto "
    body = f'\n              <p class="c-text wrap-anywhere leading-relaxed">{e(text)}</p>' if text else ""
    return f'''
          <article class="c-card relative flex flex-col border-2 border-line bg-panel">{pic}
            <div class="c-body flex grow flex-col gap-3 p-5">{day}
              <h3 class="wrap-anywhere text-xl font-bold leading-snug">{e(title)}</h3>{body}{shop}
              <a href="{e(p["link"])}" target="_blank" rel="noopener" class="after:absolute after:inset-0 {push}inline-flex min-h-11 items-center self-start font-bold text-volt underline decoration-2 underline-offset-4 hover:text-snow">看完整贴文</a>
            </div>
          </article>'''


def post_section(posts, content):
    """没有贴文时整个区域不显示。"""
    if not posts:
        return ""
    top = "".join(post_card(p, content) for p in posts[:COUNT])
    rest = more([post_card(p, content, with_year=True) for p in posts[COUNT:]])
    return f'''
    <section id="posts" aria-labelledby="posts-title" class="bg-night py-16 sm:py-24">
      <div class="wrap">
        <h2 id="posts-title" class="h-section">最新贴文</h2>
        <p class="mt-3 text-lg">杰哥在 Facebook 分享的消息。</p>
        <div class="mt-10 grid gap-6 md:grid-cols-3">{top}{rest}
        </div>
      </div>
    </section>'''


def shopee_offers(keyword, key):
    """Shopee 联盟的正式接口。价格没有扣优惠券。"""
    query = ("query($k:String,$n:Int){productOfferV2(keyword:$k,sortType:1,limit:$n)"
             "{nodes{productName shopName shopType priceMin offerLink}}}")
    body = json.dumps({"query": query, "variables": {"k": keyword, "n": 50}})
    stamp = str(int(time.time()))
    sign = hashlib.sha256((key["app_id"] + stamp + body + key["secret"]).encode()).hexdigest()
    req = urllib.request.Request(SHOPEE_API, data=body.encode(), headers={
        "Content-Type": "application/json",
        "Authorization": f"SHA256 Credential={key['app_id']}, Timestamp={stamp}, Signature={sign}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
    if data.get("errors"):
        raise OSError(str(data["errors"][0].get("message", "Shopee 拒绝了"))[:200])
    return data["data"]["productOfferV2"]["nodes"]


NOT_PHONE = re.compile(r"case|casing|cover|glass|protector|film|charger|cable|strap|holder|battery for|lcd|sparepart|"
                       r"used|second ?hand|pre-?owned|refurb|demo|dummy|膜|壳|二手|配件", re.I)


def best_offer(phone, offers):
    """只挑官方店和优选店里的同款全新手机，价格离官方价太远的不要。"""
    longer = [w for w in ("pro", "max", "ultra", "plus", "lite", "16s") if w not in phone["name"].lower()]
    good = []
    for o in offers:
        name = o.get("productName", "").lower()
        price = float(o.get("priceMin") or 0)
        base = phone.get("official")
        if (not all(m in name for m in phone["must"]) or NOT_PHONE.search(name)
                or any(re.search(rf"\b{w}\b", name) for w in longer)
                or not set(o.get("shopType") or []) & {1, 2, 4}
                or not str(o.get("offerLink", "")).startswith("https://")
                or (not base * 0.6 <= price <= base * 1.2 if base else price < 300)):
            continue
        good.append((price, o))
    return min(good, key=lambda x: x[0]) if good else None


def update_prices(ranking, now):
    prices = load(PRICES, {})
    if not SHOPEE_KEY.exists():
        return prices
    last = prices.get("_checked", 0)
    if time.time() - last < SHOPEE_HOURS * 3600 and SHOPEE_KEY.stat().st_mtime < last:
        return prices
    key = json.loads(SHOPEE_KEY.read_text(encoding="utf-8"))
    today = datetime.now(MYT).date().isoformat()
    found = 0
    for phone in (p for t in ranking["tiers"] for p in t["phones"]):
        try:
            hit = best_offer(phone, shopee_offers(phone["search"], key))
        except (OSError, ValueError, KeyError, TypeError) as err:
            say(f"[{now}] 读不到 Shopee 价格，先用上次的。原因：{type(err).__name__}: {err}")
            break
        if hit:
            found += 1
            days = prices.setdefault(phone["id"], {})
            if today not in days or hit[0] < days[today]["price"]:
                days[today] = {"price": hit[0], "link": hit[1]["offerLink"], "shop": hit[1].get("shopName", "")}
            for old in sorted(days)[:-30]:
                del days[old]
        time.sleep(1)
    else:
        say(f"[{now}] 已查 Shopee 价格，找到 {found} 款")
    prices["_checked"] = time.time()
    save(PRICES, json.dumps(prices, ensure_ascii=False, indent=1).encode("utf-8"))
    return prices


def money(value):
    return f"RM{value:,.2f}".removesuffix(".00")


def lows(days, today):
    """返回（最近一天的记录, 近 3 天最低, 近 7 天最低, 记录了几天）。"""
    recent = {d: v for d, v in days.items() if 0 <= (today - datetime.fromisoformat(d).date()).days < 7}
    if not recent:
        return None
    three = [v["price"] for d, v in recent.items() if (today - datetime.fromisoformat(d).date()).days < 3]
    return max(recent), min(three, default=None), min(v["price"] for v in recent.values()), len(recent)


def urls(text):
    return [u.rstrip(".,;!*'") for u in re.findall(r"https?://[!-;=?-~]+", text.replace(")", " ").replace('"', " "))]


def exact_name(p):
    """品牌和完整型号都要对上，免得配到别的手机。"""
    words = re.findall(r"[a-z]+|\d+", re.sub(r"\s*5g$", "", p["name"].lower()))
    return re.compile(r"(?<![a-z0-9])" + r"\s*".join(words)
                      + r"(?![a-z0-9+])(?!\s*(?:pro|max|ultra|plus|lite|fe|gt|mini|edge)(?![a-z]))", re.I)


BRANDS = re.compile(r"tecno|honor|infinix|redmi|xiaomi|poco|oppo|vivo|iqoo|nubia|redmagic|samsung|galaxy|iphone|"
                    r"huawei|realme|oneplus|motorola|nothing|ugreen|rock ?space", re.I)


def own_link(p, texts):
    """只用杰哥自己放过的购买链接。没放过就返回空字串，以后放了会自动补上。"""
    if p.get("link") and any(p["link"] in urls(t) for t in texts):
        return p["link"]
    name = exact_name(p)
    for t in texts:
        for m in name.finditer(t):
            after = t[m.end():m.end() + 300]
            url = re.search(r"https?://\S+", after)
            if not url:
                continue
            between = re.sub(r"#\S+", "", after[:url.start()])
            link = urls(t[m.end() + url.start():])[0]
            if ("shopee.com.my" in link and not BRANDS.search(between) and not NOT_PHONE.search(between)):
                return link
    return ""


def find_video(p, videos, fb):
    """只用杰哥自己频道和主页清单里有的影片。没指定就按标题找同款。"""
    if p.get("video") in {v["link"] for v in [*videos, *fb]}:
        return p["video"]
    exact = exact_name(p)
    for title, link in ([(v["title"], v["link"]) for v in videos]
                        + [(v["text"].split("\n")[0], v["link"]) for v in fb]):
        if exact.search(title.lower()):
            return link
    return ""


def phone_card(p, days, today, video, link):
    e = html.escape
    rows = []
    seen = lows(days, today)
    if seen:
        day, low3, low7, count = seen
        d = datetime.fromisoformat(day)
        rows.append((f"Shopee 最低（{d.month}月{d.day}日）", money(days[day]["price"])))
        if count >= 3 and low3:
            rows.append(("近 3 天最低", money(low3)))
        if count >= 7:
            rows.append(("近 7 天最低", money(low7)))
    voucher = p.get("voucher")  # {"price": 2999, "date": "2026-12-28"}，手动填，超过 3 天自动隐藏
    if voucher and 0 <= (today - datetime.fromisoformat(voucher["date"]).date()).days < 3:
        d = datetime.fromisoformat(voucher["date"])
        rows.append((f"扣券后（{d.month}月{d.day}日）", money(voucher["price"])))
    table = "".join(f'''
                <div class="flex items-baseline justify-between gap-3"><dt>{e(a)}</dt><dd class="font-bold text-volt">{e(b)}</dd></div>''' for a, b in rows)
    table = f'''
              <dl class="grid gap-1.5 border-b border-line pb-4">{table}
              </dl>''' if rows else ""
    chips = "".join(f'<li class="rounded-full px-3 py-1 text-sm font-bold ring-1 ring-inset ring-line">{e(t)}</li>' for t in p["tags"])
    pitch = f'\n              <p class="text-lg leading-relaxed"><strong class="text-volt">主打：</strong>{e(p["pitch"])}</p>' if p.get("pitch") else ""
    pros = "".join(f"\n                <li>{e(x)}</li>" for x in p["pros"])
    note = f'\n              <p class="leading-relaxed"><strong class="text-volt">要注意：</strong>{e(p["note"])}</p>' if p.get("note") else ""
    film = f'\n                <a href="{e(video)}" target="_blank" rel="noopener" class="flex min-h-12 items-center justify-center border-2 border-snow px-4 font-bold hover:border-volt hover:bg-volt hover:text-night">看杰哥的影片</a>' if video else ""
    buy = f'\n                <a href="{e(link)}" target="_blank" rel="noopener sponsored" class="flex min-h-12 items-center justify-center bg-volt px-4 font-bold text-night hover:bg-snow">去 Shopee 看价格</a>' if link else ""
    links = f'''
              <div class="p-links mt-auto grid gap-2.5">{buy}{film}
              </div>''' if buy or film else ""
    price = f'''
              <p class="whitespace-nowrap"><span class="block text-sm font-bold">官方价</span><span class="font-display text-4xl leading-none">{money(p["official"])}</span></p>''' if p.get("official") else ""
    pic = ""
    if (ROOT / "assets" / "phones" / f"{p['id']}.webp").exists():  # 没有图片的手机就不放图片区
        pic = f'''
            <img src="assets/phones/{e(p["id"])}.webp" alt="{e(p["name"])} 外观" width="720" height="340" loading="lazy" class="h-auto w-full bg-raised">'''
    return f'''
          <article data-tags="{e(" ".join(p["tags"]))}" class="p-card flex flex-col bg-panel">{pic}
            <div class="p-head flex flex-wrap items-end justify-between gap-x-3 gap-y-2 border-b-4 border-night bg-volt px-5 py-3 text-night">
              <div>
                <h4 class="text-lg font-bold">{e(p["name"])}</h4>
                <p>{e(p["spec"])}</p>
              </div>{price}
            </div>
            <div class="p-body flex grow flex-col gap-4 p-5">
              <ul class="p-tags flex flex-wrap gap-2" aria-label="适合">{chips}</ul>{pitch}{table}
              <ul class="p-pros list-disc space-y-1.5 pl-5 leading-relaxed marker:text-volt">{pros}
              </ul>{note}{links}
            </div>
          </article>'''


FILTER_JS = """
      <script>
        // 手机上每档先显示 2 台，按按钮再看其他；切换时卡片顺着移动
        for (const t of document.querySelectorAll("#gear [data-tier]")) t.dataset.fold = "on";
        for (const m of document.querySelectorAll("#gear [data-more]")) m.hidden = false;
        document.getElementById("gear").addEventListener("click", (e) => {
          const gear = e.currentTarget, m = e.target.closest("[data-more]"), b = e.target.closest("[data-filter]");
          if (!m && !b) return;
          const cards = [...gear.querySelectorAll("article")];
          const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
          // 新出现的卡片一张张浮出来
          const float = (list) => {
            if (still) return;
            list.forEach((c, i) => c.animate([{ opacity: 0, translate: "0 2rem" }, { opacity: 1, translate: "0 0" }],
              { duration: 450, delay: i * 90, easing: "cubic-bezier(0.2, 0.8, 0.2, 1)", fill: "backwards" }));
          };
          if (m) {
            const t = m.previousElementSibling, open = t.dataset.fold === "on", rest = [...t.querySelectorAll("article")].slice(2);
            m.setAttribute("aria-expanded", open);
            m.textContent = open ? "收起" : m.dataset.more;
            if (open) {
              for (const c of rest) c.classList.remove("pre");
              t.dataset.fold = "off";
              float(rest);
              return;
            }
            const close = () => { t.dataset.fold = "on"; t.previousElementSibling.scrollIntoView({ behavior: "instant", block: "start" }); };
            if (still) return close();
            const out = rest.map((c) => c.animate({ opacity: 0, translate: "0 1rem" }, { duration: 180, fill: "forwards" }));
            Promise.all(out.map((a) => a.finished)).then(() => { close(); out.forEach((a) => a.cancel()); });
            return;
          }
          const before = new Set(cards.filter((c) => c.offsetParent));
          const change = () => {
            for (const c of cards) c.classList.remove("pre");
            const want = b.dataset.filter;
            for (const x of gear.querySelectorAll("[data-more]")) {
              x.hidden = Boolean(want);
              x.setAttribute("aria-expanded", false);
              x.textContent = x.dataset.more;
              x.previousElementSibling.dataset.fold = want ? "off" : "on";
            }
            for (const x of gear.querySelectorAll("[data-filter]")) x.setAttribute("aria-pressed", x === b);
            for (const t of gear.querySelectorAll("[data-tier]")) {
              let shown = 0;
              for (const c of t.querySelectorAll("article")) {
                c.hidden = Boolean(want) && !c.dataset.tags.split(" ").includes(want);
                shown += !c.hidden;
              }
              t.querySelector("[data-empty]").hidden = shown > 0;
            }
          };
          if (!document.startViewTransition || still) {
            change();
            return float(cards.filter((c) => c.offsetParent && !before.has(c)));
          }
          cards.forEach((c, i) => { c.style.viewTransitionName = "phone-" + i; });
          document.startViewTransition(change).finished.finally(() => cards.forEach((c) => { c.style.viewTransitionName = ""; }));
        });
      </script>"""


def gear_section(ranking, prices, videos, fb, posts):
    texts = [v["raw"] for v in videos if v.get("raw")] + [x["raw"] for x in posts] + [v["text"] for v in fb]
    today = datetime.now(MYT).date()
    d = datetime.fromisoformat(ranking["updated"])
    e = html.escape
    look = ("min-h-11 cursor-pointer rounded-full px-5 font-bold ring-1 ring-inset ring-line hover:bg-volt "
            "hover:text-night aria-pressed:bg-volt aria-pressed:text-night")
    buttons = "".join(f'''
          <button type="button" data-filter="{e(x)}" aria-pressed="{"false" if x else "true"}" class="{look}">{e(x) or "全部"}</button>'''
                      for x in ["", *ranking["tags"]])
    tiers = ""
    for t in ranking["tiers"]:
        cards = "".join(phone_card(p, prices.get(p["id"], {}), today, find_video(p, videos, fb), own_link(p, texts))
                        for p in t["phones"])
        tiers += f'''
        <h3 class="mt-12 scroll-mt-20 font-display text-4xl">{e(t["name"])} <span class="font-sans text-lg font-normal">{e(t["range"])}</span></h3>
        <div data-tier class="mt-5 grid gap-6 md:grid-cols-2 lg:grid-cols-3">{cards}
          <p data-empty hidden class="text-lg">这个价位没有特别适合这一类的手机，可以往上看一档。</p>
        </div>'''
        if len(t["phones"]) > 2:
            label = f"再看 {len(t['phones']) - 2} 台{e(t['name'])}手机"
            tiers += f'''
        <button type="button" data-more="{label}" hidden aria-expanded="false" class="mt-5 min-h-12 w-full cursor-pointer border-2 border-snow px-4 font-bold hover:border-volt hover:bg-volt hover:text-night md:hidden">{label}</button>'''
    extra = ("Shopee 价没有扣优惠券，每人能领的券不同，以结账页面为准。" if any(k != "_checked" for k in prices)
             else "Shopee 价格每天会变，以结账页面为准。")
    return f'''
    <section id="gear" aria-labelledby="gear-title" class="bg-night py-16 sm:py-24">
      <div class="wrap">
        <h2 id="gear-title" class="h-section">手机推荐</h2>
        <p class="mt-3 text-lg">按价格分四档，不分排名。有「看杰哥的影片」按钮的，就是杰哥拍过的。</p>
        <div role="group" aria-label="按用途筛选" class="p-filter mt-6 flex flex-wrap gap-2.5">{buttons}
        </div>{tiers}
        <p class="mt-8 text-sm leading-relaxed">官方价查于 {d.year}年{d.month}月{d.day}日，之后可能有变。{extra}</p>
      </div>{FILTER_JS}
    </section>'''


def update_posts(now):
    """返回（贴文, 是否成功）。还没连接 Facebook 时直接跳过。"""
    if not FB_KEY.exists():
        return load(POSTS, []), True
    try:
        posts = merge(read_posts(), POSTS)
    except (OSError, ValueError, KeyError) as err:
        say(f"[{now}] 读不到 Facebook 贴文，先用上次的资料。原因：{type(err).__name__}: {err}")
        return load(POSTS, []), False
    save_records(POSTS, posts)
    return posts, True


MORE_JS = """
const frame = () => new Promise((r) => { requestAnimationFrame(r); setTimeout(r, 60); });
const box = b.previousElementSibling, hidden = [...box.querySelectorAll(':scope > [hidden]')];
b.disabled = true;
try {
  if (hidden.length) {
    // 每次画面只加 3 张，手机才不会卡
    for (const [i, x] of hidden.slice(0, %d).entries()) { x.hidden = false; if (i %% 3 === 2) await frame(); }
    if (hidden.length <= %d && !b.dataset.src) b.remove();
  } else {
    b.items ??= await (await fetch(b.dataset.src)).json();
    for (const [i, [title, date, link, pic, text]] of b.items.splice(0, %d).entries()) {
      const c = b.nextElementSibling.content.cloneNode(true), img = c.querySelectorAll("img");
      c.querySelector("h3").textContent = title;
      c.querySelector("span").textContent = date;
      c.querySelector("a").href = link;
      c.querySelector("p").textContent = text;
      img[0].src = pic;
      if (pic.endsWith("-v.webp")) { img[0].classList.add("scale-125", "opacity-50", "blur-lg"); img[1].src = pic; img[0].parentNode.classList.add("c-tall"); }
      else img[1].remove();
      box.append(c);
      if (i %% 3 === 2) await frame();
    }
    for (const x of b.items.slice(0, 24)) new Image().src = x[3];  // 先下载下一批的照片
    if (!b.items.length) b.remove();
  }
} catch { b.textContent = "读取失败，再按一次"; }
b.disabled = false;
"""


def more(cards, older=""):
    """older 是（文件名, 数量）：放不进网页的旧视频，按「再看更多」才读取。"""
    if not cards:
        return ""
    total = len(cards) + (older[1] if older else 0)
    cards = [c if n < PAGE_SIZE else c.replace("<article ", "<article hidden ", 1) for n, c in enumerate(cards)]
    look = "mx-auto flex min-h-12 w-full max-w-xs cursor-pointer items-center justify-center border-2 border-snow px-6 text-lg font-bold hover:border-volt hover:bg-volt hover:text-night"
    button = ""
    if total > PAGE_SIZE:
        source = f' data-src="{older[0]}"' if older else ""
        button = f'''
            <button type="button"{source} data-again class="mt-6 {look}">再看更多</button>'''
    if older:
        button += '''
            <template><article class="c-card relative flex flex-col border-2 border-line bg-panel">
              <div class="c-pic c-day relative aspect-video overflow-hidden bg-raised">
                <img src="data:," alt="" loading="lazy" decoding="async" class="absolute inset-0 h-full w-full object-cover"><img src="data:," alt="" loading="lazy" decoding="async" class="absolute inset-0 h-full w-full object-contain">
                <span class="absolute left-3 top-3 rounded bg-night px-2 py-0.5 text-sm font-bold text-snow"></span>
              </div>
              <div class="c-body flex grow flex-col gap-3 p-5">
                <h3 class="wrap-anywhere text-xl font-bold leading-snug">标题</h3>
                <p class="c-text leading-relaxed empty:hidden"></p>
                <a href="#news" target="_blank" rel="noopener" class="after:absolute after:inset-0 mt-auto inline-flex min-h-11 items-center self-start font-bold text-volt underline decoration-2 underline-offset-4 hover:text-snow">看完整快讯</a>
              </div>
            </article></template>'''
    return f'''
          <details class="group md:col-span-3">
            <summary class="{look} list-none [&::-webkit-details-marker]:hidden"><span class="group-open:hidden">更多（{total}）</span><span class="hidden group-open:inline">收起</span></summary>
            <div class="mt-6 grid gap-6 sm:grid-cols-2 md:grid-cols-3">{"".join(cards)}
            </div>{button}
          </details>'''


def update():
    """返回 True 表示成功。失败时网页保持原样。"""
    now = datetime.now().strftime("%H:%M")
    try:
        content = load(CONTENT, {})
        fb, ok = read_fb_videos(now)
        videos = build_videos(fb)
        if not videos:
            raise ValueError("还没有任何视频资料")
        fetch_covers(videos, now)
        shown = [v for v in videos if cover_file(v["id"])]  # 封面还没存好的先不放
        older = [[v["title"], "{0.year}年{0.month}月{0.day}日".format(datetime.fromisoformat(v["date"])), v["link"],
                  small(cover_file(v["id"]), 420), content.get(v["id"], {}).get("summary", "")] for v in shown[COUNT + INLINE:]]
        cards = ("".join(card(v, videos, content) for v in shown[:COUNT])
                 + more([card(v, videos, content, with_year=True) for v in shown[COUNT:COUNT + INLINE]],
                        (OLDER.name, len(older)) if older else ""))
        page = PAGE.read_text(encoding="utf-8")
        if page.count(START) != 1 or page.count(END) != 1:
            raise ValueError("index.html 里找不到 videos:start / videos:end 标记")
        head, rest = page.split(START)
        new = head + START + cards + "\n          " + END + rest.split(END)[1]
        if P_START not in new:
            spot = "    <!-- 3. 实测榜单"
            if new.count(spot) != 1:
                raise ValueError("index.html 里找不到放贴文区的位置")
            new = new.replace(spot, f"    {P_START}\n    {P_END}\n\n{spot}")
        posts, posts_ok = update_posts(now)
        head, rest = new.split(P_START)
        new = head + P_START + post_section(posts, content) + "\n    " + P_END + rest.split(P_END)[1]
        ok = ok and posts_ok
        ranking = load(RANKING, None)
        if ranking:
            if G_START not in new:  # 第一次：换掉旧的示例榜单
                new, n = re.subn(r'( *)<section id="gear".*?</section>', rf"\1{G_START}\n\1{G_END}", new, count=1, flags=re.S)
                if n != 1:
                    raise ValueError("index.html 里找不到榜单区")
            head, rest = new.split(G_START)
            new = head + G_START + gear_section(ranking, update_prices(ranking, now), videos, fb, posts) + "\n    " + G_END + rest.split(G_END)[1]
        save_records(ARCHIVE, videos[:60])
        save(OLDER, json.dumps(older, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        new = new.replace('href="#gear">榜单</a>', 'href="#gear">推荐</a>')
        script = f"{M_START}<script>document.addEventListener('click', async (e) => {{ const b = e.target.closest('[data-again]'); if (!b) return;{MORE_JS % (PAGE_SIZE, PAGE_SIZE, PAGE_SIZE)}}});</script>{M_END}"
        if M_START in new:
            new = new.split(M_START)[0] + script + new.split(M_END)[1]
        else:
            new = new.replace("</body>", script + "\n</body>")
        # 样式改了就换编号，访客不会看到旧样式
        version = hashlib.sha256((ROOT / "css" / "style.css").read_bytes()).hexdigest()[:8]
        new = re.sub(r'href="css/style\.css(\?v=\w+)?"', f'href="css/style.css?v={version}"', new)
        if new == page:
            say(f"[{now}] 没有新内容")
            return ok
        backup = ROOT / "index.backup.html"
        if not backup.exists():
            save(backup, page.encode("utf-8"))
        save(PAGE, new.encode("utf-8"))
        say(f"[{now}] 网站已更新，共 {len(shown)} 个视频、{len(posts)} 篇贴文。最新的视频是：")
        for v in videos[:COUNT]:
            say(f"   - {v['title']}")
        return ok
    except Exception as err:
        say(f"[{now}] 这次没更新成功，网页保持原样。原因：{type(err).__name__}: {err}")
        return False


class Preview(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *args):
        pass


def stamps():
    return [p.stat().st_mtime if p.exists() else 0 for p in (Path(__file__).resolve(), CONTENT, FB_KEY,
                                                        RANKING, SHOPEE_KEY)]


def serve():
    try:
        server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", PORT), functools.partial(Preview, directory=str(ROOT)))
    except OSError:
        sys.exit(f"端口 {PORT} 已经被占用。请先在旧的终端窗口按 Ctrl+C，再重新运行。")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"本地预览：http://localhost:{PORT}（按 Ctrl+C 停止）")
    fails = 0
    try:
        while True:
            # 每次都重新运行这个文件，所以程序或 content.json 改了会自动生效，不用重启
            before = stamps()
            ok = subprocess.run([sys.executable, str(Path(__file__).resolve())]).returncode == 0
            # 一直失败就越等越久（10、20、30 分钟），免得被 YouTube 当成机器人
            fails = 0 if ok else fails + 1
            until = time.time() + EVERY_MINUTES * min(max(fails, 1), 3) * 60
            while time.time() < until and stamps() == before:
                time.sleep(3)
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    if "--serve" in sys.argv:
        serve()
    else:
        sys.exit(0 if update() else 1)
