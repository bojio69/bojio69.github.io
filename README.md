# BOJIO 杰哥 官网

https://bojio69.github.io

怎样加手机、改数字、放优惠、发布和回滚，看 [维护说明.md](维护说明.md)。

- `index.html`：首页。标记之间的内容由 `update.py` 自动写入，不要手动改。
- `pages.py`：其他页面的模板。`js/site.js`：搜索、筛选、对比等互动。`src/input.css`：样式。
- `phones.json`、`guides.json`、`deals.json`、`business.json`、`titles.json`、`featured.json`：可以手动改的资料。
- `content.json`：每个影片和贴文的标题、介绍和产品链接。
- `search-index.json`、`search-text.json` 和 `phones/`、`search/` 等文件夹：程序生成，不要手动改。
- 权杖只放在 GitHub 的 Secrets 里，不要写进任何文件。
