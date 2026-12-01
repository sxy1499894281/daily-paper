# 个人偏好配置说明（`profile/`）

本目录是整个日报系统的**个人喜好单一事实源**，与具体 Agent、模型和发布平台完全解耦。修改本目录并推送到 Git 后，所有接入本仓库的 Agent 都会立即按最新偏好工作。

## 文件职责

- [taste.json](taste.json)：**研究品味与样板论文画像**——记录你的研究北极星愿景、多主题样板论文（每篇标明命中的多个主题与你看重的切面）以及「跨主题黄金交叉带」加权规则。采集脚本与 Agent 会用它把跨多主题的“天菜论文”优先浮到前面。
- [topics.json](topics.json)：8 个主题清单、优先级分级（`tier1` 核心主线 vs `tier2` 雷达追踪）、高召回追踪原则、各主题锚点论文、arXiv 检索词、硬排除边界与标签体系。
- [watchlist.json](watchlist.json)：你重点关注的 Benchmark、已有精读论文锚点库、arXiv 分类和工程价值标签字典。
- [feedback.jsonl](feedback.jsonl)：你的个人阅读反馈日志（每行一条 JSON）。Agent 每次选稿和决定 `deep` / `scan` 档位前都会先读取它。

## 如何喂样板论文调偏好

只要向任意接入本仓库的 Agent 丢几篇你喜欢的文章（arXiv 链接、标题或本地 PDF），告诉它「按这几篇文章帮我更新推荐偏好」即可——Agent 会按 `SKILL.md` 中的**「喂样板论文调偏好（Taste Calibration）」**子流程自动拆解多主题切面、更新 `taste.json` 与 `topics.json` 并推送生效。

## 如何记录阅读反馈

向 `profile/feedback.jsonl` 追加一行 JSON 即可（也可直接在书架网页点 ☆ 收藏后点页脚「复制收藏反馈 JSONL」粘贴进来）：

```json
{"date": "2026-11-26", "paper_id": "arxiv:2610.12611", "title": "SoftwareGym", "verdict": "liked", "note": "自动合成可验证软件环境，非常贴合我关心的方向"}
```

建议的 `verdict` 取值：`liked` / `deep_read` / `skipped` / `off_topic`。
