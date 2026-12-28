"""检查 content.json：python3 check_content.py（和上一次提交的版本比较）"""
import json
import re
import subprocess
import sys

load = lambda f: json.load(open(f, encoding="utf-8"))
new = load("content.json")
old = json.loads(subprocess.run(["git", "show", "HEAD:content.json"], capture_output=True, check=True).stdout)
raw = {x["id"]: (x.get("title", "") + "\n" + x["raw"], "post" if f == "posts.json" else "video")
       for f in ("videos.json", "posts.json") for x in load(f)}
bad = [f"{i}：原有内容被改动或删除" for i in old if new.get(i) != old[i]]
for i in new.keys() - old.keys():
    if i not in raw:
        bad.append(f"{i}：找不到这个编号")
        continue
    text, item = raw[i][0], new[i]
    if set(item) != {"title", "summary", "products"} or not item["title"] or not item["summary"]:
        bad.append(f"{i}：要有 title、summary、products")
        continue
    links = re.findall(r"https?://[!-;=?-~]+", text)
    for p in item["products"]:
        if set(p) != {"name", "url", "store"} or p["store"] not in ("Shopee", "Lazada"):
            bad.append(f"{i}：产品格式不对 {p}")
        elif p["url"] not in [u.rstrip(".,;!*'") for u in links]:
            bad.append(f"{i}：网址不在原文里 {p['url']}")
    plain = text.replace(",", "")
    for n in re.findall(r"\d+(?:\.\d+)?", (item["title"] + item["summary"]).replace(",", "")):
        if n not in plain:
            bad.append(f"{i}：数字 {n} 不在原文里，请确认")
    if re.search(r"https?://|#\S|[\U0001F300-\U0001FAFF]", item["summary"]):
        bad.append(f"{i}：内容里不要网址、hashtag 或表情符号")
print("\n".join(bad) or f"通过，新增 {len(new.keys() - old.keys())} 个")
sys.exit(bool(bad))
