import pathlib, subprocess, sys, tempfile, time, unittest, zipfile
sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE.parents[1] / "pongfi-contract-scan" / "scripts" / "scan.py"
sys.path.insert(0, str(SCRIPT.parent))
import scan as S


def ids(text, ctype, me=None, key="风险"):
    return [h["id"] for h in S.scan(text, ctype, me)[key]]


def run(*args, stdin=None):
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *args], input=stdin, capture_output=True)


class Sample(unittest.TestCase):
    text = (HERE / "样例-租房合同.txt").read_text(encoding="utf-8")

    def test_tenant(self):
        got = ids(self.text, "rent", "weak")
        for rid in ("unilateral_change", "repair_all", "no_refund", "evict", "one_side_exempt", "auto_renew",
                    "enter_room", "final_say"):
            self.assertIn(rid, got)
        self.assertIn("deposit_vague", got)

    def test_landlord_sees_them_as_favorable(self):
        r = S.scan(self.text, "rent", "strong")
        self.assertEqual(r["风险"], [])
        self.assertTrue(r["对我有利"])

    def test_fair_contract_is_quiet(self):
        self.assertEqual(ids((HERE / "样例-正常合同.txt").read_text(encoding="utf-8"), "rent", "weak"), [])

    def test_guess(self): self.assertEqual(S.guess_type(self.text), "rent")


class Sides(unittest.TestCase):
    def test_right_given_to_me_is_not_a_risk(self):
        self.assertIn("unilateral_end", ids("乙方有权随时解除本合同。", "rent", "weak", "对我有利"))

    def test_negated(self):
        self.assertEqual(ids("甲方不得单方调整租金，甲方无权随时解除合同。", "rent", "weak"), [])
        self.assertNotIn("job_deposit", ids("公司不得扣押员工身份证。", "labor", "weak"))

    def test_party_header_both_styles(self):
        self.assertEqual(S.party_map("出租方（甲方）：张三\n承租方（乙方）：李四", "rent"), ({"甲方": "strong", "乙方": "weak"}, False))
        self.assertEqual(S.party_map("甲方（承租方）：李四", "rent")[0], {"甲方": "weak", "乙方": "strong"})
        self.assertTrue(S.party_map("甲方：张三", "rent")[1])

    def test_swapped_parties(self):
        t = "甲方（承租方）：李四\n乙方（出租方）：张三\n租赁房屋的一切维修费用均由甲方承担。"
        self.assertIn("repair_all", ids(t, "rent", "weak"))

    def test_payee_is_not_payer(self):
        r = S.scan("员工提前离职的，应向公司支付违约金5000元。", "labor", "weak")
        self.assertEqual({h["偏向"] for h in r["风险"]}, {"strong"})

    def test_who_keeps_the_money(self):
        for t, c in [("乙方不得擅自转租，否则甲方有权解除合同并没收押金。", "rent"), ("本中心收取的会费概不退还。", "prepaid"),
                     ("乙方提前退租的，甲方有权没收全部押金。", "rent")]:
            r = S.scan(t, c, "weak")
            self.assertEqual(r["对我有利"], [], t); self.assertTrue(r["风险"], t)

    def test_take_back_without_compensation(self):
        self.assertIn("unilateral_end", ids("甲方有权提前收回房屋，无需赔偿。", "rent", "weak"))

    def test_extra_items_with_signature_is_fine(self):
        self.assertEqual(ids("工程增加项目须经甲方书面确认后方可施工。", "decor", "weak"), [])


class Labor(unittest.TestCase):
    def test_probation_limits(self):
        for term, months, bad in [("一年", "二", False), ("一年", "三", True), ("6个月", "一", False), ("6个月", "两", True),
                                  ("三年", "六", False), ("两年", "六", True), ("两个月", "一", True)]:
            got = ids(f"劳动合同期限为{term}。试用期{months}个月。", "labor")
            self.assertEqual("probation_long" in got, bad, (term, months))

    def test_probation_unknown_term(self):
        self.assertIn("probation_check", ids("试用期三个月。", "labor"))
        self.assertIn("probation_long", ids("试用期8个月。", "labor"))

    def test_probation_pay_boundary(self):
        self.assertIn("probation_pay", ids("试用期工资为转正工资的百分之七十九。", "labor"))
        self.assertNotIn("probation_pay", ids("试用期工资为转正工资的80%。", "labor"))
        self.assertIn("probation_pay", ids("试用期工资按七折发放。", "labor"))

    def test_noncompete(self):
        self.assertIn("noncompete_long", ids("离职后竞业限制期限三年，公司按月给予补偿。", "labor"))
        got = ids("离职后竞业限制一年，公司按月给予经济补偿。", "labor")
        self.assertNotIn("noncompete_free", got); self.assertNotIn("noncompete_long", got)


class Others(unittest.TestCase):
    def test_earnest_boundary(self):
        self.assertIn("earnest_high", ids("定金为总价的21%。", "decor"))
        self.assertNotIn("earnest_high", ids("定金为总价的20%。", "decor"))

    def test_decor(self):
        got = ids("签订合同时支付总价款的70%。增项据实结算。业主入住即视为验收合格。", "decor", "weak")
        for rid in ("prepay_high", "extra_items", "default_accept"):
            self.assertIn(rid, got)
        self.assertNotIn("deemed", got)

    def test_prepaid(self):
        got = ids("会费概不退款。卡不得转让。过期作废。本店有权随时调整课程价格。", "prepaid", "weak")
        for rid in ("no_refund", "no_transfer", "expire", "unilateral_change"):
            self.assertIn(rid, got)

    def test_law_only_in_reference(self):
        ref = (SCRIPT.parents[1] / "references" / "law.md").read_text(encoding="utf-8")
        names = SCRIPT.read_text(encoding="utf-8")
        import re
        for art in set(re.findall(r"第[一二三四五六七八九十百零]+条", names)):
            self.assertIn(art.strip("第条"), ref, art)


class Input(unittest.TestCase):
    def tmp(self, name, data):
        d = tempfile.mkdtemp(); p = pathlib.Path(d) / name; p.write_bytes(data); return str(p)

    def test_empty(self):
        for data in (b"", b"  \n\n", "。。！".encode()):
            self.assertEqual(run(self.tmp("a.txt", data)).returncode, 2)

    def test_gbk_and_utf16(self):
        for enc in ("gbk", "utf-16", "utf-8-sig"):
            r = run(self.tmp("a.txt", "房屋租赁合同。押金概不退还。".encode(enc)), "--type", "租房")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("钱交了不退", r.stdout.decode())

    def test_garbage(self):
        r = run(self.tmp("a.txt", bytes(range(0, 32)) * 50))
        self.assertEqual(r.returncode, 2); self.assertNotIn(b"Traceback", r.stderr)

    def test_bad_formats(self):
        for name in ("a.docx", "a.pdf", "a.doc", "a.jpg"):
            r = run(self.tmp(name, b"not a real file"))
            self.assertEqual(r.returncode, 2, name); self.assertIn("读不了", r.stderr.decode())
        self.assertEqual(run("/no/such/file.txt").returncode, 2)

    def test_zip_without_document(self):
        p = self.tmp("a.docx", b"")
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("x.txt", "x")
        self.assertEqual(run(p).returncode, 2)

    def test_real_docx(self):
        p = self.tmp("a.docx", b"")
        ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("word/document.xml", f'<w:document xmlns:w="{ns}"><w:body><w:p><w:r><w:t>会费概</w:t></w:r><w:r><w:t>不退款。</w:t></w:r></w:p></w:body></w:document>')
        self.assertEqual(S.read_text(p), "会费概不退款。")

    def test_stdin_and_bad_args(self):
        self.assertEqual(run("-", "--type", "租房", stdin="押金不予退还。".encode()).returncode, 0)
        self.assertEqual(run("-", "--type", "结婚", stdin="x合同".encode()).returncode, 2)
        self.assertEqual(run("-", "--type", "租房", "--me", "路人", stdin="押金不予退还。".encode()).returncode, 2)

    def test_me_as_jia_yi(self):
        p = self.tmp("a.txt", "甲方（出租方）：张三\n乙方（承租方）：李四\n押金概不退还。".encode())
        self.assertIn("你是：租客", run(p, "--me", "乙方").stdout.decode())

    def test_json_and_limit(self):
        import json
        r = run(str(HERE / "样例-租房合同.txt"), "--json")
        self.assertTrue(json.loads(r.stdout)["风险"])
        out = run(str(HERE / "样例-租房合同.txt"), "--me", "租客").stdout.decode()
        self.assertIn("另有", out); self.assertIn("12348", out)

    def test_short_text_hint(self): self.assertIn("可能只是一部分", S.render(S.scan("押金不退。", "rent")))

    def test_huge(self):
        t = ("第一条 甲方有权随时调整租金，乙方押金概不退还。\n" * 4000) + "啊" * 100000
        start = time.time()
        r = run("-", "--type", "租房", stdin=t.encode())
        self.assertEqual(r.returncode, 0); self.assertLess(time.time() - start, 30)
        self.assertLess(len(r.stdout), 20000)


if __name__ == "__main__":
    unittest.main()
