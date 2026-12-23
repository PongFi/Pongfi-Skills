import datetime as dt, json, pathlib, subprocess, sys, tempfile, time, unittest
sys.dont_write_bytecode = True
SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "pongfi-meeting-todo" / "scripts" / "todo.py"
sys.path.insert(0, str(SCRIPT.parent))
import todo as T

D = dt.date(2026, 12, 23)  # 星期三


def run(*args, stdin=None):
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *args], input=stdin, capture_output=True)


def one(text, date=D, **kw):
    r = T.extract(text, date, **kw)
    assert len(r["待办"]) == 1, r["待办"]
    return r["待办"][0]


class Owner(unittest.TestCase):
    def test_named(self):
        t = one("张三负责出报价单，周五前发给李四。")
        self.assertEqual((t["负责人"], t["日期"]), ("张三", "2026-12-25"))
    def test_speaker_self(self): self.assertEqual(one("李四：我来整理名单，周五前")["负责人"], "李四")
    def test_self_unknown(self):
        t = one("我来整理名单，周五前")
        self.assertEqual(t["负责人状态"], "没人")
    def test_you_after_name(self): self.assertEqual(one("王总：小陈，你跟一下退款，周五前")["负责人"], "小陈")
    def test_boss_asks(self): self.assertEqual(one("王总：周五前把方案给我")["负责人"], "")
    def test_nobody(self):
        t = one("官网首页要改一下，谁来？")
        self.assertEqual(t["负责人"], "")
        self.assertIn("没说哪天之前", t["要追问"])
    def test_hand_to_me(self):
        self.assertEqual(one("李姐：报销单大家周五前交给我")["负责人"], "")
        self.assertEqual(one("李姐：张三周五前把表交给我")["负责人"], "张三")
        self.assertEqual(one("李姐：场地的事交给我，周五前订好")["负责人"], "李姐")
    def test_everyone(self): self.assertEqual(one("大家周五前交周报")["负责人"], "")
    def test_two_owners(self): self.assertEqual(one("张三和李四负责布置场地，周五前完成")["负责人"], "张三、李四")
    def test_at(self): self.assertEqual(one("@赵六 麻烦周五前把样品寄出")["负责人"], "赵六")
    def test_names_option(self): self.assertEqual(one("周五前阿珍发一下通知", names=["阿珍"])["负责人"], "阿珍")
    def test_two_items_one_line(self):
        r = T.extract("张三负责出报价，李四周五前整理名单。", D)
        self.assertEqual([x["负责人"] for x in r["待办"]], ["张三", "李四"])
    def test_wechat_header(self):
        for head in ("张三 10:32", "张三 2026/12/23 10:32", "2026-12-23 14:03 张三"):
            self.assertEqual(one(head + "\n我明天去确认场地")["负责人"], "张三", head)
    def test_inline_time(self): self.assertEqual(one("[14:02] 老李: 我下午把图发群里")["负责人"], "老李")
    def test_nicknames_and_roles(self):
        self.assertEqual(one("小美：场地我来订")["负责人"], "小美")
        r = T.extract("阿强：收到\n王姐：阿强你负责订车，周三之前", D)
        self.assertEqual(r["待办"][0]["负责人"], "阿强")
        self.assertEqual(one("店长：我来清点，今天")["负责人"], "店长")
    def test_who_questions(self):
        for s in ("老周：发票的事谁跟一下", "王姐：车谁订一下，周五前"):
            self.assertEqual(one(s)["负责人"], "", s)
    def test_department(self): self.assertEqual(one("由市场部张伟于本周五前提交推广方案")["负责人"], "张伟")
    def test_labels_not_names(self):
        r = T.extract("方案：先做小程序\n时间：下午2:00\n地点：三楼", D)
        self.assertEqual(r["认出的人名"], [])


class Dates(unittest.TestCase):
    def due(self, s, date=D): return T.find_due(s, date)
    def test_weekdays(self):
        for s, want in [("周五前", "2026-12-25"), ("本周三", "2026-12-23"), ("下周三", "2026-12-30"),
                        ("下下周一", "2027-01-04"), ("星期日", "2026-12-27"), ("下礼拜二", "2026-12-29")]:
            self.assertEqual(self.due(s)["日期"], want, s)
    def test_passed_weekday_asks(self):
        d = self.due("周一前")
        self.assertEqual(d["日期"], "2026-12-28")
        self.assertIn("确认", d["提醒"])
    def test_month_words(self):
        self.assertEqual(self.due("月底前")["日期"], "2026-12-31")
        self.assertEqual(self.due("下月底")["日期"], "2027-01-31")
        self.assertEqual(self.due("年底")["日期"], "2026-12-31")
    def test_month_day(self):
        self.assertEqual(self.due("1月8日前")["日期"], "2027-01-08")
        self.assertEqual(self.due("十二月三十号")["日期"], "2026-12-30")
        self.assertEqual(self.due("12/30前")["日期"], "2026-12-30")
        self.assertEqual(self.due("2027-02-01")["日期"], "2027-02-01")
        self.assertEqual(self.due("30号前交")["日期"], "2026-12-30")
        self.assertEqual(self.due("5号前交")["日期"], "2027-01-05")
    def test_impossible(self): self.assertEqual(self.due("2月30日前")["状态"], "含糊")
    def test_relative(self):
        self.assertEqual(self.due("明天")["日期"], "2026-12-24")
        self.assertEqual(self.due("三天内")["日期"], "2026-12-26")
        self.assertEqual(self.due("3个工作日内")["日期"], "2026-12-28")
        self.assertEqual(self.due("两周内")["日期"], "2027-01-06")
    def test_vague(self):
        for s in ["尽快", "下周看看", "回头弄", "这两天", "月初", "下周末", "过几天", "下个月"]:
            d = self.due(s)
            self.assertEqual((d["状态"], d["日期"]), ("含糊", None), s)
    def test_recurring(self): self.assertEqual(self.due("每周五交")["状态"], "定期")
    def test_no_meeting_date_never_converts(self):
        for s in ["下周三", "明天", "月底", "三天内", "30号前交", "1月8日前"]:
            self.assertIsNone(self.due(s, None)["日期"], s)
        t = one("张三下周三交报告", date=None)
        self.assertEqual(t["期限原话"], "下周三")
        self.assertTrue(any("开会日期" in a for a in t["要追问"]))
    def test_not_dates(self):
        for s in ["价格12.5万", "版本3.0", "周边产品", "第3号方案"]:
            self.assertEqual(self.due(s)["状态"], "没有", s)


class Filter(unittest.TestCase):
    def test_done_and_cancel(self):
        r = T.extract("合同已经发过了。\n直播的事先不做了。\n报价还没发完了，张三周五前发。", D)
        self.assertEqual((len(r["说做完了"]), len(r["说不做了"]), len(r["待办"])), (1, 1, 1))
    def test_chatter(self): self.assertEqual(T.extract("今天天气不错。\n这个月生意一般。", D)["待办"], [])


class Files(unittest.TestCase):
    def write(self, data, name="a.txt"):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = pathlib.Path(d.name) / name
        p.write_bytes(data)
        return str(p)
    def test_encodings(self):
        for enc in ("utf-8", "utf-8-sig", "gbk", "utf-16"):
            p = run(self.write("张三周五前交报告".encode(enc)), "--date", "2026-12-23", "--json")
            self.assertEqual(p.returncode, 0, enc)
            self.assertEqual(json.loads(p.stdout)["待办"][0]["负责人"], "张三", enc)
    def test_empty(self):
        for data in (b"", b"\n \n"):
            p = run(self.write(data))
            self.assertEqual(p.returncode, 2)
            self.assertIn("空的", p.stdout.decode())
    def test_binary_and_office(self):
        for data in (b"PK\x03\x04abc", b"%PDF-1.7", b"ID3\x00\x00\x01", b"\x81\xff\xff\xfe\x80"):
            p = run(self.write(data))
            self.assertEqual(p.returncode, 2, data)
            self.assertNotIn("Traceback", p.stderr.decode())
    def test_missing(self): self.assertEqual(run("/不存在/x.txt").returncode, 2)
    def test_bad_date(self):
        p = run(self.write(b"x"), "--date", "12-23")
        self.assertEqual(p.returncode, 2)
        self.assertIn("2026-12-23", p.stderr.decode())
    def test_stdin(self): self.assertEqual(run("-", stdin="张三周五前交报告".encode()).returncode, 0)
    def test_too_big(self): self.assertEqual(run(self.write(b"a" * (T.MAX_BYTES + 1))).returncode, 2)
    def test_long(self):
        t0 = time.time()
        p = run(self.write(("张三周五前交第一份报告。今天天气不错。\n" * 5000).encode()), "--date", "2026-12-23")
        self.assertEqual(p.returncode, 0)
        self.assertLess(time.time() - t0, 20)
    def test_long_single_line(self):
        t0 = time.time()
        T.extract("这个事情，" * 3000, D)
        self.assertLess(time.time() - t0, 20)
    def test_sample(self):
        r = T.extract((pathlib.Path(__file__).parent / "样例-周会记录.txt").read_text("utf-8"), D)
        self.assertEqual(len(r["待办"]), 9)
        self.assertEqual((len(r["说做完了"]), len(r["说不做了"])), (1, 1))


if __name__ == "__main__":
    unittest.main()
