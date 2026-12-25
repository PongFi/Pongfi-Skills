# 社媒选题与对标研究

跨平台查一个行业最近在聊什么、谁做得好、评论里的人想要什么，再给出带依据的选题清单。任何行业都能用。

*Research trends, competitors and comments across social platforms. The skill talks to you in Chinese.*

**适合谁：** 做选题、找同行、想看评论需求的人。

## 怎么装

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill pongfi-research
```

要先装 [Node.js](https://nodejs.org) 22.20 或更新，版本太低会在最后报「安装失败」。

不用命令行也行：把 `pongfi-research` 这个文件夹整个复制到你的 AI 工具存放技能的目录。

## 要准备什么环境

- Python 3.9 或更新。只用自带的库。
- 想自动取数，要有自己的 [TikHub](https://tikhub.io) Key。TikHub 是独立的第三方，单独收费，会收到你的搜索词和链接。
- 没有 Key，也能分析你自己贴进来的数据。

Key 只放在自己电脑上，不要传到 GitHub：

```bash
export TIKHUB_API_KEY="YOUR_API_KEY"
```

看看连上没有：

```bash
python3 scripts/tikhub_mcp.py health
```

## 怎么用

直接对 AI 说：

> 研究最近 30 天抖音和小红书的露营内容。先分出小方向，再找 20 个代表账号，看哪些视频比这个号平时好很多，最后给我 10 个选题。先少查一点，要多查之前告诉我大概多少次。

还能这样用：

| 想做什么 | 这样说 |
|---|---|
| 比较几个平台 | 「比较跑鞋内容在 TikTok、Instagram 和 YouTube 上最近 60 天的主题，不要直接比播放量」 |
| 查一个产品的口碑 | 「看大家在小红书和抖音上怎么说这台相机，列出优点、吐槽和购买顾虑」 |
| 看评论要什么 | 「把这几条视频的评论归类，哪些问题还没人回答」 |
| 看一个账号 | 「看看这个公开账号最近的选题和更新节奏，哪几条超出它平时的水平」 |

## 会得到什么

- 小方向、代表账号和表现突出的内容，都附上来源。
- 评论里反复出现的问题、顾虑和想看的东西。
- 选题清单，每一条写明依据和把握有多大。查到的和推测的分开写。

报告的格式见 [templates/report.md](templates/report.md)。

## 自己跑脚本

平台上能用的工具会变，所以先查当前有哪些，再调用：

```bash
python3 scripts/tikhub_mcp.py discover --platform douyin --query "search video keyword"
```

```bash
python3 scripts/tikhub_mcp.py call --platform douyin --tool CURRENT_TOOL_NAME --args '{"keyword":"摄影"}' --out research-output/raw/douyin/search.json
```

`scripts/estimate_cost.py` 只能粗略估算费用，以 TikHub 账户里的账单为准。

## 做不到的事

- 查不到非公开的内容，也不绕过登录和权限。
- 不推测普通人的真实身份和隐私。
- 平台给的数据可能不全，选题也不保证能火。

## 跑测试

```bash
python3 -m unittest discover -s tests -t tests
```

第三方说明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 版权和使用范围

Copyright (c) 2026 Pongfi。**免费给个人学习和非商业使用，请勿商用。** 转发或修改后分享，要保留作者、出处和这份许可。想用在生意里，先写信到 pongfi.ai@gmail.com 拿到书面同意。

完整条款：[PolyForm Noncommercial 1.0.0](https://github.com/PongFi/Pongfi-Skills/blob/main/LICENSE)

> Required Notice: Copyright (c) 2026 Pongfi (https://github.com/PongFi/Pongfi-Skills)
