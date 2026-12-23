#!/usr/bin/env python3
"""AI 腔扫描：把一段中文稿子按句拆开，找出常见的 AI 写法（套话大词、空架子开头、硬拔高的结尾、三个一组……），
每处给出判断理由和改法方向。只是按写法数，不是 AI 检测。只用标准库，不联网。"""
import argparse
import json
import re
import statistics
import sys
from pathlib import Path

# ---------- 读文件、整理 ----------

WIDE = {c: c - 0xFEE0 for c in [*range(0xFF10, 0xFF1A), *range(0xFF21, 0xFF3B), *range(0xFF41, 0xFF5B)]}
HAN = r"\u4e00-\u9fff"
END = "。！？!?；;"


def read_text(path):
    data = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("文字编码认不出来，请另存为 UTF-8")


def tidy(text):
    """全角字母数字换半角，换行统一。一个字换一个字，位置不变，引用原句时还是原样。"""
    return text.replace("\r\n", "\n").replace("\r", "\n").translate(WIDE)


def strip_marks(line):
    """去掉 Markdown 的标题号、列表号、引用号，只留要读的话。"""
    line = re.sub(r"^\s*(#{1,6}\s+|>\s*|[-*+•·]\s+)", "", line)
    return line.replace("**", "").strip()


def count_chars(text):
    """汉字一个算一个，英文单词、一串数字各算一个。"""
    return len(re.findall(f"[{HAN}]", text)) + len(re.findall(r"[A-Za-z]+|\d+(?:\.\d+)?", text))


def split_units(text):
    """拆成句子。段 = 一个非空行。返回 [{段, 句, 原文, 查}]，“查”是去掉格式符号后用来匹配的文字。"""
    out = []
    para = 0
    for raw in tidy(text).split("\n"):
        line = strip_marks(raw)
        if not line:
            continue
        para += 1
        parts = re.findall(rf"[^{END}]+[{END}]*|[{END}]+", line)
        n = 0
        for p in parts:
            s = p.strip()
            if not s or re.fullmatch(rf"[{END}\s]+", s):
                continue
            n += 1
            out.append({"段": para, "句": n, "原文": s, "查": s})
    return out


# ---------- 规则 ----------
# 每条：类、级（重 = 一看就像；轻 = 人也常说，多了才像）、式、因（为什么像 AI）、改（往哪改）

def R(cat, level, pattern, reason, fix, start=False):
    return {"类": cat, "级": level, "式": re.compile(f"^(?:{pattern})" if start else pattern, re.I), "因": reason, "改": fix}


W_BIG = "汇报材料和宣传稿里的词，说话的人很少这么讲；听的人会觉得在念通稿，而且它不说具体做了什么"
F_BIG = "换成具体动作：谁、做了什么、结果怎样"
W_OPEN = "先铺一句大背景再进正题，是机器写稿最常见的起手，前几秒听的人什么都没拿到"
F_OPEN = "删掉这句，直接从一件具体的事、一个场面说起"
W_JOIN = "写文章时用来过渡的词，说话时没人这么接，一出现就像在念稿"
F_JOIN = "直接删；要接，用说话时的「还有」「而且」「所以」"
W_PAIR = "先立一个靶子再推翻，或者一层层往上加，句子很工整，但每一句都在用力"
F_PAIR = "直接说后半句真正想说的；前半句没人那么想过，就整个删掉"
W_LIFT = "结尾硬拔高一层，说的是谁都能说的话，听完记不住，也不像本人"
F_LIFT = "结尾落回一件具体的事：一个数、一个动作，或者一个他会回答的问题"
W_HOOK = "模板式的钩子，刷得太多的人一听就划走；问的也不是他自己会问出口的话"
F_HOOK = "换成他真遇到的那个场面，或他真会说出口的那句话"
W_SRC = "没说是哪个研究、谁、哪一年。机器很爱这么写，常常是编的，被追问就站不住"
F_SRC = "补上出处（谁、什么时候、多少）；补不上就删，或改成「我自己看到的是……」"
W_EMPTY = "只说「很重要」「提升很大」，不说多大、从哪看出来的"
F_EMPTY = "换成一个数，或一个看得见的变化"
W_PLAT = "真人也说，但机器写种草文时一句一个、堆在一起，像在学人说话；「闭眼入」「天花板」这类还可能踩广告用语"
F_PLAT = "本人平时不这么说就删；要留，全篇一两处就够"
W_DO = "「进行优化」就是「优化」，多出来的字是公文腔"
F_DO = "去掉「进行」「做出」「加以」这类空动词，直接用后面那个词"
W_ASSIST = "这是 AI 助手回话的尾巴或开场，原样发出去就露馅了"
F_ASSIST = "整句删掉"
W_TRANS = "从英文句子的路子搬过来的说法，中文口语里很少这么绕"
F_TRANS = "「扮演重要角色」改成「管用」「离不开」；「被广泛使用」改成「很多人在用」，最好说清是谁在用"
W_SOUP = "像金句、像标语，放在哪篇文章里都成立，所以等于没说"
F_SOUP = "删掉，或换成只有这件事才有的一句话"

RULES = [
    # 套话大词
    R("套话大词", "重", "赋能|抓手|闭环|底层逻辑|顶层设计|颗粒度|全链路|一站式|降本增效|提质增效|新范式|范式转移|深度融合|全方位|多维度|全维度|高质量发展|持续发力|无缝衔接|无缝|重塑|助力|引领", W_BIG, F_BIG),
    R("套话大词", "轻", "心智|触达|沉淀|打造|极致|方法论|链路|矩阵|生态|革新|解决方案|维度|痛点|聚焦", W_BIG, F_BIG),
    # 空架子开头（只看句首）
    R("空架子开头", "重", rf"(在|随着)[^，,。！？]{{1,30}}?(的今天|的时代|时代|的当下|背景下|浪潮中|浪潮下|大潮中|的发展|的普及|的到来|的兴起|日益[{HAN}]{{2}})", W_OPEN, F_OPEN, start=True),
    R("空架子开头", "重", r"(在这个|在如今这个|在当今这个)[^，,。！？]{1,20}的(时代|世界|年代|社会)|众所周知|在当今社会|当今社会", W_OPEN, F_OPEN, start=True),
    R("空架子开头", "轻", r"(当今|当下|如今|近年来|近些年|现如今)[，,]", W_OPEN, F_OPEN, start=True),
    # 书面接头词
    R("书面接头词", "重", "值得一提的是|值得注意的是|需要注意的是|需要指出的是|需要强调的是|不难发现|不难看出|毋庸置疑|毫无疑问|显而易见|不言而喻|换言之|与此同时|综上所述|总而言之|简而言之|由此可见|从某种意义上(说|讲|来说)?|在某种程度上", W_JOIN, F_JOIN),
    R("书面接头词", "轻", "此外|其次|再次|事实上|总的来说|归根结底|可以说|综上|总之", W_JOIN, F_JOIN),
    # 对仗句式
    R("对仗句式", "重", r"不仅(仅)?[^。！？!?]{1,40}?(更|还|也|而且|同时)|不再(只)?是[^。！？!?]{1,30}?而是|与其[^。！？!?]{1,30}?不如", W_PAIR, F_PAIR),
    R("对仗句式", "轻", r"不是[^。！？!?]{1,30}?而是|不是[^。！？!?，,]{1,20}[，,]\s*是|[，,]\s*更是", W_PAIR, F_PAIR),
    # 硬拔高的结尾
    R("硬拔高收尾", "重", r"未来可期|值得(我们)?(每个人)?(深思|思考|期待)|意义(深远|重大)|开启[^。！？!?]{0,10}(新篇章|新时代|新征程|新纪元)|砥砺前行|乘风破浪|扬帆起航|共同(见证|期待|努力|创造)|迈向(新|更)|相信在不久的将来|终将|才是(真正的|王道|关键|核心|根本|硬道理|最重要的)", W_LIFT, F_LIFT),
    R("硬拔高收尾", "重", r"(^|[，,])\s*(让我们|愿(你|我们|大家|每一))", W_LIFT, F_LIFT),
    R("鸡汤金句", "重", r"每一(个|位|份|次|天)[^。！？!?，,]{1,15}都值得|所有的[^。！？!?，,]{1,10}都(是|会)|时间会(给出|证明)|没有白走的路|慢慢来[，,]?比较快", W_SOUP, F_SOUP),
    # 模板钩子
    R("模板钩子", "重", r"你是否(也)?|你有没有想过|那么问题来了|一定要看到最后|不看后悔|干货满满|硬核干货|看完(这条|这篇|本文|这个视频)[^。！？!?]{0,6}(你就|你会|就能|就会)", W_HOOK, F_HOOK),
    R("模板钩子", "轻", r"你知道吗|问题来了|重点来了|划重点|敲黑板|看到最后|建议(先)?(收藏|码住|点赞)|今天(我们)?(就)?(来)?(聊聊|聊一聊|说说|讲讲|分享)", W_HOOK, F_HOOK),
    R("模板钩子", "重", r"相信(很多人|大家|不少人|很多朋友|你)(都|也)?(有过|遇到过|经历过)|很多人都有(过)?这样的(经历|困惑|感受)", W_HOOK, F_HOOK),
    # 翻译腔
    R("翻译腔", "重", r"扮演(着)?[^。！？!?，,]{0,8}角色|被(广泛|普遍|大量)(地)?(应用|使用|认可|关注|讨论)", W_TRANS, F_TRANS),
    R("翻译腔", "轻", r"作为一(名|个|位)[^，,。！？]{1,12}[，,]|的一个过程|对于[^，,。！？]{1,12}(来说|而言)", W_TRANS, F_TRANS, start=False),
    # 来路不明的权威
    R("来路不明的说法", "重", r"(有|据|相关|最新)?(研究|调查|数据|统计|报告)(表明|显示|发现|指出|证明)|据统计|据了解|专家(们)?(指出|表示|认为|建议)|业内(人士)?(普遍)?(认为|指出|表示)|科学(研究)?(证明|表明)|权威(机构|数据|人士)", W_SRC, F_SRC),
    R("来路不明的说法", "轻", r"有人说|很多人(都)?(说|认为|觉得)|大家都知道", W_SRC, F_SRC),
    # 空泛形容
    R("空泛形容", "重", r"至关重要|不可或缺|举足轻重|前所未有|颠覆性|革命性|划时代|重中之重|深远(的)?影响|巨大(的)?(价值|潜力|意义|作用)|无限(的)?可能|全新(的)?(体验|高度|维度|篇章)|极大(地)?(提升|提高|丰富|改善)|显著(地)?(提升|提高|改善|增强)|大幅(度)?(提升|提高|降低)|有效(地)?(提升|提高|解决|降低|帮助)|不容忽视", W_EMPTY, F_EMPTY),
    R("空泛形容", "轻", r"切实|强大的|卓越|非凡|日益(增长|凸显|激烈|重要)|越来越重要", W_EMPTY, F_EMPTY),
    # 公文腔动词
    R("公文腔动词", "轻", rf"进行(了)?(优化|分析|研究|讨论|调整|改进|处理|沟通|探索|升级|整合|梳理|复盘|测试|对比|说明|介绍)|做出(了)?(贡献|努力|调整|改变)|加以|予以|实现(了)?[^。！？!?，,]{{0,6}}(提升|突破|增长|跨越|转型)|起到(了)?[^。！？!?，,]{{0,8}}作用|发挥(着)?[^。！？!?，,]{{0,6}}作用|具有(重要|重大|一定)?(的)?(意义|价值)|致力于|旨在|诸多", W_DO, F_DO),
    # 硬凑的平台腔
    R("硬凑的平台腔", "轻", r"家人们|宝子们|宝子|姐妹们|集美们|谁懂啊|绝绝子|yyds|狠狠(地)?[{0}]|直接封神|天花板|闭眼入|无限回购|按头安利|拉满|码住|冲鸭|宝藏|不踩雷".replace("{0}", HAN), W_PLAT, F_PLAT),
    # 助手腔
    R("助手腔", "重", r"希望(这篇|以上|本文|这些|我的)?(内容|回答|分享|文章)?(能)?(对你|对大家|对您)?(有所|有)帮助|希望对你有用|如果你(还)?有(任何|其他|更多)(问题|疑问|想法)|非常好的问题|本文将|下面(我)?(将|会)为(你|您)|以下是(为你|为您)?(整理|总结)|(当然可以|好的|没问题)[，,！!。]\s*(以下|下面|这是)", W_ASSIST, F_ASSIST),
    R("助手腔", "轻", r"以上就是|感谢(你的|您的|大家的)?(阅读|观看|耐心)|欢迎(在)?(评论区)?(留言|交流|讨论|提问)|让我们来(看看|聊聊|探讨)|接下来(我)?(将|会)", W_ASSIST, F_ASSIST),
]

LIST_MARK = re.compile(r"^\s*(\d{1,2}[.、)）]|[（(]\d{1,2}[）)]|[①-⑩]|[一二三四五六七八九十][、.]|第[一二三四五六七八九十]|[-*+•·]\s)")
EMOJI = re.compile("^\\s*[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2705\u274C\u2714\u2728\u203C\u2049]")


def hits_in(unit, skip):
    found = {}
    for rule in RULES:
        for m in rule["式"].finditer(unit["查"]):
            word = m.group(0).lstrip("，, ")
            if not word or any(s and (s in word or word in s) for s in skip):
                continue
            key = (rule["类"], rule["级"])
            entry = found.setdefault(key, {"类": rule["类"], "级": rule["级"], "词": [], "因": rule["因"], "改": rule["改"]})
            if word not in entry["词"]:
                entry["词"].append(word)
    # 同一类同时有重和轻，只留重
    for (cat, lvl) in list(found):
        if lvl == "轻" and (cat, "重") in found:
            heavy = found[(cat, "重")]
            heavy["词"] += [w for w in found.pop((cat, lvl))["词"] if w not in heavy["词"]]
    return list(found.values())


def parallel_in(text):
    """一句里连着三段以上开头同一个字、长短差不多；或者三个以上同样长的词用顿号堆在一起。"""
    parts = [p.strip() for p in re.split(r"[，,、；;：:]", re.sub(rf"[{END}]", "", text)) if p.strip()]
    def head(x):
        return (x.lstrip("它他她你我这那就也都还") or x)[0]
    run = 1
    for a, b in zip(parts, parts[1:]):
        same = head(a) == head(b) and 2 <= len(a) <= 14 and 2 <= len(b) <= 14 and abs(len(a) - len(b)) <= 3
        run = run + 1 if same else 1
        if run >= 3:
            return "连着三段以上开头一样、长短差不多"
    items = re.findall(rf"(?:[{HAN}]{{2,4}}、){{2,}}[{HAN}]{{2,4}}", text)
    for it in items:
        words = it.split("、")
        size = len(words[-1])
        if all(len(w) == size for w in words[1:]) and len(words[0]) >= size:
            words[0] = words[0][-size:]  # 第一个词前面可能粘着主语，「产品高效」只取「高效」
            return f"「{'、'.join(words)}」三个以上同样长的词堆在一起"
    four = [p for p in parts if re.fullmatch(f"[{HAN}]{{4}}", p)]
    if len(four) >= 3:
        streak = 0
        for p in parts:
            streak = streak + 1 if re.fullmatch(f"[{HAN}]{{4}}", p) else 0
            if streak >= 3:
                return "连着三个以上四字短语"
    return None


R_PARA = {"类": "凑出来的排比", "级": "轻", "因": "三个一组、字数差不多，像在凑工整；人说话很少每次都刚好凑齐三个", "改": "留下最具体的那一个，其余删；或者换成一个例子"}


def scan(text, skip=()):
    skip = [s.strip() for s in skip if s and s.strip()]
    units = split_units(text)
    body = tidy(text)
    total = count_chars(body)
    found = []
    for u in units:
        hs = hits_in(u, skip)
        why = parallel_in(u["查"])
        if why:
            hs.append({**R_PARA, "词": [why]})
        if hs:
            found.append({"段": u["段"], "句": u["句"], "原文": u["原文"], "问题": hs})
    # 连着三句开头两个字一样
    for a, b, c in zip(units, units[1:], units[2:]):
        heads = [re.sub(rf"[^{HAN}A-Za-z0-9]", "", x["查"])[:2] for x in (a, b, c)]
        if len(heads[0]) == 2 and heads[0] == heads[1] == heads[2]:
            add_hit(found, c, {**R_PARA, "词": [f"连着三句都用「{heads[0]}」开头"]})
    # 自问自答
    qa = 0
    for a, b in zip(units, units[1:]):
        if re.search(r"[？?]$", a["原文"]) and re.match(r"(答案|其实|很简单|原因|这是因为|说白了|因为)", b["查"]):
            qa += 1
            add_hit(found, a, {"类": "自问自答", "级": "轻", "词": [a["原文"][-12:]],
                               "因": "自己问、自己马上答，偶尔一次可以，多了像在演讲", "改": "直接说答案，或者换成别人真问过你的问题"})
    whole = whole_piece(units, body, qa, found)
    heavy = sum(1 for f in found for h in f["问题"] if h["级"] == "重")
    light = sum(1 for f in found for h in f["问题"] if h["级"] == "轻")
    score = round((2 * heavy + light + 2 * sum(1 for w in whole if w["级"] == "重") + sum(1 for w in whole if w["级"] == "轻")) * 100 / total, 1) if total else 0
    found.sort(key=lambda f: (f["段"], f["句"]))
    return {"字数": total, "句数": len(units), "重": heavy, "轻": light, "每百字": score, "程度": level_of(score, total),
            "逐句": found, "整篇": whole, "说明": "按常见写法数出来的，不是 AI 检测，也不代表任何平台怎么判。"}


def add_hit(found, unit, hit):
    for f in found:
        if f["段"] == unit["段"] and f["句"] == unit["句"]:
            if not any(h["类"] == hit["类"] for h in f["问题"]):
                f["问题"].append(hit)
            return
    found.append({"段": unit["段"], "句": unit["句"], "原文": unit["原文"], "问题": [hit]})


def level_of(score, total):
    if total < 30:
        return "太短，只能看单句，看不出整篇"
    if score < 1:
        return "很少"
    if score < 3:
        return "有一些"
    if score < 6:
        return "比较明显"
    return "很重"


def three_groups(raw_lines):
    """数一数有几组“刚好三条”：连续的列表行，或一段里的「第一/第二/第三」「首先/其次/最后」。"""
    sizes, run = [], 0
    for line in raw_lines:
        if LIST_MARK.match(line) or EMOJI.match(line):
            run += 1
        elif line.strip():
            if run:
                sizes.append(run)
            run = 0
    if run:
        sizes.append(run)
    for line in raw_lines:
        if re.search(r"第一[^。]*第二[^。]*第三", line) and not re.search("第四", line):
            sizes.append(3)
        elif re.search(r"一是[^。]*二是[^。]*三是", line) and not re.search("四是", line):
            sizes.append(3)
    text = "\n".join(raw_lines)
    if re.search("首先", text) and re.search("其次", text) and re.search("最后", text):
        sizes.append(3)
    return sizes


def whole_piece(units, body, qa, found):
    out = []
    lines = body.split("\n")
    total = count_chars(body) or 1
    groups = three_groups(lines)
    threes = sum(1 for s in groups if s == 3)
    if threes >= 2:
        out.append({"类": "三点式结构", "级": "重", "说明": f"有 {threes} 处都刚好分成三条",
                    "因": "每块内容都切成三条，是套模板的痕迹；真实经验有时一条，有时五条", "改": "事情本身有几条就写几条，能合并的合并，只有一条就别硬拆"})
    flips = sum(len(re.findall(r"不是[^。！？!?]{1,30}?而是|不是[^。！？!?，,]{1,20}[，,]\s*是", u["查"])) for u in units)
    if flips >= 2:
        out.append({"类": "对仗句式", "级": "重", "说明": f"「不是……而是……」用了 {flips} 次",
                    "因": "一次是强调，次次都这么说就成了腔调", "改": "最多留一次，其他直接说结论"})
    if qa >= 3:
        out.append({"类": "自问自答", "级": "重", "说明": f"自问自答 {qa} 次", "因": "整篇像演讲稿", "改": "留一次最有用的，其余直接说"})
    plat = sum(len(h["词"]) for f in found for h in f["问题"] if h["类"] == "硬凑的平台腔")
    if plat >= 3:
        out.append({"类": "硬凑的平台腔", "级": "重", "说明": f"「宝子」「绝绝子」这类词出现 {plat} 次", "因": "堆得太密，像在学人说话", "改": "全篇留一两处，或者一个都不留"})
    dash = body.count("——") + len(re.findall(r"(?<!—)—(?!—)", body)) // 2
    if dash >= 3 and dash * 1000 / total > 3:
        out.append({"类": "破折号多", "级": "轻", "说明": f"破折号 {dash} 个", "因": "机器写中文特别爱用破折号插一句解释，人手写很少这么密", "改": "改成逗号或句号，或者把插进去的话单独说成一句"})
    bang = sum(1 for u in units if re.search(r"[！!]$", u["原文"]))
    if bang >= 4 and bang / max(len(units), 1) > 0.3:
        out.append({"类": "感叹号多", "级": "轻", "说明": f"{bang} 句用感叹号结尾", "因": "句句激动，等于哪句都不激动", "改": "只在真的意外、真的着急的地方留"})
    bold = len(re.findall(r"\*\*[^*\n]+\*\*", body))
    if bold >= 5 and bold * 1000 / total > 4:
        out.append({"类": "加粗太多", "级": "轻", "说明": f"加粗 {bold} 处", "因": "到处加粗是机器排版的习惯，读的人反而找不到重点", "改": "全篇最多加粗两三处"})
    emo = sum(1 for line in lines if EMOJI.match(line))
    if emo >= 3:
        out.append({"类": "每行一个表情", "级": "轻", "说明": f"{emo} 行用表情符号开头", "因": "每行开头放一个 ✅✨，是机器写种草文的固定排版", "改": "只在真要分开的几条前面用，或者都不用"})
    lens = [count_chars(u["查"]) for u in units if count_chars(u["查"]) >= 4]
    if len(lens) >= 8:
        mean = statistics.mean(lens)
        cv = statistics.pstdev(lens) / mean if mean else 0
        if cv < 0.25:
            out.append({"类": "句子太整齐", "级": "轻", "说明": f"{len(lens)} 句平均 {mean:.0f} 字，长短几乎一样",
                        "因": "长短一样的句子念起来像打拍子；人说话长句短句是混着来的", "改": "该短的地方说短：「对。」「就这么简单。」该长的地方一口气说完"})
    return out


# ---------- 输出 ----------

def render(r, limit=40):
    if not r["句数"]:
        return "没有找到要检查的文字。"
    lines = [f"全文约 {r['字数']} 字、{r['句数']} 句。像 AI 腔的地方：逐句 {r['重']} 处重、{r['轻']} 处轻，整篇 {len(r['整篇'])} 处。",
             f"大约每百字 {r['每百字']} 分（重算 2、轻算 1）：{r['程度']}。", r["说明"], ""]
    if r["逐句"]:
        lines.append("逐句")
        shown = r["逐句"][:limit]
        for f in shown:
            lines.append(f"[第{f['段']}段第{f['句']}句] {f['原文']}")
            for h in f["问题"]:
                lines.append(f"  - {h['类']}（{h['级']}）：{'、'.join(h['词'])}")
                lines.append(f"    为什么：{h['因']}")
                lines.append(f"    往哪改：{h['改']}")
        if len(r["逐句"]) > limit:
            lines.append(f"……还有 {len(r['逐句']) - limit} 句没列出来，用 --limit 调大，或用 --json 看全部。")
        lines.append("")
    if r["整篇"]:
        lines.append("整篇")
        for w in r["整篇"]:
            lines.append(f"  - {w['类']}（{w['级']}）：{w['说明']}")
            lines.append(f"    为什么：{w['因']}")
            lines.append(f"    往哪改：{w['改']}")
    if not r["逐句"] and not r["整篇"]:
        lines.append("没找到常见的 AI 写法。这不代表一定像人写的，句子有没有信息量还要人看。")
    return "\n".join(lines).rstrip()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", help="稿子文件，用 - 表示从标准输入读")
    p.add_argument("--skip", default="", help="不要标的词（本人真这么说的、行业里必须用的），逗号隔开")
    p.add_argument("--limit", type=int, default=40, help="最多列几句，默认 40")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    try:
        text = read_text(a.file)
    except (OSError, ValueError) as e:
        print(f"读不了：{e}", file=sys.stderr)
        return 2
    r = scan(text, re.split(r"[,，、]", a.skip))
    print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else render(r, max(a.limit, 1)))
    return 0 if r["句数"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
