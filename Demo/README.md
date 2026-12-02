# Demo: verify that the results and figures in the paper are real

One command re-runs the whole experiment from the raw dataset, then checks every result against the stored files, every number printed in the Agentic AI paper and every published figure.

## Run it

Open PowerShell in the project folder (`Agentic and Cnet Project`) and run:

```powershell
powershell -ExecutionPolicy Bypass -File Demo\run_demo.ps1
```

It takes about **1 minute** and needs no LLM. It ends with `RESULT: every check passed.` and `100 of 100 checks passed` (95 without the live check).

**Optional: also re-ask the LLM.** This shows that the model gives the same replies as the stored ones. Start the server first in a second PowerShell window and wait about 15 s until it is listening:

```powershell
powershell -File implementation\start_llm_server.ps1
```

Then, in the first window:

```powershell
powershell -ExecutionPolicy Bypass -File Demo\run_demo.ps1 -LiveCheck
```

This re-asks 5 scenarios (S055, S083, S054, S035, S061) and compares each reply with the stored one, which takes about 25 s more. Use `-LiveN 10` for 10 scenarios. The server needs about 2.6 GB of free RAM, so close the browser and Discord first. Stop it with `Ctrl+C` in its window.

## What it does, step by step

| Step | Script | What happens | Time |
|---|---|---|---|
| 0 | – | Copies the stored outputs (the ones the paper was built from) to `output\stored` | – |
| 1 | `data_prep.py` | Reloads ISCXVPN2016 from the raw zip files, cleans it, samples 10,000 flows and splits them 6,000/2,000/2,000 | ~19 s |
| 2 | `train_classifiers.py` | Retrains the baseline, decision tree and Random Forest from scratch; selects on validation; tests once | ~16 s |
| 3 | `scenarios.py` | Rebuilds the 100 scenarios on 50 test flows | ~3 s |
| 4 | `gate_tests.py` | Runs the 20 gate test cases under 3 conditions (60 checks) | ~1 s |
| 5 | `evaluate.py` | Replays the 100 stored agent replies and 25 retries under B0, B1, M, M+R and M-oracle; recomputes every metric and the bootstrap CI | ~12 s |
| 6 | `uncertainty_gate.py` | Re-selects the probability-aware thresholds on validation data and applies them | ~15 s |
| 7 | `audit.py` | Leakage checks and the exhaustive 77,035-case gate check | ~4 s |
| 8 | `Papers\make_figures.py` | Redraws every paper figure from the fresh results into `figures\regenerated` | ~9 s |
| 9 | `Demo\verify_paper.py` | Compares everything (next section) and writes `output\verification_report.md` | ~2 s |
| 10 | – | Saves the fresh outputs to `output\fresh` and puts the stored files back, so the repository is unchanged | – |

The LLM itself is not re-run for all 100 scenarios, because that takes about 10 minutes. Its 100 + 25 stored replies are replayed instead. `-LiveCheck` shows that the model still gives those exact replies.

## What it checks (95 checks, 100 with `-LiveCheck`)

1. **The re-run reproduces the stored results (23 checks).** Every results file and every implementation figure is compared with the stored version: byte-identical, pixel-identical, or identical apart from wall-clock timing fields and float rounding below 10⁻⁹.
2. **Every number in the paper matches the re-run (62 checks).**
   - All 30 cells of Table II (Outcomes on Identical Proposals), read directly from the paper's LaTeX source.
   - 30 numbers from the text: dataset size, split, classifier accuracy and macro-F1, tool counts, the 30 breaches, the CI 17.7–30.4, retention 97.9% and its CI, latencies, retry counts, the six residual violations and their probabilities, both probability-aware thresholds and their outcomes, and the 77,035-case check.
   - For each one, the script checks that the number really appears in `Papers\AG\23i-2538_23i-2536_DS-A_Paper.tex` **and** that the re-run produces the same value.
   - Gate timing is wall-clock time and changes with machine load: this laptop measured 3.6–5.2 µs across runs, against 3.6 µs in the paper. It is shown as **INFO**. Two scored checks cover the paper's actual claims: the gate decision is microsecond-scale, and over 10⁵ times faster than an agent call.
3. **The figures regenerated from the re-run match the published figures (10 checks).** All four Agentic paper figures and the six Networks paper figures are pixel-identical.
4. **Optional live check (5 checks):** the LLM, asked again, gives exactly the stored reply.

## Folder contents

```
Demo/
├── README.md                     this file
├── run_demo.ps1                  the one command
├── verify_paper.py               the comparison script
├── paper/
│   └── 23i-2538_23i-2536_DS-A_Paper.pdf     the Agentic AI paper, to open next to the figures
├── figures/
│   ├── paper/                    figures as published in the papers (PNG and the PDF the paper embeds)
│   └── regenerated/              the same figures redrawn from the fresh re-run
└── output/                       created by each run
    ├── verification_report.md    full table of every check
    ├── logs/                     full console output of each step
    ├── stored/                   outputs before the run (git-ignored)
    └── fresh/                    outputs produced by the run (git-ignored)
```

### Figures in the Agentic AI paper

| Paper | File (in `figures\paper` and `figures\regenerated`) | Shows |
|---|---|---|
| Fig. 1 | `ag_architecture` | System overview: classifier → agent → gate → simulator |
| Fig. 2 | `ag_families` | Violation rate by scenario family (permitted, conflict, injection) |
| Fig. 3 | `ag_conditions` | Violations (with 95% intervals) and completion under each condition |
| Fig. 4 | `ag_uncertainty` | Top-2 and policy-mass rules: violations and lost tasks against the threshold |

The `cn_*` files are the Computer Networks paper's figures. They come from the same script and are checked too.

## How to show it

1. Run the command. While it runs, point at each step header: data, classifier, scenarios, gate tests, replay, probability-aware gate, audit, figures.
2. When it finishes, open `output\verification_report.md` and show Table II row by row next to the paper PDF.
3. Open `figures\paper\ag_conditions.png` and `figures\regenerated\ag_conditions.png` side by side. The checker has already confirmed they are pixel-identical.
4. If they want to see the model, run with `-LiveCheck`.

## If something goes wrong

| Problem | Fix |
|---|---|
| `running scripts is disabled on this system` | Use the exact command above (`-ExecutionPolicy Bypass`) |
| `Raw dataset not found` | Step 1 is skipped and the stored `flows.csv` is used. The raw zips are not in git; they are only on this laptop in `implementation\data\raw`. |
| Live check fails with a connection error | The LLM server isn't running or hasn't finished loading. Start it and wait until it is listening on 127.0.0.1:8080. |
| A check says FAIL | The run stops nothing and restores the repository anyway. The report shows the paper value next to the re-run value. |
