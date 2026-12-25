# 爆款口播拆解

把一条爆款视频说的话贴给它，它拆出开头用的是哪种钩子、分几段各干什么、节奏快在哪慢在哪、哪些能借。

*Break down the hook, structure and pace of a short-video script. The skill talks to you in Chinese.*

**适合谁：** 想学别人的口播怎么留住人的人。

## 怎么装

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill pongfi-viral-script-teardown
```

要先装 [Node.js](https://nodejs.org) 22.20 或更新，版本太低会在最后报「安装失败」。

不用命令行也行：把 `pongfi-viral-script-teardown` 这个文件夹整个复制到你的 AI 工具存放技能的目录。

## 怎么用

装好后，直接对 AI 说：

> 这条视频点赞三万多，我把文案贴给你，帮我拆一下它为什么能留住人

它会向你要这些东西：

- 爆款视频的口播文字，或者字幕文件

## 会得到什么

下面是编的例子跑出来的结果。

你给它：

```text
你给 AI 发的第一句话，是不是你是一位资深专家？这句话其实没什么用……第一，给最终目标。第二，给它专家的方法。第三，说清楚东西拿去干什么。你平时第一句话怎么写？评论区告诉我。
```

它告诉你：

| 位置 | 结果 | 说明 |
|---|---|---|
| 开头 | 一上来就问「你」 | 第 1 句就有提问 |
| 句子 | 平均 11.1 个字，最长 21 个字 | 没有超过 22 个字的长句 |
| 结尾 | 先提问，再要评论 | — |

100 个字，按正常语速大约 22 秒。

## 要准备什么环境

- Python 3.9 或更新。只用自带的库，不用另外装东西。

不联网，不用账号，也不用 API Key。脚本也能自己跑：

```bash
python3 scripts/teardown.py 文字稿.txt
```

## 做不到的事

只看文字，看不到画面。没有字幕时间的话，秒数是按语速估的。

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
