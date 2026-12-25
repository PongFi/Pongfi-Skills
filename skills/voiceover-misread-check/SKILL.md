---
name: voiceover-misread-check
license: PolyForm-Noncommercial-1.0.0
display_name: 配音念错检查
display_name_en: Voiceover Misread Check
description: 把配音或口播录音的听写文字和原稿逐字对照，找出漏念、多念、念成别的字的地方，告诉用户哪几句要重录、怎么改稿能不再念错。当用户说“帮我对一下配音”“AI 配音有没有念错”“检查录音和稿子对不对得上”“字幕有没有错字”“这句 AI 老是念错怎么办”时使用。不生成配音，不剪辑，也不负责写稿。
description_zh: 给我原稿和听写出来的文字或字幕文件，我逐字对照，列出要重录的句子、出现的时间和改法。数字写法不同、的地得这类不算错，不会拿来烦你。不联网，不需要账号或 API Key，免费。它看的是文字，听不到声音，拿不准的会让你自己听一下。
description_en: Give me your script and a transcript or subtitle file of the recording. I compare them character by character and list the lines to re-record, when they occur and how to reword them. Works offline with no account or API key, free. It reads text and cannot hear audio, so unclear spots are marked for you to listen to.
examples_zh:
- "这是我的口播稿和 AI 配音的字幕文件，帮我看看哪几句念错了"
- "我自己录的，用手机转成了文字，帮我对一下有没有漏念"
- "AI 老把“重新”念成“重量”的重，稿子怎么改它才念得对"
examples_en:
- "Here is my script and the subtitle file of the AI voiceover. Which lines were misread?"
- "I recorded this myself and turned it into text on my phone. Did I skip anything?"
- "The AI voice keeps misreading this word. How should I reword the line?"
version: 1.0.0
author: "Pongfi"
---

# 配音念错检查

配音念错时，往往念得很自信，听三遍也未必听得出来。这个技能换个办法：**把声音变回文字，跟原稿一个字一个字对。**

你的任务是交给用户一张“哪几句要动手”的清单。不是写对比报告。

## 先凑齐两样东西

| 要什么 | 可以是 |
|---|---|
| 原稿 | 粘贴的文字、`.md`、`.txt` |
| 听写 | `.srt`、`.vtt` 字幕文件，或者粘贴的纯文字。有字幕文件最好，能告诉用户第几秒 |

- 用户只给了音频或视频：先看你手上有没有能听写的工具，有就用，并说明文字是听写来的。没有就请他用剪辑软件的“识别字幕”，或者手机输入法的语音转文字，把结果发来。**没拿到听写，就不说哪句念错了。**
- 用户只给了听写，没有原稿：没法判断对错，请他把稿子发来。
- 用户没有听写，只问某个字老念错怎么改：不用对稿，直接看 @references/fix-it.md 给改法。

## 对稿

把两份文字各存成文件，运行：

```bash
python3 <本技能所在文件夹>/scripts/compare.py 原稿.md 听写.srt
```

它会跳过“（画面：…）”、小标题、`【待补】` 这些不念的内容，也会把“168”和“一百六十八”当成一样，“的地得”“他她它”这类同音写法不算差别。最后给出一张差别表。

- “听到”那一列里的【少】，是说这里什么都没听到，不是听到了“少”字。
- “要紧”那一列只是提醒你先看，不是结论。比如“美甲”听写成“没假”，会因为有个“没”字被标成否定词，其实只是听写听错。
- 时间前面带“约”，说明那条字幕太长，时间是估的。告诉用户时也写“约”，再附上句子开头几个字，方便他找。
- 提示“吻合太低”时，先停下来，问用户是不是拿错了稿子，不要硬列清单。
- 脚本跑不了，就一句一句人工对，并说明是人工对的。

## 给每处差别定性

表里只是“不一样”，**不一样不等于念错**，听写自己也会错。逐条看 @references/judge.md，分成三堆：

1. **要处理**：意思变了、漏了要紧的话、数字或“不”字不对，要重录；同一句话念了两遍，剪掉多的那遍。
2. **去听一下**：可能是念错，也可能是听写听错，光看文字分不出来。
3. **不用管**：听写写成了同音字，意思和读音都没问题。

拿不准时放第 2 堆，不要替用户断定。

## 给改法

“要处理”的每一处都要给一个能直接用的做法，按 @references/fix-it.md 选。只改会念错的那几个字，其余照原稿，**不顺手润色**。改完自己念一遍，意思要和原稿一样。

## 怎么回复

照 @templates/reply.md 写。第一句就说结论：有几处要处理。然后是清单。

- 用户关心的是要动手的地方。“不用管”的只说有几处，最多举一个例子。
- 稿子里的数字都对上了，就用一句话说清是哪几个，用户最担心这个。
- 没有要处理的，就说“可以用”，加上要去听的地方。不要为了显得仔细凑问题。
- 不讲对照的过程，不说脚本、吻合率怎么算的。
- 说清楚你看的是文字，没有听过声音。一句就够。用户说自己已经听过、只让你查字幕，就不用写这句。
- 用户要的是查字幕错字时，声音没问题、字写错了，照 @templates/reply.md 最后的“只查字幕”写，不叫他重录。

用户重录后把新的听写发来，只核对改过的那几句和它们前后各一句，不从头再列一遍。
