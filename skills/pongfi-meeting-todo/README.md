# 会议记录转待办

贴一段会议记录或群聊，它列出谁、做什么、哪天之前，没人认领和没定日子的单独挑出来，还给你一段能发群里的追问。

*Turn meeting notes into who does what by when. The skill talks to you in Chinese.*

**适合谁：** 开完会要跟进事情的人。

## 怎么装

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill pongfi-meeting-todo
```

要先装 [Node.js](https://nodejs.org) 22.20 或更新，版本太低会在最后报「安装失败」。

不用命令行也行：把 `pongfi-meeting-todo` 这个文件夹整个复制到你的 AI 工具存放技能的目录。

## 怎么用

装好后，直接对 AI 说：

> 这是刚才开会的记录，帮我列一下谁要做什么、哪天之前

它会向你要这些东西：

- 会议记录、语音转的文字，或者群聊记录
- 开会的日期，这样「周五前」才能换算成哪一天

## 会得到什么

下面是编的例子跑出来的结果。

你给它：

```text
参会：小陈、阿强、小美
小陈负责出新报价单，周五前发给阿强。
阿强尽快联系印刷厂。
官网首页要改一下，谁来？
```

它告诉你：

| 位置 | 结果 | 说明 |
|---|---|---|
| 小陈 | 出新报价单，12 月 25 日前 | 原话是「周五前」，按 12 月 23 日开会算 |
| 阿强 | 联系印刷厂 | 「尽快」不是具体日子，要追问 |
| 没人认领 | 官网首页要改一下 | 没定谁做，也没说哪天之前 |

3 件待办，其中 2 件要再问一句。

## 要准备什么环境

- Python 3.9 或更新。只用自带的库，不用另外装东西。

不联网，不用账号，也不用 API Key。脚本也能自己跑：

```bash
python3 scripts/todo.py 记录.txt --date 2026-12-23
```

## 做不到的事

只列待办，不写会议纪要。读不了录音，要先转成文字。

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
