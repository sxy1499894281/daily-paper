---
name: daily-paper
description: Portable daily paper curation, verification, and bookshelf publishing skill. Use when generating a daily paper digest, updating user research preferences or reading feedback, validating a daily issue JSON, or rendering/publishing the daily paper bookshelf across any agent (Antigravity, Codex, Claude Code, Cursor, or CI).
---

# Daily Paper · 跨 Agent 每日论文推荐与书架系统

本仓库本身就是一个可移植的 **Repo-as-a-Skill**：所有主题偏好、关注基准、阅读反馈、编辑规则、数据契约、采集/校验/渲染脚本和历史归档都在同一个 Git 仓库中。任何支持 `SKILL.md` 的 Agent 或定时任务只需挂载本仓库，即可按同一套标准运行。

## 核心原则（必读）

1. **宽进严标、导读优先（高召回新作追踪）**：
   - 不要因为新论文尚未沉淀或“看起来不够突破”就激进拒稿。近期贴题新作应尽量收录，通过**1–2 句说人话的大白话导读**和**透明标签（`tags`）**让读者一眼决定是否点开深读，把最终取舍权交给读者。
   - 仅排除明显跑题的内容（如金融 RSI、无代码参与的纯文生图/文生视频、毫无技术细节的纯营销帖）。
2. **导读必须说人话（零专业门槛硬规范）**：
   - 导读不是“浓缩版摘要”，而是**像聪明同行口头聊天一样，用 2 句大白话让人 3 秒看懂这文章在干嘛、跟我有什么关系**。
   - **怎么写**：第 1 句用生活或日常工程画面讲清遇到了什么麻烦；第 2 句用直白的话讲清作者怎么巧解的，或者测出了什么反直觉结果。遇到跨学科专有名词（如工业叶轮、PDE、电子病历、密码学、EDA 等）必须翻译成通俗意象。
   - **明确禁止**：
     - 禁止八股套话起手（如「针对……痛点，提出……框架」「为了解决……问题」「直击……顽疾」「直指……」「走出……假设」）；
     - 禁止硬核翻译腔（如「代理驱动」→ 写“AI 助手/智能体”、「外框」→ 写“运行框架”、「非平稳演化」→ 写“偏好随时间变化”、「反演」→ 写“拆回参数”）；
     - 禁止在导读里无解释地砸冷门术语或生僻缩写（如 `各向异性 PDE`、`GPC`、`IDM/FDM`、`EIA`、`CRIU`、`右删失`、`证据闭包`），也不要堆砌长定语从句；技术细节全部留给 `方法论` 和 `实验结果`。
   - **正反示例**：
     - ❌ 坏导读：「针对旋转流体机械叶轮 CAD 建模流程碎片化、难以按设计意图编辑的痛点，提出代理驱动的参数化 CAD 框架 VaneCraft：用统一解析表达 + 各向异性 PDE 生成叶片曲面，并通过几何参数修正（GPC）支持从现有 CAD 反演与交互编辑。」
     - ✅ 好导读：「像飞机涡轮、水泵里那种弯曲复杂的金属叶片，不同型号画 3D 图纸的流程五花八门，设计师想靠一句话改尺寸很难。VaneCraft 给这类叶片建了一套通用的参数模板，让 AI 听懂修改意图后直接调参数生成光滑曲面，还能把现成 3D 图纸拆回参数继续对话修改。」
     - ✅ 好导读：「画得像的图表不一定好用——比如鼠标移过去，弹框可能显示了另一条数据。ChartInt 专门检查 AI 写出的图表代码在真实交互下对不对，测出来很多模型静态画得挺像，一动就露馅。」
2. **两级阅读深度（`reading_tier`）**：
   - `deep`（深度精读）：核心主线高贴题、方法扎实、开源环境/代码/数据、真实在线评测、或高热老作/获奖作。写足方法机制、实验条件与局限对比。
   - `scan`（新作速览）：其他贴题近期新作。保持完整结构化字段，重点把 `intro`（白话导读）和 `tags` 写清，帮助读者 5 秒判断值不值得细看。
3. **一手证据、绝不脑补**：
   - 标题、作者、日期、方法、实验数字、热度必须核验一手来源（arXiv / OpenReview / 论文集 / 官方项目页 / OpenAlex / HF Papers / GitHub）。查不到就明说，缺项不算 0。
4. **偏好配置化与反馈闭环**：
   - 每次运行前必须读取 `profile/taste.json`、`profile/topics.json`、`profile/watchlist.json` 和 `profile/feedback.jsonl`；永远以 `profile/` 中的最新配置为准，不要凭记忆假设主题列表或偏好权重。
   - **Benchmark 论文全方向一等优先（大厂常测 Bench & 社区通用新标尺）**：读者对评测基准类论文有广泛且强烈的兴趣。凡是 **Anthropic（Claude）/ OpenAI（GPT）/ Google（Gemini）等前沿大厂系统卡与发版报告常测、全行业广泛使用的权威 Benchmark**（含升级版与深度剖析，如 OSWorld / OSWorld 2.0、SWE-bench Verified / Pro / SWE-Lancer、Terminal-Bench、BrowseComp、TAU-bench / τ²-bench、Vending-Bench、GAIA、WebArena、AndroidWorld、PaperBench、MLE-bench、Cybench、ARC-AGI-2、HLE、LiveCodeBench、BFCL 等），或在各主线（CUA、Coding、GUI、World Model、Personal Agent、多模态编程、社会仿真、通用推理等）中拿 Claude / GPT 旗舰做系统横评的高价值新 Benchmark，一律优先置顶归入 `deep` 精读并打上 `benchmark` / `frontier-bench` 标签；高热老作轨也优先补齐尚未收录过的业内必测标杆 Bench。注意全方向均衡覆盖，不要偏科某一类细分 Bench（如只推 Code→Video）。
   - **跨主题黄金交叉带加权与反信息茧房（70/30 平衡）**：一篇文章常同时涉及多个主题。凡是命中 `profile/taste.json` 中 `cross_topic_sweet_spots`（特别是跨 2 个及以上主题）或直接呼应 `seed_papers` 痛点的论文，优先归入 `deep` 深度精读，并作为今日首推（`lead`）重点候选；**但绝不能只推种子论文周边**——严格执行 `profile/taste.json` 中的 `exploration_policy`（约 70% 主线靶心 + 30% 脱离种子论文的前沿扩展）：
     - 在前 9 个核心主题内，每栏尽量保留 1–2 篇非种子脉络的新范式或高热度工作（可打 `frontier-explore` 标签）；
     - 每天必须填充第 10 栏 **`前沿破圈`（Frontier Radar）**，专门收录 4–7 篇脱离 11 篇种子论文与前 9 个方向、当前 AI 社区最热门或正在兴起的前沿工作（优先 Hugging Face Daily Papers 高赞榜与重磅开源技术报告）。

## 标准执行流程（6 步）

> 所有命令均以本仓库根目录为工作目录，且零第三方 Python 依赖（Python 3.9+ 标准库即可运行）。

### Step 1：同步仓库、确定北京时间日期并加载偏好与历史

- 先执行 `git pull --rebase origin main`，确保拉取最新的个人偏好与阅读反馈。
- 显式确定目标日期 `YYYY-MM-DD`（北京时间 `Asia/Shanghai`，不要依赖机器默认时区）。
- 读取：
  - `profile/taste.json`（研究北极星、多主题样板论文与 5 条跨主题黄金交叉带）
  - `profile/topics.json`（主题、Tier 优先级、锚点、检索词、排除边界）
  - `profile/watchlist.json`（重点 Benchmark、已有论文库锚点、工程信号标签）
  - `profile/feedback.jsonl`（历史用户反馈，用于微调排序与 `deep`/`scan` 归类）
  - `docs/editorial-policy.md` 与 `docs/agent-contract.md`

### Step 2：运行确定性候选采集脚本

```bash
python3 scripts/fetch_candidates.py --date YYYY-MM-DD --days 14 --max-per-query 6 --hf-days 3 --enrich-limit 35 --output /tmp/daily-paper-candidates-YYYY-MM-DD.json
```

脚本会自动：
- 扫描 `issues/*.json` 建立历期去重索引；
- 抓取 arXiv 最新论文 + Hugging Face Daily Papers；
- 尝试补齐 OpenAlex 引用数与官方 GitHub 仓库 Star 数；
- 输出按主题初步召回的候选列表（含 `already_archived` 标记）。

### Step 3：补充检索与一手核验

对脚本未覆盖到的来源进行补充检索（并行覆盖四条轨道）：
- **近期新作（`fresh`，优先 7 天，可放宽至 14 天）**：补查 OpenReview、技术报告、实验室博客，特别是脚本召回偏少的栏目（如多模态编程五个子方向、游戏与社会角色、Personal Agent）。
- **高热老作（`popular_backlist`，>14 天未收录）**：每期跨主题选 1–3 篇仍具高参考价值的工作，附可点击的 `backlist_evidence`。
- **顶会获奖（`award`）与专题补读（`supplement`）**：独立于老作名额；Oral / Spotlight / Highlights 不等于获奖。

核验每篇入选论文的一手原文（至少读清摘要、方法、实验主表/条件与局限），切勿仅凭标题或社区转述猜数字。

### Step 4：生成当期日报 JSON

将当期结果写入 `issues/YYYY-MM-DD.json`，严格遵循：
- `schema/issue.schema.json`（`schema_version: "1.1"`）
- `docs/editorial-policy.md`（写作规范与热度 v1 口径）
- `docs/agent-contract.md`（字段映射、去重与幂等要求）

注意：
- `sections` 顺序与主题名必须与 `profile/topics.json` 一致；每天全部栏目都查，不轮换。
- 跨栏命中的论文只在一个主栏目详解，其余相关栏目通过 `secondary_topics` 标注或交叉提及。
- 每篇论文标注 `reading_tier`（`deep` 或 `scan`）与客观 `tags`（如 `open-env`、`open-code`、`online-rl`、`verifiable-reward`、`real-eval`、`offline-only`、`no-code-yet`）。
- 不输出总热度分，只记录原始已核验 `heat.signals`（或 `heat.unavailable`），呈现层自动计算 Heat v1 分数与覆盖度。

### Step 5：确定性校验（必须通过）

```bash
python3 scripts/validate_issue.py issues/YYYY-MM-DD.json
```

如果校验报错（Schema 违规、日期/lane 冲突、首推 ID 不存在、未说明的跨期重荐、多模态缺 `directions` 等），必须修复后重新运行直到退出码为 `0`。

### Step 6：渲染静态书架网页并发布

```bash
python3 scripts/render_bookshelf.py --issues-dir issues --output dist/index.html
```

默认发布路径（GitHub Pages）：
```bash
git add issues/YYYY-MM-DD.json
git commit -m "feat(issues): publish YYYY-MM-DD daily paper digest"
git push origin main
gh run list --limit 3
```
推送至 `main` 后，GitHub Actions 会自动校验并部署到仓库对应的 GitHub Pages 书架站点。

其他可选发布方式详见 `publishers/README.md`（如本地单文件预览、任意静态托管或旧书架兼容导出 `python3 scripts/render_bookshelf.py --export-legacy issues/YYYY-MM-DD.json`）。

发布后执行回读校验，确认部署成功以及日期、首推、栏目顺序、篇数和关键链接无误。

## 喂样板论文调偏好（Taste Calibration 子流程）

当用户给出若干篇特定文章（arXiv ID/链接、标题、本地 PDF 或简短研究方向描述）要求「根据这些文章调整或猜测我的推荐偏好」时，执行以下 4 步：

1. **一手核验与拆解**：读取每篇样板论文的真实标题、摘要与核心方法（严禁凭记忆猜），识别每篇论文同时涉及的**多个主题**与核心亮点（环境机制、数据合成、验证器、持续学习、多角色交互等），如某篇未查到精确来源则如实标注并向用户确认。
2. **反推品味与跨主题交叉带**：对照现有 `profile/taste.json`，总结用户的研究北极星与**跨主题黄金交叉带（`cross_topic_sweet_spots`）**——一篇文章可以同时属于多个主题并强化它们的交集权重。
3. **先确认再落盘（如用户未直接授权覆盖）**：用简洁表格列出「每篇样板论文的多主题映射 + 推测的偏好变化」，请用户核对增删。
4. **同步写入并联动检索**：确认后同步更新 `profile/taste.json`（`seed_papers`、`cross_topic_sweet_spots`）与 `profile/topics.json`（补充 `anchors` 和 `arxiv_queries`），验证脚本可正常加载后提交推送至 `main`，后续所有 Agent 和定时任务立即生效。

## 用户维护偏好与反馈的快捷方式

- **调整研究品味/样板论文/交叉权重**：编辑 `profile/taste.json`（或直接给 Agent 几篇新文章走上述 Taste Calibration 流程）。
- **调整主题/关键词**：编辑 `profile/topics.json` 和 `profile/watchlist.json`。
- **记录阅读反馈**：向 `profile/feedback.jsonl` 追加一行 JSON，例如：
  ```json
  {"date": "2026-11-26", "paper_id": "arxiv:2610.12611", "title": "SoftwareGym", "verdict": "liked", "note": "可扩展软件环境与可验证任务非常贴合"}
  ```
  `verdict` 可选：`liked` / `deep_read` / `skipped` / `off_topic`。
