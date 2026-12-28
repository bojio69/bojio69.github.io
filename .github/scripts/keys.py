"""把 GitHub Secrets 里的权杖存成 update.py 要读的文件。绝不显示内容。"""
import json
import os
from pathlib import Path

folder = Path.home() / ".config" / "bojio"
folder.mkdir(parents=True, exist_ok=True, mode=0o700)
for name, file, need in (("FACEBOOK_JSON", "facebook.json", ("page_id", "token")),
                         ("YOUTUBE_KEY", "youtube.json", ("key",))):
    text = os.environ.get(name, "").strip()
    if not text:
        print(f"{name}：还没设定")
        continue
    if name == "YOUTUBE_KEY" and '"' not in text:  # 直接贴金钥就可以
        text = json.dumps({"key": text})
    # 复制时常会漏掉头尾的括号，或在中间多出换行
    text = "{" * (not text.startswith("{")) + text.rstrip(",") + "}" * (not text.endswith("}"))
    try:
        data = json.loads(text, strict=False)
        data = {k: "".join(v.split()) if k in need and isinstance(v, str) else v for k, v in data.items()}
        missing = [k for k in need if not data.get(k)]
    except ValueError:
        print(f"::error::{name} 的内容不完整，请重新复制整段")
        continue
    if missing:
        print(f"::error::{name} 少了 {'、'.join(missing)}，请重新复制整段")
        continue
    path = folder / file
    path.write_text(json.dumps(data), encoding="utf-8")
    path.chmod(0o600)
    print(f"{name}：可以用")
