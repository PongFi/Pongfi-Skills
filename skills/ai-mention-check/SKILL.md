---
name: ai-mention-check
license: PolyForm-Noncommercial-1.0.0
display_name: AI 推荐自查
display_name_en: AI Mention Check
description: 帮小老板和做品牌的人查一查：客户去问豆包、千问、DeepSeek、元宝、ChatGPT 这类 AI 的时候，AI 有没有提到自己的店或牌子、排在第几、同行被提到几次、AI 参考了哪些来源。先帮用户写一份提问清单和记录表，用户把 AI 的回答原文贴回来后统计，再给一页“现在在哪、差在哪、先做什么”的报告。当用户说“AI 会不会推荐我的店”“为什么 AI 只推荐那几个牌子”“帮我查查我的品牌在 AI 里的情况”“帮我做个 GEO 自查”“我把豆包的回答贴给你，帮我数数提到了谁”时使用。不替用户去问 AI，不联网，不代发内容，也不保证被推荐。
description_zh: 想知道客户问 AI 时会不会提到你的店？我帮你写好提问清单，你去问豆包、千问、DeepSeek 这几家，把回答原文贴回来，我数出你被提到几次、排第几、同行几次、AI 参考了谁，再告诉你先做哪三件事。不联网，不用账号和 API Key，免费。AI 每次回答都可能不一样，我给的只是这几次的结果。
description_en: Wondering whether AI assistants mention your shop or brand? I write the question list, you ask the assistants and paste their answers back, and I count how often you and your competitors appear, where you rank, and which sources were cited, then suggest three things to do first. Works offline, no account or API key, free. AI answers vary, so the result only reflects the answers you pasted.
examples_zh:
- "我在成都开了家奶茶店，帮我查查客户问 AI 的时候会不会推荐我"
- "这是豆包和 DeepSeek 的回答，帮我数一下提到了我几次、同行几次"
- "AI 推荐的总是那几个大牌子，我这种小店该先做什么"
examples_en:
- "I run a small tea shop in Chengdu. Do AI assistants recommend me when customers ask?"
- "Here are the answers from two AI assistants. How many times was I mentioned, and my competitors?"
- "AI keeps recommending the same big brands. What should a small shop do first?"
version: 1.0.1
author: "Pongfi"
---

# AI 推荐自查

客户越来越多直接问 AI“哪家好”。AI 只会提几个名字，提不提你，问一问就知道。这个技能帮用户**把这件事问清楚、数清楚**，然后告诉他先做什么。

你的任务是交给用户一页看得懂的结论。你不去问 AI，回答由用户自己去问、贴回来。

## 三句话先说在前面

第一次回复时，用自己的话把这三点带到，不用单独列出来吓人：

- AI 每次回答都可能不一样，这次查到的只是这几次的结果。
- 没有谁能决定 AI 怎么回答，所以这里不保证“做完就被推荐”。
- 只做真实的事：把真实情况讲清楚、写一致。不教往网上塞假内容，也不教批量灌水。

## 第一步：问清四样，写提问清单

| 要什么 | 例子 |
|---|---|
| 店名或牌子，以及别人会怎么叫它 | 阿梨手作茶，也叫阿梨茶、Ali Tea |
| 卖什么、在哪 | 奶茶，成都玉林；只在线上卖就说线上 |
| 客户一般是谁、怎么问 | 附近上班的人，问“玉林有什么不太甜的奶茶” |
| 知道的两三家同行 | 不知道可以先空着，查完自然就知道了 |

用户一句话里已经说了的，不要再问一遍。缺了的一次问完。

然后照 @references/questions.md 写提问清单。完整查一遍是 15–25 个问题；用户嫌多，就先挑 6 个问题、问两家 AI 试试水，并说明这样只能看个大概。

清单存成文件，一行一个问题，前面标上 `[泛问]` `[带条件]` `[问品牌]`，再生成记录表：

```bash
python3 <本技能所在文件夹>/scripts/sheet.py 问题.txt --ai 豆包,千问,DeepSeek,元宝,ChatGPT > 记录.md
```

把提问清单和记录表都交给用户，并告诉他怎么问（写在 @references/questions.md 最后一节“怎么问才算数”）。用户只在聊天里用、不方便开文件，就把清单直接发给他，让他按“问题 + 哪家 AI + 回答原文”一段段贴回来。

## 第二步：把回答数清楚

用户贴回回答后，把它们**原样**放进记录表：一个字不改，不替他概括，来源和链接一起留着。格式见 @templates/record.md。再把牌子写成品牌文件，然后运行：

```bash
python3 <本技能所在文件夹>/scripts/tally.py 记录.md 品牌.txt
```

- 用户没说回答来自哪家 AI、对应哪个问题，先问清楚再统计，不要猜。
- “清单里还出现了这些名字”是脚本认不出来的名字。看一眼，是同行就加进品牌文件，再跑一次，同行的数才准。
- 直接问牌子的问题不算进“有没有被提到”，因为问题里本来就有名字。这类回答要看的是**说得对不对**，见下一步。
- 提示“回答不到 6 个”时照样给结论，但第一句就说明样本小。
- 脚本跑不了，就一条条人工数，并说明是人工数的。

## 第三步：核对 AI 说的对不对

把“AI 是怎么说你的”那几句原话摆给用户，请他核对：品类、地址、价格、营业时间、是不是连锁。**你不知道真实情况，不要替他判断对错**，只指出两家 AI 说法互相矛盾的地方。

## 第四步：给一页报告

照 @references/reading.md 看数、挑出最该先做的三件事，再按 @templates/report.md 写。

- 第一句就是结论：多少个回答里提到了他几次。
- 每个数都要来自统计结果或回答原文，不估、不补。
- “先做什么”最多三件，每件都要具体到他这家店：写什么、放在哪。说不出具体做法的建议不要写。
- 不讲统计过程，不提脚本。
- 用户问“多久能见效”“能不能保证”，照实说：保证不了，过两三周用同一份清单再问一遍，自己对比。

用户过一段时间拿新一轮回答回来，用同一份提问清单和品牌文件再统计一次，把两次的数并排给他，只说变了什么。
