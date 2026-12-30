"""检查手机、专题、优惠和商务资料。update.py 每次都会先检查，有错就保留旧网页。单独运行：python3 check_data.py"""
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

from pages import DETAIL

ROOT = Path(__file__).resolve().parent


def check():
    bad = []

    def read(name):
        try:
            return json.loads((ROOT / name).read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            bad.append(f"{name} 读不到或格式不对：{err}")
            return {}

    def when(where, text, kind=date):
        try:
            return kind.fromisoformat(text)
        except (TypeError, ValueError):
            bad.append(f"{where}：日期不对 {text!r}")

    def link(where, url, need=True):
        if (need or url) and not re.match(r"https://[\w.-]+/\S+$", url or ""):
            bad.append(f"{where}：网址是空的或不对 {url!r}")

    data = read("phones.json")
    phones, uses = data.get("phones", []), data.get("uses", [])
    ids = [p.get("id") for p in phones]
    bad += [f"手机编号重复：{i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for p in phones:
        where = f"手机 {p.get('id')}"
        lost = [k for k in ("id", "image", "brand", "name", "ram", "storage", "price", "price_checked", "uses", "pitch", "note", "specs") if k not in p]
        if lost:
            bad.append(f"{where}：缺少 {'、'.join(lost)}")
            continue
        if not re.fullmatch(r"[a-z0-9-]+", p["id"]):
            bad.append(f"{where}：编号只能用小写英文、数字和连字符")
        if p["price"] is not None and (not isinstance(p["price"], (int, float)) or not 100 <= p["price"] <= 20000):
            bad.append(f"{where}：价格不正常 {p['price']!r}（不知道就写 null）")
        if (d := when(where, p["price_checked"])) and d > date.today():
            bad.append(f"{where}：查价日期在未来")
        bad += [f"{where}：没有「{u}」这个用途，或没写依据" for u, x in p["uses"].items() if u not in uses or not x]
        link(where, p.get("link"), need=False)
        link(where, p.get("video"), need=False)
        for k, t in p.get("tested", {}).items():
            if not t.get("value") or not t.get("how"):
                bad.append(f"{where}：实测 {k} 要写数值和测试条件")
    shelf = read("library.json").get("phones", [])
    codes = [x.get("id") for x in shelf]
    bad += [f"手机库编号重复：{i}" for i in sorted({i for i in codes if codes.count(i) > 1}, key=str)]
    for x in shelf:
        if not (re.fullmatch(r"[a-z0-9-]+", x.get("id") or "") and x.get("brand") and x.get("name")):
            bad.append(f"手机库 {x.get('id')}：要有 id（小写英文、数字、连字符）、brand 和 name")
        if x.get("phone") and x["phone"] not in ids:
            bad.append(f"手机库 {x.get('id')}：phones.json 里没有 {x['phone']}")
    for x in read("market.json").get("phones", []):
        where = f"新机名单 {x.get('id')}"
        if not (re.fullmatch(r"[a-z0-9-]+", x.get("id") or "") and x.get("brand") and x.get("name")):
            bad.append(f"{where}：要有 id（小写英文、数字、连字符）、brand 和 name")
        if x.get("id") in codes or x.get("id") in ids:
            bad.append(f"{where}：编号重复，或者杰哥已经拍过")
        if not re.fullmatch(r"20(2[2-9]|[3-9]\d)-(0[1-9]|1[0-2])", x.get("release") or ""):
            bad.append(f"{where}：release 要写推出的年月，例如 2025-09，从 2022 年起")
        if "price" in x and not (isinstance(x["price"], int) and x["price"] > 0):
            bad.append(f"{where}：price 是马来西亚上市价（RM），要写整数")
        if not x.get("source"):
            bad.append(f"{where}：要有 source，证明有在卖")
        else:
            link(where, x["source"])
        when(where, x.get("added"))
        if x.get("image"):
            if x["image"] != "new-" + str(x.get("id")) or not (ROOT / "assets" / "phones" / f"{x['image']}.webp").exists():
                bad.append(f"{where}：image 要写 new-加编号，图片放在 assets/phones/")
            link(f"{where} 的官方图来源", x.get("image_from"))
        codes.append(x.get("id"))
    named = [re.sub(r"\s+|5g$", "", x["name"].lower()) for x in [*shelf, *read("market.json").get("phones", [])] if x.get("name")]
    bad += [f"手机库同一款写了两次：{n}" for n in sorted({n for n in named if named.count(n) > 1})]
    for i, s in read("library-specs.json").items():
        if i not in codes:
            bad.append(f"手机库规格 {i}：library.json 和 market.json 里都没有这款")
        if not s.get("specs") or not s.get("sources"):
            bad.append(f"手机库规格 {i}：要有 specs 和 sources")
        if s.get("area") not in ("my", "global"):
            bad.append(f"手机库规格 {i}：area 要写 my（马来西亚版）或 global（国际版）")
        for u in s.get("sources", []):
            link(f"手机库规格 {i}", u)
        when(f"手机库规格 {i}", s.get("checked"))
    for i, x in read("library-details.json").items():
        where = f"详细规格 {i}"
        if i not in codes and i not in ids:
            bad.append(f"{where}：手机库里没有这款")
        if x.get("area") not in ("my", "global") or not x.get("sources"):
            bad.append(f"{where}：要有 sources，area 写 my 或 global")
        for g, d in x.get("detail", {}).items():
            odd = [n for n in d if n not in DETAIL.get(g, [])]
            if g not in DETAIL or odd:
                bad.append(f"{where}：没有「{g}」分类，或不能用这些项目：{odd}")
            if any(not isinstance(t, str) or not t.strip() for t in d.values()):
                bad.append(f"{where}：{g} 的内容要写成文字，不能空白")
        for u in x.get("sources", []):
            link(where, u)
        when(where, x.get("checked"))
    names = [g.get("id") for g in read("guides.json").get("guides", [])]
    bad += [f"专题编号重复：{i}" for i in sorted({i for i in names if names.count(i) > 1})]
    for g in read("guides.json").get("guides", []):
        bad += [f"专题 {g['id']}：没有「{u}」这个用途" for u in [*g.get("any", []), g.get("use")] if u and u not in uses]
    seen = set()
    for d in read("deals.json").get("deals", []):
        where = f"优惠 {d.get('id')}"
        lost = [k for k in ("id", "name", "version", "platform", "price", "checked", "until", "source", "url") if not d.get(k)]
        if lost:
            bad.append(f"{where}：缺少 {'、'.join(lost)}")
            continue
        if d["id"] in seen:
            bad.append(f"{where}：编号重复")
        seen.add(d["id"])
        end = when(where, d["until"], datetime)
        if end and not end.tzinfo:
            bad.append(f"{where}：截止时间要写时区，例如 2027-01-05T23:59:00+08:00")
        when(where, d["checked"])
        if not 1 <= d["price"] <= 20000 or (d.get("was") and d["was"] < d["price"]):
            bad.append(f"{where}：价格不正常，活动价不能比参考原价高")
        if d.get("phone") and d["phone"] not in ids:
            bad.append(f"{where}：找不到手机 {d['phone']}")
        link(where, d["url"])
    for x in read("featured.json").get("list", []):
        if not x.get("id"):
            bad.append("featured.json：每条都要有 id")
        if x.get("until"):
            when(f"主打 {x.get('id')}", x["until"])
        box = x.get("crop")
        if box and not (len(box) == 4 and all(isinstance(n, (int, float)) and 0 <= n <= 1 for n in box) and box[0] < box[2] and box[1] < box[3]):
            bad.append(f"主打 {x.get('id')}：crop 要写成 [左, 上, 右, 下]，数字在 0 到 1 之间")
    b = read("business.json")
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", b.get("as_of", "")):
        bad.append("business.json：as_of 要写成 2026-03 这样")
    if any(not isinstance(n, int) or n <= 0 for _, n in [*b.get("followers", []), *b.get("views_30d", [])]):
        bad.append("business.json：粉丝和观看数要写整数")
    return bad


if __name__ == "__main__":
    problems = check()
    print("\n".join(problems) or "资料没有问题")
    sys.exit(bool(problems))
