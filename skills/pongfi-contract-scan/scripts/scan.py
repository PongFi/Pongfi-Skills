#!/usr/bin/env python3
"""合同红旗扫描：读一份中文合同（.txt / .md / .docx），按常见的坑逐句找，说清对谁不利、签之前可以问什么。
只是按文字写法找，会漏也会误报，不是律师意见。只用标准库，不联网。"""
import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

# ---------- 读文件 ----------

MAX_BYTES = 20 * 1024 * 1024
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def read_docx(path):
    try:
        with zipfile.ZipFile(path) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > MAX_BYTES:
                raise ValueError("这个 Word 文件正文太大，请只留合同正文再试")
            root = ElementTree.fromstring(z.read(info))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, RuntimeError, NotImplementedError):
        raise ValueError("这个 .docx 打不开（可能损坏、加密，或只是改了后缀名）。请在 Word 里另存一次，或直接把文字贴过来")
    lines = []
    for p in root.iter(W + "p"):
        buf = []
        for node in p.iter():
            if node.tag == W + "t":
                buf.append(node.text or "")
            elif node.tag in (W + "tab", W + "br"):
                buf.append(" ")
        lines.append("".join(buf))
    return "\n".join(lines)


def decode(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("文字编码认不出来，请另存为 UTF-8")


def read_text(path):
    if path == "-":
        text = decode(sys.stdin.buffer.read(MAX_BYTES + 1))
    else:
        p = Path(path)
        ext = p.suffix.lower()
        if ext in (".doc", ".pdf", ".wps", ".jpg", ".jpeg", ".png"):
            raise ValueError(f"读不了 {ext} 文件。请另存为 .docx，或把合同文字直接贴过来")
        if p.stat().st_size > MAX_BYTES:
            raise ValueError("文件超过 20MB，请只留合同正文")
        if ext == ".docx":
            text = read_docx(p)
        else:
            text = decode(p.read_bytes())
    bad = sum(1 for c in text if (ord(c) < 32 and c not in "\r\n\t\f") or c == "\ufffd" or "\ue000" <= c <= "\uf8ff")
    if text and bad > max(3, len(text) * 0.02):
        raise ValueError("读出来是乱码，不像文字合同。请把合同文字直接贴过来")
    return text


# ---------- 拆句、认身份 ----------

WIDE = {c: c - 0xFEE0 for c in [*range(0xFF10, 0xFF1A), *range(0xFF21, 0xFF3B), *range(0xFF41, 0xFF5B), 0xFF05]}
NUM = r"[0-9一二两三四五六七八九十百零]+"
HEADING = re.compile(rf"^(第{NUM}[条章节]|{NUM}[、.．](?!\d)|[（(]{NUM}[)）]|\d+(?:\.\d+)+)")

TYPES = {"rent": "租房", "labor": "劳动合同", "intern": "实习", "decor": "装修", "prepaid": "预付费（培训班、健身卡等）",
         "purchase": "采购或服务"}
# 每类合同的两方：weak = 通常说了不算的一方，strong = 通常出合同的一方
ROLES = {
    "rent": {"weak": "租客", "strong": "房东"},
    "labor": {"weak": "员工", "strong": "公司"},
    "intern": {"weak": "实习生", "strong": "实习单位"},
    "decor": {"weak": "业主", "strong": "装修公司"},
    "prepaid": {"weak": "消费者", "strong": "商家"},
    "purchase": {"weak": "买方", "strong": "卖方"},
}
ROLE_WORDS = {
    "rent": {"weak": "承租方|承租人|租客|租户", "strong": "出租方|出租人|房东"},
    "labor": {"weak": "劳动者|员工|职工", "strong": "用人单位|公司|单位|企业"},
    "intern": {"weak": "实习生|实习学生|学生", "strong": "实习单位|公司|单位|企业"},
    "decor": {"weak": "业主|发包方|发包人|定作人|委托方", "strong": "装修公司|装饰公司|承包方|承包人|施工方|承揽人"},
    "prepaid": {"weak": "消费者|会员|学员|顾客|客户", "strong": "经营者|商家|本店|本店铺|本中心|本馆|本俱乐部|本机构|我方|公司"},
    "purchase": {"weak": "买方|需方|采购方|甲方单位|委托方", "strong": "卖方|供方|供应商|服务方|受托方"},
}
# 合同里没写清甲方乙方是谁时的常见情况
DEFAULT_JIA = {"rent": "strong", "labor": "strong", "intern": "strong", "decor": "weak", "prepaid": "strong",
               "purchase": "weak"}


def party_map(text, ctype):
    """返回 ({'甲方': 'strong'/'weak', '乙方': ...}, 是不是猜的)。"""
    words = ROLE_WORDS[ctype]
    found = {}
    for side in ("weak", "strong"):
        for label in ("甲方", "乙方"):
            w = words[side].replace("|甲方单位", "")
            pat = (rf"{label}\s*[（(]\s*(?:以下简称)?\s*[“\"]?(?:{w})|(?:{w})\s*[（(]\s*[“\"]?{label}"
                   rf"|^\s*{label}\s*[:：]\s*(?:{w})|^\s*(?:{w})\s*[:：].{{0,30}}[（(]{label}[)）]")
            if re.search(pat, text, re.M):
                found[label] = side
    if len(found) == 2 and found["甲方"] == found["乙方"]:
        found = {}
    if found:
        label, side = next(iter(found.items()))
        other = "乙方" if label == "甲方" else "甲方"
        found.setdefault(other, "weak" if side == "strong" else "strong")
        return found, False
    jia = DEFAULT_JIA[ctype]
    return {"甲方": jia, "乙方": "weak" if jia == "strong" else "strong"}, True


def split_sentences(text):
    """[{条: 条款标题或序号, 行: 行号, 原文}]。按换行和句号、分号拆。"""
    out, clause = [], ""
    for lineno, raw in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        line = raw.strip().lstrip("#>*- ").replace("**", "").strip()
        if not line:
            continue
        m = HEADING.match(line)
        if m:
            clause = m.group(1).rstrip("、.．")
        for s in re.findall(r"[^。；;！!？?]+[。；;！!？?]*", line):
            s = s.strip()
            if len(re.sub(r"[\W_]", "", s)) >= 2:
                out.append({"条": clause, "行": lineno, "原文": s})
    return out


def guess_type(text):
    keys = {"rent": "租赁房屋|房屋租赁|出租方|承租|租金|房东|退租", "labor": "劳动合同|试用期|用人单位|劳动者|社会保险|工资",
            "intern": "实习协议|实习单位|实习生|实习期间", "decor": "装修|装饰工程|施工|水电改造|开工",
            "prepaid": "会员|健身|课时|办卡|预付|学员|次卡", "purchase": "采购|供货|货款|交货|买方|卖方"}
    score = {k: len(re.findall(v, text)) for k, v in keys.items()}
    if score["intern"] >= 2:
        score["intern"] += score["labor"]
    best = max(score, key=score.get)
    return best if score[best] else None


# ---------- 规则 ----------
# side：这句话偏向谁。strong / weak = 固定偏向；actor = 偏向句子里“有权”做事的一方；
#       burden = 谁被罚、被扣、要掏钱，就对谁不利；exempt = 偏向被免责的一方。

def R(rid, types, level, title, pattern, why, ask, side="strong", law=None, neg=True, unless=None):
    return {"id": rid, "types": types.split() if types else list(TYPES), "level": level, "title": title,
            "re": re.compile(pattern), "why": why, "ask": ask, "side": side, "law": law or {}, "neg": neg,
            "unless": re.compile(unless) if unless else None}


MONEY = "押金|保证金|定金|订金|意向金|预付款|预付费|预存款|学费|会费|课时费|费用|款项|价款|货款|房租|租金|装修款|工程款"
NOBACK = r"不予退还|不予返还|不再退还|不退还|概不退|恕不退|不可退|不能退|不退款|一律不退|不退不换|不予退款|没收"

RULES = [
    R("no_refund", None, 3, "钱交了不退",
      rf"(?:{MONEY})[^。；]{{0,30}}(?:{NOBACK})|(?:{NOBACK})[^。；]{{0,8}}(?:{MONEY})|一经(?:售出|报名|缴纳|支付|办理)[^。；]{{0,12}}(?:不退|概不|不予)",
      "不管什么原因都不退，对方就算没做好，你的钱也很难拿回来。",
      "“如果是你们的原因，或者我有正当理由要解除，这笔钱怎么退？按什么算？能不能写进合同？”", "strong",
      {"prepaid": "《最高人民法院关于预付式消费的司法解释》第九条：排除消费者解除合同或请求返还预付款权利的格式条款无效。",
       "rent": "《住房租赁条例》第十条：除合同约定的情形外，出租人无正当理由不得扣减押金。"}),
    R("deposit_vague", "rent decor prepaid purchase", 3, "扣押金、保证金的条件说不清",
      r"(?:押金|保证金|质保金)[^。；]{0,40}(?:视情况|酌情|由.{0,8}(?:决定|认定)|如有(?:任何)?(?:损坏|损耗|污损)|自然(?:损耗|磨损)|恢复原状|满意)",
      "扣多少、什么情况扣全凭对方说了算，退的时候最容易扯皮。",
      "“具体哪些情况扣、每样扣多少、几天内退？自然旧了算不算？能不能列清单写进去？”", "strong",
      {"rent": "《住房租赁条例》第十条：收押金应约定数额、返还时间、扣减情形；约定之外无正当理由不得扣。"}),
    R("auto_renew", None, 2, "到期自动续",
      r"自动(?:续约|续期|续签|续租|延长|顺延|续费|续订|扣费|扣款)|视为(?:自动)?(?:续约|续租|续签|续订|续费)",
      "忘了提前说一声，就又绑一期，钱照收。",
      "“能不能改成到期前双方确认才续？如果保留，我提前几天、用什么方式说不续就算数？”", "strong"),
    R("unilateral_change", None, 3, "一方可以自己改价、改内容",
      r"(?:有权|可以|可|保留)[^。；，,]{0,14}(?:单方面?|自行|随时)?(?:调整|变更|修改|更改|上调|提高|上涨|调换)[^。；]{0,18}(?:价格|价款|租金|费用|收费|岗位|工作地点|工作内容|工资|薪资|薪酬|课程|教练|内容|规则|条款|协议|合同|材料|型号|地点|时间)|(?:价格|租金|费用|课程|岗位|工资)[^。；]{0,10}(?:随时|自行|单方)[^。；]{0,6}(?:调整|变更)",
      "签的时候说好的，之后对方一个人就能改，你没有说不的余地。",
      "“这类变化能不能改成‘双方书面同意后才生效’？我不同意时能不能不受影响地退掉？”", "actor",
      {"prepaid": "《最高人民法院关于预付式消费的司法解释》第九条：约定经营者有权单方变更价款、种类、质量、数量等实质内容的格式条款无效。"}),
    R("unilateral_end", None, 3, "一方可以随时不认账、解约收回",
      r"(?:有权|可以|可)[^。；，,]{0,10}(?:随时|单方面?|无条件|无需(?:任何)?理由)[^。；]{0,12}(?:解除|终止|收回|解约|解聘|辞退|停止服务|取消)|(?:随时|单方面?|无条件)(?:解除|终止)(?:本)?(?:合同|协议)[^。；]{0,6}(?:权)|(?:有权|可以|可)[^。；，,]{0,6}提前(?:收回|解除|终止)[^。；]{0,20}(?:无需|不(?:予|承担|作|用))(?:任何)?(?:赔偿|补偿|违约)",
      "对方想停就停，你刚安排好的住处、工作、服务可能说没就没。",
      "“对方解约要什么理由、提前几天通知、怎么赔我？我这边有没有一样的权利？”", "actor"),
    R("penalty_all", None, 3, "违约就扣光或赔全部",
      r"(?:违约|提前(?:退租|解约|解除|终止|离职|退费)|逾期)[^。；]{0,50}(?:全部(?:押金|保证金|费用|房租|租金|款项)[^。；]{0,8}(?:不退|不予退还|没收|扣除|归)|(?:支付|赔偿|缴纳|补齐)[^。；]{0,10}(?:剩余|全部|整个|全年)[^。；]{0,6}(?:租金|费用|款项|工资|合同金额))",
      "罚得比实际损失大得多，一旦有事，代价很重。",
      "“能不能改成按实际损失算，或者最多赔一个月？对方违约时赔多少？”", "burden",
      {"": "《民法典》第五百八十五条：约定的违约金过分高于造成的损失的，可以请求法院或仲裁机构适当减少。"}),
    R("one_side_exempt", None, 3, "出了事对方不负责",
      r"(?:概不|一概不|均不|不|无需)(?:承担|负)(?:任何|一切)?(?:法律|经济|赔偿)?责任|(?:概|均)与[^。；，]{0,10}无关|(?:后果|责任|风险)自负|[^。；]{0,6}(?:自行承担|自负)(?:一切|全部)(?:责任|后果|风险|损失)|免除[^。；]{0,8}(?:一切|全部)责任",
      "哪怕问题出在对方身上，这句话也想让你自己兜着。",
      "“因为你们的过错造成的人身伤害和财物损失，应该你们赔，能不能写明？”", "exempt",
      {"": "《民法典》第五百零六条：造成对方人身损害，或因故意、重大过失造成对方财产损失的免责条款无效。"}, neg=False,
      unless=r"不可抗力"),
    R("final_say", None, 2, "解释权归对方一家",
      r"(?:最终)?解释权[^。；]{0,4}(?:归|在|属)|(?:保留|拥有|享有)[^。；]{0,10}最终解释|以[^。；，]{0,8}(?:本店|本公司|本中心|甲方|公司)[^。；，]{0,4}解释为准",
      "以后对某句话理解不一样，对方想说自己说了算。",
      "“这句能不能删掉？理解不一致时按通常理解，不是一方说了算。”", "strong",
      {"": "《民法典》第四百九十八条：格式条款有两种以上解释的，应当作出不利于提供方的解释。"}),
    R("repair_all", "rent", 3, "维修、损坏全让一方掏",
      r"(?:一切|全部|所有|任何)[^。；]{0,14}(?:维修|修缮|修理|损坏)[^。；]{0,20}(?:由)?[^。；]{0,8}(?:承担|负责|自理)|(?:维修|修缮|修理)(?:费用|费)?[^。；]{0,8}(?:均|全部|一律)?由(?:乙方|承租方|承租人|租客|甲方|出租方)[^。；]{0,4}(?:承担|负责|自理)",
      "热水器、空调、水管这类本来老化坏掉的东西，也可能要你掏钱。",
      "“能不能分开写：我用坏的我修；自然老化和房子本身的问题房东修，几天内修好？”", "burden",
      {"rent": "《民法典》第七百一十二、七百一十三条：出租人应履行维修义务，当事人另有约定的除外（所以这句约定了就可能算数，签前要改）。"},
      unless=r"因(?:乙方|承租[方人]|租客).{0,8}(?:原因|过错|使用不当|人为)"),
    R("waive", None, 3, "让你放弃权利",
      r"(?:自愿)?放弃[^。；]{0,16}(?:权利|追究|索赔|赔偿|社保|社会保险|公积金|仲裁|诉讼|投诉|加班费|经济补偿)|不得(?:以任何(?:理由|方式|形式))?[^。；]{0,8}(?:投诉|起诉|仲裁|索赔|追究)",
      "先让你签字认了，以后吃亏也张不开口。",
      "“这句我不能接受，请删掉。”", "strong", neg=False),
    R("deemed", None, 2, "不吭声就算你同意",
      r"(?:视为|视同|默认)[^。；]{0,6}(?:同意|认可|接受|确认|验收合格|合格|放弃|无异议)",
      "没看到通知、没来得及提意见，就当你认了。",
      "“能不能改成必须我书面确认才算？至少给足天数，并用我确认过的方式通知到我。”", "strong"),
    R("open_terms", None, 2, "重要内容留着以后再说",
      r"另行(?:通知|规定|公布|制定|收费|计费|收取)|以[^。；，]{0,10}(?:规定|通知|公告|规章制度|实际(?:发生|情况))为准|按(?:公司|本店|本中心|甲方)[^。；，]{0,8}(?:规定|制度)执行",
      "现在看不到内容，等于提前答应了一个空白。",
      "“这些规定现在能给我看吗？请作为附件签在一起；以后新增要我同意。”", "strong"),
    R("late_fee", None, 2, "滞纳金、日罚款偏高",
      r"(?:滞纳金|违约金|罚金)[^。；]{0,20}(?:每日|每天|按日|按天|日)[^。；]{0,14}(?:百分之[一二三四五六七八九十0-9.]+|\d+(?:\.\d+)?%)|(?:每日|每天|按日)[^。；]{0,14}(?:百分之[一二三四五六七八九十]|\d+(?:\.\d+)?%)[^。；]{0,8}(?:滞纳金|违约金)",
      "按天算，拖几周就是一大笔。",
      "“日比例能不能降下来，并加个总额上限？对方拖延时是不是也一样算？”", "burden",
      {"": "《民法典》第五百八十五条：违约金过分高于损失的，可以请求适当减少。"}),
    R("court", None, 1, "打官司要去对方那边",
      r"(?:由|向|提交)[^。；，]{0,6}(?:甲方|乙方|本公司|出租方|卖方|供方)(?:所在地|住所地)[^。；]{0,10}(?:法院|仲裁)",
      "对方在外地的话，维权的路费和时间都是你的。",
      "“能不能改成合同履行地（房子、店面、施工地所在地）？”", "strong"),
    # ---- 租房 ----
    R("enter_room", "rent", 2, "房东可以自己进门",
      r"(?:甲方|出租方|出租人|房东)[^。；]{0,8}(?:有权|可以|可)?(?:随时|自行)[^。；]{0,6}(?:进入|入内|查看|检查)",
      "住着的时候隐私和财物都没保障。",
      "“进门前能不能先约时间、我同意了再来？紧急情况除外。”", "strong",
      {"rent": "《住房租赁条例》第九条：出租人不得擅自进入租赁住房，但经承租人同意或依法可以进入的除外。"}),
    R("evict", "rent", 3, "可以断水电、换锁赶人",
      r"(?:停水|停电|停气|断水|断电|换锁|锁门|清理(?:租客|承租方|乙方)?(?:的)?物品|视为(?:废弃物|抛弃))",
      "一有争议就可能被直接赶走，东西也可能没了。",
      "“这句请删掉。要解约也该先书面通知，给我搬家的时间。”", "strong",
      {"rent": "《住房租赁条例》第十二条：出租人解除合同应通知承租人并留出合理腾退时间，不得用暴力、威胁或其他非法方式迫使腾退。"}),
    # ---- 劳动 / 实习 ----
    R("job_deposit", "labor intern", 3, "收押金或扣证件",
      r"(?:收取|缴纳|交纳|支付|预交|扣留)[^。；]{0,10}(?:押金|保证金|担保金|服装押金|培训费)|(?:扣押|扣留|保管|收存|交由)[^。；]{0,12}(?:身份证|毕业证|学历证|学生证|证件)|(?:身份证|毕业证|学历证|学生证)(?:原件)?[^。；]{0,10}(?:扣押|保管|上交|交给|交由)",
      "入职或实习本来就不该交这个钱、押这个证。",
      "“按规定不能收押金、扣证件，请删掉。”", "strong",
      {"labor": "《劳动合同法》第九条：用人单位不得扣押劳动者证件，不得要求提供担保或以其他名义收取财物。",
       "intern": "《职业学校学生实习管理规定》第二十条（适用于职业学校学生实习）：不得收实习押金、培训费等，不得扣押证件。"}),
    R("job_penalty", "labor", 3, "让员工赔违约金",
      r"(?:乙方|员工|劳动者|职工)[^。；]{0,40}(?:支付|赔偿|缴纳)[^。；]{0,14}违约金|违约金[^。；]{0,12}由(?:乙方|员工|劳动者)",
      "一般离职、迟到之类不能让员工赔违约金，只有专项培训服务期、竞业限制两种例外。",
      "“这是哪一种违约金？如果不是专项培训或竞业限制，请删掉。”", "strong",
      {"labor": "《劳动合同法》第二十二、二十三、二十五条：除服务期和竞业限制外，用人单位不得约定由劳动者承担违约金。"}),
    R("no_social", "labor", 3, "不缴社保或用钱代替",
      r"(?:不(?:予)?(?:缴纳|购买|办理)|无需缴纳|放弃(?:缴纳)?|以[^。；，]{0,10}(?:补贴|现金)[^。；，]{0,6}代替)[^。；]{0,6}(?:社会保险|社保|五险)|(?:社会保险|社保|五险)[^。；]{0,14}(?:不(?:予)?缴纳|自行(?:缴纳|解决|承担)|以[^。；]{0,6}(?:补贴|现金))",
      "看病、工伤、失业、养老都会受影响，签了字也不代表就没问题。",
      "“社保什么时候开始缴、按什么基数？请写进合同。”", "strong",
      {"labor": "《劳动合同法》第十七条：社会保险是劳动合同必备条款；第三十八条：未依法缴纳社保的，劳动者可以解除合同。"}, neg=False),
    R("overtime_in", "labor intern", 2, "加班费说已经包在工资里",
      r"(?:工资|薪资|薪酬|月薪)[^。；]{0,14}(?:已)?(?:包含|含)[^。；]{0,12}加班|加班[^。；]{0,12}(?:不(?:另行)?(?:支付|计算)|无(?:加班费|报酬)|视为自愿)",
      "以后加班再多，对方都可能说钱早给过了。",
      "“基本工资多少、加班费怎么算，能不能分开写清？”", "strong", neg=False),
    R("quit_limit", "labor", 2, "辞职要公司批准或提前太久",
      r"(?:乙方|员工|劳动者)[^。；]{0,20}(?:辞职|离职|解除(?:本)?合同)[^。；]{0,24}(?:(?:须|需|必须|应)(?:经|征得)[^。；]{0,8}(?:同意|批准)|提前(?:六十|九十|60|90|两个月|三个月|2个月|3个月)(?:日|天)?)",
      "想走的时候可能被卡着不让走或扣工资。",
      "“能不能按法律规定写：提前三十天书面通知，试用期内提前三天？”", "strong",
      {"labor": "《劳动合同法》第三十七条：提前三十日书面通知可以解除；试用期内提前三日通知可以解除。"}),
    R("fine_wage", "labor intern", 2, "罚款、扣工资",
      r"(?:罚款|扣(?:除|发)[^。；]{0,6}(?:工资|薪资|报酬|全部)|工资(?:不予发放|扣除))",
      "扣多少由公司定，到手钱不稳。",
      "“扣款的依据是什么？制度给我看一下，能不能删掉罚款或写清上限？”", "strong"),
    # ---- 装修 ----
    R("extra_items", "decor", 3, "增项、据实结算没有上限",
      r"增项|增加(?:的)?项目|据实结算|按实(?:结算|际(?:发生|用量|工程量))|另行(?:收费|计费|收取)|以实际结算(?:价)?为准",
      "开工后不断加钱是装修最常见的坑，报价低不代表总价低。",
      "“增项要我书面签字确认价格后才能做，总增项能不能定个上限？没签字的不付钱。”", "strong",
      unless=r"(?:书面|签字)(?:确认|同意)[^。；]{0,8}(?:后|方可|才)"),
    R("prepay_high", "decor purchase", 3, "钱大部分要提前给",
      r"(?:签订|签约|订立|开工|下单)[^。；]{0,16}(?:支付|付)[^。；]{0,14}(?:(?:6\d|7\d|8\d|9\d|100)%|百分之(?:[六七八九]十|一百)|全部|全款|全额)|一次性(?:付清|支付(?:全部|全款))",
      "钱先给完了，活没干好、货不对时你手里没有筹码。",
      "“能不能分期付，跟进度和验收挂钩，留一部分尾款验收后再给？”", "strong"),
    R("delay_free", "decor purchase", 2, "延期不算对方违约",
      r"(?:工期|交货|交付|交工|完工)[^。；]{0,24}(?:顺延|延期|延迟|推迟)[^。；]{0,24}(?:不(?:承担|算|视为)[^。；]{0,8}(?:违约|责任)|免责)",
      "拖多久都可能不用赔。",
      "“只有哪些情况能顺延？其他延期每天赔多少？超过几天我可以解约退款？”", "strong", neg=False),
    R("default_accept", "decor purchase", 3, "入住或使用就算验收合格",
      r"(?:入住|使用|收货|签收|搬入|启用)[^。；]{0,10}(?:即|就|则)(?:视为|视同|表示|代表|认定)?[^。；]{0,8}(?:验收合格|质量合格|无质量问题|认可质量)",
      "问题还没发现就已经算你认可了。",
      "“能不能改成双方书面验收签字才算？隐蔽工程单独验收。”", "strong"),
    # ---- 预付费 ----
    R("no_transfer", "prepaid", 2, "不能转卡或转让要收高费",
      r"(?:不得|不可|不能|禁止)(?:转让|转卡|转赠|转借)|转(?:卡|让)[^。；]{0,10}(?:手续费|费用)",
      "用不上了也转不出去，钱就砸在里面。",
      "“我用不上时能不能转给别人？手续费多少？”", "strong",
      {"prepaid": "《最高人民法院关于预付式消费的司法解释》第九条：不合理地限制消费者转让预付式消费合同债权的格式条款无效。"}, neg=False),
    R("expire", "prepaid", 2, "过期作废、丢卡不补",
      r"(?:过期|逾期|到期)[^。；]{0,10}(?:作废|清零|失效|不退)|(?:丢失|遗失)[^。；]{0,8}不(?:予)?(?:补办|补卡|挂失)",
      "没用完的次数和钱直接没了。",
      "“没用完的部分能不能延期或退款？卡丢了怎么补？”", "burden",
      {"prepaid": "《最高人民法院关于预付式消费的司法解释》第九条：约定丢失记名预付卡后不补办的格式条款无效。"}, neg=False),
    R("move_shop", "prepaid", 2, "门店搬迁、换人经营你得认",
      r"(?:搬迁|迁址|变更(?:经营场所|门店|地址)|更换门店|转让(?:给第三方|经营权)|合并)[^。；]{0,30}(?:不(?:予)?退|继续有效|无异议|不得(?:要求)?退)",
      "店搬远了或换了老板，你去不了也退不了。",
      "“搬远了或换老板时，我能不能按没用的部分退钱？”", "strong",
      {"prepaid": "《最高人民法院关于预付式消费的司法解释》第十三条：迁店造成明显不便、未经同意把义务转给第三人的，消费者可以请求解除合同。"}, neg=False),
]

NEG_BEFORE = re.compile(r"(?:不得|无权|不可以?|不能|禁止|严禁|不应|不会)[^，,。；]{0,8}$")
CN = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def cn_int(s):
    if s.isdigit():
        return int(s)
    if "十" in s:
        a, _, b = s.partition("十")
        return (CN.get(a, 1) if a else 1) * 10 + CN.get(b, 0)
    return CN.get(s, 0)


# ---------- 判断偏向 ----------

def actor_before(sentence, pos, ctype, parties):
    """命中位置之前（含开头几个字）最近提到的是哪一方；说“双方”返回 both。"""
    words = ROLE_WORDS[ctype]
    # “向甲方支付”“赔偿乙方”里的那一方是收钱的，不是做事的，先盖掉
    anyone = f"{words['weak']}|{words['strong']}|甲方|乙方"
    head = re.sub(rf"(?:向|给|赔偿给?|赔付给?|补偿给?|归)(?:{anyone})", lambda m: " " * len(m.group()), sentence[:pos + 6])
    best, where = None, -1
    for pat, side in ((words["weak"], "weak"), (words["strong"], "strong"), ("甲方", parties["甲方"]),
                      ("乙方", parties["乙方"]), ("双方|任何一方|任一方|一方", "both")):
        for m in re.finditer(pat, head):
            if m.start() > where:
                best, where = side, m.start()
    return best


def other(side):
    return "weak" if side == "strong" else "strong"


def favored(rule, sentence, match, ctype, parties):
    """这句话偏向哪一方。返回 strong / weak / both。"""
    kind = rule["side"]
    # “某方有权没收 / 扣除 / 不退”：有权的那一方占便宜
    take = re.search(r"有权[^，,。；]{0,14}(?:没收|扣除|扣收|不予(?:退还|返还)|不退)", sentence)
    if take and rule["id"] in ("no_refund", "penalty_all", "deposit_vague"):
        return actor_before(sentence, take.start() - 6, ctype, parties) or "strong"
    if kind in ("strong", "weak"):
        # 主语明确是弱势方在“有权”做某事时，反过来算
        who = actor_before(sentence, match.start(), ctype, parties)
        if rule["id"] == "enter_room":
            return "strong"
        if who == "weak" and re.search(r"(?:有权|可以)", match.group()):
            return "weak"
        return kind
    who = actor_before(sentence, match.start() if kind == "actor" else match.end() - 6, ctype, parties)
    if who == "both":
        return "both"
    if who is None:
        return "strong"
    if kind in ("actor", "exempt"):
        return who
    return other(who)  # burden：掏钱的是 who，偏向另一方


def mk(rid, level, title, why, ask, s, fav, law=""):
    return {"id": rid, "级": level, "题": title, "因": why, "问": ask, "依据": law, "条": s["条"], "行": s["行"],
            "原文": s["原文"], "偏向": fav}


# ---------- 需要算一算的规则 ----------

def months(num, unit):
    return cn_int(num) * (12 if unit == "年" else 1)


def probation_checks(sents, text):
    term = re.search(rf"(?:合同|劳动合同)(?:的)?期限[^。\n]{{0,6}}?(?:为)?\s*({NUM})\s*(?:个)?(年|月)", text)
    if not term:
        term = re.search(rf"(?:固定期限|期限为)\s*({NUM})\s*(?:个)?(年|月)", text)
    out = []
    law = "《劳动合同法》第十九条：三个月以上不满一年最长一个月；一年以上不满三年最长两个月；三年以上固定期限和无固定期限最长六个月；不满三个月不得约定试用期。第八十三条：违法约定且已履行的要赔。"
    for s in sents:
        m = re.search(rf"试用期(?!内|间|届满|满)[^。；，,0-9一二两三四五六七八九十]{{0,6}}({NUM})\s*(?:个)?(月|年)", s["原文"])
        if m:
            n = months(m.group(1), m.group(2))
            limit = None
            if term:
                t = months(term.group(1), term.group(2))
                limit = 0 if t < 3 else 1 if t < 12 else 2 if t < 36 else 6
            elif "无固定期限" in text:
                limit = 6
            if (limit is not None and n > limit) or n > 6:
                top = f"这个合同期限最长 {limit} 个月" if limit else ("这个合同期限不能约定试用期" if limit == 0 else "任何期限最长 6 个月")
                out.append(mk("probation_long", 3, "试用期超过法定上限",
                              f"写了 {n} 个月，{top}。试用期工资低、走人也容易。",
                              "“按合同期限，试用期能不能改到法定上限以内？”", s, "strong", law))
            elif limit is None and n > 1:
                out.append(mk("probation_check", 2, "试用期要对着合同期限核一下",
                              f"写了 {n} 个月，但没认出合同期限。期限越短，允许的试用期越短。",
                              "“合同期限是几年？试用期按这个期限最长能约几个月？”", s, "strong", law))
        m = re.search(r"试用期[^。；]{0,30}(?:工资|薪资|薪酬|待遇)[^。；]{0,30}?(?:百分之([一二三四五六七八九十0-9]+)|(\d+)%|([一二三四五六七])折)", s["原文"])
        if m:
            pct = cn_int(m.group(1)) if m.group(1) else int(m.group(2)) if m.group(2) else cn_int(m.group(3)) * 10
            if pct < 80:
                out.append(mk("probation_pay", 3, "试用期工资低于八成", f"写的是 {pct}%，低于法定的百分之八十。",
                              "“试用期工资能不能提到转正工资的八成以上，且不低于当地最低工资？”", s, "strong",
                              "《劳动合同法》第二十条：试用期工资不得低于本单位相同岗位最低档工资或约定工资的百分之八十，且不得低于当地最低工资标准。"))
    return out


def noncompete_checks(sents, text):
    out = []
    for s in sents:
        if "竞业" not in s["原文"]:
            continue
        m = re.search(rf"({NUM})\s*(?:个)?(年|月)", s["原文"])
        if m and months(m.group(1), m.group(2)) > 24:
            out.append(mk("noncompete_long", 3, "竞业限制超过两年", "离职后很久都不能在同行做事。",
                          "“竞业期限能不能缩短到两年以内？越短越好。”", s, "strong", "《劳动合同法》第二十四条：竞业限制期限不得超过二年。"))
    if any("竞业" in s["原文"] for s in sents) and not re.search(r"(?:经济)?补偿", text):
        s = next(s for s in sents if "竞业" in s["原文"])
        out.append(mk("noncompete_free", 3, "限制你去同行，却没写给多少补偿", "不让你干老本行，又不给钱。",
                      "“竞业限制期间每月补偿多少？不给补偿能不能删掉这条？”", s, "strong",
                      "《劳动合同法》第二十三条：约定竞业限制的，在竞业限制期限内按月给予经济补偿。"))
    return out


def amount_checks(sents, ctype, parties):
    """定金比例、违约金倍数、日比例。"""
    out = []
    for s in sents:
        t = s["原文"]
        m = re.search(r"定金[^。；]{0,30}?(?:(\d+(?:\.\d+)?)%|百分之([一二三四五六七八九十百0-9]+))", t)
        if m:
            pct = float(m.group(1)) if m.group(1) else cn_int(m.group(2))
            if pct > 20:
                out.append(mk("earnest_high", 3, "定金超过两成", f"定金写到 {pct:g}%。超出两成的部分不按定金算，但钱要回来很麻烦。",
                              "“定金能不能降到总价两成以内，或者改叫预付款并写清怎么退？”", s, "strong",
                              "《民法典》第五百八十六条：定金不得超过主合同标的额的百分之二十，超过部分不产生定金的效力。"))
        m = re.search(rf"违约金[^。；]{{0,24}}?(?:(\d+(?:\.\d+)?)%|百分之([一二三四五六七八九十0-9]+)|({NUM})\s*个月(?:的)?(?:房租|租金|工资)|(双倍|两倍|三倍))", t)
        if m and not re.search(r"每[日天]|按[日天]", t):
            big = (m.group(1) and float(m.group(1)) >= 30) or (m.group(2) and cn_int(m.group(2)) >= 30) \
                or (m.group(3) and cn_int(m.group(3)) >= 2) or m.group(4)
            if big:
                who = actor_before(t, m.start(), ctype, parties)
                fav = "both" if who == "both" else other(who) if who else "strong"
                out.append(mk("penalty_high", 3, "违约金偏高",
                              "数额比常见的高不少（这是经验判断，不是法定标准），一旦违约代价很重。",
                              "“能不能降下来？对方违约时是不是赔一样多？”", s, fav,
                              "《民法典》第五百八十五条：约定的违约金过分高于造成的损失的，可以请求适当减少。"))
    return out


def one_sided_penalty(sents, ctype, parties):
    """违约金或赔偿只写了一方。"""
    who_pays = {}
    for s in sents:
        t = s["原文"]
        if re.search(r"概不|不承担|不予赔偿|无需赔偿", t):
            continue
        for m in re.finditer(r"违约金|双倍返还|赔偿", t):
            head = re.split(r"[，,]", t[:m.start()])
            who = None
            for part in reversed(head):
                who = actor_before(part, len(part), ctype, parties)
                if who:
                    break
            if who:
                for k in (("weak", "strong") if who == "both" else (who,)):
                    who_pays.setdefault(k, s)
    if len(who_pays) == 1:
        side, s = next(iter(who_pays.items()))
        return [mk("penalty_one_side", 2, "只写了一方违约要赔", "全文只看到" + ROLES[ctype][side] + "违约要赔钱，另一方违约怎么办没写。",
                   "“对方违约（比如提前收回、不按时交付）赔多少？请写对等的一条。”", s, other(side))]
    return []


# ---------- 扫描 ----------

def scan(text, ctype=None, me=None):
    """ctype: TYPES 的键；me: 'weak' 或 'strong'。"""
    ctype = ctype or guess_type(text)
    result = {"类型": ctype, "类型名": TYPES.get(ctype, "没认出来"), "我方": me, "句数": 0, "甲乙是猜的": False, "风险": [], "对我有利": []}
    norm = text.translate(WIDE)
    sents = split_sentences(norm)
    result["句数"] = len(sents)
    if not sents:
        return result
    if ctype is None:
        ctype = "purchase"
    parties, guessed = party_map(norm, ctype)
    result["甲乙是猜的"] = guessed
    hits = []
    for s in sents:
        t = s["原文"]
        for rule in RULES:
            if ctype not in rule["types"]:
                continue
            for m in rule["re"].finditer(t):
                if rule["neg"] and NEG_BEFORE.search(t[:m.start()]):
                    continue
                if rule["unless"] and rule["unless"].search(t):
                    continue
                law = rule["law"].get(ctype) or rule["law"].get("", "")
                hits.append(mk(rule["id"], rule["level"], rule["title"], rule["why"], rule["ask"], s,
                               favored(rule, t, m, ctype, parties), law))
                break
    hits += amount_checks(sents, ctype, parties)
    if ctype == "labor":
        hits += probation_checks(sents, norm) + noncompete_checks(sents, norm)
    hits += one_sided_penalty(sents, ctype, parties)
    hits.sort(key=lambda h: (-h["级"], h["行"]))
    accept = {h["原文"] for h in hits if h["id"] == "default_accept"}
    hits = [h for h in hits if not (h["id"] == "deemed" and h["原文"] in accept)]
    seen = set()
    for h in hits:
        key = (h["id"], h["原文"])
        if key in seen:
            continue
        seen.add(key)
        result["对我有利" if me and h["偏向"] == me else "风险"].append(h)
    return result


LEVEL = {3: "高", 2: "中", 1: "低"}


def where(h):
    return f"{h['条']}（第 {h['行']} 行）" if h["条"] else f"第 {h['行']} 行"


def render(r, limit=5):
    if not r["句数"]:
        return "没有读到合同文字。"
    me = ROLES.get(r["类型"], {}).get(r["我方"], "没说")
    out = [f"按“{r['类型名']}”看，你是：{me}。共 {r['句数']} 句，找到 {len(r['风险'])} 处要留意。"]
    if r["甲乙是猜的"]:
        out.append("合同里没认出甲方乙方分别是谁，按常见情况算的，请核对。")
    if r["句数"] < 5:
        out.append("文字很少，可能只是一部分。请贴完整合同再看一次。")
    if not r["风险"]:
        out.append("按常见写法没找到对你明显不利的坑。这不代表合同没问题：缺了什么、数字对不对，还要人看。")
    for i, h in enumerate(r["风险"][:limit], 1):
        out += [f"\n{i}. [{LEVEL[h['级']]}] {h['题']}  {where(h)}", f"   原文：{h['原文'][:120]}", f"   为什么：{h['因']}", f"   可以问：{h['问']}"]
        if h["依据"]:
            out.append(f"   依据：{h['依据']}")
    rest = r["风险"][limit:]
    if rest:
        out.append(f"\n另有 {len(rest)} 处：" + "；".join(f"{h['题']}（{where(h)}）" for h in rest[:15]) + ("……" if len(rest) > 15 else ""))
    if r["对我有利"]:
        out.append("\n这些写得偏向你（太偏的可能不被认可，也容易起争议）：" + "；".join(f"{h['题']}（{where(h)}）" for h in r["对我有利"][:8]))
    out.append("\n这是帮你读懂合同、找常见风险，不是律师意见。金额大或已经起纠纷，请问律师或打 12348（全国公共法律服务热线）。")
    return "\n".join(out)


def side_of(word, ctype):
    """把“房东”“租客”“乙方”这类说法换成 weak / strong。"""
    if not word:
        return None
    if word in ("weak", "strong"):
        return word
    for side in ("weak", "strong"):
        if word == ROLES[ctype][side] or re.fullmatch(ROLE_WORDS[ctype][side], word):
            return side
    return None


def parse_type(word):
    alias = {"租房": "rent", "租赁": "rent", "劳动": "labor", "劳动合同": "labor", "实习": "intern", "装修": "decor",
             "预付": "prepaid", "预付费": "prepaid", "培训": "prepaid", "健身": "prepaid", "健身卡": "prepaid",
             "采购": "purchase", "服务": "purchase"}
    return word if word in TYPES else alias.get(word)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", help="合同文件（.txt .md .docx），- 表示从标准输入读")
    p.add_argument("--type", default="", help="租房 / 劳动 / 实习 / 装修 / 预付费 / 采购；不填就猜")
    p.add_argument("--me", default="", help="你是哪一方：租客、房东、员工、公司、实习生、业主、装修公司、消费者、商家、买方、卖方、甲方、乙方")
    p.add_argument("--limit", type=int, default=5, help="详细列几条，默认 5")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        text = read_text(a.file)
    except (OSError, ValueError, UnicodeError) as e:
        print(f"读不了：{e}", file=sys.stderr)
        return 2
    ctype = None
    if a.type:
        ctype = parse_type(a.type)
        if not ctype:
            print("认不出合同类型。可选：租房、劳动、实习、装修、预付费、采购", file=sys.stderr)
            return 2
    ctype = ctype or guess_type(text)
    me = None
    if a.me:
        base = ctype or "purchase"
        me = party_map(text, base)[0].get(a.me) or side_of(a.me, base)
        if not me:
            print(f"认不出身份“{a.me}”。这类合同的两方是：{ROLES[base]['weak']}、{ROLES[base]['strong']}（或写甲方、乙方）", file=sys.stderr)
            return 2
    r = scan(text, ctype, me)
    print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else render(r, max(a.limit, 1)))
    return 0 if r["句数"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
