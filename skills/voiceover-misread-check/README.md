# 配音念错检查

给它原稿和听写出来的文字或字幕文件，它逐字对照，列出要重录的句子、出现的时间和改法。

*Compare a script with a transcript and list the lines to re-record. The skill talks to you in Chinese.*

**适合谁：** 自己录口播或用 AI 配音的人。

## 怎么装

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill voiceover-misread-check
```

要先装 [Node.js](https://nodejs.org) 22.20 或更新，版本太低会在最后报「安装失败」。

不用命令行也行：把 `voiceover-misread-check` 这个文件夹整个复制到你的 AI 工具存放技能的目录。

## 怎么用

装好后，直接对 AI 说：

> 这是我的口播稿和 AI 配音的字幕文件，帮我看看哪几句念错了

它会向你要这些东西：

- 一份原稿
- 配音的字幕文件，或者转成文字的录音

## 会得到什么

下面是编的例子跑出来的结果。

你给它：

```text
原稿：整个过程只要 15 分钟……最后别忘了检查字幕。
字幕：整个过程只要 50 分钟……最后检查字幕
```

它告诉你：

| 位置 | 结果 | 说明 |
|---|---|---|
| 0:05 | 稿子是「15」分钟，听到的是「50」分钟 | 数字错了 |
| 0:15 | 稿子有「别忘了」，录音里没有 | 漏念 |

57 个字里对上 95.5%，有 2 处差别。

## 要准备什么环境

- Python 3.9 或更新。只用自带的库，不用另外装东西。

不联网，不用账号，也不用 API Key。脚本也能自己跑：

```bash
python3 scripts/compare.py 原稿.md 听写.srt
```

## 做不到的事

它看的是文字，听不到声音，拿不准的会让你自己听一下。

## 你的资料去了哪

脚本只在你的电脑上读文件，不上传。不过你发给 AI 的内容，会按你所用 AI 工具自己的规则处理，私密资料先打码再发。

## 跑测试

```bash
python3 -m unittest discover -s tests -t tests
```

## 版权和使用范围

Copyright (c) 2026 Pongfi。**免费给个人学习和非商业使用，请勿商用。** 转发或修改后分享，要保留作者、出处和这份许可。想用在生意里，先写信到 pongfi.ai@gmail.com 拿到书面同意。

完整条款：[PolyForm Noncommercial 1.0.0](https://github.com/PongFi/Pongfi-Skills/blob/main/LICENSE)

> Required Notice: Copyright (c) 2026 Pongfi (https://github.com/PongFi/Pongfi-Skills)
