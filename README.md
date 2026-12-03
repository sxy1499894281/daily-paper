# Daily Paper · 个人每日论文推荐与跨 Agent Skill 仓库

一个**可迁移到任意 Agent（Antigravity / Codex / Claude Code / Cursor / GitHub Actions）**的个人每日论文推荐与书架系统。你的主题配置、喜好样板论文（Seed Papers）、跨主题品味画像、阅读反馈、历史归档和确定性工具脚本全部沉淀在同一个 Git 仓库里，一次维护，处处生效。

## 核心特点

- **Repo 即 Skill**：根目录提供标准 [SKILL.md](SKILL.md)，挂载到任意支持 Skill 的 Agent 即可按同一套标准完成每日抓取、一手核验、导读撰写与书架构建。
- **支持按喜好的 Seed 论文定制推荐（Taste Calibration）**：
  - 你可以随时丢给 Agent 几篇你特别喜欢的代表论文（arXiv ID / 链接 / 本地 PDF）和研究方向描述；
  - 一篇论文允许同时横跨多个主题，系统会核验原文、拆解关注点并反推出多条**跨主题黄金交叉带（`cross_topic_sweet_spots`）**写入 [profile/taste.json](profile/taste.json)；
  - 每日采集脚本 [scripts/fetch_candidates.py](scripts/fetch_candidates.py) 会自动对照你的 `seed_papers` 与交叉带计算贴合度（`taste_score`），把命中靶心的跨主题新作优先排到 `deep` 深度精读和当日首推（`lead`）。
- **70/30 反信息茧房（主线深挖 + 前沿破圈）**：
  - 为了避免只推种子论文周边导致视野变窄，系统内置了 `exploration_policy`：约 **70%** 围绕你的核心主线与种子论文深挖，约 **30%** 主动脱离种子论文做跨方向扩展；
  - 专门设置 **`前沿破圈`（Frontier Radar）** 栏目，自动从 Hugging Face Daily Papers 高赞榜与全领域前沿新作中挑出当下最热门的新范式与技术报告，并支持在书架顶部一键筛选 `破圈前沿`。
- **宽进严标、大白话导读优先**：
  - 不因新作刚发、尚无引用就激进漏杀，用 **`deep` 精读 / `scan` 速览** 两级深度和客观工程标签（`open-env`、`open-code`、`online-rl`、`verifiable-reward`、`real-eval`、`offline-only`、`frontier-explore` 等）帮读者 3 秒自筛；
  - 强制要求导读用清晰易懂的日常白话讲清“遇到什么麻烦 + 怎么巧解 / 测出什么反直觉结果”，把跨领域术语留在后面的摘要与方法论里。
- **零依赖确定性工具链与平台解耦**：
  - `scripts/` 仅使用 Python 3.9+ 标准库，把 arXiv + Hugging Face Daily Papers 候选拉取、Semantic Scholar / OpenAlex 双源引用与 GitHub Star 补齐、Schema 与跨期去重校验、单文件 HTML 书架渲染全部脚本化；
  - 每日归档沉淀在 `issues/YYYY-MM-DD.json`，既天然作为跨期去重数据库，也能渲染成独立静态网页 `dist/index.html`，自行部署到 GitHub Pages 或任意静态托管平台（不绑定任何特定内部平台）。

## 目录结构

| 路径 | 用途 |
| --- | --- |
| [SKILL.md](SKILL.md) | 跨 Agent 通用 Skill 入口、6 步执行流与 Seed 论文调优子流程 |
| [profile/taste.json](profile/taste.json) | 个人研究北极星、喜好的 Seed 论文库、跨主题黄金交叉带与 70/30 破圈策略 |
| [profile/topics.json](profile/topics.json) | 追踪主题（Tier 1/2 分级）、每日目标篇数、检索词、锚点与排除边界 |
| [profile/watchlist.json](profile/watchlist.json) | 重点关注 Benchmark、已有论文库锚点与工程价值信号标签 |
| [profile/feedback.jsonl](profile/feedback.jsonl) | 个人阅读反馈日志（持续校准推荐权重） |
| [docs/editorial-policy.md](docs/editorial-policy.md) | 编辑策略 v1.1：高召回追踪、大白话导读规范、证据要求与热度 v1 公式 |
| [docs/agent-contract.md](docs/agent-contract.md) | Agent 接入契约 v1.1：流程、校验、幂等发布与旧书架兼容适配 |
| [schema/issue.schema.json](schema/issue.schema.json) | 日报 JSON Schema v1.1（向下兼容 v1.0） |
| [scripts/fetch_candidates.py](scripts/fetch_candidates.py) | 抓取 arXiv + HF Daily Papers 候选、按 `taste.json` 打分、补齐热度并去重 |
| [scripts/validate_issue.py](scripts/validate_issue.py) | 校验 Schema、栏目一致性、跨期去重、日期与 lane 规则及导读话术检查 |
| [scripts/render_bookshelf.py](scripts/render_bookshelf.py) | 将 `issues/*.json` 渲染为可搜索/可筛选/可收藏的单文件 HTML 书架 |
| [publishers/README.md](publishers/README.md) | GitHub Pages、本地预览、任意静态托管与旧格式导出指南 |
| `issues/` | 历期真实日报 JSON 归档（`YYYY-MM-DD.json`） |

## 如何使用你的 Seed 论文调整推荐偏好

只需在任意挂载了本 Skill 的 Agent 里直接发一段话，例如：

> “根据这几篇文章调整一下我的每日推荐偏好：`MobileGym`、`Trace2World`、`Code2World`、`ApprenticeBench`，我重点做虚拟环境和数字世界模型，同时每天也想看点其他方向的前沿热门。”

Agent 会自动执行 [SKILL.md](SKILL.md) 中的 **Taste Calibration** 流程：
1. 核验每篇 Seed 论文的一手标题、摘要与核心方法；
2. 识别每篇论文横跨的多个主题，总结并更新 [profile/taste.json](profile/taste.json) 中的 `seed_papers` 与 `cross_topic_sweet_spots`；
3. 同步补充 [profile/topics.json](profile/topics.json) 的检索词/锚点与 [profile/watchlist.json](profile/watchlist.json) 的重点基准；
4. 后续每日抓取与定时任务自动按最新品味画像打分与排序。

## 快速迁移到任意 Agent

```bash
# 1. 克隆你的仓库
git clone <your-repo-url> daily-paper

# 2. 按需软链到对应 Agent 的 skills 目录（以 Antigravity / Claude Code 为例）
ln -s /path/to/daily-paper ~/.gemini/config/skills/daily-paper
# 或 ~/.claude/skills/daily-paper
```

## 本地验证与部署

```bash
# 校验示例日报
python3 scripts/validate_issue.py examples/issue.json

# 渲染全部历史期号为本地单文件书架 HTML
python3 scripts/render_bookshelf.py --issues-dir issues --output dist/index.html

# 抓取最近 14 天真实候选论文并按 profile/taste.json 打分
python3 scripts/fetch_candidates.py --days 14 --output /tmp/candidates.json
```

如需在线阅读，可在自己的 GitHub 仓库开启 **Settings → Pages → Source: GitHub Actions**，仓库已内置 `.github/workflows/deploy-pages.yml`，每次向 `main` 推送新的 `issues/YYYY-MM-DD.json` 后会自动校验、渲染并部署到你自己的 GitHub Pages 地址；也可以直接将 `dist/index.html` 本地打开或托管到任意静态站点服务（详见 [publishers/README.md](publishers/README.md)）。
