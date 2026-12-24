"""生成假账单样例（人名、商户、金额全是编的）。运行：python3 gen_samples.py"""
import pathlib
import zipfile
from xml.sax.saxutils import escape

HERE = pathlib.Path(__file__).resolve().parent

WX_PRE = [["微信支付账单明细"], ["微信昵称：[张三]"], ["起始时间：[2026-11-01 00:00:00] 终止时间：[2026-11-30 23:59:59]"],
          ["导出类型：[全部]"], [], ["注："], ["1. 本文件是编出来的示例"], [],
          ["----------------------微信支付账单明细列表--------------------"]]
WX_HEAD = ["交易时间", "交易类型", "交易对方", "商品", "收/支", "金额(元)", "支付方式", "当前状态", "交易单号", "商户单号", "备注"]


def wx(day, typ, peer, item, direction, amount, pay="零钱", status="支付成功", n=0):
    return [f"2026-11-{day:02d} 12:{n % 60:02d}:00", typ, peer, item, direction, f"¥{amount:.2f}", pay, status,
            f"42000000{day:02d}{n:010d}", f"MC{day:02d}{n:08d}", "/"]


WX_ROWS = [
    wx(1, "商户消费", "某某公寓", "11月房租", "支出", 2500, "示例银行储蓄卡(1234)", n=1),
    wx(2, "扫二维码付款", "示例面馆", "收款方备注:二维码收款", "支出", 18, n=2),
    wx(3, "商户消费", "美团外卖", "示例盖饭", "支出", 26.5, n=3),
    wx(4, "商户消费", "滴滴出行", "快车订单", "支出", 32, n=4),
    wx(5, "商户消费", "某某超市", "日用品", "支出", 156.8, "示例银行储蓄卡(1234)", n=5),
    wx(6, "商户消费", "示例电影院", "电影票", "支出", 90, status="已全额退款", n=6),
    wx(6, "示例电影院-退款", "示例电影院", "/", "收入", 90, status="已全额退款", n=7),
    wx(8, "商户消费", "示例服饰旗舰店", "外套", "支出", 300, status="已退款(￥100.00)", n=8),
    wx(9, "示例服饰旗舰店-退款", "示例服饰旗舰店", "/", "收入", 100, status="已退款￥100.00", n=9),
    wx(10, "转账", "张房东", "转账备注:微信转账", "支出", 200, status="对方已收钱", n=10),
    wx(11, "微信红包（单发）", "李四", "/", "支出", 66, status="支付成功", n=11),
    wx(12, "零钱提现", "示例银行(1234)", "/", "/", 500, "示例银行储蓄卡(1234)", "提现已到账", n=12),
    wx(15, "二维码收款", "王五", "收款方备注:二维码收款", "收入", 45, status="已收钱", n=13),
    wx(18, "扫二维码付款", "阿强小铺", "收款方备注:二维码收款", "支出", 39, n=14),
]

ALI_PRE = [["------------------------------------------------------------------------------------"], ["导出信息："],
           ["姓名：张三"], ["支付宝账户：138****0000"], ["起始时间：[2026-11-01 00:00:00]    终止时间：[2026-11-30 23:59:59]"],
           ["共8笔记录"], ["特别提示：本文件是编出来的示例"], [],
           ["------------------------支付宝支付科技有限公司  电子客户回单------------------------"]]
ALI_HEAD = ["交易时间", "交易分类", "交易对方", "对方账号", "商品说明", "收/支", "金额", "收/付款方式", "交易状态", "交易订单号", "商家订单号", "备注", ""]


def ali(day, cat, peer, item, direction, amount, pay="花呗", status="交易成功", order="", n=0):
    order = order or f"20261100{day:02d}{n:012d}"
    return [f"2026-11-{day:02d} 09:{n % 60:02d}:00", cat, peer, "abc***@example.com", item, direction, f"{amount:.2f}", pay, status,
            order + "\t", f"T{day:02d}{n:010d}\t", "", ""]


ALI_ROWS = [
    ali(2, "餐饮美食", "示例早点铺", "早餐", "支出", 8.5, n=1),
    ali(3, "交通出行", "示例地铁", "地铁乘车", "支出", 4, n=2),
    ali(5, "日用百货", "某某超市", "纸巾等", "支出", 59.9, "示例银行储蓄卡(1234)", n=3),
    ali(7, "充值缴费", "示例电力", "11月电费", "支出", 120, n=4),
    ali(9, "数码电器", "示例数码专营店", "耳机", "支出", 199, order="2026110900000000000099", n=5),
    ali(12, "退款", "示例数码专营店", "退款-耳机", "不计收支", 199, status="退款成功", order="2026110900000000000099_R1", n=6),
    ali(15, "信用借还", "花呗", "花呗主动还款", "不计收支", 800, "示例银行储蓄卡(1234)", "还款成功", n=7),
    ali(20, "投资理财", "余额宝", "余额宝-单次转入", "不计收支", 1000, "示例银行储蓄卡(1234)", n=8),
]


def csv_text(pre, head, rows):
    return "\r\n".join(",".join(r) for r in [*pre, head, *rows]) + "\r\n"


def write_xlsx(path, rows):
    def col(i):
        return "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[i]
    body = "".join(
        f'<row r="{r}">' + "".join(f'<c r="{col(c)}{r}" t="inlineStr"><is><t>{escape(v)}</t></is></c>'
                                   for c, v in enumerate(row) if v != "") + "</row>"
        for r, row in enumerate(rows, 1))
    sheet = ('<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             f"<sheetData>{body}</sheetData></worksheet>")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", sheet)


if __name__ == "__main__":
    (HERE / "样例-微信账单.csv").write_bytes(csv_text(WX_PRE, WX_HEAD, WX_ROWS).encode("utf-8-sig"))
    (HERE / "样例-支付宝账单.csv").write_bytes(csv_text(ALI_PRE, ALI_HEAD, ALI_ROWS).encode("gb18030"))
    write_xlsx(HERE / "样例-微信账单.xlsx", [*WX_PRE, WX_HEAD, *WX_ROWS])
