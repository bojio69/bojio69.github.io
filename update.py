#!/usr/bin/env python3
"""读 Facebook 主页的影片和贴文，再把整个网站重新生成一次。

首页的各区写进 index.html 的标记之间，其他页面由 pages.py 的模板生成。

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
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import check_data
import pages

COUNT = 3            # 直接显示几个视频，其余的收进「更多」
EVERY_MINUTES = 10   # 多久检查一次
PORT = 3000

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "index.html"
ARCHIVE = ROOT / "videos.json"  # 最新 60 个视频的原文，写介绍时用
CONTENT = ROOT / "content.json"  # 每期的原创摘要和产品链接
LOG = ROOT / "update.log"  # 运行记录，出问题时看这里
THUMBS = ROOT / "assets" / "thumbs"
POSTS = ROOT / "posts.json"  # 已经收集到的 Facebook 贴文
FB_VIDEOS = ROOT / "fb_videos.json"  # 主页影片清单，用来找每款手机有没有拍过
FB_DATE = ROOT / "fb_videos.date"  # 上一次读主页影片清单的时间
SMALL = ROOT / "assets" / "small"
POST_PICS = ROOT / "assets" / "posts"
FB_KEY = Path.home() / ".config" / "bojio" / "facebook.json"  # 放在网站文件夹外面，不会被发布
FB_API = os.environ.get("BOJIO_FB_API") or "https://graph.facebook.com/v26.0"
MADE = {"search-index.json", "search-text.json", "count.json", "videos.json", "posts.json", "fb_videos.json"}  # 程序自己写的
RECENT = 30          # 最新的几个视频会自动抓产品链接，更旧的不会
COVERS = 150         # 每次最多下载几张影片封面
YT_LINKS = ROOT / "yt_links.json"  # 早期从 YouTube 写好的视频，编号对应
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
            if shop[1].lower() != "lazada":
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


NOT_PHONE = re.compile(r"case|casing|cover|glass|protector|film|charger|cable|strap|holder|battery for|lcd|sparepart|"
                       r"used|second ?hand|pre-?owned|refurb|demo|dummy|膜|壳|二手|配件", re.I)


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


SUFFIX = {"pro", "ultra", "plus", "+", "max", "lite", "fe", "mini", "air", "turbo"}
# 型号后面跟着这些字，就是另一款手机
OTHER_MODEL = (r"(?!\d|\s*(?:pro|ultra|plus|\+|max|lite|fe(?![a-z])|mini|turbo|air|flip|pm(?![a-z]))|[a-z](?![a-z])|s\s?(?:pro|ultra))")


def model_name(name):
    """library.json 的型号写法变成比对规则，空格有没有都可以。"""
    words = re.findall(r"[a-z]+|\d+|[^\sa-z\d]", name.lower())
    return re.compile(r"(?<![a-z0-9])" + r"\s*".join(map(re.escape, words))
                      + ("" if words[-1].isdigit() or words[-1] in SUFFIX else r"(?!\s*\d+(?!\d|g(?![a-z])))") + OTHER_MODEL)


PLAIN = re.compile(r"\b[45]g\b|\d+\s*(?:gb|tb)|[\s+/()（）,，-]")


def shop_links(rules, brand, goods):
    """杰哥放过的商店链接，每个商店取最新一个。去掉型号后还有其他字的（手机壳、保护膜、整个系列）不算。"""
    found = {}
    for p in goods:  # 新的在前
        name = p["name"].lower()
        hit = next((m for m in (r.search(name) for r in rules) if m), None)
        if hit and p["store"] not in found and not PLAIN.sub("", (name[:hit.start()] + name[hit.end():]).replace(brand.lower(), "")):
            found[p["store"]] = p["url"]
    return found


def build_library(data, rows, phones, sheets, market=(), details=None, goods=()):
    """杰哥亲测手机库：每款手机配上自己的影片。新影片的标题写了型号就会自动加进来。
    market 是 market.json 里还没拍过的手机，加进名单之后才拍的影片才算数，拍了就自动变成「杰哥拍过」。"""
    films = [(x, re.sub(r"\s+", " ", unicodedata.normalize("NFKC", x["t"]).lower())) for x in rows if x["k"] == "v"]
    near = [(x, re.sub(r"\s+", " ", unicodedata.normalize("NFKC", x["t"] + " / " + x.get("s", "")).lower())) for x in rows if x["k"] == "p"]
    by_phone = {p["id"]: p for p in phones}
    items = [dict(x) for x in data.get("phones", [])]
    known = {x.get("phone") for x in items} | set(data.get("not", []))
    items += [{"id": p["id"], "brand": p["brand"], "name": p["name"], "phone": p["id"]} for p in phones if p["film"] and p["id"] not in known]
    mine = {x["id"] for x in items}
    items += [dict(x) for x in market if x["id"] not in mine and x["id"] not in by_phone]
    done = []
    for x in items:
        p = by_phone.get(x.get("phone"))
        rules = [model_name(re.sub(r"\s*5g$", "", n, flags=re.I)) for n in (x["name"], *x.get("also", []))]
        add, skip = set(x.get("add", [])), set(x.get("skip", []))
        own = [v for v, t in films if v["i"] not in skip and (v["i"] in add or any(r.search(t) for r in rules)
                                                             or (p and p["film"] == "https://www.facebook.com/" + v["l"]))]
        if x.get("added"):
            own = [v for v in own if v["d"][:10] >= x["added"]]
        base = {**x, "ram": 0, "storage": 0, "info": p, "uses": pages.library_uses(p, sheets.get(x["id"]), (details or {}).get(x["id"]), x.get("price")), "sheet": sheets.get(x["id"]), "detail": (details or {}).get(x["id"])}
        shops = shop_links(rules, x["brand"], goods)
        if p and p.get("buy"):
            shops["Shopee"] = p["buy"]
        base["shops"] = {k: shops[k] for k in ("Shopee",) if k in shops}  # 杰哥说手机库不放 Lazada
        if not own and x.get("added"):
            done.append({**base, "films": [], "cover": "", "posts": []})
        elif own:
            own.sort(key=lambda v: v["d"], reverse=True)
            cover = next((v["c"] for v in own if v.get("c") and "-v." not in v["c"]), own[0].get("c", ""))
            done.append({**base, "films": own, "cover": cover,
                         "posts": [v for v, t in near if any(r.search(t) for r in rules)][:6]})
    return sorted(done, key=pages.natural)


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


def normal(text):
    """搜索用：小写，去掉空格、连字符和标点。"""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).lower())


CATS = [("平板", r"平板|\bi?pad\b|\btab(let)?\b|matepad"), ("电脑", r"laptop|笔电|笔记本|电脑|macbook|matebook|notebook|\bpc\b|显示器|monitor|键盘|鍵盤|keyboard"),
        ("汽车", r"cybercab|tesla|特斯拉|\bcar\b|车载|汽车|行车|civic|\bev\b|proton|perodua|byd|能源车|电动车|電動車"),
        ("耳机与手表", r"耳机|耳機|earbuds?|headphone|buds|freeclip|airpods|watch|手表|手錶|手环|\bband\b"),
        ("相机", r"\bdji\b|insta360|相机|相機|gopro|osmo|无人机|drone"),
        ("配件", r"ugreen|绿联|充电器|充电宝|powerbank|power bank|保护膜|保护壳|防摔壳|手机壳|cable|支架|charger|电池|rhinoshield|controller"),
        ("手机", r"iphone|手机|手機|honor|荣耀|榮耀|huawei|华为|華為|oppo|vivo|xiaomi|小米|redmi|红米|poco|samsung|三星|galaxy|iqoo|nubia|redmagic|realme|oneplus|一加|tecno|infinix|nothing phone|\bnova\b|pixel|phone")]
BRAND_WORDS = {"Apple": r"apple|iphone|ipad|macbook|airpods|苹果|蘋果", "HONOR": r"honor|荣耀|榮耀", "HUAWEI": r"huawei|华为|華為",
               "Infinix": "infinix", "iQOO": "iqoo", "nubia": "nubia|努比亚", "OPPO": "oppo", "OnePlus": "oneplus|一加", "POCO": "poco",
               "realme": "realme|真我", "Redmi": "redmi|红米|紅米", "REDMAGIC": "red ?magic|红魔", "Samsung": "samsung|三星|galaxy",
               "Sony": "sony|索尼", "TECNO": "tecno", "vivo": "vivo", "Xiaomi": "xiaomi|小米", "ZTE": "zte|中兴", "UGREEN": "ugreen|绿联",
               "DJI": "dji|大疆", "Insta360": "insta360", "Tesla": "tesla|特斯拉", "Google": "google|pixel", "ASUS": "asus|\\brog\\b",
               "Lenovo": "lenovo|联想", "RhinoShield": "rhinoshield|犀牛盾", "Rock Space": "rock ?space"}


def own_lines(raw, seen, limit):
    """去掉每期都出现的固定内容（保护膜、店铺清单、联络方式），免得每条影片都被搜到。"""
    return [x for x in map(str.strip, raw.splitlines()) if x and seen[x] < limit]


def old_products(lines):
    """旧影片没有整理过产品，直接从说明栏抓：上一行是产品名，下一行是店铺链接。"""
    found, name = [], ""
    for line in lines:
        shop = re.match(r"\W*(Shopee|Lazada)\s*(?:link)?\s*[:：]\W*(https?://\S+)$", line, re.I)
        if shop and name and not re.search(r"rock ?space|旗舰店|店铺", name, re.I):
            if shop[1].lower() != "lazada":
                found.append([name, shop[1].title(), urls(shop[2])[0].replace("http://", "https://")])
        elif not shop and "http" not in line and "#" not in line:
            text = re.split(r"[,，]\s*(?:promotion|promo|price)", line.replace("*", ""), flags=re.I)[0]
            text = re.sub(r"^\W+|[^\w)）+]+$", "", re.sub(r"^\W*\d\s*(?:[.、．]|(?=[\u4e00-\u9fff]))", "", text))
            name = text if 3 < len(text) <= 48 and re.match(r"[A-Za-z0-9]", text) and not re.search(r"[!！?？。]|coming ?soon|链接$|code|official store", text, re.I) else ""
    return found


def category(title, hay=""):
    return next((n for n, w in CATS if re.search(w, title, re.I)), "") or next((n for n, w in CATS if re.search(w, hay, re.I)), "其他")


def bare_link(link):
    """去重用：去掉 www、查询参数和结尾斜线。"""
    return re.sub(r"^https?://(www\.|m\.)?|[?#].*$|/+$", "", link).lower()


def crop(path, box, width=1280):
    """主打图：照设定裁一块，存成小图。"""
    from PIL import Image
    name = hashlib.sha256(f"{path}{box}{width}".encode()).hexdigest()[:10]
    target = SMALL / f"lead-{name}.webp"
    if not target.exists():
        image = Image.open(ROOT / path).convert("RGB")
        w, h = image.size
        image = image.crop((round(box[0] * w), round(box[1] * h), round(box[2] * w), round(box[3] * h)))
        image.thumbnail((width, width))
        SMALL.mkdir(parents=True, exist_ok=True)
        image.save(target, "WEBP", quality=82, method=6)
    with Image.open(target) as image:
        return target.relative_to(ROOT).as_posix(), image.size


def side_bars(path):
    """直拍影片硬放进横封面，左右两边是黑边或糊掉的暗图，不适合当头条。"""
    from PIL import Image, ImageStat
    with Image.open(ROOT / path) as image:
        g = image.convert("L").resize((100, 56))
    light = lambda l, r: ImageStat.Stat(g.crop((l, 0, r, 56))).mean[0]
    return max(light(0, 25), light(75, 100)) < light(36, 64) * 0.45


def fronts(items, picks, today, most=6):
    """首页轮播的头条：设定里还有效的排最前，后面接最近的内容，全部裁成 16:9。贴文海报的标题都在上面，所以从上面裁。"""
    known, out = {x["i"]: x for x in items}, []
    chosen = [(known[p["id"]], p) for p in picks if p.get("id") in known and not (p.get("until") and p["until"] < today)][:most]
    ids = {x["i"] for x, _ in chosen}
    for x, p in [*chosen, *((x, {}) for x in items[:30] if x["i"] not in ids)]:
        if len(out) == most:
            break
        if not x["cover"] or "-v." in x["cover"] or not (ROOT / x["cover"]).exists():
            continue
        try:
            from PIL import Image
            if not p and x["k"] == "v" and side_bars(x["cover"]):
                continue
            with Image.open(ROOT / x["cover"]) as image:
                w, h = image.size
            left, top, right = (p.get("crop") or [0, 0, 1, 1])[:3]
            pic, size = crop(x["cover"], [left, top, right, min(1, round(top + (right - left) * w * 9 / 16 / h, 4))])
        except (OSError, ValueError, ImportError, TypeError, IndexError):
            continue
        out.append({**x, "t": p.get("title") or x["t"], "lead": p.get("lead") or short(x.get("s", ""), 60), "pic": pic, "size": size})
    return out


def index_rows(videos, posts, content, titles):
    """每个影片和贴文整理成一条，首页卡片、详情页和搜索都用同一份。返回（清单, 正文）。"""
    seen = Counter(x for v in videos for x in {y.strip() for y in v.get("raw", "").splitlines()})
    rows, body = [], []
    for kind, items in (("v", videos), ("p", posts)):
        for x in items:
            info = content.get(x["id"], {})
            if kind == "v":
                title, pic = titles.get(x["id"], x["title"]), cover_file(x["id"])
                if not pic:
                    continue
                lines = own_lines(x.get("raw", ""), seen, 6)
            else:
                title, pic, lines = info.get("title") or plain_post(x["raw"])[0], x["pic"], x["raw"].splitlines()
            goods = [[p["name"], p["store"], p["url"]] for p in info["products"]] if "products" in info else old_products(lines)
            goods = [g for g in goods if g[2] in urls(x.get("raw", "").replace("http://", "https://"))]  # 只用原文里有的链接
            about = info.get("summary", "") if "summary" in info or kind == "v" else plain_post(x["raw"])[1]
            if normal(about) in normal(title):
                about = ""
            text = " ".join(re.sub(r"https?://\S+", "", y) for y in lines)
            hay = " ".join([title, x.get("title", ""), " ".join(re.findall(r"[#＃](\S+)", text)), " ".join(g[0] for g in goods)])
            brands = [b for b, w in BRAND_WORDS.items() if re.search(w, hay, re.I)]
            cat = category(title, hay)
            row = {"k": kind, "i": x["id"], "t": title, "d": x["date"][:10], "l": x["link"].removeprefix("https://www.facebook.com/"),
                   "c": small(pic, 420).removeprefix("assets/small/") if pic else "", "s": about, "g": goods, "b": brands, "a": cat}
            rows.append({k: v for k, v in row.items() if v})
            body.append(normal(text + x.get("title", ""))[:1500])
    return rows, body


def write_index(rows, body, phones):
    """search-index.json 是标题、产品、封面；search-text.json 是正文，搜索时才读。"""
    small_phones = [[p["id"], p["name"], p["brand"], f'{p["ram"]}GB + {p["storage"]}GB', p["price"], p["image"], p["pitch"]] for p in phones]
    dump = functools.partial(json.dumps, ensure_ascii=False, separators=(",", ":"))
    pages.write("search-index.json", dump({"items": rows, "phones": small_phones}))
    pages.write("search-text.json", dump(body))


def update():
    """返回 True 表示成功。失败时网页保持原样。"""
    now = datetime.now().strftime("%H:%M")
    try:
        content, titles = load(CONTENT, {}), load(ROOT / "titles.json", {})
        for x in content.values():  # 杰哥说网站不放 Lazada 链接。content.json 里保留，要恢复就删掉这两行
            x["products"] = [p for p in x.get("products", []) if p["store"] != "Lazada"]
        problems = check_data.check()
        if problems:
            raise ValueError("资料有错，先改好再更新：" + "；".join(problems))
        fb, ok = read_fb_videos(now)
        videos = build_videos(fb)
        if not videos:
            raise ValueError("还没有任何视频资料")
        fetch_covers(videos, now)
        shown = [v for v in videos if cover_file(v["id"])]  # 封面还没存好的先不放
        posts, posts_ok = update_posts(now)
        ok = ok and posts_ok
        for x in [*videos, *posts]:  # 刚抓回来的原文还带着电话号码，写进网页和搜索资料之前先去掉
            x["raw"] = PHONE.sub("", x.get("raw", ""))
        if len(shown) < load(ROOT / "count.json", 0) * 0.8:
            raise ValueError(f"影片突然只剩 {len(shown)} 个，可能是读取不完整，先不更新")

        texts = [v["raw"] for v in videos if v.get("raw")] + [x["raw"] for x in posts] + [v["text"] for v in fb]
        phones = load(ROOT / "phones.json", {})["phones"]
        for p in phones:
            p["buy"], p["film"] = own_link(p, texts), find_video(p, videos, fb)
        phones.sort(key=pages.natural)
        guides = load(ROOT / "guides.json", {})["guides"]
        deals = pages.live_deals(load(ROOT / "deals.json", {})["deals"])
        business = load(ROOT / "business.json", {})

        rows, body = index_rows(shown, posts, content, titles)
        by_id = {x["i"]: x for x in rows}

        def related(p):
            """标题、整理过的产品名字或贴文原文里有同一个型号。"""
            name = exact_name(p)
            near = lambda x: " / ".join([x.get("title", ""), *(g["name"] for g in content.get(x["id"], {}).get("products", []))])
            films = [v for v in shown if name.search(near(v)) or v["link"] == p["film"]]
            return [by_id[v["id"]] for v in films[:6]], [by_id[x["id"]] for x in posts if name.search(near(x) + x["raw"])][:3]

        library = build_library(load(ROOT / "library.json", {}), rows, phones, load(ROOT / "library-specs.json", {}), load(ROOT / "market.json", {}).get("phones", []),
                                load(ROOT / "library-details.json", {}),
                                [g for x in sorted([*shown, *posts], key=lambda x: x["date"], reverse=True) for g in content.get(x["id"], {}).get("products", [])])

        page = PAGE.read_text(encoding="utf-8")
        # 首页同一条内容只出现一次：依编号和去掉参数的网址判断
        when = {x["id"]: x["date"] for x in [*shown, *posts]}
        cover = {**{v["id"]: cover_file(v["id"]) for v in shown[:60]}, **{x["id"]: x["pic"] for x in posts}}
        flow, seen = [], set()
        for x in sorted((x for x in rows if x["i"] in cover), key=lambda x: when[x["i"]], reverse=True):
            if x["i"] not in seen and bare_link(x["l"]) not in seen:
                seen |= {x["i"], bare_link(x["l"])}
                flow.append({**x, "cover": cover[x["i"]]})
        leads = fronts(flow, load(ROOT / "featured.json", {}).get("list", []), datetime.now(MYT).date().isoformat())
        rest = [x for x in flow if x["i"] not in {y["i"] for y in leads}]
        feed, rest = rest[:3], rest[3:]
        wide = [x for x in rest if x["k"] == "v" and "-v." not in x["cover"]][:COUNT]
        tall = [x for x in rest if x["k"] == "v" and "-v." in x["cover"]][:6]
        parts = {
            "lead": pages.home_lead(leads), "feed": pages.home_feed(feed), "budget": pages.home_budget(),
            "films": pages.home_films(wide, tall, len(shown)),
            "guides": pages.home_guides(guides, phones, deals, sum(bool(x["films"]) for x in library)),
            "posts": pages.home_more([x for x in rest if x["k"] == "p"][:6], len(posts)),
            "audience": pages.audience(business), "contact": pages.contact(business),
            "deals-nav": '<li><a href="/deals/">优惠</a></li>' if deals else "",
        }
        new = page
        for name, text in parts.items():
            start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
            if new.count(start) != 1 or new.count(end) != 1:
                raise ValueError(f"index.html 里找不到 {name}:start / {name}:end 标记")
            head, rest = new.split(start)
            new = head + start + text + end + rest.split(end)[1]
        for path in ("css/style.css", "js/site.js"):  # 样式改了就换编号，访客不会看到旧样式
            new = re.sub(rf'"/{re.escape(path)}(\?v=\w+)?"', f'"{pages.ver(path)}"', new)
        old, had = page, new != page
        if had:
            save(PAGE, new.encode("utf-8"))  # 内页的顶部导航取自首页，所以先写首页
        try:
            write_index(rows, body, phones)
            pages.build(library, phones, guides, deals, business, related, small,
                        pages.search_page("".join(pages.news_card(x, 2, n > 5) for n, x in enumerate(rows[:24])), len(shown), len(posts)))
        except Exception:
            save(PAGE, old.encode("utf-8"))
            raise
        save_records(ARCHIVE, videos[:60])
        save(ROOT / "count.json", str(len(shown)).encode())
        say(f"[{now}] {'首页已更新' if had else '首页没有新内容'}，共 {len(shown)} 个视频、{len(posts)} 篇贴文、{len(phones)} 款手机、{len(deals)} 个优惠")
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
    return [p.stat().st_mtime if p.exists() else 0 for p in (Path(__file__).resolve(), FB_KEY, *ROOT.glob("*.json"), ROOT / "pages.py")
            if p.name not in MADE]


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
            # 一直失败就越等越久（10、20、30 分钟），免得一直打扰 Facebook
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
