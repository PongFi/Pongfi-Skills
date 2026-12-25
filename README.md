# Pongfi Skills

![别管了，这个 AI 交给我。Pongfi 的漫画封面](docs/banner.jpg)

[![测试](https://github.com/PongFi/Pongfi-Skills/actions/workflows/test.yml/badge.svg)](https://github.com/PongFi/Pongfi-Skills/actions/workflows/test.yml) [![许可：非商用](https://img.shields.io/badge/许可-请勿商用-d62828)](LICENSE)

**个人网站：[pongfi.pongfi.workers.dev](https://pongfi.pongfi.workers.dev)** · [English](README.en.md) · [更新记录](CHANGELOG.md)

我是 Pongfi，抖音「别管了 AI」。这里是我自己做视频、帮人看 AI 时用的 12 个技能，装进你的 AI 工具，说一句话就能用。

**个人学习免费，请勿商用。**

## 有哪些技能

点名字看每个技能的用法、例子和做不到的事。

| 技能 | 做什么 | 装好后这样说 |
|---|---|---|
| [配音念错检查](skills/voiceover-misread-check/) | 给它原稿和听写出来的文字或字幕文件，它逐字对照，列出要重录的句子、出现的时间和改法。 | 「这是我的口播稿和 AI 配音的字幕文件，帮我看看哪几句念错了」 |
| [AI 配音去机器感](skills/pongfi-voiceover-natural/) | 把已经生成好的 AI 中文配音调得更像真人说话：重点词抬起来，虚词带过去，停顿有长有短，假吸气去掉。输出一个新文件，原文件不动。 | 「这段 AI 配音太平了，帮我调得像人说话」 |
| [对标选题倍数榜](skills/topic-multiple-rank/) | 把几个同行最近的视频标题和点赞贴给它，它按「这条点赞 ÷ 这个号平时点赞」重新排队，找出小号也做爆的题材。 | 「这是 5 个同行最近的视频标题和点赞，帮我排一下哪个选题值得跟」 |
| [标题简介字数检查](skills/post-copy-fit/) | 同一条内容要发抖音、小红书、视频号、B站、公众号时，它告诉你哪家超了、超几个字、从哪里断，再给每家改一版装得下的。 | 「这条视频要发抖音、小红书和视频号，帮我看看标题和简介哪家超字数了」 |
| [AI 推荐自查](skills/ai-mention-check/) | 它帮你写好提问清单，你去问豆包、千问、DeepSeek 这几家，把回答原文贴回来，它数出你被提到几次、排第几、同行几次。 | 「我在成都开了家奶茶店，帮我查查客户问 AI 的时候会不会推荐我」 |
| [文案 AI 腔检查](skills/pongfi-ai-tone-check/) | 贴一段口播稿、公众号或小红书文案，它逐句找出一听就像 AI 写的地方，说清楚为什么像、怎么改。 | 「这是我让 AI 写的口播稿，帮我看看哪几句一听就是 AI 写的」 |
| [GEO 内容体检](skills/pongfi-geo-content-check/) | 把你写在网上的店铺或品牌介绍贴进来，它看客户问 AI 时常用的信息你写了几样，哪几句太虚，先改哪三处。 | 「这是我们店在大众点评上的介绍，帮我看看 AI 能不能用得上」 |
| [爆款口播拆解](skills/pongfi-viral-script-teardown/) | 把一条爆款视频说的话贴给它，它拆出开头用的是哪种钩子、分几段各干什么、节奏快在哪慢在哪、哪些能借。 | 「这条视频点赞三万多，我把文案贴给你，帮我拆一下它为什么能留住人」 |
| [会议记录转待办](skills/pongfi-meeting-todo/) | 贴一段会议记录或群聊，它列出谁、做什么、哪天之前，没人认领和没定日子的单独挑出来，还给你一段能发群里的追问。 | 「这是刚才开会的记录，帮我列一下谁要做什么、哪天之前」 |
| [合同避坑速查](skills/pongfi-contract-scan/) | 签字前把合同贴进来，它挑出对你最不利的几处，说清为什么，再给一句可以直接问对方的话。租房、劳动、实习、装修、预付费和小额采购都能看。 | 「这是我要签的租房合同，我是租客，帮我看看有没有坑」 |
| [个人账单分类汇总](skills/pongfi-bill-summary/) | 把手机支付 App 导出的账单文件发给它，它按吃饭、交通、购物、住房这些类别算出花了多少，再列出最大的几笔。退款会抵掉，转账和红包单独列。 | 「这是我上个月的账单，帮我看看钱都花哪了」 |
| [社媒选题与对标研究](skills/pongfi-research/) | 跨平台查趋势、同行和评论需求，给出有依据的选题。取数用第三方服务 TikHub，要自己的 Key。 | 「研究一下护肤赛道最近 30 天的选题机会」 |

## 听一段对比

[![同一段话的三种声音：我的真声、AI 原声、调过以后](docs/voice-demo/cover.jpg)](https://pongfi.pongfi.workers.dev/skills/pongfi-voiceover-natural#listen)

GitHub 页面里放不了播放器，点图到网站上直接听，或者看[带波形的对比视频](https://pongfi.pongfi.workers.dev/free/voice/compare.mp4)。这是[「AI 配音去机器感」](skills/pongfi-voiceover-natural/)调出来的，三段原文件在 [docs/voice-demo](docs/voice-demo/)。

## 三步用起来

**1. 装。** 把最后的名字换成你要的技能，上面表格点进去就能看到：

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill voiceover-misread-check
```

需要先装 [Node.js](https://nodejs.org) 22.20 或更新。不想用命令行，就点页面上的 Code，再点 Download ZIP，把 `skills` 里对应的文件夹整个复制到你的 AI 工具存放技能的目录。

**2. 说。** 打开 AI 工具，照表格最后一列那样说一句，把材料贴给它。

**3. 看。** 结果里会写明哪些是算出来的、哪些要你自己再确认。

## 要准备什么

| 技能 | 需要 |
|---|---|
| 大多数技能 | Python 3.9 或更新，不联网，不用账号和 API Key |
| AI 配音去机器感 | 再加 `numpy`、`ffmpeg` 和一个听写工具 |
| 社媒选题与对标研究 | 自动取数要联网，用你自己的 TikHub Key，TikHub 单独收费 |

TikHub 是独立的第三方，会收到你的搜索词和链接。Key 只放在自己电脑上，不要传到 GitHub，设置方法见[它的说明](skills/pongfi-research/README.md)。本项目和 TikHub、各社交平台都没有关联。

## 常见问题

**装好了，AI 没反应？** 重开一次对话，再直接说技能的名字，比如「用配音念错检查看一下这段」。还不行，就确认文件夹里有 `SKILL.md`。

**最后报 `Map.groupBy is not a function`？** Node.js 版本太低，升到 22.20 或更新，再装一次。

**提示找不到 python3？** 到 [python.org](https://www.python.org/downloads/) 装一个，再试一次。

**我的资料会传出去吗？** 除了「社媒选题与对标研究」，脚本都只在你电脑上读文件。你发给 AI 的内容，按你所用 AI 工具自己的规则处理。

**结果不对怎么办？** 到 [Issues](https://github.com/PongFi/Pongfi-Skills/issues/new/choose) 告诉我用了哪个技能、说了什么。先把名字、电话这类信息删掉。

## 版权：请勿商用

Copyright (c) 2026 Pongfi。从 2.0.0 起，按 [PolyForm Noncommercial 1.0.0](LICENSE) 发布。

| 可以 | 要先拿到我的书面同意 |
|---|---|
| 自己学习、研究、做着玩 | 卖这些技能，或者放进收费的课程、软件、资料包 |
| 学校、公益组织使用 | 用它们给客户做收费服务 |
| 改一改自己用，或者免费分享给别人 | 在公司或店里用来做生意 |

- 转发或修改后分享，要留着作者「Pongfi」、本仓库地址和这份许可，也不能换成别的许可。
- 「Pongfi」「别管了」的名字、头像、漫画形象和样音里我的声音不在许可范围内，请不要拿去用。
- 想商用，写信到 pongfi.ai@gmail.com，说明用哪个技能、用在哪。
- 1.3.0 和更早的版本当时按 MIT 发布，已经拿到那些版本的人仍按 MIT 使用。
- 这张表只是帮你看懂，以 [LICENSE](LICENSE) 原文为准。

> Required Notice: Copyright (c) 2026 Pongfi (https://github.com/PongFi/Pongfi-Skills)

技能里提到的第三方工具和平台，名称和商标归各自的主人。

## 更多内容

| 想看什么 | 去哪 |
|---|---|
| 每个技能的真实例子 | [网站的免费工具](https://pongfi.pongfi.workers.dev/free) |
| 我怎么用 AI 做视频 | [自动视频搭建](https://pongfi.pongfi.workers.dev/video) |
| 用 AI 写代码做的小游戏 | [网页小游戏](https://pongfi.pongfi.workers.dev/play) |
| 想聊聊，或者找我合作 | [联系我](https://pongfi.pongfi.workers.dev/contact) |

## 参与

发现问题、有想法，看[参与说明](CONTRIBUTING.md)。安全问题不要公开发，看[安全说明](SECURITY.md)。
