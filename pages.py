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
CAPS = [1000, 1500, 2000]  # 首页预算条，都包含那个数字
MYT = timezone(timedelta(hours=8))
OUT = 'target="_blank" rel="noopener"'
BUY = 'target="_blank" rel="noopener sponsored"'
BUDGETS = [(0, 500), (500, 1000), (1000, 1500), (1500, 2000), (2000, 3000), (3000, 4000), (4000, 0)]
TIERS = [("入门级", 0, 1000), ("中端", 1000, 2500), ("高端", 2500, 4000), ("旗舰", 4000, 0)]
USE_ID = {"摄影": "camera", "视频": "video", "游戏": "gaming", "续航": "battery", "均衡": "balanced",
          "小屏": "compact", "耐用": "durable", "长辈": "senior"}
ORDER = "以下机型排名不分先后，按品牌及型号字母顺序展示，方便查找。"
SPECS = [("net", "网络", ""), ("battery", "电池", "mAh"), ("charge", "快充", "W"), ("screen", "屏幕", ""),
         ("chip", "处理器", ""), ("camera", "镜头", ""), ("protect", "防护", ""), ("weight", "重量", "g")]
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


def shell(title, desc, path, body, share="assets/share.jpg", now="", index=True, crumbs=(), lang="zh-Hans", other="", look=""):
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
  <meta name="theme-color" content="#ffffff">{canon}{other}
  <link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
  <link rel="preload" href="/fonts/mark.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="{ver("css/style.css")}">
  <script src="{ver("js/site.js")}" defer></script>
  <noscript><style>@layer base{{.drawer[hidden]{{display:block!important}}}}.c-more{{display:none}}</style></noscript>{data}
</head>
<body id="top"{f' class="{look}"' if look else ""}>
  <a href="#main" class="skip">{"Skip to content" if lang == "en" else "跳到主要内容"}</a>
  {header.strip()}
  <main id="main">{body}
  </main>
  <footer class="foot">
    <div class="wrap">
      <ul>
        <li><a href="/library/">亲测手机库</a></li>
        <li><a href="/phones/">现在买得到的手机</a></li>
        <li><a href="/compare/">手机对比</a></li>
        <li><a href="/search/?type=news">科技快讯</a></li>
        <li><a href="/search/">实测影片</a></li>
        <li><a href="/guides/">选购指南</a></li>
        <li><a href="/business/">商务合作</a></li>
      </ul>
      <p>© 2026 {NAME}</p>
    </div>
  </footer>
</body>
</html>
'''


# ---------- 影片和贴文 ----------

GO = '<span aria-hidden="true"> ↗</span>'


def goods_groups(goods):
    """[[名字, 平台, 网址]] 依产品合并，数量以产品计。"""
    groups = {}
    for name, store, url in goods:
        if url.startswith("https://"):
            groups.setdefault(name, []).append((store, url))
    return groups


def news_card(x, level=3, lazy=True):
    """影片和贴文共用的紧凑卡片。x 是 search-index.json 里的一条；js/site.js 的 card 要跟这里一样。"""
    film, link = x["k"] == "v", "https://www.facebook.com/" + x["l"]
    ev = f'data-ev="{"watch" if film else "post"}" data-id="{e(x["i"])}" data-to="Facebook"'
    word = "观看影片" if film else "看完整贴文"
    wait = ' loading="lazy"' if lazy else ""
    pic = ""
    if x.get("c"):
        src = "/" + x["c"] if x["c"].startswith("assets/") else "/assets/small/" + x["c"]
        pic = f'''
            <a href="{e(link)}" {OUT} {ev} class="c-pic{" tall" if "-v." in x["c"] else ""}{" film" if film else ""}" tabindex="-1" aria-hidden="true"><img src="{e(src)}" alt="" width="104" height="80"{wait} decoding="async"></a>'''
    groups = goods_groups(x.get("g", []))
    more = drawer = ""
    if groups:
        box = "goods-" + re.sub(r"\W", "-", x["i"])
        more = f'<button type="button" class="c-more" data-drawer aria-expanded="false" aria-controls="{box}"><span>相关产品（{len(groups)}）</span></button>'
        rows = "".join(f'<li><a href="{e(url)}" {BUY} data-ev="shop" data-id="{e(x["i"])}" data-to="{e(store)}"><span><b>{e(name)}</b><i>{e(store)}{GO}</i></span></a></li>'
                       for name, links in groups.items() for store, url in links)
        drawer = f'\n            <div class="drawer" id="{box}" hidden><ul>{rows}</ul></div>'
    text = f'\n              <p class="c-text">{e(x["s"])}</p>' if x.get("s") else ""
    return f'''
          <article class="c-card">
            <div class="c-main">{pic}
            <div class="c-body">
              {meta(x)}
              <h{level}><a href="{e(link)}" {OUT} {ev}>{e(x["t"])}</a></h{level}>{text}
            </div></div>
            <div class="c-foot"><a href="{e(link)}" {OUT} {ev} aria-label="{word}：{e(x["t"])}">{word}{GO}</a>{more}</div>{drawer}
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
             "rows": [spec(p, k, unit) for k, _, unit in SPECS],
             "tests": [test(p, k) for k, _ in TESTS]} for p in phones]


def spec(p, key, unit):
    v = p["specs"].get(key)
    return "" if v is None else f"{v:,}{unit}" if isinstance(v, (int, float)) else v + unit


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
      <p class="lead">选预算、选用途，看看有哪些机型符合。旧款也要一起找，到<a href="/library/">杰哥亲测手机库</a>。</p>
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
    return shell("选手机：按预算和用途找", "按预算、用途和品牌筛选大马买得到的手机，机型排名不分先后。", "/phones/", body, crumbs=[("选手机", "/phones/")])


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
          <div class="p-links"><button type="submit" class="btn main" data-go>看符合的机型</button><button type="button" class="btn line" data-back>改预算</button></div>
          <div data-ways hidden><p class="hint">也可以：</p><div class="chips"></div></div>
        </fieldset>
      </form>{island(phones)}
    </section>'''
    return shell("帮我选手机", "选预算和用途，把符合条件的机型全部并列给你看，排名不分先后。", "/pick/", body, crumbs=[("选手机", "/phones/"), ("帮我选手机", "/pick/")])


def compare_page(phones):
    body = f'''
    <section class="wrap page" data-compare-page>
      <h1 class="h-section">手机对比</h1>
      <p class="lead">选 2 到 4 款，把规格放在一起看。</p>
      <p class="order">机型按你的选择顺序展示，排名不分先后。</p>
      <div class="bar"><label class="sort">加入机型 <select data-add><option value="">请选择</option>{"".join(f'<option value="{p["id"]}">{e(p["name"])}</option>' for p in phones)}</select></label>
        <span class="count" role="status" data-chosen></span>
        <label class="only"><input type="checkbox" data-only> 只看差异</label>
        <button type="button" class="link" data-copy-page>复制链接</button><button type="button" class="link" data-empty>清空</button></div>
      <div class="none" data-none><p>还没有选机型。从上面的选单加入，或到<a href="/phones/">选手机</a>按「加入对比」。</p></div>
      <div class="scroll" tabindex="0" role="region" aria-label="对比表，可以左右滑动" hidden data-table></div>
      <button type="button" class="link" data-blank aria-expanded="false" hidden></button>
      <p class="fine">「暂无数据」是还没核实，不代表这台手机没有这个功能。实测条件不同的数字不能直接比较。</p>{island(phones)}
    </section>'''
    return shell("手机对比", "自选 2 到 4 款手机，并列看价格、容量、屏幕、电池和镜头。", "/compare/", body, crumbs=[("选手机", "/phones/"), ("手机对比", "/compare/")])


def phone_page(p, related, small, detail=None):
    videos, posts = related
    rows = [("版本", f'{p["ram"]}GB + {p["storage"]}GB'), ("官方价", f'{money(p["price"])}（{day(p["price_checked"])}查）' if p["price"] is not None else "价格待更新")]
    rows += [(n, spec(p, k, u) or "暂无数据") for k, n, u in SPECS]
    rows += [(n, test(p, k)) for k, n in TESTS if test(p, k)]
    if detail:  # 有详细规格就用分类的表，上面先放版本和官方价
        rows = rows[:2] + [(n, test(p, k)) for k, n in TESTS if test(p, k)]
    table = "".join(f'<tr><th scope="row">{e(a)}</th><td>{e(b)}</td></tr>' for a, b in rows)
    full = f'<h2>{"价格" if detail else "规格"}</h2><table class="specs"><tbody>{table}</tbody></table>' + (detail_table(detail, None) if detail else "")
    uses = "".join(f"<li><b>{e(u)}</b>{e(x)}</li>" for u, x in p["uses"].items())
    buy = f'<a href="{e(p["buy"])}" {BUY} data-ev="shop" data-id="{p["id"]}" data-to="Shopee" class="btn main">去 Shopee 查价</a>' if p["buy"] else ""
    film = f'<a href="{e(p["film"])}" {OUT} data-ev="watch" data-id="{p["id"]}" data-to="Facebook" class="btn line">看杰哥的影片</a>' if p["film"] else ""
    note = f'<h2>选购注意</h2><p>{e(p["note"])}</p>' if p["note"] else ""
    lost = [n for k, n, _ in SPECS if k not in p["specs"]]
    facts = (f"还没核实到：{'、'.join(lost)}，所以写「暂无数据」，不代表没有这个功能。" if lost else "") + f"规格和价格核实日期：{day(max(p['price_checked'], p.get('specs_checked', '')))}。"
    more = ""
    if videos:
        more += f'<h2>提到这款手机的影片</h2><div class="c-grid">{"".join(map(news_card, videos))}</div>'
    if posts:
        more += f'<h2>提到这款手机的贴文</h2><div class="c-grid">{"".join(map(news_card, posts))}</div>'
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
        <div>{full}<h3 class="sub-h">资料说明</h3><p class="fine">{facts}同一型号在不同地区的规格可能不同，购买前以商店页面为准。</p></div>
      </div>
      {more}
    </article>'''
    price = f"官方价 {money(p['price'])}，" if p["price"] is not None else ""
    return shell(f'{p["name"]} 价格、规格和影片', f'{p["name"]}（{p["ram"]}GB + {p["storage"]}GB）{price}{p["pitch"]}。', f"/phones/{p['id']}/", body,
                 share=share_image(p), crumbs=[("选手机", "/phones/"), (p["name"], f"/phones/{p['id']}/")])


def share_image(p):
    """每款手机的分享图，第一次用到时制作。所有机型同一个版式。"""
    out = ROOT / "assets" / "share" / f"{p['id']}.jpg"
    if not out.exists():
        try:
            from PIL import Image, ImageDraw, ImageFont
            font = str(ROOT / "src" / "fonts" / "Barlow-ExtraBold.woff2")
            card = Image.new("RGB", (1200, 630), "#eef2f9")
            pic = Image.open(ROOT / "assets" / "phones" / f"{p['image']}.webp").convert("RGBA")
            pic = pic.resize((900, round(900 * pic.height / pic.width)), Image.LANCZOS)
            card.paste(pic, (150, 50), pic)
            draw = ImageDraw.Draw(card)
            draw.rectangle((0, 50 + pic.height, 1200, 630), fill="#ffffff")
            draw.text((60, 500), p["name"], font=ImageFont.truetype(font, 64), fill="#101828")
            mark = Image.open(ROOT / "src" / "mark.png").convert("RGBA")
            card.paste(mark, (1140 - mark.width, 590 - mark.height), mark)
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
      <a href="/guides/" class="back">返回选购指南</a>
      <h1 class="h-section">{e(g["title"])}</h1>
      <p class="lead">{e(g["intro"])}</p>
      <h2>{"逐项检查" if g.get("checklist") else "买之前先看"}</h2>
      <ul class="tips">{tips}</ul>{lists}
    </article>'''
    return shell(g["title"], g["intro"], f"/guides/{g['id']}/", body, now="/guides/", crumbs=[("选购指南", "/guides/"), (g["title"], f"/guides/{g['id']}/")])


def guide_links(guides, phones):
    return "".join(f'''<li><a href="/guides/{g["id"]}/"><b>{e(g["title"])}</b><span>{"6 件事" if g.get("checklist") else f"{len(guide_phones(g, phones))} 款机型"}</span></a></li>''' for g in guides)


def guides_page(guides, phones):
    body = f'''
    <section class="wrap page narrow">
      <h1 class="h-section">选购指南</h1>
      <p class="lead">按使用场景看机型，也说明买之前要留意什么。</p>
      <ul class="topics">{guide_links(guides, phones)}</ul>
    </section>'''
    return shell("选购指南", "按预算、拍照、打机、续航和 Vlog 等场景整理的手机选购资料。", "/guides/", body, now="/guides/", crumbs=[("选购指南", "/guides/")])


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
                   for v, n in [("all", "全部"), ("news", "快讯"), ("video", "影片"), ("post", "贴文"), ("phone", "手机"), ("product", "产品")])
    body = f'''
    <section class="wrap page" data-search>
      <form role="search" action="/search/" method="get" data-search-form>
        <div class="s-top"><h1 class="h-section" data-title>实测影片</h1>
          <div class="find"><label class="sr" for="q">搜索</label>
          <input id="q" name="q" type="search" autocomplete="off" enterkeyhint="search" placeholder="搜手机型号、影片或产品，例如 HONOR、UGREEN"><button type="submit" class="btn main">搜索</button></div></div>
        <div class="s-bar"><div class="tabs" role="group" aria-label="内容类型">{tabs}</div>
          <button type="button" class="btn line s-open" aria-expanded="false" aria-controls="picks" data-picks>筛选<span data-active></span></button>
          <div class="picks" id="picks"><select name="brand" aria-label="品牌"><option value="">全部品牌</option></select>
            <select name="cat" aria-label="分类"><option value="">全部分类</option></select>
            <select name="year" aria-label="年份"><option value="">全部年份</option></select>
            <select name="sort" aria-label="排列"><option value="">最新优先</option><option value="rel">相关度</option></select></div></div>
      </form>
      <div class="bar"><p class="count" role="status" data-count-text>共 {total:,} 个影片</p><button type="button" class="link" data-reset hidden>清空条件</button></div>
      <p class="order" data-order hidden>{ORDER}</p>
      <div class="none" data-none hidden></div>
      <div data-results><div class="c-grid">{cards}
      </div></div>
      <button type="button" class="btn line more" data-more hidden>再看更多</button>
      <noscript><p class="none">搜索需要打开浏览器的 JavaScript。你也可以到 <a href="https://www.facebook.com/Bojiochannel">杰哥的 Facebook</a> 看全部影片。</p></noscript>
    </section>'''
    return shell("实测影片", f"搜索 BOJIO 杰哥的 {total:,} 个影片和 {posts} 篇贴文，找回看过的产品链接。", "/search/", body, now="/search/", look="mist", crumbs=[("实测影片", "/search/")])


# ---------- 商务合作 ----------

def wan(n):
    return f"{n // 1000 / 10:g} 万"  # 只留一位小数，不进位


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
    views = ("，".join(f"{a} {wan(n)}次" for a, n in b["views_28d"]) if zh else ", ".join(f"{a} {n:,}" for a, n in b["views_28d"]))
    return f'''
          <p data-count class="big">{big}</p>
          <p class="strong">{"五个平台的粉丝加起来" if zh else "Combined followers on five platforms"}</p>
          <table class="specs"><caption class="sr">{"各平台粉丝数" if zh else "Followers by platform"}</caption><tbody>{rows}</tbody></table>
          <p>{f"最近 28 天的观看：{views}。" if zh else f"Views over the last 28 days: {views}."}</p>
          <p class="fine">{f"数字截至 {y}年{m}月。要更详细的数据可以来信索取。" if zh else f"Figures as of {month}. Email us for more detailed numbers."}</p>'''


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
    return shell(title, lead, path, body, now="/business/", crumbs=[(title, path)], lang="zh-Hans" if zh else "en", other=alt)


# ---------- 首页 ----------

def dated_price(title):
    """标题里有促销价的，写明是发布当时的价钱。"""
    return bool(re.search(r"券|跌到|早鸟|特价|优惠", title) and re.search(r"\d|千|百", title))


def meta(x):
    old = "<span>发布时价格</span>" if dated_price(x["t"]) else ""
    return (f'<p class="meta"><time datetime="{x["d"]}">{day(x["d"])}</time><b>{"科技" if x["a"] == "其他" else e(x["a"])}</b>'
            f'{"<span>影片</span>" if x["k"] == "v" else ""}{old}</p>')


def go_to(x):
    return f'href="https://www.facebook.com/{e(x["l"])}" {OUT} data-ev="{"watch" if x["k"] == "v" else "post"}" data-id="{e(x["i"])}" data-to="Facebook"'


def ems(text):
    """标题排成一行大概要多少个字宽（粗体），CSS 用它把长标题自动缩小到一行。宁可多算一点，不要切到字。"""
    return round(sum(1 if ord(c) > 0x2E7F else 0.3 if c in " .,:;!|'il1I" else 0.93 if c in "MW%@—…" else 0.7 if c.isupper() else 0.62 for c in text) * 1.075 + 0.1, 2)


def home_lead(items):
    """首页头条：几条轮流向左滑，js/site.js 负责自动换；没有 JavaScript 时可以自己左右滑。"""
    def one(x, n):
        intro = f'<p class="intro">{e(x["lead"])}</p>' if x["lead"] else ""
        play = '<span class="where">Facebook</span>' if x["k"] == "v" else ""
        load = 'fetchpriority="high"' if n == 0 else 'loading="lazy" decoding="async"'
        return f'''
          <li class="lead-box">
            <a {go_to(x)} class="lead-pic" tabindex="-1" aria-hidden="true"><img src="/{e(x["pic"])}" alt="" width="{x["size"][0]}" height="{x["size"][1]}" {load}>{play}</a>
            {meta(x)}
            <h2 style="--w:{ems(x["t"])}"><a {go_to(x)}>{e(x["t"])}</a></h2>{intro}
          </li>'''
    return f'''
        <section class="leads" aria-label="头条" data-leads>
          <ul class="slides">{"".join(one(x, n) for n, x in enumerate(items))}
          </ul>
        </section>'''


def home_feed(items):
    return f'''
        <section id="news" aria-labelledby="news-title" class="feed">
          <div class="row-top"><h2 id="news-title" class="h-row">最近更新</h2><a href="/search/?type=news" class="link">看全部</a></div>
          <div class="c-list">{"".join(news_card(x, lazy=n > 2) for n, x in enumerate(items))}</div>
        </section>'''


def home_budget():
    caps = "".join(f'<a href="/phones/?max={n}">RM{n:,} 以内</a>' for n in CAPS)
    return f'''
        <section id="gear" aria-labelledby="gear-title" class="budget">
          <h2 id="gear-title">按预算选手机</h2>
          {caps}
          <form action="/phones/" method="get"><label for="own">自定<span> RM</span></label><input id="own" name="max" type="number" min="1" step="1" inputmode="numeric" required placeholder="RM"><button type="submit" aria-label="按自定预算找手机">找</button></form>
          <a href="/pick/" class="btn main">帮我选手机</a>
        </section>'''


def home_films(items, shorts, total):
    strip = "".join(f'<li><a {go_to(x)}><span class="thumb"><img src="/assets/small/{e(x["c"])}" alt="" loading="lazy" decoding="async"><span class="where">Facebook</span></span><b>{e(x["t"])}</b></a></li>' for x in shorts)
    short = f'<h3 class="sub-h">短片</h3><ul class="shorts">{strip}</ul>' if strip else ""
    return f'''
    <section id="films" aria-labelledby="films-title">
      <div class="wrap">
        <div class="row-top"><h2 id="films-title" class="h-row">最新实测</h2><a href="/search/" class="link">看全部影片（{total:,}）</a></div>
        <div class="c-grid">{"".join(map(news_card, items))}</div>{short}
      </div>
    </section>'''


def home_guides(guides, phones, deals, owned):
    uses = "".join(f'<li><a href="/library/?use={USE_ID[u]}">{u}</a></li>' for u in USE_ID if any(u in p["uses"] for p in phones))
    offer = f'''
    <section id="deals" aria-labelledby="deals-title">
      <div class="wrap"><div class="row-top"><h2 id="deals-title" class="h-row">优惠</h2><a href="/deals/" class="link">看全部优惠</a></div>
        <div class="p-grid" data-deals>{"".join(map(deal_card, deals[:3]))}</div></div>
    </section>''' if deals else ""
    return f'''
    <section id="guides" aria-labelledby="guides-title" class="alt">
      <div class="wrap">
        <div class="row-top"><h2 id="guides-title" class="h-row">杰哥亲测手机库</h2><a href="/library/" class="link">看全部 {owned} 款</a></div>
        <form action="/library/" method="get" role="search" class="find"><label class="sr" for="home-q">搜索手机型号</label><input id="home-q" name="q" type="search" enterkeyhint="search" required placeholder="搜型号，例如 X9b"><button type="submit" class="btn main">搜索</button></form>
        <div class="use-row"><h3>按用途选购</h3><ul>{uses}</ul></div>
        <ul class="topics">{guide_links(guides, phones)}</ul>
      </div>
    </section>{offer}'''


def home_more(items, total):
    if not items:
        return ""
    return f'''
    <section id="posts" aria-labelledby="posts-title">
      <div class="wrap">
        <div class="row-top"><h2 id="posts-title" class="h-row">更多资讯</h2><a href="/search/?type=post" class="link">看全部贴文（{total}）</a></div>
        <div class="c-grid">{"".join(map(news_card, items))}</div>
      </div>
    </section>'''


# ---------- 杰哥亲测手机库 ----------

def years(x):
    a, b = x["films"][-1]["d"][:4], x["films"][0]["d"][:4]
    return a if a == b else f"{a}–{b}"


GLOBAL = "以上规格是国际版。"
# 来源网址记在资料文件里，网页上不列出来
LOCAL = "以上规格是马来西亚版。"
NOTE = "资料来自官网和互联网，可能会出错，请注意甄别。"


def spec_uses(d, old=None, price=None):
    """从详细规格判断用途。每一项都要有写明的规格做依据，没写的不猜。"""
    old = old or {}  # 简单规格：详细规格没写的才用它补
    get = lambda g, k: d.get(g, {}).get(k, "")
    uses = {}
    screen, main, tele, video, chip = get("屏幕", "尺寸"), get("后置镜头", "主摄"), get("后置镜头", "长焦"), get("后置镜头", "录像"), get("性能", "处理器") or old.get("chip", "")
    size = re.match(r"([\d.]+) 寸", screen)
    size = size or re.match(r"([\d.]+) 寸", old.get("screen", ""))
    size = float(size[1]) if size else 0
    fold = bool(get("屏幕", "外屏")) or "屏" in screen
    mah = re.search(r"(\d{1,2},\d{3}|\d{4,5})\s*mAh", get("电池和充电", "电池"))
    mah = int(mah[1].replace(",", "")) if mah else old.get("battery", 0)
    hz = max([int(x) for x in re.findall(r"(\d+)\s*Hz", get("屏幕", "刷新率") or old.get("screen", ""))] or [0])
    watt = max([int(x) for x in re.findall(r"(\d+)\s*W", get("电池和充电", "有线快充"))] or [old.get("charge", 0) or 0])
    mp = re.match(r"(\d+)MP", main)
    inch = re.search(r"1/(1\.\d+) 寸", main)
    brand = next((b for b in ("蔡司", "哈苏", "徕卡") if b in main + tele + get("后置镜头", "超广角")), "")
    ois = re.search(r"OIS|光学防抖", main)
    tele_mp = re.match(r"(\d+)MP", tele)
    # 摄影
    why = []
    if mp and int(mp[1]) >= 100: why.append(mp[0] + " 主摄")
    elif "（1 寸）" in main or "传感器 1 寸" in main or "1 寸传感器" in main: why.append("1 寸大底主摄")
    elif inch and float(inch[1]) <= 1.35: why.append(f"1/{inch[1]} 寸大底主摄")
    if tele_mp and int(tele_mp[1]) >= 8: why.append(tele_mp[0] + (" 潜望长焦" if "潜望" in tele else " 长焦"))
    if brand: why.append(brand + "影像")
    if why: uses["摄影"] = "，".join(why)
    # 视频：4K 60fps 加防抖，或 8K
    if re.search(r"4K[^；]*(?:60|120)\s*fps|4K 60", video) and ois:
        uses["视频"] = "4K 60fps 录像，光学防抖" + ("，前镜头也能拍 4K" if "4K" in get("前置镜头", "录像") else "")
    # 游戏
    top = re.search(r"Snapdragon 8(?:\d\d|s| |\+|$)|Dimensity (?:8|9)\d{3}|Exynos 2\d00|A1[4-9]|A[2-9]\d (?:Pro|Bionic)|Kirin 90\d\d|骁龙 8", chip)
    fan = "风扇" in get("性能", "散热")
    short = re.sub(r"（.*?）|MediaTek |Qualcomm |Mobile Platform|for Galaxy", "", chip).split("、")[0].split("；")[0].strip()
    if (top or fan) and hz >= 120:
        uses["游戏"] = f"{short}，{hz}Hz 屏幕" + ("，内置风扇" if fan else "")
    # 续航
    play = re.search(r"(?:视频|影片)播放最长 (\d+) 小时", get("电池和充电", "电池"))
    if mah >= 6000: uses["续航"] = f"{mah:,}mAh 电池" + (f"，{watt}W 快充" if watt >= 18 else "")
    elif not mah and play and int(play[1]) >= 28: uses["续航"] = f"视频播放最长 {play[1]} 小时"
    # 均衡
    mem = get("性能", "内存和容量")
    ram = max([int(x) for x in re.findall(r"(\d+)GB\s*\+", mem) + re.findall(r"(\d+)GB", (re.search(r"内存 ([^，]+)", mem) or [""])[0])] or [0])
    res = [int(x) for x in re.findall(r"\d{3,4}", get("屏幕", "分辨率"))[:2]]
    if ram >= 8 and hz >= 90 and mah >= 4500 and watt >= 18 and res and min(res) >= 1000:
        uses["均衡"] = f"{ram}GB 内存，{hz}Hz 屏幕，{mah:,}mAh 电池"
    if 0 < size < 6.4 and not fold: uses["小屏"] = f"{size:g} 寸屏幕"
    ip = re.findall(r"IP6[5-9]K?", get("机身", "防水防尘") or old.get("protect", ""))
    if ip: uses["耐用"] = "、".join(dict.fromkeys(ip)) + " 防水防尘"
    elif get("机身", "耐用认证"): uses["耐用"] = get("机身", "耐用认证")
    if price and price <= 1000 and mah >= 5000 and size >= 6.5:
        uses["长辈"] = f"{size:g} 寸大屏，{mah:,}mAh 电池，上市价 RM{price:,}"
    return {u: uses[u] for u in ("摄影", "视频", "游戏", "续航", "均衡", "小屏", "耐用", "长辈") if u in uses}


# 手机库的分类标准，写给网友看的，跟上面 spec_uses 一致
USE_RULES = {"摄影": "有长焦镜头、1 亿像素或以上的主摄、大底主摄，或蔡司、哈苏、徕卡影像", "视频": "能拍 4K 60fps，主摄有光学防抖",
             "游戏": "旗舰级处理器或内置风扇，屏幕 120Hz 或以上", "续航": "电池 6,000mAh 或以上，iPhone 看官方播放时间",
             "均衡": "内存 8GB 或以上，屏幕 90Hz 或以上而且够清晰，电池 4,500mAh 或以上，充电 18W 或以上",
             "小屏": "屏幕 6.4 寸以下，折叠机不算", "耐用": "IP65 或以上，或有耐用认证", "长辈": "上市价 RM1,000 以内，屏幕 6.5 寸或以上，电池 5,000mAh 或以上"}


def library_uses(p, sheet, detail=None, price=None):
    """用途和依据。phones.json 有写的直接用，其余按 use_rules 从核实过的规格判断；规格没写的不猜。"""
    auto = {}
    if detail:
        old = sheet["specs"] if sheet and sheet["area"] == detail["area"] else {}
        auto = spec_uses(detail["detail"], old, price)
    if p or detail:
        mine = p["uses"] if p else (sheet or {}).get("uses", {})
        auto = {**auto, **mine}
        return {u: auto[u] for u in USE_ID if u in auto}
    if not sheet:
        return {}
    s, uses = sheet["specs"], {}
    screen, chip, camera = s.get("screen", ""), s.get("chip", ""), s.get("camera", "")
    if re.search(r"200MP|长焦|蔡司|哈苏|徕卡", camera):
        uses["摄影"] = camera
    rate = re.search(r"(\d+)Hz", screen)
    if rate and int(rate[1]) >= 144 and re.search(r"Snapdragon 8|Dimensity 9", chip):
        uses["游戏"] = f"{chip}，{rate[0]} 屏幕"
    if s.get("battery", 0) >= 7000:
        uses["续航"] = f"{s['battery']:,}mAh 电池" + (f"，{s['charge']}W 快充" if s.get("charge") else "")
    size = re.match(r"([\d.]+) 寸", screen)
    if size and float(size[1]) < 6.4:
        uses["小屏"] = f"{size[1]} 寸屏幕"
    if re.search(r"IP6[5-9]", s.get("protect", "")):
        uses["耐用"] = s["protect"] + " 防水防尘"
    return {**uses, **sheet.get("uses", {})}


HEART = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M12 20s-7.5-4.6-7.5-10.2A4.2 4.2 0 0 1 12 7.2a4.2 4.2 0 0 1 7.5 2.6C19.5 15.4 12 20 12 20Z"/></svg>'


def save_id(x):
    """有价格资料的手机沿用 phones.json 的编号，跟选手机页共用同一份收藏。"""
    return e(x["info"]["id"] if x["info"] else x["id"])


def quick(x, page=False):
    """手机名字下面的小按钮：杰哥的影片和他放过的商店链接。手机自己的页面另外有收藏。"""
    films, name = x["films"], e(x["name"])
    links = ""
    if films:
        text = f"看影片（{len(films)}）" if page and len(films) > 1 else "看影片"
        go = 'href="#films"' if page and len(films) > 1 else f'href="https://www.facebook.com/{e(films[0]["l"])}" {OUT} data-ev="watch" data-id="{e(films[0]["i"])}" data-to="Facebook"'
        links += f'<a {go} aria-label="{name}，看杰哥的影片" class="film"><span>{text}</span></a>'
    for store, url in x.get("shops", {}).items():
        links += f'<a href="{e(url)}" {BUY} data-ev="shop" data-id="{e(x["id"])}" data-to="{store}" aria-label="{name}，去 {store}"><span>{store}</span></a>'
    if page:
        links += f'<button type="button" data-save data-id="{save_id(x)}" aria-label="收藏 {name}" aria-pressed="false" class="keep"><span>{HEART}<i>收藏</i></span></button>'
    return f'<div class="quick">{links}</div>' if links else ""


def library_row(x):
    p, films = x["info"], x["films"]
    if films:
        pic = f'<img src="/assets/small/{e(x["cover"])}" alt=""{" class=tall" if "-v." in x["cover"] else ""} width="104" height="80" loading="lazy" decoding="async">'
        word, link = f"{years(x)} 年，{len(films)} 条影片", f"/library/{x['id']}/"
    elif not p:
        pic = (f'<img src="/assets/phones/{e(x["image"])}.webp" alt="" class="fit" width="104" height="80" loading="lazy" decoding="async">' if x.get("image")
               else f'<i class="blank" aria-hidden="true">{e(x["brand"])}</i>')
        word, link = f"{x['release'][:4]} 年推出", f"/library/{x['id']}/"
    else:
        pic = f'<img src="/assets/phones/{e(p["image"])}.webp" alt="" class="fit" width="104" height="80" loading="lazy" decoding="async">'
        word, link = "只有规格资料", f"/phones/{p['id']}/"
    price = f'<small class="cost">官方价 {money(p["price"])}</small>' if p and p["price"] is not None else ""
    why = "".join(f'<small class="why-use" data-why="{USE_ID[u]}" hidden><i>{u}</i>{e(t)}</small>' for u, t in x["uses"].items())
    tags = f'<small class="tags">{" ".join(f"<i>{u}</i>" for u in x["uses"])}</small>' if x["uses"] else ""
    data = f'data-phone="{e((x["brand"] + " " + x["name"] + " " + " ".join(x.get("also", []))).lower())}"'
    if films:
        data += f' data-years="{" ".join(sorted({v["d"][:4] for v in films}))}"'
    elif x.get("release"):
        data += f' data-years="{x["release"][:4]}"'
    data += f' data-film="{"yes" if films else "no"}"'
    if x["uses"]:
        data += f' data-uses="{" ".join(USE_ID[u] for u in x["uses"])}"'
    if p:
        data += f' data-now data-price="{p["price"] or ""}"'
    return f'''
            <li {data}><a href="{link}">{pic}<span><b>{e(x["name"])}</b><small>{word}</small>{price}{tags}{why}</span></a><button type="button" data-save data-id="{save_id(x)}" aria-label="收藏 {e(x["name"])}" aria-pressed="false" class="heart">{HEART}</button>{quick(x)}</li>'''


def library_page(library, phones):
    have = {x["info"]["id"] for x in library if x["info"]}
    extra = [{"id": p["id"], "shops": {"Shopee": p["buy"]} if p["buy"] else {}, "brand": p["brand"], "name": p["name"], "ram": 0, "storage": 0, "info": p, "uses": p["uses"], "films": []} for p in phones if p["id"] not in have]
    rows, groups = sorted([*library, *extra], key=natural), {}
    for x in rows:
        groups.setdefault(x["brand"], []).append(x)
    films = len({v["i"] for x in library for v in x["films"]})
    owned = sum(bool(x["films"]) for x in library)
    market = len(library) - owned
    since = min((x["release"][:4] for x in library if not x["films"]), default="")
    more = f"另外有 {market} 款是 {since} 年起推出、杰哥还没拍过的手机，都有标明。" if market else ""
    pick = '''
          <select name="film" aria-label="杰哥拍过没有"><option value="">全部手机</option><option value="yes">杰哥拍过</option><option value="no">还没拍过</option></select>''' if market else ""
    every = sorted({v["d"][:4] for x in library for v in x["films"]}, reverse=True)
    sorted_out = sum(bool(x["uses"]) for x in rows)
    uses = "".join(f'<label class="chip"><input type="checkbox" name="use" value="{USE_ID[u]}"><span>{u}</span></label>' for u in USE_ID if any(u in x["uses"] for x in rows))
    caps = "".join(f'<option value="{a}-{b or ""}">{budget_name(a, b)}</option>' for a, b in BUDGETS)
    boxes = "".join(f'''
        <details class="maker" data-maker="{e(b)}">
          <summary><h2>{e(b)}</h2><span data-many>{len(xs)} 款</span></summary>
          <ul class="lib">{"".join(map(library_row, xs))}
          </ul>
        </details>''' for b, xs in groups.items())
    body = f'''
    <section class="wrap page" data-library>
      <h1 class="h-section">杰哥亲测手机库</h1>
      <p class="lead">杰哥拍过 {owned} 款手机，共 {films} 条影片。{more}搜型号，或者按用途、预算来选。</p>
      <form class="lib-form" role="search" data-lib-form>
        <div class="lib-find"><label class="sr" for="lib-q">搜索型号</label><input id="lib-q" name="q" type="search" autocomplete="off" enterkeyhint="search" placeholder="搜型号，例如 X9b"></div>
        <fieldset><legend>用途（可多选）</legend><div class="chips">{uses}</div></fieldset>
        <div class="lib-picks">{pick}
          <select name="budget" aria-label="预算"><option value="">全部预算</option>{caps}</select>
          <select name="brand" aria-label="品牌"><option value="">全部品牌</option>{"".join(f"<option>{e(b)}</option>" for b in groups)}</select>
          <select name="year" aria-label="年份"><option value="">全部年份</option>{"".join(f"<option>{y}</option>" for y in every)}</select>
          <label class="chip"><input type="checkbox" name="now" value="1"><span>现在买得到</span></label>
          <label class="chip"><input type="checkbox" name="fav" value="1"><span>我的收藏</span></label>
        </div>
      </form>
      <div class="bar"><p class="count" role="status" data-count-text>共 {len(rows)} 款</p><button type="button" class="link" data-reset hidden>清空条件</button></div>
      <p class="order" data-tip-use hidden>符合条件的才列出来。一共有 {sorted_out} 款分好了用途，其他的规格没有特别符合哪一类。</p>
      <p class="order" data-tip-price hidden>只列出现在买得到、而且有官方价的手机。</p>
      <p class="order">{ORDER}</p>
      <p class="none" data-none-fav hidden>你还没有收藏手机。按手机旁边的爱心就会放到这里。</p>
      <p class="none" data-none hidden>没有符合的手机。可以少选一个条件，或者<a href="/search/?type=all" data-lib-search>到全站搜搜看</a>。</p>
      <div class="makers">{boxes}
      </div>
      <p class="fine">除了杰哥拍过的 {owned} 款，也列出 {len(extra)} 款现在买得到、只有规格资料的手机。年份是杰哥拍影片的年份，还没拍过的手机就是推出的年份。用途是按规格资料分的，不代表实测结果。要比较价格和规格，可以看<a href="/phones/">现在买得到的 {len(phones)} 款</a>。</p>
      <details class="fine"><summary>用途是怎样分的</summary><ul>{"".join(f"<li>{u}：{t}</li>" for u, t in USE_RULES.items())}</ul></details>
    </section>'''
    return shell("杰哥亲测手机库", f"BOJIO 杰哥拍过的 {owned} 款手机，可以按用途、预算、品牌和年份找。", "/library/", body, look="mist", now="/library/", crumbs=[("亲测手机库", "/library/")])


# 详细规格的分类和项目，顺序就是网页的顺序。library-details.json 只能用这些项目
DETAIL = {
    "屏幕": ["尺寸", "材质", "分辨率", "刷新率", "触控采样率", "亮度", "色深", "色域", "屏占比", "屏幕玻璃", "HDR", "调光", "外屏"],
    "后置镜头": ["主摄", "长焦", "第二长焦", "超广角", "微距", "其他镜头", "光学变焦", "电子变焦", "录像"],
    "前置镜头": ["自拍", "第二自拍", "录像"],
    "性能": ["处理器", "CPU", "GPU", "内存和容量", "内存规格", "储存卡", "散热", "系统"],
    "电池和充电": ["电池", "有线快充", "无线快充", "反向充电", "充电器"],
    "机身": ["尺寸", "重量", "边框", "背面", "颜色", "防水防尘", "耐用认证"],
    "声音": ["扬声器", "音效", "耳机孔", "麦克风"],
    "连接": ["网络", "SIM", "Wi-Fi", "蓝牙", "NFC", "USB", "红外遥控", "指纹"],
}


def detail_table(x, s, brand=""):
    """详细规格。官网规格页没写的项目，用已经核实的简单规格补；都没有就不列。"""
    d = {g: dict(v) for g, v in x["detail"].items()}
    old = s["specs"] if s else {}
    if s and s["area"] != x["area"]:
        old = {}
    for key, group, name in (("chip", "性能", "处理器"), ("protect", "机身", "防水防尘"), ("weight", "机身", "重量"), ("net", "连接", "网络")):
        if key in old and name not in d.get(group, {}):
            d.setdefault(group, {})[name] = spec(s, key, "g" if key == "weight" else "")
    # Apple 官网只写播放时间，不写 mAh；已经核实过容量的就一起列出
    cell = d.get("电池和充电", {}).get("电池", "")
    if s and "Apple" in brand and "mAh" not in cell and s["specs"].get("battery"):
        d.setdefault("电池和充电", {})["电池"] = "，".join(t for t in (spec(s, "battery", "mAh"), cell) if t)
    boxes = ""
    for group, names in DETAIL.items():
        rows = "".join(f'<tr><th scope="row">{n}</th><td>{e(d[group][n])}</td></tr>' for n in names if n in d.get(group, {}))
        if rows:
            boxes += f'<tbody><tr class="part"><th colspan="2" scope="rowgroup">{group}</th></tr>{rows}</tbody>'
    return (f'<h2 class="h-row">规格</h2><table class="specs full">{boxes}</table>'
            f'<p class="fine">{GLOBAL if x["area"] == "global" else LOCAL}{NOTE}</p>')


def sheet_table(s):
    """核实过的规格表。没有核实的就不放。"""
    if not s:
        return ""
    rows = "".join(f'<tr><th scope="row">{n}</th><td>{e(spec(s, k, u))}</td></tr>' for k, n, u in SPECS if spec(s, k, u))
    return (f'<h2 class="h-row">规格</h2><table class="specs"><tbody>{rows}</tbody></table>'
            f'<p class="fine">{GLOBAL if s["area"] == "global" else LOCAL}{NOTE}</p>')


def use_tags(x):
    """手机页：适合什么用途和依据，按一下看同类手机。"""
    rows = "".join(f'<li><a href="/library/?use={USE_ID[u]}">{u}</a><span>{e(t)}</span></li>' for u, t in x["uses"].items())
    return f'<h2 class="h-row">适合</h2><ul class="use-tags">{rows}</ul>' if rows else ""


def same_brand(x, same):
    near = [y for y in same if y["films"]] or same
    return f'<h2 class="h-row">其他 {e(x["brand"])} 手机</h2><ul class="lib-more">{"".join(f'<li><a href="/library/{y["id"]}/">{e(y["name"])}</a></li>' for y in near)}</ul>' if near else ""


def library_new(x, same):
    """market.json 里杰哥还没拍过的手机：只有规格资料，页面写明没拍过。"""
    year, month = x["release"].split("-")[:2]
    photo = (f'<figure class="official"><img src="/assets/phones/{e(x["image"])}.webp" alt="{e(x["name"])}" width="720" height="340"><figcaption>图片：<a href="{e(x["image_from"])}" {OUT}>{e(x["brand"])} 官方</a></figcaption></figure>' if x.get("image") else "")
    cost = f"上市价 RM{x['price']:,} 起，现在的价格可能不同。" if x.get("price") else ""
    body = f'''
    <article class="wrap page lib-page">
      <a href="/library/" class="back">返回手机库</a>
      <h1 class="h-section">{e(x["name"])}</h1>
      <p class="lead">杰哥还没拍过这款，这里只有规格资料。</p>{quick(x, True)}
      {photo}
      <p>{year} 年 {int(month)} 月推出。{cost}</p>
      {use_tags(x)}
      {(detail_table(x["detail"], x["sheet"], x["brand"]) if x.get("detail") else sheet_table(x["sheet"])) or '<p class="order">规格还在整理。</p>'}
      {same_brand(x, same)}
    </article>'''
    return shell(f'{x["name"]} 规格', f'{x["name"]}：{year} 年 {int(month)} 月推出，马来西亚版规格资料整理。', f"/library/{x['id']}/", body, look="mist",
                 crumbs=[("亲测手机库", "/library/"), (x["name"], f"/library/{x['id']}/")])


def library_phone(x, same, small):
    p, films = x["info"], x["films"]
    if not films:
        return library_new(x, same)
    old = datetime.now(MYT).date().toordinal() - datetime.fromisoformat(films[0]["d"]).toordinal() > 365
    note = '<p class="order">这是旧款。影片里的价格和优惠是当时的，现在可能已经不同。</p>' if old else ""
    facts = detail_table(x["detail"], x["sheet"], x["brand"]) if x.get("detail") else sheet_table(x["sheet"])
    if p:
        rows = "".join(f'<tr><th scope="row">{n}</th><td>{e(spec(p, k, u))}</td></tr>' for k, n, u in SPECS if spec(p, k, u))
        table = detail_table(x["detail"], None) if x.get("detail") else f'<h2 class="h-row">规格</h2><table class="specs"><tbody>{rows}</tbody></table>'
        facts = f'{table}<p><a href="/phones/{p["id"]}/" class="btn line">看价格和选购资料</a></p>'
    posts = f'<h2 class="h-row">相关贴文</h2><div class="c-grid">{"".join(map(news_card, x["posts"]))}</div>' if x["posts"] else ""
    others = same_brand(x, same)
    body = f'''
    <article class="wrap page lib-page">
      <a href="/library/" class="back">返回手机库</a>
      <h1 class="h-section">{e(x["name"])}</h1>
      <p class="lead">杰哥在 {years(x)} 年拍过 {len(films)} 条影片。</p>{quick(x, True)}{note}
      {use_tags(x)}
      <h2 class="h-row" id="films">杰哥的影片</h2>
      <div class="c-grid">{"".join(news_card(v, 3, n > 2) for n, v in enumerate(films))}
      </div>
      {facts}
      {posts}
      {others}
    </article>'''
    return shell(f'{x["name"]} 杰哥实测影片', f'{x["name"]}：杰哥在 {years(x)} 年拍的 {len(films)} 条影片。{films[0]["t"][:60]}', f"/library/{x['id']}/", body, look="mist",
                 crumbs=[("亲测手机库", "/library/"), (x["name"], f"/library/{x['id']}/")])


# ---------- 全部写出来 ----------

def build(library, phones, guides, deals, business, related, small, search):
    detail = load("library-details.json", {})
    detail = {**detail, **{x["info"]["id"]: x["detail"] for x in library if x["info"] and x.get("detail")}}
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
        pages[f"phones/{p['id']}/index.html"] = phone_page(p, related(p), small, detail.get(p["id"]))
    pages["library/index.html"] = library_page(library, phones)
    for n, x in enumerate(library):
        pages[f"library/{x['id']}/index.html"] = library_phone(x, [y for y in library if y["brand"] == x["brand"] and y is not x], small)
    for g in guides:
        pages[f"guides/{g['id']}/index.html"] = guide_page(g, phones)
    if deals:
        pages["deals/index.html"] = deals_page(deals)
    else:
        shutil.rmtree(ROOT / "deals", ignore_errors=True)
    for folder in ("phones", "guides", "library"):  # 已经拿掉的机型和专题，旧页面也删掉
        for old in (ROOT / folder).glob("*/index.html"):
            if old.relative_to(ROOT).as_posix() not in pages:
                shutil.rmtree(old.parent)
    for path, text in pages.items():
        write(path, text)
    places = ["/"] + sorted("/" + p.removesuffix("index.html") for p in pages if p.endswith("index.html"))
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url><loc>{SITE}{p}</loc></url>\n" for p in places) + "</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
