import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "ai-mention-check/scripts"))
import tally as T
import sheet as S

BRANDS = "我的牌子：阿梨手作茶｜阿梨茶｜Ali Tea\n同行：山丘茶铺｜山丘\n同行：茶岛\n我的网址：https://www.alitea-shop.cn/about\n"


def run(answer, question="成都奶茶哪家好", brands=BRANDS, ai="豆包"):
    return T.analyse(f">>> 问题：{question}\n>>> {ai}\n{answer}\n", brands)


def me(r):
    return r["牌子"][0]


def brand(r, name):
    return next(b for b in r["牌子"] if b["名字"] == name)


class Names(unittest.TestCase):
    def test_full_name(self): self.assertEqual(me(run("推荐阿梨手作茶。"))["提到的回答"], 1)
    def test_short_name(self): self.assertEqual(me(run("玉林的阿梨茶不错。"))["次数"], 1)
    def test_english_any_case_or_spacing(self):
        for s in ["ALI TEA is nice", "去 ali tea 吧", "AliTea 很好", "Ali-Tea 很好", "Ａｌｉ Ｔｅａ"]: self.assertEqual(me(run(s))["次数"], 1, s)
    def test_english_needs_word_edges(self):
        for s in ["Alitealand 是另一家", "use quality tea", "balitea"]: self.assertEqual(me(run(s))["次数"], 0, s)
    def test_answer_adds_shop_suffix(self):
        for s in ["阿梨手作茶店", "阿梨手作茶旗舰店", "阿梨手作茶（玉林东路店）", "阿梨·手作茶", "阿梨 手作茶"]: self.assertEqual(me(run(f"推荐{s}。"))["次数"], 1, s)
    def test_user_wrote_suffix_answer_did_not(self):
        r = run("皂点见的山羊奶皂不错。", brands="我的牌子：皂点见官方旗舰店\n"); self.assertEqual(me(r)["次数"], 1)
        r = run("可以去毛球洗护。", brands="我：毛球洗护（滨江店）\n"); self.assertEqual(me(r)["次数"], 1)
    def test_short_tail_not_stripped(self): self.assertEqual(T.spellings("面包店"), ["面包店"])
    def test_one_char_alias_refused(self):
        mine, _, _, notes = T.load_brands("我的牌子：阿梨手作茶｜梨\n"); self.assertEqual(mine, ["阿梨手作茶"]); self.assertEqual(len(notes), 1)
    def test_two_spellings_side_by_side_count_once(self): self.assertEqual(me(run("Ali Tea（阿梨手作茶）值得去。"))["次数"], 1)
    def test_many_times_in_one_answer(self):
        r = me(run("阿梨手作茶在玉林。很多人说阿梨茶的茶底好。总之 Ali Tea 值得去。")); self.assertEqual((r["提到的回答"], r["次数"]), (1, 3))
    def test_longest_name_wins(self):
        r = run("山丘茶铺很火，小山丘公园旁边就有。", brands="我的牌子：山丘\n同行：山丘茶铺\n")
        self.assertEqual((me(r)["次数"], brand(r, "山丘茶铺")["次数"]), (1, 1))
    def test_bad_lines_reported(self):
        self.assertEqual(len(T.load_brands("我的牌子：阿梨手作茶\n随便写一行\n朋友：某某\n")[3]), 2)
    def test_no_own_brand(self):
        with self.assertRaises(ValueError): run("随便", brands="同行：茶岛\n")


class Places(unittest.TestCase):
    def place(self, answer, who=None):
        r = run(answer); b = me(r) if who is None else brand(r, who); return b["排位"], b["清单外"], b["没列清单"]
    def test_numbered(self): self.assertEqual(self.place("推荐：\n1. **茶岛**：连锁\n2. **山丘茶铺**：鲜果\n3. **阿梨手作茶**：现煮\n"), ([[3, 3]], 0, 0))
    def test_numbered_styles(self):
        for a, b, c in [("1、", "2、", "3、"), ("1）", "2）", "3）"), ("（1）", "（2）", "（3）"), ("①", "②", "③"), ("1️⃣ ", "2️⃣ ", "3️⃣ "), ("第一名：", "第二名：", "第三名："), ("TOP1 ", "TOP2 ", "TOP3 "), ("### 1. ", "### 2. ", "### 3. "), ("**1. ", "**2. ", "**3. ")]:
            self.assertEqual(self.place(f"{a}茶岛\n{b}阿梨手作茶\n{c}山丘茶铺\n")[0], [[2, 3]], a)
    def test_details_under_item_belong_to_it(self):
        self.assertEqual(self.place("1. 茶岛\n   - 连锁\n2. 本地小店\n   - 代表：阿梨手作茶\n   - 人均 13 元\n3. 山丘茶铺\n")[0], [[2, 3]])
    def test_heading_items_with_blank_lines(self):
        self.assertEqual(self.place("### 1. 茶岛\n\n连锁品牌。\n\n### 2. 玉林小店\n\n这里说的是阿梨手作茶。\n\n### 小贴士\n\n周末排队。")[0], [[2, 2]])
    def test_plain_headings(self): self.assertEqual(self.place("## 茶岛\n连锁\n## 阿梨手作茶\n现煮\n## 总结\n都不错")[0], [[2, 2]])
    def test_table(self):
        self.assertEqual(self.place("| 排名 | 品牌 | 特点 |\n|---|---|---|\n| 1 | 茶岛 | 连锁 |\n| 2 | 山丘茶铺 | 鲜果 |\n| 3 | 阿梨手作茶 | 现煮 |\n")[0], [[3, 3]])
    def test_bullets(self): self.assertEqual(self.place("- **茶岛**：连锁\n- **阿梨手作茶**：现煮\n")[0], [[2, 2]])
    def test_two_lists_keep_counting(self): self.assertEqual(self.place("连锁：\n1. 茶岛\n2. 山丘茶铺\n\n小店：\n1. 青石巷\n2. 阿梨手作茶\n")[0], [[4, 4]])
    def test_summary_is_not_last_item(self):
        self.assertEqual(self.place("1. 茶岛：连锁\n2. 山丘茶铺：鲜果\n\n总结：想喝现煮的也可以试试阿梨手作茶。"), ([], 1, 0))
        self.assertEqual(self.place("1. 茶岛：连锁\n2. 山丘茶铺：鲜果\n\n另外阿梨手作茶也有人推荐。"), ([], 1, 0))
    def test_no_list(self): self.assertEqual(self.place("推荐山丘茶铺，另外阿梨手作茶也不错。"), ([], 0, 1))
    def test_prices_and_times_are_not_numbers(self): self.assertEqual(T.find_items(["12.5 元起，营业到 21:00", "3.5 分以上的有两家", "2026 年新开的店"]), [])
    def test_other_names(self):
        r = run("1. **茶岛**：连锁\n2. **青石巷茶舍**（玉林西路）：柠檬茶\n3. 半亩茶田 - 桂花酿\n")
        self.assertEqual(dict(r["清单里的其他名字"]), {"青石巷茶舍": 1, "半亩茶田": 1})


class Sources(unittest.TestCase):
    def src(self, answer): return {name: how for name, _, how in run(answer)["来源"]}
    def test_url_to_platform(self):
        s = self.src("见 https://www.xiaohongshu.com/explore/1 和 https://mp.weixin.qq.com/s/abc ，还有 dianping.com/shop/9")
        self.assertEqual(s, {"小红书": "网址 1", "微信公众号": "网址 1", "大众点评": "网址 1"})
    def test_unknown_domain_kept_short(self): self.assertIn("chengdu-food.com.cn", self.src("参考 https://news.chengdu-food.com.cn/a/1.html"))
    def test_source_line(self): self.assertEqual(self.src("来源：小红书笔记、大众点评榜单，本地生活周刊"), {"小红书": "写明来源 1", "大众点评": "写明来源 1", "本地生活周刊": "写明来源 1"})
    def test_source_block(self):
        r = run("- **茶岛**：连锁\n- **阿梨手作茶**：现煮\n\n参考来源：\n1. 《玉林奶茶测评》 - 小红书\n2. 抖音探店视频「玉林路喝什么」\n3. 阿梨手作茶官方公众号\n")
        s = {name: how for name, _, how in r["来源"]}
        self.assertEqual(set(s), {"小红书", "抖音", "你自己的渠道（阿梨手作茶官方公众号）"})
        self.assertEqual((me(r)["排位"], me(r)["次数"]), ([[2, 2]], 1))  # 来源清单不当成推荐清单，里面的名字也不算提到
    def test_body_mention_marked(self): self.assertEqual(self.src("这家在小红书上很火。"), {"小红书": "正文提到 1"})
    def test_own_site(self):
        r = run("官网 https://alitea-shop.cn/menu 有菜单。"); self.assertEqual(r["自己的网址"], {"填了": True, "出现的回答": 1}); self.assertEqual(me(r)["次数"], 0)
    def test_not_a_url(self): self.assertEqual(self.src("用了 v4.1 版本，邮箱 a@b.com，文件 notes.md，评分 4.8"), {})
    def test_read_count(self):
        self.assertEqual(T.analyse(">>> 问题：奶茶\n>>> 豆包（搜索 3 个关键词，参考 16 篇资料）\n茶岛\n>>> 元宝\n已深度思考，参考了 9 篇资料。茶岛\n", BRANDS)["参考篇数"], [16, 9])


class Record(unittest.TestCase):
    TEXT = (">>> 问题：[泛问] 成都奶茶哪家好\n>>> doubao\n1. 茶岛\n2. 山丘茶铺\n>>> 通义千问\n（把千问的回答原文贴在这里，整段贴，不要删改）\n\n"
            ">>> 问题：[带条件] 玉林 15 元以内的小众奶茶\n>>> 豆包\n1. 阿梨手作茶\n2. 茶岛\n>>> deepseek\n只推荐茶岛。\n"
            ">>> 问题：阿梨手作茶怎么样\n>>> 豆包\n阿梨手作茶是玉林的一家小店。\n")
    def test_counts(self):
        r = T.analyse(self.TEXT, BRANDS)
        self.assertEqual((r["问题数"], r["回答数"], r["没填"]), (3, 3, 1))
        self.assertEqual(r["各家回答数"], {"豆包": 2, "DeepSeek": 1})
        self.assertEqual(r["直接问品牌"], ["阿梨手作茶怎么样"])
        self.assertEqual(me(r)["各类"], {"带条件": 1}); self.assertEqual(r["各类回答数"], {"泛问": 1, "带条件": 2})
        self.assertEqual([x["问题"] for x in r["一次没提到"]], ["成都奶茶哪家好"])
        self.assertEqual(r["只有部分提到"], [{"问题": "玉林 15 元以内的小众奶茶", "提到": ["豆包"], "没提到": ["DeepSeek"]}])
        self.assertEqual(len(r["原话"]), 2); self.assertEqual(brand(r, "茶岛")["提到的回答"], 3)
    def test_render_runs(self):
        out = T.render(T.analyse(self.TEXT, BRANDS)); self.assertIn("3 个回答里有 1 个提到了你", out); self.assertIn("泛问 0/1", out)
    def test_answer_headings_do_not_break_record(self):
        r = run("## 推荐\n> 引用一句\n### 1. 茶岛\n### 2. 阿梨手作茶"); self.assertEqual(me(r)["排位"], [[2, 2]])
    def test_placeholder_left_above_answer(self): self.assertEqual(me(run("（把豆包的回答原文贴在这里，整段贴，不要删改）\n推荐阿梨手作茶"))["次数"], 1)
    def test_answer_before_question(self):
        with self.assertRaises(ValueError): T.parse_record(">>> 豆包\n你好\n")
    def test_nothing_filled(self):
        with self.assertRaises(ValueError): T.analyse(">>> 问题：奶茶\n>>> 豆包\n\n", BRANDS)
    def test_quote_is_one_sentence(self): self.assertEqual(run("茶岛很火。另外玉林的阿梨手作茶也不错，茶底扎实。价格 13 元。")["原话"][0]["原话"], "另外玉林的阿梨手作茶也不错，茶底扎实。")


class Sheet(unittest.TestCase):
    def test_sheet_round_trip(self):
        qs = S.read_questions("# 说明\n1. [泛问] 成都奶茶哪家好\n【带条件】玉林 15 元以内的奶茶\n- 阿梨手作茶怎么样\n\n")
        self.assertEqual(qs, [("泛问", "成都奶茶哪家好"), ("带条件", "玉林 15 元以内的奶茶"), ("", "阿梨手作茶怎么样")])
        questions, empty = T.parse_record(S.build(qs, ["豆包", "千问"]))
        self.assertEqual(([q["类别"] for q in questions], empty), (["泛问", "带条件", ""], 6))


if __name__ == "__main__":
    unittest.main()
