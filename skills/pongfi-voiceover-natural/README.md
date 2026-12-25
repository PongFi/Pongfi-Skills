# AI 配音去机器感

把已经生成好的 AI 中文配音调得更像真人说话：重点词抬起来，虚词带过去，停顿有长有短，假吸气去掉。输出一个新文件，原文件不动。

*Adjust stress, pace and pauses of an existing Chinese AI voiceover. The skill talks to you in Chinese.*

**适合谁：** 用 AI 配音，又嫌它一听就是机器念的人。

## 怎么装

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill pongfi-voiceover-natural
```

要先装 [Node.js](https://nodejs.org) 22.20 或更新，版本太低会在最后报「安装失败」。

不用命令行也行：把 `pongfi-voiceover-natural` 这个文件夹整个复制到你的 AI 工具存放技能的目录。

## 怎么用

装好后，直接对 AI 说：

> 这段 AI 配音太平了，帮我调得像人说话

它会向你要这些东西：

- 一段 AI 配音，单人说话、没有配乐
- 带每个词时间的听写文件
- 本人正常说话的录音 20 秒以上，可以不给

## 先听听差别

同一段话，三种声音。点图或点表格里的名字，会打开网站直接播：

[![同一段话的三种声音：我的真声、AI 原声、调过以后](../../docs/voice-demo/cover.jpg)](https://pongfi.pongfi.workers.dev/skills/pongfi-voiceover-natural#listen)

| 声音 | 时长 | 前后字的高低差 |
|---|---|---|
| [我的真声](https://pongfi.pongfi.workers.dev/free/voice/real.mp3) | 9.4 秒 | 4.7 个半音 |
| [AI 原声](https://pongfi.pongfi.workers.dev/free/voice/ai.mp3)（AI 生成） | 7.5 秒 | 3.0 个半音 |
| [调过以后](https://pongfi.pongfi.workers.dev/free/voice/tuned.mp3)（AI 生成） | 9.1 秒 | 3.5 个半音 |

更接近真声，但还没到真声。也有[带波形的对比视频](https://pongfi.pongfi.workers.dev/free/voice/compare.mp4)。样音是 Pongfi 本人的声音，请勿商用，也请勿拿去克隆。

## 会得到什么

下面是编的例子跑出来的结果。

你给它：

```text
系统自带声音念的一段话，14.1 秒
「第一条视频该拍什么？我的答案很简单……」
```

它告诉你：

| 位置 | 结果 | 说明 |
|---|---|---|
| 「该拍什么」后面 | 停 0.22 秒，改成 0.55 秒 | 抛出问题，让人想一下 |
| 「那个问题」后面 | 停 0.24 秒，改成 0.58 秒 | 说完一层意思 |
| 「昨天」「解决」 | 说慢一点、高一点 | 这两个词是重点 |

新文件 16.4 秒，重新听写一遍，55 个字都在。

## 要准备什么环境

- Python 3.9 或更新，加上 `numpy`
- 命令行里能用的 `ffmpeg`
- 一个能给出逐词时间的听写工具，比如 Whisper 类工具

```bash
python3 -m pip install numpy
```

不联网，不用账号，也不用 API Key。脚本也能自己跑：

```bash
python3 scripts/voice.py pauses 配音.wav 字时间.json
```

## 做不到的事

念错字救不回来，要重新生成那一句。目前只在三段十几到二十几秒的中文配音上完整试过，长配音请分段做。好不好听要你自己听。

## 你的资料去了哪

脚本只在你的电脑上读文件，不上传。不过你发给 AI 的内容，会按你所用 AI 工具自己的规则处理，私密资料先打码再发。

用本人录音建出来的「我的声音」文件夹是私人数据，别上传，也别放进公开项目。只处理自己的声音，或者对方同意过的声音。

## 跑测试

```bash
python3 -m unittest discover -s tests -t tests
```

## 版权和使用范围

Copyright (c) 2026 Pongfi。**免费给个人学习和非商业使用，请勿商用。** 转发或修改后分享，要保留作者、出处和这份许可。想用在生意里，先写信到 pongfi.ai@gmail.com 拿到书面同意。

完整条款：[PolyForm Noncommercial 1.0.0](https://github.com/PongFi/Pongfi-Skills/blob/main/LICENSE)

> Required Notice: Copyright (c) 2026 Pongfi (https://github.com/PongFi/Pongfi-Skills)
