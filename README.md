# BOJIO 杰哥 官网

https://bojio69.github.io

- `index.html` 是网页。视频、贴文和手机推荐三区由 `update.py` 自动写入，不用手动改。
- `content.json` 是每个视频和贴文的标题、介绍和产品链接。
- `ranking.json` 是手机推荐的内容，图片在 `assets/phones/`。
- `.github/workflows/update.yml` 每半小时检查一次新视频和新贴文，然后发布。
- 权杖只放在 GitHub 的 Secrets 里，不要写进任何文件。
- `fonts/title.woff2` 是标题字体的精简版（得意黑，只含标题用到的字）。标题要用新的字时，从 `src/fonts/` 的完整版重新精简。
