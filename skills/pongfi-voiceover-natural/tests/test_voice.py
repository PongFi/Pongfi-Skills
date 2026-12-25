import contextlib, io, json, os, shutil, sys, tempfile, unittest
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import voice as v

SR = v.SR


def speech(parts, seed=1):
    """假人声：('v', 秒, 频率) 有音高的字，('b', 秒) 吸气，('s', 秒) 安静"""
    rng, out, ph = np.random.default_rng(seed), [], 0.
    for p in parts:
        n = int(p[1] * SR)
        if p[0] == "v":
            f = p[2] * 2 ** (np.sin(np.linspace(0, np.pi, n)) / 12)
            a = ph + np.cumsum(f) / SR * 2 * np.pi
            ph = a[-1]
            z = sum(np.sin(k * a) / k for k in range(1, 30)) * .12
            e = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / (.012 * SR))
            out.append(z * e)
        elif p[0] == "b":
            out.append(rng.standard_normal(n) * .012 * np.hanning(n))
        else:
            out.append(rng.standard_normal(n) * 1e-5)
    return np.concatenate(out).astype("float32")


def quiet(f, *a):
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        r = f(*a)
    return r, b.getvalue()


TEXT = "今天讲的重点是签下来然后看有没有人用"
def sample():
    """18 个字，第 9 个字后面停 0.3 秒，第 12 个字后面停 0.2 秒"""
    P, W, t = [("s", .2)], [], .2
    for i, c in enumerate(TEXT):
        W.append([c, round(t, 3)])
        P.append(("v", .18, 150 + 25 * (i % 3)))
        t += .18
        if i in (9, 12):
            d = .3 if i == 9 else .2
            P.append(("s", d))
            t += d
    P.append(("s", .3))
    return speech(P), W


class Words(unittest.TestCase):
    def tmp(self, name, text):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        p = os.path.join(d, name)
        with open(p, "w", encoding="utf8") as f:
            f.write(text)
        return p

    def test_whisper_words(self):
        p = self.tmp("a.json", json.dumps({"segments": [{"words": [{"word": "你好，", "start": 0, "end": 1}, {"word": " AI", "start": 1, "end": 2}]}]}))
        self.assertEqual(v.words(p), ([["你", 0], ["好", .5], ["AI", 1]], False))

    def test_srt_is_marked_as_estimate(self):
        p = self.tmp("a.srt", "1\n00:00:01,000 --> 00:00:03,000\n你好\n\n2\n00:01:00,500 --> 00:01:01,500\n<i>再见</i>\n")
        self.assertEqual(v.words(p), ([["你", 1], ["好", 2], ["再", 60.5], ["见", 61]], True))

    def test_bad_input_says_why(self):
        for name, text in (("a.json", "{"), ("a.json", "{}"), ("a.srt", "hello")):
            with self.assertRaises(v.Stop):
                v.words(self.tmp(name, text))
        with self.assertRaises(v.Stop):
            v.words("/没有这个文件.json")


class Sound(unittest.TestCase):
    def test_pitch_is_right(self):
        for f in (90, 150, 300):
            t = np.arange(SR) / SR
            y = sum(np.sin(2 * np.pi * f * k * t) / k for k in range(1, 12)).astype("float32") * .1
            _, h = v.pitch(y)
            self.assertAlmostEqual(np.nanmedian(h) / f, 1, delta=.005)

    def test_change_pitch_and_length(self):
        y = speech([("v", 2, 160)])
        x, h = v.pitch(y)
        for semi, rate in ((2, 1), (-2, 1.3), (0, .8)):
            z, _ = v.resynth(y, x, h, np.full(len(x), float(semi)), [(0, 2, rate)])
            self.assertAlmostEqual(len(z) / len(y), rate, delta=.02)
            self.assertAlmostEqual(12 * np.log2(np.nanmedian(v.pitch(z)[1]) / np.nanmedian(h)), semi, delta=.2)

    def test_fake_breath_removed_but_quiet_word_kept(self):
        y = speech([("v", .6, 150), ("s", .2), ("b", .3), ("s", .2), ("v", .6, 150)])
        z, g = v.clean(y, v.gaps(y))
        self.assertEqual(len(g), 1)
        self.assertGreater(g[0][1], .6)
        self.assertLess(abs(z[int(.95 * SR):int(1.0 * SR)]).max(), 1e-4)
        w = speech([("v", .6, 150), ("s", .2)])
        q = np.concatenate([w, speech([("v", .3, 150)]) * .12, speech([("s", .2), ("v", .6, 150)])])
        a, g = v.clean(q, v.gaps(q))
        self.assertGreater(abs(a[int(.9 * SR):int(1.0 * SR)]).max(), .01)

    def test_word_next_to_pause_moves_after_it(self):
        W = v.snap([["前", 1.], ["后", 1.47]], [(1.5, .4)])
        self.assertEqual(v.before(W, 1.5)[1], "前")
        self.assertEqual(W[1][1], 1.9)


@unittest.skipUnless(shutil.which("ffmpeg"), "没有 ffmpeg")
class Whole(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        y, self.W = sample()
        self.src, self.out = os.path.join(self.d, "a.wav"), os.path.join(self.d, "b.wav")
        v.save(self.src, y)

    def bytes(self, p):
        with open(p, "rb") as f:
            return f.read()

    def test_make(self):
        raw = self.bytes(self.src)
        _, log = quiet(v.make, self.src, self.W, {"重点": ["签下来", "没有的词"], "停顿": {"下来": .6}}, self.out)
        self.assertIn("没找到重点词：没有的词", log)
        z = v.load(self.out)
        g = v.gaps(z)
        self.assertAlmostEqual(max(d for _, d in g), .6, delta=.06)
        self.assertAlmostEqual(v.lufs(z), -16, delta=1)
        self.assertLess(abs(z).max(), .9)
        self.assertEqual(raw, self.bytes(self.src))

    def test_speed_and_lift(self):
        size, lift = [], []
        for speed, up in ((1, 1), (.8, 1), (1, 3)):
            quiet(v.make, self.src, self.W, {"语速": speed, "起伏": up}, self.out)
            z = v.load(self.out)
            size.append(len(z) / SR)
            f = v.semitones(v.pitch(z)[1])
            lift.append(np.nanstd(f))
        self.assertGreater(size[1] / size[0], 1.15)
        self.assertGreater(lift[2], lift[0] * 1.1)
        for bad in (0.1, "快", True):
            with self.assertRaises(v.Stop):
                v.make(self.src, self.W, {"语速": bad}, self.out)

    def test_every_command_runs(self):
        j = os.path.join(os.path.dirname(self.out), "w.json")
        v.write_json(j, self.W)
        r, s = quiet(v.main, ["check", self.src, j])
        self.assertEqual(r, 0)
        self.assertRegex(s, r"高低差 [\d.]+ 半音；短字占 \d+%；每秒 [3-7]\.\d 个字")
        r, s = quiet(v.main, ["pauses", self.src, j])
        self.assertEqual((r, s.count("停 ")), (0, 2))

    def test_says_what_changed(self):
        s = quiet(v.make, self.src, self.W, {"重点": ["有"], "语速": .7}, self.out)[1]
        self.assertIn("「有」出现了 2 次", s)
        self.assertIn("比原来长了", s)
        self.assertIn("没有本人录音，没调音色", s)

    def test_same_plan_same_file(self):
        P = {"重点": ["重点"], "停顿": {}}
        quiet(v.make, self.src, self.W, P, self.out)
        a = self.bytes(self.out)
        quiet(v.make, self.src, self.W, P, self.out)
        self.assertEqual(a, self.bytes(self.out))

    def test_never_overwrites_the_original(self):
        with self.assertRaises(v.Stop):
            v.make(self.src, self.W, {}, self.src)

    def test_reference(self):
        P = []
        for i in range(24):
            P += [("v", .7, 140 + i % 5 * 8), ("s", .16), ("b", .25), ("s", .16)]
        me, ref = os.path.join(self.d, "me.wav"), os.path.join(self.d, "ref")
        v.save(me, speech(P + [("v", .7, 150)]))
        _, log = quiet(v.build_ref, me, ref)
        self.assertEqual(len(v.read_ref(ref)["频谱"]), 17)
        self.assertTrue(os.path.exists(os.path.join(ref, "气口_轻.wav")), log)
        quiet(v.make, self.src, self.W, {"停顿": {"下来": .7}, "气口": ["下来"]}, self.out, ref)
        self.assertGreater(len(v.load(self.out)), SR)

    def test_short_recording_refused(self):
        with self.assertRaises(v.Stop):
            v.build_ref(self.src, os.path.join(self.d, "ref"))


if __name__ == "__main__":
    unittest.main()
