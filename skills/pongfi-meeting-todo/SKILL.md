---
name: pongfi-meeting-todo
license: PolyForm-Noncommercial-1.0.0
display_name: 会议记录转待办
display_name_en: Meeting To-Do Extractor
description: "从中文会议记录（手打笔记、语音转文字、聊天群记录）里提取待办清单：谁、做什么、哪天之前；没人认领、没有截止日期、说得含糊（尽快、下周看看）的单独列出来提醒追问。当用户说「帮我从会议记录里理出待办」「这个会谁要干什么」「群里聊了半天，帮我列一下任务」「提取 action items」时使用。只提取待办，不写完整纪要，不处理录音文件，不联网，不替用户猜人名和日期。"
description_zh: 把会议记录或聊天记录贴给我，我列出谁、做什么、哪天之前，并把没人认领、没定日子、说得含糊的单独挑出来，给你可以直接发出去的追问话。只提取待办，不写完整纪要，也不能听录音（请先转成文字）。不联网，不需要账号或 API Key，没有任何收费。结果请你过一眼，口语记录可能有漏。
description_en: "Paste Chinese meeting notes, a transcript or a group chat and I list who does what by when, then single out items with no owner, no due date or a vague one, with a follow-up message you can send. It only extracts to-dos: no full minutes, no audio files. Works offline with no account or API key, free. Please check the result, as messy notes can cause misses."
examples_zh:
- "这是今天周会的记录，会是 12 月 23 日开的，帮我列一下待办"
- "群里聊了半天活动的事，帮我理一下谁要干什么、哪天之前"
- "这段语音转文字很乱，把里面要做的事挑出来，没人认领的单独标一下"
examples_en:
- "Here are today's meeting notes from December 23. List the to-dos."
- "Our group chat about the event is long. Who has to do what, and by when?"
- "This transcript is messy. Pull out the tasks and flag the ones nobody owns."
version: 1.0.0
author: "Pongfi"
---

# 会议记录转待办

开完会最容易出的事：都以为别人会做。这个技能只做一件事，**把会议记录变成一张「谁、做什么、哪天之前」的清单**，并把没落实的挑出来。

## 第一步：拿到记录

- 用户贴的文字原样存成文件（例如 `记录.txt`），一个字不改。
- **开会日期**：记录里写了，或用户说了，就用它。都没有、而记录里又有“下周三”“明天”“月底”这类说法时，问一句“这个会是哪天开的？”。用户不想说，就照原话列出来，不换算。**绝不能默认今天就是开会那天。** 只有“9月3日”没写年份、又需要知道是哪一年时，也照开会日期推。
- 录音、视频、图片读不了的，请用户先转成文字。

## 第二步：扫一遍

```bash
python3 <本技能所在文件夹>/scripts/todo.py 记录.txt --date 2026-12-23 --names "张三,李四"
```

- `--date` 只填开会日期，不知道就整个不加。
- `--names` 填参会人。记录开头有“参会：……”一行时可以不填。
- 脚本跑不了，就照 @references/review.md 人工通读提取，并说明是人工看的。

## 第三步：自己通读复核（必须做）

脚本只认常见说法，**会漏，会认错人，会把闲聊当任务**。照 @references/review.md 把记录从头到尾读一遍，对着脚本结果增、删、改：

- 漏掉的补上，不是任务的删掉，同一件事的合并。
- “我”“你”“他”能从上下文确定是谁才写名字，确定不了就写“没人认领”。
- 前面说的事后面改了人、改了日子或取消了，按最后一次说的算，并注明改过。
- 只写记录里有的。记录没说的负责人和日期，一律写【待确认】，不替任何人安排。

## 第四步：回复

照 @templates/reply.md 写。第一句先说结论：几件事、几件要追问。

## 用户接着问

- **“开会日期是 X”**：带上 `--date` 重新跑，更新日期。
- **“这件事是王五的”**：照用户说的改，清单里不用再标追问。
- **“帮我写成会议纪要 / 导出 Word / 加日历提醒”**：这个技能只提取待办，做不了导出；清单本身可以直接复制去用。
