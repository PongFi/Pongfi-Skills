import importlib.util
import io
import pathlib
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

sys.dont_write_bytecode = True
S = pathlib.Path(__file__).resolve().parents[2] / "pongfi-geo-content-check" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check", S)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

GOOD = """# 阿梨手作茶
阿梨手作茶是成都玉林的一家手作奶茶店，2019 年开业，人均 18 元。
地址：成都市武侯区玉林西路 23 号
营业时间：周一至周日 10:00-22:30
## 和一般奶茶店有什么不一样？
茶底每 4 小时现煮一次，不用茶粉。
适合不爱太甜的人。
能带宠物吗？
可以，门口有 2 张户外桌。
"""
HOLLOW = "我们是一家用心做茶的小店，坚持匠心品质，只为给你一杯最好喝的奶茶。具体价格私信，菜单见图。"


def run(text, names=(), place=()):
    return C.check(text, list(names), list(place))


class Hard(unittest.TestCase):
    def test_good_text_has_everything(self):
        r = run(GOOD, ["阿梨手作茶"])
        self.assertEqual(r["到位"], 7)
        self.assertIn("人均 18 元", r["价格"])
        self.assertIn("10:00-22:30", r["时间"])
        self.assertIn("玉林西路 23 号", r["地点"])
        self.assertTrue(r["开头有店名"])

    def test_hollow_text(self):
        r = run(HOLLOW, ["阿梨手作茶"])
        self.assertEqual(r["价格"], [])
        self.assertFalse(r["硬信息"]["地点"])
        self.assertIn("用心", r["空话"])
        self.assertIn("最好", r["绝对化"])
        self.assertIn("私信", r["藏起来的信息"])
        self.assertIn("见图", r["藏起来的信息"])
        self.assertFalse(r["开头有店名"])
        self.assertEqual(r["离开上下文看不懂数"], 1)

    def test_fullwidth_digits_and_colon(self):
        r = run("人均１８元，营业１０：００－２２：００。")
        self.assertTrue(r["价格"])
        self.assertTrue(r["时间"])

    def test_price_formats(self):
        for t in ("¥88 起", "￥15-25", "88元/次", "单次精洗 88 元起", "课程 2,400 元", "十五元一杯", "人均：60"):
            self.assertTrue(run(t)["价格"], t)

    def test_not_price(self):
        self.assertEqual(run("这是一块很好吃的蛋糕。")["价格"], [])

    def test_chinese_numerals_fact(self):
        r = run("开了八年，现在有两家店。")
        self.assertIn("八年", r["具体数字"])
        self.assertIn("两家", r["具体数字"])

    def test_single_yi_is_not_fact(self):
        self.assertEqual(run("一家人一起来，一年四季都好喝。")["具体数字"], [])

    def test_vague_numbers(self):
        r = run("多年经验，服务过上千位客户，有十几种口味。")
        self.assertIn("多年", r["含糊数量"])
        self.assertIn("上千", r["含糊数量"])
        self.assertIn("十几", r["含糊数量"])

    def test_price_not_double_counted_as_fact(self):
        r = run("人均 18 元。")
        self.assertEqual(r["具体数字"], [])

    def test_area_stopwords(self):
        r = run("我们小区门口的超市旁边，很多城市都有。")
        self.assertEqual(r["地点"], [])

    def test_city_without_suffix(self):
        self.assertIn("杭州", run("山野洗车在杭州滨江。")["地点"])

    def test_place_hint(self):
        self.assertIn("玉林", run("就在玉林这边。", place=["玉林"])["地点"])

    def test_online(self):
        r = run("淘宝店和小程序都能买，全国包邮。")
        self.assertTrue(r["硬信息"]["地点"])

    def test_qa_next_line(self):
        r = run("能停车吗？\n能，地下 B2 免费停 2 小时。")
        self.assertEqual((r["问句数"], r["有回答的问句"]), (1, 1))

    def test_qa_inline(self):
        r = run("Q：要预约吗？A：周末建议提前一天约。")
        self.assertEqual(r["有回答的问句"], 1)

    def test_question_without_answer(self):
        r = run("你还在为找不到好喝的奶茶烦恼吗？\n来试试吧？")
        self.assertEqual(r["有回答的问句"], 0)
        self.assertFalse(r["硬信息"]["问答"])

    def test_table_counts_as_compare(self):
        r = run("| 项目 | 我们 |\n|---|---|\n| 茶底 | 现煮 |")
        self.assertEqual(r["表格行"], 2)
        self.assertTrue(r["硬信息"]["对比"])


class Style(unittest.TestCase):
    def test_zuihao_advice_not_absolute(self):
        self.assertEqual(run("周末人多，最好提前预约。")["绝对化"], {})

    def test_diyi_ci_not_absolute(self):
        self.assertEqual(run("第一次来可以点招牌。")["绝对化"], {})
        self.assertIn("第一", run("销量全市第一。")["绝对化"])

    def test_hollow_no_double_count(self):
        r = run("高品质。")
        self.assertEqual(r["空话数"], 1)
        self.assertIn("高品质", r["空话"])

    def test_long_paragraph_and_sentence(self):
        long = "阿梨手作茶" + "的茶底是现煮的" * 30
        r = run(long, ["阿梨手作茶"])
        self.assertEqual(len(r["长段落"]), 1)
        self.assertEqual(r["长句数"], 1)

    def test_pronoun_with_name_is_fine(self):
        r = run("我们阿梨手作茶的茶底每天现煮，不用茶粉，也不加奶精。", ["阿梨手作茶"])
        self.assertEqual(r["离开上下文看不懂数"], 0)

    def test_short_pronoun_line_ignored(self):
        self.assertEqual(run("我们欢迎你。")["离开上下文看不懂数"], 0)

    def test_date(self):
        self.assertTrue(run("2019 年开业。")["日期"])
        self.assertFalse(run("开了很久。")["日期"])

    def test_emoji_and_tags(self):
        r = run("好喝🍵🍵 #成都奶茶 #玉林")
        self.assertEqual(r["表情"], 2)
        self.assertEqual(len(r["话题标签"]), 2)


class Edge(unittest.TestCase):
    def test_empty(self):
        with self.assertRaises(ValueError):
            run("")
        with self.assertRaises(ValueError):
            run(" \n\n\t ")

    def test_too_short(self):
        self.assertTrue(run("好喝的奶茶。")["太短"])

    def test_very_long_input(self):
        r = run(GOOD * 400, ["阿梨手作茶"])
        self.assertEqual(r["到位"], 7)
        self.assertLessEqual(len(r["问句"]), 8)

    def test_crlf(self):
        r = run(GOOD.replace("\n", "\r\n"), ["阿梨手作茶"])
        self.assertEqual(r["到位"], 7)

    def test_no_name_given(self):
        r = run(GOOD)
        self.assertIsNone(r["开头有店名"])
        self.assertIsNone(r["店名出现次数"])

    def test_split_names(self):
        self.assertEqual(C.split_names("阿梨手作茶｜阿梨茶|A"), ["阿梨手作茶", "阿梨茶"])


class Cli(unittest.TestCase):
    def call(self, data, *args):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "a.txt"
            f.write_bytes(data)
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = C.main([str(f), *args])
            return code, out.getvalue(), err.getvalue()

    def test_text_output(self):
        code, out, _ = self.call(GOOD.encode(), "--name", "阿梨手作茶")
        self.assertEqual(code, 0)
        self.assertIn("硬信息：7/7", out)
        self.assertNotIn("脚本", out)

    def test_gbk_file(self):
        code, out, _ = self.call(HOLLOW.encode("gb18030"), "--json")
        self.assertEqual(code, 0)
        self.assertIn("空话", out)

    def test_empty_file(self):
        code, _, err = self.call(b"")
        self.assertEqual(code, 2)
        self.assertIn("空的", err)

    def test_missing_file(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(C.main(["/没有这个文件.txt"]), 2)


if __name__ == "__main__":
    unittest.main()
