"""列出还没有详细规格的手机。先列杰哥拍过的，再列其他，都是新的排前面。用法：python3 details_todo.py [数量]"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(name, empty):
    path = ROOT / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def main():
    done, none, short = load("library-details.json", {}), load("library-details-none.json", {}), load("library-specs-none.json", {})
    rows = []
    for x in load("library.json", {})["phones"]:
        if x["id"] in done or x["id"] in none or x["id"] in short:
            continue
        page = ROOT / "library" / x["id"] / "index.html"
        years = re.findall(r'<time datetime="(\d{4}-\d\d)', page.read_text(encoding="utf-8").split("相关贴文")[0]) if page.exists() else []
        rows.append((1, max(years, default=""), x["id"], x["name"], ""))
    used = {x.get("phone", x["id"]) for x in load("library.json", {})["phones"]}
    for x in load("phones.json", {})["phones"]:
        if x["id"] not in used and x["id"] not in done and x["id"] not in none:
            rows.append((1, "2026", x["id"], x["name"], ""))
    for x in load("market.json", {"phones": []})["phones"]:
        if x["id"] not in done and x["id"] not in none:
            rows.append((0, x["release"], x["id"], x["name"], x.get("image_from", "")))
    rows.sort(reverse=True)
    mine = sum(r[0] for r in rows)
    print(f"还差 {len(rows)} 款（杰哥拍过的 {mine}，其他 {len(rows) - mine}），已有 {len(done)} 款，查不到 {len(none)} 款")
    for _, when, code, name, url in rows[:int(sys.argv[1]) if len(sys.argv) > 1 else None]:
        print(when, code, name, url, sep="\t")


if __name__ == "__main__":
    main()
