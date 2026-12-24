import pathlib
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
SCRIPTS = HERE.parents[1] / "pongfi-bill-summary" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(HERE)]
import billread as B  # noqa: E402
import gen_samples as G  # noqa: E402
import summary as S  # noqa: E402


def run(*args):
    return subprocess.run([sys.executable, "-B", str(SCRIPTS / "summary.py"), *map(str, args)],
                          capture_output=True, text=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def file(self, data, name="账单.csv"):
        p = self.dir / name
        p.write_bytes(data)
        return p

    def wx(self, rows, enc="utf-8-sig", name="账单.csv"):
        return self.file(G.csv_text(G.WX_PRE, G.WX_HEAD, rows).encode(enc), name)

    def ali(self, rows):
        return self.file(G.csv_text(G.ALI_PRE, G.ALI_HEAD, rows).encode("gb18030"))

    def total(self, path, **kw):
        source, records, bad = B.read_platform_bill(path)
        return S.summarize(records, **kw)


class Cells(unittest.TestCase):
    def test_money(self):
        for text, cents in [("¥1,234.50", 123450), ("￥8", 800), ("8.5元", 850), ("-3.10", -310), ("1.2E2", 12000), ("26.5", 2650)]:
            self.assertEqual(B.parse_money(text), cents, text)
        for text in ["", "abc", "/", "nan", "inf", "1e99"]:
            self.assertIsNone(B.parse_money(text), text)

    def test_time(self):
        for text in ["2026-11-01 12:00:00", "2026/11/1 12:00", "2026年11月1日", "20261101", "46327.5"]:
            t = B.parse_time(text)
            self.assertEqual((t.year, t.month, t.day), (2026, 11, 1), text)
        self.assertIsNone(B.parse_time("2026-13-40"))
        self.assertIsNone(B.parse_time("合计"))

    def test_mask(self):
        out = B.mask("卡6222 0000 1111 2222 手机13800000000 尾号(1234) a.b@example.com 138****9876")
        self.assertIn("****2222", out)
        self.assertIn("尾号(1234)", out)
        for secret in ["6222", "13800000000", "example.com", "138*"]:
            self.assertNotIn(secret, out)


class Wechat(Base):
    def test_sample_total(self):
        s = self.total(self.wx(G.WX_ROWS))
        self.assertEqual((s["支出"], s["消费笔数"]), (297230, 7))
        self.assertEqual(s["已在原单扣掉的退款"], 19000)
        self.assertEqual((s["转出"]["金额"], s["转出"]["笔数"]), (26600, 2))
        self.assertEqual(s["收入"]["金额"], 4500)
        self.assertEqual(s["内部"]["笔数"], 1)
        self.assertEqual(s["往期退款"], 0)

    def test_xlsx_same_as_csv(self):
        x = self.dir / "a.xlsx"
        G.write_xlsx(x, [*G.WX_PRE, G.WX_HEAD, *G.WX_ROWS])
        self.assertEqual(self.total(x)["支出"], 297230)

    def test_xlsx_shared_strings_and_serial_date(self):
        rows = [G.WX_HEAD[:8], [46327.5, "商户消费", "示例面馆", "面", "支出", 18.5, "零钱", "支付成功"]]
        strings, xml = [], ""
        for r, row in enumerate(rows, 1):
            cells = ""
            for c, v in enumerate(row):
                ref = "ABCDEFGH"[c] + str(r)
                if isinstance(v, str):
                    strings.append(v)
                    cells += f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>'
                else:
                    cells += f'<c r="{ref}"><v>{v}</v></c>'
            xml += f"<row>{cells}</row>"
        p = self.dir / "s.xlsx"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("xl/sharedStrings.xml", "<sst>" + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
            z.writestr("xl/worksheets/sheet1.xml", f"<worksheet><sheetData>{xml}</sheetData></worksheet>")
        s = self.total(p)
        self.assertEqual((s["支出"], s["起"].day), (1850, 1))

    def test_include_transfer(self):
        s = self.total(self.wx(G.WX_ROWS), includes=[("张房东", "住房")])
        self.assertEqual((s["支出"], s["转出"]["金额"]), (317230, 6600))
        self.assertEqual(s["没用上"], [])

    def test_include_missing_name(self):
        s = self.total(self.wx(G.WX_ROWS), includes=[("赵六", "住房")])
        self.assertEqual(s["没用上"], ["赵六"])

    def test_orphan_refund_offsets(self):
        s = self.total(self.wx([G.wx(2, "商户消费", "示例面馆", "面", "支出", 50),
                                G.wx(3, "某某超市-退款", "某某超市", "/", "收入", 20, status="已退款￥20.00", n=2)]))
        self.assertEqual((s["支出"], s["往期退款"], s["收入"]["笔数"]), (3000, 2000, 0))

    def test_full_refund_without_refund_row(self):
        s = self.total(self.wx([G.wx(2, "商户消费", "示例面馆", "面", "支出", 50, status="已全额退款")]))
        self.assertEqual(s["支出"], 0)

    def test_transfer_returned(self):
        s = self.total(self.wx([G.wx(2, "转账", "李四", "/", "支出", 50, status="对方已退还"),
                                G.wx(3, "转账-退款", "李四", "/", "收入", 50, status="已全额退款", n=2)]))
        self.assertEqual((s["支出"], s["转出"]["金额"], s["往期退款"]), (0, 0, 0))

    def test_same_refund_not_counted_twice(self):
        rows = [G.wx(2, "商户消费", "店", "a", "支出", 100, status="已退款(￥30.00)"),
                G.wx(3, "商户消费", "店", "b", "支出", 100, n=2),
                G.wx(4, "店-退款", "店", "/", "收入", 30, status="已退款￥30.00", n=3)]
        self.assertEqual(self.total(self.wx(rows))["支出"], 17000)

    def test_gbk_wechat(self):
        self.assertEqual(self.total(self.wx(G.WX_ROWS, enc="gb18030"))["支出"], 297230)

    def test_utf16_tab(self):
        text = G.csv_text(G.WX_PRE, G.WX_HEAD, G.WX_ROWS).replace(",", "\t")
        self.assertEqual(self.total(self.file(text.encode("utf-16")))["支出"], 297230)

    def test_date_range(self):
        s = self.total(self.wx(G.WX_ROWS), start=S.parse_day("2026-11-02"), end=S.parse_day("2026-11-03"))
        self.assertEqual((s["支出"], s["记录数"]), (4450, 2))


class Alipay(Base):
    def test_sample_total(self):
        s = self.total(self.ali(G.ALI_ROWS))
        self.assertEqual((s["支出"], s["消费笔数"]), (19240, 4))
        self.assertEqual(s["内部"]["笔数"], 2)
        self.assertEqual(s["收入"]["笔数"], 0)

    def test_partial_refund(self):
        rows = [G.ali(2, "日用百货", "店", "货", "支出", 100, order="2026110200000000000001"),
                G.ali(3, "退款", "店", "退款-货", "不计收支", 40, status="退款成功", order="2026110200000000000001_X", n=2)]
        self.assertEqual(self.total(self.ali(rows))["支出"], 6000)

    def test_closed(self):
        rows = [G.ali(2, "日用百货", "店", "货", "支出", 100, status="交易关闭")]
        s = self.total(self.ali(rows))
        self.assertEqual((s["支出"], s["关闭"]), (0, 1))

    def test_closed_with_refund_is_zero(self):
        rows = [G.ali(2, "日用百货", "店", "货", "支出", 100, status="交易关闭", order="2026110200000000000001"),
                G.ali(3, "退款", "店", "退款-货", "不计收支", 100, status="退款成功", order="2026110200000000000001_X", n=2)]
        s = self.total(self.ali(rows))
        self.assertEqual((s["支出"], s["往期退款"]), (0, 0))

    def test_transfer_not_spending(self):
        s = self.total(self.ali([G.ali(2, "转账红包", "李四", "转账", "支出", 100)]))
        self.assertEqual((s["支出"], s["转出"]["金额"]), (0, 10000))


class Bad(Base):
    def check(self, path, word):
        r = run(path)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(word, r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_empty(self):
        self.check(self.file(b""), "空的")
        self.check(self.file(b"  \n\n"), "空的")

    def test_missing(self):
        self.check(self.dir / "没有.csv", "找不到")

    def test_garbage(self):
        self.check(self.file(bytes(range(256)) * 20), "")

    def test_nul(self):
        self.check(self.file(b"\x00\x00abc\x00"), "编码")

    def test_wrong_table(self):
        self.check(self.file("姓名,分数\n张三,90\n".encode()), "没认出")

    def test_bank_rejected(self):
        self.check(self.file("交易日期,摘要,支出,收入,余额\n2026-11-01,消费,1,,2\n".encode("gb18030")), "没认出")

    def test_header_only(self):
        self.check(self.wx([]), "没有一条")

    def test_pdf_xls(self):
        self.check(self.file(b"%PDF-1.7 xx", "a.pdf"), "PDF")
        self.check(self.file(b"\xd0\xcf\x11\xe0xxxx", "a.xls"), "另存")

    def test_broken_xlsx_and_zip(self):
        self.check(self.file(b"PK\x03\x04broken", "a.xlsx"), "坏的")
        p = self.dir / "z.zip"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("账单.csv", "x")
        self.check(p, "解压")

    def test_dtd_refused(self):
        p = self.dir / "d.xlsx"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("xl/worksheets/sheet1.xml", '<!DOCTYPE a [<!ENTITY b "c">]><worksheet/>')
        self.check(p, "不正常")

    def test_two_files(self):
        p = self.wx(G.WX_ROWS)
        self.assertEqual(run(p, p).returncode, 2)

    def test_bad_args(self):
        p = self.wx(G.WX_ROWS)
        self.assertEqual(run(p, "--include", "没有等号").returncode, 2)
        self.assertEqual(run(p, "--start", "昨天").returncode, 2)

    def test_bad_rows_counted_footer_ignored(self):
        rows = [G.wx(2, "商户消费", "店", "a", "支出", 10), ["坏时间", "商户消费", "店", "a", "支出", "¥1", "零钱"], ["以上为全部记录"]]
        r = run(self.wx(rows))
        self.assertEqual(r.returncode, 0)
        self.assertIn("有 1 行", r.stdout)


class Output(Base):
    def test_ok_and_no_long_numbers(self):
        rows = [G.wx(2, "商户消费", "收款13800000000", "卡6222000011112222", "支出", 10)]
        r = run(self.wx(rows))
        self.assertEqual(r.returncode, 0)
        for secret in ["13800000000", "6222000011112222", "4200000002", "张三"]:
            self.assertNotIn(secret, r.stdout)

    def test_empty_range(self):
        r = run(self.wx(G.WX_ROWS), "--start", "2030-01-01")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "这段时间里没有记录。"))

    def test_writes_no_files(self):
        p = self.wx(G.WX_ROWS)
        before = sorted(self.dir.iterdir())
        run(p)
        self.assertEqual(sorted(self.dir.iterdir()), before)

    def test_very_long(self):
        rows = [G.wx(1 + i % 28, "商户消费", "示例面馆", "面" * 50, "支出", 1, n=i) for i in range(30000)]
        t = time.time()
        r = run(self.wx(rows))
        self.assertIn("30,000.00", r.stdout)
        self.assertLess(time.time() - t, 20)


if __name__ == "__main__":
    unittest.main()
