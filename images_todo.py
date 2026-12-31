"""列出还没有官方图的新机，附上查过的官网网址。用法：python3 images_todo.py [数量]"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(name, empty):
    path = ROOT / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def main():
    none, details = load("library-images-none.json", {}), load("library-details.json", {})
    rows = [x for x in load("market.json", {"phones": []})["phones"] if "image" not in x and x["id"] not in none]
    rows.sort(key=lambda x: (x["brand"] not in ("Samsung", "HUAWEI"), x["brand"], x["release"]), reverse=False)
    print(f"还差 {len(rows)} 张官方图，找过没有的 {len(none)} 款")
    for x in rows[:int(sys.argv[1]) if len(sys.argv) > 1 else None]:
        urls = [u for u in details.get(x["id"], {}).get("sources", []) if not re.search(r"technave|lowyat|soyacincau|gsmarena|wikipedia|newswav", u)]
        print(x["release"], x["id"], x["name"], *urls, sep="\t")


if __name__ == "__main__":
    main()
