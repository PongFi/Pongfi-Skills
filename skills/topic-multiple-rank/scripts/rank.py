#!/usr/bin/env python3
"""对标选题倍数榜：把几个同行账号的视频，按「这条的点赞 ÷ 这个账号平时的点赞」重新排队。只用标准库，不联网。"""
import argparse
import csv
import datetime
import json
import re
import statistics
import sys
from pathlib import Path

MIN_ROWS = 5     # 一个账号少于这么多条，「平时点赞」算不准
HIGH = 3.0       # 倍数到这个数，算明显超出平时
PLAIN = 1.5      # 倍数不到这个数，算平常发挥
SMALL_BASE = 30  # 平时点赞低于这个数，倍数容易虚高
FRESH_DAYS = 3   # 发出来不到这么多天，点赞多半还在涨
NO_ACCOUNT = "没写账号"

NUM = r"\d+(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
UNIT = r"(?:万|亿|千|[wWkK])"
AMOUNT = rf"(?:{NUM})\s?{UNIT}?\+?"
AMOUNT_RE = re.compile(rf"^({NUM})\s?({UNIT})?(\+)?$")
SCALE = {"万": 10000, "w": 10000, "亿": 100000000, "千": 1000, "k": 1000}
FULLWIDTH = str.maketrans("０１２３４５６７８９＋．ｗｋＷＫ", "0123456789+.wkWK")

LABEL = r"(点赞|获赞|收藏|评论|赞)(?:数|量)?"
LABEL_KEY = {"点赞": "likes", "获赞": "likes", "赞": "likes", "收藏": "favs", "评论": "comments"}
FORWARD = re.compile(rf"{LABEL}\s*[:：]?\s*({AMOUNT})")
BACKWARD = re.compile(rf"({AMOUNT})\s*(?:个|次|条)?\s*{LABEL}")
# 表头里出现这些字，就认作对应的一列；越靠前越优先
COLUMNS = [
    ("likes", ("点赞", "获赞", "赞", "like")),
    ("favs", ("收藏", "favorite", "save")),
    ("comments", ("评论", "comment")),
    ("date", ("日期", "时间", "发布", "date")),
    ("topic", ("题材", "选题", "话题", "分类", "topic")),
    ("account", ("账号", "博主", "作者", "达人", "号主", "account", "author")),
    ("title", ("标题", "文案", "作品", "视频", "title")),
]
ACCOUNT_MARK = re.compile(r"^(?:#{1,6}\s*|@|(?:账号|博主|作者|同行|对标)\s*\d*\s*[:：]\s*)(.+)$")
BRACKET = re.compile(r"^[【\[]([^】\]]+)[】\]]\s*[:：]?$")
FANS = re.compile(rf"[\s（(,，｜|·]*粉丝(?:数|量)?\s*[:：]?\s*{AMOUNT}[）)]?\s*$")
BULLET = re.compile(r"^\s*(?:\d{1,3}[.、)）]\s*(?=\D)|[-*•·]\s+|[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]\s*)")
DATE = re.compile(r"(?<![\d.])(?:(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})日?|(\d{1,2})月(\d{1,2})日?|(\d{2})[-/](\d{2}))(?![\d.万wWkK])")
MEASURE = "个条种款步分天年月小块元招件倍次岁%集期位名家"
EDGE = " \t|｜,，;；:：-—·"
PINNED = re.compile(r"^\s*[\[【（(]?置顶[\]】）)]?[\s:：|｜]+|[\s|｜]+[\[【（(]?置顶[\]】）)]?\s*$|[\[【（(]置顶[\]】）)]")


def amount(text):
    """「1.2万」「3.4w」「10万+」「1,234」→ (整数, 是不是「至少」)；认不出返回 None。"""
    s = text.translate(FULLWIDTH).strip()
    s = re.sub(r"^(?:点赞|获赞|赞)(?:数|量)?\s*[:：]?\s*", "", s)
    s = re.sub(r"\s*(?:个|次)?\s*(?:点赞|赞)$", "", s)
    m = AMOUNT_RE.match(s)
    if not m:
        return None
    value = float(m.group(1).replace(",", ""))
    unit = (m.group(2) or "").lower()
    if not unit and value != int(value):
        return None  # 点赞不会有小数，「6.3」多半是标题里的版本号
    return int(round(value * SCALE.get(unit, 1))), bool(m.group(3))


def take_date(text):
    """找出一行里的日期，返回 (年或 None, 月, 日) 和去掉日期后的文字。"""
    m = DATE.search(text)
    if not m:
        return None, text
    year, month, day = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (None, m.group(4) or m.group(6), m.group(5) or m.group(7))
    month, day = int(month), int(day)
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None, text
    rest = text[:m.start()] + " " + re.sub(r"^\s*\d{1,2}[:：]\d{2}(?:[:：]\d{2})?", "", text[m.end():])  # 日期后面跟着的几点几分也去掉
    return (int(year) if year else None, month, day), rest.strip()


def column_of(cell):
    cell = cell.strip().lower()
    for key, names in COLUMNS:
        if any(n in cell for n in names):
            return key
    return None


def split_cells(line, delim):
    if delim == ",":
        return [c.strip() for c in next(csv.reader([line]))]
    line = line.strip()
    if delim == "|":
        line = line.strip("|")
    return [c.strip() for c in line.split(delim)]


def find_header(lines):
    """第一行像表头（有「标题」和「点赞」两列）就按表格读；返回 (分隔符, 列名表)。"""
    first = next((l for l in lines if l.strip()), "")
    for delim in ("\t", "|", ",", "，"):
        probe = first.replace("｜", "|") if delim == "|" else first
        if delim not in probe:
            continue
        cols = [column_of(c) for c in split_cells(probe, delim)]
        if "likes" in cols and "title" in cols:
            return delim, cols
    return None, None


def account_name(line):
    """这一行是不是在报账号名；是就返回名字。"""
    m = ACCOUNT_MARK.match(line) or BRACKET.match(line)
    if m:
        return FANS.sub("", m.group(1)).strip(EDGE + "：:") or None
    if FANS.search(line):
        return FANS.sub("", line).strip(EDGE) or None
    return None


def looks_like_name(line):
    return len(line) <= 14 and not re.search(r"[？！。，,?!]", line)


def parse_table(lines, delim, cols):
    rows, problems, current, seen_header = [], [], None, False
    has_account = "account" in cols
    for no, raw in enumerate(lines, 1):
        line = raw.translate(FULLWIDTH)
        if delim == "|":
            line = line.replace("｜", "|")
        if not line.strip():
            continue
        cells = split_cells(line, delim)
        if all(re.fullmatch(r":?-{2,}:?", c) or not c for c in cells):
            continue
        if [column_of(c) for c in cells] == cols:
            seen_header = True
            continue
        if len(cells) == 1 and not has_account:
            name = account_name(cells[0]) or (cells[0] if looks_like_name(cells[0]) else None)
            if name:
                current = name
                continue
        if len(cells) > len(cols) and "title" in cols:  # 标题里自带分隔符，把多出来的并回标题
            i, extra = cols.index("title"), len(cells) - len(cols)
            cells = cells[:i] + [delim.join(cells[i:i + extra + 1])] + cells[i + extra + 1:]
        cells += [""] * (len(cols) - len(cells))
        get = lambda key: cells[cols.index(key)] if key in cols else ""
        if has_account and get("account"):
            current = get("account")
        liked = amount(get("likes"))
        if not get("title") or liked is None:
            problems.append((no, raw.strip(), "没有标题" if not get("title") else "点赞数没认出来"))
            continue
        date, _ = take_date(get("date"))
        rows.append(make_row(current, get("title"), liked, date, amount(get("favs")), amount(get("comments")), get("topic"), no))
    return rows, problems


def take_pin(text):
    """用户标了「置顶」的，记下来，再把这两个字从标题里拿掉。"""
    rest = PINNED.sub(" ", text)
    return rest != text, rest.strip()


def make_row(account, title, liked, date=None, favs=None, comments=None, topic="", line=0, pinned=False):
    mark, title = take_pin(title)
    return {"账号": account or NO_ACCOUNT, "标题": title.strip(EDGE), "点赞": liked[0], "至少": liked[1], "日期": date, "置顶": pinned or mark,
            "收藏": favs[0] if favs else None, "评论": comments[0] if comments else None, "题材": topic.strip(), "行": line}


def labelled(text):
    """读「点赞 3200 收藏 500」或「3200赞」这种带名字的数，返回 (数值表, 剩下的文字)。"""
    best = max((list(FORWARD.finditer(text)), list(BACKWARD.finditer(text))), key=len)
    if not best:
        return {}, text
    forward = best[0].re is FORWARD
    found, rest, cut = {}, [], 0
    for m in best:
        label, value = (m.group(1), m.group(2)) if forward else (m.group(2), m.group(1))
        parsed = amount(value)
        if parsed is None:
            continue
        found.setdefault(LABEL_KEY[label], parsed)
        rest.append(text[cut:m.start()])
        cut = m.end()
    rest.append(text[cut:])
    return found, " ".join(rest)


def read_line(text):
    """从一行里拆出标题和点赞。返回 (标题, 数值表)；数值表里没有 likes 就是没认出点赞。"""
    found, rest = labelled(text)
    rest = rest.strip(EDGE)
    if "likes" in found:
        return rest, found
    fields = [f.strip() for f in re.split(r"\t|\s*[|｜]\s*|\s{2,}", rest) if f.strip()]
    numbers = [f for f in fields if amount(f)]
    if len(fields) > 1 and numbers:
        found["likes"] = amount(numbers[0])
        return " ".join(f for f in fields if not amount(f)).strip(EDGE), found
    m = re.match(rf"^(.*?\S)[\s,，:：]+({AMOUNT})$", rest)
    if m and amount(m.group(2)):
        found["likes"] = amount(m.group(2))
        return m.group(1).strip(EDGE), found
    m = re.match(rf"^({AMOUNT})[\s,，:：]+(\S.*)$", rest)
    if m and amount(m.group(1)) and m.group(2)[0] not in MEASURE:
        found["likes"] = amount(m.group(1))
        return m.group(2).strip(EDGE), found
    m = re.match(rf"^(.*?\D)((?:{NUM})\s?{UNIT}\+?)$", rest)
    if m and amount(m.group(2)):
        found["likes"] = amount(m.group(2))
        return m.group(1).strip(EDGE), found
    return rest, found


def parse_free(lines):
    rows, problems, guessed, current, waiting = [], [], [], None, None  # waiting：还没等到点赞的一行文字

    def settle(as_account):
        nonlocal current, waiting
        if waiting is None:
            return
        no, text = waiting
        if as_account and looks_like_name(text):
            current = text
            guessed.append((no, text))
        else:
            problems.append((no, text, "这行没写点赞数"))
        waiting = None

    for no, raw in enumerate(lines, 1):
        line = BULLET.sub("", raw.translate(FULLWIDTH)).strip()
        if not line:
            continue
        name = account_name(line)
        if name:
            settle(False)
            current = name
            continue
        pinned, line = take_pin(line)
        date, text = take_date(line)
        alone = amount(text.strip(EDGE))
        if alone is not None:  # 这行只有一个数：它是上一行标题的点赞
            if waiting:
                rows.append(make_row(current, waiting[1], alone, date, line=waiting[0], pinned=pinned))
                waiting = None
            else:
                problems.append((no, raw.strip(), "只有数字，不知道是哪条视频的"))
            continue
        title, found = read_line(text)
        if "likes" in found and not title and waiting:  # 「点赞 860 收藏 420」单独占一行：也是上一行标题的
            rows.append(make_row(current, waiting[1], found["likes"], date, found.get("favs"), found.get("comments"), line=waiting[0], pinned=pinned))
            waiting = None
            continue
        if "likes" not in found or not title:
            settle(True)
            waiting = (no, text.strip(EDGE))
            continue
        settle(True)
        rows.append(make_row(current, title, found["likes"], date, found.get("favs"), found.get("comments"), line=no, pinned=pinned))
    settle(False)
    return rows, problems, guessed


def parse(text):
    """把粘贴进来的文字读成一行一条视频。返回 (视频表, 没认出来的行, 猜成账号名的行)。"""
    lines = text.splitlines()
    delim, cols = find_header(lines)
    rows, problems, guessed = (*parse_table(lines, delim, cols), []) if cols else parse_free(lines)
    seen, unique = set(), []
    for r in rows:
        key = (r["账号"], r["标题"])
        if key in seen:
            problems.append((r["行"], r["标题"], "和前面重复，只算一次"))
            continue
        seen.add(key)
        unique.append(r)
    return unique, problems, guessed


def real_date(d, today):
    """(年, 月, 日) 换成日期。没写年的，按「不晚于抄数据那天」来猜是哪一年。"""
    year, month, day = d
    try:
        if year:
            return datetime.date(year, month, day)
        guess = datetime.date(today.year, month, day)
        return guess if guess <= today else datetime.date(today.year - 1, month, day)
    except ValueError:
        return None


def analyse(rows, min_rows=MIN_ROWS, today=None):
    """算每个账号平时的点赞（中位数）和每条视频的倍数，排出榜单。"""
    by_account = {}
    for r in rows:
        by_account.setdefault(r["账号"], []).append(r)
    accounts, ranked, left_out = [], [], []
    for name, items in by_account.items():
        likes = [r["点赞"] for r in items]
        base = statistics.median(likes)
        info = {"账号": name, "条数": len(items), "平时点赞": base, "最高": max(likes), "进榜": True, "说明": ""}
        if len(items) < min_rows:
            info.update(进榜=False, 说明=f"只有 {len(items)} 条，平时点赞算不准，没排进榜")
        elif base <= 0:
            info.update(进榜=False, 说明="平时点赞是 0，算不出倍数")
        elif len(items) < MIN_ROWS:
            info["说明"] = f"只有 {len(items)} 条，倍数不可靠"
        elif base < SMALL_BASE:
            info["说明"] = "平时点赞很低，倍数容易虚高"
        accounts.append(info)
        for r in items:
            r["平时点赞"], r["条数少"] = base, len(items) < MIN_ROWS
            r["倍数"] = r["点赞"] / base if info["进榜"] else None
            (ranked if info["进榜"] else left_out).append(r)
    ranked.sort(key=lambda r: (-r["倍数"], -r["点赞"]))
    by_likes = sorted(ranked, key=lambda r: (-r["点赞"], -r["倍数"]))
    for i, r in enumerate(by_likes, 1):
        r["点赞名次"] = i
    line = min(10, max(3, round(len(ranked) / 4)))  # 「前几名」画在哪：四分之一，最少 3、最多 10
    for i, r in enumerate(ranked, 1):
        r["名次"] = i
        notes = []
        if r["倍数"] >= HIGH and i <= line < r["点赞名次"]:
            notes.append(f"光看点赞只排第 {r['点赞名次']}")
        if r["条数少"]:
            notes.append("这个号数据少，倍数不可靠")
        if r["置顶"]:
            notes.append("置顶的老视频")
        if r["至少"]:
            notes.append("点赞是「至少」，真实倍数只会更高")
        if r["平时点赞"] < SMALL_BASE:
            notes.append("这个号平时点赞很低，倍数虚高")
        posted = real_date(r["日期"], today) if today and r["日期"] else None
        if posted and 0 <= (today - posted).days < FRESH_DAYS:
            notes.append("刚发不久，点赞还在涨")
        r["备注"] = notes
    missed = [r for r in ranked if r["倍数"] >= HIGH and r["名次"] <= line < r["点赞名次"]]
    overrated = [r for r in by_likes[:line] if r["倍数"] < PLAIN]
    return {"账号": sorted(accounts, key=lambda a: (not a["进榜"], -a["平时点赞"])), "榜单": ranked, "会漏掉": missed,
            "会高估": overrated, "没进榜": left_out, "题材": topics(ranked), "前几名": line, "总条数": len(rows)}


def topics(ranked):
    """有「题材」这一列时，按题材合起来看：几个号做过、几个号做超了平时。"""
    groups = {}
    for r in ranked:
        if r["题材"]:
            groups.setdefault(r["题材"], []).append(r)
    out = []
    for name, items in groups.items():
        best = max(items, key=lambda r: r["倍数"])
        out.append({"题材": name, "条数": len(items), "账号数": len({r["账号"] for r in items}),
                    "做爆的账号数": len({r["账号"] for r in items if r["倍数"] >= HIGH}),
                    "倍数中位": statistics.median(r["倍数"] for r in items), "最高倍数": best["倍数"], "代表": best["标题"], "代表账号": best["账号"]})
    return sorted(out, key=lambda t: (-t["做爆的账号数"], -t["倍数中位"], -t["最高倍数"]))


def show(n):
    """点赞数写成人话：32000 → 3.2万。"""
    if n >= 10000:
        return f"{n / 10000:.1f}".rstrip("0").rstrip(".") + "万"
    return str(int(n)) if n == int(n) else f"{n:.1f}"


def times(x):
    return f"{x:.0f}" if x >= 10 else f"{x:.1f}"


def cell(text, width=40):
    text = text.replace("|", "｜").replace("\n", " ")
    return text if len(text) <= width else text[:width - 1] + "…"


def render(result, problems, top=15, min_rows=MIN_ROWS, guessed=()):
    out, ranked = [], result["榜单"]
    accounts = result["账号"]
    out.append(f"共读到 {result['总条数']} 条视频、{len(accounts)} 个账号。倍数 = 这条的点赞 ÷ 这个账号平时的点赞（取中位数）。")
    if any(a["账号"] == NO_ACCOUNT for a in accounts):
        out.append("\n注意：有视频没写是哪个账号的，被当成同一个号来算。不同账号混在一起，倍数不准。")
    if sum(1 for a in accounts if a["进榜"]) == 1 and len(accounts) == 1:
        out.append("\n只有一个账号，下面比的是这个号自己的视频，看不出别的号在做什么。")
    out.append("\n## 各账号平时的点赞\n\n| 账号 | 条数 | 平时点赞 | 最高一条 | 说明 |\n|---|---|---|---|---|")
    for a in accounts:
        out.append(f"| {cell(a['账号'], 20)} | {a['条数']} | {show(a['平时点赞'])} | {show(a['最高'])} | {a['说明']} |")
    if not ranked:
        out.append(f"\n没有一个账号凑够 {min_rows} 条，排不出榜。每个账号补到 {min_rows} 条以上再算；实在补不了，可以加 --min 3 看个大概（最低 3 条），但结果不可靠。")
    else:
        extra = [k for k in ("日期", "收藏") if any(r[k] for r in ranked)]
        head = ["名次", "倍数", "点赞", "平时点赞", "按点赞排第几", "账号", "标题"] + (["日期"] if "日期" in extra else []) + (["收藏÷点赞"] if "收藏" in extra else []) + ["备注"]
        out.append(f"\n## 按倍数排（前 {min(top, len(ranked))} 条，共 {len(ranked)} 条进榜）\n\n| " + " | ".join(head) + " |\n|" + "---|" * len(head))
        for r in ranked[:top]:
            row = [str(r["名次"]), times(r["倍数"]) + " 倍", show(r["点赞"]) + ("+" if r["至少"] else ""), show(r["平时点赞"]), str(r["点赞名次"]), cell(r["账号"], 16), cell(r["标题"])]
            if "日期" in extra:
                row.append(date_text(r["日期"]))
            if "收藏" in extra:
                row.append(f"{r['收藏'] / r['点赞']:.0%}" if r["收藏"] is not None and r["点赞"] else "")
            out.append("| " + " | ".join(row + ["；".join(r["备注"])]) + " |")
        n = result["前几名"]
        several = sum(1 for a in accounts if a["进榜"]) > 1  # 只有一个号进榜时，按点赞排和按倍数排是一回事
        if several and result["会漏掉"]:
            out.append(f"\n## 光看点赞会漏掉的\n\n倍数排进了前 {n}，按点赞却排不进前 {n}：")
            out += [f"- 「{cell(r['标题'])}」（{r['账号']}）：{show(r['点赞'])} 赞，是这个号平时的 {times(r['倍数'])} 倍；按点赞只排第 {r['点赞名次']}" for r in result["会漏掉"]]
        if several and result["会高估"]:
            out.append(f"\n## 光看点赞会高估的\n\n点赞排在前 {n}，其实只是这个号的平常水平（不到 {PLAIN} 倍）：")
            out += [f"- 「{cell(r['标题'])}」（{r['账号']}）：{show(r['点赞'])} 赞，这个号平时就有 {show(r['平时点赞'])}，只有 {times(r['倍数'])} 倍" for r in result["会高估"]]
        if result["题材"]:
            out.append(f"\n## 按题材看\n\n「做超平时的账号」= 这个题材在几个不同的号上做到了 {HIGH:.0f} 倍以上。\n\n| 题材 | 条数 | 做过的账号 | 做超平时的账号 | 倍数（中位） | 最高 | 最高的那条 |\n|---|---|---|---|---|---|---|")
            for t in result["题材"]:
                out.append(f"| {cell(t['题材'], 16)} | {t['条数']} | {t['账号数']} | {t['做爆的账号数']} | {times(t['倍数中位'])} 倍 | {times(t['最高倍数'])} 倍 | {cell(t['代表'], 28)}（{cell(t['代表账号'], 12)}） |")
            blank = sum(1 for r in ranked if not r["题材"])
            if blank:
                out.append(f"\n还有 {blank} 条没标题材，没算进上面这张表。")
    if result["没进榜"]:
        out.append("\n## 没排进榜的（数据不够）\n")
        out += [f"- {r['账号']}：「{cell(r['标题'])}」{show(r['点赞'])} 赞" for r in result["没进榜"]]
    if guessed:
        out.append("\n## 当成账号名的行\n\n这几行没带点赞数，又比较短，被当成了账号名。其实是视频标题的话，补上点赞数再算：\n")
        out += [f"- 第 {no} 行「{cell(text, 30)}」" for no, text in guessed]
    if problems:
        out.append("\n## 没认出来的行\n")
        out += [f"- 第 {no} 行「{cell(text, 30)}」：{why}" for no, text, why in problems]
    return "\n".join(out)


def date_text(d):
    if not d:
        return ""
    return f"{d[0]}-{d[1]:02d}-{d[2]:02d}" if d[0] else f"{d[1]:02d}-{d[2]:02d}"


def read_text(path):
    data = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
    for encoding in ("utf-8-sig", "gb18030"):  # 表格软件导出的 CSV 常常不是 UTF-8
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def main():
    ap = argparse.ArgumentParser(description="对标选题倍数榜：点赞 ÷ 账号平时点赞，重新排队")
    ap.add_argument("data", help="存着视频数据的文件（粘贴的文字、CSV、表格都行）；写 - 表示从标准输入读")
    ap.add_argument("--min", type=int, default=MIN_ROWS, dest="min_rows", help=f"一个账号至少几条才排进榜，默认 {MIN_ROWS}，最低 3")
    ap.add_argument("--top", type=int, default=15, help="榜单列出前几条，默认 15")
    ap.add_argument("--today", help="数据是哪天抄的（如 2026-12-18）。写了才会提醒哪些视频刚发不久")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()
    today = None
    if args.today:
        try:
            today = datetime.date.fromisoformat(args.today)
        except ValueError:
            sys.exit("--today 要写成 2026-12-18 这样")
    rows, problems, guessed = parse(read_text(args.data))
    if not rows:
        sys.exit("一条视频都没读出来。每条视频至少要有标题和点赞数，例如：\n账号：小王讲AI\n我用 AI 做了个记账网页 1.2万\n或者第一行写表头：账号,标题,点赞")
    result = analyse(rows, max(3, args.min_rows), today)
    if args.json:
        print(json.dumps({**result, "没认出来的行": problems, "当成账号名的行": guessed}, ensure_ascii=False, indent=2))
    else:
        print(render(result, problems, args.top, max(3, args.min_rows), guessed))


if __name__ == "__main__":
    main()
