# ycyx-skills 仓库协作指南

> 本文件介绍如何在 `ycyx-skills` 仓库中**新增 / 修改 / 推送 Skill**。

## 本 Skill 包结构

```
skills/ycyx-artical/
├── SKILL.md                          ← Skill 主入口（YAML frontmatter + 工作流 + 硬规则）
├── scripts/check_repeat.py           ← 表达去重校验器（机检 + 台账重建）
├── examples/                         ← 精选范例
└── references/
    ├── 业务简介.md                    ← 业务底稿（两渠道共用）
    ├── 表达去重规则.md                ← 表达去重硬规则（判定口径 + 例外清单）
    ├── 表达去重台账.md                ← 机器生成：高频表述 + 各平台禁用清单
    ├── 公众号/
    │   ├── 任务说明书.md
    │   ├── 风格参考库.md
    │   └── 文案集/                    ← 一期一篇 md（YYYY-MM-DD-简标题.md）
    └── 视频号/
        ├── 任务说明书.md
        ├── 风格参考库.md
        └── 文案集/                    ← 一期一篇 md
```

## 与项目库的关系

**项目库 `/Volumes/Samsung980pro/AI/研学视频智能文案`（Obsidian Vault）是唯一活库**，
本仓库是它的**发布快照**。日常在项目库里写稿、收录，本仓库按下面的「同步」流程更新。

### 从项目库同步

```bash
cd /Volumes/Samsung980pro/AI/研学视频智能文案

# 1. 同步文档与逐期文案（注意路径与措辞适配：项目库用根目录，Skill 包用 references/）
#    - 研学课程与业务简介.md          → skills/ycyx-artical/references/业务简介.md
#    - 文案表达去重规则.md            → skills/ycyx-artical/references/表达去重规则.md
#    - 公众号文案/*.md                → skills/ycyx-artical/references/公众号/*.md
#    - 视频号文案/*.md                → skills/ycyx-artical/references/视频号/*.md
#    - 公众号文案/文案集/*.md         → skills/ycyx-artical/references/公众号/文案集/
#    - 视频号文案/文案集/*.md         → skills/ycyx-artical/references/视频号/文案集/
#    - scripts/check_repeat.py        → skills/ycyx-artical/scripts/check_repeat.py

# 2. 在 Skill 包内重建去重台账（脚本自动识别两种目录布局）
cd /Volumes/Samsung980pro/AI/ycyx-artical
python3 skills/ycyx-artical/scripts/check_repeat.py --ledger
```

> **路径适配提醒**：项目库用 `../研学课程与业务简介.md`、`../文案表达去重规则.md`、
> `../00-索引/表达去重台账.md`；Skill 包里对应 `../业务简介.md`、`../表达去重规则.md`、
> `../表达去重台账.md`。同步时需替换，否则 AI 会读错路径。

## 日常推送流程

```bash
cd /Volumes/Samsung980pro/AI/ycyx-artical     # 仓库根

# 编辑 / 创建文件后
git add skills/ycyx-artical/<改动文件>
git commit -m "feat(ycyx-artical): <简述改动>"
git push origin main
```

> 仓库使用 HTTPS，需 GitHub 用户名 + Personal Access Token（PAT）。
> 旧版密码已停用，到 https://github.com/settings/tokens 生成。
>
> 一次改动涉及 140+ 个文案文件时，用 `git add -A skills/ycyx-artical/` 整目录提交。

## 添加新 Skill（标准流程）

```bash
# 1. 创建 Skill 子目录结构
mkdir -p skills/ycyx-foo/{examples,references}

# 2. 创建 SKILL.md（含 YAML frontmatter）
cat > skills/ycyx-foo/SKILL.md <<'EOF'
---
name: ycyx-foo
description: 一句话描述何时使用本 skill（Claude 据此判断是否自动激活）
---

# ycyx-foo · Skill 标题

正文内容...
EOF

# 3. 添加 references 与 examples
cp <源文件> skills/ycyx-foo/references/业务简介.md
# ...

# 4. 更新仓库根 README.md（添加新 Skill 到列表）

# 5. 提交推送
git add skills/ycyx-foo/ README.md
git commit -m "feat: 新增 ycyx-foo skill"
git push
```

## 修改现有 Skill

```bash
# 直接编辑 skills/<skill-name>/ 下文件 → 提交推送
git add skills/ycyx-artical/<文件>
git commit -m "fix(ycyx-artical): <简述改动>"
git push
```

## 删除 Skill

```bash
git rm -r skills/ycyx-foo/
# 同步从仓库根 README.md 的 Skill 列表中移除
git commit -m "chore: 移除 ycyx-foo skill"
git push
```

## 切换 SSH（如已配 SSH key）

```bash
git remote set-url origin git@github.com:KawasakiTakayuki/ycyx-skills.git
```

## 注意事项

- 每个 Skill 必须有 `SKILL.md`（含 YAML frontmatter），否则 Claude 不会自动激活
- `SKILL.md` 总长建议 ≤ 5000 字；详细规则放 `references/`
- 文档统一用 Markdown，无 .docx / .txt 转换件；工具脚本放 `scripts/`（Python，需可直接 `python3` 运行）
- **文案库只加分篇文件**：新稿落在 `references/<渠道>/文案集/YYYY-MM-DD-简标题.md`，
  不要往单一聚合文档里追加；旧的聚合 `文案集.md` 已于 2026-11-05 拆分为分篇文件
- 改动文案库后，记得 `python3 skills/ycyx-artical/scripts/check_repeat.py --ledger` 重建台账
- 业务内容版权归原公司所有；skill 结构部分按 MIT 协议开源
