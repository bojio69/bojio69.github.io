"""列出手机库里还没有规格的手机，最近拍过的排前面。用法：python3 specs_todo.py [数量]"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(name, empty):
    path = ROOT / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def main():
    done, none = load("library-specs.json", {}), load("library-specs-none.json", {})
    rows = []
    for x in load("library.json", {})["phones"]:
        if x["id"] in done or x["id"] in none or "phone" in x:
            continue
        page = ROOT / "library" / x["id"] / "index.html"
        years = re.findall(r'<time datetime="(\d{4}-\d\d)', page.read_text(encoding="utf-8").split("相关贴文")[0]) if page.exists() else []
        rows.append((max(years, default=""), x["id"], x["name"]))
    rows.sort(reverse=True)
    new = [(x["release"], x["id"], x["name"]) for x in load("market.json", {"phones": []})["phones"] if x["id"] not in done and x["id"] not in none]
    print(f"其中杰哥拍过的 {len(rows)} 款，新机名单 {len(new)} 款")
    rows += sorted(new, reverse=True)
    print(f"还差 {len(rows)} 款，已有规格 {len(done)} 款，查不到 {len(none)} 款")
    alone = [x["id"] for x in load("market.json", {"phones": []})["phones"] if len(done.get(x["id"], {}).get("sources", [])) == 1]
    if alone:
        print(f"新机里只有一个来源、还没核对的 {len(alone)} 款：" + "、".join(alone))
    for when, code, name in rows[:int(sys.argv[1]) if len(sys.argv) > 1 else None]:
        print(when, code, name, sep="\t")


if __name__ == "__main__":
    main()
