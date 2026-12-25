# 个人账单分类汇总

把手机支付 App 导出的账单文件发给它，它按吃饭、交通、购物、住房这些类别算出花了多少，再列出最大的几笔。退款会抵掉，转账和红包单独列。

*Total one exported payment-app bill by category. The skill talks to you in Chinese.*

**适合谁：** 想知道钱花哪了的人。

## 怎么装

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill pongfi-bill-summary
```

要先装 [Node.js](https://nodejs.org) 22.20 或更新，版本太低会在最后报「安装失败」。

不用命令行也行：把 `pongfi-bill-summary` 这个文件夹整个复制到你的 AI 工具存放技能的目录。

## 怎么用

装好后，直接对 AI 说：

> 这是我上个月的账单，帮我看看钱都花哪了

它会向你要这些东西：

- 微信或支付宝导出的账单文件
- 想看哪段时间，不说就算整份

## 会得到什么

下面是编的例子跑出来的结果。

你给它：

```text
11 月房租 2500 元，外卖 32 元，面馆 18 元
打车 26 元，台灯 89 元
转给小李 200 元
```

它告诉你：

| 位置 | 结果 | 说明 |
|---|---|---|
| 住房 | 2500 元，占 94% | 最大的一笔 |
| 购物 | 89 元，占 3% | — |
| 餐饮 | 50 元，2 笔，占 2% | — |
| 没算进去 | 转给小李 200 元 | 转账默认不算消费，要算可以跟它说 |

一共花了 2665 元，5 笔。

## 要准备什么环境

- Python 3.9 或更新。只用自带的库，不用另外装东西。

不联网，不用账号，也不用 API Key。脚本也能自己跑：

```bash
python3 scripts/summary.py 账单.xlsx
```

## 做不到的事

一次只看一份，支持微信和支付宝导出的表格，截图不行。不给理财建议。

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
