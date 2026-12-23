#!/usr/bin/env python3
"""从会议记录里找待办：谁、做什么、哪天之前。没人认领、没有日期、说得含糊的单独标出来。
按常见说法找，会漏也会误报，结果要人复核。只用标准库，不联网。"""
import argparse
import calendar
import datetime as dt
import json
import re
import sys
from pathlib import Path

MAX_BYTES = 5 * 1024 * 1024

# ---------- 读文件 ----------


def read_text(path):
    data = sys.stdin.buffer.read(MAX_BYTES + 1) if path == "-" else Path(path).read_bytes()
    if len(data) > MAX_BYTES:
        raise ValueError("文件超过 5MB，请分段给我")
    if data[:4] == b"PK\x03\x04" or data[:4] in (b"%PDF", b"\xd0\xcf\x11\xe0"):
        raise ValueError("这是 Word、表格或 PDF 文件，请把里面的文字复制出来，存成 txt 再给我")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        encodings = ("utf-16",)
    elif b"\x00" in data:
        raise ValueError("这不像文字文件（可能是录音、图片），请给我文字版")
    else:
        encodings = ("utf-8-sig", "gb18030")
    for enc in encodings:
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("文字编码认不出来，请另存为 UTF-8")


# ---------- 人名 ----------

SURNAMES = ("赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜戚谢邹喻柏窦章苏潘葛范彭郎鲁韦昌马苗凤俞任袁柳鲍史唐费廉岑薛雷贺倪汤滕殷罗毕郝邬安常乐于傅卞齐康伍余元顾孟黄穆萧尹姚邵汪祁毛禹狄贝臧戴宋茅庞熊纪舒屈项祝董梁杜阮蓝闵季贾路江童颜郭梅盛林钟徐邱骆高夏蔡田胡凌霍虞万柯管卢莫房解应宗丁邓单杭洪包左石崔吉龚程邢裴陆翁荀曲封储靳焦牧谷车侯全班秋仲宫宁仇甘厉祖武符刘景詹龙叶司黎薄白蒲赖卓蔺蒙池乔翟谭贡劳姬申冉桑桂牛边燕尚温庄晏柴瞿阎连艾向古易廖庾衡步耿满匡文寇欧沃蔚越隆师巩聂晁敖冷辛阚简饶曾关蒯相查游肖")
TITLES = "总监|经理|主管|主任|老师|老板|总|哥|姐|工|导"
NOT_NAMES = set("""时间 地点 参会 参会人 参会人员 出席 主持 主持人 记录 记录人 结论 决定 决议 待办 备注 问题 议题 主题 会议 纪要
日期 方案 安排 计划 任务 项目 成本 金额 价格 预算 目标 进度 风险 背景 总结 讨论 内容 事项 下一步 高优 优先级 周会 例会 周末
周报 月报 方向 车间 单位 通知 全部 全员 全体 应该 应当 安全 连续 相关 项目组 白板 文案 文档 成品 高层 路线 房租 查看 全程
于是 常见 满意 包装 左右 关于 康复 易错 向上 文件 劳务 班组 乐观 单独 时长 高峰 王牌 林总监 解决 马上 江湖 师傅""".split()) - {"林总监"}
NAME_RE = re.compile(
    rf"(?:[小老阿][{SURNAMES}](?!序)|[{SURNAMES}](?:{TITLES})(?![结共之是]))")
ANCHOR_RE = re.compile(
    rf"(?:^|[，,、：:\s]|由|让|请|交给|麻烦|叫|就|部|组)([{SURNAMES}][\u4e00-\u9fff]{{1,2}}?)"
    r"(?=负责|于|来跟|来做|来弄|来写|来出|来整理|跟进|跟一下|去|在?(?:本|这|下)?(?:周|星期)[一二三四五六日天末]|今天|明天|后天|月底|这边|牵头|[，,]?你)")
PAIR_RE = re.compile(
    rf"(?:^|[，,：:\s]|由|让|请|就)([{SURNAMES}][\u4e00-\u9fff]{{1,2}}?)(?:和|、|跟|与)([{SURNAMES}][\u4e00-\u9fff]{{1,2}}?)"
    r"(?=两个人|一起|负责|来|跟进|牵头)")
WEEKDAY_WORD = re.compile(r"^周[一二三四五六日天末]")


def looks_like_name(s):
    if s in NOT_NAMES or WEEKDAY_WORD.match(s):
        return False
    if re.fullmatch(rf"[{SURNAMES}][\u4e00-\u9fff]{{1,2}}", s):
        return True
    if re.fullmatch(rf"(?:欧阳|上官|司马|诸葛)[\u4e00-\u9fff]{{1,2}}", s):
        return True
    if NAME_RE.fullmatch(s) or re.fullmatch(rf"[\u4e00-\u9fff]{{1,3}}(?:{TITLES})", s):
        return True
    return bool(re.fullmatch(r"[A-Z][a-z]{1,14}(?: [A-Z][a-z]{1,14})?", s)) and s.upper() != "TODO"


# ---------- 拆行、认发言人 ----------

TIME = r"(?:(?:\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}日?|\d{1,2}[-/月]\d{1,2}日?)\s*)?(?:上午|下午|晚上)?\s*\d{1,2}[:：]\d{2}(?:[:：]\d{2})?"
HEAD_RE = re.compile(rf"^([^\s:：\[\]【】()（）,，。]{{1,12}})\s*[(（]?\s*{TIME}\s*[)）]?\s*[:：]?$")
SAY_RE = re.compile(rf"^(?:[\[【(（]?\s*{TIME}\s*[\]】)）]?\s*)?([^\s:：\[\]【】()（）,，。@]{{1,12}}|[A-Z][a-z]+ [A-Z][a-z]+)"
                    rf"(?:\s*[(（]?\s*{TIME}\s*[)）]?)?\s*(?:说)?[:：](?!\d)\s*(.*)$")
TIME_FIRST_RE = re.compile(rf"^[\[【(（]?\s*{TIME}\s*[\]】)）]?\s+([^\s:：\[\]【】()（）,，。]{{1,12}})$")
ROSTER_RE = re.compile(r"^(?:参会|参加|出席|与会)(?:人员|人)?\s*[:：]\s*(.+)$")


ROLES = set("店长 老板 老板娘 经理 主管 主任 组长 班长 老师 总监 队长 导员".split())
NOT_NICK = re.compile(r"小结|小计|小组|小时|小程|小区|小店|小事|老问题|老客|老规|阿里")


def speaker_name(s):
    """发言人位置上的称呼可以放宽：阿强、小美、店长都算。"""
    if s in NOT_NAMES or NOT_NICK.match(s):
        return False
    return s in ROLES or bool(re.fullmatch(r"[阿小老][\u4e00-\u9fff]{1,2}", s)) or looks_like_name(s)


def parse_lines(text, names):
    """返回 [(行号, 发言人或None, 内容)]，顺便把认出来的人名收进 names。"""
    out, block_speaker = [], None
    for no, raw in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        line = re.sub(r"^\s*(?:#{1,6}\s+|>\s*|[-*+•·●○▪]\s*(?:\[[ xX]?\]\s*)?|\d{1,3}[、)）]\s*|\d{1,3}\.(?!\d)\s*)", "", raw)
        line = line.replace("**", "").strip()
        if not line:
            block_speaker = None
            continue
        m = ROSTER_RE.match(line)
        if m:
            for p in re.split(r"[、,，/\s;；]+", m.group(1)):
                p = re.sub(r"[(（].*?[)）]", "", p).strip("。.")
                if looks_like_name(p):
                    names.add(p)
            continue
        m = HEAD_RE.match(line)
        if m and m.group(1) not in NOT_NAMES:
            block_speaker = m.group(1)
            names.add(block_speaker)
            continue
        m = TIME_FIRST_RE.match(line)
        if m and looks_like_name(m.group(1)):
            block_speaker = m.group(1)
            names.add(block_speaker)
            continue
        m = SAY_RE.match(line)
        if m and (m.group(1) in names or speaker_name(m.group(1))):
            names.add(m.group(1))
            if m.group(2):
                out.append((no, m.group(1), m.group(2)))
                block_speaker = None
            else:
                block_speaker = m.group(1)
            continue
        out.append((no, block_speaker, line))
    return out


def collect_names(rows, names):
    for _, _, s in rows:
        for m in re.finditer(r"@([\u4e00-\u9fffA-Za-z0-9_·]{1,12}?)(?=[\s，,。：:！!？?、]|负责|跟|来|帮|看|确认|$)", s):
            if m.group(1) not in ("所有人", "全体成员", "all"):
                names.add(m.group(1))
        for m in NAME_RE.finditer(s):
            names.add(m.group(0))
        for m in PAIR_RE.finditer(s):
            names.update(g for g in m.groups() if looks_like_name(g))
        for m in ANCHOR_RE.finditer(s):
            if looks_like_name(m.group(1)):
                names.add(m.group(1))


# ---------- 日期 ----------

CN = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def to_int(s):
    if s.isdigit():
        return int(s)
    if "十" in s:
        a, b = s.split("十", 1)
        return (CN.get(a, 1) if a else 1) * 10 + (CN.get(b, 0) if b else 0)
    return CN.get(s, 0)


NUM = r"(?:\d{1,3}|[一二三]?十[一二三四五六七八九]?|[一二两三四五六七八九])"
WD = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}

VAGUE = ("尽快|尽早|抓紧|赶紧|马上|立刻|近期|最近|回头|有空|有时间|抽空|过几天|过两天|这两天|这几天|改天|到时候|后续|后面|争取|"
         "下次(?:会|开会)(?:之?前)?|节前|节后|年前|年后|(?:下下|下|本|这)?个?周末|(?:下个?月|本月|这个月)?(?:初|中旬|上旬|下旬)(?!心)|月初|月中|"
         "下下周|下周|下个星期|下星期|下个礼拜|本周内?|这周内?|下个月|下月")
DATE_PATTERNS = [
    ("每", r"每(?:天|日|周[一二三四五六日天]?|个?星期[一二三四五六日天]?|月(?:\d{1,2}[号日])?)"),
    ("全", r"(?<!\d)(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})[日号]?(?!\d)"),
    ("月日", rf"(?<![\d.])({NUM})月({NUM})(?:[日号]|(?![\d个天周]))"),
    ("斜", r"(?<![\d./])(\d{1,2})[/.](\d{1,2})(?=\s*(?:日|号|之?前|以前|截止|下班))"),
    ("月底", r"(下下个?|下个?|本|这个?)?月(?:底|末)"),
    ("年底", r"年底|年末"),
    ("周几", r"(下下|下个?|本|这个?|上个?)?\s*(?:周|星期|礼拜)([一二三四五六日天])(?![起部份些定致样次个])"),
    ("几天内", rf"({NUM})\s*(个?工作日|天|日|周|个?星期|个?礼拜)(?:之内|以内|内)"),
    ("相对", r"大后天|后天|明天|明早|明晚|今天|今晚|今日|明日|当天|下班前|会后"),
    ("几号", rf"(?<![\d月./-第])({NUM})[号日](?=\s*(?:之?前|以前|截止|下班|交|给|发|出|完))"),
    ("含糊", VAGUE),
]
DATE_PATTERNS = [(k, re.compile(p)) for k, p in DATE_PATTERNS]


def month_end(y, m):
    return dt.date(y, m, calendar.monthrange(y, m)[1])


def add_months(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return y, m + 1


def convert(kind, m, base):
    """把一个日期说法换成具体日期。返回 (date或None, 提醒)。base 是开会日期。"""
    word = m.group(0)
    if kind == "全":
        try:
            return dt.date(int(m[1]), int(m[2]), int(m[3])), ""
        except ValueError:
            return None, "这个日期不存在"
    if kind in ("月日", "斜"):
        mo, day = to_int(m[1]), to_int(m[2])
        try:
            dt.date(2028, mo, day)
        except ValueError:
            return None, "这个日期不存在"
        if not base:
            return None, ""
        try:
            d = dt.date(base.year, mo, day)
            if (base - d).days > 180:
                d = dt.date(base.year + 1, mo, day)
        except ValueError:
            return None, "这个日期不存在"
        return d, "这个日期比开会那天还早，请确认" if d < base else ""
    if not base:
        return None, ""
    if kind == "月底":
        pre = m[1] or ""
        n = 2 if pre.startswith("下下") else 1 if pre.startswith("下") else 0
        return month_end(*add_months(base, n)), "按当月最后一天算"
    if kind == "年底":
        return dt.date(base.year, 12, 31), "按 12 月 31 日算"
    if kind == "周几":
        pre, wd = m[1] or "", WD[m[2]]
        monday = base - dt.timedelta(days=base.weekday())
        weeks = 2 if pre.startswith("下下") else 1 if pre.startswith("下") else -1 if pre.startswith("上") else 0
        d = monday + dt.timedelta(weeks=weeks, days=wd)
        if d < base:
            if not pre:
                return d + dt.timedelta(weeks=1), "开会那周的这一天已经过了，按下一周算，请确认"
            return d, "这个日期比开会那天还早，请确认"
        return d, ""
    if kind == "几天内":
        n, unit = to_int(m[1]), m[2]
        if "工作日" in unit:
            d = base
            while n > 0:
                d += dt.timedelta(days=1)
                n -= d.weekday() < 5
            return d, "只跳过了周末，节假日和调休请自己核对"
        return base + dt.timedelta(days=n * (7 if unit[-1] in "周期拜" else 1)), "从开会那天往后数"
    if kind == "相对":
        off = 3 if word == "大后天" else 2 if word == "后天" else 1 if word[0] == "明" else 0
        return base + dt.timedelta(days=off), ""
    if kind == "几号":
        day = to_int(m[1])
        y, mo = base.year, base.month
        if day < base.day:
            y, mo = add_months(base, 1)
        try:
            return dt.date(y, mo, day), "只说了几号，月份是推算的，请确认"
        except ValueError:
            return None, "这个日期不存在"
    return None, ""


def find_due(text, base):
    """返回 {原话, 日期, 状态, 提醒}。状态：明确 / 含糊 / 没有。"""
    for kind, pat in DATE_PATTERNS:
        m = pat.search(text)
        if not m:
            continue
        word = m.group(0).strip()
        tail = text[m.end():m.end() + 3]
        suffix = re.match(r"\s*(?:之前|以前|前|内)", tail)
        if suffix and not word.endswith(("前", "内")):
            word += suffix.group(0).strip()
        if kind == "每":
            return {"原话": word, "日期": None, "状态": "定期", "提醒": "定期要做的事，第一次是哪天要问清"}
        if kind == "含糊":
            return {"原话": word, "日期": None, "状态": "含糊", "提醒": f"「{word}」不是具体日子"}
        d, note = convert(kind, m, base)
        if note == "这个日期不存在":
            return {"原话": word, "日期": None, "状态": "含糊", "提醒": f"「{word}」这个日期不存在"}
        if not d and kind not in ("月日", "斜"):
            note = "没给开会日期，换算不出是哪一天"
        return {"原话": word, "日期": d.isoformat() if d else None, "状态": "明确", "提醒": note}
    return {"原话": "", "日期": None, "状态": "没有", "提醒": ""}


# ---------- 认待办 ----------

VERBS = ("整理|汇总|统计|提交|发给|发我|发到|发群|发一|发出|准备|确认|对接|联系|沟通|完成|搞定|出一|出个|出报价|出方案|写|改|做|交|更新|同步|"
         "弄|约|订|催|买|寄|打款|付款|开票|开完|开好|开出|清点|清理|打扫|布置|印|办|找|订正|上线|测试|检查|核对|设计|拍|剪|招|面试|培训|回复|反馈|跟进|跟一下|看一下|看看|查|列|报|盘点|采购|安排|落实|处理|修|给")
VERB_RE = re.compile(VERBS)
CUE_RE = re.compile(r"请(?!问|假|客)|我来|我去|我负责|我跟|我这边|我处理|我弄|我发|我写|我做|我整理|我确认|交给|负责|跟进|跟一下|牵头|记得|麻烦|帮忙|帮我|需要|要把|得把|务必|待办|TODO|落实|抓紧|尽快|安排一下|@|谁来|谁去|有人|找个人|你来|你去|你负责|你跟")
DONE_RE = re.compile(r"已经[^，,。]{0,15}(?:了|过)|做完了|完成了|搞定了|发过了|交了|弄好了|处理好了|已完成|已发|已交")
CANCEL_RE = re.compile(r"不用(?:做|弄|发|写|管|跟)|不需要(?:做|弄|发|写|跟)|不做了|取消|先不(?:做|弄|发|写|上|搞)|暂停|算了")
SELF_RE = re.compile(r"(?<!发给)(?<!给)(?<!和)(?<!跟)我(?:今天|明天|后天|今晚|明早|回头|尽快|等下|上午|下午|晚上|晚点|待会儿?|一会儿?|(?:本|这|下)?(?:周|星期)[一二三四五六日天]?|月底前?)?(?:来|去|给|交|把|会把|负责|跟进|跟一下|跟|处理|弄|发|写|做|整理|确认|出|约|催|查|问|联系|对接|准备|改|订|买)|交给我|我这边|我[^，,。们]{0,8}(?:之前|前)")
YOU_RE = re.compile(r"(?<!发给)你(?:来|去|负责|跟进|跟一下|跟|处理|弄|整理|确认|出|约|催|查|联系|对接|准备)|交给你")
ALL_RE = re.compile(r"(?<!给)(?<!跟)(?<!和)(?:大家|各位|所有人|全体|各部门|各组|每个人|你们|我们|咱们|@all)")
NOBODY_RE = re.compile(r"谁(?!知|也|都|说)[^，,。？?]{0,3}?(?:来|去|负责|跟|订|买|弄|整理|发|做|写|管)|谁有空|有人|找个人|需要人|找人|安排个人|看谁")
NEG_BEFORE = re.compile(r"(?:给|跟|和|找|联系|对接|向|问|催|通知|帮|陪|同|发)$")


def name_hits(seg, names):
    """这句里出现的人名，分成负责人和只是被提到的。"""
    spots = []
    for n in sorted(names, key=len, reverse=True):
        for m in re.finditer(re.escape(n), seg):
            if not any(a <= m.start() < b for a, b, _ in spots):
                spots.append((m.start(), m.end(), n))
    owners, others, prev_end, prev_owner = [], [], -9, False
    for a, b, n in sorted(spots):
        before = seg[:a].rstrip("@ ")
        joined = a - prev_end <= 1 and seg[prev_end:a] in ("和", "跟", "、", "与", "同", "")
        if joined:
            is_owner = prev_owner
        else:
            is_owner = before.endswith("交给") or not NEG_BEFORE.search(before)
        (owners if is_owner else others).append(n)
        prev_end, prev_owner = b, is_owner
    return list(dict.fromkeys(owners)), others


def find_owner(seg, speaker, names):
    """返回 (负责人文字, 状态, 提醒)。状态：明确 / 推测 / 没人。"""
    owners, _ = name_hits(seg, names)
    if NOBODY_RE.search(seg):
        return "", "没人", "问了谁来做，没定下人"
    mine = seg
    if owners or ALL_RE.search(seg) or YOU_RE.search(seg):
        mine = seg.replace("交给我", "")  # “大家交给我”“张三交给我”里的“我”是收东西的人
    if SELF_RE.search(mine):
        who = [speaker] if speaker else []
        who += [n for n in owners if n not in who]
        if speaker or owners:
            return "、".join(who), "明确", ""
        return "", "没人", "记录里只写了“我”，看不出是谁"
    if owners:
        return "、".join(owners), "明确", ""
    if YOU_RE.search(seg):
        return "", "没人", "只说了“你”，看不出指谁"
    if ALL_RE.search(seg):
        return "", "没人", "说的是大家或我们，没指到具体的人"
    if speaker and not re.search(r"给我|发我|帮我|麻烦|请|需要|记得|得有|要有|安排", seg) and VERB_RE.search(seg):
        return speaker, "推测", "按发言人推的，请确认是不是他做"
    return "", "没人", "没说谁做"


def split_segments(content, names):
    """一行拆成几件事：先按句号分，再在换了负责人的逗号处分。"""
    out = []
    for sent in re.findall(r"[^。！？!?；;]+[。！？!?；;]*", content):
        cur = ""
        for clause in re.findall(r"[^，,]+[，,]?", sent):
            def owned(t):
                return bool(name_hits(t, names)[0] or SELF_RE.search(t) or NOBODY_RE.search(t) or ALL_RE.search(t))
            if cur and owned(clause) and owned(cur) and VERB_RE.search(cur):
                out.append(cur)
                cur = ""
            cur += clause
        if cur:
            out.append(cur)
    return [s.strip(" ，,。；;") for s in out if s.strip(" ，,。；;！？!?")]


def is_todo(seg, due, speaker, names):
    if not VERB_RE.search(seg) and not re.search(r"负责|牵头", seg):
        return False
    if re.search(r"[?？]$", seg) and not NOBODY_RE.search(seg) and not re.search(r"能不能|可以.{0,12}吗|麻烦|帮", seg):
        return False
    if CUE_RE.search(seg) or SELF_RE.search(seg):
        return True
    if due["状态"] != "没有":
        return True
    owners, _ = name_hits(seg, names)
    return bool(owners and re.search(rf"(?:{'|'.join(map(re.escape, owners))})[，,：:\s]*(?:来|去|要|得|把)", seg))


def extract(text, base=None, names=()):
    known = {n.strip() for n in names if n.strip()}
    rows = parse_lines(text, known)
    collect_names(rows, known)
    items, done, dropped, seen = [], [], [], set()
    for no, speaker, content in rows:
        for seg in split_segments(content, known):
            entry = {"行": no, "发言人": speaker or "", "原话": seg}
            if CANCEL_RE.search(seg):
                if VERB_RE.search(seg) or "取消" in seg:
                    dropped.append(entry)
                continue
            if DONE_RE.search(seg) and not re.search(r"没|还|未", seg):
                done.append(entry)
                continue
            due = find_due(seg, base)
            if not is_todo(seg, due, speaker, known):
                continue
            key = (speaker, re.sub(r"\W", "", seg))
            if key in seen:
                continue
            seen.add(key)
            owner, state, why = find_owner(seg, speaker, known)
            ask = []
            if state != "明确":
                ask.append(why)
            if due["状态"] == "没有":
                ask.append("没说哪天之前")
            elif due["提醒"] and (due["状态"] != "明确" or "确认" in due["提醒"] or "换算不出" in due["提醒"]):
                ask.append(due["提醒"])
            items.append({**entry, "负责人": owner, "负责人状态": state, "期限原话": due["原话"], "日期": due["日期"],
                          "期限状态": due["状态"], "日期说明": due["提醒"], "要追问": ask})
    return {"开会日期": base.isoformat() if base else None, "认出的人名": sorted(known),
            "待办": items, "说做完了": done, "说不做了": dropped, "行数": len(rows)}


# ---------- 输出 ----------

def render(r, limit=80):
    if not r["行数"]:
        return "记录是空的，没有可看的内容。"
    todos = r["待办"]
    lines = [f"找到 {len(todos)} 件可能的待办。开会日期：{r['开会日期'] or '没给（“下周三”这类先不换算）'}。",
             "认出的人名：" + ("、".join(r["认出的人名"]) or "没有"), ""]
    for i, t in enumerate(todos[:limit], 1):
        due = t["日期"] or ("（没说）" if t["期限状态"] == "没有" else f"（{t['期限原话']}）")
        if t["日期"]:
            due += f"（原话：{t['期限原话']}）"
        owner = t["负责人"] or "（没人认领）"
        lines.append(f"{i}. [第{t['行']}行{'，' + t['发言人'] + ' 说' if t['发言人'] else ''}] {t['原话']}")
        lines.append(f"   谁：{owner}　哪天之前：{due}")
        if t["日期说明"] and t["日期说明"] not in t["要追问"]:
            lines.append(f"   日期说明：{t['日期说明']}")
        if t["要追问"]:
            lines.append(f"   要追问：{'；'.join(t['要追问'])}")
    if len(todos) > limit:
        lines.append(f"……还有 {len(todos) - limit} 件没列出来，用 --limit 调大，或用 --json 看全部。")
    for title, key in (("记录里说做完了的", "说做完了"), ("记录里说不做了的", "说不做了")):
        if r[key]:
            lines += ["", title] + [f"- [第{e['行']}行] {e['原话']}" for e in r[key][:limit]]
    if not todos:
        lines.append("按常见说法没找到待办。不代表真的没有，请通读一遍记录。")
    return "\n".join(lines).rstrip()


def parse_date(s):
    s = s.strip().replace("/", "-").replace(".", "-")
    try:
        return dt.datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        raise argparse.ArgumentTypeError("日期要写成 2026-12-23 这样") from None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", help="会议记录文件，用 - 表示从标准输入读")
    p.add_argument("--date", type=parse_date, help="开会日期 2026-12-23；不给就不换算“下周三”这类说法")
    p.add_argument("--names", default="", help="参会人名，逗号隔开，帮助认人")
    p.add_argument("--limit", type=int, default=80)
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        text = read_text(a.file)
    except (OSError, ValueError) as e:
        print(f"读不了：{e}", file=sys.stderr)
        return 2
    r = extract(text, a.date, re.split(r"[,，、]", a.names))
    print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else render(r, max(a.limit, 1)))
    return 0 if r["行数"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
