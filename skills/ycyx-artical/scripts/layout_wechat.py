"""从公众号归档稿生成可复制的本地预览。"""
import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BLOCK_STYLES = {
    "p": "margin:0 0 18px;color:#353a34;font-size:16px;line-height:1.9;letter-spacing:.5px",
    "h2": "margin:34px 0 18px;padding:4px 0 4px 12px;border-left:4px solid #788354;color:#39442e;font-size:20px;line-height:1.5",
    "h3": "margin:24px 0 12px;color:#53603f;font-size:17px;line-height:1.6",
    "blockquote": "margin:18px 0;padding:12px 16px;background:#f3f4ed;color:#515949;line-height:1.85",
}


def extract(raw):
    meta = re.match(r"\A---\n(.*?)\n---(?:\n|$)", raw, re.S)
    fields = dict(re.findall(r"^(\w+):[ \t]*(.*)$", meta[1], re.M)) if meta else {}
    channel = fields.get("channel", "").strip("' \"")
    if channel and channel != "公众号":
        raise ValueError("请选择公众号稿件")
    body = raw[meta.end():] if meta else raw
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S).strip()
    title = fields.get("title", "").strip().strip("'\042")
    heading = re.match(r"# ([^\n]+)(?:\n|$)", body)
    if heading:
        title = title or heading[1].strip()
        body = body[heading.end():]
    summary = fields.get("summary", "").strip().strip("'\042")
    table = re.search(r"^\|\s*项目\s*\|\s*内容\s*\|[^\n]*\n(?:\|[^\n]*(?:\n|$))+", body, re.M)
    if table:
        field = re.search(r"^\|\s*摘要\s*\|\s*(.*?)\s*\|$", table[0], re.M)
        if field:
            summary = field[1]
        body = body[:table.start()] + body[table.end():]
    label = re.search(r"^(?:>\s*)?(?:\*\*)?摘要(?:\*\*)?\s*[：:]\s*(.+)$", body, re.M)
    if label:
        summary = label[1].strip()
        body = body[:label.start()] + body[label.end():]
    body = re.split(r"^##\s+(?:📎\s*)?附[：:]选图说明\s*$", body, flags=re.M)[0]
    body = re.sub(r"^>\s*(?:📷\s*\*?\*?图|原图[：:]).*$", "", body, flags=re.M)
    body = re.sub(r"^(?:\*\*)?备选标题(?:\*\*)?[：:].*$", "", body, flags=re.M)
    body = re.sub(r"(?:^|\n)\s*(?:#[^\s#]+\s*)+\Z", "", body)
    if not title or not body.strip():
        raise ValueError("稿件缺少主标题或正文")
    return title, summary, body.strip()


def inline(text):
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


def article_html(body):
    blocks = []
    for block in re.split(r"\n\s*\n", body):
        if not block.strip():
            continue
        lines = block.splitlines()
        if all(line.startswith("|") for line in lines):
            rows = []
            for line in lines:
                cells = line.strip().strip("|").split("|")
                if all(re.fullmatch(r"\s*:?-+:?\s*", c) for c in cells):
                    continue
                rows.append("<tr>" + "".join('<td style="padding:6px;border:1px solid #d3d7c7">'
                                             + inline(c.strip()) + "</td>" for c in cells) + "</tr>")
            blocks.append('<table style="border-collapse:collapse">' + "".join(rows) + "</table>")
            continue
        if block.strip() == "---":
            blocks.append('<hr style="border:0;border-top:1px solid #d3d7c7;margin:24px 0">')
            continue
        tag = "p"
        if block.startswith("#"):
            heading = re.match(r"^(#{1,6})\s+(.+)$", block)
            if heading:
                tag = "h2" if len(heading[1]) <= 2 else "h3"
                lines = [heading[2]]
        elif all(line.startswith(">") for line in lines):
            tag = "blockquote"
            lines = [line[1:].lstrip() for line in lines]
        elif len(lines) == 1 and re.fullmatch(r"[^\w*]{0,5}\*\*.+?\*\*", block):
            tag = "h3"
        content = "<br>".join(inline(re.sub(r"^[-*] ", "• ", line)) for line in lines)
        blocks.append(f'<{tag} style="{BLOCK_STYLES[tag]}">{content}</{tag}>')
    return "\n".join(blocks)


def render(path, section=None):
    title, summary, body = extract(path.read_text(encoding="utf-8-sig"))
    template = HERE.joinpath("wechat_preview.html.tmpl").read_text(encoding="utf-8")
    values = {"title": html.escape(title), "summary": html.escape(summary),
              "summary_disabled": "" if summary else "disabled", "body": article_html(body) if section is None else section}
    return re.sub(r"@@(\w+)@@", lambda m: values[m[1]], template)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--theme", help="用户当次确认的主题标识")
    parser.add_argument("--section", type=Path, help="用选定组件装配的正文片段")
    parser.add_argument("--print-body", action="store_true", help="提取用于排版的 Markdown 正文")
    args = parser.parse_args()
    if args.source.suffix.lower() != ".md":
        parser.error("请输入 Markdown 稿件")
    try:
        if args.print_body:
            print(extract(args.source.read_text(encoding="utf-8-sig"))[2])
            sys.exit(0)
        upstream = HERE.parent / "vendor" / "gzh-design"
        registry = (upstream / "references/theme-index.md").read_text(encoding="utf-8")
        themes = set(re.findall(r"`references/theme-([a-z0-9-]+)\.md`", registry))
        if args.theme not in themes or not args.section:
            parser.error("请先确认本次排版风格，并传入 --theme 和 --section")
        section = args.section.read_text(encoding="utf-8").strip()
        if not section.startswith("<section") or not section.endswith("</section>"):
            parser.error("请传入完整的纯正文 section")
        check = subprocess.run([sys.executable, str(upstream / "scripts/validate_gzh_html.py"),
                                "--stdin"], input=section, text=True, stdout=sys.stderr)
        if check.returncode:
            parser.exit(1, "正文校验未通过，请修订后重试。\n")
        preview = render(args.source, section)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    dest = HERE.parent / "公众号文案" / "排版预览" / (args.source.stem + ".html")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(preview, encoding="utf-8")
    print(dest)
