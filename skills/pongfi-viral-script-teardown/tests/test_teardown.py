import importlib.util, io, json, pathlib, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "teardown.py"
spec = importlib.util.spec_from_file_location("teardown", SCRIPT); T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)


def run(text, **kw):
    return T.analyse(text, **kw)


def words(xs):
    return [x["词"] for x in xs]


class Counting(unittest.TestCase):
    def test_units_cjk_digits_english(self):
        self.assertEqual(T.count_units("你好123"), 5)
        self.assertEqual(T.count_units("用 ChatGPT 写"), 4)
        self.assertEqual(T.count_units("，。！？  "), 0)

    def test_full_width_digits_and_letters(self):
        r = run("你看这１２３个ＡＩ工具。")
        self.assertEqual(r["总览"]["字数"], run("你看这123个AI工具。")["总览"]["字数"])
        self.assertIn("123个", words(r["数字"]))

    def test_duration_from_rate(self):
        r = run("你" * 270 + "。")
        self.assertEqual(r["总览"]["时长秒"], 60.0)
        self.assertEqual(run("你" * 270 + "。", per_minute=135)["总览"]["时长秒"], 120.0)

    def test_bad_rate(self):
        with self.assertRaises(ValueError): run("你好。", per_minute=0)

    def test_empty(self):
        for s in ["", "   \n\n", "#话题 #标签", "标题：只有标题\n点赞：1万"]:
            with self.assertRaises(ValueError): run(s)


class Opening(unittest.TestCase):
    def test_first_three_seconds_cut(self):
        text = "一二三四五六七八九十一二三四五六七八九十。"  # 20 字，每秒 4.5 字
        r = run(text)
        self.assertEqual(T.count_units(r["前3秒"]["文字"]), 14)

    def test_flags(self):
        r = run("你知道吗？三个办法。" + "后面的话很长很长。" * 20)
        self.assertTrue(r["前3秒"]["有你"]); self.assertTrue(r["前3秒"]["有问句"])
        self.assertTrue(r["前15秒"]["有数字"]); self.assertFalse(r["前3秒"]["有转折"])

    def test_no_you(self):
        self.assertFalse(run("今天说一件事。很重要。")["前3秒"]["有你"])


class Timestamps(unittest.TestCase):
    def test_srt(self):
        srt = "1\n00:00:00,000 --> 00:00:02,000\n你好\n\n2\n00:00:05,000 --> 00:00:07,500\n第二句话\n"
        r = run(srt)
        self.assertTrue(r["总览"]["有时间戳"]); self.assertEqual(r["总览"]["时长秒"], 7.5)
        self.assertEqual([s["开始秒"] for s in r["逐句"]], [0.0, 5.0])

    def test_leading_stamps(self):
        r = run("[00:00] 你先别划走\n[00:04] 我说个事\n00:09 就一句\n")
        self.assertTrue(r["总览"]["有时间戳"]); self.assertEqual(r["逐句"][2]["开始秒"], 9.0)
        self.assertNotIn("00", "".join(s["文字"] for s in r["逐句"]))

    def test_speaker_stamp_line(self):
        r = run("说话人1 00:00\n你好啊\n说话人1 00:06\n再见\n")
        self.assertEqual([s["开始秒"] for s in r["逐句"]], [0.0, 6.0])

    def test_one_clock_time_is_content_not_stamp(self):
        r = run("10:30 开会别迟到。你记住了。")
        self.assertFalse(r["总览"]["有时间戳"]); self.assertIn("10", r["逐句"][0]["文字"])

    def test_late_start_rebased(self):
        r = run("[01:00] 你好\n[01:03] 再见\n")
        self.assertEqual(r["逐句"][1]["开始秒"], 3.0); self.assertTrue(any("当 0 秒" in x for x in r["提醒"]))

    def test_backwards_stamps_fall_back(self):
        r = run("[00:09] 你好\n[00:03] 再见\n")
        self.assertFalse(r["总览"]["有时间戳"]); self.assertTrue(any("不全" in x for x in r["提醒"]))


class Sentences(unittest.TestCase):
    def test_question_marks(self):
        r = run("这样行吗。你说呢！真的?不是。")
        self.assertEqual([s["问句"] for s in r["逐句"]], [True, True, True, False])

    def test_no_punctuation_split_on_spaces(self):
        r = run("今天教你一个办法 你肯定用得上 很多人都不知道 其实微信里面有个设置 打开以后 聊天记录就不会丢了 是不是很方便")
        self.assertGreater(r["总览"]["句数"], 5)
        self.assertTrue(any("没有标点" in x for x in r["提醒"]))
        self.assertTrue(r["逐句"][-1]["问句"])

    def test_spaces_around_english_not_split(self):
        r = run("我用 AI 做了个网页，你也能做。")
        self.assertEqual(r["总览"]["句数"], 1)

    def test_length_buckets(self):
        r = run("短句。" + "这是一个九到十五字的中等句子。" + "这" * 30 + "。")
        d = r["句子长短"]["分布"]
        self.assertEqual((d["8 字以内"], d["9–15 字"], d["超过 22 字"]), (1, 1, 1))

    def test_long_input(self):
        r = run("你今天学会了一个新办法。" * 600)
        self.assertEqual(r["总览"]["句数"], 600); self.assertTrue(any("10 分钟" in x for x in r["提醒"]))
        self.assertEqual(r["节奏"]["每格秒数"], 30)

    def test_very_short_warns(self):
        self.assertTrue(any("不像一条完整" in x for x in run("你好。")["提醒"]))


class Numbers(unittest.TestCase):
    def test_found(self):
        got = words(run("涨了1.2万，3w播放，５k赞，三步搞定，第一，百分之三十，两千块，十万人看过，八成的人，半年。")["数字"])
        for x in ["1.2万", "3w", "5k", "三步", "第一", "百分之三十", "两千块", "十万人", "八成", "半年"]:
            self.assertIn(x, got, x)

    def test_not_numbers(self):
        got = words(run("千万别这样。一点都不难。一下就好。十分重要。万一呢。一起来。")["数字"])
        self.assertEqual(got, [])


class Words(unittest.TestCase):
    def test_you_and_me(self):
        r = run("我跟你说。你们都听好。您好。我们走。")
        self.assertEqual(r["你"]["次数"], 3); self.assertEqual(r["我"]["次数"], 2); self.assertEqual(r["你"]["第一次句"], 1)

    def test_markers(self):
        r = run("第一种，先问。但是不行。比如这个。所以记住。第一句就是废话。")
        m = {k: words(v) for k, v in r["段落信号"].items()}
        self.assertEqual(m["列点"], ["第一种"]); self.assertIn("但是", m["转折"]); self.assertIn("比如", m["举例"])
        self.assertIn("所以", m["收束"])

    def test_feeling_skips_sun(self):
        self.assertEqual(words(run("太阳出来了。太难了！")["情绪"]), ["太", "！"])


class Ending(unittest.TestCase):
    def test_cta_at_end(self):
        r = run("你好。" * 30 + "记得收藏，评论区告诉我。")
        kinds = {x["类型"] for x in r["结尾"]["引导"]}
        self.assertEqual(kinds, {"要收藏", "要评论"}); self.assertEqual(r["结尾"]["中途引导"], [])

    def test_cta_in_middle(self):
        r = run("先点个关注。" + "你好。" * 40)
        self.assertEqual(r["结尾"]["引导"], []); self.assertEqual(r["结尾"]["中途引导"][0]["类型"], "要关注")

    def test_no_cta(self):
        self.assertEqual(run("你好。再见。")["结尾"]["引导"], [])


class Cleaning(unittest.TestCase):
    def test_tags_links_notes_removed(self):
        r = run("你好（画面：电脑屏幕）[音乐]我来了 @某人 https://x.cn/a 😀\n#AI #工具")
        self.assertEqual(r["逐句"][0]["文字"].replace(" ", ""), "你好我来了")
        self.assertEqual(set(r["提醒"][-1].split("：")[1].rstrip("。").split("、")),
                         {"话题标签 2 处", "@ 1 处", "链接 1 处", "画面和音效备注 2 处", "表情 1 处"})

    def test_ordinary_brackets_kept(self):
        self.assertIn("（真的）", run("你试试（真的）。")["逐句"][0]["文字"])

    def test_metadata_lines(self):
        r = run("标题：别这样\n点赞：3.2万\n你好。")
        self.assertEqual(r["总览"]["资料"], {"标题": "别这样", "点赞": "3.2万"}); self.assertEqual(r["总览"]["字数"], 2)

    def test_many_scripts_warned(self):
        r = run("=== 第1条 ===\n你好。\n=== 第2条 ===\n再见。")
        self.assertTrue(any("不止一条" in x for x in r["提醒"]))

    def test_gb18030_file(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "a.txt"; f.write_bytes("你好，世界。".encode("gb18030"))
            self.assertEqual(T.read_file(str(f)), "你好，世界。")


class Cli(unittest.TestCase):
    def call(self, text, *args):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "a.txt"; f.write_text(text, encoding="utf-8")
            return subprocess.run([sys.executable, "-B", str(SCRIPT), str(f), *args], capture_output=True, text=True)

    def test_text_output(self):
        p = self.call("你知道吗？三个办法。记得收藏。")
        self.assertEqual(p.returncode, 0); self.assertIn("前 3 秒", p.stdout); self.assertIn("逐句", p.stdout)

    def test_json(self):
        p = self.call("你知道吗？", "--json")
        self.assertEqual(json.loads(p.stdout)["总览"]["句数"], 1)

    def test_empty_exit_2(self):
        p = self.call("   ")
        self.assertEqual(p.returncode, 2); self.assertIn("没有找到", p.stderr)

    def test_bad_args(self):
        self.assertNotEqual(self.call("你好。", "--per-minute", "0").returncode, 0)

    def test_sample_file(self):
        p = subprocess.run([sys.executable, "-B", str(SCRIPT), str(HERE / "样例-爆款稿.txt"), "--json"], capture_output=True, text=True)
        r = json.loads(p.stdout)
        self.assertEqual(r["总览"]["资料"]["标题"], "别再让 AI 帮你写周报了")
        self.assertEqual({x["类型"] for x in r["结尾"]["引导"]}, {"要评论", "要收藏"})


if __name__ == "__main__":
    unittest.main()
