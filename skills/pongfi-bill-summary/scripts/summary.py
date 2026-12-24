#!/usr/bin/env python3
"""一份微信或支付宝账单 → 按类别汇总支出。只读文件、打印结果，不联网、不写文件。

用法：summary.py 账单.xlsx [--include "张房东=住房"] [--top 5] [--start 2026-11-01 --end 2026-11-30]
"""
import argparse
import sys
from collections import defaultdict
from datetime import datetime, timedelta

sys.dont_write_bytecode = True
from billread import BillError, apply_refunds, mask, read_platform_bill, yuan  # noqa: E402
from categories import categorize  # noqa: E402


def short(text, n=18):
    text = mask(text).replace("\n", " ").replace("|", "／")
    return text if len(text) <= n else text[:n] + "…"


def summarize(records, includes=(), top=5, start=None, end=None):
    records = apply_refunds(records)
    used_includes = set()
    for r in records:
        if r["类型"] == "往来" and r["流向"] < 0:
            for key, cat in includes:
                if key in r["对方"]:
                    r["类型"], r["指定分类"] = "消费", cat
                    used_includes.add(key)
    inside = [r for r in records if (not start or r["时间"] >= start) and (not end or r["时间"] < end + timedelta(days=1))]
    spends = [r for r in inside if r["类型"] == "消费" and r["实付"] > 0]
    cats, counts = defaultdict(int), defaultdict(int)
    for r in spends:
        r["类别"] = r.get("指定分类") or categorize(r)
        cats[r["类别"]] += r["实付"]
        counts[r["类别"]] += 1
    gross = sum(cats.values())
    orphan = [r for r in inside if r["类型"] == "退款" and r["孤立退款"]]
    offset = sum(r["金额"] for r in orphan)
    refunded = sum(r["金额"] - r["实付"] for r in inside if r["类型"] == "消费")

    def group(kind, sign):
        rows = [r for r in inside if r["类型"] == kind and r["流向"] == sign]
        peers = defaultdict(int)
        for r in rows:
            peers[r["对方"] or "（没写对方）"] += r["实付"]
        return {"笔数": len(rows), "金额": sum(r["实付"] for r in rows),
                "对方": sorted(peers.items(), key=lambda x: -x[1])[:5]}

    return {
        "起": min((r["时间"] for r in inside), default=None),
        "止": max((r["时间"] for r in inside), default=None),
        "记录数": len(inside),
        "支出": gross - offset,
        "扣前支出": gross,
        "消费笔数": len(spends),
        "类别": [(k, v, counts[k]) for k, v in sorted(cats.items(), key=lambda x: -x[1])],
        "大额": sorted(spends, key=lambda r: -r["实付"])[:max(top, 0)],
        "已在原单扣掉的退款": refunded,
        "往期退款": offset,
        "往期退款笔数": len(orphan),
        "收入": group("收入", 1),
        "转出": group("往来", -1),
        "转入": group("往来", 1),
        "内部": {"笔数": sum(1 for r in inside if r["类型"] == "内部")},
        "关闭": sum(1 for r in inside if r["类型"] == "关闭"),
        "未分类": [r for r in spends if r["类别"] == "未分类"],
        "没用上": [k for k, _ in includes if k not in used_includes],
    }


def render(source, s, bad=0):
    if not s["记录数"]:
        return "这段时间里没有记录。"
    out = [f"{source}账单，{s['起']:%Y-%m-%d} 到 {s['止']:%Y-%m-%d}，共 {s['记录数']} 条记录",
           f"消费支出合计：{yuan(s['支出'])} 元（{s['消费笔数']} 笔）", "", "按类别："]
    if not s["类别"]:
        out.append("- 这段时间没有消费支出")
    for name, value, n in s["类别"]:
        share = f"{value * 100 / s['扣前支出']:.0f}%" if s["扣前支出"] else "0%"
        out.append(f"- {name}：{yuan(value)} 元，{n} 笔，占 {share}")
    if s["往期退款"]:
        out.append(f"- （减）原订单不在这份账单里的退款：{yuan(s['往期退款'])} 元，{s['往期退款笔数']} 笔")
    if s["大额"]:
        out += ["", "最大的几笔："]
        for r in s["大额"]:
            out.append(f"- {r['时间']:%m-%d} {yuan(r['实付'])} 元｜{short(r['对方'])}｜{short(r['商品'])}｜{r['类别']}")
    out += ["", "没有算进上面支出的："]
    for label, key in (("转账红包转出", "转出"), ("转账红包收到", "转入"), ("收入", "收入")):
        g = s[key]
        if g["笔数"]:
            who = "、".join(f"{short(p, 10)} {yuan(v)}" for p, v in g["对方"])
            out.append(f"- {label}：{yuan(g['金额'])} 元，{g['笔数']} 笔（{who}）")
    if s["内部"]["笔数"]:
        out.append(f"- 不计收支或自己账户之间倒手（提现、充值、理财、还款等）：{s['内部']['笔数']} 笔")
    if s["已在原单扣掉的退款"]:
        out.append(f"- 退款已从原订单里扣掉：{yuan(s['已在原单扣掉的退款'])} 元")
    if s["关闭"]:
        out.append(f"- 关闭或没付成功的订单：{s['关闭']} 笔")
    if s["未分类"]:
        names = defaultdict(int)
        for r in s["未分类"]:
            names[r["对方"] or "（没写对方）"] += r["实付"]
        listed = "、".join(f"{short(p, 12)} {yuan(v)}" for p, v in sorted(names.items(), key=lambda x: -x[1])[:8])
        out += ["", f"认不出类别的商户（金额大的在前）：{listed}"]
    for key in s["没用上"]:
        out.append(f"注意：没找到对方名字里带「{key}」的转出记录。")
    if bad:
        out.append(f"注意：有 {bad} 行读不出时间或金额，没有算进去。")
    return "\n".join(out)


def parse_include(text):
    key, sep, cat = text.replace("＝", "=").partition("=")
    if not sep or not key.strip() or not cat.strip():
        raise argparse.ArgumentTypeError("写法是 对方名=类别，例如 张房东=住房")
    return key.strip(), cat.strip()


def parse_day(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        raise argparse.ArgumentTypeError("日期写成 2026-11-01 这样")


def main(argv=None):
    ap = argparse.ArgumentParser(description="微信 / 支付宝账单按类别汇总")
    ap.add_argument("bill", nargs="+", help="账单文件（csv 或 xlsx），一次一份")
    ap.add_argument("--include", action="append", default=[], type=parse_include, help="把转给某人的钱算进消费")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--start", type=parse_day)
    ap.add_argument("--end", type=parse_day)
    args = ap.parse_args(argv)
    if len(args.bill) > 1:
        print("一次只汇总一份账单。多份账单要合并去重，这个技能不做。", file=sys.stderr)
        return 2
    try:
        source, records, bad = read_platform_bill(args.bill[0])
    except BillError as e:
        print(e, file=sys.stderr)
        return 2
    except OSError:
        print("文件打不开，请确认路径和读取权限", file=sys.stderr)
        return 2
    print(render(source, summarize(records, args.include, args.top, args.start, args.end), bad))
    return 0


if __name__ == "__main__":
    sys.exit(main())
