import io, pathlib, sys, tempfile, unittest
from contextlib import redirect_stdout, redirect_stderr
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "post-copy-fit/scripts"))
import fit as F

def one(platform, title="", body="", tags="", keep="", table=None):
    r = F.check({"通用": {"title": title, "body": body, "tags": tags, "keep": keep}}, [platform], table=table)
    return r["平台"][0]
def field(p, name): return [f for f in p["栏目"] if f["栏目"] == name][0]

class Count(unittest.TestCase):
    def test_chinese_all_same(self): self.assertEqual(F.measure("今天吃什么？"), {"看着": 6, "最松": 6, "最严": 6})
    def test_ascii_is_half_when_loose(self): self.assertEqual(F.measure("AI 2026"), {"看着": 7, "最松": 4, "最严": 7})
    def test_fullwidth_letters_count_full(self): self.assertEqual(F.measure("ＡＩ")["最松"], 2)
    def test_emoji_one_piece_two_units(self): self.assertEqual(F.measure("好👍"), {"看着": 2, "最松": 2, "最严": 3})
    def test_family_emoji_is_one_piece(self):
        fam = "👨\u200d👩\u200d👧"; self.assertEqual(F.pieces(fam), [fam]); self.assertEqual(F.measure(fam)["最严"], 8)
    def test_skin_tone_flag_keycap_heart(self):
        for e in ["👍🏽", "🇨🇳", "1\ufe0f\u20e3", "❤\ufe0f"]: self.assertEqual(len(F.pieces(e)), 1, e)
    def test_combining_mark_merges(self):
        self.assertEqual(F.measure(F.tidy("cafe\u0301"))["看着"], 4)      # e + 重音符合成一个字母
        self.assertEqual(len(F.pieces("q\u0301")), 1)                    # 合不成的也算一块
    def test_newline_counts(self): self.assertEqual(F.measure("一\n二"), {"看着": 3, "最松": 3, "最严": 3})
    def test_tidy_trims_and_unifies_newlines(self): self.assertEqual(F.tidy("  一\r\n二 \n"), "一\n二")
    def test_cut_never_splits_emoji(self):
        kept, lost = F.cut_at("一二三👍四", 4); self.assertEqual((kept, lost), ("一二三", "👍四"))

class Verdict(unittest.TestCase):
    def test_fits(self):
        f = field(one("小红书", "一" * 20), "标题"); self.assertEqual((f["结论"], f["还剩"]), ("装得下", 0))
    def test_over(self):
        f = field(one("小红书", "一" * 23), "标题"); self.assertEqual((f["结论"], f["至少超"], f["稳妥要删"]), ("超了", 3, 3))
        self.assertEqual(f["断在"]["从这里没了"], "一一一")
    def test_edge_when_methods_disagree(self):
        f = field(one("小红书", "一" * 18 + "AI👍"), "标题")     # 最松 20，最严 22
        self.assertEqual((f["结论"], f["稳妥要删"]), ("卡在边上", 2))
    def test_too_short_and_picky_chars(self):
        p = one("视频号", "太短了"); self.assertEqual((field(p, "短标题")["结论"], field(p, "短标题")["至少要"]), ("太短", 6))
        f = field(one("视频号", "退稿的那三下，我自己按！"), "短标题"); self.assertIn("， ！", f["提醒"][0])
        self.assertNotIn("提醒", field(one("视频号", "AI 帮我跑完了哪 8 步？"), "短标题"))
    def test_empty_field(self): self.assertEqual(field(one("B站", "标题"), "简介")["结论"], "没填")
    def test_fold_line_is_only_a_note(self):
        f = field(one("抖音", "标题", "字" * 60), "作品描述"); self.assertEqual(f["结论"], "装得下"); self.assertIn("展开", f["提醒"][0])
    def test_gzh_title_soft_line(self):
        f = field(one("公众号", "字" * 40), "标题"); self.assertEqual(f["结论"], "装得下"); self.assertIn("32", f["提醒"][0])
    def test_platform_overall(self):
        self.assertEqual(one("B站", "标题", "简介")["结论"], "能发"); self.assertEqual(one("小红书", "一" * 30, "正文")["结论"], "要改")

class Tags(unittest.TestCase):
    def test_split_any_style(self):
        for raw in ["#AI #自媒体", "AI,自媒体", "AI、自媒体", "＃AI　自媒体", "AI AI 自媒体"]: self.assertEqual(F.split_tags(raw), ["AI", "自媒体"], raw)
    def test_tags_join_body_and_count(self):
        f = field(one("抖音", "标题", "正文", "AI 自媒体"), "作品描述")
        self.assertEqual(f["原文"], "正文\n\n#AI #自媒体"); self.assertEqual(f["看着"], 12)
    def test_tag_already_in_body_not_repeated(self):
        self.assertEqual(field(one("小红书", "标题", "正文 #AI", "AI 自媒体"), "正文")["原文"], "正文 #AI\n\n#自媒体")
        self.assertEqual(field(one("小红书", "标题", "正文 #AI工具", "AI"), "正文")["原文"], "正文 #AI工具\n\n#AI")
    def test_cut_tags_reported(self):
        f = field(one("小红书", "标题", "字" * 995, "自媒体 效率"), "正文")
        self.assertEqual(f["结论"], "超了"); self.assertEqual(f["被截掉的话题"], ["自媒体", "效率"])
    def test_bilibili_tags_separate(self):
        p = one("B站", "标题", "简介", " ".join(f"词{i}" for i in range(12)))
        self.assertEqual(field(p, "简介")["原文"], "简介"); t = field(p, "标签"); self.assertEqual((t["结论"], t["个数"]), ("超了", 12)); self.assertIn("词10、词11", t["提醒"][0])
    def test_gzh_ignores_tags(self):
        p = one("公众号", "标题", "摘要", "AI"); self.assertEqual(field(p, "摘要")["原文"], "摘要"); self.assertIn("不用 #话题", p["说明"])

class Keep(unittest.TestCase):
    def test_keyword_cut_off(self):
        f = field(one("小红书", "一" * 19 + "退稿三下", keep="退稿"), "标题"); self.assertEqual(f["被截掉的关键词"], ["退稿"])
    def test_keyword_missing_makes_platform_fail(self):
        p = one("B站", "别的标题", "别的简介", keep="AI"); self.assertEqual((p["结论"], p["关键词"]["丢了"]), ("要改", ["AI"]))
    def test_keyword_case_insensitive(self): self.assertEqual(one("B站", "ai 做视频", "简介", keep="AI")["关键词"]["丢了"], [])
    def test_keyword_phrase_and_spaces(self):
        self.assertEqual(F.split_keep("额度，4291 万"), ["额度", "4291 万"]); self.assertEqual(F.split_keep("额度 省钱"), ["额度", "省钱"])
        self.assertEqual(one("B站", "4291万额度去哪了", "简介", keep="额度，4291 万")["关键词"]["丢了"], [])

class Draft(unittest.TestCase):
    TEXT = "标题：通用的标题\n简介：第一行\n第二行 #不是小标题\n## 步骤\n话题：AI 自媒体\n关键词：AI\n\n## 小红书\n标题：给小红书改短的\n\n## B 站\n**标题**: B站的\n"
    def test_general_and_own_sections(self):
        d = F.parse_draft(self.TEXT)
        self.assertEqual(d["通用"]["title"], "通用的标题"); self.assertEqual(d["通用"]["body"], "第一行\n第二行 #不是小标题\n## 步骤")
        self.assertEqual(d["小红书"]["title"], "给小红书改短的"); self.assertEqual(d["B站"]["title"], "B站的")
    def test_own_section_overrides_only_what_it_has(self):
        r = F.check(F.parse_draft(self.TEXT), ["xhs", "抖音", "头条"])
        x, dy = r["平台"]; self.assertEqual(r["不认识的平台"], ["头条"])
        self.assertEqual((x["用的是"], field(x, "标题")["原文"]), ("单独改的稿", "给小红书改短的")); self.assertTrue(field(x, "正文")["原文"].startswith("第一行"))
        self.assertEqual((dy["用的是"], field(dy, "作品标题")["原文"]), ("通用稿", "通用的标题"))

class Custom(unittest.TestCase):
    def test_change_limit_keeps_builtin_untouched(self):
        t = F.build_table(["小红书.标题=18"]); f = field(one("小红书", "一" * 19, table=t), "标题")
        self.assertEqual((f["结论"], f["上限"], f["自定"]), ("超了", 18, True)); self.assertEqual(F.PLATFORMS["小红书"]["栏目"][0]["上限"], 20)
    def test_add_platform(self):
        t = F.build_table(["快手.标题=30", "快手.简介=500"]); p = one("快手", "一" * 31, "正文", "AI", table=t)
        self.assertEqual(field(p, "标题")["结论"], "超了"); self.assertEqual(field(p, "简介")["原文"], "正文\n\n#AI")
    def test_bad_override(self):
        for bad in ["小红书标题18", "小红书.封面=3", "快手.封面=3"]:
            with self.assertRaises(ValueError): F.build_table([bad])

class Cli(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err): code = F.main(list(args))
        return code, out.getvalue(), err.getvalue()
    def test_text_output(self):
        code, out, _ = self.run_cli("--title", "一" * 23, "--desc", "正文", "-p", "小红书")
        self.assertEqual(code, 0); self.assertIn("## 小红书：要改", out); self.assertIn("超了 3 个", out); self.assertIn("✂", out)
    def test_file_with_bom_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "文案.md"; f.write_text("\ufeff标题：你好\n简介：正文\n", encoding="utf-8")
            code, out, _ = self.run_cli(str(f), "-p", "B站", "--json"); self.assertEqual(code, 0); self.assertIn('"结论": "能发"', out)
    def test_nothing_to_measure(self):
        code, _, err = self.run_cli("--tags", "AI"); self.assertEqual(code, 2); self.assertIn("没有读到标题或简介", err)
    def test_edge_shows_both_counts(self):
        out = self.run_cli("--title", "一" * 18 + "AI👍", "--desc", "正文", "-p", "小红书")[1]
        self.assertIn("卡在边上，稳妥再删 2 个", out); self.assertIn("最松数成 20，最严数成 22", out)
    def test_list(self): self.assertIn("小红书：标题 20", self.run_cli("--list")[1])

if __name__ == "__main__": unittest.main()
