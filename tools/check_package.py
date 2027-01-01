#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Benchmark package self-check (#10753 星港行情走势数据看板 · 行情走势 Visual Coding 数据看板 · 困难).

Usage (from anywhere):
    python tools/check_package.py                # check + write package-report.json
    python tools/check_package.py --no-write     # check only, do not touch package-report.json

Four parts (逐条对应客户「四部分齐全」):
    1. task          原始需求 TASK.md（三轮委托 + 非目标 + 交付物 + 5 条验收映射）+ MARKET_SPEC.md 规格
                     + 输入素材（3+3 设计稿、market-config.json、8 段公开样例脚本 scenarios.json、起始骨架 starter）
    2. solution      参考成品 solution/reference/（零依赖静态站点：index.html/css/5 js/README/Node 测试/fixture）
                     + reference-solution.patch（starter → reference，可 git apply）+ DESIGN.md + BENCHMARKS.md
    3. verification  rubric.md/json（52 条是/否）+ 独立 verifier（oracle.py / run_verifier.py / q_scenarios.py / goldens.json 20 场景）
                     + 判别套件（ALT 第二套正确实现 + S1–S9 偷懒变体）+ report/starter-report/discrimination-report/mutation-report + evidence
    4. provenance    README / SOURCES / LICENSE（MIT + AI 训练/评测/改写授权）/ THIRD-PARTY / UNIQUENESS
                     + tools（gen_assets/gen_goldens/crosscheck/check_package/make_manifest/mutate_tests）+ logs 原始输出
                     + Harbor extras（environment/task.toml/instruction.md/tests/solution/solve.sh/milestones/audit/trial/records）+ MANIFEST.sha256

Exit code 0 iff all checks pass (and the MANIFEST verifies, if present).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT_NAME = "package-report.json"
MANIFEST_NAME = "MANIFEST.sha256"
EXCLUDED_DIRS = {"node_modules", "__pycache__", ".pytest_cache", ".git", ".venv", "venv", ".work", ".tmp"}
EXCLUDED_FILES = {MANIFEST_NAME, ".DS_Store", "Thumbs.db"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}

REF_FILES = [
    "index.html", "css/style.css", "js/data.js", "js/indicators.js", "js/engine.js", "js/chart.js", "js/app.js",
    "README.md", "tests/market.test.js", "tests/fixtures/engine-goldens.json",
]
STARTER_FILES = ["task/starter/index.html"]
RUBRIC_IDS = (
    ["V%02d" % i for i in range(1, 13)]
    + ["F%02d" % i for i in range(1, 15)]
    + ["Q%02d" % i for i in range(1, 21)]
    + ["S%02d" % i for i in range(1, 7)]
)
VARIANTS = ["ALT"] + ["S%d" % i for i in range(1, 10)]
LOGS_REQUIRED = [
    "verifier-reference.log", "verifier-starter.log", "discrimination.log", "mutation.log", "node-test.log",
    "clean-repro.log", "check_package.log", "gen-assets-check.log", "crosscheck.log", "milestones.log", "model-trial.log",
]
EVIDENCE_REQUIRED = ["v01-overview-1440.png", "v06-crosshair-1440.png", "v09-macd-boll-1440.png", "s03-replay-1440.png"]


class Check:
    def __init__(self, item, ok, detail=""):
        self.item, self.ok, self.detail = item, bool(ok), str(detail)[:240]

    def as_dict(self):
        return {"item": self.item, "ok": self.ok, "detail": self.detail}


def is_excluded(rel: Path) -> bool:
    if any(part in EXCLUDED_DIRS for part in rel.parts[:-1]):
        return True
    if rel.name in EXCLUDED_FILES or rel.suffix in EXCLUDED_SUFFIXES:
        return True
    return False


def package_files():
    out = []
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if is_excluded(rel):
            continue
        out.append(rel)
    out.sort(key=lambda r: r.as_posix())
    return out


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(rel):
    p = ROOT / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""


def exists(rel):
    return (ROOT / rel).exists()


def load_json(rel):
    try:
        return json.loads(read_text(rel))
    except Exception:
        return None


# ------------------------------------------------------------------ part 1
def check_task():
    c = []
    t = read_text("task/TASK.md")
    keys = ["第 1 轮", "第 2 轮", "第 3 轮", "非目标", "验收标准", "window.__scope"]
    c.append(Check("task/TASK.md: 三轮委托 + 非目标 + 验收标准 + 接口", bool(t) and all(k in t for k in keys), "missing: " + ", ".join(k for k in keys if k not in t)))
    spec = read_text("task/docs/MARKET_SPEC.md")
    skeys = ["0x5EED2028", "0x6D2B79F5", "mulberry32", "TICKS_PER_BAR", "aggregate1m", "aggregate(",
             "ms-snapshot-v1", "window.__scope", "ms_board_layout", "Wilder", "VWAP", "BOLL", "MACD", "#E53935", "#2EA043"]
    c.append(Check("task/docs/MARKET_SPEC.md: 数值/PRNG/聚合/指标/接口/快照/DOM/配色规格齐全", all(k in spec for k in skeys), "missing: " + ", ".join(k for k in skeys if k not in spec)))
    base = read_text("task/docs/baseline.md")
    repro = read_text("task/docs/repro.md")
    c.append(Check("task/docs/baseline.md + repro.md（含环境 Node v22.23.2 / Playwright / Chrome 与如实披露）",
                   exists("task/docs/baseline.md") and exists("task/docs/repro.md") and "Node v22.23.2" in base and "Playwright" in base and "Chrome" in base and "未在容器中执行" in repro))
    wf = [f for k in ("overview", "crosshair", "indicators") for f in ("task/docs/wireframes/%s.svg" % k, "task/docs/wireframes/%s.png" % k)]
    missing = [f for f in wf if not exists(f) or (ROOT / f).stat().st_size < 300]
    c.append(Check("task/docs/wireframes: 3 SVG + 3 PNG 设计稿（>300 B）", not missing, "missing: " + ", ".join(missing)))
    cfg = load_json("task/data/market-config.json") or {}
    const = cfg.get("constants") or {}
    ok_cfg = (cfg.get("format") == "ms-config-v1" and len(cfg.get("symbols", [])) == 6 and const.get("TOTAL_BARS") == 2520
              and const.get("SEED_BASE") == 0x5EED2028 and abs(float(const.get("DIVISOR", 0)) - 2.10155) < 1e-9
              and abs(float(const.get("BASE_MS", 0)) - 1776695400000) < 1 and cfg.get("layout", {}).get("main", {}).get("w") == 1200
              and cfg.get("colors", {}).get("up") == "#E53935" and cfg.get("colors", {}).get("down") == "#2EA043"
              and cfg.get("dom", {}).get("local_storage_key") == "ms_board_layout" and len(cfg.get("api", {}).get("methods", [])) == 11)
    c.append(Check("task/data/market-config.json: ms-config-v1 / 6 标的 / SEED_BASE 0x5EED2028 / DIVISOR 2.10155 / 布局配色 / 11 接口", ok_cfg))
    sc = load_json("task/data/inputs/scenarios.json") or {}
    scs = sc.get("scenarios", [])
    ok_sc = (sc.get("format") == "ms-scenario-v1" and len(scs) == 8 and [x.get("id") for x in scs] == ["P%d" % i for i in range(1, 9)]
             and all(isinstance(x.get("ops"), list) and x["ops"] and x["ops"][0][0] == "reset" for x in scs)
             and "expected" not in json.dumps(sc))
    c.append(Check("task/data/inputs/scenarios.json: 8 段公开样例脚本 ms-scenario-v1（仅输入 ops，无期望值）", ok_sc))
    st = read_text("task/starter/index.html")
    c.append(Check("task/starter 起始骨架存在（仅占位页）", bool(st) and "起始骨架" in st and "canvas" not in st.lower()))
    return c


# ------------------------------------------------------------------ part 2
def check_solution():
    c = []
    miss = [f for f in REF_FILES if not exists("solution/reference/" + f)]
    c.append(Check("solution/reference: 10 个参考成品文件齐全（HTML/CSS/5 JS/README/Node 测试/fixture）", not miss, "missing: " + ", ".join(miss)))
    html = read_text("solution/reference/index.html")
    need = ['id="cv-main"', 'width="1200"', 'height="640"', 'id="cv-vol"', 'height="140"', 'id="cv-sub"', 'height="180"',
            'id="symbol-select"', 'id="tf-select"', 'id="chk-ma5"', 'id="chk-ma20"', 'id="chk-boll"', 'id="sub-select"',
            'id="btn-zoomin"', 'id="btn-zoomout"', 'id="btn-left"', 'id="btn-right"', 'id="btn-live"',
            'id="stats-panel"', 'id="st-chg"', 'id="lg-xhair"', 'id="quote-list"', 'js/data.js', 'js/indicators.js',
            'js/engine.js', 'js/chart.js', 'js/app.js', 'rel="icon" href="data:,"']
    c.append(Check("index.html: 3 画布 1200×640/140/180 + 工具栏/统计/图例/行情列表 DOM 契约 + 5 脚本引入", all(k in html for k in need), "missing: " + ", ".join(k for k in need if k not in html)))
    data = read_text("solution/reference/js/data.js")
    dkeys = ["mulberry32", "0x6D2B79F5", "SEED_BASE", "0x5EED2028", "genStream", "genIndex", "aggregate1m", "aggregate(", "function r3", "isSessionOpen"]
    c.append(Check("js/data.js: mulberry32 + SEED_BASE + 6 标的流/指数 + 1m/多周期聚合 + r3 + 时段", all(k in data for k in dkeys), "missing: " + ", ".join(k for k in dkeys if k not in data)))
    ind = read_text("solution/reference/js/indicators.js")
    ikeys = ["function sma", "function emaSeries", "function rsiAt", "function macdSeries", "function bollAt", "function vwapSeries", "bars[i].so"]
    c.append(Check("js/indicators.js: SMA/EMA(SMA 播种)/RSI(Wilder)/MACD/BOLL/VWAP(时段重置)", all(k in ind for k in ikeys), "missing: " + ", ".join(k for k in ikeys if k not in ind)))
    eng = read_text("solution/reference/js/engine.js")
    ekeys = ["Engine.prototype.reset", "Engine.prototype.setTimeframe", "Engine.prototype.advance", "Engine.prototype.setViewport",
             "Engine.prototype.panBar", "Engine.prototype.zoomIn", "Engine.prototype.zoomOut", "Engine.prototype.setCrosshair",
             "Engine.prototype.setOverlays", "Engine.prototype.snapshot", "ms-snapshot-v1", "LAYOUT"]
    nondet = [w for w in ("Math.random(", "new Date", "Date.now", "performance.now") if w in data or w in ind or w in eng]
    c.append(Check("js/engine.js: 状态机 11 方法 + snapshot ms-snapshot-v1（数据/指标/引擎无 Math.random/日期调用）", all(k in eng for k in ekeys) and not nondet, "missing: " + ", ".join([k for k in ekeys if k not in eng] + nondet)))
    app = read_text("solution/reference/js/app.js")
    akeys = ["window.__scope", "ms_board_layout", "setInterval", "mousemove", "mousedown", "localStorage"]
    c.append(Check("js/app.js: window.__scope + ms_board_layout 持久化 + 实时定时器 + 十字光标/拖动事件", all(k in app for k in akeys), "missing: " + ", ".join(k for k in akeys if k not in app)))
    ext = []
    for rel in ["index.html", "css/style.css", "js/data.js", "js/indicators.js", "js/engine.js", "js/chart.js", "js/app.js"]:
        s = read_text("solution/reference/" + rel)
        for bad in ("http://", "https://", "//cdn", "@import url"):
            if bad in s:
                ext.append(rel + ":" + bad)
    c.append(Check("参考成品零外部链接/网络请求（离线可运行，favicon 为空 data URL）", not ext, "found: " + ", ".join(ext)))
    patch = ROOT / "solution" / "reference-solution.patch"
    ptxt = patch.read_text(encoding="utf-8", errors="replace") if patch.is_file() else ""
    ok_patch = patch.is_file() and patch.stat().st_size > 3000 and "diff --git" in ptxt and "index.html" in ptxt
    if ok_patch:
        try:
            tmp = Path(tempfile.mkdtemp(prefix="ms_patch_"))
            shutil.copyfile(ROOT / "task" / "starter" / "index.html", tmp / "index.html")
            r = subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--whitespace=nowarn", str(patch)], cwd=str(tmp), capture_output=True, text=True, timeout=60)
            if r.returncode == 0:
                for rel in REF_FILES:
                    a = tmp / rel
                    b = ROOT / "solution" / "reference" / rel
                    if not a.is_file() or a.read_bytes() != b.read_bytes():
                        ok_patch = False
                        break
            else:
                ok_patch = False
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            # git not available: fall back to content check only
            pass
    c.append(Check("solution/reference-solution.patch: starter → reference 统一 diff，git apply 后与参考成品逐字节一致", ok_patch))
    c.append(Check("solution/DESIGN.md + BENCHMARKS.md（>1500 字符）", len(read_text("solution/DESIGN.md")) > 1500 and len(read_text("solution/BENCHMARKS.md")) > 1500))
    return c


# ------------------------------------------------------------------ part 3
def check_verification():
    c = []
    rub = load_json("rubric.json") or {}
    items = rub.get("items") or []
    ids = [i.get("id") for i in items]
    all_fields = all(i.get("criterion") and i.get("method") and i.get("threshold") and i.get("evidence") and i.get("auto_check") == i.get("id") for i in items)
    c.append(Check("rubric.md + rubric.json: 52 条是/否条目（V12/F14/Q20/S6），每条含判定方法/阈值/证据", ids == RUBRIC_IDS and "52" in read_text("rubric.md") and exists("rubric.md") and all_fields, "ids=%d" % len(ids)))
    for f in ["verifier/oracle.py", "verifier/run_verifier.py", "verifier/q_scenarios.py", "verifier/check_discrimination.py", "verifier/goldens.json"]:
        if not exists(f):
            c.append(Check("verifier file " + f, False, "missing"))
    gold = load_json("verifier/goldens.json") or {}
    gids = [x.get("id") for x in gold.get("checks", [])]
    c.append(Check("verifier/goldens.json: 20 个 Q 场景（Q01–Q20）含 oracle 期望快照", gids == ["Q%02d" % i for i in range(1, 21)] and all(x.get("expected_snaps") is not None and x.get("expected_final") for x in gold.get("checks", [])), "count=%d" % len(gids)))
    ora = read_text("verifier/oracle.py")
    c.append(Check("verifier/oracle.py: 独立 Python oracle（不引用参考 JS、纯标准库、含 PRNG/聚合/指标/Engine/run_ops）",
                   all(k in ora for k in ["class Engine", "0x6D2B79F5", "0x5EED2028", "def snapshot", "def run_ops", "def aggregate(", "def rsi_at", "def boll_at"]) and "subprocess" not in ora and "require(" not in ora))
    var_missing = [v for v in VARIANTS if not exists("verifier/variants/%s/variant.json" % v)]
    c.append(Check("verifier/variants: ALT + S1–S9 共 10 个变体配置（S* 均含 must_fail）", not var_missing and all(len((load_json("verifier/variants/%s/variant.json" % v) or {}).get("must_fail", [])) > 0 for v in VARIANTS[1:]), "missing: " + ", ".join(var_missing)))
    c.append(Check("verifier/variants/ALT/engine_alt.js 存在（第二套正确实现，闭包/状态对象式）", exists("verifier/variants/ALT/engine_alt.js") and (ROOT / "verifier/variants/ALT/engine_alt.js").stat().st_size > 4000))
    rep = load_json("verifier/report.json") or {}
    s = rep.get("summary") or {}
    rids = [x.get("id") for x in rep.get("checks", [])]
    gr = s.get("groups") or {}
    c.append(Check("verifier/report.json: reference 52/52 PASS（52 个 check id 齐全，V12/F14/Q20/S6）",
                   s.get("overall") == "PASS" and s.get("passed") == 52 and s.get("total") == 52 and rids == RUBRIC_IDS
                   and gr.get("V", {}).get("total") == 12 and gr.get("F", {}).get("total") == 14 and gr.get("Q", {}).get("total") == 20 and gr.get("S", {}).get("total") == 6,
                   json.dumps(s.get("groups"), ensure_ascii=False)))
    st = load_json("verifier/starter-report.json") or {}
    ss = st.get("summary") or {}
    spass = [x.get("id") for x in st.get("checks", []) if x.get("ok")]
    c.append(Check("verifier/starter-report.json: 空提交骨架 FAIL 且仅 V02/S02 通过（≤5/52）",
                   ss.get("overall") == "FAIL" and isinstance(ss.get("passed"), int) and ss.get("passed") <= 5 and spass == ["V02", "S02"], "passed=%s/52 ids=%s" % (ss.get("passed"), spass)))
    disc = load_json("verifier/discrimination-report.json") or {}
    vs = {v.get("id"): v for v in disc.get("variants", [])}
    ok_disc = disc.get("ok") is True and len(vs) == 10 and vs.get("ALT", {}).get("actual_overall") == "PASS" and vs.get("ALT", {}).get("passed") == 52
    bad_s = [vid for vid in VARIANTS[1:] if vs.get(vid, {}).get("actual_overall") != "FAIL" or vs.get(vid, {}).get("missed_must_fail") or vs.get(vid, {}).get("broken_must_pass") or vs.get(vid, {}).get("ok") is not True]
    c.append(Check("verifier/discrimination-report.json: ALT 52/52 PASS；S1–S9 全部 FAIL 且命中 must_fail/不误伤 must_pass", ok_disc and not bad_s, "bad: " + ", ".join(bad_s)))
    mut = load_json("verifier/mutation-report.json") or {}
    ms = mut.get("summary") or {}
    mm = mut.get("mutants") or []
    c.append(Check("verifier/mutation-report.json: ≥10 个变异体全部被杀死（expected_kill 全部 FAIL）",
                   mut.get("ok") is True and len(mm) >= 10 and ms.get("killed") == len(mm) and all(x.get("killed") is True for x in mm),
                   "killed=%s/%s" % (ms.get("killed"), len(mm))))
    ev_missing = [f for f in EVIDENCE_REQUIRED if not exists("verifier/evidence/" + f) or (ROOT / "verifier/evidence" / f).stat().st_size < 4000]
    c.append(Check("verifier/evidence: 4 张真实截图（v01/v06/v09/s03，>4 KB）", not ev_missing, "missing: " + ", ".join(ev_missing)))
    miss_logs = [f for f in LOGS_REQUIRED if not exists("logs/" + f) or (ROOT / "logs" / f).stat().st_size < 20]
    c.append(Check("logs/: 11 份原始输出（verifier×2、discrimination、mutation、node-test、clean-repro、check_package、gen-assets-check、crosscheck、milestones、model-trial）", not miss_logs, "missing: " + ", ".join(miss_logs)))
    return c


# ------------------------------------------------------------------ part 4
def check_provenance():
    c = []
    rd = read_text("README.md")
    c.append(Check("README.md 存在且描述包结构/四部分/验证方法（>1500 字符）", len(rd) > 1500 and "52/52" in rd and "check_package" in rd))
    lic = read_text("LICENSE")
    c.append(Check("LICENSE: MIT + 中文/英文 AI 训练/评测/改写授权", all(k in lic for k in ["MIT License", "AI 训练", "改写", "training, fine-tuning, evaluating or benchmarking", "redistributing"])))
    c.append(Check("SOURCES.md / THIRD-PARTY.md / UNIQUENESS.md（UNIQUENESS 含 #02028 与 行情走势）",
                   len(read_text("SOURCES.md")) > 500 and len(read_text("THIRD-PARTY.md")) > 500 and len(read_text("UNIQUENESS.md")) > 500 and "#02028" in read_text("UNIQUENESS.md") and "行情走势" in read_text("UNIQUENESS.md")))
    c.append(Check("tools/: gen_assets/gen_goldens/crosscheck/check_package/make_manifest/mutate_tests",
                   all(exists("tools/" + f) for f in ["gen_assets.py", "gen_goldens.py", "crosscheck.py", "check_package.py", "make_manifest.py", "mutate_tests.py"])))
    extras = ["environment/Dockerfile", "environment/README.md", "task.toml", "instruction.md", "tests/test.sh", "solution/solve.sh",
              "milestones/milestones.md", "milestones/dag.md", "milestones/checkpoints/_lib.py"] + \
             ["milestones/checkpoints/checkpoint_m%d.py" % i for i in range(6)]
    miss_ex = [f for f in extras if not exists(f)]
    c.append(Check("Harbor extras: Dockerfile/task.toml/instruction.md/tests/test.sh/solve.sh + milestones M0–M5 + checkpoints", not miss_ex, "missing: " + ", ".join(miss_ex)))
    c.append(Check("audit/ANTI_CHEAT.md + trial/TRIAL.md + trial/trial.json + records/timeline.json + records/timestamps.md 存在",
                   len(read_text("audit/ANTI_CHEAT.md")) > 500 and len(read_text("trial/TRIAL.md")) > 500 and exists("trial/trial.json") and exists("records/timeline.json") and exists("records/timestamps.md")))
    cpl = read_text("logs/check_package.log")
    c.append(Check("logs/check_package.log 记录 4/4 parts present（与最终自检一致）", "4/4 parts present" in cpl))
    # no absolute local-user-directory paths in authored text (logs/trial/records/history json excluded)
    bad_abs = []
    for p in package_files():
        rel = p.as_posix()
        if rel.startswith(("logs/", "trial/", "records/", "verifier/evidence/")) or rel.endswith((".png", ".pyc")):
            continue
        if rel.startswith("verifier/") and rel.endswith(".json"):
            continue
        if rel.startswith("verifier/.work"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"C:[\\/]+Us" r"ers[\\/]+", txt):
            bad_abs.append(rel)
    c.append(Check("包内源文件/文档不含本机用户目录绝对路径（logs/trial/records/历史报告除外）", not bad_abs, "found: " + ", ".join(bad_abs[:6])))
    return c


def verify_manifest():
    mp = ROOT / MANIFEST_NAME
    if not mp.is_file():
        return None
    entries = {}
    for line in mp.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            return {"ok": False, "text": "manifest: malformed line: %s" % line[:80]}
        entries[parts[1]] = parts[0]
    files = [r.as_posix() for r in package_files()]
    missing = sorted(set(entries) - set(files))
    extra = sorted(set(files) - set(entries))
    mismatched = []
    for rel in sorted(set(entries) & set(files)):
        if sha256_file(ROOT / rel) != entries[rel]:
            mismatched.append(rel)
    ok = not missing and not extra and not mismatched
    text = "manifest: %s (%d files, %d missing, %d extra, %d mismatched)" % ("ok" if ok else "MISMATCH", len(entries), len(missing), len(extra), len(mismatched))
    return {"ok": ok, "text": text, "files": len(entries), "missing": missing[:5], "extra": extra[:5], "mismatched": mismatched[:5]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()

    parts = [("1. task", check_task()), ("2. solution", check_solution()), ("3. verification", check_verification()), ("4. provenance", check_provenance())]
    all_checks = []
    present = 0
    for name, checks in parts:
        goods = sum(1 for c in checks if c.ok)
        if goods == len(checks) and checks:
            present += 1
        print("[%s] %d/%d checks passed" % (name, goods, len(checks)))
        for c in checks:
            all_checks.append({"part": name, "item": c.item, "ok": c.ok, "detail": c.detail if not c.ok else ""})
            if not c.ok:
                print("  FAIL:", c.item, ("| " + c.detail) if c.detail else "")
    print("%d/%d parts present" % (present, len(parts)))
    man = verify_manifest()
    if man is not None:
        print(man["text"])
    total = len(all_checks)
    passed = sum(1 for c in all_checks if c["ok"])
    ok = present == len(parts) and (man is None or man["ok"])
    if not args.no_write:
        report = {
            "format": "ms-package-report-v1",
            "package": "10753 星港行情走势数据看板 · Visual Coding 数据看板（行情走势 · 困难 · #02028）",
            "summary": {"parts_present": "%d/%d" % (present, len(parts)), "checks_total": total, "checks_passed": passed, "ok": ok},
            "parts": [{"part": name, "checks": len(checks), "passed": sum(1 for c in checks if c.ok)} for name, checks in parts],
            "checks": all_checks,
        }
        (ROOT / REPORT_NAME).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
