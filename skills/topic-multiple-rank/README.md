# 对标选题倍数榜

把几个同行最近的视频标题和点赞贴给它，它按「这条点赞 ÷ 这个号平时点赞」重新排队，找出小号也做爆的题材。

*Rank peers’ videos by likes against each creator’s own baseline. The skill talks to you in Chinese.*

**适合谁：** 做短视频、不知道下一条拍什么的人。

## 怎么装

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill topic-multiple-rank
```

要先装 [Node.js](https://nodejs.org) 22.20 或更新，版本太低会在最后报「安装失败」。

不用命令行也行：把 `topic-multiple-rank` 这个文件夹整个复制到你的 AI 工具存放技能的目录。

## 怎么用

装好后，直接对 AI 说：

> 这是 5 个同行最近的视频标题和点赞，帮我排一下哪个选题值得跟

它会向你要这些东西：

- 3 到 8 个同类账号
- 每个账号最近 10 条左右的标题和点赞

## 会得到什么

下面是编的例子跑出来的结果。

你给它：

```text
大号甲：AI 工具合集 12万，平时 10万
小号乙：AI 帮我改简历 5200，平时 550
小号丙：用 AI 改简历的三步 4100，平时 720
```

它告诉你：

| 位置 | 结果 | 说明 |
|---|---|---|
| 9.5 倍 | AI 帮我改简历（小号乙） | 按点赞只排第 6 |
| 5.7 倍 | 用 AI 改简历的三步（小号丙） | 按点赞只排第 7 |
| 1.2 倍 | AI 工具合集（大号甲） | 点赞第一，其实是平常水平 |

两个小号都靠「改简历」做爆了，这个题材值得先做。

## 要准备什么环境

- Python 3.9 或更新。只用自带的库，不用另外装东西。

不联网，不用账号，也不用 API Key。脚本也能自己跑：

```bash
python3 scripts/rank.py 数据.txt
```

## 做不到的事

数据要你自己抄来；倍数高不保证你做也火。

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
