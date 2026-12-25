# 标题简介字数检查

同一条内容要发抖音、小红书、视频号、B站、公众号时，它告诉你哪家超了、超几个字、从哪里断，再给每家改一版装得下的。

*Check titles and captions against each platform’s length limits. The skill talks to you in Chinese.*

**适合谁：** 一条内容要发好几个平台的人。

## 怎么装

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill post-copy-fit
```

要先装 [Node.js](https://nodejs.org) 22.20 或更新，版本太低会在最后报「安装失败」。

不用命令行也行：把 `post-copy-fit` 这个文件夹整个复制到你的 AI 工具存放技能的目录。

## 怎么用

装好后，直接对 AI 说：

> 这条视频要发抖音、小红书和视频号，帮我看看标题和简介哪家超字数了

它会向你要这些东西：

- 标题、简介和话题
- 要发哪几个平台

## 会得到什么

下面是编的例子跑出来的结果。

你给它：

```text
标题：AI 额度总是不够用？我把后台摊开给你看，三招省下一大半
要发：抖音、小红书、视频号
```

它告诉你：

| 位置 | 结果 | 说明 |
|---|---|---|
| 抖音 | 28 个字，上限 30 | 装得下 |
| 小红书 | 28 个字，上限 20 | 稳妥要删 8 个 |
| 视频号 | 28 个字，上限 16 | 稳妥要删 12 个 |

它还会标出从哪里断，再给每家改一版。

## 要准备什么环境

- Python 3.9 或更新。只用自带的库，不用另外装东西。

不联网，不用账号，也不用 API Key。脚本也能自己跑：

```bash
python3 scripts/fit.py 文案.md -p 抖音,小红书,视频号
```

## 做不到的事

平台上限有的来自官方文档，有的来自第三方整理，没查到官方说法的它会标出来。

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
