"""网页模板：首页各区、手机、对比、专题、搜索、优惠、商务合作。由 update.py 调用，不用单独运行。"""
import hashlib
import html
import json
import re
import shutil
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = "https://bojio69.github.io"  # 换域名时只改这里，步骤看 维护说明.md
NAME = "BOJIO 杰哥"
MYT = timezone(timedelta(hours=8))
OUT = 'target="_blank" rel="noopener"'
BUY = 'target="_blank" rel="noopener sponsored"'
BUDGETS = [(0, 500), (500, 1000), (1000, 1500), (1500, 2000), (2000, 3000), (3000, 4000), (4000, 0)]
TIERS = [("入门级", 0, 1000), ("中端", 1000, 2500), ("高端", 2500, 4000), ("旗舰", 4000, 0)]
USE_ID = {"摄影": "camera", "视频": "video", "游戏": "gaming", "续航": "battery", "均衡": "balanced",
          "小屏": "compact", "耐用": "durable", "长辈": "senior"}
ORDER = "以下机型排名不分先后，按品牌及型号字母顺序展示，方便查找。"
SPECS = [("chip", "处理器", ""), ("screen", "屏幕", ""), ("battery", "电池", "mAh"), ("charge", "快充", "W"),
         ("camera", "镜头", ""), ("protect", "防护", ""), ("weight", "重量", "g"), ("net", "网络", "")]
# 杰哥实测后填进 phones.json 的 tested，例如 {"fps": {"value": "59", "how": "某游戏，最高画质，30 分钟，室温 28 度"}}
TESTS = [("heat", "30 分钟游戏温度"), ("fps", "平均 FPS"), ("fill", "0–100% 充电时间"), ("life", "真实续航"),
         ("night", "夜景样张"), ("steady", "防抖"), ("selfie", "自拍"), ("sun", "户外可读性")]
e = html.escape


def load(name, empty=None):
    path = ROOT / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def write(path, text):
    """内容没变就不写，避免每次更新都改动一堆文件。"""
    target = ROOT / path
    if target.exists() and target.read_text(encoding="utf-8") == text:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def money(value):
    return f"RM{value:,.2f}".removesuffix(".00")


def day(text):
    d = datetime.fromisoformat(text)
    return f"{d.year}年{d.month}月{d.day}日"


def natural(p):
    """品牌 A–Z，型号里的数字按大小排。和价格、佣金、合作关系无关。"""
    model = p["name"][len(p["brand"]):] if p["name"].lower().startswith(p["brand"].lower()) else p["name"]
    return p["brand"].lower(), [(0, int(x), "") if x.isdigit() else (1, 0, x)
                                for x in re.findall(r"\d+|[a-z]+", model.lower())], p["ram"], p["storage"]


def in_budget(p, low, high):
    """区间含下限、不含上限。没有价格的不算进任何有限预算。"""
    return p["price"] is not None and p["price"] >= low and (not high or p["price"] < high)


def budget_name(low, high):
    if not low:
        return f"RM{high:,} 以下"
    return f"RM{low:,}–{high - 1:,}" if high else f"RM{low:,} 以上"


def ver(path):
    return f"/{path}?v={hashlib.sha256((ROOT / path).read_bytes()).hexdigest()[:8]}"


def script(text):
    return json.dumps(text, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def between(text, name):
    return text.split(f"<!-- {name}:start -->")[1].split(f"<!-- {name}:end -->")[0]


def shell(title, desc, path, body, share="assets/share.jpg", now="", index=True, crumbs=(), lang="zh-Hans", other=""):
    """所有内页共用的外框。顶部导航直接取自首页，改首页就全部跟着变。"""
    header = between((ROOT / "index.html").read_text(encoding="utf-8"), "header")
    if now:
        header = header.replace(f'href="{now}"', f'href="{now}" aria-current="page"')
    url = SITE + path
    data = ""
    if crumbs:
        items = [{"@type": "ListItem", "position": n, "name": a, "item": SITE + b} for n, (a, b) in enumerate([("首页", "/"), *crumbs], 1)]
        data = f'\n  <script type="application/ld+json">{script({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items})}</script>'
    canon = f'\n  <link rel="canonical" href="{url}">' if index else '\n  <meta name="robots" content="noindex">'
    return f'''<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{e(title)}｜{NAME}</title>
  <meta name="description" content="{e(desc)}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{url}">
  <meta property="og:site_name" content="{NAME}">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(desc)}">
  <meta property="og:image" content="{SITE}/{share}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="theme-color" content="#131a32">{canon}{other}
  <link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
  <link rel="preload" href="/fonts/title.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="{ver("css/style.css")}">
  <script src="{ver("js/site.js")}" defer></script>{data}
</head>
<body id="top">
  <a href="#main" class="skip">{"Skip to content" if lang == "en" else "跳到主要内容"}</a>
  {header.strip()}
  <main id="main">{body}
  </main>
  <footer class="foot">
    <div class="wrap">
      <ul>
        <li><a href="/phones/">选手机</a></li>
        <li><a href="/search/">影片与贴文</a></li>
        <li><a href="/guides/">选购专题</a></li>
        <li><a href="/business/">商务合作</a></li>
      </ul>
      <p>© 2026 {NAME}</p>
    </div>
  </footer>
</body>
</html>
'''


# ---------- 影片和贴文 ----------

def picture(pic, small, sizes="(width < 48rem) 8.5rem, 23rem", big=640, lazy=True):
    """直式封面完整显示，两边用同一张图模糊后补满。"""
    tall = pic.endswith("-v.jpg")
    a, b = small(pic, 420), "" if tall else small(pic, big)
    more = f' srcset="/{e(a)} 420w, /{e(b)} {big}w" sizes="{sizes}"' if b and b != a else ""
    wait = ' loading="lazy"' if lazy else ""
    blur = f'<img src="/{e(a)}" alt=""{wait} decoding="async" class="blur">' if tall else ""
    return f'{blur}<img src="/{e(a)}"{more} alt=""{wait} decoding="async" class="{"fit" if tall else "fill"}">'


def shops(products, item):
    """同一个产品有几家店时合成一行。超过两件的收起来。"""
    groups = {}
    for p in products:
        if p["url"].startswith("https://"):
            groups.setdefault(p["name"], []).append(p)
    rows = []
    for name, links in groups.items():
        buttons = "".join(f'<a href="{e(p["url"])}" {BUY} data-ev="shop" data-id="{e(item)}" data-to="{e(p["store"])}" '
                          f'aria-label="{e(name)}，去 {e(p["store"])}">{e(p["store"])}</a>' for p in links)
        rows.append(f'<li><span>{e(name)}</span><span class="shop-to">{buttons}</span></li>')
    if not rows:
        return ""
    rest = (f'<details><summary>另有 {len(rows) - 2} 件产品</summary><ul>{"".join(rows[2:])}</ul></details>' if len(rows) > 2 else "")
    return f'''
              <div class="c-shop"><h4>相关产品</h4><ul>{"".join(rows[:2])}</ul>{rest}</div>'''


def news_card(kind, item, title, text, date, link, pic, products, small, level=3, lazy=True):
    film = kind == "video"
    ev = f'data-ev="{"watch" if film else "post"}" data-id="{e(item)}" data-to="Facebook"'
    mark = '<span class="where">Facebook</span>' if film else ""
    img = picture(pic, small, big=640 if film else 720, lazy=lazy) if pic else ""
    shape = " tall" if pic.endswith("-v.jpg") else "" if film else " square"
    cover = f'''
            <a href="{e(link)}" {OUT} {ev} class="c-pic{shape}" tabindex="-1" aria-hidden="true">{img}{mark}</a>''' if img else ""
    body = f'\n              <div class="c-text"><p>{e(text)}</p></div>' if text else ""
    return f'''
          <article class="c-card{"" if img else " bare"}">{cover}
            <div class="c-body">
              <p class="c-date"><time datetime="{date[:10]}">{day(date)}</time></p>
              <h{level}><a href="{e(link)}" {OUT} {ev}>{e(title)}</a></h{level}>{body}
              <a href="{e(link)}" {OUT} {ev} class="go">{"观看影片" if film else "查看原帖"}</a>{shops(products, item)}
            </div>
          </article>'''


# ---------- 手机 ----------

def phone_picture(p, lazy=True):
    path = f"assets/phones/{p['image']}.webp"
    wait = ' loading="lazy"' if lazy else ""
    return (f'<img src="/{path}" alt="{e(p["name"])} 外观" width="720" height="340"{wait} decoding="async">'
            if (ROOT / path).exists() else '<span class="no-pic">图片待补</span>')


def price_tag(p):
    return (f'<p class="p-price"><span>官方价</span> <b>{money(p["price"])}</b></p>' if p["price"] is not None
            else '<p class="p-price none"><span>官方价</span> <b>价格待更新</b></p>')


def tools(p):
    who = f'data-id="{p["id"]}" data-name="{e(p["name"])}"'
    return (f'<div class="p-tools"><button type="button" data-compare {who} aria-pressed="false">加入对比</button>'
            f'<button type="button" data-save {who} aria-pressed="false">收藏</button></div>')


def phone_card(p, level=3, lazy=True):
    here = f"/phones/{p['id']}/"
    chips = "".join(f"<li>{e(u)}</li>" for u in p["uses"])
    note = f'\n              <p class="p-line"><strong>要注意：</strong>{e(p["note"])}</p>' if p["note"] else ""
    buy = (f'<a href="{e(p["buy"])}" {BUY} data-ev="shop" data-id="{p["id"]}" data-to="Shopee" class="btn main">去 Shopee 查价</a>'
           if p["buy"] else f'<a href="{here}" class="btn line">看规格</a>')
    film = (f'<a href="{e(p["film"])}" {OUT} data-ev="watch" data-id="{p["id"]}" data-to="Facebook" class="btn line">看影片</a>'
            if p["film"] else f'<a href="{here}" class="btn line">看详情</a>')
    return f'''
          <article class="p-card" id="{p["id"]}">
            <a href="{here}" class="p-pic" tabindex="-1" aria-hidden="true">{phone_picture(p, lazy)}</a>
            <div class="p-head">
              <h{level}><a href="{here}">{e(p["name"])}</a></h{level}>
              <p class="p-spec">{p["ram"]}GB + {p["storage"]}GB</p>
              {price_tag(p)}
            </div>
            <div class="p-body">
              <ul class="p-uses" aria-label="适合">{chips}</ul>
              <p class="p-line"><strong>主打：</strong>{e(p["pitch"])}</p>{note}
              <p class="p-from">{"杰哥拍过影片" if p["film"] else "规格整理"}</p>
              <div class="p-match" data-match hidden></div>
              <div class="p-links">{buy}{film}</div>
              {tools(p)}
            </div>
          </article>'''


def phone_data(phones):
    """给筛选和对比用的资料。"""
    return [{"id": p["id"], "name": p["name"], "brand": p["brand"], "price": p["price"], "ram": p["ram"], "storage": p["storage"],
             "uses": {USE_ID[u]: x for u, x in p["uses"].items()}, "film": p["film"], "buy": p["buy"], "note": p["note"],
             "pitch": p["pitch"], "image": f"/assets/phones/{p['image']}.webp",
             "gaps": [n for k, n, _ in SPECS if k in ("chip", "screen", "battery", "camera", "weight") and k not in p["specs"]],
             "rows": [spec(p, k, unit) for k, _, unit in SPECS],
             "tests": [test(p, k) for k, _ in TESTS]} for p in phones]


def spec(p, key, unit):
    v = p["specs"].get(key)
    return "" if v is None else f"{v:,}{unit}" if isinstance(v, int) else v + unit


def test(p, key):
    t = p.get("tested", {}).get(key)
    return f'{t["value"]}（{t["how"]}）' if t else ""


def island(phones):
    """资料里没有任何一台有的实测项目，就不列出来。"""
    data = {"phones": phone_data(phones), "uses": {v: k for k, v in USE_ID.items() if any(k in p["uses"] for p in phones)},
            "rows": [n for _, n, _ in SPECS], "tests": [n for _, n in TESTS]}
    return f'\n    <script type="application/json" id="phone-data">{script(data)}</script>'


def use_boxes(phones, kind="checkbox"):
    return "".join(f'<label class="chip"><input type="checkbox" name="use" value="{USE_ID[u]}"><span>{u}</span></label>'
                   for u in USE_ID if any(u in p["uses"] for p in phones))


def budget_boxes(phones):
    rows = "".join(f'<label class="chip"><input type="radio" name="budget" value="{a}-{b or ""}"><span>{budget_name(a, b)}</span></label>'
                   for a, b in BUDGETS)
    return f'<label class="chip"><input type="radio" name="budget" value="" checked><span>不限预算</span></label>{rows}'


OWN = '''<div class="own"><label>最低 RM <input type="number" name="min" min="0" step="1" inputmode="numeric" placeholder="0"></label>
              <label>最高 RM <input type="number" name="max" min="0" step="1" inputmode="numeric" placeholder="例如 1500"></label></div>
            <p class="bad" data-bad role="alert" hidden></p>'''
MODE = '''<div class="mode" role="group" aria-label="用途怎样算符合"><label><input type="radio" name="mode" value="" checked> 全部符合</label>
              <label><input type="radio" name="mode" value="any"> 符合任一用途</label></div>'''


def phones_page(phones):
    brands = sorted({p["brand"] for p in phones}, key=str.lower)
    boxes = "".join(f'<label class="chip"><input type="checkbox" name="brand" value="{e(b)}"><span>{e(b)}</span></label>' for b in brands)
    tiers = "".join(f'<a href="/phones/?budget={a}-{b or ""}" data-tier="{a}-{b or ""}">{n}<small>{budget_name(a, b)}</small></a>' for n, a, b in TIERS)
    checked = max(p["price_checked"] for p in phones)
    body = f'''
    <section class="wrap page" data-phones>
      <h1 class="h-section">选手机</h1>
      <p class="lead">选预算、选用途，看看有哪些机型符合。</p>
      <nav class="tiers" aria-label="按档位浏览">{tiers}</nav>
      <div class="two">
        <dialog id="filters" class="filters" aria-label="筛选条件">
          <form data-filters>
            <div class="f-top"><h2>筛选条件</h2><button type="button" class="link" data-reset>清空全部</button></div>
            <fieldset><legend>预算</legend><div class="chips">{budget_boxes(phones)}</div>
            {OWN}</fieldset>
            <fieldset><legend>用途（可多选）</legend><div class="chips">{use_boxes(phones)}</div>
            {MODE}</fieldset>
            <fieldset><legend>品牌</legend><div class="chips">{boxes}</div></fieldset>
            <fieldset><legend>其他</legend><div class="chips">
              <label class="chip"><input type="checkbox" name="film" value="1"><span>杰哥拍过影片</span></label>
              <label class="chip"><input type="checkbox" name="fav" value="1"><span>我的收藏</span></label></div>
              <button type="button" class="link" data-clear-saved hidden>清除全部收藏</button></fieldset>
            <button type="button" class="btn main f-done" data-close>看 {len(phones)} 款</button>
          </form>
        </dialog>
        <div>
          <div class="bar">
            <button type="button" class="btn line f-open" data-open="filters">筛选<span data-active></span></button>
            <h2 id="found" class="count" role="status">共 {len(phones)} 款</h2>
            <label class="sort">顺序 <select name="sort" data-sort><option value="">品牌 A–Z</option><option value="up">价格由低到高</option><option value="down">价格由高到低</option></select></label>
          </div>
          <p class="order" data-order>{ORDER}</p>
          <p class="order" data-unknown hidden></p>
          <div class="bar slim" data-share hidden><button type="button" class="link" data-copy-page>复制这个结果的链接</button><a class="link" data-edit href="/pick/">修改条件</a></div>
          <div class="none" data-none hidden></div>
          <div class="p-grid" data-list>{"".join(phone_card(p, lazy=n > 2) for n, p in enumerate(phones))}
          </div>
          <p class="fine">官方价查于 {day(checked)}，只对应卡片上写的内存和容量版本。Shopee 价格每天会变，以结账页面为准。用途标签依照现有规格资料分类，不代表实测结果。</p>
          <details class="fine"><summary>用途是怎样分的</summary><ul>{"".join(f"<li>{u}：{e(x)}</li>" for u, x in load("phones.json")["use_rules"].items())}</ul></details>
        </div>
      </div>{island(phones)}
    </section>'''
    return shell("选手机：按预算和用途找", "按预算、用途和品牌筛选大马买得到的手机，机型排名不分先后。", "/phones/", body, now="/phones/", crumbs=[("选手机", "/phones/")])


def pick_page(phones):
    body = f'''
    <section class="wrap page narrow">
      <h1 class="h-section">帮我选手机</h1>
      <p class="lead">回答两题，把符合条件的机型全部列给你看。</p>
      <form action="/phones/" method="get" data-pick class="pick">
        <fieldset data-step><legend>1. 预算多少？</legend>
          <div class="chips">{budget_boxes(phones)}</div>
          <p class="or">或者自己填金额</p>
          {OWN}
          <button type="button" class="btn main" data-next>下一步</button>
        </fieldset>
        <fieldset data-step><legend>2. 主要用来做什么？</legend>
          <p class="hint">可以选几个，也可以不选。</p>
          <div class="chips">{use_boxes(phones)}</div>
          {MODE}
          <p class="count" data-live role="status"></p>
          <div class="p-links"><button type="submit" class="btn main" data-ev="pick">看符合的机型</button><button type="button" class="btn line" data-back>改预算</button></div>
        </fieldset>
      </form>{island(phones)}
    </section>'''
    return shell("帮我选手机", "选预算和用途，把符合条件的机型全部并列给你看，排名不分先后。", "/pick/", body, now="/phones/", crumbs=[("选手机", "/phones/"), ("帮我选手机", "/pick/")])


def compare_page(phones):
    body = f'''
    <section class="wrap page" data-compare-page>
      <h1 class="h-section">手机对比</h1>
      <p class="lead">选 2 到 4 款，把规格放在一起看。</p>
      <p class="order">机型按你的选择顺序展示，排名不分先后。</p>
      <div class="bar"><label class="sort">加入机型 <select data-add><option value="">请选择</option>{"".join(f'<option value="{p["id"]}">{e(p["name"])}</option>' for p in phones)}</select></label>
        <span class="count" role="status" data-chosen></span>
        <label class="only"><input type="checkbox" data-only> 只看差异</label>
        <button type="button" class="link" data-copy-page>复制对比链接</button><button type="button" class="link" data-empty>清空</button></div>
      <div class="none" data-none><p>还没有选机型。从上面的选单加入，或到<a href="/phones/">选手机</a>按「加入对比」。</p></div>
      <div class="scroll" tabindex="0" role="region" aria-label="对比表，可以左右滑动" hidden data-table></div>
      <p class="fine">没有的资料写「暂无数据」，不代表这台手机没有这个功能。实测条件不同的数字不能直接比较。</p>{island(phones)}
    </section>'''
    return shell("手机对比", "自选 2 到 4 款手机，并列看价格、容量、屏幕、电池和镜头。", "/compare/", body, now="/phones/", crumbs=[("选手机", "/phones/"), ("手机对比", "/compare/")])


def phone_page(p, related, small):
    videos, posts = related
    rows = [("版本", f'{p["ram"]}GB + {p["storage"]}GB'), ("官方价", f'{money(p["price"])}（{day(p["price_checked"])}查）' if p["price"] is not None else "价格待更新")]
    rows += [(n, spec(p, k, u) or "暂无数据") for k, n, u in SPECS]
    rows += [(n, test(p, k)) for k, n in TESTS if test(p, k)]
    table = "".join(f'<tr><th scope="row">{e(a)}</th><td>{e(b)}</td></tr>' for a, b in rows)
    uses = "".join(f"<li><b>{e(u)}</b>{e(x)}</li>" for u, x in p["uses"].items())
    buy = f'<a href="{e(p["buy"])}" {BUY} data-ev="shop" data-id="{p["id"]}" data-to="Shopee" class="btn main">去 Shopee 查价</a>' if p["buy"] else ""
    film = f'<a href="{e(p["film"])}" {OUT} data-ev="watch" data-id="{p["id"]}" data-to="Facebook" class="btn line">看杰哥的影片</a>' if p["film"] else ""
    note = f'<h2>选购注意</h2><p>{e(p["note"])}</p>' if p["note"] else ""
    more = ""
    if videos:
        more += f'<h2>提到这款手机的影片</h2><div class="c-grid">{"".join(videos)}</div>'
    if posts:
        more += f'<h2>提到这款手机的贴文</h2><div class="c-grid">{"".join(posts)}</div>'
    body = f'''
    <article class="wrap page">
      <a href="/phones/" class="back" data-back-list>返回手机列表</a>
      <div class="detail">
        <div class="d-pic">{phone_picture(p, lazy=False)}</div>
        <div>
          <h1 class="d-name">{e(p["name"])}</h1>
          <p class="p-spec">{p["ram"]}GB + {p["storage"]}GB</p>
          {price_tag(p)}
          <p class="lead">{e(p["pitch"])}</p>
          <div class="p-links">{buy}{film}</div>
          {tools(p)}
          <button type="button" class="link" data-share-page>分享这个页面</button>
          <p class="fine">{"杰哥拍过这款手机的影片。下面的规格是另外整理的资料。" if p["film"] else "这一页是规格整理，还没有杰哥的影片。"}Shopee 价格每天会变，以结账页面为准。</p>
        </div>
      </div>
      <div class="two even">
        <div><h2>适合谁</h2><ul class="why">{uses}</ul>{note}</div>
        <div><h2>规格</h2><table class="specs"><tbody>{table}</tbody></table><p class="fine">资料更新：{day(p["price_checked"])}</p></div>
      </div>
      {more}
    </article>'''
    price = f"官方价 {money(p['price'])}，" if p["price"] is not None else ""
    return shell(f'{p["name"]} 价格、规格和影片', f'{p["name"]}（{p["ram"]}GB + {p["storage"]}GB）{price}{p["pitch"]}。', f"/phones/{p['id']}/", body,
                 share=share_image(p), now="/phones/", crumbs=[("选手机", "/phones/"), (p["name"], f"/phones/{p['id']}/")])


def share_image(p):
    """每款手机的分享图，第一次用到时制作。所有机型同一个版式。"""
    out = ROOT / "assets" / "share" / f"{p['id']}.jpg"
    if not out.exists():
        try:
            from PIL import Image, ImageDraw, ImageFont
            font = str(ROOT / "src" / "fonts" / "SmileySans-Oblique.woff2")
            card = Image.new("RGB", (1200, 630), "#1f2950")
            pic = Image.open(ROOT / "assets" / "phones" / f"{p['image']}.webp").convert("RGBA")
            pic = pic.resize((900, round(900 * pic.height / pic.width)), Image.LANCZOS)
            card.paste(pic, (150, 50), pic)
            draw = ImageDraw.Draw(card)
            draw.rectangle((0, 50 + pic.height, 1200, 630), fill="#131a32")
            draw.text((60, 495), p["name"], font=ImageFont.truetype(font, 68), fill="#f8faff")
            draw.text((60, 575), NAME, font=ImageFont.truetype(font, 32), fill="#d4ff43")
            out.parent.mkdir(parents=True, exist_ok=True)
            card.save(out, "JPEG", quality=84)
        except (ImportError, OSError):
            return "assets/share.jpg"
    return f"assets/share/{out.name}"


# ---------- 专题 ----------

def guide_phones(g, phones):
    if g.get("checklist"):
        return []
    want = g.get("any") or ([g["use"]] if g.get("use") else [])
    return [p for p in phones if (not want or any(u in p["uses"] for u in want))
            and (not g.get("max") or (p["price"] is not None and p["price"] <= g["max"]))]


def guide_page(g, phones):
    found = guide_phones(g, phones)
    checked = max(p["price_checked"] for p in phones)
    tips = "".join(f"<li><h3>{e(a)}</h3><p>{e(b)}</p></li>" for a, b in g["tips"])
    lists = ""
    if found:
        want = g.get("any") or ([g["use"]] if g.get("use") else [])
        rule = "；".join([f"{u}：{load('phones.json')['use_rules'][u]}" for u in want] + ([f"官方价 {money(g['max'])} 或以下，没有官方价的不列入"] if g.get("max") else []))
        lists = f'''
      <h2>符合范围的机型，共 {len(found)} 款</h2>
      <p class="order">{ORDER}</p>
      <div class="p-grid">{"".join(phone_card(p) for p in found)}</div>
      <p class="fine">收录范围：本站整理的 {len(phones)} 款手机。筛选依据：{e(rule)}。资料更新：{day(checked)}。</p>'''
    body = f'''
    <article class="wrap page">
      <a href="/guides/" class="back">返回选购专题</a>
      <h1 class="h-section">{e(g["title"])}</h1>
      <p class="lead">{e(g["intro"])}</p>
      <h2>{"逐项检查" if g.get("checklist") else "买之前先看"}</h2>
      <ul class="tips">{tips}</ul>{lists}
    </article>'''
    return shell(g["title"], g["intro"], f"/guides/{g['id']}/", body, crumbs=[("选购专题", "/guides/"), (g["title"], f"/guides/{g['id']}/")])


def guide_links(guides, phones):
    return "".join(f'''<li><a href="/guides/{g["id"]}/"><b>{e(g["title"])}</b><span>{"6 件事" if g.get("checklist") else f"{len(guide_phones(g, phones))} 款机型"}</span></a></li>''' for g in guides)


def guides_page(guides, phones):
    body = f'''
    <section class="wrap page narrow">
      <h1 class="h-section">选购专题</h1>
      <p class="lead">按使用场景看机型，也说明买之前要留意什么。</p>
      <ul class="topics">{guide_links(guides, phones)}</ul>
    </section>'''
    return shell("选购专题", "按预算、拍照、打机、续航和 Vlog 等场景整理的手机选购资料。", "/guides/", body, crumbs=[("选购专题", "/guides/")])


# ---------- 优惠 ----------

def live_deals(deals, now=None):
    now = now or datetime.now(MYT)
    return [d for d in deals if datetime.fromisoformat(d["until"]) > now]


def deal_card(d):
    save = d["was"] - d["price"] if d.get("was") and d["was"] > d["price"] else 0
    off = f'<p>比参考原价 {money(d["was"])} 省 {money(save)}（{round(save / d["was"] * 100)}%）</p>' if save else ""
    code = (f'<div class="code"><code>{e(d["code"])}</code><button type="button" class="btn line" data-copy="{e(d["code"])}">复制券码</button></div>' if d.get("code") else "")
    until = datetime.fromisoformat(d["until"]).astimezone(MYT)
    return f'''
          <article class="deal" data-until="{until.isoformat()}">
            <h3>{e(d["name"])}</h3><p class="p-spec">{e(d["version"])}，{e(d["platform"])}</p>
            <p class="p-price"><span>{"用券后" if d.get("code") or d.get("terms") else "活动价"}</span> <b>{money(d["price"])}</b></p>{off}
            {f'<p>条件：{e(d["terms"])}</p>' if d.get("terms") else ""}{code}
            <p class="fine">{day(d["checked"])}查价，{until.month}月{until.day}日 {until:%H:%M} 截止（马来西亚时间）。以结账页面为准。</p>
            <a href="{e(d["url"])}" {BUY} data-ev="shop" data-id="{e(d["id"])}" data-to="{e(d["platform"])}" class="btn main">去 {e(d["platform"])} 看</a>
          </article>'''


def deals_page(deals):
    body = f'''
    <section class="wrap page">
      <h1 class="h-section">优惠</h1>
      <p class="lead">现在还有效的优惠，过期会自动移走。</p>
      <div class="p-grid" data-deals>{"".join(map(deal_card, deals))}</div>
      <p class="none" data-none hidden>这批优惠都已经结束。</p>
    </section>'''
    return shell("优惠", "现在还有效的手机和配件优惠。", "/deals/", body, now="/deals/", crumbs=[("优惠", "/deals/")])


# ---------- 搜索 ----------

def search_page(cards, total, posts):
    tabs = "".join(f'<label><input type="radio" name="type" value="{v}"{" checked" if v == "video" else ""}><span>{n}</span></label>'
                   for v, n in [("all", "全部"), ("video", "影片"), ("post", "贴文"), ("phone", "手机"), ("product", "产品")])
    body = f'''
    <section class="wrap page" data-search>
      <h1 class="h-section">影片与贴文</h1>
      <form role="search" action="/search/" method="get" data-search-form>
        <div class="find"><label class="sr" for="q">搜索</label>
          <input id="q" name="q" type="search" autocomplete="off" enterkeyhint="search" placeholder="搜手机型号、影片或产品，例如 HONOR、UGREEN"><button type="submit" class="btn main">搜索</button></div>
        <div class="tabs" role="group" aria-label="内容类型">{tabs}</div>
        <div class="bar picks"><label class="sort">品牌 <select name="brand"><option value="">全部</option></select></label>
          <label class="sort">分类 <select name="cat"><option value="">全部</option></select></label>
          <label class="sort">年份 <select name="year"><option value="">全部</option></select></label>
          <label class="sort" data-by>排列 <select name="sort"><option value="">最新优先</option><option value="rel">关键词相关度</option></select></label>
          <button type="button" class="link" data-reset hidden>清空条件</button></div>
      </form>
      <p class="count" role="status" data-count-text>共 {total:,} 个影片</p>
      <p class="order" data-order hidden>{ORDER}</p>
      <div class="none" data-none hidden></div>
      <div data-results><div class="c-grid">{cards}
      </div></div>
      <button type="button" class="btn line more" data-more hidden>再看更多</button>
      <noscript><p class="none">搜索需要打开浏览器的 JavaScript。你也可以到 <a href="https://www.facebook.com/Bojiochannel">杰哥的 Facebook</a> 看全部影片。</p></noscript>
    </section>'''
    return shell("影片与贴文", f"搜索 BOJIO 杰哥的 {total:,} 个影片和 {posts} 篇贴文，找回看过的产品链接。", "/search/", body, now="/search/", crumbs=[("影片与贴文", "/search/")])


# ---------- 商务合作 ----------

def wan(n):
    return f"{n / 10000:g} 万"


def mail(to, subject, lines):
    q = urllib.parse.quote
    return f"mailto:{to}?subject={q(subject)}&amp;body={q(chr(13) + chr(10)).join(map(q, lines))}"


BRIEF = {"zh": ["杰哥团队你好，", "", "品牌：", "产品：", "合作形式（产品评测 / 短视频 / 长视频 / 活动邀约）：", "计划日期：", "预算范围：", "联络人："],
         "en": ["Hi BOJIO team,", "", "Brand:", "Product:", "Format (review / short video / long video / event):", "Planned date:", "Budget range:", "Contact person:"]}


def audience(b, zh=True):
    y, m = map(int, b["as_of"].split("-"))
    total = sum(n for _, n in b["followers"])
    month = datetime(y, m, 1).strftime("%B %Y")
    num = wan if zh else (lambda n: f"{n:,}")
    rows = "".join(f'<tr><th scope="row">{"Xiaohongshu" if a == "小红书" and not zh else a}</th><td>{num(n)}</td></tr>' for a, n in b["followers"])
    big = f"{total // 10000} 万+" if zh else f"{total // 1000}K+"
    views = ("，".join(f"{a} {wan(n)}次" for a, n in b["views_30d"]) if zh else ", ".join(f"{a} {n:,}" for a, n in b["views_30d"]))
    return f'''
          <p data-count class="big">{big}</p>
          <p class="strong">{"五个平台的粉丝加起来" if zh else "Combined followers on five platforms"}</p>
          <table class="specs"><caption class="sr">{"各平台粉丝数" if zh else "Followers by platform"}</caption><tbody>{rows}</tbody></table>
          <p>{f"统计当时的 30 天观看：{views}。" if zh else f"Views over the 30 days to the reporting date: {views}."}</p>
          <p class="fine">{f"历史数据，截至 {y}年{m}月。最新数字可以来信索取。" if zh else f"Historical figures as of {month}. Email us for the latest numbers."}</p>'''


def contact(b, zh=True):
    to = b["email"]
    lang = "zh" if zh else "en"
    kit = b["media_kit"].get(lang)
    ask = (f'<a href="{e(kit)}" class="btn line">{"下载 Media Kit" if zh else "Download media kit"}</a>' if kit else
           f'<a href="{mail(to, "索取 Media Kit" if zh else "Media kit request", BRIEF[lang][:3] + BRIEF[lang][-1:])}" data-ev="biz" data-id="media-kit" class="btn line">{"索取 Media Kit" if zh else "Request media kit"}</a>')
    return f'''
          <div class="stack"><a href="{mail(to, "品牌合作" if zh else "Brand collaboration", BRIEF[lang])}" data-ev="biz" data-id="email" class="btn main">{"洽谈品牌合作" if zh else "Discuss a collaboration"}</a>
            {ask}
            <p class="mailto"><span>{to}</span><button type="button" class="link" data-copy="{to}" data-ev="biz" data-id="copy">{"复制邮箱" if zh else "Copy email"}</button></p></div>'''


def business_page(b, zh=True):
    path, other = ("/business/", "/en/business/") if zh else ("/en/business/", "/business/")
    services = ([("产品评测", "拿到实物，拍成影片介绍。"), ("短视频", "适合新品重点和优惠消息。"), ("长视频", "适合要讲清楚功能和使用过程的产品。"), ("活动邀约", "发布会、开店和体验活动。")] if zh else
                [("Product reviews", "Hands-on video coverage of the actual product."), ("Short videos", "For launch highlights and offers."), ("Long videos", "For products that need a proper walkthrough."), ("Events", "Launches, store openings and hands-on sessions.")])
    cases = [c for c in b["cases"] if c.get("allowed")]
    case = ""
    if cases:
        case = f'<h2>{"代表案例" if zh else "Selected work"}</h2><ul class="tips">' + "".join(
            f'<li><h3><a href="{e(c["url"])}" {OUT}>{e(c["title" if zh else "title_en"])}</a></h3><p>{e(c["format" if zh else "format_en"])}</p></li>' for c in cases) + "</ul>"
    alt = f'''
  <link rel="alternate" hreflang="zh-Hans" href="{SITE}/business/">
  <link rel="alternate" hreflang="en" href="{SITE}/en/business/">'''
    title = "商务合作" if zh else "Work with BOJIO"
    lead = ("BOJIO 杰哥是马来西亚的华语科技创作者，主要拍手机、配件和生活科技。" if zh
            else "BOJIO 杰哥 is a Malaysian tech creator making Mandarin videos about phones, accessories and everyday gadgets.")
    body = f'''
    <section class="wrap page">
      <p class="lang">{'<b>中文</b> <a href="/en/business/" lang="en">English</a>' if zh else '<a href="/business/" lang="zh-Hans">中文</a> <b>English</b>'}</p>
      <h1 class="h-section">{title}</h1>
      <p class="lead">{lead}</p>
      <div class="two even">
        <div><h2>{"可以合作的形式" if zh else "What we can do"}</h2><ul class="tips one">{"".join(f"<li><h3>{a}</h3><p>{x}</p></li>" for a, x in services)}</ul>{contact(b, zh)}</div>
        <div>{audience(b, zh)}</div>
      </div>{case}
    </section>'''
    return shell(title, lead, path, body, now="/#contact", crumbs=[(title, path)], lang="zh-Hans" if zh else "en", other=alt)


# ---------- 首页 ----------

def home_gear(phones):
    chips = "".join(f'<li><a href="/phones/?budget={a}-{b or ""}"><b>{budget_name(a, b)}</b><span>{sum(in_budget(p, a, b) for p in phones) or "暂无"}{" 款" if any(in_budget(p, a, b) for p in phones) else ""}</span></a></li>' for a, b in BUDGETS)
    uses = "".join(f'<li><a href="/phones/?use={USE_ID[u]}">{u}</a></li>' for u in USE_ID if any(u in p["uses"] for p in phones))
    strip = "".join(f'''<li><a href="/phones/{p["id"]}/">{phone_picture(p)}<b>{e(p["name"])}</b><span>{money(p["price"]) if p["price"] is not None else "价格待更新"}</span></a></li>''' for p in phones)
    return f'''
    <section id="gear" aria-labelledby="gear-title">
      <div class="wrap">
        <h2 id="gear-title" class="h-section">按预算选手机</h2>
        <ul class="budgets">{chips}</ul>
        <div class="use-row"><h3>或者看用途</h3><ul>{uses}</ul></div>
        <p class="order">{ORDER}</p>
        <ul class="strip" tabindex="0" aria-label="全部机型，可以左右滑动">{strip}</ul>
        <div class="p-links home"><a href="/phones/" class="btn line">看全部 {len(phones)} 款</a><a href="/compare/" class="btn line">手机对比</a></div>
      </div>
    </section>'''


def home_posts(cards, total):
    if not cards:
        return ""
    return f'''
    <section id="posts" aria-labelledby="posts-title" class="alt">
      <div class="wrap">
        <h2 id="posts-title" class="h-section">最新贴文</h2>
        <p class="lead">杰哥在 Facebook 分享的消息。</p>
        <div class="c-grid">{cards}
        </div>
        <a href="/search/?type=post" class="btn line more">看全部贴文（{total}）</a>
      </div>
    </section>'''


def home_guides(guides, phones, deals):
    offer = f'''
    <section id="deals" aria-labelledby="deals-title" class="alt">
      <div class="wrap"><h2 id="deals-title" class="h-section">优惠</h2>
        <div class="p-grid" data-deals>{"".join(map(deal_card, deals[:3]))}</div><a href="/deals/" class="btn line more">看全部优惠</a></div>
    </section>''' if deals else ""
    return f'''
    <section id="guides" aria-labelledby="guides-title">
      <div class="wrap">
        <h2 id="guides-title" class="h-section">按用途选机</h2>
        <ul class="topics">{guide_links(guides, phones)}</ul>
      </div>
    </section>{offer}'''


# ---------- 全部写出来 ----------

def build(phones, guides, deals, business, related, small, search):
    pages = {
        "phones/index.html": phones_page(phones), "pick/index.html": pick_page(phones), "compare/index.html": compare_page(phones),
        "guides/index.html": guides_page(guides, phones), "search/index.html": search,
        "business/index.html": business_page(business), "en/business/index.html": business_page(business, zh=False),
        "404.html": shell("找不到这一页", "这个网址没有内容。", "/404.html", '''
    <section class="wrap page narrow"><h1 class="h-section">找不到这一页</h1>
      <p class="lead">网址可能打错了，或者内容已经移走。可以搜一下你要找的东西。</p>
      <form role="search" action="/search/" method="get" class="find"><label class="sr" for="q">搜索</label><input type="hidden" name="type" value="all"><input id="q" name="q" type="search" placeholder="例如 HONOR、UGREEN"><button type="submit" class="btn main">搜索</button></form>
      <p><a href="/">回首页</a></p></section>''', index=False)}
    for p in phones:
        pages[f"phones/{p['id']}/index.html"] = phone_page(p, related(p), small)
    for g in guides:
        pages[f"guides/{g['id']}/index.html"] = guide_page(g, phones)
    if deals:
        pages["deals/index.html"] = deals_page(deals)
    else:
        shutil.rmtree(ROOT / "deals", ignore_errors=True)
    for folder in ("phones", "guides"):  # 已经拿掉的机型和专题，旧页面也删掉
        for old in (ROOT / folder).glob("*/index.html"):
            if old.relative_to(ROOT).as_posix() not in pages:
                shutil.rmtree(old.parent)
    for path, text in pages.items():
        write(path, text)
    places = ["/"] + sorted("/" + p.removesuffix("index.html") for p in pages if p.endswith("index.html"))
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url><loc>{SITE}{p}</loc></url>\n" for p in places) + "</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
