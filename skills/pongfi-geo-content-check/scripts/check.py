#!/usr/bin/env python3
"""GEO 内容体检：看一篇自家介绍里，AI 回答时常用的硬信息（在哪、多少钱、几点开门、具体数字、问答、和别家比、适合谁）写了没有，
再找出空话、绝对化说法、太长的段落、离开上下文看不懂的段落、藏在图里或“私信”里的信息。只用标准库，不联网。"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

# ---------- 读文件、统一写法 ----------

WIDE = {c: c - 0xFEE0 for c in [*range(0xFF10, 0xFF1A), *range(0xFF21, 0xFF3B), *range(0xFF41, 0xFF5B)]}
WIDE[0xFF05] = ord("%")
WIDE[0x3000] = ord(" ")


def read_file(path):
    data = Path(path).read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{path} 的编码认不出来，请另存为 UTF-8")


def tidy(text):
    """全角数字字母换成半角，换行统一。中文标点不动，引用原话时还是原样。"""
    return text.replace("\r\n", "\n").replace("\r", "\n").translate(WIDE)


def size(text):
    """字数：不算空白。"""
    return len(re.sub(r"\s", "", text))


def short(text, n=40):
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= n else text[:n] + "…"


# ---------- 各类信息长什么样 ----------

NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"
CN = r"[零一二三四五六七八九十百千两]+"
RANGE = r"\s*[-~～至到—]+\s*"

PRICE_HEAD = r"(?:(?:人均|均价|客单价|起步价|单价|售价|定价|收费|价格)\s*[:：]?\s*)?"
PRICE = re.compile(
    rf"{PRICE_HEAD}(?:[¥￥]|RMB\s?)\s*{NUM}(?:{RANGE}{NUM})?(?:\s*(?:元|块))?(?:\s*/\s*[\u4e00-\u9fa5]{{1,2}})?(?:起)?"
    rf"|{PRICE_HEAD}{NUM}(?:{RANGE}{NUM})?\s*(?:元|块钱|块|万元)(?:\s*/\s*[\u4e00-\u9fa5]{{1,2}})?(?:起)?"
    rf"|(?:人均|均价|客单价)\s*[:：]?\s*{NUM}"
    rf"|{CN}(?:元|块钱)"
)
TIME = re.compile(
    rf"\d{{1,2}}[:：]\d{{2}}(?:{RANGE}(?:次日|凌晨)?\s*\d{{1,2}}[:：]\d{{2}})?"
    rf"|(?:早上|上午|中午|下午|晚上|夜里|凌晨)\s*(?:\d{{1,2}}|{CN})\s*点半?"
    r"|营业时间|营业到|开门|打烊|关门|闭店|全年无休|全天营业|24\s*小时营业|全天\s*24\s*小时"
    r"|周[一二三四五六日天](?:\s*[至到\-~～—]\s*周[一二三四五六日天])|工作日|节假日"
)
STRIP_HEAD = re.compile(r"^(?:我们|我家|本店|店铺|门店|地址|位置|位于|就在|坐落于|坐落在|地处|在|于|是|到|去|来)+")
AREA_STOP = ("超市", "城市", "门市", "上市", "夜市", "早市", "菜市", "闹市", "地区", "社区", "小区", "景区", "园区", "误区",
             "专区", "市区", "城区", "郊区", "山区", "片区", "校区", "街区", "展区", "赛区", "分区", "禁区", "盲区", "城镇", "乡镇")
PLACE = re.compile(
    rf"[\u4e00-\u9fa5]{{2,4}}(?:路|街|大道|大街|巷|胡同|弄)\s*{NUM}\s*号"
    r"|[\u4e00-\u9fa5]{2,4}(?:路|大道|大街)(?:口|附近|旁边|对面|边上)"
    r"|[\u4e00-\u9fa5]{2,4}(?:省|市|区|县|镇|乡)"
    r"|[\u4e00-\u9fa5A-Za-z0-9]{2,6}(?:广场|大厦|商场|购物中心|商城|写字楼|大楼)"
    r"|地铁\s*\d+\s*号线|地铁[\u4e00-\u9fa5]{2,5}站|[\u4e00-\u9fa5]{2,5}地铁站"
)
CITIES = (
    "北京 上海 天津 重庆 广州 深圳 成都 杭州 武汉 西安 南京 苏州 长沙 郑州 青岛 济南 合肥 福州 厦门 泉州 宁波 温州 无锡 常州 南通 徐州 "
    "佛山 东莞 珠海 中山 惠州 汕头 南宁 桂林 海口 三亚 昆明 大理 丽江 贵阳 拉萨 兰州 西宁 银川 乌鲁木齐 呼和浩特 包头 太原 石家庄 "
    "保定 唐山 沈阳 大连 长春 哈尔滨 南昌 赣州 绍兴 嘉兴 金华 台州 湖州 扬州 镇江 盐城 烟台 潍坊 临沂 洛阳 宜昌 襄阳 株洲 岳阳 "
    "绵阳 乐山 宜宾 遵义 柳州 香港 澳门 台北"
).split()
PROVINCES = "河北 山西 辽宁 吉林 黑龙江 江苏 浙江 安徽 福建 江西 山东 河南 湖北 湖南 广东 海南 四川 贵州 云南 陕西 甘肃 青海 台湾 内蒙古 广西 西藏 宁夏 新疆".split()
CITY_RX = re.compile("|".join(sorted(CITIES + PROVINCES, key=len, reverse=True)))
ONLINE = re.compile(r"线上|网店|淘宝|天猫|京东|拼多多|抖音小店|小程序|微店|全国包邮|包邮|发货|顺丰|快递|同城配送|外卖")

UNIT = (r"(?:年|家|种|款|位|名|个|间|张|台|座|层|项|道|次|人|份|斤|克|千克|公斤|kg|g|ml|毫升|升|平方米|平米|㎡|平|米|公里|km|"
        r"分钟|小时|天|周|个月|%|度|分|星|岁|代|届|期|节|课时|对|套|件|单|万|亿)")
FACT = re.compile(rf"{NUM}\s*(?:万|亿)?\s*(?:多|余|\+)?\s*{UNIT}|(?:19|20)\d{{2}}\s*年|(?:(?!一){CN}|{CN}{CN})(?:年|家|种|款|位|名|间|代|届|分钟|小时)")
VAGUE = re.compile(r"多年|很多|众多|大量|无数|若干|许多|N多|上百|上千|成百上千|几十|数十|数百|数千|十几|二十几|几百|好多|不少|多款|多种|多家|海量|一大批")

QHEAD = re.compile(r"^(?:Q\d*|问)\s*[:：.、]", re.I)
COMPARE = re.compile(r"相比|对比|比起|不同于|区别|差别|不一样|不像|而不是|别家|别的店|同类|一般(?:的)?[\u4e00-\u9fa5]{0,3}店|常见做法|通常做法|市面上|普通的|多数店|大部分店|\bvs\b|PK", re.I)
FIT = re.compile(r"适合|推荐给|如果你是|如果你想|如果你要|人群|不建议|不推荐")
DATE = re.compile(r"(?:19|20)\d{2}\s*年|(?:19|20)\d{2}[-./]\d{1,2}|更新于|更新时间|最近更新|成立于|创立于|开业于|始于")

HOLLOW = sorted(
    "用心 匠心 品质 优质 高品质 专业 贴心 温馨 舒适 高端 精致 精心 极致 一流 卓越 领先 完美 超值 实惠 物美价廉 性价比高 高性价比 "
    "口碑好 好评如潮 深受喜爱 广受好评 深受好评 值得信赖 放心 诚信 宾至如归 独特 特色 用料讲究 别具一格 匠人 初心 用爱 满满 "
    "天花板 宝藏 绝绝子 yyds 封神 神仙 必打卡 闭眼入 无限回购 爆款 网红 氛围感 高颜值".split(), key=len, reverse=True)
HOLLOW_RX = re.compile("|".join(re.escape(w) for w in HOLLOW), re.I)
ABSOLUTE_RX = re.compile(
    r"最好(?!提前|先|别|不要|带|穿|在|是|能|还是|选|避开|自|错开|预约|打电话)|最佳|最强|最优|最大|最全|最专业|最正宗|最地道|最便宜|最低价|最实惠|最靠谱|最安全|最健康|最火|最受欢迎|最值得|最早|最老|首创|独家"
    r"|第一(?![次步天眼口个时间季期批遍回])|唯一|首选|首家|顶级|顶尖|国家级|世界级|全网最|全城最|全国最|史上最|百分百|100\s*%|绝对|永久|万能|零风险|无副作用|根治|包治|保证"
)
PRONOUN = re.compile(r"^[\s\-*•>#\d.、]*(我们|我家|咱们|咱家|本店|本公司|本品牌|小店|这里|这家|这边|它|他们|我)")
HIDDEN = re.compile(r"私信|私聊|私我|滴滴我|详询|电询|来电咨询|咨询客服|联系客服|到店咨询|见图|如图|看图|图中|图上|看图片|见海报|扫码|二维码|评论区见|戳我")
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B06\u2194-\u21AA]")
TAGS = re.compile(r"#[^\s#]{1,20}")
SENT = re.compile(r"[^。！？!?；;\n]+[。！？!?；;]?")

LONG_PARA = 150
LONG_SENT = 70


def found(rx, text, n=8):
    out = []
    for m in rx.finditer(text):
        s = m.group().strip()
        if s and s not in out:
            out.append(s)
    return out[:n] if n else out


def places(text, extra=()):
    out = []
    for m in PLACE.finditer(text):
        s = STRIP_HEAD.sub("", m.group().strip())
        if len(s) < 2 or s.endswith(AREA_STOP):
            continue
        if s not in out:
            out.append(s)
    for s in found(CITY_RX, text, 0) + [w for w in extra if w and w in text]:
        if s not in out and not any(s in o for o in out):
            out.append(s)
    return out


def masked(text, *rxs):
    for rx in rxs:
        text = rx.sub(lambda m: "□" * len(m.group()), text)
    return text


# ---------- 段落 ----------

def paragraphs(text):
    """一行算一段。表格行、标题行单独记，不算正文段。"""
    out = []
    for i, raw in enumerate(text.split("\n"), 1):
        line = raw.strip()
        if not line:
            continue
        kind = "表格" if line.startswith("|") else "标题" if line.startswith("#") else "正文"
        out.append({"行": i, "种类": kind, "文字": line, "字数": size(line)})
    return out


def bare(line):
    return re.sub(r"^[#\s\-*•>\d.、]+", "", line)


def is_question(line):
    return bool(re.search(r"[？?]", line) or QHEAD.match(line))


def qa_pairs(paras):
    """问句：带问号，或以“问：”“Q：”开头。算有回答：问号后面同一行还有话，或下一行不是问句。"""
    body = [bare(p["文字"]) for p in paras if p["种类"] != "表格"]
    asked, answered = [], 0
    for i, line in enumerate(body):
        if not is_question(line):
            continue
        asked.append(short(line, 30))
        after = re.split(r"[？?]", line)[-1] if re.search(r"[？?]", line) else ""
        after = re.sub(r"^\s*(?:A|答)\s*[:：]\s*", "", after, flags=re.I)
        nxt = body[i + 1] if i + 1 < len(body) else ""
        if size(after) >= 4 or (nxt and not is_question(nxt)):
            answered += 1
    return asked, answered


# ---------- 体检 ----------

def check(text, names=(), place_words=()):
    text = tidy(text or "")
    total = size(text)
    if total == 0:
        raise ValueError("文件是空的，请把介绍原文贴进来")
    names = [n.strip() for n in names if n and n.strip()]
    paras = paragraphs(text)
    body = [p for p in paras if p["种类"] == "正文"]

    price = found(PRICE, text)
    time = found(TIME, text)
    where = places(text, place_words)
    online = found(ONLINE, text)
    facts = found(FACT, masked(text, PRICE, TIME))
    facts = [f for f in facts if "□" not in f]
    vague = found(VAGUE, text)
    asked, answered = qa_pairs(paras)
    compare = found(COMPARE, text)
    table = sum(1 for p in paras if p["种类"] == "表格" and not re.fullmatch(r"[|\s:\-]+", p["文字"]))
    fit = found(FIT, text)
    date = found(DATE, text)

    hollow = Counter(m.group().lower() for m in HOLLOW_RX.finditer(text))
    absolute = Counter(re.sub(r"\s", "", m.group()) for m in ABSOLUTE_RX.finditer(text))
    hidden = found(HIDDEN, text)
    hollow_n = sum(hollow.values())
    density = round(hollow_n * 1000 / total, 1)

    long_paras = [{"行": p["行"], "字数": p["字数"], "开头": short(p["文字"], 16)} for p in body if p["字数"] > LONG_PARA]
    long_sents = []
    for p in body:
        for s in SENT.findall(p["文字"]):
            if size(s) > LONG_SENT:
                long_sents.append({"行": p["行"], "字数": size(s), "开头": short(s, 16)})
    lean = []
    for p in body:
        if p["字数"] >= 15 and PRONOUN.match(p["文字"]) and not any(n.lower() in p["文字"].lower() for n in names):
            lean.append({"行": p["行"], "开头": short(p["文字"], 16)})

    opening = ""
    if body:
        first = SENT.findall(body[0]["文字"])
        opening = first[0].strip() if first else body[0]["文字"]
    name_count = sum(len(re.findall(re.escape(n), text, re.I)) for n in names) if names else None
    first_para = body[0]["文字"] if body else ""

    hard = {
        "地点": bool(where or online),
        "价格": bool(price),
        "时间": bool(time),
        "具体数字": bool(facts),
        "问答": answered > 0,
        "对比": bool(compare or table),
        "适合谁": bool(fit),
    }
    return {
        "字数": total,
        "正文段": len(body),
        "最长一段": max((p["字数"] for p in body), default=0),
        "标题行": sum(1 for p in paras if p["种类"] == "标题"),
        "表格行": table,
        "硬信息": hard,
        "到位": sum(hard.values()),
        "共": len(hard),
        "地点": where,
        "线上": online,
        "价格": price,
        "时间": time,
        "具体数字": facts,
        "含糊数量": vague,
        "问句": asked[:8],
        "问句数": len(asked),
        "有回答的问句": answered,
        "对比词": compare,
        "适合谁": fit,
        "日期": date,
        "空话": dict(hollow.most_common()),
        "空话数": hollow_n,
        "空话每千字": density,
        "空话偏多": density >= 6 and hollow_n >= 3,
        "绝对化": dict(absolute.most_common()),
        "藏起来的信息": hidden,
        "长段落": long_paras,
        "长句": long_sents[:8],
        "长句数": len(long_sents),
        "离开上下文看不懂": lean[:8],
        "离开上下文看不懂数": len(lean),
        "开头第一句": short(opening, 80),
        "开头有店名": (any(n.lower() in first_para.lower() for n in names) if names else None),
        "店名出现次数": name_count,
        "表情": len(EMOJI.findall(text)),
        "话题标签": found(TAGS, text, 10),
        "太短": total < 60,
    }


# ---------- 输出 ----------

def mark(ok):
    return "[有]" if ok else "[没有]"


def join(items, n=6):
    return "、".join(items[:n]) + ("……" if len(items) > n else "")


def render(r, names=()):
    out = [f"字数 {r['字数']}｜正文 {r['正文段']} 段｜最长一段 {r['最长一段']} 字" + (f"｜表格 {r['表格行']} 行" if r["表格行"] else "")]
    if r["太短"]:
        out.append("提醒：全文不到 60 字，AI 能摘的东西很少。")
    out.append("")
    out.append(f"硬信息：{r['到位']}/{r['共']} 项找到了线索（只看写没写，写得好不好要人看）")
    h = r["硬信息"]
    loc = r["地点"] + [f"线上：{x}" for x in r["线上"][:3]]
    out.append(f"  {mark(h['地点'])} 地点：{join(loc)}" if h["地点"] else f"  {mark(False)} 地点：没找到城市、街道、商场或线上渠道")
    out.append(f"  {mark(h['价格'])} 价格：{join(r['价格'])}" if h["价格"] else f"  {mark(False)} 价格：没找到“xx 元”“人均 xx”这类写法")
    out.append(f"  {mark(h['时间'])} 时间：{join(r['时间'])}" if h["时间"] else f"  {mark(False)} 时间：没找到营业时间或几点开门")
    if h["具体数字"]:
        out.append(f"  {mark(True)} 具体数字：{join(r['具体数字'])}")
    else:
        out.append(f"  {mark(False)} 具体数字：没找到带单位的数字（年份、几家、几种、多少分钟……）")
    if r["含糊数量"]:
        out.append(f"       说了数量但没给数：{join(r['含糊数量'])}")
    if h["问答"]:
        out.append(f"  {mark(True)} 问答：{r['问句数']} 个问句，{r['有回答的问句']} 个后面紧跟着回答")
    else:
        tail = f"有 {r['问句数']} 个问句，但后面没有直接回答" if r["问句数"] else "没有“问题 + 回答”的写法"
        out.append(f"  {mark(False)} 问答：{tail}")
    cmp_ = r["对比词"] + ([f"表格 {r['表格行']} 行"] if r["表格行"] else [])
    out.append(f"  {mark(h['对比'])} 对比：{join(cmp_)}" if h["对比"] else f"  {mark(False)} 对比：没有和别家、和一般做法比的说法")
    out.append(f"  {mark(h['适合谁'])} 适合谁：{join(r['适合谁'])}" if h["适合谁"] else f"  {mark(False)} 适合谁：没写适合谁、不适合谁")
    out.append("")
    out.append("开头第一句：" + (f"「{r['开头第一句']}」" if r["开头第一句"] else "（没有正文）"))
    if names:
        if r["开头有店名"] is False:
            out.append("  第一段里没有店名。AI 摘第一段时，不知道在说谁。")
        out.append(f"  店名一共出现 {r['店名出现次数']} 次。")
    out.append("")
    issues = []
    if r["空话数"]:
        words = "、".join(f"{k}×{v}" if v > 1 else k for k, v in list(r["空话"].items())[:8])
        level = "，偏多" if r["空话偏多"] else ""
        issues.append(f"空话 {r['空话数']} 个（每千字 {r['空话每千字']} 个{level}）：{words}")
    if r["绝对化"]:
        issues.append("可能是绝对化说法（AI 和客户都不太信，还可能违反广告规定）：" + "、".join(r["绝对化"]))
    if r["藏起来的信息"]:
        issues.append("信息没写成文字（AI 读不到图片和私信）：" + join(r["藏起来的信息"]))
    if r["长段落"]:
        items = "；".join(f"第 {p['行']} 行 {p['字数']} 字「{p['开头']}」" for p in r["长段落"][:5])
        issues.append(f"{len(r['长段落'])} 段超过 {LONG_PARA} 字：{items}")
    if r["长句数"]:
        items = "；".join(f"第 {s['行']} 行「{s['开头']}」" for s in r["长句"][:3])
        issues.append(f"{r['长句数']} 句超过 {LONG_SENT} 字：{items}")
    if r["离开上下文看不懂数"]:
        items = "；".join(f"第 {p['行']} 行「{p['开头']}」" for p in r["离开上下文看不懂"][:5])
        why = "开头是“我们/这里/它”，段里没有店名" if names else "开头是“我们/这里/它”（没给店名，请人工确认段里有没有名字）"
        issues.append(f"{r['离开上下文看不懂数']} 段单拿出来不知道在说谁，{why}：{items}")
    if not r["日期"]:
        issues.append("没有任何年份或日期（成立时间、更新时间都没有）")
    out.append("写法上要留意的：" if issues else "写法上没找到要留意的。")
    out += [f"  - {x}" for x in issues]
    if r["表情"] or r["话题标签"]:
        out.append("")
        out.append(f"表情 {r['表情']} 个｜话题标签 {len(r['话题标签'])} 个" + (f"：{join(r['话题标签'], 5)}" if r["话题标签"] else ""))
    return "\n".join(out)


def split_names(value):
    return [x.strip() for x in re.split(r"[｜|、,，;；]+", value or "") if len(x.strip()) >= 2]


def main(argv=None):
    ap = argparse.ArgumentParser(description="GEO 内容体检：看一篇介绍里 AI 常用的硬信息写了没有。")
    ap.add_argument("file", help="介绍原文，纯文本或 Markdown")
    ap.add_argument("--name", default="", help="店名或牌子，几种叫法用 | 隔开，例如 \"阿梨手作茶|阿梨茶\"")
    ap.add_argument("--place", default="", help="店所在的城市、商圈，用 | 隔开，用来认地点，例如 \"成都|玉林\"")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    a = ap.parse_args(argv)
    try:
        names = split_names(a.name)
        r = check(read_file(a.file), names, split_names(a.place))
    except (OSError, ValueError) as e:
        print(f"出错了：{e}", file=sys.stderr)
        return 2
    print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else render(r, names))
    return 0


if __name__ == "__main__":
    sys.exit(main())
