---
description: 玉柴研学文旅新媒体文案写作。调用 ycyx-artical skill 完成公众号图文、视频号简介、招募文案、节日祝福等纯文本任务。
argument-hint: [渠道] [文体] [主题或任务描述]
allowed-tools: Read, Write, Edit, Bash, Glob, Grep
---

# /ycyx-artical · 玉柴研学文旅新媒体文案

**任务参数**：`$ARGUMENTS`

> 使用本命令前，请确认 `ycyx-artical` skill 已部署：
> - 仓库：`https://github.com/KawasakiTakayuki/ycyx-skills`
> - 本地路径：`skills/ycyx-artical/`
> - SKILL.md：`skills/ycyx-artical/SKILL.md`

## 执行步骤

### 1. 加载 Skill

读取 `skills/ycyx-artical/SKILL.md`，按其工作流执行：
- 判断渠道（公众号 vs 视频号）
- 加载 `references/业务简介.md` + 对应子模块的 `任务说明书.md` + `风格参考库.md`
- 读 `references/表达去重规则.md` 与 `references/表达去重台账.md`（**本平台**部分）
- **广泛检索** `references/<渠道>/文案集/` 全量历史（不只看最近几条）

### 2. 解析任务参数

`$ARGUMENTS` 支持以下格式（按需拆分）：

```
[渠道] [文体] [主题]
```

| 参数 | 可选值 |
|---|---|
| **渠道** | 公众号 / 视频号 / 不指定（主动询问） |
| **文体** | 新闻纪实 / 实事评论 / 广告 / 节日祝福 / 科普体验（公众号）；招募 / 纪实 / 节日 / 科普（视频号） |
| **主题** | 自由文本：研学团名 / 节日名 / 活动主题 / 需改写的原文 等 |

**示例**：
- `/ycyx-artical 公众号 新闻纪实 北流中学千人研学团来访`
- `/ycyx-artical 视频号 招募 寒假特别营`
- `/ycyx-artical 公众号 节日祝福 端午`
- `/ycyx-artical` （不指定参数 → 询问用户）

### 3. 生成草稿

按任务说明书的「交付物」一次性完整给出（不拆分多轮）：

| 渠道 | 交付物 |
|---|---|
| 公众号 | 主标题（≤22 字，可附副标题，1 主推 + 1 备选）+ 摘要（20~40 字）+ 正文 + 标签（2~5 个） |
| 视频号 | 短标题（≤30 字）+ 简介（60~120 字，三段式）+ 标签（恰好 15 个，首两个固定 `#玉柴 #研学`） |

### 4. 直接落盘（**不等确认**）

写入 `references/<渠道>/文案集/YYYY-MM-DD-简标题.md`：frontmatter
（title / date / channel / genre / series / tags / status）+ 正文，内容与第 3 步一致。
`status` 初稿填 `草稿`；同日同名冲突时文件名加 `-2`。

### 5. 表达去重机检

```bash
python3 skills/ycyx-artical/scripts/check_repeat.py <稿件路径>
```

- **A1 / A2 / B 为硬性违规 → 必须改写后重检**（详见 `references/表达去重规则.md`）。
- A3 / B-预警 / C 为提示，由 AI 判断是否调整。
- 判重范围为**同平台内**，公众号与视频号互不约束。
- 通过后执行 `python3 skills/ycyx-artical/scripts/check_repeat.py --ledger` 重建台账。

### 6. 交付说明

告知用户：稿件路径、机检结论、以及「后续修改可直接在此 md 上进行」。

## 核心硬性规则

- **不虚构**：课程、点位、人物、机构、数据以业务简介与文案集历史为准
- **职业生涯规划内容只面向高中学段**
- **不贩卖焦虑**；不用「最强大」「第一品牌」等绝对化违禁词
- **表达不重复**：**同平台**内，近 3 个月出现过的表述方式不得重复；与同平台 3 个月前任意一篇旧稿相似度 ≤8 成（两平台独立判重）
- **主体名称按用户当次指定自适应**
- **不擅自新增子栏目或改变交付格式**
- **只输出纯文本内容**：不产出配图提示词、封面/海报方案、IP 形象或其他美术内容

## 详细规则

完整规则、工作流、品牌资产速查见 `skills/ycyx-artical/SKILL.md`、
对应子模块 `references/<渠道>/任务说明书.md` 与 `references/表达去重规则.md`。
