#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""玉柴研学文案 · 表达去重校验器

按《文案表达去重规则.md》做机器校验，人工判断为最终依据。

用法：
  python3 scripts/check_repeat.py --ledger      重建「00-索引/表达去重台账.md」
  python3 scripts/check_repeat.py <稿件.md>      校验某稿与历史文案的重复度
  python3 scripts/check_repeat.py --calibrate   校准：输出全库两两相似度分布
  python3 scripts/check_repeat.py --window 90   自定义「近 N 天」窗口（默认 90）

判定口径（**只在同平台内判重**，公众号与视频号互不约束）：
  V40. 视频号近期简介与单篇旧稿的有效指纹覆盖率 >40% 为违规。
  A. 公众号近 N 天（默认 90 天）内被 ≥2 篇沿用的**表述方式**（已剔除品牌专名/固定术语）
     → 硬性违规，新稿不得再用
  B. 与**同平台任意一篇** N 天前旧文案的表达相似度 > 80% → 硬性违规
  退出码：0 = 通过；1 = 存在硬性违规；2 = 参数/文件错误
"""
import os
import re
import sys
import glob
import datetime
import statistics
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))


def detect_layout():
    """自动识别目录布局，同一份脚本在两种结构下都能跑。

    项目库： <base>/公众号文案/文案集 + <base>/视频号文案/文案集
             台账： <base>/00-索引/表达去重台账.md
    Skill包：<base>/references/公众号/文案集 + <base>/references/视频号/文案集
             台账： <base>/references/表达去重台账.md
    """
    roots = []
    if os.environ.get('YCYX_BASE'):
        roots.append(os.environ['YCYX_BASE'])
    roots += [HERE, os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE))]
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        pairs = [
            (os.path.join(root, "公众号文案", "文案集"),
             os.path.join(root, "视频号文案", "文案集"),
             os.path.join(root, "00-索引", "表达去重台账.md")),
            (os.path.join(root, "references", "公众号", "文案集"),
             os.path.join(root, "references", "视频号", "文案集"),
             os.path.join(root, "references", "表达去重台账.md")),
        ]
        for gh, sp, lg in pairs:
            if os.path.isdir(gh) and os.path.isdir(sp):
                return root, [gh, sp], lg
    return HERE, [os.path.join(HERE, "公众号文案", "文案集"),
                  os.path.join(HERE, "视频号文案", "文案集")], \
        os.path.join(HERE, "00-索引", "表达去重台账.md")


BASE, CORPUS_DIRS, LEDGER = detect_layout()
SHINGLE = 6        # 表达指纹粒度（6 字短语）
SIM_LIMIT = 0.80   # 与旧稿相似度上限
STOCK_MIN_DOCS = 2  # 同一表述被几篇沿用即算「惯用表达」
MIN_LEN, MAX_LEN = 6, 18

# ── 品牌专名 / 固定术语：属于事实性引用，不属于「表达方式」，不计入重复 ──
FIXED_TERMS = [
    # 品牌 / 主体 / 系列
    "玉柴研学文旅", "玉柴研学", "玉柴文旅", "玉柴机器", "玉柴股份", "玉柴集团", "玉柴芯蓝",
    "玉柴机器王牌动力", "玉柴研学·智造零距离", "智造零距离", "家企连心",
    "玉柴股份职工家属开放日", "职工家属开放日", "内燃机工业研学夏令营",
    '玉柴股份职工家属开放日"家企连心"研学之旅',
    '中国内燃机工业协会携手玉柴研学文旅打造的内燃机工业研学夏令营',
    "玉柴工业研学", "玉柴工业研学实验", "玉柴研学文旅有限公司", "玉柴工业研学实验基地",
    "玉柴暑期研学", "玉柴暑期研学营", "玉柴科技馆", "发动机博物馆",
    "新能源动力展厅", "玉柴新能源动力展厅", "四驱小汽车",
    "国家工程研究中心", "广西低碳智能动力实验室", "黑灯工厂",
    "智能制造车间", "国家级智能制造黑灯工厂", "玉柴工业4.0智能制造黑灯工厂",
    "人工智能科创园地", "动力科学实验室", "动力科学·第一课堂", "玉林市科技馆",
    "船电生产车间", "工匠大师讲堂", "柳州市工匠学院", "玉林一中",
    "中国内燃机工业协会", "广西机电职业技术学院", "玉林师范学院", "玉林市教育局",
    "中国建设银行", "跟着品牌去旅行", "进入玉柴", "走进玉柴", "走进玉柴研学",
    "来到玉柴", "走进玉柴，开启",
    # 人名
    "阚立超", "朱丽莎", "韦超华", "贾滨", "迟海涛", "梁兴波", "李嬴铭", "许燕妮", "杨万叶",
    "总经理阚立超", "公司总经理阚立超",
    # 行业术语 / 标准表述
    "工业4.0", "AGV", "5D", "5G", "STEAM", "ISO", "西门子", "MAZAK", "TPM",
    "大国重器", "中国智造", "工业强国", "科技强国", "民族工业", "新质生产力", "卡脖子",
    "内燃机", "人工智能", "无人机", "工业机器人", "低碳", "氢能", "氨能", "甲醇",
    "研学旅行", "研学导师", "研学实践教育基地", "科普进校园", "职工家属开放日",
    "周末营", "夏令营", "特别营", "亲子", "研学", "研学团", "中小学生", "幼儿园",
    # 地名（短名只做单向包含判断，避免误伤）
    "玉林", "广西", "南宁", "柳州", "桂林", "阳朔", "金秀", "阳江", "北海", "贺州", "容县",
    "博白", "北流", "兴业", "玉州区", "福绵", "横州", "贵港", "南宁市", "玉林市",
]

# ── 官方固定话术/口号：可引用，但近 90 天多篇沿用时给出软提醒 ──
BRAND_SLOGANS = [
    "让科学的种子在孩子心中生根发芽", "澎湃动力映眼底，科技梦想在心中",
    "让爱与科技的故事", "行走的思政课", "课堂不止于教室，知识不限于书本",
    "教育不是筛选，是点亮", "玉柴研学强我少年", "青春有我，强国有我",
    "开放工业现场、播撒科技种子", "让每一次出发都成为故事", "把知识点亮成好奇心",
]

# 句式骨架：保留功能词/虚词/标点，其余内容字折叠为 X
FUNC = set("的了着地得是在把被让给从向往对与及和而且并也就更还又再却但只才很不没无有个些每各某此这那你我他她它们中上下里内外前后时已正将会能要可想说道看来去过起开关次回种位名多少一二三四五六七八九十百千万最为更其实真挺颇有点儿")
EMOJI = re.compile('[\U0001F000-\U0001FAFF☀-➿⬀-⯿️]')
TAGLINE = re.compile(r'(^|\s)#\S+')
KEEP_PUNCT = set("，。！？；：、…—～《》〈〉（）()「」")


def strip_frontmatter(text):
    m = re.match(r'^---\r?\n(.*?)\r?\n---\r?\n', text, flags=re.S)
    return text[m.end():] if m else text


def parse_frontmatter(text):
    m = re.match(r'^---\r?\n(.*?)\r?\n---\r?\n', text, flags=re.S)
    if not m:
        return {}
    fm = {}
    for line in m.group(1).split('\n'):
        mm = re.match(r'^([A-Za-z_]+):\s*(.*)$', line)
        if mm:
            fm[mm.group(1)] = mm.group(2).strip().strip('"\'')
    return fm


def clean_text(text):
    """正文净化：去 frontmatter / emoji / 行内 #标签 / 空白，保留标点。"""
    t = strip_frontmatter(text)
    t = EMOJI.sub('', t)
    t = TAGLINE.sub('', t)
    t = re.sub(r'[*_`#>\-]+', '', t)
    t = re.sub(r'\s+', '', t)
    return t


def shingles(text, n=SHINGLE):
    if len(text) < n:
        return {text} if text else set()
    return {text[i:i + n] for i in range(len(text) - n + 1)}


def sentences(text):
    parts = re.split(r'[。！？!?\n]+', EMOJI.sub('', text))
    return [p.strip() for p in parts if len(p.strip()) >= 4]


def shape_of(sentence):
    out = []
    for ch in sentence:
        if ch in FUNC:
            out.append(ch)
        elif ch.isalnum():
            out.append('X')
        elif ch in KEEP_PUNCT:
            out.append(ch)
    return re.sub(r'X+', 'X', ''.join(out))


def shapes_of(text):
    return [shape_of(s) for s in sentences(text) if shape_of(s)]


EDGE_PUNCT = "，。！？；：、…—～-·「」『』（）()《》\"“”‘’,.;:!?~"


def trim_punct(p):
    return p.strip(EDGE_PUNCT)


def dequote(s):
    return s.replace('"', '').replace('“', '').replace('”', '').replace("'", '')


def is_fixed(phrase):
    """短语是否属于品牌专名 / 固定术语（事实性引用，不算表达重复）。

    长术语做双向包含判断（可过滤「XX们走进玉柴」这类被切碎的专名片段），
    短术语只做单向判断，避免把含常用词的正常表达误判为专名。
    引号差异不影响判定。
    """
    if re.search(r'(中学|小学|幼儿园|学院|职业技术学校|学校|校区)', phrase):
        return True
    # 系列期数标记（第六期 / 研学之旅第… / 第二批 …）属于结构性标题，不算表达重复
    if re.search(r'(研学之旅第|开放日第|第[一二三四五六七八九十\d]+[期批组])', phrase) \
            or phrase.endswith('第'):
        return True
    p = dequote(phrase)
    for t in FIXED_TERMS:
        if len(t) >= 4:
            if p in dequote(t) or dequote(t) in p:
                return True
        elif p in dequote(t):
            return True
    return False


def is_slogan(phrase):
    return any(phrase in s or s in phrase for s in BRAND_SLOGANS)


VIDEO_EXEMPT = re.compile('|'.join(re.escape(term) for term in
                         sorted(set(FIXED_TERMS + BRAND_SLOGANS), key=len, reverse=True)))


def video_fingerprints(raw, title):
    body = strip_frontmatter(raw)
    body = re.sub(r'<!--.*?-->', '', body, flags=re.S)
    body = re.sub(r'^#{1,6}\s+.*$', '', body, flags=re.M).strip()
    if title and body.startswith(title):
        body = body[len(title):]
    body = re.sub(r'#[^\s#]+', ' ', body)
    body = VIDEO_EXEMPT.sub(' ', EMOJI.sub(' ', body))
    return {part[i:i + SHINGLE] for part in re.findall(r'[^\W_]+', body)
            for i in range(len(part) - SHINGLE + 1)}


class Doc(object):
    def __init__(self, path):
        raw = open(path, encoding='utf-8').read()
        self.path = path
        self.name = os.path.basename(path)
        self.fm = parse_frontmatter(raw)
        self.channel = self.fm.get('channel', '')
        self.series = self.fm.get('series', '')
        self.genre = self.fm.get('genre', '')
        d = self.fm.get('date', '')
        try:
            self.date = datetime.date(*[int(x) for x in d.split('-')])
        except Exception:
            self.date = None
        self.text = clean_text(raw)
        self.shingles = shingles(self.text)
        self.video_prints = video_fingerprints(raw, self.fm.get('title', ''))
        self.shapes = shapes_of(self.text)


def load_corpus():
    docs = []
    for d in CORPUS_DIRS:
        for p in sorted(glob.glob(os.path.join(d, '*.md'))):
            docs.append(Doc(p))
    return docs


def build_phrase_index(docs, min_len=MIN_LEN, max_len=MAX_LEN):
    """index[L][phrase] = 出现该短语的文档名集合"""
    index = defaultdict(lambda: defaultdict(set))
    for d in docs:
        t = d.text
        for L in range(min_len, max_len + 1):
            if len(t) < L:
                continue
            for i in range(len(t) - L + 1):
                index[L][t[i:i + L]].add(d.name)
    return index


def maximal_phrases(text, index, min_docs, min_len=MIN_LEN, max_len=MAX_LEN):
    """在 text 中找出「被 ≥min_docs 篇沿用」的最长短语。

    先按长度降序收集候选，再用区间贪心去掉相互重叠的片段，
    避免同一条表述被切成一串滑动窗口重复上榜。
    """
    cands = []
    for L in range(max_len, min_len - 1, -1):
        if len(text) < L:
            continue
        for i in range(len(text) - L + 1):
            p = text[i:i + L]
            docs = index[L].get(p)
            if docs and len(docs) >= min_docs:
                cands.append((L, i, p, docs))
    cands.sort(key=lambda x: (-x[0], x[1]))
    picked, intervals = [], []
    for L, i, p, docs in cands:
        if any(i < e and s < i + L for s, e in intervals):
            continue
        picked.append((trim_punct(p), docs))
        intervals.append((i, i + L))
    return picked


def months_ago(d, n):
    """返回 n 个自然月之前的日期（月份不足时取该月最后一天）。"""
    y, m = d.year, d.month - n
    while m <= 0:
        m += 12
        y -= 1
    last = [31, 29 if (y % 4 == 0 and y % 100 != 0) or y % 400 == 0 else 28,
            31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
    return datetime.date(y, m, min(d.day, last))


def shared_phrases(text, index, min_len=MIN_LEN, max_len=MAX_LEN):
    """找出 text 与索引内文档共有的表述。

    返回 (matches, per_doc)：
      matches —— [(长度, 起点, 短语, 文档集合)]，供区间去重后展示
      per_doc —— {文档名: (短语, 长度)}，该文档与本稿共有的最长表述
    """
    matches = []
    per_doc = {}
    for L in range(max_len, min_len - 1, -1):
        if len(text) < L:
            continue
        for i in range(len(text) - L + 1):
            p = text[i:i + L]
            docs = index[L].get(p)
            if not docs:
                continue
            matches.append((L, i, p, docs))
            for dname in docs:
                cur = per_doc.get(dname)
                if cur is None or L > cur[1]:
                    per_doc[dname] = (p, L)
    return matches, per_doc


def collapse_matches(matches):
    """区间贪心：同一条表述被切成多个滑动窗口时，只保留最长的不重叠片段。"""
    matches = sorted(matches, key=lambda x: (-x[0], x[1]))
    picked, intervals = [], []
    for L, i, p, docs in matches:
        if any(i < e and s < i + L for s, e in intervals):
            continue
        picked.append((p, docs))
        intervals.append((i, i + L))
    return picked


def similarity(a, b):
    """表达相似度：新稿 a 的表达指纹有多少比例在旧稿 b 中出现过（含容）。"""
    if not a.shingles:
        return 0.0
    return len(a.shingles & b.shingles) / float(len(a.shingles))


def shape_overlap(a, b):
    if not a.shapes:
        return 0.0, []
    shared = Counter(a.shapes) & Counter(b.shapes)
    return sum(shared.values()) / float(len(a.shapes)), list(shared)


# ───────────────────────────────────────────────── 校验主流程
def detect_channel(path, fm):
    """渠道识别：优先取 frontmatter 的 channel，其次按所在目录推断。"""
    ch = (fm or {}).get('channel', '').strip()
    if ch:
        return ch
    p = os.path.abspath(path)
    if '公众号' in p:
        return '公众号'
    if '视频号' in p:
        return '视频号'
    return ''


def check(cand_path, corpus, window=90, verbose=True):
    today = datetime.date.today()
    cutoff = months_ago(today, 3) if window == 90 else today - datetime.timedelta(days=window)
    cand = Doc(cand_path)
    cand_abs = os.path.abspath(cand_path)
    channel = detect_channel(cand_path, cand.fm)

    # 待检稿件本身在文案集目录内，必须排除，否则会与自身比对（100% 相似）
    corpus = [d for d in corpus if os.path.abspath(d.path) != cand_abs]
    # 判重只在**同平台内**进行：公众号与视频号是两个独立平台，跨平台撞车不算重复
    same = [d for d in corpus if d.channel == channel] if channel else list(corpus)
    cross = [d for d in corpus if d.channel != channel]

    recent = [d for d in same if d.date and d.date >= cutoff]
    old = [d for d in same if d.date and d.date < cutoff]

    violations, warnings = [], []
    if channel == '视频号':
        recent = [doc for doc in recent if doc.date <= today]
        scores = [(len(cand.video_prints & doc.video_prints) / len(cand.video_prints), doc)
                  for doc in recent if cand.video_prints]
        rs = sorted(scores, key=lambda item: -item[0])
        over_limit = [(doc.name, f"{score:.2%}") for score, doc in rs if score > 0.40]
        if over_limit:
            violations.append(("V40", "近期单篇简介有效六字片段覆盖率超过 40%", over_limit))
        if not cand.video_prints:
            warnings.append(("V", "无可比六字片段，请对照近期同系列稿复核", []))
    else:
        index = build_phrase_index(recent)
        matches, per_doc = shared_phrases(cand.text, index)


        # A1 惯用表达：近 3 个月内被 ≥2 篇沿用
        m1 = [(L, i, p, ds) for (L, i, p, ds) in matches
              if len(ds) >= STOCK_MIN_DOCS and not is_fixed(p)]
        stock = collapse_matches(m1)
        if stock:
            violations.append(("A1", "近 3 个月已被 ≥%d 篇沿用的惯用表达" % STOCK_MIN_DOCS, stock))

        # A2 疑似整句沿用：与近 3 个月某一篇共享 ≥12 字的整句
        m2 = [(L, i, p, ds) for (L, i, p, ds) in matches if L >= 12 and not is_fixed(p)]
        long_items = [(p, "、".join(sorted(ds))) for p, ds in collapse_matches(m2)]
        if long_items:
            violations.append(("A2", "与近 3 个月旧稿共享 ≥12 字的整段表述", long_items))

        # A3 软提醒：与近 3 个月单篇共享的较短表述
        soft = []
        for dname, (p, L) in sorted(per_doc.items()):
            if 8 <= L < 12 and not is_fixed(p) and not is_slogan(p):
                soft.append((p, dname))
        if soft:
            warnings.append(("A3", "与近 3 个月旧稿共用的表述，建议换个说法", sorted(set(soft))))

        slogans = [(p, ds) for p, ds in collapse_matches(
            [(L, i, p, ds) for (L, i, p, ds) in matches if is_slogan(p)])]
        if slogans:
            warnings.append(("C", "官方固定话术近 3 个月已被沿用，本次可换一种收尾", sorted(slogans)))

    sims = sorted(((similarity(cand, d), d) for d in old), key=lambda x: -x[0])
    over = [(s, d) for s, d in sims if s > SIM_LIMIT]
    if over:
        violations.append(("B", "与旧稿表达相似度超 %.0f%%" % (SIM_LIMIT * 100),
                           [(d.name, "%.1f%%" % (s * 100)) for s, d in over[:10]]))
    near = [(s, d) for s, d in sims if SIM_LIMIT * 0.75 < s <= SIM_LIMIT]
    if near:
        warnings.append(("B-预警", "与旧稿相似度接近上限（%.0f%%~%.0f%%）" % (SIM_LIMIT * 75, SIM_LIMIT * 100),
                         [(d.name, "%.1f%%" % (s * 100)) for s, d in near[:10]]))

    if verbose:
        print("=" * 70)
        print("稿件：%s" % cand.name)
        print("净化字数：%d ｜ 表达指纹：%d ｜ 句式骨架：%d"
              % (len(cand.text), len(cand.shingles), len(cand.shapes)))
        print("判重平台：%s（同平台内比对；另一平台 %d 篇不参与判重）"
              % (channel or "未识别", len(cross)))
        print("同平台近 3 个月（%s 起）：%d 篇 ｜ 更早：%d 篇" % (cutoff, len(recent), len(old)))
        print("=" * 70)

        def show(items):
            for it in items[:30]:
                if isinstance(it, tuple) and len(it) == 2 and isinstance(it[1], set):
                    print("   - 「%s」  ← %d 篇沿用：%s"
                          % (it[0], len(it[1]), "、".join(sorted(it[1])[:4])))
                elif isinstance(it, tuple) and len(it) == 2:
                    print("   - 「%s」  ← %s" % (it[0], it[1]))
                else:
                    print("   - %s" % (it,))

        for code, title, items in violations:
            print("\n❌ [%s] %s" % (code, title))
            show(items)
        for code, title, items in warnings:
            print("\n⚠️  [%s] %s" % (code, title))
            show(items)
        if not violations:
            print("\n✅ 通过：无硬性违规。")
        print("\n与同平台旧稿相似度 TOP5：")
        for s, d in sims[:5]:
            print("   %5.1f%%  %s" % (s * 100, d.name))
        print("与同平台近 3 个月文案相似度 TOP3：")
        if channel != '视频号':
            rs = sorted(((similarity(cand, d), d) for d in recent), key=lambda x: -x[0])
        for s, d in rs[:3]:
            print("   %5.1f%%  %s" % (s * 100, d.name))
    return not violations


# ───────────────────────────────────────────────── 台账生成
def collapse(rows):
    """全表收敛：短表述若被更长的表述包含则丢弃，避免同一条表述重复上榜。"""
    rows = sorted(rows, key=lambda x: (-len(x[0]), -len(x[1])))
    kept = []
    for r in rows:
        if any(r[0] in k for k, _, _ in kept):
            continue
        kept.append(r)
    return kept


def build_ledger(corpus):
    today = datetime.date.today()
    cutoff = months_ago(today, 3)
    L = []
    L.append("# 表达去重台账")
    L.append("")
    L.append("> **机器生成文件**，由 `python3 scripts/check_repeat.py --ledger` 重建，不要手工编辑。")
    L.append("> 统计范围：全部逐期文案（公众号 %d 篇 + 视频号 %d 篇）。"
             % (len([d for d in corpus if d.channel == '公众号']),
                len([d for d in corpus if d.channel == '视频号'])))
    L.append("> **判重范围：同平台内**。公众号与视频号是两个内容平台，各自独立判重，跨平台撞车不算重复。")
    L.append("> 近 3 个月窗口：**%s 起**（公众号见禁用清单，视频号按单篇覆盖率复核）。" % cutoff)
    L.append("")
    L.append("> 用法：公众号动笔前先扫「禁用清单」，视频号先看同系列近期稿，写完再用 "
             "`python3 scripts/check_repeat.py <稿件.md>` 机检；完整判定规则见 [[文案表达去重规则]]。")
    L.append("")

    for ch in ['公众号', '视频号']:
        docs = [d for d in corpus if d.channel == ch]
        if not docs:
            continue
        L.append("---")
        L.append("")
        L.append("## %s（%d 篇）" % (ch, len(docs)))
        L.append("")
        index = build_phrase_index(docs)

        # 沿用 ≥3 篇的高频表述
        cnt = defaultdict(set)
        last = {}
        for d in docs:
            for p, ds in maximal_phrases(d.text, index, 3):
                if is_fixed(p):
                    continue
                cnt[p] |= ds
                if d.date and (p not in last or d.date > last[p]):
                    last[p] = d.date
        rows = sorted(((p, ds, last.get(p)) for p, ds in cnt.items()), key=lambda x: (-len(x[1]), x[2] or datetime.date.min))
        rows = collapse(rows)[:30]
        L.append("### 高频表述（被 ≥3 篇沿用，需轮换）")
        L.append("")
        L.append("| 表述 | 沿用篇数 | 最近出现 |")
        L.append("|---|---|---|")
        for p, ds, ld in rows[:30]:
            L.append("| %s | %d | %s |" % (p, len(ds), ld or "—"))
        L.append("")

        # 高频句式骨架
        scnt, slast = Counter(), {}
        for d in docs:
            for sh in set(d.shapes):
                scnt[sh] += 1
                if d.date and (sh not in slast or d.date > slast[sh]):
                    slast[sh] = d.date
        st = sorted(((s, n, slast[s]) for s, n in scnt.items() if n >= 2), key=lambda x: (-x[1], x[2]))
        L.append("### 高频句式骨架（被 ≥2 篇沿用，需轮换）")
        L.append("")
        L.append("| 句式骨架 | 沿用篇数 | 最近出现 |")
        L.append("|---|---|---|")
        for s, n, ld in st[:25]:
            L.append("| `%s` | %d | %s |" % (s, n, ld or "—"))
        L.append("")

        # 开头落点 / 结尾落点（取首尾各 18 字，规避校名造成的整句不重复）
        for kind, getter in [('开头落点（首句前 18 字）', lambda d: [sentences(d.text)[0][:18]] if sentences(d.text) else []),
                             ('结尾落点（末句后 18 字）', lambda d: [sentences(d.text)[-1][-18:]] if sentences(d.text) else [])]:
            seen = defaultdict(list)
            for d in docs:
                for s in getter(d):
                    seen[s].append((d.date, d.name))
            rows = sorted(seen.items(), key=lambda kv: (-len(kv[1]), kv[1][0][0] or datetime.date.min))
            L.append("### %s · 重复项" % kind)
            L.append("")
            dup = [(s, o) for s, o in rows if len(o) >= 2]
            if not dup:
                L.append("_（无重复）_")
                L.append("")
                continue
            L.append("| 落点 | 次数 | 最近出现 |")
            L.append("|---|---|---|")
            for s, occ in dup[:15]:
                L.append("| %s | %d | %s |" % (s, len(occ), occ[-1][0] or "—"))
            L.append("")

    # 本平台近 3 个月禁用清单（公众号与视频号各自独立，互不约束）
    for ch in ['公众号', '视频号']:
        docs = [d for d in corpus if d.channel == ch]
        if not docs:
            continue
        if ch == '视频号':
            L.append("## 视频号 · 近期对照稿")
            L.append("先写自然初稿，再对照同系列稿的开场、叙述顺序和结尾。常用说法可复用。")
            for doc in sorted((d for d in docs if d.date and cutoff <= d.date <= today),
                              key=lambda d: d.date, reverse=True):
                L.append("- [[%s]]" % os.path.splitext(doc.name)[0])
            continue
        recent_ch = [d for d in docs if d.date and d.date >= cutoff]
        idx_ch = build_phrase_index(recent_ch)
        banned = defaultdict(set)
        for d in recent_ch:
            for p, ds in maximal_phrases(d.text, idx_ch, STOCK_MIN_DOCS):
                if not is_fixed(p):
                    banned[p] |= ds
        rows = sorted(banned.items(), key=lambda kv: (-len(kv[1]), -len(kv[0])))
        rows = collapse([(p, ds, None) for p, ds in rows])[:60]
        other = '视频号' if ch == '公众号' else '公众号'
        L.append("---")
        L.append("")
        L.append("## 🚫 %s · 近 3 个月禁用清单（%s 起）" % (ch, cutoff))
        L.append("")
        if not rows:
            L.append("_（本平台近 3 个月无重复沿用的表述）_")
            L.append("")
            continue
        L.append("> 以下表述在**%s平台**近 3 个月（%s ~ %s）内已被 ≥%d 篇文案沿用，"
                 "**该平台新稿一律不得再用**。" % (ch, cutoff, today, STOCK_MIN_DOCS))
        L.append("> %s平台不受此约束（两个平台独立判重）。" % other)
        L.append("")
        L.append("| 禁用表述 | 近 3 个月沿用篇数 |")
        L.append("|---|---|")
        for p, ds, _ in rows:
            L.append("| %s | %d |" % (p, len(ds)))
        L.append("")

    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    open(LEDGER, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    return LEDGER


def calibrate(corpus):
    docs = [d for d in corpus if d.date]
    docs.sort(key=lambda d: d.date)
    pairs = []
    for i in range(len(docs)):
        for j in range(i + 1, len(docs)):
            s = similarity(docs[i], docs[j])
            if s > 0.5:
                pairs.append((s, docs[i], docs[j]))
    pairs.sort(key=lambda x: -x[0])
    print("相似度 >50%% 的文档对：%d 组（共 %d 篇两两比较）" % (len(pairs), len(docs)))
    for s, a, b in pairs[:25]:
        print("  %5.1f%%  %s  ×  %s" % (s * 100, a.name, b.name))
    vals = sorted(similarity(docs[i], docs[j]) for i in range(len(docs)) for j in range(i + 1, len(docs)))
    if vals:
        print("中位数 %.1f%% ｜ 90 分位 %.1f%% ｜ 99 分位 %.1f%% ｜ 最大 %.1f%%"
              % (statistics.median(vals) * 100, vals[int(len(vals) * .9)] * 100,
                 vals[int(len(vals) * .99)] * 100, vals[-1] * 100))


def main():
    argv = sys.argv[1:]
    window = 90
    if '--window' in argv:
        window = int(argv[argv.index('--window') + 1])
        argv.remove('--window')
        argv.remove(str(window))
    corpus = load_corpus()
    if '--ledger' in argv:
        print("已生成台账：%s" % build_ledger(corpus))
        return 0
    if '--calibrate' in argv:
        calibrate(corpus)
        return 0
    if not argv:
        print(__doc__)
        return 2
    path = argv[0]
    if not os.path.exists(path):
        print("找不到稿件：%s" % path)
        return 2
    return 0 if check(path, corpus, window=window) else 1


if __name__ == '__main__':
    sys.exit(main())
