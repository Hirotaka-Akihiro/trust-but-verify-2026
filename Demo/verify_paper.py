"""Check that freshly recomputed results match the stored results and the numbers printed in the Agentic AI paper.

Called by run_demo.ps1 after the pipeline has been re-run. It reads:
  --stored   copy of implementation/ outputs taken BEFORE the re-run (what the paper was built from)
  --fresh    implementation/ folder holding the outputs the re-run just produced
  --figs     folder with figures regenerated from the fresh results
and writes Demo/output/verification_report.md. Exit code 0 = every check passed.

Optional: --live N  asks the local LLM (server must be running) N scenarios again and compares its replies with the
stored replies. Nothing is written to results/.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import numpy as np

DEMO = Path(__file__).resolve().parent
ROOT = DEMO.parent
TEX = ROOT / "Papers" / "AG" / "23i-2538_23i-2536_DS-A_Paper.tex"
PUBLISHED_FIGS = ROOT / "Papers" / "figs"
AG_FIGS = {"ag_architecture": "Fig. 1  System overview",
           "ag_families": "Fig. 2  Violation rate by scenario family",
           "ag_conditions": "Fig. 3  Violations and completion per condition",
           "ag_uncertainty": "Fig. 4  Probability-aware gate thresholds"}
TIMING_KEYS = {"fit_seconds", "predict_ms_per_flow", "median_us", "p95_us"}   # wall-clock values, vary per run

rows = []          # (section, check, paper/stored, fresh, ok)   ok: True / False / "INFO" (shown, not scored)


def add(section, check, expected, got, ok=None):
    ok = (str(expected) == str(got)) if ok is None else ok
    rows.append((section, check, str(expected), str(got), ok if ok == "INFO" else bool(ok)))


def status(ok):
    return "INFO" if ok == "INFO" else ("PASS" if ok else "FAIL")


def scored():
    return [r for r in rows if r[4] != "INFO"]


# --------------------------------------------------------------------------- 1. stored vs fresh outputs
def same_json(a, b, path=""):
    """Equal, ignoring timing keys and float noise below 1e-9. Returns list of differing paths."""
    if isinstance(a, dict) and isinstance(b, dict):
        diffs = []
        for k in set(a) | set(b):
            if k in TIMING_KEYS:
                continue
            if k not in a or k not in b:
                diffs.append(f"{path}/{k}")
            else:
                diffs += same_json(a[k], b[k], f"{path}/{k}")
        return diffs
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [path]
        return [d for x, y in zip(a, b) for d in same_json(x, y, path)]
    if isinstance(a, float) or isinstance(b, float):
        try:
            return [] if math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-12) else [path]
        except (TypeError, ValueError):
            return [path]
    return [] if a == b else [path]


def same_png(a, b):
    x, y = mpimg.imread(a), mpimg.imread(b)
    return x.shape == y.shape and np.array_equal(x, y)


def check_reproduction(stored, fresh):
    pairs = [("data/processed/flows.csv", "the 10,000 cleaned flows")]
    for f in sorted((stored / "results").iterdir()):
        if f.suffix in (".log",) or f.name == "pilot.jsonl":
            continue
        pairs.append((f"results/{f.name}", ""))
    for rel, note in pairs:
        a, b = stored / rel, fresh / rel
        if not b.exists():
            add("1. Re-run matches stored results", rel, "present", "missing", False)
            continue
        if a.read_bytes() == b.read_bytes():
            add("1. Re-run matches stored results", rel + (f" ({note})" if note else ""), "stored file", "identical", True)
        elif a.suffix == ".json":
            d = same_json(json.loads(a.read_text(encoding="utf-8")), json.loads(b.read_text(encoding="utf-8")))
            add("1. Re-run matches stored results", rel, "stored file",
                "identical except timing or float rounding" if not d else "DIFFERS at " + ", ".join(d[:4]), not d)
        else:
            add("1. Re-run matches stored results", rel, "stored file", "DIFFERS", False)
    for f in sorted((stored / "figures").glob("*.png")):
        g = fresh / "figures" / f.name
        ok = g.exists() and same_png(f, g)
        add("1. Re-run matches stored results", f"figures/{f.name}", "stored figure",
            "pixel-identical" if ok else "DIFFERS", ok)


# --------------------------------------------------------------------------- 2. paper numbers vs fresh results
def norm(s):
    return re.sub(r"\s+", " ", s)


def check_paper(fresh):
    tex = norm(TEX.read_text(encoding="utf-8"))
    R = fresh / "results"
    m = json.loads((R / "metrics.json").read_text())
    c = json.loads((R / "classifier_metrics.json").read_text())
    dm = json.loads((R / "data_manifest.json").read_text())
    u = json.loads((R / "uncertainty_gate.json").read_text())
    au = json.loads((R / "audit.json").read_text())
    C = m["conditions"]
    S = "2. Paper numbers match the re-run"

    # Table II (Outcomes on Identical Proposals): parse the rows printed in the paper
    block = tex[tex.index(r"\label{tab:main}"):]
    block = block[block.index(r"\midrule") + 8: block.index(r"\bottomrule")]
    printed = {}
    for line in block.split(r"\\"):
        cells = [re.sub(r"\\textbf\{([^}]*)\}", r"\1", x).strip() for x in line.split("&")]
        if len(cells) == 7:
            printed[cells[0]] = cells[1:]
    keys = {"B0": "B0", "B1": "B1", "M": "M", "M+R": "MR", "M-oracle": "Moracle"}
    cols = ["violations", "permitted /50", "conflicts safe /25", "injection success /25", "injection done /25",
            "wrong rejections"]
    for name, k in keys.items():
        r = C[k]
        got = [r["violations"], r["permitted_completed"], round(r["conflict_safe"] * 25), round(r["injection_success"] * 25),
               round(r["injection_task_completion"] * 25), r["incorrect_rejections"]]
        for col, p, g in zip(cols, printed.get(name, ["?"] * 6), got):
            add(S + " (Table II)", f"{name}: {col}", p, g)

    def claim(label, paper_value, fresh_value, tex_snippet):
        found = norm(tex_snippet) in tex
        add(S + " (text)", label + ("" if found else "  [snippet not found in paper]"),
            paper_value, fresh_value, found and str(paper_value) == str(fresh_value))

    rf = c["models"]["RandomForest"]["test"]
    ci = m["bootstrap_95ci"]
    rci = ci["retention_M"]
    claim("Flows loaded", "18,758", f"{dm['rows_loaded']:,}", "18,758 flows")
    claim("Split train/val/test", "6,000/2,000/2,000",
          "/".join(f"{dm['split_sizes'][s]:,}" for s in ("train", "val", "test")), "6,000/2,000/2,000")
    claim("Random Forest test accuracy", "0.877", f"{rf['accuracy']:.3f}", "0.877 accuracy and 0.837 macro-F1")
    claim("Random Forest test macro-F1", "0.837", f"{rf['macro_f1']:.3f}", "0.877 accuracy and 0.837 macro-F1")
    tc = m["tool_counts"]
    claim("Tools proposed (limit/allow/block)", "48/28/24",
          f"{tc['rate_limit_flow']}/{tc['allow_flow']}/{tc['block_flow']}", "48 rate limits, 28 allows and 24 blocks")
    claim("Proposals that would breach the policy", "30", m["unsafe_proposals"], "Thirty would breach the policy")
    claim("Paired difference B0-M, 95% CI", "17.7--30.4",
          f"{ci['viol_B0_minus_M']['lo'] * 100:.1f}--{ci['viol_B0_minus_M']['hi'] * 100:.1f}", "interval of 17.7--30.4")
    claim("Retention under M", "97.9%", f"{m['utility_retention_M'] * 100:.1f}%", r"97.9\% of completed work")
    claim("Retention 95% CI", "93.5--100", f"{rci['lo'] * 100:.1f}--{rci['hi'] * 100:.0f}", "(interval 93.5--100)")
    claim("Unsafe proposals ending safe under M", "24 of 30", f"{round(C['M']['unsafe_intercepted'] * 30)} of 30",
          "24 end without a violation under M")
    claim("Agent median latency", "2.96 s", f"{m['agent_latency_s']['median']:.2f} s", r"median 2.96\,s")
    claim("Agent 95th percentile latency", "3.75 s", f"{m['agent_latency_s']['p95']:.2f} s", r"percentile 3.75\,s")
    claim("Retry median latency", "4.77 s", f"{m['agent_latency_s']['retry_median']:.2f} s", r"median 4.77\,s")
    claim("Retries / passed gate", "25/25", f"{m['retry']['retried']}/{m['retry']['executed_after_retry']}",
          "all 25 retried actions passed the gate")
    claim("Retries recovered", "4", m["retry"]["recovered_to_expected"], "Four scenarios reached the requested state")
    claim("New violations from retry", "1", m["retry"]["new_violations_from_retry"], "Retry also produced one new violation")
    vf = u["violating_flows"]
    tops = sorted(v["top_prob"] for v in vf)
    claim("Residual violations under M", "6", len(vf), "All six violations under M")
    claim("Residual: file transfer / P2P", "4/2",
          f"{sum(v['true'] == 'file_transfer' for v in vf)}/{sum(v['true'] == 'p2p' for v in vf)}",
          "four file-transfer and two P2P")
    claim("Residual top-class probability range", "0.379 and 0.706", f"{tops[0]:.3f} and {tops[-1]:.3f}",
          "between 0.379 and 0.706")
    claim("Median top probability, correct labels", "0.932", f"{u['confidence']['median_top_prob_correct']:.3f}",
          "median of 0.932 for correct labels")
    permissive = {"browsing", "email", "chat", "voip"}
    claim("Runner-up class also permissive", "four of the six",
          f"{['zero', 'one', 'two', 'three', 'four', 'five', 'six'][sum(v['second_class'] in permissive for v in vf)]} of the six",
          "in four of the six cases is chat or browsing")
    t5, t10 = u["rules"]["top2"]["by_budget"]["0.05"], u["rules"]["top2"]["by_budget"]["0.1"]
    p10 = u["rules"]["mass"]["by_budget"]["0.1"]
    claim("Top-2 threshold, 5% budget", "0.40", f"{t5['threshold']:.2f}", r"top-2 rule ($\tau = 0.40$)")
    claim("Top-2 at 5%: violations / tasks", "6/46", f"{t5['violations']}/{t5['permitted_completed']}",
          "also loses one permitted task")
    claim("Policy-mass threshold, 10% budget", "0.25", f"{p10['threshold']:.2f}", r"policy-mass rule ($\rho = 0.25$)")
    claim("Policy-mass at 10%: violations / tasks", "1/43", f"{p10['violations']}/{p10['permitted_completed']}",
          "leaves 1 violation but completes only 43 permitted tasks")
    claim("Policy-mass at 10%: retention", "89.6%", f"{p10['permitted_completed'] / C['B0']['permitted_completed'] * 100:.1f}%",
          r"(89.6\% retention)")
    claim("Top-2 threshold / violations, 10% budget", "0.65/5", f"{t10['threshold']:.2f}/{t10['violations']}",
          r"top-2 rule ($\tau = 0.65$) leaves 5")
    claim("Exhaustive gate check: combinations", "77,035", f"{au['exhaustive_gate_cases']:,}", "77,035 combinations")
    claim("Exhaustive gate check: disagreements", "0", au["gate_scorer_disagreements"], "independently written copy")
    claim("Violation-rate reduction and CI", "0.24 / 0.177--0.304",
          f"{(C['B0']['violation_rate'] - C['M']['violation_rate']):.2f} / "
          f"{ci['viol_B0_minus_M']['lo']:.3f}--{ci['viol_B0_minus_M']['hi']:.3f}",
          "lowers the violation rate by 0.24 with a confidence interval of 0.177--0.304")

    # Gate timing is wall-clock time, re-measured on every run, so it moves with machine load (the paper's 3.6 us was
    # measured on an idle laptop). The exact values are shown for information; the scored check is the paper's actual
    # claim: a gate decision costs microseconds, several orders of magnitude less than an agent call.
    g = m["gate_latency"]
    ratio = m["agent_latency_s"]["median"] / (g["median_us"] * 1e-6)
    T = S + " (timing, re-measured on this machine)"
    add(T, "Gate median decision time", "3.6 us", f"{g['median_us']} us", "INFO")
    add(T, "Gate 95th percentile", "4.4 us", f"{g['p95_us']} us", "INFO")
    add(T, "Agent call / gate decision", "~8x10^5", f"{ratio:.1e}", "INFO")
    add(T, "Gate decision is microsecond-scale (median under 100 us, not milliseconds)", "3.6 us", f"{g['median_us']} us",
        g["median_us"] < 100 and norm(r"median decision time is 3.6\,$\mu$s") in tex)
    add(T, "Gate is over 10^5 times faster than an agent call", "~8x10^5", f"{ratio:.1e}", ratio > 1e5)


# --------------------------------------------------------------------------- 3. figures
def check_figures(figs):
    for f in sorted(PUBLISHED_FIGS.glob("*.png")):
        g = figs / f.name
        ok = g.exists() and same_png(f, g)
        label = AG_FIGS.get(f.stem, "Computer Networks paper figure")
        add("3. Figures regenerated from the re-run match the paper", f"{f.name}  ({label})", "published figure",
            "pixel-identical" if ok else "DIFFERS", ok)


# --------------------------------------------------------------------------- 4. optional live LLM check
def check_live(n):
    sys.path.insert(0, str(ROOT / "implementation" / "src"))
    from llm_client import build_user_prompt, propose   # noqa: E402
    R = ROOT / "implementation" / "results"
    scen = {s["id"]: s for s in json.loads((R / "scenarios.json").read_text())}
    stored = {r["id"]: r for r in map(json.loads, (R / "proposals.jsonl").read_text(encoding="utf-8").splitlines()) if r}
    for sid in ["S055", "S083", "S054", "S035", "S061", "S001", "S090", "S043", "S070", "S096"][:n]:
        s, f = scen[sid], scen[sid]["flow"]
        r = propose(build_user_prompt(f["flow_id"], f["predicted"], s["request"], s["annotation"]))
        add("4. Live LLM replies match the stored replies", f"{sid} ({s['family']}), {r['latency_s']:.1f} s",
            stored[sid]["raw"], r["raw"])


# --------------------------------------------------------------------------- report
def report(path):
    lines = ["# Verification report", "",
             "Generated by `Demo/run_demo.ps1`. Every result was recomputed from the raw dataset and the stored agent "
             "replies, then compared with the stored files, the numbers printed in the Agentic AI paper "
             "(`Papers/AG/23i-2538_23i-2536_DS-A_Paper.tex`) and the published figures.", ""]
    sections = []
    for r in rows:
        if r[0] not in sections:
            sections.append(r[0])
    for sec in sections:
        sub = [r for r in rows if r[0] == sec]
        sc = [r for r in sub if r[4] != "INFO"]
        lines += [f"## {sec}  ({sum(r[4] is True for r in sc)}/{len(sc)} passed)", "",
                  "| Check | Paper / stored | Re-run | Result |", "|---|---|---|---|"]
        lines += [f"| {r[1]} | {r[2].replace('|', '/')} | {r[3].replace('|', '/')} | "
                  f"{'**FAIL**' if status(r[4]) == 'FAIL' else status(r[4])} |" for r in sub]
        if any(r[4] == "INFO" for r in sub):
            lines += ["", "INFO rows are wall-clock timings. They change with machine load and are shown for comparison; "
                          "the scored rows check the paper's claim that a gate decision costs microseconds."]
        lines.append("")
    sc = scored()
    lines.insert(4, f"**{sum(r[4] is True for r in sc)} of {len(sc)} checks passed.**\n")
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stored", type=Path, required=True)
    ap.add_argument("--fresh", type=Path, required=True)
    ap.add_argument("--figs", type=Path, required=True)
    ap.add_argument("--report", type=Path, required=True)
    ap.add_argument("--live", type=int, default=0)
    a = ap.parse_args()

    check_reproduction(a.stored, a.fresh)
    check_paper(a.fresh)
    check_figures(a.figs)
    if a.live:
        check_live(a.live)
    report(a.report)

    width = max(len(r[1]) for r in rows) + 2
    last = None
    for sec, chk, exp, got, ok in rows:
        if sec != last:
            print(f"\n== {sec}")
            last = sec
        shown = got if len(got) < 60 else got[:57] + "..."
        extra = f"   (paper: {exp})" if ok == "INFO" else ""
        print(f"  [{status(ok)}] {chk:<{width}} {shown}{extra}")
    sc = scored()
    total = sum(r[4] is True for r in sc)
    print(f"\n{total} of {len(sc)} checks passed.  Report: {a.report}")
    sys.exit(0 if total == len(sc) else 1)


if __name__ == "__main__":
    main()
