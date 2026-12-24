# Pongfi Skills

Pongfi（抖音「别管了 AI」）自己做视频、帮人看 AI 时用的技能，免费，MIT 许可。

*Free agent skills by Pongfi for solo creators and small businesses. The skills talk to you in Chinese.*

## 有哪些技能

| 技能 | 做什么 | 装好后这样说 |
|---|---|---|
| [配音念错检查](skills/voiceover-misread-check/) | 原稿和配音字幕逐字对照，列出要重录的句子和改法 | 「帮我看看这段配音哪几句念错了」 |
| [对标选题倍数榜](skills/topic-multiple-rank/) | 按「这条点赞 ÷ 这个号平时点赞」给同行视频重新排队，找出小号也做爆的题材 | 「这是 5 个同行最近的标题和点赞，哪个选题值得跟」 |
| [标题简介字数检查](skills/post-copy-fit/) | 一条内容发多个平台时，查哪家超字数，再各改一版装得下的 | 「这条要发抖音、小红书和视频号，看看哪家超字数了」 |
| [AI 推荐自查](skills/ai-mention-check/) | 写好提问清单，你去问各家 AI 再贴回来，数出你和同行各被提到几次 | 「客户问 AI 的时候会不会推荐我的店」 |
| [文案 AI 腔检查](skills/pongfi-ai-tone-check/) | 逐句找出一听就像 AI 写的地方，说明原因和改法，只查不改写 | 「帮我看看哪几句一听就是 AI 写的」 |
| [GEO 内容体检](skills/pongfi-geo-content-check/) | 检查店铺或品牌介绍，AI 常用的信息写了几样、哪几句太虚 | 「这是我们店的介绍，看看 AI 能不能用得上」 |
| [爆款口播拆解](skills/pongfi-viral-script-teardown/) | 拆出一条爆款口播的开头钩子、分段和节奏 | 「帮我拆一下这条视频为什么能留住人」 |
| [会议记录转待办](skills/pongfi-meeting-todo/) | 从会议记录或群聊里列出谁、做什么、哪天之前，没人认领的单独挑出来 | 「帮我列一下谁要做什么、哪天之前」 |
| [合同避坑速查](skills/pongfi-contract-scan/) | 签字前挑出最容易吃亏的几条，说清为什么，给一句可以问对方的话。不是律师意见 | 「这是我要签的租房合同，我是租客，有没有坑」 |
| [个人账单分类汇总](skills/pongfi-bill-summary/) | 读一份手机支付 App 导出的账单，按类别算出花了多少，列出最大的几笔。一次一份，不给理财建议 | 「这是我上个月的账单，看看钱都花哪了」 |
| [社媒选题与对标研究](skills/pongfi-research/) | 跨平台查趋势、同行和评论需求，给出有依据的选题。取数用第三方服务 TikHub，要自己的 Key | 「研究一下护肤赛道最近 30 天的选题机会」 |

除了「社媒选题与对标研究」，其余 10 个都不联网，不用账号，不用 API Key。

## 怎么装

用 Agent Skills 命令行，把最后的名字换成你要的技能文件夹名：

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill voiceover-misread-check
```

也可以把 `skills/` 里对应的整个文件夹，复制到你的 AI 工具存放技能的目录。

## 社媒选题与对标研究要多做一步

自动取数走 TikHub 的 MCP 服务。TikHub 是独立的第三方，单独收费，会收到你的搜索词和链接。Key 只放在自己电脑上，不要传到 GitHub：

```bash
export TIKHUB_API_KEY="YOUR_API_KEY"
```

详细用法见 [它自己的说明](skills/pongfi-research/README.md)。本项目和 TikHub、各社交平台都没有关联。

## 跑测试

只需要 Python 3：

```bash
for t in skills/*/tests; do python3 -m unittest discover -s "$t" -t "$t"; done
```

## 许可

MIT，见 [LICENSE](LICENSE)。用的时候请保留版权声明。
