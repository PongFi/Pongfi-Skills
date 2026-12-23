#!/usr/bin/env python3
"""发布文案量尺：同一份标题、简介、话题，放进各平台的格子里量一量，看哪家装不下、从哪里断。只用标准库，不联网。"""
import argparse
import copy
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

# 上限表。来源和查证日期见 references/limits.md；sure=True 表示在官方文档里查到过。
# 每个栏目：取自哪份输入（title / body / digest）、上限、下限、折叠线、是否拼上话题。
PLATFORMS = {
    "抖音": {
        "别名": ["douyin"],
        "栏目": [
            {"名": "作品标题", "取": "title", "上限": 30, "sure": False},
            {"名": "作品描述", "取": "body", "上限": 1000, "sure": True, "折叠": 55, "带话题": True},
        ],
    },
    "小红书": {
        "别名": ["xhs", "红书", "xiaohongshu"],
        "栏目": [
            {"名": "标题", "取": "title", "上限": 20, "sure": False},
            {"名": "正文", "取": "body", "上限": 1000, "sure": False, "带话题": True},
        ],
    },
    "视频号": {
        "别名": ["微信视频号", "channels"],
        "栏目": [
            {"名": "短标题", "取": "title", "上限": 16, "下限": 6, "sure": False, "挑字符": True},
            {"名": "描述", "取": "body", "上限": 1000, "sure": False, "带话题": True},
        ],
    },
    "B站": {
        "别名": ["b站", "哔哩哔哩", "bilibili", "B 站"],
        "栏目": [
            {"名": "标题", "取": "title", "上限": 80, "sure": True},
            {"名": "简介", "取": "body", "上限": 250, "sure": False},
        ],
        "标签": {"最多": 10, "总长": 200, "sure": False},
    },
    "公众号": {
        "别名": ["微信公众号", "订阅号", "gzh"],
        "栏目": [
            {"名": "标题", "取": "title", "上限": 64, "sure": False, "提醒线": 32},
            {"名": "摘要", "取": "body", "上限": 120, "sure": True},
        ],
        "不带话题": True,
    },
}
FIELD_WORDS = {"标题": "title", "简介": "body", "正文": "body", "描述": "body", "文案": "body", "摘要": "body",
               "话题": "tags", "标签": "tags", "关键词": "keep", "必须保留": "keep"}
ZWJ, VS16, KEYCAP = "\u200d", "\ufe0f", "\u20e3"
# 视频号短标题据说只收这些：中文、字母、数字、空格和少数几个符号
SHORT_TITLE_OK = set("《》“”：+？%℃ ")


def tidy(text):
    """统一写法：合成字符合并、换行统一、去掉两头空白。"""
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    return text.strip()


def is_emoji(ch):
    o = ord(ch)
    return (0x1F000 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF or 0x2B00 <= o <= 0x2BFF
            or 0x1F1E6 <= o <= 0x1F1FF or o in (0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139, 0x3030, 0x303D, 0x3297, 0x3299)
            or 0x2190 <= o <= 0x21FF or 0x2300 <= o <= 0x23FF or 0x25A0 <= o <= 0x25FF or 0x2900 <= o <= 0x297F)


def pieces(text):
    """切成人眼看到的一个个“字”：带声调的字母、带肤色的手势、一家三口的表情，都各算一块。"""
    out, i, n = [], 0, len(text)
    while i < n:
        j = i + 1
        if 0x1F1E6 <= ord(text[i]) <= 0x1F1FF and j < n and 0x1F1E6 <= ord(text[j]) <= 0x1F1FF:
            j += 1  # 国旗是两个字母拼的
        while j < n:
            c = text[j]
            o = ord(c)
            if unicodedata.combining(c) or unicodedata.category(c) in ("Mn", "Me") or c in (VS16, KEYCAP) \
                    or 0x1F3FB <= o <= 0x1F3FF or 0xE0020 <= o <= 0xE007F:
                j += 1
            elif c == ZWJ and j + 1 < n:
                j += 2
            else:
                break
        out.append(text[i:j])
        i = j
    return out


def loose(piece):
    """最松的数法：英文字母、数字、半角符号和空格、换行，两个才算一个字。"""
    return 0.5 if len(piece) == 1 and (piece == "\n" or (ord(piece) < 128 and piece.isprintable())) else 1


def strict(piece):
    """最严的数法：很多输入框把一个表情数成 2 个甚至更多。"""
    return len(piece.encode("utf-16-le")) // 2


def measure(text):
    ps = pieces(text)
    return {"看着": len(ps), "最松": math.ceil(sum(loose(p) for p in ps)), "最严": sum(strict(p) for p in ps)}


def cut_at(text, limit):
    """按最严的数法，装满上限时断在第几块。返回（留下的，装不下的）。"""
    used, kept = 0, []
    ps = pieces(text)
    for k, p in enumerate(ps):
        if used + strict(p) > limit:
            return "".join(kept), "".join(ps[k:])
        used += strict(p)
        kept.append(p)
    return text, ""


def split_tags(raw):
    """话题怎么写都行：#AI #自媒体、AI,自媒体、AI 自媒体。"""
    tags = []
    for t in re.split(r"[\s,，、#＃]+", raw or ""):
        if t and t not in tags:
            tags.append(t)
    return tags


def parse_draft(text, table=None):
    """读文案文件。开头没有小标题的是通用稿；「## 小红书」这样的小标题下面是给那一家单独改的稿。"""
    table = table or PLATFORMS
    drafts, name, key = {"通用": {}}, "通用", None
    for line in text.replace("\r\n", "\n").split("\n"):
        head = re.match(r"^#{1,3}\s+(.+?)\s*$", line)
        known = head and (canon(head.group(1), table) or (head.group(1).strip() in ("通用", "通用稿") and "通用"))
        if known:  # 不认识的小标题当成正文，免得简介里的“## 步骤”被吃掉
            name, key = known, None
            drafts.setdefault(name, {})
            continue
        m = re.match(r"^\s*(?:\*\*)?([\u4e00-\u9fff]{2,4})(?:\*\*)?\s*[：:]\s?(.*)$", line)
        if m and m.group(1) in FIELD_WORDS:
            key = FIELD_WORDS[m.group(1)]
            drafts[name][key] = m.group(2)
        elif key:
            drafts[name][key] += "\n" + line
    return {n: {k: v.strip() for k, v in d.items()} for n, d in drafts.items()}


def canon(name, table=None):
    """把用户写的平台名认成表里的名字，认不出返回 None。"""
    n = name.strip().lower().replace(" ", "")
    for std, cfg in (table or PLATFORMS).items():
        if n == std.lower() or n in [a.lower().replace(" ", "") for a in cfg["别名"]]:
            return std
    return None


def build_table(pairs=None):
    """拿一份上限表的副本，再按用户说的改：小红书.标题=18 改上限；快手.标题=30 加一个表里没有的平台。"""
    table = copy.deepcopy(PLATFORMS)
    for pair in pairs or []:
        m = re.match(r"^\s*([^.=．]+)[.．]([^.=]+)=\s*(\d+)\s*$", pair)
        if not m:
            raise ValueError(f"看不懂“{pair}”，要写成：平台.栏目=数字，比如 小红书.标题=18")
        raw, field, num = m.group(1).strip(), m.group(2).strip(), int(m.group(3))
        std = canon(raw, table) or raw
        cfg = table.setdefault(std, {"别名": [], "栏目": []})
        hit = [f for f in cfg["栏目"] if f["名"] == field]
        if not hit:
            hit = [f for f in cfg["栏目"] if FIELD_WORDS.get(field) == f["取"] and f["取"] in ("title", "body")]
        if hit:
            hit[0].update({"上限": num, "自定": True})
        elif field in FIELD_WORDS and FIELD_WORDS[field] in ("title", "body"):
            cfg["栏目"].append({"名": field, "取": FIELD_WORDS[field], "上限": num, "sure": False, "自定": True,
                              "带话题": FIELD_WORDS[field] == "body"})
        elif cfg["栏目"]:
            raise ValueError(f"“{std}”没有“{field}”这一栏。能改的栏目：" + "、".join(f["名"] for f in cfg["栏目"]))
        else:
            raise ValueError(f"新加的平台只能设“标题”或“简介”，不认识“{field}”")
    return table


def has(text, word):
    """找关键词不分大小写、不管空格：AI 和 ai、4291万 和 4291 万，都算同一个。"""
    squeeze = lambda t: re.sub(r"\s+", "", t).lower()
    return squeeze(word) in squeeze(text)


def split_keep(raw):
    """关键词用逗号、顿号或换行隔开；一个都没有，才按空格分。这样“4291 万”不会被拆成两个。"""
    raw = (raw or "").strip()
    parts = re.split(r"[,，、;；\n]+", raw) if re.search(r"[,，、;；\n]", raw) else raw.split()
    out = []
    for k in (p.strip() for p in parts):
        if k and k not in out:
            out.append(k)
    return out


def with_tags(body, tags):
    """话题接在正文后面，中间空一行；正文里已经写过的不重复加。"""
    extra = [t for t in tags if not re.search(rf"[#＃]{re.escape(t)}(?![\w\u4e00-\u9fff])", body)]
    line = " ".join("#" + t for t in extra)
    return (body + "\n\n" + line).strip() if line else body


def check_field(field, text, keep):
    r = {"栏目": field["名"], "上限": field["上限"], "查到官方": bool(field.get("sure")), "自定": bool(field.get("自定")), "原文": text}
    if not text:
        return {**r, "结论": "没填"}
    m = measure(text)
    limit = field["上限"]
    r.update(m)
    if m["最松"] > limit:
        kept, lost = cut_at(text, limit)
        r.update({"结论": "超了", "至少超": m["最松"] - limit, "稳妥要删": m["最严"] - limit})
    elif m["最严"] > limit:
        kept, lost = cut_at(text, limit)
        r.update({"结论": "卡在边上", "稳妥要删": m["最严"] - limit})
    else:
        kept, lost = text, ""
        r.update({"结论": "装得下", "还剩": limit - m["最严"]})
    if lost:
        tail = pieces(kept)[-8:]
        head = pieces(lost)
        r["断在"] = {"前面留到": "".join(tail), "从这里没了": "".join(head[:14]) + ("……" if len(head) > 14 else "")}
        gone = [t for t in re.findall(r"[#＃]([\w\u4e00-\u9fff]+)", text)
                if not re.search(rf"[#＃]{re.escape(t)}(?![\w\u4e00-\u9fff])", kept)]
        if gone:
            r["被截掉的话题"] = gone
        if keep:
            cut_words = [k for k in keep if has(text, k) and not has(kept, k)]
            if cut_words:
                r["被截掉的关键词"] = cut_words
    if field.get("下限") and m["看着"] < field["下限"]:
        r.update({"结论": "太短", "至少要": field["下限"]})
    notes = []
    if field.get("折叠") and m["最严"] > field["折叠"] and r["结论"] in ("装得下", "卡在边上"):
        notes.append(f"常见说法：大约 {field['折叠']} 个字以后的内容，刷到时要点“展开”才看得见。要紧的话放前面")
    if field.get("提醒线") and m["最严"] > field["提醒线"]:
        notes.append(f"超过了 {field['提醒线']} 个字：官方接口文档写的上限是 {field['提醒线']}，用排版工具或接口推送时可能发不出去")
    if field.get("挑字符"):
        bad = [p for p in pieces(text) if not (p in SHORT_TITLE_OK or (len(p) == 1 and (p.isalnum() or "\u4e00" <= p <= "\u9fff")))]
        if bad:
            notes.append("这一栏据说只收中文、字母、数字和空格，这几个可能被拒：" + " ".join(dict.fromkeys(bad)))
    if keep and field["取"] == "title":
        missing = [k for k in keep if not has(text, k)]
        if missing:
            r["标题里没有的关键词"] = missing
    if notes:
        r["提醒"] = notes
    return r


def check_tags(rule, tags):
    total = len(",".join(tags))
    r = {"栏目": "标签", "个数": len(tags), "最多": rule["最多"], "总长": total, "总长上限": rule["总长"], "查到官方": bool(rule.get("sure"))}
    over = []
    if len(tags) > rule["最多"]:
        over.append(f"多了 {len(tags) - rule['最多']} 个，排在后面的会加不上：" + "、".join(tags[rule["最多"]:]))
    if total > rule["总长"]:
        over.append(f"连同逗号一共 {total} 个字，超过 {rule['总长']}")
    r["结论"] = "超了" if over else ("没填" if not tags else "装得下")
    if over:
        r["提醒"] = over
    return r


def check(drafts, wanted, keep=None, table=None):
    """drafts：parse_draft 的结果；wanted：平台名列表。返回每个平台每一栏的结果。"""
    table = table or PLATFORMS
    base = drafts.get("通用", {})
    keep = split_keep(base.get("keep", "") if keep is None else keep)
    out, unknown = [], []
    for raw in wanted:
        std = canon(raw, table)
        if not std:
            unknown.append(raw.strip())
            continue
        cfg, own = table[std], drafts.get(std, {})
        src = {**base, **{k: v for k, v in own.items() if v}}
        tags = split_tags(src.get("tags", ""))
        fields = []
        for f in cfg["栏目"]:
            text = tidy(src.get(f["取"], ""))
            if f.get("带话题") and tags:
                text = with_tags(text, tags)
            fields.append(check_field(f, text, keep))
        if cfg.get("标签"):
            fields.append(check_tags(cfg["标签"], tags))
        item = {"平台": std, "用的是": "单独改的稿" if any(own.values()) else "通用稿", "栏目": fields}
        if cfg.get("不带话题") and tags:
            item["说明"] = "这里不用 #话题，没有算进去"
        if keep:
            whole = "\n".join(f.get("原文", "") for f in fields)
            item["关键词"] = {"还在": [k for k in keep if has(whole, k)], "丢了": [k for k in keep if not has(whole, k)]}
        item["结论"] = ("要改" if any(f["结论"] in ("超了", "太短") for f in fields)
                      else "卡在边上" if any(f["结论"] == "卡在边上" for f in fields)
                      else "要改" if keep and item["关键词"]["丢了"] else "能发")
        out.append(item)
    return {"平台": out, "不认识的平台": unknown, "关键词": keep}


def say_field(f):
    name = f"{f['栏目']}（上限 {f.get('上限', f.get('最多'))}{'，你自己定的' if f.get('自定') else '' if f.get('查到官方') else '，没查到官方说法'}）"
    if f["栏目"] == "标签":
        line = f"- 标签（最多 {f['最多']} 个{'' if f.get('查到官方') else '，没查到官方说法'}）：{f['个数']} 个，{f['结论']}"
    elif f["结论"] == "没填":
        return f"- {name}：没填"
    else:
        count = f"{f['看着']} 个字"
        both = f"（字母、数字、表情各家数法不同：最松数成 {f['最松']}，最严数成 {f['最严']}）"
        tail = {"超了": (f"超了 {f.get('至少超')} 个" if f.get("至少超") == f.get("稳妥要删")
                       else f"超了，至少超 {f.get('至少超')} 个，稳妥要删 {f.get('稳妥要删')} 个{both}"),
                "卡在边上": f"卡在边上，稳妥再删 {f.get('稳妥要删')} 个{both}",
                "装得下": f"装得下，还剩 {f.get('还剩')} 个",
                "太短": f"太短，至少要 {f.get('至少要')} 个字"}[f["结论"]]
        line = f"- {name}：{count}，{tail}"
    for k, label in (("被截掉的话题", "话题会被截掉"), ("被截掉的关键词", "关键词会被截掉"), ("标题里没有的关键词", "标题里没有这些关键词")):
        if f.get(k):
            line += f"\n  - {label}：" + "、".join(f[k])
    if f.get("断在"):
        line += f"\n  - 断在这里：……{f['断在']['前面留到']}✂{f['断在']['从这里没了']}"
    for n in f.get("提醒", []):
        line += f"\n  - {n}"
    return line


def render(result):
    lines = []
    for p in result["平台"]:
        lines.append(f"## {p['平台']}：{p['结论']}（量的是{p['用的是']}）")
        lines += [say_field(f) for f in p["栏目"]]
        if p.get("说明"):
            lines.append(f"- {p['说明']}")
        if p.get("关键词", {}).get("丢了"):
            lines.append("- 整份文案里找不到这些关键词：" + "、".join(p["关键词"]["丢了"]))
        lines.append("")
    if result["不认识的平台"]:
        lines.append("这几家不在表里，没有量：" + "、".join(result["不认识的平台"])
                     + "。知道上限的话可以加：--set 平台名.标题=数字 --set 平台名.简介=数字")
    lines.append("数法：一个汉字、一个标点、一个表情、一个字母、一次换行，都算 1 个字。上限以平台输入框为准。")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="量一量标题、简介、话题在各平台超不超字数")
    ap.add_argument("file", nargs="?", help="文案文件。里面写 标题：… 简介：… 话题：… 关键词：…；给某一家单独改的稿放在“## 平台名”下面")
    ap.add_argument("--title", help="标题")
    ap.add_argument("--desc", help="简介或正文")
    ap.add_argument("--tags", help="话题，空格或逗号隔开")
    ap.add_argument("--keep", help="必须保住的关键词，空格或逗号隔开")
    ap.add_argument("--platforms", "-p", default="", help="发哪几家，逗号隔开。不写就全量一遍")
    ap.add_argument("--set", action="append", metavar="平台.栏目=数字", help="自己定上限，可以写多次")
    ap.add_argument("--list", action="store_true", help="只看上限表")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    a = ap.parse_args(argv)
    try:
        table = build_table(a.set)
        if a.list:
            for name, cfg in table.items():
                print(name + "：" + "；".join(f"{f['名']} {f['上限']}" + (f"（至少 {f['下限']}）" if f.get("下限") else "") for f in cfg["栏目"])
                      + (f"；标签最多 {cfg['标签']['最多']} 个" if cfg.get("标签") else ""))
            return 0
        drafts = parse_draft(Path(a.file).read_text(encoding="utf-8-sig"), table) if a.file else {"通用": {}}
        for key, val in (("title", a.title), ("body", a.desc), ("tags", a.tags), ("keep", a.keep)):
            if val is not None:
                drafts["通用"][key] = val.replace("\\n", "\n")
        if not any(v for d in drafts.values() for k, v in d.items() if k in ("title", "body")):
            raise ValueError("没有读到标题或简介。文件里要有“标题：……”“简介：……”这样的行，或者用 --title、--desc 直接给")
        wanted = [x for x in re.split(r"[,，、\s]+", a.platforms) if x] or list(table)
        result = check(drafts, wanted, table=table)
    except (ValueError, OSError) as e:
        print(f"没法量：{e}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2) if a.json else render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
