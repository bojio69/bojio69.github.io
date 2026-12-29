"""标题用了新的字之后运行一次：python3 tools/font.py（需要 pip install fonttools brotli）"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
text = set("BOJIO 杰哥" + "".join(map(chr, range(32, 127))) + "万+–")
for page in ROOT.rglob("*.html"):
    if "node_modules" not in page.parts:
        for x in re.findall(r'class="(?:h-section|big)"[^>]*>(.*?)</', page.read_text(encoding="utf-8")):
            text |= set(x)
subprocess.run(["pyftsubset", ROOT / "src/fonts/SmileySans-Oblique.woff2", f"--text={''.join(sorted(text))}", "--flavor=woff2",
                "--layout-features=*", f"--output-file={ROOT / 'fonts/title.woff2'}"], check=True)
print(f"完成，共 {len(text)} 个字")
