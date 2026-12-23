import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "voiceover-misread-check/scripts"))
import compare as C
def kinds(a, b): return [(x["类型"], x["要紧"]) for x in C.compare(a, b)["差别"]]
class T(unittest.TestCase):
    def test_same(self): self.assertEqual(kinds("你好，今天吃什么？", "你好今天吃什么"), [])
    def test_wrong_char(self):
        r = C.compare("结果发现，它加的。", "结果发现它假的")["差别"]
        self.assertEqual(len(r), 1); self.assertIn("【加】", r[0]["原稿"]); self.assertIn("【假】", r[0]["听到"])
    def test_spelling_only(self): self.assertEqual(kinds("他慢慢地做得很好", "她慢慢的作的很好"), [])
    def test_numbers_equal(self):
        for a, b in [("要一百六十八块", "要168块"), ("两万七个赞", "27000个赞"), ("2.7万个赞", "两万七个赞"), ("二零二六年", "2026年"), ("百分之三十", "30%"), ("三百五", "350"), ("三百零五", "305"), ("十一倍", "11倍"), ("一万零五百", "10,500"), ("三点五倍", "3.5倍"), ("两个半小时", "2个半小时"), ("一千二", "1200"), ("1亿", "一亿")]:
            self.assertEqual(kinds(a, b), [], (a, b))
    def test_number_wrong(self): self.assertEqual(kinds("我这儿要168块钱", "我这儿要一百八十六块钱"), [("对不上", ["数字"])])
    def test_lost_not(self): self.assertEqual(kinds("这个东西你千万不要买", "这个东西你千万要买"), [("漏念", ["否定词"])])
    def test_lost_place(self):
        r = C.compare("讲给老板听的，不是讲给你听的。", "讲给老板听的,是讲给你听的")["差别"][0]; self.assertTrue(r["原稿"].endswith("【不】是讲给你听的")); self.assertTrue(r["听到"].endswith("【少】是讲给你听的"))
    def test_lost_sentence(self): self.assertEqual(kinds("先关火。再等三分钟让它自己凉。最后装盘。", "先关火最后装盘"), [("漏念一句", ["数字"])])
    def test_lost_sentence_next_to_typo(self):
        r = C.compare("它不结巴，也不嫌累，可它会念错，还念得特别自信。有一回", "她不结巴,也不闲累,有一回")["差别"]
        self.assertEqual([x["类型"] for x in r], ["对不上", "漏念一句"]); self.assertIn("可它会念错", r[1]["原稿"])
    def test_rough_time(self):
        for end, want in [("00:00:20,000", True), ("00:00:03,000", False)]:
            text, times = C.read_transcript(f"1\n00:00:00,000 --> {end}\n结果发现它假的\n"); self.assertEqual(C.compare("结果发现它加的", text, times)["差别"][0]["时间是估的"], want)
    def test_repeat(self): self.assertEqual(kinds("今天教你做豆浆", "今天教你教你做豆浆")[0][0], "念重了")
    def test_filler(self):
        r = C.compare("今天教你做豆浆", "嗯今天教你做豆浆"); self.assertEqual((r["差别"], r["语气词"]), ([], 1))
    def test_english(self): self.assertEqual(kinds("打开 DeepSeek 就行", "打开deep sick就行")[0][1], ["英文或产品名"])
    def test_script_cleaning(self):
        t = C.clean_script("# 标题\n说明文字\n## 口播稿（约 30 秒）\n**开头**\n你好。/ 再见。\n（画面：一只手）\n【待补：店名】\n### 小节\n继续\n## 标题和简介\n不念")
        self.assertNotIn("标题", t); self.assertNotIn("画面", t); self.assertNotIn("待补", t); self.assertNotIn("不念", t); self.assertIn("继续", t)
    def test_plain_script(self): self.assertEqual(C.clean_script("你好（真的）。"), "你好（真的）。")
    def test_srt_time(self):
        text, times = C.read_transcript("1\n00:00:01,000 --> 00:00:03,000\n结果发现\n\n2\n00:01:05,500 --> 00:01:07,500\n它假的\n")
        self.assertEqual(text, "结果发现\n它假的"); self.assertEqual(len(text), len(times) - 1)
        r = C.compare("结果发现它加的", text, times)["差别"][0]; self.assertTrue(65 <= r["时间"] <= 67.5)
    def test_vtt_without_hours(self): self.assertEqual(C.read_transcript("WEBVTT\n\n00:01.000 --> 00:02.000\n<b>你好</b>\n")[0], "你好")
    def test_srt_number_line_is_text(self): self.assertEqual(C.read_transcript("1\n00:00:01,000 --> 00:00:02,000\n168\n")[0], "168")
    def test_empty(self):
        with self.assertRaises(ValueError): C.compare("", "你好")
    def test_odd_numbers_do_not_crash(self):
        for s in ["万一下雨", "七八百", "十分好", "一一对应", "百度", "千万别", "亿万", "点点", "百分之百", "五六个", "0.5%", "万"]: self.assertEqual(kinds(s + "好", s + "好"), [], s)
if __name__ == "__main__": unittest.main()
