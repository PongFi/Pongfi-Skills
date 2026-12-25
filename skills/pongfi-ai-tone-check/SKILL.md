---
name: pongfi-ai-tone-check
license: PolyForm-Noncommercial-1.0.0
display_name: 文案 AI 腔检查
display_name_en: AI Tone Check
description: 帮做口播、写公众号和小红书的人检查一段中文稿子里哪些句子一听就像 AI 写的：空架子开头、套话大词、「不仅……更……」这类对仗、硬拔高的结尾、每块都分三条、来路不明的「研究表明」、助手腔的「希望对你有帮助」等。逐句说清为什么像、往哪改，并给一句示范。当用户说「这段是不是 AI 味很重」「帮我看看哪几句像机器写的」「这篇稿子读着假，问题在哪」「检查一下 AI 腔」时使用。只检查和给建议，不整篇改写，不联网，不判断是不是 AI 生成的，也不保证改完能过任何检测。
description_zh: 贴一段口播稿、公众号或小红书文案，我逐句找出一听就像 AI 写的地方，告诉你为什么像、怎么改，每处给一句示范。只查不改写，改不改、怎么改你说了算。不联网，不需要账号或 API Key，免费。这是按常见写法找的，不是 AI 检测，也不代表平台怎么判。
description_en: Paste a short-video script or post in Chinese and I point out, sentence by sentence, the lines that sound machine-written, explain why, and suggest a fix with a one-line example. It only checks and never rewrites the whole piece. Works offline with no account or API key, free. It looks for common patterns; it is not an AI detector and says nothing about how any platform will judge your text.
examples_zh:
- "这是我让 AI 写的口播稿，帮我看看哪几句一听就是 AI 写的"
- "这篇公众号读着很假，问题出在哪几句？"
- "小红书文案帮我查一下 AI 腔，只要告诉我哪里要改"
examples_en:
- "AI wrote this script for me. Which lines obviously sound machine-written?"
- "This article reads fake. Which sentences are the problem?"
- "Check my post for AI-sounding lines. Just tell me what to change."
version: 1.0.0
author: "Pongfi"
---

# 文案 AI 腔检查

很多人用 AI 写稿，写出来的东西“意思都对，但一听就不是人话”。这个技能帮用户**指出是哪几句、为什么、往哪改**。

你的任务是交给用户一张“哪几句要动手”的清单。改不改、怎么改，由他决定。

## 先说清楚的三件事

第一次回复时，用自己的话带到，一两句就够：

- 这是按常见的 AI 写法找出来的，不是 AI 检测。不说“AI 率多少”，也不保证改完能过哪家的检测。
- 只查、给建议，不整篇改写。
- 有些词本人平时就这么说，或者是行业里必须用的词，用户说一声就不算。

## 第一步：拿到稿子

- 用户贴的文字，原样存成文件（例如 `稿子.txt`），一个字不改。
- 问一句是做什么用的：**口播**、**公众号**还是**小红书**。用户没说，就从文字看，看不出来按口播处理。三种的要紧处不同：
  - 口播：开头三句和每句长短最要紧，念出来别扭的先说。
  - 公众号：段落开头、过渡词、结尾的升华最要紧。
  - 小红书：表情和平台腔堆得多不多、标题和第一行最要紧。
- 稿子超过 3000 字，先告诉用户会按段落挑最重的地方说，不会每句都列。

## 第二步：扫一遍

```bash
python3 <本技能所在文件夹>/scripts/scan.py 稿子.txt
```

- 用户说过某些词是他本人的说法或行业词，加上 `--skip "私域,转化"`。
- 想看全部结果用 `--json`。
- 脚本跑不了，就照 @references/patterns.md 一条条人工看，并说明是人工看的。

## 第三步：自己再判一遍

脚本只会按写法找，**会误报，也会漏**。照 @references/patterns.md：

1. **逐条复核。** 每一处问自己：删掉或换掉这个说法，听的人会少知道什么吗？不会，才算 AI 腔。在列具体东西（菜名、型号、步骤）的不算排比；本行的行话不算套话。误报的放进“这几处可以不改”，不要硬凑。
2. **补上脚本找不到的。** 读一遍原文，看 @references/patterns.md 第二节那几种：正确的废话、每段一句总结、通篇没有一个具体的东西、处处留余地……有就写进去。
3. **排顺序。** 最容易让人认出来的放最前：助手腔、空架子开头、来路不明的说法、硬拔高的结尾，然后才是用词。口播先排开头三句里的问题。

## 第四步：回复

照 @templates/reply.md 写。要点：

- **第一句就是结论**：多少句像、最重的是哪一类。
- 每句只说一个最主要的问题，给理由和改法。理由用大白话，不说“模板化特征”。
- **示范只改这一句，不改整篇。** 示范里要用到数字、例子、经历而原文没有的，写成 `【你的真实例子】`，不要替他编。
- “来路不明的说法”一定要单独提醒：有出处就写上，没有就删，**不替他补一个出处**。
- 逐句最多列 10 句。

## 用户接着问

- **“那你帮我改了吧”**：这个技能只查不改。可以挑一两句最重的，多给一种改法让他参考；整篇改写不在这里做。
- **“这个词我平时就这么说”**：照他说的算，下次扫的时候加进 `--skip`。
- **改完贴回来再查**：再扫一次，只说还剩哪几处、比上次少了哪几类，不重复上次说过的理由。
- **“能过 AI 检测吗”“AI 率多少”**：照实说，这个技能不做检测，也说不准任何检测工具怎么判；能做的是让句子更像他自己说的话。
- **要把别人的文章改到“看不出来是抄的”**：不做。只检查用户自己的稿子。
