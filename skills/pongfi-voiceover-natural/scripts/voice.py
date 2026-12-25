#!/usr/bin/env python3
"""把 AI 配音调得像真人说话：重点字抬起来，虚词带过去，停顿有长有短，音色往你自己的录音靠。

  python3 voice.py words  听写.json|字幕.srt|字幕.vtt  字时间.json
  python3 voice.py ref    本人录音  我的声音文件夹
  python3 voice.py pauses 配音  字时间.json
  python3 voice.py make   配音  字时间.json  设计.json  输出.wav  [我的声音文件夹]
  python3 voice.py check  配音  字时间.json  [我的声音文件夹]

需要 Python 3.9+、numpy，以及命令行里能用的 ffmpeg。不联网，不改动原文件。
"""
import json, os, re, subprocess, sys, wave
import numpy as np

SR = 48000
SOFT = set("的了是就会也去把给你我们这那到里所以然后吗呢啊嘛吧")
LIFT = .23      # 前后字的高低多拉开多少，设计里的「起伏」再乘上去
SHORT = .07     # 没写进设计的短停顿收到这么长（秒）
EDGE = (2000, 4000, 6000, 8000, 11000, 15000)
CENTER = (3000, 5000, 7000, 9500, 13000)


class Stop(Exception):
    """给用户看的错误"""


# ---------- 读写 ----------
def ff(args, data=None):
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", *args], input=data, capture_output=True)
    except FileNotFoundError:
        raise Stop("没找到 ffmpeg，先装好它")
    if r.returncode:
        raise Stop("ffmpeg 出错：" + r.stderr.decode("utf8", "ignore").strip()[-300:])
    return r


def load(path):
    if not os.path.exists(path):
        raise Stop(f"找不到文件：{path}")
    y = np.frombuffer(ff(["-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]).stdout, "float32").copy()
    if len(y) < SR // 2:
        raise Stop("声音不到半秒，没法处理")
    if abs(y).max() < 1e-3:
        raise Stop("这个文件几乎没有声音")
    return y


def save(path, y):
    with wave.open(path, "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())


def filt(y, af):
    raw = ["-f", "f32le", "-ar", str(SR), "-ac", "1"]
    return np.frombuffer(ff([*raw, "-i", "-", "-af", af, *raw, "-"], y.astype("float32").tobytes()).stdout, "float32").copy()


def lufs(y):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", "ebur128", "-f", "null", "-"],
                       input=y.astype("float32").tobytes(), capture_output=True)
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr.decode("utf8", "ignore"))[-1])


def read_text(path):
    if not os.path.exists(path):
        raise Stop(f"找不到文件：{path}")
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def write_json(path, d):
    with open(path, "w", encoding="utf8") as f:
        json.dump(d, f, ensure_ascii=False)


def read_json(path):
    try:
        return json.loads(read_text(path))
    except ValueError as e:
        raise Stop(f"{os.path.basename(path)} 不是正确的 JSON：{e}")


# ---------- 每个字的开始时间 ----------
PUNCT = re.compile(r"[\s，。！？、；：“”‘’（）《》【】…—,.!?;:\"'()\[\]-]+")


def spread(text, a, b):
    """一段文字平均摊到 a–b 之间；连着的英文、数字算一个"""
    u = re.findall(r"[A-Za-z0-9]+|.", PUNCT.sub("", text))
    return [[c, round(a + (b - a) * i / len(u), 3)] for i, c in enumerate(u)]


def secs(s):
    p = s.strip().replace(",", ".").split(":")
    return sum(float(v) * 60 ** i for i, v in enumerate(reversed(p)))


def words(path):
    """返回 (字时间, 是不是估的)"""
    if path.lower().endswith((".srt", ".vtt")):
        out = []
        for block in re.split(r"\n\s*\n", read_text(path).replace("\r", "")):
            L = block.strip().split("\n")
            k = next((i for i, l in enumerate(L) if "-->" in l), None)
            if k is not None:
                a, b = (secs(v.split()[0]) for v in L[k].split("-->"))
                out += spread(re.sub(r"<[^>]+>", "", "".join(L[k + 1:])), a, b)
        if not out:
            raise Stop("字幕里没读到内容")
        return out, True
    d = read_json(path)
    if isinstance(d, list) and d and isinstance(d[0], list):
        return [[str(c), float(t)] for c, t in d], False
    segs = d.get("segments", []) if isinstance(d, dict) else []
    W = [w for s in segs for w in s.get("words", [])] or (d.get("words", []) if isinstance(d, dict) else [])
    if W:
        return [x for w in W for x in spread(w.get("word", w.get("text", "")), w["start"], w["end"])], False
    if segs:
        return [x for s in segs for x in spread(s["text"], s["start"], s["end"])], True
    raise Stop("没认出这份听写。要带每个词时间的 JSON（Whisper 打开逐词时间），或者 SRT、VTT 字幕")


# ---------- 停顿 ----------
def level(y, h=480):
    return 20 * np.log10(np.sqrt((y[:len(y) // h * h].reshape(-1, h) ** 2).mean(1)) + 1e-7)


def gaps(y):
    e = level(y)
    q, out, i = e < np.percentile(e, 90) - 28, [], 0
    while i < len(q):
        j = i
        while j < len(q) and q[j]:
            j += 1
        if j - i >= 15 and i > 5 and j < len(q) - 5:
            out.append((round(i / 100, 2), round((j - i) / 100, 2)))
        i = max(j, i + 1)
    return out


def crossing(z):
    return np.mean(np.abs(np.diff(np.sign(z)))) / 2 * SR


def rms(z):
    return 20 * np.log10(np.sqrt((z ** 2).mean()) + 1e-7)


def clean(y, g):
    """配音自己念的吸气夹在两个停顿中间，又响又假：两个停顿并成一个，中间去掉。有音高的是字，念得再轻也不动"""
    x, hz = pitch(y)
    e = level(y)
    y, top, out = y.copy(), np.percentile(e, 90), []
    airy = (e < top - 14) & ~(np.interp(np.arange(len(e)) / 100, x, np.isfinite(hz).astype(float)) > .5)
    for a, d in g:
        # 吸气常常紧贴着停顿，中间没有第二段安静：一直很轻又没有音高，就算进停顿里
        i = j = int(round((a + d) * 100))
        while j < len(e) and airy[j]:
            j += 1
        if 20 <= j - i <= 90:
            q = e[j - 12:j]
            k = j - 12 + int(np.where(q < max(q.min() + 3, top - 45))[0][-1])   # 停在下一个字的声母前面
            d = round(k / 100 - a, 2)
        if out and a < sum(out[-1]):
            continue
        if out:
            b = sum(out[-1])
            z = y[int(b * SR):int(a * SR)]
            if a - b < .6 and len(z) > 1:
                v = rms(z) - top
                sung = np.isfinite(hz[(x >= b) & (x < a)]).mean()
                if sung < .15 and (v < -14 or (crossing(z) > 2500 and v < -10)):
                    out[-1] = (out[-1][0], round(a + d - out[-1][0], 2))
                    continue
        out.append((a, d))
    n = 240
    for a, d in out:
        i, j = int((a + .01) * SR), int((a + d - .01) * SR)
        w = np.zeros(j - i)
        w[:n], w[-n:] = np.linspace(1, 0, n), np.linspace(0, 1, n)
        y[i:j] *= w
    return y, out


# ---------- 音高 ----------
def pitch(y, lo=70, hi=380):
    """自相关找音高，再用动态规划选一条最顺的线。返回 (时间, 频率)，没有音高的地方是 nan"""
    r, hop, w = SR // 4, 120, 480            # 降到 12 kHz，10 毫秒一格，40 毫秒窗
    k = np.sinc(np.arange(-24, 25) / 4) * np.hanning(49)
    z = np.convolve(y, k / k.sum(), "same")[::4]
    z = np.pad(z, (w // 2, w))
    i = np.arange(0, len(y) // 4, hop)
    F = z[i[:, None] + np.arange(w)]
    e = np.sqrt((F ** 2).mean(1))
    F = F - F.mean(1, keepdims=True)
    win = np.hanning(w)
    ac = np.fft.irfft(np.abs(np.fft.rfft(F * win, 2 * w)) ** 2)[:, :w]
    aw = np.fft.irfft(np.abs(np.fft.rfft(win, 2 * w)) ** 2)[:w]
    R = ac / (ac[:, :1] + 1e-12) / (aw / aw[0] + 1e-3)
    a, b = r // hi, r // lo
    N = 6
    T, V = np.zeros((len(i), N)), np.full((len(i), N), -9.)
    loud = e > np.percentile(e, 95) * .04
    for t in np.where(loud)[0]:
        q = R[t]
        p = np.where((q[a:b] > q[a - 1:b - 1]) & (q[a:b] >= q[a + 1:b + 1]) & (q[a:b] > .3))[0] + a
        if len(p):
            s = q[p] - .02 * np.log2(p / a)
            p = p[np.argsort(-s)[:N - 1]]
            u = .5 * (q[p - 1] - q[p + 1]) / (q[p - 1] - 2 * q[p] + q[p + 1] - 1e-12)
            T[t, 1:len(p) + 1] = r / (p + np.clip(u, -.5, .5))
            V[t, 1:len(p) + 1] = q[p] - .02 * np.log2(p / a)
    V[:, 0] = .5                              # 第 0 个选项：这一格没有音高
    C, B = V[0].copy(), np.zeros((len(i), N), int)
    for t in range(1, len(i)):
        on, was = T[t][:, None] > 0, T[t - 1][None] > 0
        jump = np.abs(np.log2(np.where(on, T[t][:, None], 1) / np.where(was, T[t - 1][None], 1)))
        S = C[None] - np.where(on & was, .6 * jump, np.where(on != was, .14, 0))
        B[t] = S.argmax(1)
        C = S.max(1) + V[t]
    f, j = np.full(len(i), np.nan), int(C.argmax())
    for t in range(len(i) - 1, -1, -1):
        if T[t, j] > 0:
            f[t] = T[t, j]
        j = B[t, j]
    return i * 4 / SR, f


def semitones(f):
    s = 12 * np.log2(f / np.nanmedian(f))
    s[np.abs(np.nan_to_num(s)) > 12] = np.nan
    return s


def syllables(y, W, g):
    x, hz = pitch(y)
    if np.isfinite(hz).sum() < 20:
        raise Stop("没听到能分析的人声")
    f, out = semitones(hz), []
    for i, (c, a) in enumerate(W):
        b = W[i + 1][1] if i + 1 < len(W) else len(y) / SR
        b = min([b] + [s for s, _ in g if a < s < b])
        q = f[(x >= a) & (x < b)]
        q = q[~np.isnan(q)]
        out.append((c, a, max(b, a + .06), float(np.median(q)) if len(q) > 4 else np.nan))
    return out, x, f, hz


# ---------- 变高低、变长短（时域叠接） ----------
def marks(y, x, hz):
    """一个声带周期放一个记号；没有音高的地方每 5 毫秒一个"""
    n, m, per, t = len(y), [], [], 0
    ok = np.isfinite(hz)
    fi = np.interp(np.arange(0, n, 480) / SR, x[ok], hz[ok])
    vo = np.interp(np.arange(0, n, 480) / SR, x, ok.astype(float)) > .5
    lp = np.convolve(y, np.hanning(41) / np.hanning(41).sum(), "same")
    sign = 1 if abs(np.percentile(lp, 99.9)) >= abs(np.percentile(lp, .1)) else -1
    was = False
    while t < n:
        k = min(len(fi) - 1, t // 480)
        if vo[k]:
            p = SR / fi[k]
            r = int(p * (.18 if was else .5))
            a, b = max(0, t - r), min(n, t + r + 1)
            t = a + int(np.argmax(sign * lp[a:b]))
            if m and t <= m[-1] + p * .5:
                t = int(m[-1] + p)
            was = True
        else:
            p, was = SR * .005, False
        if t >= n:
            break
        m.append(t), per.append(p if vo[k] else -p)
        t += int(p)
    return np.array(m), np.array(per)


def resynth(y, x, hz, shift, seg):
    """shift：各时刻升降几个半音；seg：[(起, 止, 时长倍数)]。返回 (新声音, 旧时间→新时间)"""
    n = len(y) / SR
    T, R = np.arange(0, n + .001, .001), None
    R = np.ones(len(T))
    for a, b, r in seg:
        R[int(a * 1000):int(b * 1000)] = r
    R = np.convolve(np.pad(R, 4, "edge"), np.ones(9) / 9, "valid")
    C = np.concatenate([[0], np.cumsum((R[1:] + R[:-1]) / 2 * .001)])
    m, per = marks(y, x, hz)
    mt = m / SR
    N = int(C[-1] * SR) + SR // 10
    o, s, u, pad = np.zeros(N), np.zeros(N), 0., 2 * SR // 60
    Y = np.pad(y, pad)
    rng = np.random.default_rng(7)
    while u < C[-1]:
        t = np.interp(u, C, T)
        k = min(len(m) - 1, np.searchsorted(mt, t))
        if k and t - mt[k - 1] < mt[k] - t:
            k -= 1
        p = abs(per[k])
        L = int(p)
        g = Y[m[k] + pad - L:m[k] + pad + L + 1]
        w = np.hanning(2 * L + 3)[1:-1]
        c = int(u * SR) + (0 if per[k] > 0 else int(rng.integers(-24, 25)))
        a = max(0, c - L)
        b = min(N, c + L + 1)
        o[a:b] += (g * w)[a - c + L:b - c + L]
        s[a:b] += w[a - c + L:b - c + L]
        u += p / SR / (2 ** (np.interp(t, x, shift) / 12) if per[k] > 0 else 1)
    z = o / np.maximum(s, .35)
    return z[:int(C[-1] * SR)].astype("float32"), lambda a: float(np.interp(a, T, C))


def segments(S, g, n, rate, want):
    D = sorted([(a, b, r) for (_, a, b, _), r in zip(S, rate)] + [(a, a + d, w / d) for (a, d), w in zip(g, want)])
    out, p = [], 0
    for a, b, r in D:
        a, b = max(a, p), min(b, n)
        if b - a > .01:
            out.append((a, b, r))
            p = b
    return out


# ---------- 音色：往本人录音靠 ----------
def buzz(y):
    """各频段的响声有多跟着声带一下一下走：太整齐就像电流声"""
    n = len(y)
    Y, fq = np.fft.rfft(y), np.fft.rfftfreq(n, 1 / SR)
    w, h, F = int(.04 * SR), int(.02 * SR), []
    win = np.hanning(w)
    lo = np.fft.irfft(Y * ((fq > 70) & (fq < 900)), n)
    cr = np.fft.irfft(np.abs(np.fft.rfft(win, 2 * w)) ** 2)[:w]
    cr /= cr[0]

    def auto(z):
        r = np.fft.irfft(np.abs(np.fft.rfft((z - z.mean()) * win, 2 * w)) ** 2)[:w]
        return r / (r[0] + 1e-12)
    for i in range(0, n - w, h):
        z = lo[i:i + w]
        if np.sqrt((z ** 2).mean()) >= .02:
            r = auto(z)
            k = SR // 300 + int(np.argmax(r[SR // 300:SR // 75]))
            if r[k] > .5:
                F.append((i, k))
    out = []
    for a, b in zip(EDGE, EDGE[1:]):
        X, m = np.zeros(n, complex), (fq > a) & (fq < b)
        X[:len(fq)] = 2 * Y * m
        e = np.abs(np.fft.ifft(X))
        v = [(auto(e[i:i + w])[k - 6:k + 7] / cr[k - 6:k + 7]).max() for i, k in F]
        out.append(round(float(np.median(v)), 3) if v else 0.)
    return out


def stft(y, w=512, h=128):
    y, win = np.pad(y, (w, w)), np.hanning(w + 1)[:-1]
    i = np.arange(0, len(y) - w, h)
    return np.fft.rfft(y[i[:, None] + np.arange(w)] * win, axis=1), len(y)


def istft(X, n, w=512, h=128):
    win = np.hanning(w + 1)[:-1]
    z, o, s = np.fft.irfft(X, w, axis=1) * win, np.zeros(n), np.zeros(n)
    for k in range(len(z)):
        o[k * h:k * h + w] += z[k]
        s[k * h:k * h + w] += win ** 2
    return (o / np.maximum(s, 1e-3))[w:n - w]


def debuzz(y, m):
    """高频里一部分换成同样响、同样起伏的气流声。m 是各频段换掉的比例"""
    X, n = stft(y)
    f, A = np.fft.rfftfreq(512, 1 / SR), np.abs(X) ** 2
    k = np.hanning(7)[1:-1]
    E = np.apply_along_axis(lambda v: np.convolve(v, k / k.sum(), "same"), 0, A)
    N, _ = stft(np.random.default_rng(3).standard_normal(n - 1024))
    N /= np.sqrt((np.abs(N) ** 2).mean())
    g = np.interp(f, (1800,) + CENTER, (0,) + tuple(m))
    g[f < 1800] = 0
    return istft(X * np.sqrt(1 - g) + N * np.sqrt(E * g), n)[:len(y)].astype("float32")


def spectrum(y):
    w, E = 4096, []
    for i in range(0, len(y) - w, 2048):
        z = y[i:i + w]
        if np.sqrt((z ** 2).mean()) > .012:
            E.append(np.abs(np.fft.rfft(z * np.hanning(w))) ** 2)
    if not E:
        raise Stop("声音太轻，量不出音色")
    p, fr = np.mean(E, 0), np.fft.rfftfreq(w, 1 / SR)
    c = 63 * 2 ** (np.arange(17) / 2)
    b = np.array([10 * np.log10(p[(fr > a / 1.19) & (fr < a * 1.19)].mean() + 1e-12) for a in c])
    return c, b - b[(c > 200) & (c < 4000)].mean()


def finish(y, ref):
    if ref:
        c, b = spectrum(y)
        d = np.clip(np.array(ref["频谱"]) - b, -3, 3)
        d[c < 80] = np.minimum(d[c < 80], 0)
        f = np.fft.rfftfreq(len(y), 1 / SR)
        g = np.interp(np.log2(np.maximum(f, 20)), np.log2(c), d)
        y = np.fft.irfft(np.fft.rfft(y) * 10 ** (g / 20), len(y)).astype("float32")
    y = filt(y, "volume=-8dB,highpass=f=75")
    if ref:
        z, m = y[:12 * SR], np.array([.05, .05, .05, .05, 0])
        for _ in range(3):
            m = np.clip(m + 1.6 * (np.array(buzz(debuzz(z, m))) - np.array(ref["电流感"])), 0, .7)
        y = debuzz(y, m)
    y = filt(y, f"volume={-16 - lufs(y):.2f}dB,alimiter=limit=0.82:level=false:attack=3:release=60")
    k = np.hanning(33)                        # 很轻的底噪，免得停顿处死静
    return y + np.convolve(np.random.default_rng(5).standard_normal(len(y)), k / k.sum(), "same") * .0006


# ---------- 本人声音的参考 ----------
def find_breaths(y, g):
    """真录音里夹在停顿中间的吸气"""
    top, out = np.percentile(level(y), 90), []
    for (a, d), (b, _) in zip(g, g[1:]):
        z = y[int((a + d) * SR):int(b * SR)]
        if .12 < b - a - d < .6 and -42 < rms(z) - top < -14 and crossing(z) > 1500 and np.isfinite(pitch(np.pad(z, SR // 4))[1]).mean() < .15:
            z, k = z * 10 ** ((-16 - lufs(y)) / 20), int(.03 * SR)
            z[:k] *= np.linspace(0, 1, k)
            z[-k:] *= np.linspace(1, 0, k)
            out.append(z)
    return sorted(out, key=len)


def build_ref(src, folder):
    y = load(src)
    if len(y) < 20 * SR:
        raise Stop("录音太短。要本人正常说话、没有配乐的录音，20 秒以上，一两分钟更好")
    os.makedirs(folder, exist_ok=True)
    y = y[:180 * SR]
    y = y * 10 ** ((-24 - lufs(y)) / 20)
    ref = {"频谱": [round(float(v), 2) for v in spectrum(y)[1]], "电流感": buzz(y[:60 * SR])}
    B = find_breaths(y, gaps(y))
    if B:
        save(os.path.join(folder, "气口_轻.wav"), B[len(B) // 4])
        save(os.path.join(folder, "气口_深.wav"), B[len(B) * 3 // 4])
    write_json(os.path.join(folder, "参考.json"), ref)
    print(f"参考建好了：{folder}\n找到 {len(B)} 个吸气声" + ("，挑了一轻一深" if B else "，这次不放气口。想要的话换一段有换气声的录音"))


def read_ref(folder):
    if not folder:
        return None
    r = read_json(os.path.join(folder, "参考.json"))
    if len(r.get("频谱", [])) != 17 or len(r.get("电流感", [])) != 5:
        raise Stop("参考.json 不完整，用 ref 重新建一次")
    return r


# ---------- 主流程 ----------
def snap(W, g):
    """听写的时间会偏：刚到停顿跟前才开始的字，其实是停顿后面那个字"""
    W, last = [list(w) for w in W], -1.
    for a, d in g:
        for w in W:
            if a - .05 <= w[1] < a + d:
                w[1] = a + d
    for w in W:                               # 挪完可能撞在一起，往后错开一点
        w[1] = last = max(w[1], last + .02)
    return W


def before(W, t):
    """停顿前最后两个字"""
    m = sum(s < t for _, s in W)
    return m, "".join(c for c, _ in W[max(0, m - 2):m])


def dial(plan, key, lo, hi):
    """设计里的倍数，1 是默认"""
    v = plan.get(key, 1)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        raise Stop(f"「{key}」要写 {lo} 到 {hi} 之间的数，1 是默认")
    return float(v)


def make(src, W, plan, out, folder=None):
    ref = read_ref(folder)
    if not isinstance(plan, dict):
        raise Stop('设计要写成 {"重点": [], "停顿": {}, "气口": []}')
    lift, speed = dial(plan, "起伏", 0, 3), dial(plan, "语速", .7, 1.4)
    if os.path.exists(out) and os.path.samefile(src, out):
        raise Stop("输出不能和原文件同名")
    y = load(src)
    if W[-1][1] > len(y) / SR + .5:
        raise Stop("字时间比声音还长，是不是拿错了文件")
    old = dict(gaps(y))
    y, g = clean(y, list(old.items()))
    breaths = sum(d - old.get(a, d) > .15 for a, d in g)
    n, W = len(y) / SR, snap(W, g)
    S, x, f, hz = syllables(y, W, g)
    text, where = "", []
    for i, (c, *_) in enumerate(S):
        text += c
        where += [i] * len(c)
    k, miss = np.zeros(len(S)), []
    for w in plan.get("重点", []):
        w = PUNCT.sub("", w)
        i = text.find(w) if w else -1
        if i < 0:
            miss.append(w)
        elif text.count(w) > 1:
            print(f"「{w}」出现了 {text.count(w)} 次，每次都会说重。只想重一处，就多写几个字")
        while i >= 0:
            k[where[i:i + len(w)]] = 1
            i = text.find(w, i + 1)
    for w in miss:
        print(f"没找到重点词：{w}（听写可能写成了别的字，按听写的写法改）")
    if k.mean() > .4:
        print("重点太多了，都重等于没有重点，建议一句只留一两个")
    k = np.array([-1 if v == 0 and s[0] in SOFT else v for v, s in zip(k, S)])
    mid, ok = np.array([(a + b) / 2 for _, a, b, _ in S]), ~np.isnan(f)
    fi = np.interp(x, x[ok], f[ok])
    w = np.exp(-.5 * (np.arange(-90, 91) / 32) ** 2)
    slow = np.convolve(np.pad(fi, 90, "edge"), w / w.sum(), "valid")
    have = np.array([not np.isnan(s[3]) for s in S])
    sv = np.interp(x, mid[have], np.array([s[3] for s in S])[have])
    acc = np.clip(np.interp(x, mid, k), 0, 1)
    shift = np.clip(LIFT * lift * (sv - slow) + .12 * slow + np.where(sv > slow, 1, .3) * acc * .7, -3.5, 3.5)
    shift = np.convolve(np.pad(shift, 2, "edge"), np.ones(5) / 5, "valid")
    ends = [before(W, a)[1] for a, _ in g]
    P = plan.get("停顿", {})
    for e in list(P) + plan.get("气口", []):
        if e not in ends:
            print(f"没找到停在「{e}」后面的停顿，先用 pauses 看一遍")
        elif ends.count(e) > 1:
            print(f"停在「{e}」后面的有 {ends.count(e)} 处，会一起改")
    want = [min(2., max(.03, float(P[e]))) if e in P else SHORT if d < .35 else d for e, (_, d) in zip(ends, g)]
    gain = np.interp(np.arange(len(y)) / SR, np.r_[0, mid, n], np.r_[0, np.where(k > 0, 2., np.where(k < 0, -2.2, 0)), 0])
    rate = np.where(k > 0, 1.3, np.where(k < 0, .93, 1.08)) / speed
    z, at = resynth((y * 10 ** (gain / 20)).astype("float32"), x, hz, shift, segments(S, g, n, rate, want))
    o = finish(z, ref)
    for e, (a, d), v in zip(ends, g, want):
        if e not in plan.get("气口", []):
            continue
        p = os.path.join(folder or "", "气口_轻.wav" if v < .8 else "气口_深.wav")
        if not folder or not os.path.exists(p):
            print("没有本人的吸气声，气口跳过")
            break
        q, j = load_breath(p), int((at(a + d) - .03) * SR)
        if v * SR < len(q) + 1500 or j < len(q):
            print(f"「{e}」后面停得太短，放不下气口")
            continue
        o[j - len(q):j] += q
    save(out, o * min(1, .84 / abs(o).max()))
    m = len(o) / SR
    print(f"做好了：{out}\n{n:.1f} 秒 → {m:.1f} 秒，停顿 {len(g)} 处，去掉像吸气的声音 {breaths} 处")
    if abs(m / n - 1) > .08:
        print(f"比原来{'长' if m > n else '短'}了 {abs(m / n - 1) * 100:.0f}%。要和原来差不多长，把「语速」改成 {min(1.4, max(.7, speed * m / n)):.2f} 左右")
    print("响度统一到 -16 LUFS，75 赫兹以下的杂音滤掉了。" + ("音色按本人录音调过" if ref else "没有本人录音，没调音色"))


def load_breath(p):
    return np.frombuffer(ff(["-i", p, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]).stdout, "float32")


def stats(y, W):
    g = gaps(y)
    S, *_ = syllables(y, snap(W, g), g)
    v, t = np.array([s[3] for s in S]), np.diff([s[1] for s in S])
    t = t[(t > .05) & (t < .45)]
    return float(np.nanmean(np.abs(np.diff(v)))), float(100 * (t < .13).mean()) if len(t) else 0.


def main(a):
    need = {"words": (2, 2), "ref": (2, 2), "pauses": (2, 2), "make": (4, 5), "check": (2, 3)}
    if not a or a[0] not in need or not need[a[0]][0] <= len(a) - 1 <= need[a[0]][1]:
        print(__doc__)
        return 2
    c, *a = a
    if c == "words":
        W, rough = words(a[0])
        write_json(a[1], W)
        print("".join(x for x, _ in W))
        if rough:
            print("注意：时间是按整句平均估的，轻重会对不准。最好用带逐词时间的听写")
    elif c == "ref":
        build_ref(*a)
    else:
        W = words(a[1])[0]
        if len(W) < 2:
            raise Stop("字时间里至少要有两个字")
        if c == "make":
            make(a[0], W, read_json(a[2]), a[3], a[4] if len(a) > 4 else None)
        elif c == "pauses":
            y = load(a[0])
            g = clean(y, gaps(y))[1]
            W = snap(W, g)
            for t, d in g:
                m, e = before(W, t)
                print(f"{t:7.2f} 秒  停 {d:.2f}  {e}｜{''.join(x for x, _ in W[m:m + 4])}")
        else:
            y = load(a[0])
            d, s = stats(y, W)
            print(f"前后字高低差 {d:.2f} 半音；短字占 {s:.0f}%；每秒 {sum(len(c) for c, _ in W) / (len(y) / SR):.1f} 个字。\n同一段话的真人录音也这样查一遍，两边一比才知道差多少")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Stop as e:
        print("停下了：" + str(e), file=sys.stderr)
        sys.exit(1)
