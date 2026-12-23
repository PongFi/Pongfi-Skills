#!/usr/bin/env python3
"""AI 推荐自查：把几家 AI 的回答放在一起数——你的牌子被提到几次、排在清单第几个，同行呢，它们参考了谁。只用标准库，不联网。"""
import argparse
import json
import re
import sys
from bisect import bisect_right
from collections import Counter
from pathlib import Path

# ---------- 读文件 ----------

WIDE = {c: c - 0xFEE0 for c in [*range(0xFF10, 0xFF1A), *range(0xFF21, 0xFF3B), *range(0xFF41, 0xFF5B)]}
CIRCLED = {0x2460 + i: f"{i + 1}. " for i in range(20)}


def read_file(path):
    data = Path(path).read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{path} 的编码认不出来，请另存为 UTF-8")


def tidy(text):
    """全角字母数字换成半角，①和 1️⃣ 换成“1. ”。标点不动，引用原话时还是原样。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(\d)\ufe0f?\u20e3", r"\1. ", text)
    return text.translate(WIDE).translate(CIRCLED)


# ---------- 牌子 ----------

SPLIT = re.compile(r"[｜|、，,;；]+")
JOINT = r"[\s·・•\-_]"  # 名字中间可能夹着的空格、圆点、短横
GLUE = JOINT + "*"
TAILS = ("官方旗舰店", "旗舰店", "专卖店", "专营店", "直营店", "体验店", "总店", "分店", "门店", "有限责任公司", "有限公司", "公司", "店")
MINE_KEYS = ("我", "自己", "本店", "本品牌")
RIVAL_KEYS = ("同行", "竞品", "对手", "竞争")
SITE_KEYS = ("网址", "官网", "网站", "域名")


def is_ascii_word(ch):
    return ch.isascii() and ch.isalnum()


def usable(alias):
    return len(re.sub(JOINT, "", alias)) >= 2


def spellings(name):
    """一个名字还可能怎么写：去掉“旗舰店”“（春熙路店）”这类尾巴。"""
    out = [name]
    bare = re.sub(r"[（(][^（）()]*[）)]\s*$", "", name).strip()
    if bare and bare != name:
        out.append(bare)
    for tail in TAILS:
        if bare.endswith(tail) and len(bare) - len(tail) >= 3:
            out.append(bare[: -len(tail)])
            break
    return out


def pattern(alias):
    chars = [c for c in alias if not re.fullmatch(JOINT, c)]
    body = GLUE.join(re.escape(c) for c in chars)
    head = r"(?<![A-Za-z0-9])" if is_ascii_word(chars[0]) else ""
    tail = r"(?![A-Za-z0-9])" if is_ascii_word(chars[-1]) else ""
    return head + body + tail


def host_of(url):
    host = re.sub(r"^[a-z]+://", "", url.strip().lower()).split("/")[0].split("?")[0].split(":")[0]
    return re.sub(r"^(?:www|m|mobile|wap)\.", "", host).strip(".")


def load_brands(text):
    """读“品牌.txt”。返回 (我的各种叫法, [[同行甲的叫法], [同行乙的叫法]], [我的网址], 提醒)。"""
    mine, rivals, sites, notes = [], [], [], []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"([^：:]{1,8})[：:]\s*(.*)$", line)
        if not m:
            notes.append(f"这一行没看懂，没用上：{line}")
            continue
        key, value = m.group(1).strip(), tidy(m.group(2)).strip()
        if any(k in key for k in SITE_KEYS):
            sites += [h for h in (host_of(v) for v in SPLIT.split(value)) if "." in h]
            continue
        names = []
        for part in SPLIT.split(value):
            part = part.strip()
            if not part:
                continue
            if not usable(part):
                notes.append(f"“{part}”只有一个字，太容易认错，没用上")
                continue
            names += [s for s in spellings(part) if s not in names]
        if not names:
            continue
        if key.startswith(MINE_KEYS):
            mine += [n for n in names if n not in mine]
        elif any(k in key for k in RIVAL_KEYS):
            rivals.append(names)
        else:
            notes.append(f"这一行开头要写“我的牌子”“同行”或“我的网址”，没用上：{line}")
    return mine, rivals, sites, notes


class Finder:
    """在一段话里找所有牌子。名字互相包含时，认最长的那个。"""

    def __init__(self, mine, rivals):
        self.labels = ["我"] + [r[0] for r in rivals]
        pairs = [(a, 0) for a in mine] + [(a, i + 1) for i, r in enumerate(rivals) for a in r]
        pairs.sort(key=lambda p: -len(p[0]))
        self.owner = [i for _, i in pairs]
        self.rx = re.compile("|".join(f"({pattern(a)})" for a, _ in pairs), re.I) if pairs else None

    def find(self, text):
        """返回 [(位置, 第几个牌子)]。“Ali Tea（阿梨手作茶）”这种两个叫法挨着写的，只算一次。"""
        out, last = [], {}
        for m in self.rx.finditer(text) if self.rx else ():
            who = self.owner[m.lastindex - 1]
            if m.start() - last.get(who, -9) > 2:
                out.append((m.start(), who))
            last[who] = m.end()
        return out


# ---------- 记录表 ----------

AI_NAMES = {
    "豆包": "豆包", "doubao": "豆包", "千问": "千问", "通义": "千问", "通义千问": "千问", "qwen": "千问", "tongyi": "千问",
    "deepseek": "DeepSeek", "深度求索": "DeepSeek", "元宝": "元宝", "腾讯元宝": "元宝", "yuanbao": "元宝",
    "chatgpt": "ChatGPT", "gpt": "ChatGPT", "kimi": "Kimi", "文心": "文心一言", "文心一言": "文心一言",
    "智谱": "智谱清言", "智谱清言": "智谱清言", "讯飞星火": "讯飞星火", "星火": "讯飞星火", "gemini": "Gemini", "claude": "Claude",
}
MARK = re.compile(r"^\s*>>>\s*(.*?)\s*$")
BLANK_SLOT = re.compile(r"^[（(]把.*贴在这里.*[）)]$", re.S)
TAG = re.compile(r"^\s*[\[【]\s*([^\]】]{1,8})\s*[\]】]\s*")


def parse_record(text):
    """读记录表。返回 [{问题, 类别, 回答: [{ai, 备注, 原文}]}] 和没填的格数。"""
    questions, empty = [], 0
    cur_q = cur_a = None

    def close():
        nonlocal empty, cur_a
        if cur_a is None:
            return
        body = "\n".join(x for x in cur_a.pop("行") if not BLANK_SLOT.match(x.strip())).strip()
        if not body:
            empty += 1
        else:
            cur_a["原文"] = tidy(body)
            cur_q["回答"].append(cur_a)
        cur_a = None

    for line in text.splitlines():
        m = MARK.match(line)
        if not m:
            if cur_a is not None:
                cur_a["行"].append(line)
            continue
        head = m.group(1)
        q = re.match(r"问题\s*\d*\s*[：:.、]?\s*(.+)$", head)
        if q:
            close()
            body = q.group(1).strip()
            tag = TAG.match(body)
            cur_q = {"问题": tidy(body[tag.end():] if tag else body).strip(), "类别": tag.group(1) if tag else "", "回答": []}
            questions.append(cur_q)
            continue
        if cur_q is None:
            raise ValueError("记录表里先出现了回答，前面没有“>>> 问题：……”")
        close()
        head = re.sub(r"^(?:回答|AI|平台)\s*[：:]\s*", "", head, flags=re.I)
        name = re.match(r"[^\s（(｜|,，]*", head).group()
        note = head[len(name):].strip(" （）()｜|,，")
        cur_a = {"ai": AI_NAMES.get(name.lower(), name) or "没写是哪家", "备注": note, "行": []}
    close()
    return [q for q in questions if q["问题"]], empty


# ---------- 清单里排第几 ----------

NUMBERED = re.compile(
    r"^\s{0,3}(?P<h>#{1,6}\s*)?(?:\*\*|__)?\s*(?:"
    r"\d{1,2}\s*[.、．)）](?!\d)"
    r"|[（(]\d{1,2}[)）]"
    r"|第\s*(?:\d{1,2}|[一二三四五六七八九十]{1,2})\s*[名位家款个]?\s*[：:、.\s]"
    r"|(?:TOP|NO\.?)\s*\d{1,2}\b"
    r")\s*", re.I)
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+\S")
BULLET = re.compile(r"^\s{0,3}[-*•·●▪◦]\s+")
ROW = re.compile(r"^\s*\|.*\|.*$")
RULE = re.compile(r"^\s*\|?\s*:?-{2,}")
CLOSING = re.compile(r"^\s*(?:#+\s*)?(?:\*\*)?\s*(?:总结|小结|总的来说|总体来看|综上|总之|最后|温馨提示|小贴士|提示|注意|建议|如果你|如果想|需要我|希望|以上)")


def find_items(lines, skip=()):
    """找出回答里的那张清单。返回 [(起始行, 结束行, 样式)]，按出现顺序。"""
    n = len(lines)
    free = [i for i in range(n) if i not in skip]
    numbered = [i for i in free if NUMBERED.match(lines[i]) and not CLOSING.match(NUMBERED.sub("", lines[i], 1))]
    if len(numbered) >= 2:
        starts, style = numbered, "编号"
    else:
        rows = [i for i in free if ROW.match(lines[i]) and not RULE.match(lines[i])]
        rows = [i for i in rows if not (i + 1 < n and RULE.match(lines[i + 1]))]
        heads = [i for i in free if HEADING.match(lines[i]) and not CLOSING.match(lines[i])]
        level = Counter(len(HEADING.match(lines[i]).group(1)) for i in heads).most_common(1)
        heads = [i for i in heads if len(HEADING.match(lines[i]).group(1)) == level[0][0]] if level else []
        bullets = [i for i in free if BULLET.match(lines[i])]
        if len(rows) >= 2:
            return [(i, i + 1, "表格") for i in rows]
        if len(heads) >= 2:
            starts, style = heads, "标题"
        elif len(bullets) >= 2:
            starts, style = bullets, "圆点"
        else:
            return []
    items = []
    for k, i in enumerate(starts):
        stop = starts[k + 1] if k + 1 < len(starts) else n
        headed = bool(HEADING.match(lines[i]))
        j = i + 1
        while j < stop:
            line = lines[j]
            if j in skip or CLOSING.match(line) or (HEADING.match(line) and not headed):
                break
            if headed and HEADING.match(line) and len(HEADING.match(line).group(1)) <= len(HEADING.match(lines[i]).group(1)):
                break
            if not headed and not line.strip():
                nxt = next((x for x in lines[j + 1:stop] if x.strip()), "")
                if style == "圆点" or not (nxt[:1].isspace() or BULLET.match(nxt) or ROW.match(nxt) or nxt.lstrip().startswith(">")):
                    break
            j += 1
        items.append((i, j, style))
    return items


def title_of(line, style):
    """清单里一条的名字。认不出来返回空。"""
    if style == "表格":
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        cells = [c for c in cells if c and not re.fullmatch(r"[\d.、#]+|序号|排名", c)]
        s = cells[0] if cells else ""
    else:
        s = BULLET.sub("", NUMBERED.sub("", line, 1), 1)
        s = re.sub(r"^\s*#+\s*", "", s)
    bold = re.match(r"\s*(?:\*\*|__)(.+?)(?:\*\*|__)", s)
    if bold:
        s = bold.group(1)
    elif style == "圆点":
        return ""
    else:
        s = re.split(r"[:：—–|｜，,。；;！!？?]|\s[-~]\s|\s{2,}", s.strip(), maxsplit=1)[0]
    s = re.sub(r"[（(][^（）()]*[）)]?\s*$", "", s.strip(" *_`#《》「」『』【】[]\"“”'：:")).strip()
    return s if 2 <= len(s) <= 16 and re.search(r"[\u4e00-\u9fffA-Za-z]", s) else ""


# ---------- 来源 ----------

PLATFORMS = [
    ("小红书", ("小红书",), ("xiaohongshu.com", "xhslink.com")),
    ("抖音", ("抖音",), ("douyin.com", "iesdouyin.com")),
    ("大众点评", ("大众点评",), ("dianping.com",)),
    ("美团", ("美团",), ("meituan.com",)),
    ("知乎", ("知乎",), ("zhihu.com",)),
    ("微博", ("微博",), ("weibo.com", "weibo.cn")),
    ("B站", ("B站", "b站", "哔哩哔哩"), ("bilibili.com", "b23.tv")),
    ("微信公众号", ("公众号", "微信文章"), ("mp.weixin.qq.com",)),
    ("百度百科", ("百度百科",), ("baike.baidu.com",)),
    ("百家号", ("百家号",), ("baijiahao.baidu.com",)),
    ("百度知道", ("百度知道",), ("zhidao.baidu.com",)),
    ("今日头条", ("今日头条", "头条号"), ("toutiao.com",)),
    ("快手", ("快手",), ("kuaishou.com",)),
    ("什么值得买", ("什么值得买",), ("smzdm.com",)),
    ("豆瓣", ("豆瓣",), ("douban.com",)),
    ("携程", ("携程",), ("ctrip.com",)),
    ("马蜂窝", ("马蜂窝",), ("mafengwo.cn",)),
    ("淘宝/天猫", (), ("taobao.com", "tmall.com")),
    ("京东", (), ("jd.com",)),
    ("搜狐", (), ("sohu.com",)),
    ("网易", (), ("163.com",)),
    ("新浪", (), ("sina.com.cn", "sina.cn")),
    ("腾讯新闻", (), ("news.qq.com", "new.qq.com")),
    ("澎湃新闻", (), ("thepaper.cn",)),
    ("36氪", ("36氪",), ("36kr.com",)),
    ("维基百科", ("维基百科",), ("wikipedia.org",)),
]
TLD = r"(?:com\.cn|net\.cn|org\.cn|com|cn|net|org|cc|co|io|tv|top|vip|shop|store|info|xyz|site|me|app)"
URL = re.compile(rf"https?://[^\s<>\"'）)】\]，。；、]+|(?<![\w@./-])(?:[a-z0-9-]+\.)+{TLD}\b(?:/[^\s<>\"'）)】\]，。；、]*)?", re.I)
SOURCE = re.compile(r"(?:^|[\s(（\[【>*\-])(?:信息|资料|数据|内容)?(?:来源|出处|参考资料|参考来源|参考链接|参考|引用|sources?|references?)\s*(?:\d+\s*)?[:：]\s*(.*)$", re.I)
READ_N = re.compile(r"参考(?:了)?\s*(\d{1,3})\s*(?:篇|个|条|份)")


def site_name(host):
    for name, _, domains in PLATFORMS:
        if any(host == d or host.endswith("." + d) for d in domains):
            return name
    parts = host.split(".")
    keep = 3 if len(parts) >= 3 and parts[-2] in ("com", "net", "org", "gov", "edu") and len(parts[-1]) == 2 else 2
    return ".".join(parts[-keep:])


def named_source(piece, mine_rx):
    piece = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", piece)
    piece = URL.sub("", piece)
    piece = re.sub(r"^\s*(?:[-*•]|\[?\d{1,2}\]?[.、)）]?)\s*", "", piece).strip(" *_`《》「」『』【】[]\"“”'：:。.-—")
    piece = re.sub(r"等$", "", piece).strip()
    if not piece or len(piece) > 30:
        return ""
    if mine_rx and mine_rx.search(piece):
        return f"你自己的渠道（{piece}）"
    for name, words, _ in PLATFORMS:
        if any(w in piece for w in words):
            return name
    return piece


def find_sources(lines, mine_rx=None, own_sites=()):
    """返回 ({来源: 怎么认出来的}, 自己的网址出现没有, 来源清单占了哪几行)。"""
    found, own, used = {}, False, set()

    def add(name, how):
        rank = {"网址": 0, "写明来源": 1, "正文提到": 2}
        if name and rank[how] < rank.get(found.get(name), 9):
            found[name] = how

    for m in URL.finditer("\n".join(lines)):
        host = host_of(m.group())
        if any(host == s or host.endswith("." + s) for s in own_sites):
            own = True
        else:
            add(site_name(host), "网址")
    i = 0
    while i < len(lines):
        m = SOURCE.search(lines[i])
        if not m:
            i += 1
            continue
        rest = m.group(1).strip()
        if rest:
            for piece in re.split(r"[、，,;；]|\s和\s|以及", URL.sub(" ", rest)):
                add(named_source(piece, mine_rx), "写明来源")
            used.add(i)
        else:
            used.add(i)
            j = i + 1
            while j < len(lines) and lines[j].strip() and j - i <= 15:
                piece = re.split(r"\s[-—–|｜]\s|[｜|]", lines[j])
                add(named_source(piece[-1], mine_rx) or named_source(piece[0], mine_rx), "写明来源")
                used.add(j)
                j += 1
            i = j - 1
        i += 1
    body = "\n".join(x for k, x in enumerate(lines) if k not in used)
    for name, words, _ in PLATFORMS:
        if any(w in body for w in words):
            add(name, "正文提到")
    return found, own, used


# ---------- 汇总 ----------

def sentence_at(text, pos, limit=90):
    a = max(text.rfind(c, 0, pos) for c in "。！？!?\n") + 1
    ends = [x for x in (text.find(c, pos) for c in "。！？!?\n") if x != -1]
    b = min(ends) + 1 if ends else len(text)
    s = re.sub(r"\s*\|\s*", " ", re.sub(r"\*\*|__|`|^\s*#+\s*", "", text[a:b].strip())).strip()
    s = BULLET.sub("", NUMBERED.sub("", s, 1), 1).strip()
    return s if len(s) <= limit else s[:limit] + "…"


def analyse(record_text, brands_text):
    mine, rivals, sites, notes = load_brands(brands_text)
    if not mine:
        raise ValueError("品牌文件里没写你自己的牌子。加一行：我的牌子：店名｜简称")
    questions, empty = parse_record(record_text)
    if not any(q["回答"] for q in questions):
        raise ValueError("记录表里还没有回答。把 AI 的回答原文贴到对应的“>>>”下面再来")
    finder = Finder(mine, rivals)
    mine_rx = re.compile("|".join(pattern(a) for a in sorted(mine, key=len, reverse=True)), re.I)
    labels = finder.labels
    stat = [{"回答": 0, "次数": 0, "排位": [], "清单外": 0, "没列清单": 0, "各家": Counter(), "各类": Counter()} for _ in labels]
    ai_total, cat_total, others, sources, reads = Counter(), Counter(), Counter(), {}, []
    absent, partial, direct, quotes, own_hits, counted = [], [], [], [], 0, 0
    for q in questions:
        if not q["回答"]:
            continue
        is_direct = bool(mine_rx.search(q["问题"])) or "品牌" in q["类别"]
        cat = "直接问品牌" if is_direct else (q["类别"] or "没分类")
        said, silent = [], []
        for a in q["回答"]:
            text = a["原文"]
            lines = text.split("\n")
            found, own, used = find_sources(lines, mine_rx, sites)
            starts = [0]
            for line in lines:
                starts.append(starts[-1] + len(line) + 1)
            # 网址里和来源清单里的字不算“提到”，来源另外数
            plain = URL.sub(lambda m: " " * len(m.group()), "\n".join(" " * len(x) if k in used else x for k, x in enumerate(lines)))
            hits = finder.find(plain)
            n = READ_N.search(text) or READ_N.search(a["备注"])
            if n:
                reads.append(int(n.group(1)))
            first = next((p for p, who in hits if who == 0), None)
            if first is not None and len(quotes) < 12:
                quotes.append({"ai": a["ai"], "问题": q["问题"], "原话": sentence_at(text, first)})
            if is_direct:
                continue
            counted += 1
            ai_total[a["ai"]] += 1
            cat_total[cat] += 1
            own_hits += own
            for name, how in found.items():
                sources.setdefault(name, Counter())[how] += 1
            items = find_items(lines, used)
            edges = [starts[i] for i, _, _ in items]
            seen = {}
            for pos, who in hits:
                stat[who]["次数"] += 1
                if who in seen:
                    continue
                k = bisect_right(edges, pos) - 1
                inside = k >= 0 and pos < starts[items[k][1]]
                seen[who] = k + 1 if inside else 0
            for who, place in seen.items():
                s = stat[who]
                s["回答"] += 1
                s["各家"][a["ai"]] += 1
                s["各类"][cat] += 1
                if place:
                    s["排位"].append([place, len(items)])
                else:
                    s["清单外" if items else "没列清单"] += 1
            (said if 0 in seen else silent).append(a["ai"])
            for i, _, style in items:
                t = title_of(lines[i], style)
                if t and not finder.find(t):
                    others[t] += 1
        if is_direct:
            direct.append(q["问题"])
        elif not said:
            absent.append({"问题": q["问题"], "类别": q["类别"], "问了": silent})
        elif silent:
            partial.append({"问题": q["问题"], "提到": said, "没提到": silent})
    brands = []
    for i, label in enumerate(labels):
        s = stat[i]
        brands.append({"名字": mine[0] if i == 0 else label, "是我": i == 0, "提到的回答": s["回答"], "次数": s["次数"],
                       "排位": s["排位"], "清单外": s["清单外"], "没列清单": s["没列清单"], "各家": dict(s["各家"]), "各类": dict(s["各类"])})
    return {
        "问题数": sum(1 for q in questions if q["回答"]), "回答数": counted, "直接问品牌": direct, "没填": empty,
        "各家回答数": dict(ai_total), "各类回答数": dict(cat_total), "牌子": brands,
        "清单里的其他名字": others.most_common(12),
        "来源": sorted(([k, sum(v.values()), "、".join(f"{h} {v[h]}" for h in ("网址", "写明来源", "正文提到") if v[h])] for k, v in sources.items()), key=lambda x: (-x[1], x[0])),
        "自己的网址": {"填了": bool(sites), "出现的回答": own_hits}, "参考篇数": reads,
        "一次没提到": absent, "只有部分提到": partial, "原话": quotes, "提醒": notes,
    }


def places(b, full=False):
    """排位写成一句话。次数少就全列，多了只说最靠前和排进前三的次数。"""
    ranks, out = b["排位"], []
    if ranks and len(ranks) <= 6:
        out.append("；".join(f"第 {p} 个（共 {n} 个）" for p, n in ranks) if full else "第 " + "、".join(str(p) for p, _ in ranks) + " 个")
    elif ranks:
        out.append(f"进清单 {len(ranks)} 次，最靠前第 {min(p for p, _ in ranks)} 个，排进前三 {sum(p <= 3 for p, _ in ranks)} 次")
    if b["清单外"]:
        out.append(f"{b['清单外']} 次提到了但没排进清单")
    if b["没列清单"]:
        out.append(f"{b['没列清单']} 次是在正文里顺带提到（那次回答没列清单）")
    return "；".join(out) or "—"


def render(r):
    me = r["牌子"][0]
    total = r["回答数"]
    out = []
    ais = "、".join(f"{k} {v}" for k, v in r["各家回答数"].items())
    out.append(f"共 {r['问题数']} 个问题、{total} 个算数的回答（{ais}）。")
    if r["直接问品牌"]:
        out.append(f"另有 {len(r['直接问品牌'])} 个问题直接问了你的牌子，不算进“有没有被提到”，放在最后请你核对内容。")
    if r["没填"]:
        out.append(f"有 {r['没填']} 格没贴回答，没算。")
    if 0 < total < 6:
        out.append("回答不到 6 个，样本太小，下面的数只能当个印象。")
    for n in r["提醒"]:
        out.append(f"提醒：{n}")
    if total:
        out.append(f"\n## 你的牌子：{me['名字']}")
        if me["提到的回答"]:
            out.append(f"- {total} 个回答里有 {me['提到的回答']} 个提到了你，一共提到 {me['次数']} 次")
        else:
            out.append(f"- {total} 个回答里，没有一个提到你")
        out.append("- 分开看：" + "，".join(f"{k} {me['各家'].get(k, 0)}/{v}" for k, v in r["各家回答数"].items()))
        if len(r["各类回答数"]) > 1 or "没分类" not in r["各类回答数"]:
            out.append("- 按问法看：" + "，".join(f"{k} {me['各类'].get(k, 0)}/{v}" for k, v in r["各类回答数"].items()))
        if me["提到的回答"]:
            out.append(f"- 在清单里的位置：{places(me, True)}")
        if len(r["牌子"]) > 1:
            out.append("\n## 和同行比\n| 名字 | 提到它的回答 | 一共几次 | 在清单里的位置 |\n|---|---|---|---|")
            for b in sorted(r["牌子"], key=lambda b: -b["提到的回答"]):
                name = b["名字"] + ("（你）" if b["是我"] else "")
                out.append(f"| {name} | {b['提到的回答']}/{total} | {b['次数']} | {places(b)} |")
        if r["清单里的其他名字"]:
            out.append("\n## 清单里还出现了这些名字\n我认不出它们是不是牌子，你自己看一眼，是同行就加进品牌文件再跑一次：")
            out.append("、".join(f"{t}（{c} 个回答）" for t, c in r["清单里的其他名字"]))
        out.append("\n## AI 参考了哪些来源")
        if r["来源"]:
            out.append("| 来源 | 出现在几个回答里 | 怎么认出来的 |\n|---|---|---|")
            out += [f"| {name} | {c} | {how} |" for name, c, how in r["来源"]]
            if any("正文提到" in how for _, _, how in r["来源"]):
                out.append("“正文提到”只说明回答里出现了这个平台的名字，不一定是它参考的来源。")
        else:
            out.append("这些回答里没有网址，也没写来源。问的时候加一句“请列出参考来源”，再问一遍。")
        if r["自己的网址"]["填了"]:
            c = r["自己的网址"]["出现的回答"]
            out.append(f"你自己的网址：出现在 {c} 个回答里。" if c else "你自己的网址：一次都没出现。")
        if r["参考篇数"]:
            out.append(f"能看出参考了多少资料的回答有 {len(r['参考篇数'])} 个：" + "、".join(f"{n} 篇" for n in r["参考篇数"]))
        if r["一次没提到"]:
            out.append("\n## 一次都没提到你的问题")
            out += [f"- {'[' + x['类别'] + '] ' if x['类别'] else ''}{x['问题']}（问了 {'、'.join(x['问了'])}）" for x in r["一次没提到"]]
        if r["只有部分提到"]:
            out.append("\n## 只有一部分 AI 提到你")
            out += [f"- {x['问题']}：提到的 {'、'.join(x['提到'])}；没提到的 {'、'.join(x['没提到'])}" for x in r["只有部分提到"]]
    if r["原话"]:
        out.append("\n## AI 是怎么说你的（请核对对不对）")
        out += [f"- {x['ai']}｜{x['问题']}：“{x['原话']}”" for x in r["原话"]]
    if r["直接问品牌"]:
        out.append("\n## 直接问你牌子的问题\n" + "\n".join(f"- {x}" for x in r["直接问品牌"]))
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("record", help="记录表：>>> 问题 / >>> 哪家 AI / 回答原文")
    p.add_argument("brands", help="品牌文件：我的牌子、同行、我的网址")
    p.add_argument("--json", action="store_true", help="输出成 JSON")
    a = p.parse_args()
    try:
        r = analyse(read_file(a.record), read_file(a.brands))
    except (OSError, ValueError) as e:
        print(f"没法统计：{e}", file=sys.stderr)
        return 2
    print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else render(r))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
