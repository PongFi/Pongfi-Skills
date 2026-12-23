#!/usr/bin/env python3
"""爆款口播拆解：把一条口播文字稿数清楚——多少字、大概多长、前 3 秒和前 15 秒说到哪、句子长短、问句数字和「你」出现在哪、结尾有没有引导。只用标准库，不联网。"""
import argparse
import json
import re
import sys
from bisect import bisect_right
from pathlib import Path
from statistics import median

# ---------- 读进来、洗干净 ----------

WIDE = {c: c - 0xFEE0 for c in [*range(0xFF10, 0xFF1A), *range(0xFF21, 0xFF3B), *range(0xFF41, 0xFF5B)]}
WIDE[0xFF05] = ord("%")
WIDE[0x3000] = ord(" ")

TS = r"(?:\d{1,2}:)?\d{1,2}:\d{2}(?:[.,]\d{1,3})?"
SRT_RANGE = re.compile(rf"^\s*({TS})\s*-->\s*({TS})")
LEAD_TS = re.compile(rf"^\s*(?:(?:说话人|发言人|speaker)\s*\d*\s*)?[\[【(（]?\s*({TS})\s*[\]】)）]?\s*[:：\-–—]?\s*(.*)$", re.I)
META = re.compile(r"^\s*(标题|账号|作者|博主|点赞|播放|收藏|评论|转发|分享|日期|发布时间|链接|倍数|话题|来源)\s*[:：]")
SEPARATOR = re.compile(r"^\s*(?:={3,}|-{3,}|\*{3,}|(?:#+\s*)?第\s*[0-9一二三四五六七八九十]+\s*条)")
URL = re.compile(r"https?://\S+")
TAG = re.compile(r"[#＃][^\s#＃]+")
AT = re.compile(r"@[^\s@]+")
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")
NONSPEECH = "画面|镜头|字幕|音乐|音效|BGM|bgm|配乐|转场|笑|掌声|停顿|动作|特写|空镜"
NOTE = re.compile(rf"[（(\[【][^（）()\[\]【】]{{0,24}}(?:{NONSPEECH})[^（）()\[\]【】]{{0,24}}[）)\]】]")


def read_file(path):
    data = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("文件编码认不出来，请另存为 UTF-8")


def seconds(ts):
    parts = ts.replace(",", ".").split(":")
    total = 0.0
    for p in parts:
        total = total * 60 + float(p)
    return total


def clean_line(line, removed):
    line = line.translate(WIDE)
    for rx, key in ((URL, "链接"), (TAG, "话题标签"), (AT, "@"), (NOTE, "画面和音效备注"), (EMOJI, "表情")):
        found = rx.findall(line)
        if found:
            removed[key] = removed.get(key, 0) + len(found)
            line = rx.sub("", line)
    return line.strip()


def parse(raw):
    """把粘贴进来的东西拆成一段段带（或不带）时间的文字。返回 (段落, 资料行, 去掉的东西, 提醒)。"""
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = raw.split("\n")
    has_srt = any(SRT_RANGE.match(x) for x in lines)
    use_lead = has_srt or sum(1 for x in lines if LEAD_TS.match(x)) >= 2
    titles = 0
    cues, meta, removed, notes = [], {}, {}, []
    pending = None
    separators = 0
    for line in lines:
        s = line.strip()
        if not s or s.upper().startswith("WEBVTT"):
            continue
        if has_srt and re.fullmatch(r"\d+", s):
            continue
        if SEPARATOR.match(s):
            separators += 1
            continue
        m = META.match(s)
        if m:
            meta[m.group(1)] = s[m.end():].strip()
            titles += m.group(1) == "标题"
            continue
        m = SRT_RANGE.match(s)
        if m:
            pending = (seconds(m.group(1)), seconds(m.group(2)))
            continue
        m = LEAD_TS.match(s) if use_lead else None
        if m:
            text = clean_line(m.group(2), removed)
            start = seconds(m.group(1))
            if text:
                cues.append({"start": start, "end": None, "text": text})
                pending = None
            else:
                pending = (start, None)
            continue
        text = clean_line(s, removed)
        if not text:
            continue
        if pending:
            cues.append({"start": pending[0], "end": pending[1], "text": text})
            pending = None
        elif cues:
            cues[-1]["text"] += "\n" + text
        else:
            cues.append({"start": None, "end": None, "text": text})
    if separators or titles > 1:
        notes.append("看起来贴了不止一条稿子（有分隔线或“第几条”）。这里一次拆一条，几条混在一起，时长和位置都会算错。")
    return cues, meta, removed, notes


# ---------- 数字、句子、时间 ----------

UNIT = re.compile(r"[\u4e00-\u9fff]|\d|[A-Za-z]+")
CN_NUM = "零一二两三四五六七八九十百千万亿"
MEASURE = "个|条|步|招|种|件|点|句|天|周|年|月|倍|分钟|秒|块|元|次|岁|斤|人|家|款|套|层|段|集|期|遍|成"
NUMBER = re.compile(
    r"\d+(?:\.\d+)?\s*(?:%|万|亿|千|百|倍|块|元|岁|天|小时|分钟|秒|个|条|步|招|种|年|月|次|人|斤|公斤|米|w|k)?"
    rf"|百分之[{CN_NUM}点]+"
    rf"|第[{CN_NUM}]+"
    rf"|(?:[两三四五六七八九十半]|一[十百千万亿])[{CN_NUM}]*(?:{MEASURE})"
    r"|[一二两三四五六七八九十百]+千?[万亿]",
    re.I,
)
YOU = re.compile(r"你们|你|您")
ME = re.compile(r"我们|咱们|我|咱")
ENDERS = "。！？!?；;…"
MARKERS = {
    "转折": re.compile(r"但是|可是|不过|然而|没想到|结果(?!是)|其实|说白了|偏偏|反而"),
    "列点": re.compile(r"第[一二三四五六七八九十\d]+(?:种|个|步|招|条|点|件|类|次|是)?(?=[，,、：:\s。]|$)|第[一二三四五六七八九十\d]+(?:种|个|步|招|条|点|件|类)|首先|其次|接下来|再一个|最后一[个步招条点]|最后(?=[，,、：:])"),
    "举例": re.compile(r"比如|举个例子|打个比方|就像|拿我来说|你看(?=[，,：:！!])"),
    "收束": re.compile(r"所以|总之|总结一下|总结一句|一句话总结|记住|说到底|归根结底"),
}
FEELING = re.compile(r"真的|太(?![阳太极空平])|绝了|离谱|崩溃|后悔|气死|救命|天哪|千万|一定要|居然|竟然|吓|爽|心疼|扎心|[！!]")
CTA = {
    "要关注": ["关注", "下期", "下一期", "合集", "系列", "追更"],
    "要点赞": ["点赞", "点个赞", "双击", "点个小心心"],
    "要收藏": ["收藏", "存下来", "存起来", "截图", "先码住", "码住"],
    "要评论": ["评论区", "评论", "留言", "扣1", "扣个1", "扣一", "打在公屏"],
    "要转发": ["转发", "分享给", "发给", "转给"],
    "引去别处": ["私信", "主页", "橱窗", "小黄车", "链接", "置顶", "群里", "进群"],
}
QUESTION_WORDS = re.compile(r"为什么|为啥|怎么回事|凭什么|是不是|有没有|能不能|会不会|要不要|对不对|难道")


def weights(text):
    w = [0] * len(text)
    for m in UNIT.finditer(text):
        w[m.start()] = 2 if m.group()[0].isascii() and m.group()[0].isalpha() else 1
    return w


def count_units(text):
    return sum(weights(text))


def split_sentences(text):
    spans = [(m.start(), m.end()) for m in re.finditer(rf"[^{ENDERS}\n]+[{ENDERS}]*", text) if m.group().strip(f" {ENDERS}")]
    return spans


def split_on_spaces(text, spans):
    out = []
    for a, b in spans:
        cut = a
        for m in re.finditer(r"\s+", text[a:b]):
            i, j = a + m.start(), a + m.end()
            left, right = text[i - 1] if i > a else "", text[j] if j < b else ""
            if left and right and not (left.isascii() and left.isalnum()) and not (right.isascii() and right.isalnum()):
                if text[cut:i].strip():
                    out.append((cut, i))
                cut = j
        if text[cut:b].strip():
            out.append((cut, b))
    return out


def timeline(cues, rate_sec, notes):
    """把所有段落接成一整段文字，并给每个字一个大概的秒数。"""
    text = "\n".join(c["text"] for c in cues)
    w = weights(text)
    starts = [c["start"] for c in cues]
    stamped = [s for s in starts if s is not None]
    timed = len(stamped) >= 2 and None not in starts and all(a <= b for a, b in zip(stamped, stamped[1:]))
    if stamped and not timed:
        notes.append("时间戳不全或前后颠倒，改按语速估时间。")
    t = [0.0] * len(text)
    if not timed:
        acc = 0
        for i, x in enumerate(w):
            t[i] = acc / rate_sec
            acc += x
        return text, w, t, acc / rate_sec, False
    base = stamped[0]
    if base > 10:
        notes.append(f"第一句的时间是 {fmt(base)}，按它当 0 秒算。")
    else:
        base = 0.0
    pos = 0
    end_time = 0.0
    for k, c in enumerate(cues):
        n = len(c["text"])
        units = sum(w[pos:pos + n]) or 1
        start = c["start"] - base
        if c["end"] is not None and c["end"] > c["start"]:
            dur = c["end"] - c["start"]
        elif k + 1 < len(cues) and cues[k + 1]["start"] > c["start"]:
            dur = cues[k + 1]["start"] - c["start"]
        else:
            dur = units / rate_sec
        acc = 0
        for i in range(pos, pos + n):
            t[i] = start + dur * acc / units
            acc += w[i]
        if pos + n < len(text):
            t[pos + n] = start + dur
        end_time = max(end_time, start + dur)
        pos += n + 1
    return text, w, t, end_time, True


def fmt(sec):
    sec = max(0, int(round(sec)))
    return f"{sec // 60}:{sec % 60:02d}"


def first_unit(w, a, b):
    for i in range(a, b):
        if w[i]:
            return i
    return a


# ---------- 拆 ----------

def analyse(raw, per_minute=270, window=None):
    if per_minute <= 0:
        raise ValueError("语速要大于 0")
    cues, meta, removed, notes = parse(raw)
    if not cues:
        raise ValueError("没有找到口播文字")
    text, w, t, duration, timed = timeline(cues, per_minute / 60, notes)
    total = sum(w)
    if total == 0:
        raise ValueError("没有找到口播文字")
    spans = split_sentences(text)
    no_punct = False
    if spans and total / len(spans) > 35 and re.search(r"[\u4e00-\u9fff]\s+[\u4e00-\u9fff]", text):
        spans = split_on_spaces(text, spans)
        no_punct = True
        notes.append("原稿几乎没有标点，按空格和换行断的句，句子长短只能参考。")
    sents = []
    for a, b in spans:
        s = text[a:b].strip()
        i = first_unit(w, a, b)
        core = s.rstrip(f" {ENDERS}")
        bare = not re.search(rf"[{ENDERS}，,]", s)
        q = s.rstrip().endswith(("？", "?")) or core.endswith(("吗", "呢")) or ((no_punct or bare) and bool(QUESTION_WORDS.search(core)))
        sents.append({"句": len(sents) + 1, "文字": s, "字数": count_units(s), "开始秒": round(t[i], 1),
                      "问句": q, "_a": a, "_b": b})
    starts = [x["_a"] for x in sents]

    def where(offset):
        k = max(0, bisect_right(starts, offset) - 1)
        return sents[k]["句"], round(t[min(offset, len(t) - 1)], 1)

    def hits(rx):
        out = []
        for m in rx.finditer(text):
            k, sec = where(m.start())
            out.append({"词": m.group().strip(), "句": k, "秒": sec})
        return out

    def word_hits(words):
        rx = re.compile("|".join(sorted(map(re.escape, words), key=len, reverse=True)))
        return hits(rx)

    numbers, you, me = hits(NUMBER), hits(YOU), hits(ME)
    for s in sents:
        s["数字"] = sum(1 for x in numbers if x["句"] == s["句"])
        s["你"] = sum(1 for x in you if x["句"] == s["句"])
    markers = {k: hits(v) for k, v in MARKERS.items()}
    feeling = hits(FEELING)
    questions = [{"句": s["句"], "秒": s["开始秒"], "文字": s["文字"]} for s in sents if s["问句"]]

    def opening(limit):
        cut = next((i for i in range(len(text)) if w[i] and t[i] >= limit), len(text))
        part = text[:cut].strip()
        upto = [s for s in sents if s["开始秒"] < limit]
        last = upto[-1]["句"] if upto else 1
        return {
            "秒": limit, "文字": part.replace("\n", " "), "到第几句": last,
            "有你": any(x["秒"] < limit for x in you),
            "有问句": any(q["秒"] < limit for q in questions),
            "有数字": any(x["秒"] < limit for x in numbers),
            "有转折": any(x["秒"] < limit for x in markers["转折"]),
        }

    lengths = [s["字数"] for s in sents]
    buckets = {"8 字以内": 0, "9–15 字": 0, "16–22 字": 0, "超过 22 字": 0}
    for n in lengths:
        key = "8 字以内" if n <= 8 else "9–15 字" if n <= 15 else "16–22 字" if n <= 22 else "超过 22 字"
        buckets[key] += 1
    longest = sorted(sents, key=lambda s: -s["字数"])[:3]
    clauses = [c.strip() for s in sents for c in re.split(r"[，,、；;：:“”\"]+", s["文字"]) if count_units(c)]
    clause_len = [count_units(c) for c in clauses] or [0]
    long_clauses = [c for c in clauses if count_units(c) > 15]

    tail_from = duration * 0.85
    tail = [s for s in sents if s["开始秒"] >= tail_from]
    if len(tail) < 2:
        tail = sents[-2:]
    tail = tail[-4:]
    tail_start = tail[0]["句"]
    cta = []
    for kind, words in CTA.items():
        for x in word_hits(words):
            cta.append({"类型": kind, **x, "在结尾": x["句"] >= tail_start})
    cta.sort(key=lambda x: (x["句"], x["秒"]))

    if window is None:
        window = 5 if duration <= 60 else 10 if duration <= 180 else 30
    rows = []
    n_win = max(1, int(duration // window) + (1 if duration % window else 0))
    for k in range(n_win):
        a, b = k * window, (k + 1) * window
        inside = lambda xs: sum(1 for x in xs if a <= x["秒"] < b)
        rows.append({
            "时间": f"{fmt(a)}–{fmt(min(b, duration))}",
            "字数": sum(w[i] for i in range(len(text)) if w[i] and a <= t[i] < b),
            "新句": sum(1 for s in sents if a <= s["开始秒"] < b),
            "问句": inside(questions), "数字": inside(numbers), "你": inside(you),
            "转折列点": inside(markers["转折"]) + inside(markers["列点"]),
            "情绪": inside(feeling),
        })

    news = sorted({x["秒"] for x in numbers + markers["转折"] + markers["列点"] + markers["举例"]} | {q["秒"] for q in questions})
    gaps = []
    edges = [0.0] + news + [duration]
    for a, b in zip(edges, edges[1:]):
        if b - a >= 12:
            gaps.append({"从": fmt(a), "到": fmt(b), "秒数": round(b - a)})

    if total < 30:
        notes.append(f"只有 {total} 个字，不像一条完整的口播稿，拆出来的东西只能参考。")
    if duration > 600:
        notes.append(f"约 {fmt(duration)}，超过 10 分钟，不太像短视频口播。按原样拆，但结构表会很长。")
    if not timed:
        notes.append(f"没有时间戳，秒数都是按每分钟 {per_minute:g} 字估的，真实视频里有停顿和画面，会有出入。")
    if removed:
        notes.append("这些不算口播，没数进去：" + "、".join(f"{k} {v} 处" for k, v in removed.items()) + "。")

    for s in sents:
        s.pop("_a"), s.pop("_b")
    return {
        "总览": {
            "字数": total, "句数": len(sents), "时长秒": round(duration, 1), "时长": fmt(duration),
            "有时间戳": timed, "每分钟字数": round(total / duration * 60) if duration else 0,
            "估算语速": per_minute, "资料": meta,
        },
        "前3秒": opening(3), "前15秒": opening(15),
        "句子长短": {
            "平均": round(sum(lengths) / len(lengths), 1), "中位": median(lengths), "最长": max(lengths),
            "分布": buckets,
            "小句": {"个数": len(clauses), "平均": round(sum(clause_len) / len(clause_len), 1),
                   "超过15字": len(long_clauses), "超过15字的": long_clauses[:3]},
            "最长的几句": [{"句": s["句"], "字数": s["字数"], "文字": s["文字"]} for s in longest],
        },
        "问句": questions,
        "数字": numbers,
        "你": {"次数": len(you), "第一次秒": you[0]["秒"] if you else None, "第一次句": you[0]["句"] if you else None,
               "每百字": round(len(you) / total * 100, 1)},
        "我": {"次数": len(me), "第一次秒": me[0]["秒"] if me else None, "每百字": round(len(me) / total * 100, 1)},
        "段落信号": markers,
        "情绪": feeling,
        "节奏": {"每格秒数": window, "表": rows, "空档": gaps},
        "结尾": {"从第几句": tail_start, "开始秒": tail[0]["开始秒"], "文字": [s["文字"] for s in tail],
               "引导": [x for x in cta if x["在结尾"]], "中途引导": [x for x in cta if not x["在结尾"]]},
        "逐句": sents,
        "提醒": notes,
    }


# ---------- 打印 ----------

def show_hits(xs, limit=8):
    if not xs:
        return "没有"
    out = [f"第{x['句']}句 {fmt(x['秒'])}「{x.get('词') or x.get('文字')}」" for x in xs[:limit]]
    more = f" 等 {len(xs)} 处" if len(xs) > limit else ""
    return "、".join(out) + more


def yes(b):
    return "有" if b else "没有"


def render(r):
    o = r["总览"]
    lines = ["== 总览 =="]
    lines.append(f"口播字数：{o['字数']}（汉字和数字一个算一个，英文单词算两个）")
    if o["有时间戳"]:
        lines.append(f"时长：按时间戳约 {o['时长']}，实际语速每分钟约 {o['每分钟字数']} 字")
    else:
        lines.append(f"时长：约 {o['时长']}（按每分钟 {o['估算语速']:g} 字估）")
    lines.append(f"句子：{o['句数']} 句")
    if o["资料"]:
        lines.append("资料：" + "；".join(f"{k} {v}" for k, v in o["资料"].items()))
    for key in ("前3秒", "前15秒"):
        x = r[key]
        lines += ["", f"== 前 {x['秒']} 秒（说到第 {x['到第几句']} 句）==", f"「{x['文字']}」",
                  f"你：{yes(x['有你'])}　问句：{yes(x['有问句'])}　数字：{yes(x['有数字'])}　转折：{yes(x['有转折'])}"]
    s = r["句子长短"]
    lines += ["", "== 句子长短 ==", f"平均 {s['平均']} 字，中位 {s['中位']:g} 字，最长 {s['最长']} 字",
              "　".join(f"{k} {v} 句（{v / o['句数']:.0%}）" for k, v in s["分布"].items())]
    lines += [f"最长：第{x['句']}句（{x['字数']} 字）「{x['文字']}」" for x in s["最长的几句"]]
    c = s["小句"]
    lines.append(f"按逗号断开的小句（一口气念的长度）：{c['个数']} 个，平均 {c['平均']} 字，超过 15 字的 {c['超过15字']} 个"
                 + ("：" + "、".join(f"「{x}」" for x in c["超过15字的"]) if c["超过15字的"] else ""))
    lines += ["", "== 出现在哪（秒数" + ("按时间戳" if o["有时间戳"] else "是估的") + "）=="]
    lines.append(f"问句 {len(r['问句'])} 处：" + show_hits(r["问句"]))
    lines.append(f"数字 {len(r['数字'])} 处：" + show_hits(r["数字"]))
    y, m = r["你"], r["我"]
    lines.append(f"「你」{y['次数']} 次，每百字 {y['每百字']} 次" + (f"，第一次在 {fmt(y['第一次秒'])}（第{y['第一次句']}句）" if y["次数"] else ""))
    lines.append(f"「我」{m['次数']} 次，每百字 {m['每百字']} 次" + (f"，第一次在 {fmt(m['第一次秒'])}" if m["次数"] else ""))
    for k, v in r["段落信号"].items():
        lines.append(f"{k}：" + show_hits(v))
    lines.append("情绪和感叹：" + show_hits(r["情绪"]))
    n = r["节奏"]
    lines += ["", f"== 节奏（每 {n['每格秒数']} 秒一格）==", "| 时间 | 字数 | 新句 | 问句 | 数字 | 你 | 转折列点 | 情绪 |", "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {x['时间']} | {x['字数']} | {x['新句']} | {x['问句']} | {x['数字']} | {x['你']} | {x['转折列点']} | {x['情绪']} |" for x in n["表"]]
    if n["空档"]:
        lines.append("超过 12 秒没有新数字、问句、转折或例子：" + "、".join(f"{g['从']}–{g['到']}（{g['秒数']} 秒）" for g in n["空档"]))
    e = r["结尾"]
    lines += ["", f"== 结尾（第 {e['从第几句']} 句起，约 {fmt(e['开始秒'])}）=="]
    lines += [f"「{x}」" for x in e["文字"]]
    lines.append("结尾引导：" + ("、".join(f"{x['类型']}（{x['词']}）" for x in e["引导"]) or "没有"))
    if e["中途引导"]:
        lines.append("中途提到互动的词（不一定是在要互动，自己看上下文）：" + "、".join(f"第{x['句']}句 {x['类型']}（{x['词']}）" for x in e["中途引导"]))
    lines += ["", "== 逐句 =="]
    for x in r["逐句"]:
        tags = "".join(f"[{t}]" for t, ok in (("问", x["问句"]), ("数", x["数字"]), ("你", x["你"])) if ok)
        lines.append(f"{x['句']:>3}  {fmt(x['开始秒'])}  {x['字数']:>2}字  {x['文字']} {tags}".rstrip())
    if r["提醒"]:
        lines += ["", "== 提醒 =="] + [f"- {x}" for x in r["提醒"]]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", help="文字稿文件，写 - 就从标准输入读")
    p.add_argument("--per-minute", type=float, default=270, help="每分钟念几个字，默认 270（约每秒 4.5 字）")
    p.add_argument("--window", type=float, help="节奏表每格几秒，默认按时长自动选")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if a.per_minute <= 0 or (a.window is not None and a.window <= 0):
        p.error("--per-minute 和 --window 要大于 0")
    try:
        r = analyse(read_file(a.file), a.per_minute, a.window)
    except (OSError, ValueError) as e:
        print(f"拆不了：{e}", file=sys.stderr)
        return 2
    print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else render(r))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
