# scripts/run_all.ps1 —— 一键复现（BACKLOG A3）
#
# 顺序：采样 → 建模 → 测试 → 分析 → 报告；任何一步非零退出立即停止。
# 为什么数据与模型在测试之前：多数测试要读 data/processed/samples.csv 与 outputs/models/、
# outputs/metrics/，从零重建时先把它们造出来，测试才是在验证「刚生成的那份」，而不是历史快照。
# 用法（在仓库根目录或任意目录均可）：
#     pwsh -File scripts\run_all.ps1
# 可选参数：-Skip PIPELINE 之外的分步（目前只有 -SkipAnalysis 用于只重建数据与模型）。

[CmdletBinding()]
param(
    [switch]$SkipAnalysis,
    [switch]$SkipReport
)

$ErrorActionPreference = "Stop"
# 原生命令的 stderr 不当异常处理，改由 $LASTEXITCODE 判定（PS 7.3+）
if (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}

$python = "D:\miniconda3\envs\visomaster\python.exe"
if (-not (Test-Path $python)) { throw "找不到解释器：$python" }

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
Write-Host "仓库：$root"
Write-Host "解释器：$python"

$steps = @(
    @{ Name = "1/5 采样（3 780 行数据）"; Args = @("-m", "src.sim") },
    @{ Name = "2/5 划分 + 建模（M0/M1/M2）"; Args = @("-m", "src.models.train") },
    @{ Name = "3/5 测试（验证刚生成的产物）"; Args = @("-m", "pytest", "tests", "-q") }
)
if (-not $SkipAnalysis) {
    $steps += @{ Name = "4/5 分析（E1–E11、E13 与图表）"; Args = @("-m", "src.analysis") }
}
if (-not $SkipReport) {
    $steps += @{ Name = "5/5 报告（.docx）"; Args = @("-m", "src.analysis.report") }
}

$stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
$index = 0
foreach ($step in $steps) {
    $index++
    $stepStart = $stopwatch.Elapsed.TotalSeconds
    Write-Host ""
    Write-Host ("=== {0} ===" -f $step.Name)
    & $python @($step.Args)
    if ($LASTEXITCODE -ne 0) {
        throw ("步骤失败：{0}（退出码 {1}）" -f $step.Name, $LASTEXITCODE)
    }
    $elapsed = $stopwatch.Elapsed.TotalSeconds - $stepStart
    Write-Host ("--- 完成，用时 {0:N1} s" -f $elapsed)
}

$stopwatch.Stop()
Write-Host ""
Write-Host ("全部完成，总用时 {0:N0} s" -f $stopwatch.Elapsed.TotalSeconds)