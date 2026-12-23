import pathlib, subprocess, sys, tempfile, time, unittest
sys.dont_write_bytecode = True
SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "pongfi-ai-tone-check" / "scripts" / "scan.py"
sys.path.insert(0, str(SCRIPT.parent))
import scan as S


def cats(text, **kw):
    r = S.scan(text, **kw)
    return [h["类"] for f in r["逐句"] for h in f["问题"]] + [w["类"] for w in r["整篇"]]


class Sentences(unittest.TestCase):
    def test_empty(self):
        r = S.scan("")
        self.assertEqual((r["句数"], r["逐句"], r["整篇"]), (0, [], []))
        self.assertEqual(S.render(r), "没有找到要检查的文字。")

    def test_only_blank_and_punct(self): self.assertEqual(S.scan("\n\n。。！\n  \n")["句数"], 0)

    def test_split_and_positions(self):
        u = S.split_units("第一句。第二句！\n\n第三句？第四句")
        self.assertEqual([(x["段"], x["句"]) for x in u], [(1, 1), (1, 2), (2, 1), (2, 2)])

    def test_markdown_marks_removed(self):
        u = S.split_units("## 标题\n- **要点**：内容\n> 引用的话")
        self.assertEqual([x["原文"] for x in u], ["标题", "要点：内容", "引用的话"])

    def test_windows_newlines(self): self.assertEqual(len(S.split_units("一句。\r\n二句。\r三句。")), 3)

    def test_count_chars(self): self.assertEqual(S.count_chars("我用 GPT 写了 3.5 篇"), 7)


class Rules(unittest.TestCase):
    def test_big_words(self): self.assertIn("套话大词", cats("用 AI 赋能门店，打通底层逻辑。"))
    def test_open_only_at_start(self):
        self.assertIn("空架子开头", cats("在 AI 飞速发展的今天，我们要学习。"))
        self.assertIn("空架子开头", cats("随着短视频的普及，开店更难了。"))
        self.assertNotIn("空架子开头", cats("我是在今天才知道的。"))
    def test_open_alternatives_anchored(self):
        self.assertIn("空架子开头", cats("众所周知，奶茶很甜。"))
        self.assertNotIn("空架子开头", cats("他说这件事众所周知。"))
    def test_join_words(self): self.assertIn("书面接头词", cats("值得一提的是，这家店不收服务费。"))
    def test_pairs(self):
        self.assertIn("对仗句式", cats("AI 不仅能写文案，更能懂顾客。"))
        self.assertIn("对仗句式", cats("它不是工具，而是伙伴。"))
        self.assertIn("对仗句式", cats("这不是贵，是值。"))
    def test_pair_repeated_becomes_heavy(self):
        r = S.scan("它不是工具，而是伙伴。这不是结束，而是开始。")
        self.assertTrue(any(w["类"] == "对仗句式" and w["级"] == "重" for w in r["整篇"]))
    def test_lift_ending(self):
        self.assertIn("硬拔高收尾", cats("让我们一起拥抱变化，未来可期！"))
        self.assertNotIn("硬拔高收尾", cats("老板让我们周六加班。"))
    def test_soup(self): self.assertIn("鸡汤金句", cats("每一个认真生活的人都值得被看见。"))
    def test_hooks(self):
        for t in ["你是否也经常加班到深夜？", "那么问题来了，怎么办？", "一定要看到最后。", "相信很多人都有过这样的经历。"]:
            self.assertIn("模板钩子", cats(t), t)
    def test_source(self):
        self.assertIn("来路不明的说法", cats("有研究表明，喝水能减肥。"))
        self.assertIn("来路不明的说法", cats("专家指出，要早睡。"))
    def test_empty_adjectives(self): self.assertIn("空泛形容", cats("效率显著提升，这一点至关重要。"))
    def test_gov_verbs(self): self.assertIn("公文腔动词", cats("我们对菜单进行了优化。"))
    def test_translationese(self): self.assertIn("翻译腔", cats("AI 在其中扮演着重要的角色。"))
    def test_platform_slang(self):
        r = S.scan("宝子们！这个面霜绝绝子，闭眼入！")
        self.assertTrue(any(w["类"] == "硬凑的平台腔" and w["级"] == "重" for w in r["整篇"]))
    def test_assistant(self):
        self.assertIn("助手腔", cats("希望这篇内容对你有所帮助。"))
        self.assertIn("助手腔", cats("当然可以！以下是为你整理的文案。"))
    def test_self_qa(self): self.assertIn("自问自答", cats("AI 能帮我干什么？其实答案很简单。"))
    def test_one_entry_per_category(self):
        r = S.scan("赋能、助力、打造，全链路闭环。")
        big = [h for f in r["逐句"] for h in f["问题"] if h["类"] == "套话大词"]
        self.assertEqual(len(big), 1); self.assertEqual(big[0]["级"], "重"); self.assertIn("打造", big[0]["词"])
    def test_every_hit_has_reason_and_fix(self):
        r = S.scan(pathlib.Path(__file__).with_name("样稿-AI腔.txt").read_text(encoding="utf-8"))
        for f in r["逐句"]:
            for h in f["问题"]:
                self.assertTrue(h["因"] and h["改"] and h["词"], h)
        for w in r["整篇"]:
            self.assertTrue(w["因"] and w["改"] and w["说明"], w)


class Parallel(unittest.TestCase):
    def test_same_head(self): self.assertIn("凑出来的排比", cats("它让沟通更高效、让决策更科学、让经营更轻松。"))
    def test_word_pile(self): self.assertIn("凑出来的排比", cats("这款产品高效、便捷、智能。"))
    def test_four_char_run(self): self.assertIn("凑出来的排比", cats("精益求精，追求卓越，勇攀高峰，开拓创新。"))
    def test_three_sentences_same_start(self): self.assertIn("凑出来的排比", cats("我们相信速度。我们相信品质。我们相信你。"))
    def test_one_char_list_is_fine(self): self.assertEqual(cats("买了葱、姜、蒜，还有两斤排骨。"), [])


class Whole(unittest.TestCase):
    def test_three_point_twice(self):
        t = "首先，回评论；其次，做海报；最后，看数据。\n\n1. 省时间\n2. 省人力\n3. 省钱\n"
        self.assertIn("三点式结构", cats(t))
    def test_single_list_of_three_ok(self): self.assertNotIn("三点式结构", cats("1. 洗米\n2. 泡米\n3. 煮饭\n"))
    def test_list_of_four_not_three(self): self.assertNotIn("三点式结构", cats("1. 甲\n2. 乙\n3. 丙\n4. 丁\n\n- 一\n- 二\n- 三\n"))
    def test_emoji_lines(self): self.assertIn("每行一个表情", cats("✅ 省时间\n✨ 省人力\n🔥 省成本\n"))
    def test_dashes(self): self.assertIn("破折号多", cats("这件事——说来话长——其实很简单。它——就是——要早起。我们——都知道。"))
    def test_bangs(self): self.assertIn("感叹号多", cats("太好吃了！真的！一定要来！冲！好！"))
    def test_uniform_lengths(self):
        t = "".join("我今天去了一趟超市买菜。" for _ in range(9))
        self.assertIn("句子太整齐", cats(t))
    def test_mixed_lengths_ok(self):
        t = "对。我昨天去了趟菜市场，排骨二十八一斤，比上周便宜了四块。买了。回家炖的时候放多了盐，孩子还是吃了两碗饭。真香。你家一般放几勺？"
        self.assertNotIn("句子太整齐", cats(t))


class Human(unittest.TestCase):
    def test_plain_speech_clean(self):
        t = "我昨天去菜市场买了葱、姜、蒜，还有两斤排骨。老板说今天排骨便宜，二十八一斤。我就多买了点。回家炖了一锅，孩子吃了两碗饭。"
        r = S.scan(t); self.assertEqual((r["逐句"], r["整篇"]), ([], [])); self.assertEqual(r["程度"], "很少")
    def test_short_text_level(self): self.assertIn("太短", S.scan("赋能。")["程度"])


class Inputs(unittest.TestCase):
    def test_fullwidth_letters(self): self.assertIn("硬凑的平台腔", cats("真的ｙｙｄｓ。"))
    def test_fullwidth_quote_kept(self):
        r = S.scan("在ＡＩ飞速发展的今天，我们要学。")
        self.assertEqual(r["逐句"][0]["原文"], "在AI飞速发展的今天，我们要学。")
    def test_skip_words(self):
        self.assertNotIn("套话大词", cats("我们做私域就是要打造闭环。", skip=["闭环", "打造"]))
        self.assertIn("套话大词", cats("我们做私域就是要打造闭环。", skip=["闭环"]))
    def test_skip_empty_entries_ignored(self): self.assertIn("套话大词", cats("赋能门店。", skip=["", " "]))
    def test_long_input_fast(self):
        body = pathlib.Path(__file__).with_name("样稿-AI腔.txt").read_text(encoding="utf-8") * 200
        start = time.time(); r = S.scan(body); self.assertLess(time.time() - start, 20)
        out = S.render(r, 40); self.assertIn("还有", out); self.assertGreater(r["字数"], 30000)

    def run_cli(self, args, data=None):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], input=data, capture_output=True)

    def test_cli_stdin(self):
        p = self.run_cli(["-"], "值得一提的是，这家店不错。".encode()); self.assertEqual(p.returncode, 0); self.assertIn("书面接头词", p.stdout.decode())
    def test_cli_gbk_file_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "a.txt"; f.write_bytes("综上所述，要早睡。".encode("gb18030"))
            p = self.run_cli([str(f), "--json"]); self.assertEqual(p.returncode, 0); self.assertIn('"书面接头词"', p.stdout.decode())
    def test_cli_empty_exit_code(self): self.assertEqual(self.run_cli(["-"], b"").returncode, 2)
    def test_cli_missing_file(self): self.assertEqual(self.run_cli(["/no/such/file.txt"]).returncode, 2)


if __name__ == "__main__":
    unittest.main()
