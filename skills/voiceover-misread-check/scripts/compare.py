#!/usr/bin/env python3
"""配音对稿：把听写结果和原稿逐字对齐，列出漏念、多念、念成别的字的地方。只用标准库，不联网。"""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path

END = "。！？!?；;\n"
PAUSE = "，,、：:/｜|"
DIGIT = {c: i for i, c in enumerate("零一二三四五六七八九")}
DIGIT.update({"〇": 0, "两": 2})
UNIT = {"十": 10, "百": 100, "千": 1000}
CN = "零〇一二两三四五六七八九十百千万亿"
NUM = re.compile(rf"百分之[{CN}点]+|百分之\d+(?:\.\d+)?|\d+(?:,\d{{3}})*(?:\.\d+)?[万亿]?[%％]?|[{CN}]+(?:点[零〇一二三四五六七八九]+)?")
WORD = re.compile(r"[A-Za-z]+")
# 读音一样、只是写法不同，不算念错
SAME = {"地": "的", "得": "的", "她": "他", "它": "他", "作": "做", "嘛": "吗", "噢": "哦", "帐": "账", "象": "像", "著": "着"}
NEGATIVE = set("不没别无未非")
FILLER = set("嗯啊呃额哦呀吧呢")
LONG = 6  # 一口气少了或多了这么多字，就当成整句的问题
ROUGH = 6  # 一条字幕长过这么多秒，里面的时间只能估


def cn_value(s):
    """中文数字转成数。「两万七」算 27000，「二零二六」算 2026；认不出返回 None。"""
    if "点" in s:
        whole, _, frac = s.partition("点")
        head = cn_value(whole)
        return None if head is None else float(f"{head}." + "".join(str(DIGIT[c]) for c in frac))
    if all(c in DIGIT for c in s):
        return int("".join(str(DIGIT[c]) for c in s))
    total = section = digit = 0
    last_unit, zero, pending = 1, False, False
    for c in s:
        if c in DIGIT:
            if pending and digit:
                return None
            digit, pending = DIGIT[c], True
            zero = zero or digit == 0
        elif c in UNIT:
            section += (digit if pending else 1) * UNIT[c]
            digit, pending, zero, last_unit = 0, False, False, UNIT[c]
        else:
            big = 10000 if c == "万" else 100000000
            if section + digit == 0:
                return None
            total = (total + section + digit) * big
            section, digit, pending, zero, last_unit = 0, 0, False, False, big
    if pending and digit and last_unit >= 100 and not zero:
        digit *= last_unit // 10
    return total + section + digit


def number_key(s):
    percent = s.startswith("百分之") or s[-1] in "%％"
    body = s.replace("百分之", "").rstrip("%％").replace(",", "")
    mul = 1
    if body and body[0].isdigit():
        if body[-1] in "万亿":
            mul, body = (10000 if body[-1] == "万" else 100000000), body[:-1]
        value = float(body) * mul
    else:
        value = cn_value(body) if body else None
    if value is None:
        return s
    return f"{value:g}" + ("%" if percent else "") if value < 1e6 else f"{value:.0f}" + ("%" if percent else "")


def tokens(text, times=None):
    """拆成可以比较的小块：一个汉字、一个英文词或一个数字。每块记住自己在原文里的位置。"""
    out, i = [], 0
    while i < len(text):
        m = NUM.match(text, i)
        if m and m.group():
            out.append({"key": number_key(m.group()), "a": i, "b": m.end(), "num": True})
            i = m.end()
            continue
        m = WORD.match(text, i)
        if m:
            out.append({"key": m.group().lower(), "a": i, "b": m.end(), "num": False})
            i = m.end()
            continue
        c = text[i]
        if c.isalnum():
            out.append({"key": SAME.get(c, c), "a": i, "b": i + 1, "num": False})
        i += 1
    if times:
        for t in out:
            t["time"], t["rough"] = times[t["a"]]
    return out


def clean_script(text):
    """去掉不念的部分：标题行、画面说明、待补标记、加粗的小标题。"""
    m = re.search(r"^#{1,6}\s*口播稿.*$", text, re.M)
    if m:
        rest = text[m.end():]
        level = len(re.match(r"#+", m.group()).group())
        nxt = re.search(rf"^#{{1,{level}}}\s", rest, re.M)
        text = rest[:nxt.start()] if nxt else rest
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#") or re.fullmatch(r"\*\*[^*]+\*\*", s) or re.fullmatch(r"[-*_]{3,}", s):
            continue
        lines.append(re.sub(r"^\s*(?:[-*>]|\d+[.、)])\s+", "", line))
    text = "\n".join(lines)
    text = re.sub(r"[（(]\s*(?:画面|镜头|字幕|音效|停顿|动作|配乐|BGM)[^（）()]*[）)]", "", text)
    text = re.sub(r"【[^】]*】", "", text)
    return text.replace("**", "").strip()


STAMP = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{1,2})[,.](\d{1,3})\s*-->\s*(?:(\d+):)?(\d{1,2}):(\d{1,2})[,.](\d{1,3})")


def read_transcript(text):
    """认 SRT / VTT，也认纯文字。返回文字，以及每个字大约在第几秒。"""
    if "-->" not in text:
        return text.strip(), None
    body, times, span = "", [], None
    for raw in text.splitlines():
        line = raw.strip()
        m = STAMP.search(line)
        if m:
            g = [int(x or 0) for x in m.groups()]
            span = (g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000, g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000)
            continue
        if not line:
            span = None
            continue
        if span is None:
            continue
        line = re.sub(r"<[^>]+>", "", line)
        for k in range(len(line)):
            times.append((span[0] + (span[1] - span[0]) * k / max(len(line), 1), span[1] - span[0] > ROUGH))
        body += line + "\n"
        times.append((span[1], False))
    return body.rstrip("\n"), times


def read_file(path):
    data = Path(path).read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{path} 的编码认不出来，请另存为 UTF-8")


def around(text, a, b):
    """取出差别所在的那半句，把差别用【】圈起来。太短就再往两边带一点。"""
    stops = END + PAUSE
    if a == b:  # 少了字的地方：跳过标点，指到后面那半句
        while a < len(text) and (text[a] in stops or text[a].isspace()):
            a += 1
        b = a
    i, j = a, b
    while i > 0 and text[i - 1] not in stops:
        i -= 1
    while j < len(text) and text[j] not in stops:
        j += 1
    if j - i < 8:
        while i > 0 and text[i - 1] in PAUSE:
            i -= 1
            while i > 0 and text[i - 1] not in stops:
                i -= 1
            break
    mark = f"【{text[a:b]}】" if b > a else "【少】"
    return (text[i:a] + mark + text[b:j]).replace("\n", " ").strip(" ，,、/")


def merge(ops):
    """两处小差别只隔一个字时，当成同一处。整句的漏念、多念单独列，不和旁边的错字混在一起。"""
    parts = []
    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            continue
        n = min(i2 - i1, j2 - j1)
        if n and abs((i2 - i1) - (j2 - j1)) >= LONG:
            parts += [[i1, i1 + n, j1, j1 + n], [i1 + n, i2, j1 + n, j2]]
        else:
            parts.append([i1, i2, j1, j2])
    big = lambda x: abs((x[1] - x[0]) - (x[3] - x[2])) >= LONG
    out = []
    for x in parts:
        if out and not big(x) and not big(out[-1]) and x[0] - out[-1][1] <= 1 and x[2] - out[-1][3] <= 1:
            out[-1][1], out[-1][3] = x[1], x[3]
        else:
            out.append(x)
    return out


def compare(script, heard, times=None):
    A, B = tokens(script), tokens(heard, times)
    if not A or not B:
        raise ValueError("原稿或听写是空的")
    m = difflib.SequenceMatcher(None, [t["key"] for t in A], [t["key"] for t in B], autojunk=False)
    rows, small = [], 0
    for i1, i2, j1, j2 in merge(m.get_opcodes()):
        left, right = A[i1:i2], B[j1:j2]
        if not left and all(t["key"] in FILLER for t in right):
            small += 1
            continue
        n = len(right)
        if not right:
            kind = "漏念一句" if len(left) >= LONG else "漏念"
        elif not left:
            again = [t["key"] for t in right]
            kind = "念重了" if again in ([t["key"] for t in B[max(0, j1 - n):j1]], [t["key"] for t in B[j2:j2 + n]]) else "多念"
        else:
            kind = "对不上"
        flags = []
        if any(t["num"] for t in left + right) and [t["key"] for t in left if t["num"]] != [t["key"] for t in right if t["num"]]:
            flags.append("数字")
        if [t["key"] for t in left if t["key"] in NEGATIVE] != [t["key"] for t in right if t["key"] in NEGATIVE]:
            flags.append("否定词")
        if any(re.search("[A-Za-z]", t["key"]) for t in left + right):
            flags.append("英文或产品名")
        sa = A[i1]["a"] if left else (A[i1 - 1]["b"] if i1 else 0)
        sb = A[i2 - 1]["b"] if left else sa
        ha = B[j1]["a"] if right else (B[j1 - 1]["b"] if j1 else 0)
        hb = B[j2 - 1]["b"] if right else ha
        when, rough = None, False
        if times:
            near = B[j1] if j1 < len(B) else B[-1]
            when, rough = round(near["time"], 1), near["rough"]
        rows.append({"类型": kind, "时间": when, "时间是估的": rough, "原稿": around(script, sa, sb), "听到": around(heard, ha, hb), "要紧": flags})
    return {"原稿字数": len(A), "听写字数": len(B), "吻合": round(m.ratio() * 100, 1), "差别": rows, "语气词": small}


def clock(sec):
    return "—" if sec is None else f"{int(sec) // 60}:{int(sec) % 60:02d}"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("script", help="原稿，.md 或 .txt")
    p.add_argument("heard", help="听写结果，.srt .vtt 或 .txt")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    try:
        heard, times = read_transcript(read_file(a.heard))
        r = compare(clean_script(read_file(a.script)), heard, times)
    except (OSError, ValueError) as e:
        print(f"没法对稿：{e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"原稿 {r['原稿字数']} 字，听写 {r['听写字数']} 字，吻合 {r['吻合']}%，共 {len(r['差别'])} 处差别")
    if r["吻合"] < 60:
        print("注意：吻合太低，先确认这两份是不是同一条视频、同一版稿子")
    if r["差别"]:
        print("\n| # | 时间 | 类型 | 原稿 | 听到 | 要紧 |\n|---|---|---|---|---|---|")
        for n, x in enumerate(r["差别"], 1):
            cell = [str(n), ("约 " if x["时间是估的"] else "") + clock(x["时间"]), x["类型"], x["原稿"], x["听到"], "、".join(x["要紧"])]
            print("| " + " | ".join(c.replace("|", "／") for c in cell) + " |")
    if r["语气词"]:
        print(f"\n另有 {r['语气词']} 处只是多了语气词，没列")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
