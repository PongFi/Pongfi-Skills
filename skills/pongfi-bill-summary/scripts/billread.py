"""读微信支付 / 支付宝账单（csv 或 xlsx），整理成统一的记录，并处理退款。只用标准库，不联网。

金额一律用“分”（整数）保存，避免小数误差。
记录的“类型”：消费、收入、往来（人与人之间的转账红包）、内部（自己账户倒手、理财、还款）、退款、关闭。
"""
import csv
import io
import re
import zipfile
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.etree import ElementTree as ET

MAX_BYTES = 30 * 1024 * 1024
MAX_XML = 80 * 1024 * 1024
MAX_ROWS = 100000


class BillError(Exception):
    """文件读不了。消息直接给用户看。"""


# ---------- 读成一行一行的格子 ----------

def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _xml(z, name):
    if z.getinfo(name).file_size > MAX_XML:
        raise BillError("这个表格太大了，请按月分开导出")
    data = z.read(name)
    if b"<!DOCTYPE" in data[:2000] or b"<!ENTITY" in data:
        raise BillError("这个 xlsx 里有不正常的内容，请重新从 App 里导出")
    return ET.fromstring(data)


def _text_of(node):
    """单元格文字。跳过拼音标注（rPh）。"""
    out = []
    for child in node:
        if _local(child.tag) == "t":
            out.append(child.text or "")
        elif _local(child.tag) == "r":
            out.extend(t.text or "" for t in child if _local(t.tag) == "t")
    return "".join(out)


def _column(ref):
    n = 0
    for ch in ref:
        if not ch.isalpha():
            break
        n = n * 26 + ord(ch.upper()) - 64
    return n - 1


def read_xlsx(data):
    """返回 [工作表, ...]，每个工作表是 [[格子文字, ...], ...]。"""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            shared = []
            if "xl/sharedStrings.xml" in names:
                shared = [_text_of(si) for si in _xml(z, "xl/sharedStrings.xml") if _local(si.tag) == "si"]
            sheets = sorted((n for n in names if re.fullmatch(r"xl/worksheets/[^/]+\.xml", n)),
                            key=lambda n: (len(n), n))
            if not sheets:
                if any(n.lower().endswith((".csv", ".xlsx")) for n in names):
                    raise BillError("这是压缩包，请先解压，把里面的账单文件发给我")
                raise BillError("这不是能读的 xlsx 表格")
            result = []
            for name in sheets:
                rows = []
                for row in _xml(z, name).iter():
                    if _local(row.tag) != "row":
                        continue
                    cells = []
                    for c in row:
                        if _local(c.tag) != "c":
                            continue
                        idx = _column(c.get("r", "")) if c.get("r") else len(cells)
                        if idx > 200:
                            continue
                        kind = c.get("t", "n")
                        value = ""
                        if kind == "inlineStr":
                            value = "".join(_text_of(x) for x in c if _local(x.tag) == "is")
                        else:
                            v = next((x for x in c if _local(x.tag) == "v"), None)
                            if v is not None and v.text is not None:
                                value = v.text
                                if kind == "s":
                                    value = shared[int(value)]
                        while len(cells) <= idx:
                            cells.append("")
                        cells[idx] = value
                    rows.append(cells)
                    if len(rows) > MAX_ROWS:
                        raise BillError("记录超过 10 万行，请按月分开导出")
                result.append(rows)
            return result
    except zipfile.BadZipFile:
        raise BillError("这个 xlsx 文件是坏的，请重新导出")
    except RuntimeError:
        raise BillError("这个文件有密码。账单压缩包请先用密码解压，再把里面的文件发给我")
    except (ET.ParseError, KeyError, IndexError, ValueError):
        raise BillError("这个 xlsx 的内容读不出来，请用 Excel 或 WPS 打开后另存一次")


def decode(data):
    encodings = ("utf-16",) if data[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "gb18030")
    for enc in encodings:
        try:
            text = data.decode(enc)
        except UnicodeDecodeError:
            continue
        if "\x00" not in text:
            return text
    raise BillError("文字编码认不出来，像是乱码或不是账单文件。请重新从 App 导出")


def read_tables(path):
    p = Path(path)
    if not p.is_file():
        raise BillError(f"找不到文件：{p.name}")
    if p.stat().st_size > MAX_BYTES:
        raise BillError("文件超过 30MB，请按月分开导出")
    data = p.read_bytes()
    if not data.strip():
        raise BillError(f"{p.name} 是空的")
    if data[:4] == b"%PDF":
        raise BillError("这是 PDF（一般是盖章证明用的）。请导出“用于个人对账”的表格版")
    if data[:4] == b"\xd0\xcf\x11\xe0":
        raise BillError("这是旧版 .xls 或加了密码的表格。请用 Excel 或 WPS 打开，另存为 .xlsx 或 .csv")
    if data[:2] == b"PK":
        return read_xlsx(data)
    text = decode(data)
    head = text[:5000]
    delimiter = "\t" if head.count("\t,") == 0 and head.count("\t") > head.count(",") else ","
    try:
        rows = []
        for row in csv.reader(io.StringIO(text), delimiter=delimiter):
            rows.append(row)
            if len(rows) > MAX_ROWS:
                raise BillError("记录超过 10 万行，请按月分开导出")
    except csv.Error:
        raise BillError("这个文件不是正常的表格，请重新导出")
    return [rows]


# ---------- 单元格换算 ----------

def clean(value):
    return str(value).replace("\ufeff", "").strip().strip("\t").strip()


def head_key(value):
    """表头归一：去空格，全角括号换半角，去掉“(元)”。"""
    s = re.sub(r"\s+", "", clean(value)).replace("（", "(").replace("）", ")")
    return re.sub(r"\((元|人民币|RMB|CNY)\)", "", s, flags=re.I)


def parse_money(value):
    """'¥1,234.50' -> 123450；认不出返回 None。"""
    s = clean(value).replace(",", "").replace("，", "")
    s = re.sub(r"^([+-]?)\s*(?:[¥￥]|CNY|RMB)\s*", r"\1", s, flags=re.I).rstrip("元 ")
    if not re.fullmatch(r"[+-]?(\d+(\.\d*)?|\.\d+)([Ee][+-]?\d+)?", s):
        return None
    try:
        cents = Decimal(s) * 100
        if abs(cents) > Decimal(10) ** 14:
            return None
        return int(cents.quantize(Decimal(1)))
    except (InvalidOperation, OverflowError):
        return None


def parse_time(value):
    s = clean(value)
    if re.fullmatch(r"\d{5}(\.\d+)?", s) and 30000 < float(s) < 80000:  # Excel 里的日期序号
        return (datetime(1899, 12, 30) + timedelta(days=float(s)) + timedelta(microseconds=500000)).replace(microsecond=0)
    m = re.match(r"^(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})日?(?:[ T]*(\d{1,2})[:：](\d{1,2})(?:[:：](\d{1,2}))?)?", s)
    if not m:
        m = re.match(r"^(20\d{2})(\d{2})(\d{2})(?:[ T]*(\d{2}):?(\d{2}):?(\d{2})?)?$", s)
    if not m:
        return None
    try:
        return datetime(*(int(x or 0) for x in m.groups()))
    except ValueError:
        return None


def yuan(cents):
    return f"{'-' if cents < 0 else ''}{abs(cents) // 100:,}.{abs(cents) % 100:02d}"


def mask(text):
    """长串数字（卡号、手机号、订单号、账号）只留后四位；邮箱打码。"""
    text = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "***@***", str(text))
    text = re.sub(r"\d{3}\*{3,}\d{2,4}", lambda m: "****" + re.sub(r"\D", "", m.group())[-4:], text)
    return re.sub(r"\d(?:[ -]?\d){7,}", lambda m: "****" + re.sub(r"\D", "", m.group())[-4:], text)


# ---------- 认表头 ----------

ALIASES = {
    "时间": ["交易时间", "交易创建时间", "付款时间", "创建时间"],
    "类型": ["交易类型", "类型"],
    "分类": ["交易分类"],
    "对方": ["交易对方"],
    "商品": ["商品", "商品说明", "商品名称"],
    "收支": ["收/支"],
    "金额": ["金额"],
    "方式": ["支付方式", "收/付款方式"],
    "状态": ["当前状态", "交易状态"],
    "订单号": ["交易单号", "交易订单号", "交易号"],
    "商户号": ["商户单号", "商家订单号", "商户订单号"],
    "备注": ["备注"],
}


def find_header(rows, limit=80):
    """在前几十行里找表头，返回 (行号, {字段: 列号})。"""
    for i, row in enumerate(rows[:limit]):
        keys = [head_key(c) for c in row]
        cols = {}
        for field, names in ALIASES.items():
            for name in names:
                if name in keys:
                    cols[field] = keys.index(name)
                    break
        if all(f in cols for f in ("时间", "收支", "金额", "对方")):
            return i, cols
    return None, None


def guess_source(cols, header):
    keys = {head_key(c) for c in header}
    if "当前状态" in keys and "类型" in cols:
        return "微信"
    if "交易状态" in keys and keys & {"交易订单号", "交易号", "商品说明", "商品名称", "交易分类"}:
        return "支付宝"
    return None


# ---------- 整理记录 ----------

CLOSED = re.compile(r"关闭|失败|已撤销|未支付|等待付款")
PARTIAL = re.compile(r"已退款\s*[（(]?\s*[¥￥]?\s*([\d,]+(?:\.\d+)?)")
INTERNAL_TEXT = re.compile(r"信用卡还款|花呗.*还款|还款.*花呗|借呗|零钱充值|零钱提现|提现|充值到零钱|零钱通|余额宝.*(转入|转出|单次|自动)|理财通|基金(申购|定投)")


def make_record(source, when, amount, **extra):
    rec = {"来源": source, "时间": when, "金额": abs(amount), "实付": abs(amount), "流向": 0, "类型": "消费",
           "原类型": "", "原分类": "", "对方": "", "商品": "", "方式": "", "状态": "", "订单号": "",
           "商户号": "", "备注": ""}
    rec.update(extra)
    return rec


def classify_wechat(r, direction):
    typ, status = r["原类型"], r["状态"]
    r["流向"] = -1 if direction == "支出" else 1 if direction == "收入" else 0
    if direction == "收入" and "退款" in typ:
        r["类型"] = "退款"
    elif CLOSED.search(status):
        r["类型"], r["实付"] = "关闭", 0
    elif r["流向"] == 0:
        r["类型"] = "内部"
    elif INTERNAL_TEXT.search(typ):
        r["类型"] = "内部"
    elif "转账" in typ or "红包" in typ or "群收款" in typ:
        r["类型"] = "往来"
    else:
        r["类型"] = "消费" if r["流向"] < 0 else "收入"
    if r["流向"] < 0:
        partial = PARTIAL.search(status)
        if "全额退款" in status or "已退还" in status:
            r["实付"], r["已退"] = 0, r["金额"]
        elif partial:
            back = parse_money(partial.group(1)) or 0
            r["实付"], r["已退"] = max(r["金额"] - back, 0), min(back, r["金额"])


def classify_alipay(r, direction):
    cat, status, item = r["原分类"], r["状态"], r["商品"]
    r["流向"] = -1 if direction == "支出" else 1 if direction == "收入" else 0
    if "退款成功" in status or cat == "退款" or item.startswith("退款"):
        r["类型"], r["流向"] = "退款", 1
    elif CLOSED.search(status):
        r["类型"], r["实付"] = "关闭", 0
    elif r["流向"] == 0 or cat in ("信用借还", "账户存取", "投资理财") or INTERNAL_TEXT.search(item):
        r["类型"] = "内部"
    elif cat == "转账红包":
        r["类型"] = "往来"
    else:
        r["类型"] = "消费" if r["流向"] < 0 else "收入"


def parse_platform(rows, start, cols, source):
    records, bad = [], 0
    for row in rows[start + 1:]:
        def get(field):
            i = cols.get(field)
            value = clean(row[i]) if i is not None and i < len(row) else ""
            return "" if value in ("/", "-") and field not in ("收支",) else value

        when, amount = parse_time(get("时间")), parse_money(get("金额"))
        if when is None or amount is None:
            # 末尾的说明行只有一两格有字，不算读坏
            if sum(1 for c in row if clean(c)) >= 5:
                bad += 1
            continue
        r = make_record(source, when, amount, 原类型=get("类型"), 原分类=get("分类"), 对方=get("对方"),
                        商品=get("商品"), 方式=get("方式"), 状态=get("状态"), 订单号=get("订单号"),
                        商户号=get("商户号"), 备注=get("备注"))
        direction = get("收支")
        direction = "支出" if direction.startswith("支") else "收入" if direction.startswith("收") else ""
        (classify_wechat if source == "微信" else classify_alipay)(r, direction)
        records.append(r)
    return records, bad


def read_platform_bill(path):
    """只认微信和支付宝。返回 (来源, 记录, 读不出的行数)。"""
    for rows in read_tables(path):
        start, cols = find_header(rows)
        if start is None:
            continue
        source = guess_source(cols, rows[start])
        if source:
            records, bad = parse_platform(rows, start, cols, source)
            if not records:
                raise BillError("找到了表头，但下面没有一条能读的记录")
            return source, records, bad
    raise BillError("没认出这是微信或支付宝的账单。请从 App 里导出账单明细（不要手动删改表头）")


# ---------- 退款对回原订单 ----------

def _same_order(refund, original):
    a, b = refund["订单号"], original["订单号"]
    if len(b) >= 12 and a.startswith(b) and a != b:
        return True
    return len(original["商户号"]) >= 8 and refund["商户号"] == original["商户号"]


def apply_refunds(records):
    """把退款记到原订单上。找不到原订单的退款标 “孤立退款”，汇总时单独抵扣。"""
    records.sort(key=lambda r: r["时间"])
    taken = {}
    spends = [r for r in records if r["类型"] in ("消费", "往来", "关闭") and r["流向"] <= 0]
    for ref in (r for r in records if r["类型"] == "退款"):
        candidates = [o for o in spends if o["来源"] == ref["来源"] and o["时间"] <= ref["时间"] + timedelta(minutes=1)
                      and ref["时间"] - o["时间"] <= timedelta(days=180)]
        left = lambda o: o["金额"] - taken.get(id(o), 0)
        hit = next((o for o in reversed(candidates) if _same_order(ref, o) and left(o) >= ref["金额"]), None)
        if hit is None:
            peer = [o for o in reversed(candidates) if o["对方"] and o["对方"] == ref["对方"] and left(o) >= ref["金额"]]
            marked = [o for o in peer if o.get("已退", 0) == ref["金额"] and taken.get(id(o), 0) == 0]
            exact = [o for o in peer if o["金额"] == ref["金额"]]
            hit = (marked or exact or [None])[0]
        ref["孤立退款"] = hit is None
        if hit is None:
            continue
        taken[id(hit)] = taken.get(id(hit), 0) + ref["金额"]
        ref["原订单"] = hit
        # 账单状态里已经扣过的（微信），这里不再扣第二次
        if "已退" not in hit and hit["类型"] != "关闭":
            hit["实付"] = max(hit["金额"] - taken[id(hit)], 0)
    return records
