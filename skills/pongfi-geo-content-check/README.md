# GEO 内容体检

把你写在网上的店铺或品牌介绍贴进来，它看客户问 AI 时常用的信息你写了几样，哪几句太虚，先改哪三处。

*Check whether a shop introduction states the facts AI assistants use. The skill talks to you in Chinese.*

**适合谁：** 网上有店铺或品牌介绍的人。

## 怎么装

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill pongfi-geo-content-check
```

要先装 [Node.js](https://nodejs.org) 22.20 或更新，版本太低会在最后报「安装失败」。

不用命令行也行：把 `pongfi-geo-content-check` 这个文件夹整个复制到你的 AI 工具存放技能的目录。

## 怎么用

装好后，直接对 AI 说：

> 这是我们店在大众点评上的介绍，帮我看看 AI 能不能用得上

它会向你要这些东西：

- 店铺或品牌介绍的原文
- 店名、城市和商圈，没有也行

## 会得到什么

下面是编的例子跑出来的结果。

你给它：

```text
阿梨手作茶，用心做好每一杯茶。我们坚持高品质原料，带给你极致体验。招牌是桂花乌龙，18 元一杯，少糖也好喝。欢迎来玉林店坐坐。
```

它告诉你：

| 位置 | 结果 | 说明 |
|---|---|---|
| 有 | 地点：玉林；价格：18 元 | — |
| 没有 | 营业时间、具体数字、问答、对比、适合谁 | 客户问了，AI 找不到答案 |
| 空话 | 用心、高品质、极致 | AI 摘不出来 |

7 项硬信息里只找到 2 项。

## 要准备什么环境

- Python 3.9 或更新。只用自带的库，不用另外装东西。

不联网，不用账号，也不用 API Key。脚本也能自己跑：

```bash
python3 scripts/check.py 介绍.txt --name "店名" --place "城市"
```

## 做不到的事

它看的是写没写清楚，不保证改完 AI 就会推荐你。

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
