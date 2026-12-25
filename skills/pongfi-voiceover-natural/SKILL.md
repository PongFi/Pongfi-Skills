---
name: pongfi-voiceover-natural
license: PolyForm-Noncommercial-1.0.0
display_name: AI 配音去机器感
display_name_en: Natural AI Voiceover
description: 把已经生成好的 AI 中文配音调得更像真人说话。重点词抬起来、虚词带过去、停顿有长有短、去掉假吸气，还能让音色往用户自己的录音靠。当用户说“AI 配音太平”“一听就是机器念的”“一个字一个字蹦”“换气声很假”“克隆声音有电流感”时使用。不生成配音，不克隆声音。
description_zh: 给我一段 AI 配音，我先问清哪几个词是重点、哪里该停，再用脚本调轻重、快慢和停顿，去掉假吸气，输出一个新文件，原文件不动。在自己电脑上处理，不需要账号或 API Key，免费。要装 Python、numpy 和 ffmpeg，还要一份带每个词时间的听写。
description_en: "Give me an AI voiceover in Chinese. I agree with you which words matter and where to pause, then a local script adjusts stress, pace and pauses, removes fake breaths and writes a new file. No account or API key. Needs Python, numpy, ffmpeg and a transcript with word timestamps."
examples_zh:
- "这段 AI 配音太平了，帮我调得像人说话"
- "克隆出来的声音一个字一个字往外蹦，能不能顺一点"
- "配音里的换气声很假，帮我去掉，停顿也重新安排一下"
examples_en:
- "This Chinese AI voiceover sounds flat. Make it sound like a person talking."
- "The cloned voice comes out one syllable at a time. Can you smooth it?"
- "Remove the fake breaths and fix the pauses in this voiceover."
version: 1.0.0
author: "Pongfi"
---

# AI 配音去机器感

AI 配音听着假，多半不是音色的问题，是**每个字一样重、每个停顿一样长**。人说话会把一句里最要紧的一两个词说慢一点、高一点，“的、了、就、是”一带而过，该想的地方才停。

你的任务是替用户想清楚“这段话该怎么说”，再让脚本照着调。**先想，后调**，别拿到文件就跑脚本。

## 先问一句：这是谁的声音

只处理用户本人的声音、平台自带的合成声音，或者对方同意过的声音。用户说是在模仿某个没同意的人，就不做，说明原因。

## 要凑齐的东西

| 要什么 | 说明 |
|---|---|
| 配音文件 | wav、mp3、m4a、aiff 都行，单人说话，没有配乐 |
| 每个字的时间 | 带逐词时间的听写 JSON，Whisper 类工具都能出。只有 SRT 字幕也能用，但时间是估的，轻重会对不准 |
| 本人录音（可选） | 用户自己正常说话的录音，20 秒以上，没有配乐。有它才能调音色和加换气声 |

先确认这台电脑有 `python3`、`numpy`、`ffmpeg`。缺了就告诉用户缺什么，得到同意再装。装不了就停下来说清楚，不要假装处理过。

## 第一步：整理字时间，看停顿

```bash
python3 <本技能所在文件夹>/scripts/voice.py words 听写.json 字时间.json
python3 <本技能所在文件夹>/scripts/voice.py pauses 配音.wav 字时间.json
```

第二条会列出每个停顿在第几秒、停多久、停在哪两个字后面，比如 `交付｜区别就在`。

## 第二步：写设计

照 @references/how-to-plan.md 想清楚重点和停顿，存成 `设计.json`（先跑 `python3 <本技能所在文件夹>/scripts/voice.py check 配音.wav 字时间.json`，看它有多平、念得多快），格式见 `templates/plan.json`：

```json
{"重点": ["签下来", "有没有人用"], "停顿": {"交付": 0.58, "句话": 0.42}, "起伏": 1.6, "语速": 0.9, "气口": ["交付"]}
```

- **重点**：一句最多一两个，写听写里的原字。同一个词出现几次，每次都会说重；只想重一处，就多写几个字。
- **停顿**：竖线前面那两个字，后面是停几秒。没写进来的停顿，短于 0.35 秒的收到 0.07 秒，让话连起来；更长的保持原样。
- **起伏**：前后字的高低再拉开多少倍，默认 1，可写 0 到 3。你听不到，就在原配音上跑一次 `check`：高低差低于 3.5 个半音写 1.6，3.5 到 4.5 写 1.3，再高就写 1。这几个数来自一个人的录音，只当起点。
- **语速**：默认 1，可写 0.7 到 1.4。默认也会把重点说慢，整段通常长一成多。`check` 里每秒到了 6 个字就写 0.9；用户要卡原来的时长，就按脚本提示的数写。
- **气口**：在哪几个停顿里放一次换气声。一分钟三四次就够，没有本人录音就留空。

动手前把设计用大白话念给用户听：“我打算把‘签下来’说重，在‘交付’后面停半秒多。”用户想直接要结果，就不用等。

## 第三步：有本人录音，先建参考

```bash
python3 <本技能所在文件夹>/scripts/voice.py ref 本人录音.wav 我的声音
```

会量出这个人的声音哪些频段亮、哪些暗，再从录音里挑一轻一深两个换气声。**“我的声音”这个文件夹是用户的私人数据**，只留在他自己电脑上，不要上传，也不要放进公开的项目。

## 第四步：生成

```bash
python3 <本技能所在文件夹>/scripts/voice.py make 配音.wav 字时间.json 设计.json 新配音.wav 我的声音
```

没建参考就去掉最后一项，只调节奏和轻重。脚本打印的提示都要看：

- “没找到重点词”：听写把这个词写成了别的字，按听写的写法改设计。
- “没找到停在……后面的停顿”：配音在那里本来没停，脚本不会硬切。换一个有停顿的地方，或者请用户在稿子里加个标点重新生成那句。

## 第五步：检查再交

1. 把新配音再听写一遍，和原来的文字对，**一个字都不能少**。少了就退回去改设计。
2. 用**新听写**重新整理一份字时间，再看停顿是不是落在设计的地方。别用第一步那份旧的，时间已经变了，对出来是错的：

   ```bash
   python3 <本技能所在文件夹>/scripts/voice.py words 新听写.json 新字时间.json
   python3 <本技能所在文件夹>/scripts/voice.py pauses 新配音.wav 新字时间.json
   ```

3. 有本人录音时，拿本人录音和新配音各跑一次 `check`（都要用各自的字时间），比“前后字高低差”。新配音小很多，就把“起伏”加 0.3 再试；宁可差一点，也别调到比本人还夸张。
4. 你听不到声音，就直说“我只能量，好不好听要你听”。请用户戴耳机听三处：第一句、最长的停顿、最重的那个词。

交付时说清楚：新文件在哪、重点放在哪几个词、停顿改了哪几处、长了还是短了几秒、去掉几处吸气声、有没有动音色。响度会统一到 -16 LUFS，也要提一句。

## 做不到的事

- 念错字救不回来，要重新生成那一句。
- 原来就断断续续、带配乐或好几个人说话的录音，效果不好，先说明。
- 调不出原配音里没有的情绪。整段语气就不对，应该先换一版配音，参考 @references/before-you-generate.md。
- 目前只在三段十几到二十几秒的中文配音上完整试过，长配音请分段做，先拿一段给用户听。
- 不要保证“听不出是 AI”。平台要求标注 AI 生成内容的，照样要标。
