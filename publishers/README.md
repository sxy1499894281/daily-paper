# 发布适配器说明（`publishers/`）

本仓库将**内容生产（`issues/YYYY-MM-DD.json`）**与**网页发布**完全解耦。所有历史日报均归档在仓库的 `issues/` 目录下，可通过 `scripts/render_bookshelf.py` 一键渲染成独立单文件 HTML 书架页 `dist/index.html`，再按需部署到任意静态托管平台。

## 方案 A：GitHub Pages（推荐，自动构建部署）

仓库已预置 `.github/workflows/deploy-pages.yml`（采用官方 `build` → `deploy` 双阶段流程）：
1. 在你自己的 GitHub 仓库开启 **Settings → Pages → Source: GitHub Actions**；
2. 每次提交新的 `issues/YYYY-MM-DD.json` 到 `main`，GitHub Actions 会自动校验并渲染部署最新书架主页，全部历史期号均可站内切换。

## 方案 B：本地阅读或任意静态托管（Cloudflare Pages / Vercel / Netlify / 自建服务）

直接生成零依赖的单文件 HTML：

```bash
python3 scripts/render_bookshelf.py --issues-dir issues --output dist/index.html
```

生成的 `dist/index.html` 包含全部样式、交互脚本与历史期号数据，可直接双击在本地浏览器打开，或上传到 Cloudflare Pages / Vercel / Netlify / 任意静态文件服务器托管。

## 方案 C：兼容旧书架 JSON 格式导出

如需导出为简化版旧书架结构，可运行：

```bash
python3 scripts/render_bookshelf.py --export-legacy issues/YYYY-MM-DD.json --output /tmp/legacy-issue.json
```

输出严格符合 `docs/agent-contract.md` 中定义的旧书架 JSON 映射格式。
