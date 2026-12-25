---
name: pongfi-bill-summary
license: PolyForm-Noncommercial-1.0.0
display_name: 个人账单分类汇总
display_name_en: Personal Bill Summary by Category
description: 读一份从手机支付 App 导出的个人账单（csv 或 xlsx，支持微信和支付宝的导出格式），按吃饭、交通、购物、住房、娱乐等类别汇总这段时间的支出，列出花得最多的几类和几笔大额；退款会抵掉，转账红包和“不计收支”单独列出、不算进消费。当用户说「帮我看看这个月钱花哪了」「汇总一下我的微信账单」「支付宝账单按类别算一下」「上个月吃饭花了多少」并给出账单文件时使用。一次只处理一份账单，不合并多份、不处理银行账单、不做预算和月度对比、不给理财建议，不联网。
description_zh: 发一份手机支付 App 导出的账单给我，我按类别算出这段时间花了多少，列出花得最多的几类和几笔大额。退款会抵掉，转账红包、提现理财这些单独列，不算进消费。一次一份，不合并多个账单。计算在本地完成，汇总脚本不联网；不需要账号或 API Key，免费。
description_en: Send one bill exported from your mobile payment app and I total your spending by category, with the top categories and biggest purchases. Refunds are netted off, and transfers, red packets and non-spending items are listed separately. One file at a time, no merging. The script runs locally without network access; no account or API key, free.
examples_zh:
- "这是我上个月的账单，帮我看看钱都花哪了"
- "这份账单按类别汇总一下，吃饭花了多少？"
- "帮我列出这份账单里花得最多的几类和几笔大的，转给房东的也算上"
examples_en:
- "Here is last month's bill. Where did my money go?"
- "Total this bill by category. How much went on food?"
- "List my biggest categories and purchases, and count the transfer to my landlord."
version: 1.0.1
author: "Pongfi"
---

# 个人账单分类汇总

用户给一份账单文件，你告诉他**钱花在哪几类、哪几笔最大**。数字全部由脚本算，你不心算。

## 第一步：拿到账单

- 需要一份微信或支付宝导出的 .xlsx 或 .csv。用户还没导出，照 @references/bill-export.md 告诉他怎么导。
- 只有截图、PDF 时，请他导出表格版。不照着截图手工记数。
- **不要把账单原文打开贴进对话**（里面有账户名、订单号）。直接交给脚本读。

用户问账单安不安全时照实说：汇总脚本不联网、不存文件；你会看到它打印的汇总结果（长号码已打码），这部分和正常聊天一样经过模型。

## 第二步：汇总

```bash
python3 <本技能所在文件夹>/scripts/summary.py 账单.xlsx
```

- 只看某段时间：加 `--start 2026-11-01 --end 2026-11-30`。
- 用户说某笔转账其实是花掉的（房租、给装修师傅的钱）：加 `--include "对方名=住房"`，可以写多次。
- 想多看几笔大额：`--top 10`。
- 脚本报错时，把它给的原因用大白话转告用户。跑不了脚本就直说现在算不了，不要自己读几行估一个总数。

## 第三步：回复

照 @templates/reply.md 写。

- 第一句就是结论：总共花了多少、哪类最多。
- “认不出类别的商户”列给用户，问一句分别是什么。他回答后，在回复里把这几笔归过去说明即可；这次归类不会记住。
- 转账红包默认不算消费，要告诉用户金额，让他决定要不要算。

## 这个技能不做什么

| 用户要的 | 怎么说 |
|---|---|
| 微信、支付宝、银行卡合在一起算 | 这里一次只看一份；分别汇总可以，但不能直接相加（同一笔钱可能两边都记了） |
| 记住分类、和上个月比、设预算、出月报 | 不在这个技能里 |
| 理财、借贷、投资建议 | 不给 |

用户装了「多账户记账月报」技能时，上面前两类需求直接用那个。
