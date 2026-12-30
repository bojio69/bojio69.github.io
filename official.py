"""读品牌官网的规格页，只印出文字。用法：python3 official.py 网址 [网址…]
网站设置不允许的网址会显示 000，不要用其他方法绕过去。"""
import html
import re
import subprocess
import sys

START = re.compile(r"(?im)^(specs|specifications|tech specs|colou?rs?|finish|dimensions.*|size and weight|basic|display|processor|chipset)$")


def read(url):
    out = subprocess.run(["curl", "-sL", "-m", "40", "-A", "Mozilla/5.0 (X11; Linux x86_64) Chrome/140", "-w", "\n%{http_code} %{url_effective}", url],
                         capture_output=True, text=True, errors="ignore").stdout
    body, _, tail = out.rpartition("\n")
    body = re.sub(r"<(script|style|noscript|svg)\b.*?</\1>", " ", body, flags=re.S)
    body = re.sub(r'<[^>]*\bdata-value="([^"]+)"[^>]*>', r"\n\1\n", body)  # HONOR 把数值放在属性里
    text = re.sub(r"\s*\n\s*", "\n", html.unescape(re.sub(r"<[^>]+>", "\n", body)))
    hit = START.search(text)
    text = "\n".join(t for t in text[hit.start() if hit else 0:].split("\n") if not t.startswith("*"))
    return tail, text[:7000]


if __name__ == "__main__":
    for u in sys.argv[1:]:
        tail, text = read(u)
        print("=====", tail)
        print(text)
