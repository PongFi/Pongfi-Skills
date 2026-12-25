# 合同避坑速查

签字前把合同贴进来，它挑出对你最不利的几处，说清为什么，再给一句可以直接问对方的话。租房、劳动、实习、装修、预付费和小额采购都能看。

*Spot common traps in everyday Chinese contracts. Not legal advice. The skill talks to you in Chinese.*

**适合谁：** 签普通合同之前想先看一眼的人。

## 怎么装

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill pongfi-contract-scan
```

要先装 [Node.js](https://nodejs.org) 22.20 或更新，版本太低会在最后报「安装失败」。

不用命令行也行：把 `pongfi-contract-scan` 这个文件夹整个复制到你的 AI 工具存放技能的目录。

## 怎么用

装好后，直接对 AI 说：

> 这是我要签的租房合同，我是租客，帮我看看有没有坑

它会向你要这些东西：

- 合同的文字，或者 Word 文件
- 你是哪一方，比如租客、员工、买方

## 会得到什么

下面是编的例子跑出来的结果。

你给它：

```text
第二条 甲方可根据市场情况单方调整租金。
第三条 租赁期内房屋及设施的一切维修费用均由乙方承担。
第四条 乙方提前退租的，押金不予退还。
```

它告诉你：

| 位置 | 结果 | 说明 |
|---|---|---|
| 第二条 | 对方一个人就能改租金 | 可以问：能不能改成双方书面同意后才生效？ |
| 第三条 | 老化坏掉的东西也可能要你掏钱 | 可以问：自然老化和房子本身的问题，能不能由房东修？ |
| 第四条 | 不管什么原因退租，押金都不退 | 可以问：如果是你们的原因，这笔钱怎么退？ |

按租客的角度看，找到 3 处要留意。

## 要准备什么环境

- Python 3.9 或更新。只用自带的库，不用另外装东西。

不联网，不用账号，也不用 API Key。脚本也能自己跑：

```bash
python3 scripts/scan.py 合同.txt --type 租房 --me 租客
```

## 做不到的事

帮你读懂合同，不是律师意见。金额大或者已经有纠纷，请找律师。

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
