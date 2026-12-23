#!/usr/bin/env python3
"""AI 推荐自查：把提问清单变成一张空的记录表，每个问题、每家 AI 留一格，照着贴回答。只用标准库，不联网。"""
import argparse
import re
import sys
from pathlib import Path

DEFAULT_AI = "豆包,千问,DeepSeek,元宝,ChatGPT"
SLOT = "（把{ai}的回答原文贴在这里，整段贴，不要删改）"
HEAD = """这是记录表。用法：
1. 每个问题都开一个新对话去问，不要接着上一个问题往下聊。
2. 把回答原文整段贴到对应的格子里，连它列的来源、链接一起贴。
3. 看得到“搜索了几个词、参考了几篇”的，写在 AI 名字后面，比如：>>> 豆包（参考 16 篇）
4. 没问的那一格不用管，留着就行。
日期：        城市：
"""


def read_questions(text):
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        line = re.sub(r"^(?:\d{1,2}\s*[.、．)）]|[-*•])\s*", "", line)
        tag = re.match(r"[\[【]\s*[^\]】]{1,8}\s*[\]】]\s*", line)
        body = (line[tag.end():] if tag else line).strip()
        if body:
            out.append((re.sub(r"[\[\]【】\s]", "", tag.group()) if tag else "", body))
    return out


def build(questions, ais):
    parts = [HEAD]
    for tag, q in questions:
        parts.append(f">>> 问题：{'[' + tag + '] ' if tag else ''}{q}")
        for ai in ais:
            parts.append(f">>> {ai}\n{SLOT.format(ai=ai)}\n")
    return "\n".join(parts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("questions", help="提问清单，一行一个问题，前面可以写 [泛问] [带条件] [问品牌]")
    p.add_argument("--ai", default=DEFAULT_AI, help=f"要问哪几家，逗号隔开。默认：{DEFAULT_AI}")
    a = p.parse_args()
    try:
        questions = read_questions(Path(a.questions).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as e:
        print(f"读不了提问清单：{e}", file=sys.stderr)
        return 2
    ais = [x.strip() for x in re.split(r"[,，、\s]+", a.ai) if x.strip()]
    if not questions or not ais:
        print("提问清单是空的，或者没写要问哪家 AI", file=sys.stderr)
        return 2
    print(build(questions, ais))
    kinds = {}
    for tag, _ in questions:
        kinds[tag or "没分类"] = kinds.get(tag or "没分类", 0) + 1
    note = f"{len(questions)} 个问题 × {len(ais)} 家 AI = {len(questions) * len(ais)} 格（" + "，".join(f"{k} {v}" for k, v in kinds.items()) + "）"
    if len(questions) < 6:
        note += "。问题少于 6 个，结果只能当个印象"
    print(note, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
