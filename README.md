# 玉柴研学写作技能

`skills/ycyx-artical/` 是 Codex 和 Claude Code 可加载的独立技能，包含业务底稿、两套渠道说明书和文案集、查重工具，以及内嵌的公众号排版模块。

## 安装至 Codex

在仓库根目录运行：

```sh
mkdir -p ~/.agents/skills
ln -s "$PWD/skills/ycyx-artical" ~/.agents/skills/ycyx-artical
```

在写作目录调用 `$ycyx-artical`。公众号先确认本次排版风格，视频号直接写稿。使用现有玉柴文案项目时优先采用项目内的业务资料和历史稿件。全新目录按技能提示初始化。稿件按渠道归档，排版预览为可复制富文本的 HTML。

公众号排版模块来自甲木与摸鱼小李的 gzh-design-skill，来源版本及许可保留在 `skills/ycyx-artical/vendor/gzh-design/`。
