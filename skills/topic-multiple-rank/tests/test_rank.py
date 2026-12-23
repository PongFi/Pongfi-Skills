import datetime, pathlib, subprocess, sys, unittest
SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "topic-multiple-rank/scripts/rank.py"
sys.path.insert(0, str(SCRIPT.parent))
import rank as R

def rows(text): return R.parse(text)[0]
def table(n, likes, name="甲号"): return f"账号：{name}\n" + "\n".join(f"{name}的第{i}条视频 {v}" for i, v in zip(range(1, n + 1), likes))

class Amount(unittest.TestCase):
    def test_units(self):
        for s, want in [("1.2万", 12000), ("3.4w", 34000), ("3.4W", 34000), ("5k", 5000), ("1,234", 1234), ("1.2亿", 120000000), ("2千", 2000), ("3200", 3200), ("０３２", 32), ("3200.0", 3200), ("12,345.0", 12345)]:
            self.assertEqual(R.amount(s), (want, False), s)
    def test_at_least(self): self.assertEqual(R.amount("10万+"), (100000, True))
    def test_labels(self):
        for s in ("点赞 3200", "3200赞", "点赞数：3200", "3200 个赞"): self.assertEqual(R.amount(s), (3200, False), s)
    def test_not_a_like_count(self):
        for s in ("6.3", "abc", "", "GPT-6.3", "3200元", "12-10"): self.assertIsNone(R.amount(s), s)

class Free(unittest.TestCase):
    def test_title_then_number(self):
        r = rows("账号：小王讲AI\n我用 AI 做了个记账网页，全程没写代码 1.2万\n5 个反重力神器 3200\n")
        self.assertEqual([(x["账号"], x["标题"], x["点赞"]) for x in r], [("小王讲AI", "我用 AI 做了个记账网页，全程没写代码", 12000), ("小王讲AI", "5 个反重力神器", 3200)])
    def test_numbers_inside_title_are_kept(self):
        for line, title, likes in [("GPT-6.3 上线，你下班它接着干  2800", "GPT-6.3 上线，你下班它接着干", 2800), ("这个功能 90% 的人不知道 36万", "这个功能 90% 的人不知道", 360000), ("2800 5 个反重力神器", "5 个反重力神器", 2800), ("AI 写的东西一股 AI 味3.4w", "AI 写的东西一股 AI 味", 34000), ("3. 三步学会剪辑，第 2 步最关键，888", "三步学会剪辑，第 2 步最关键", 888)]:
            r = rows(line); self.assertEqual((r[0]["标题"], r[0]["点赞"]), (title, likes), line)
    def test_title_without_likes_is_reported(self):
        got, problems, _ = R.parse("账号：甲\n5 个反重力神器，额度不再秒没\n另一条视频 300")
        self.assertEqual(len(got), 1); self.assertEqual(problems[0][2], "这行没写点赞数")
    def test_number_on_next_line(self):
        r = rows("@阿雯的AI笔记\n把周报丢给 AI 之前先删三样\n点赞 860 收藏 420\nAI 帮我改简历，面试官问了这一句\n5200赞 1800收藏\n别再说假如你是一个专家\n310")
        self.assertEqual([(x["账号"], x["点赞"], x["收藏"]) for x in r], [("阿雯的AI笔记", 860, 420), ("阿雯的AI笔记", 5200, 1800), ("阿雯的AI笔记", 310, None)])
    def test_account_marks(self):
        for head in ("账号：甲号", "【甲号】", "# 甲号", "@甲号", "博主1：甲号", "甲号（粉丝 3.2万）", "甲号 粉丝3.2w", "甲号"):
            r, _, guessed = R.parse(head + "\n一条视频 100"); self.assertEqual((r[0]["账号"], len(r)), ("甲号", 1), head)
        self.assertEqual(guessed, [(1, "甲号")])
    def test_bullets_and_dates(self):
        r = rows("账号：甲\n1. 新手第一天该装什么  12-10  2900\n② 第二条 2026年12月11日 18:30 3.1k\n- 第三条 12月9日 100")
        self.assertEqual([(x["标题"], x["点赞"], x["日期"]) for x in r], [("新手第一天该装什么", 2900, (None, 12, 10)), ("第二条", 3100, (2026, 12, 11)), ("第三条", 100, (None, 12, 9))])
    def test_pipes(self):
        r = rows("甲号\n标题一 | 1.2万 | 300\n标题二｜点赞 800｜评论 12"); self.assertEqual([(x["标题"], x["点赞"], x["评论"]) for x in r], [("标题一", 12000, None), ("标题二", 800, 12)])
    def test_pinned(self):
        r = rows("账号：甲\n12/07 用 AI 写周报，被领导夸了 1320 置顶\n【置顶】第二条 300\n怎么把视频置顶到主页 20\n置顶 第四条 9\n第五条 12")
        self.assertEqual([(x["标题"], x["点赞"], x["置顶"]) for x in r], [("用 AI 写周报，被领导夸了", 1320, True), ("第二条", 300, True), ("怎么把视频置顶到主页", 20, False), ("第四条", 9, True), ("第五条", 12, False)])
        self.assertIn("置顶的老视频", R.analyse(r)["榜单"][0]["备注"])
    def test_duplicates_counted_once(self):
        got, problems, _ = R.parse("账号：甲\n同一条 100\n同一条 100"); self.assertEqual(len(got), 1); self.assertIn("重复", problems[0][2])

class Table(unittest.TestCase):
    def test_csv_with_blank_account_cells(self):
        r = rows('账号,视频标题,点赞数,收藏,发布时间,题材\n甲号,"带逗号,的标题",1.2万,6100,2026-12-01,做网页\n,第二条,3200,,,\n乙号,第三条,10万+,,,')
        self.assertEqual([(x["账号"], x["标题"], x["点赞"], x["至少"]) for x in r], [("甲号", "带逗号,的标题", 12000, False), ("甲号", "第二条", 3200, False), ("乙号", "第三条", 100000, True)])
        self.assertEqual((r[0]["收藏"], r[0]["日期"], r[0]["题材"]), (6100, (2026, 12, 1), "做网页"))
    def test_unquoted_comma_in_title(self):
        r = rows("账号,标题,点赞\n甲号,先关火,再等三分钟,500"); self.assertEqual((r[0]["标题"], r[0]["点赞"]), ("先关火,再等三分钟", 500))
    def test_markdown_and_tab(self):
        for text in ("| 标题 | 点赞 |\n|---|---|\n| 甲 | 1,100 |\n| 乙 | 90 |", "标题\t点赞\n甲\t1,100\n乙\t90", "标题，点赞\n甲，1100\n乙，90"):
            self.assertEqual([(x["标题"], x["点赞"]) for x in rows(text)], [("甲", 1100), ("乙", 90)], text)
    def test_bad_rows_reported(self):
        got, problems, _ = R.parse("账号,标题,点赞\n甲,好的,100\n甲,没数的,很多\n甲,,5")
        self.assertEqual(len(got), 1); self.assertEqual([p[2] for p in problems], ["点赞数没认出来", "没有标题"])
    def test_account_lines_between_tables(self):
        r = rows("标题,点赞\n账号：甲号\n一,100\n账号：乙号\n二,200"); self.assertEqual([x["账号"] for x in r], ["甲号", "乙号"])
    def test_gbk_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "a.csv"; f.write_bytes("账号,标题,点赞\n甲号,标题一,100\n".encode("gbk"))
            self.assertEqual(rows(R.read_text(str(f)))[0]["标题"], "标题一")

class Analyse(unittest.TestCase):
    def run_on(self, text, **kw): return R.analyse(rows(text), **kw)
    def test_multiple_is_likes_over_median(self):
        res = self.run_on(table(5, [100, 120, 90, 1100, 110]))
        top = res["榜单"][0]; self.assertEqual((top["点赞"], top["平时点赞"], top["倍数"]), (1100, 110, 10.0))
        self.assertEqual([round(x["倍数"], 2) for x in res["榜单"]], [10.0, 1.09, 1.0, 0.91, 0.82])
    def test_even_count_median(self): self.assertEqual(self.run_on(table(6, [10, 20, 30, 40, 50, 60]))["账号"][0]["平时点赞"], 35)
    def test_small_account_beats_big_one(self):
        res = self.run_on(table(5, [400000, 380000, 410000, 520000, 360000], "大号") + "\n" + table(5, [300, 280, 310, 5200, 295], "小号"))
        first = res["榜单"][0]; self.assertEqual((first["账号"], first["点赞名次"]), ("小号", 6)); self.assertGreater(first["倍数"], 17)
        self.assertEqual([x["账号"] for x in res["会漏掉"]], ["小号"]); self.assertIn("光看点赞只排第 6", first["备注"][0])
        self.assertEqual({x["账号"] for x in res["会高估"]}, {"大号"}); self.assertTrue(all(x["倍数"] < 1.5 for x in res["会高估"]))
    def test_too_few_rows_stay_out(self):
        res = self.run_on(table(5, [1, 2, 3, 4, 50]) + "\n" + table(2, [500, 9000], "两条号"))
        self.assertEqual({x["账号"] for x in res["榜单"]}, {"甲号"}); self.assertEqual(len(res["没进榜"]), 2)
        short = [a for a in res["账号"] if a["账号"] == "两条号"][0]; self.assertFalse(short["进榜"]); self.assertIn("只有 2 条", short["说明"])
        loose = self.run_on(table(3, [500, 600, 9000]), min_rows=3)
        self.assertEqual(len(loose["榜单"]), 3); self.assertIn("不可靠", loose["账号"][0]["说明"]); self.assertTrue(all("不可靠" in x["备注"][0] for x in loose["榜单"]))
    def test_zero_and_tiny_base(self):
        self.assertEqual(self.run_on(table(5, [0, 0, 0, 0, 10]))["榜单"], [])
        res = self.run_on(table(5, [5, 6, 7, 8, 90])); self.assertIn("虚高", res["账号"][0]["说明"]); self.assertTrue(any("虚高" in n for n in res["榜单"][0]["备注"]))
    def test_at_least_note(self):
        res = self.run_on(table(5, ["100", "120", "90", "10万+", "110"])); self.assertTrue(any("至少" in n for n in res["榜单"][0]["备注"]))
    def test_fresh_note_needs_today(self):
        text = "账号,标题,点赞,日期\n" + "\n".join(f"甲,第{i}条,{v},12-{d:02d}" for i, (v, d) in enumerate([(100, 1), (120, 3), (90, 5), (800, 17), (110, 9)]))
        fresh = lambda res: [x["标题"] for x in res["榜单"] if any("刚发" in n for n in x["备注"])]
        self.assertEqual(fresh(self.run_on(text)), []); self.assertEqual(fresh(self.run_on(text, today=datetime.date(2026, 12, 18))), ["第3条"])
        self.assertEqual(R.real_date((None, 12, 30), datetime.date(2027, 1, 2)), datetime.date(2026, 12, 30))
    def test_topics(self):
        text = "账号,标题,点赞,题材\n" + "\n".join(f"{a},{a}{i},{v},{t}" for a, vs in [("甲", [(100, "x"), (120, "y"), (90, "y"), (900, "去味"), (110, "")]), ("乙", [(10, "y"), (12, "x"), (9, "x"), (60, "去味"), (11, "x")])] for i, (v, t) in enumerate(vs))
        t = self.run_on(text)["题材"]; self.assertEqual((t[0]["题材"], t[0]["账号数"], t[0]["做爆的账号数"], t[0]["条数"]), ("去味", 2, 2, 2)); self.assertEqual({x["题材"] for x in t}, {"去味", "x", "y"})

class Output(unittest.TestCase):
    def cli(self, text, *args): return subprocess.run([sys.executable, "-B", str(SCRIPT), "-", *args], input=text.encode(), capture_output=True)
    def test_report_sections(self):
        out = self.cli(table(5, [400000, 380000, 410000, 520000, 360000], "大号") + "\n" + table(5, [300, 280, 310, 5200, 295], "小号") + "\n" + table(2, [1, 2], "新号") + "\n没人认领的一行，后面没有数字").stdout.decode()
        for part in ("共读到 12 条视频、3 个账号", "## 各账号平时的点赞", "| 1 | 17 倍 | 5200 | 300 | 6 | 小号 |", "## 光看点赞会漏掉的", "## 光看点赞会高估的", "## 没排进榜的（数据不够）", "## 没认出来的行"): self.assertIn(part, out)
        self.assertNotIn("## 按题材看", out)
    def test_single_account_has_no_compare_sections(self):
        out = self.cli("甲 100\n乙 120\n丙 90\n丁 1100\n戊 110").stdout.decode()
        self.assertIn("没写是哪个账号", out); self.assertNotIn("会高估", out); self.assertNotIn("会漏掉", out)
    def test_nothing_ranked(self): self.assertIn("排不出榜", self.cli(table(2, [1, 2])).stdout.decode())
    def test_min_cannot_go_below_three(self): self.assertIn("排不出榜", self.cli(table(2, [1, 2]), "--min", "1").stdout.decode())
    def test_empty_input_fails_politely(self):
        p = self.cli("什么都没有"); self.assertEqual(p.returncode, 1); self.assertIn("一条视频都没读出来", p.stderr.decode())
    def test_json(self):
        import json
        d = json.loads(self.cli(table(5, [100, 120, 90, 1100, 110]), "--json").stdout); self.assertEqual(d["榜单"][0]["倍数"], 10.0); self.assertEqual(d["总条数"], 5)
    def test_show(self):
        for n, want in [(32000, "3.2万"), (400000, "40万"), (3150, "3150"), (292.5, "292.5"), (120000000, "12000万")]: self.assertEqual(R.show(n), want)

if __name__ == "__main__": unittest.main()
