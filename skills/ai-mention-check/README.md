# AI 推荐自查

它帮你写好提问清单，你去问豆包、千问、DeepSeek 这几家，把回答原文贴回来，它数出你被提到几次、排第几、同行几次。

*Count how often AI assistants mention your brand and your peers. The skill talks to you in Chinese.*

**适合谁：** 开店、做品牌，想知道 AI 会不会提到自己的人。

## 怎么装

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill ai-mention-check
```

要先装 [Node.js](https://nodejs.org) 22.20 或更新，版本太低会在最后报「安装失败」。

不用命令行也行：把 `ai-mention-check` 这个文件夹整个复制到你的 AI 工具存放技能的目录。

## 怎么用

装好后，直接对 AI 说：

> 我在成都开了家奶茶店，帮我查查客户问 AI 的时候会不会推荐我

它会向你要这些东西：

- 你的店名或牌子，和几家同行
- 各家 AI 的回答原文，你自己问完贴回来

## 会得到什么

下面是编的例子跑出来的结果。

你给它：

```text
2 个问题，分别问了豆包和 DeepSeek，一共 4 个回答
```

它告诉你：

| 位置 | 结果 | 说明 |
|---|---|---|
| 乙茶社 | 4 个回答里提到 4 次 | 最多 |
| 甲茶铺 | 4 个回答里提到 3 次 | — |
| 你 | 4 个回答里提到 1 次 | 客户问得具体时才出现 |

它会提醒你：回答不到 6 个，样本太小，只能当个印象。

## 要准备什么环境

- Python 3.9 或更新。只用自带的库，不用另外装东西。

不联网，不用账号，也不用 API Key。脚本也能自己跑：

```bash
python3 scripts/tally.py 记录.md 品牌.txt
```

## 做不到的事

AI 每次回答都可能不一样，它给的只是这几次的结果。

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
