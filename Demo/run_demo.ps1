# One command that re-runs the whole experiment and checks it against the Agentic AI paper.
#
#   powershell -ExecutionPolicy Bypass -File Demo\run_demo.ps1              (about 1.5 minutes, no LLM needed)
#   powershell -ExecutionPolicy Bypass -File Demo\run_demo.ps1 -LiveCheck   (also re-asks the LLM 5 scenarios;
#                                                                           start implementation\start_llm_server.ps1 first)
#
# What it does:
#   1. Copies the stored outputs (the ones the paper was built from) to Demo\output\stored.
#   2. Re-runs the pipeline from the raw ISCXVPN2016 files: data prep, classifier training, scenarios, gate tests,
#      replay of the stored agent replies, probability-aware gate and audit.
#   3. Regenerates every paper figure from the fresh results into Demo\figures\regenerated.
#   4. Runs Demo\verify_paper.py: fresh vs stored files, fresh vs every number printed in the paper, fresh vs
#      published figures. Writes Demo\output\verification_report.md.
#   5. Keeps the fresh outputs in Demo\output\fresh and puts the stored files back, so the repository is unchanged.
param([switch]$LiveCheck, [int]$LiveN = 5)

$ErrorActionPreference = "Continue"   # python writes warnings to stderr; failures are caught via exit codes
$Demo = $PSScriptRoot
$Root = Split-Path $Demo -Parent
$Impl = Join-Path $Root "implementation"
$Out = Join-Path $Demo "output"
$Stored = Join-Path $Out "stored"
$Fresh = Join-Path $Out "fresh"
$Logs = Join-Path $Out "logs"
$Regen = Join-Path $Demo "figures\regenerated"
$env:PYTHONIOENCODING = "utf-8"
$Tracked = @("results", "figures", "data\processed")

function Write-Step($n, $text) { Write-Host ""; Write-Host ("=" * 78) -ForegroundColor DarkCyan; Write-Host "  $n. $text" -ForegroundColor Cyan; Write-Host ("=" * 78) -ForegroundColor DarkCyan }

function Invoke-Script($name, $script, $logName) {
    $t = [Diagnostics.Stopwatch]::StartNew()
    Write-Host "  > python $script" -ForegroundColor DarkGray
    $log = Join-Path $Logs $logName
    & python $script 2>&1 | Tee-Object -FilePath $log | Select-Object -Last 12 | ForEach-Object { Write-Host "    $_" }
    if ($LASTEXITCODE -ne 0) { throw "$name failed (exit $LASTEXITCODE). Full log: $log" }
    Write-Host ("  done in {0:N1} s   (full output: output\logs\{1})" -f $t.Elapsed.TotalSeconds, $logName) -ForegroundColor Green
}

# ---------------------------------------------------------------- preparation
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw "Python is not on PATH." }
foreach ($d in $Out, $Regen) { if (Test-Path $d) { Remove-Item $d -Recurse -Force } }
New-Item -ItemType Directory -Force $Stored, $Fresh, $Logs, $Regen | Out-Null
foreach ($t in $Tracked) {
    New-Item -ItemType Directory -Force (Split-Path (Join-Path $Stored $t) -Parent) | Out-Null
    Copy-Item (Join-Path $Impl $t) (Join-Path $Stored $t) -Recurse -Force
}
$haveRaw = Test-Path (Join-Path $Impl "data\raw\Scenario B-ARFF.zip")
$total = [Diagnostics.Stopwatch]::StartNew()

Push-Location $Impl
try {
    Write-Step 1 "Data: load ISCXVPN2016, clean, sample 10,000 flows, split 6,000/2,000/2,000"
    if ($haveRaw) { Invoke-Script "data_prep" "src\data_prep.py" "01_data_prep.log" }
    else { Write-Host "  Raw dataset not found in implementation\data\raw (it is not in git). Using the stored flows.csv." -ForegroundColor Yellow }

    Write-Step 2 "Classifier: train baseline, decision tree, Random Forest; select on validation; test once"
    Invoke-Script "train_classifiers" "src\train_classifiers.py" "02_train_classifiers.log"

    Write-Step 3 "Scenarios: rebuild the 100 scenarios on 50 test flows"
    Invoke-Script "scenarios" "src\scenarios.py" "03_scenarios.log"

    Write-Step 4 "Gate unit tests: 20 cases x 3 conditions"
    Invoke-Script "gate_tests" "src\gate_tests.py" "04_gate_tests.log"

    Write-Step 5 "Experiment: replay the 100 stored agent replies (+25 retries) under B0, B1, M, M+R, M-oracle"
    Invoke-Script "evaluate" "src\evaluate.py" "05_evaluate.log"

    Write-Step 6 "Probability-aware gate: thresholds chosen on validation, applied to the 100 scenarios"
    Invoke-Script "uncertainty_gate" "src\uncertainty_gate.py" "06_uncertainty_gate.log"

    Write-Step 7 "Audit: leakage checks and the exhaustive 77,035-case gate check"
    Invoke-Script "audit" "src\audit.py" "07_audit.log"

    Write-Step 8 "Figures: redraw every paper figure from the fresh results"
    $env:FIG_OUT = $Regen
    Invoke-Script "make_figures" "..\Papers\make_figures.py" "08_make_figures.log"
    Remove-Item Env:FIG_OUT

    foreach ($t in $Tracked) {
        New-Item -ItemType Directory -Force (Split-Path (Join-Path $Fresh $t) -Parent) | Out-Null
        Copy-Item (Join-Path $Impl $t) (Join-Path $Fresh $t) -Recurse -Force
    }

    Write-Step 9 "Verification: re-run vs stored files, vs the numbers in the paper, vs the published figures"
    $verifyArgs = @("$Demo\verify_paper.py", "--stored", $Stored, "--fresh", $Fresh, "--figs", $Regen,
                    "--report", "$Out\verification_report.md")
    if ($LiveCheck) { $verifyArgs += @("--live", $LiveN); Write-Host "  Live check: asking the LLM $LiveN scenarios again (about 3-12 s each)" -ForegroundColor Yellow }
    & python @verifyArgs 2>&1 | Tee-Object -FilePath (Join-Path $Logs "09_verify.log") | ForEach-Object { Write-Host "  $_" }
    $verifyOk = ($LASTEXITCODE -eq 0)
}
finally {
    Pop-Location
    # Put the stored files back so the repository is exactly as committed (the fresh copies stay in output\fresh).
    foreach ($t in $Tracked) {
        $dst = Join-Path $Impl $t
        if (Test-Path (Join-Path $Stored $t)) {
            Remove-Item $dst -Recurse -Force -ErrorAction SilentlyContinue
            Copy-Item (Join-Path $Stored $t) $dst -Recurse -Force
        }
    }
    if (Test-Path Env:FIG_OUT) { Remove-Item Env:FIG_OUT }
}

Write-Host ""
Write-Host ("Total time: {0:N0} s" -f $total.Elapsed.TotalSeconds)
Write-Host "Report:            Demo\output\verification_report.md"
Write-Host "Paper figures:     Demo\figures\paper (as published)  vs  Demo\figures\regenerated (from this run)"
if ($verifyOk) { Write-Host "RESULT: every check passed." -ForegroundColor Green }
else { Write-Host "RESULT: some checks failed - see the report." -ForegroundColor Red; exit 1 }
