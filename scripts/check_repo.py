#!/usr/bin/env python3
"""检查仓库该有的都有：说明、许可、链接、表格、测试，并查有没有漏进去的私人信息。只用自带的库。"""
import ast, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LICENSE = "PolyForm-Noncommercial-1.0.0"
NOTICE = "Required Notice: Copyright (c) 2026 Pongfi (https://github.com/PongFi/Pongfi-Skills)"
NEED = ("README.md", "README.en.md", "LICENSE", "CHANGELOG.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "SECURITY.md", "CITATION.cff",
        ".github/PULL_REQUEST_TEMPLATE.md", ".github/ISSUE_TEMPLATE/config.yml", ".github/workflows/test.yml")
SECTIONS = ("版权", "请勿商用", "npx -y skills@latest add PongFi/Pongfi-Skills --skill ")
SECRET = (r"sk-[A-Za-z0-9_-]{20,}", r"gh[pousr]_[A-Za-z0-9]{20,}", r"AKIA[A-Z0-9]{16}", r"-----BEGIN [A-Z ]*PRIVATE KEY", r"/Users/(?!you\b)[A-Za-z0-9]+/",
          r"(?<!\d)1[3-9]\d{9}(?!\d)", r"[\w.+-]+@(?!example\.)(?:gmail|qq|163|126|outlook|hotmail)\.com")
ALLOW = ("pongfi.ai@gmail.com", "13800000000", "13800138000")   # 公开邮箱；测试里的假号码

bad = []


def no(ok, msg):
    if not ok:
        bad.append(msg)


def text(p):
    return (ROOT / p).read_text(encoding="utf-8")


files = [ROOT / f for f in subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True,
                                         text=True, encoding="utf-8", check=True).stdout.splitlines() if (ROOT / f).is_file()]
real = [f.resolve() for f in files]   # 只认会传上去的文件，空文件夹不算
for f in NEED:
    no((ROOT / f).is_file(), f"缺文件：{f}")
no(text("LICENSE").startswith(NOTICE) and "# PolyForm Noncommercial License 1.0.0" in text("LICENSE"), "LICENSE 不对")
skills = sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))
for f in ("README.md", "README.en.md"):
    no(set(re.findall(r"^\| \[[^\]]+\]\(skills/([\w-]+)/\)", text(f), re.M)) == {s.name for s in skills}, f"{f} 的表格和技能文件夹对不上")
    no(NOTICE in text(f), f"{f} 没写版权声明")
for s in skills:
    head = (s / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    get = lambda k: (re.search(rf"^{k}: *(.+)$", head, re.M) or [None, ""])[1].strip().strip("\"'")
    no(get("name") == s.name, f"{s.name}：头部名字和文件夹不一样")
    no(get("license") == LICENSE, f"{s.name}：头部没写许可")
    no(0 < len(get("description")) <= 1024, f"{s.name}：description 是空的或太长")
    no(re.fullmatch(r"\d+\.\d+\.\d+", get("version")), f"{s.name}：版本号不对")
    no(any((s / "tests").glob("test_*.py")), f"{s.name}：没有测试")
    r = s / "README.md"
    no(r.is_file(), f"{s.name}：没有使用说明")
    if r.is_file():
        t = r.read_text(encoding="utf-8")
        for w in SECTIONS + (NOTICE,):
            no(w in t, f"{s.name}：说明里缺「{w}」")
for p in files:
    rel = p.relative_to(ROOT)
    try:
        t = p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        continue
    for w in SECRET:
        for m in re.findall(w, t):
            no(m in ALLOW, f"{rel}：像是私人信息（{m[:6]}…）")
    if p.suffix == ".md":
        for link in re.findall(r"\]\((?!https?:|mailto:|#)([^)\s#]+)", re.sub(r"```.*?```", "", t, flags=re.S)):
            q = (p.parent / link).resolve()
            no(any(f == q or q in f.parents for f in real), f"{rel}：链接打不开 {link}")
        no(t.count("```") % 2 == 0, f"{rel}：代码块没有收尾")
    if p.suffix == ".py":
        try:
            ast.parse(t, feature_version=(3, 9))
        except SyntaxError as e:
            no(False, f"{rel}：第 {e.lineno} 行有语法错误")
print("\n".join(bad) if bad else f"通过：{len(skills)} 个技能，{len(files)} 个文件")
sys.exit(bool(bad))
