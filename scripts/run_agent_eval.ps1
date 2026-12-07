# Live evaluation of Nasaq's analysis step against data/eval/analysis_cases_v1.json.
# The key is read as a SecureString (never echoed or written to disk), set only in this process's
# environment for the run, and removed afterwards. Results go to eval_results/ (ignored by Git).
#
#   .\scripts\run_agent_eval.ps1                      # every case once
#   .\scripts\run_agent_eval.ps1 -Repeat 3            # three runs per case, to see stability
#   .\scripts\run_agent_eval.ps1 -Case F01,E02        # selected cases
#   .\scripts\run_agent_eval.ps1 -Quick -Repeat 2     # 13 cases: first run's failures plus controls
#   .\scripts\run_agent_eval.ps1 -Workers 1           # one analysis at a time (default: 4 in parallel)
#   .\scripts\run_agent_eval.ps1 -Python C:\path\to\python.exe
param(
    [ValidateRange(1, 5)][int]$Repeat = 1,
    [string[]]$Case = @(),
    [switch]$Quick,
    [ValidateRange(1, 8)][int]$Workers = 4,
    [string]$Python = ''
)

$root = Split-Path -Parent $PSScriptRoot
if (-not $Python) {
    $venv = Join-Path $root '.venv\Scripts\python.exe'
    $Python = if (Test-Path $venv) { $venv } else { 'python' }
}

$arguments = @('-m', 'agent.evaluate', '--repeat', $Repeat, '--workers', $Workers)
if ($Quick) { $arguments += '--quick' }
foreach ($id in $Case) { $arguments += @('--case', $id) }

$secure = Read-Host 'OpenAI API key (hidden)' -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
Push-Location $root
try {
    $env:OPENAI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    $env:PYTHONIOENCODING = 'utf-8'
    Write-Host "`nModel: $(if ($env:OPENAI_MODEL) { $env:OPENAI_MODEL } else { 'default (see .env.example)' })"
    Write-Host "Running live evaluation...`n"
    & $Python @arguments
    Write-Host "`nExit code: $LASTEXITCODE"
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
    Pop-Location
    Write-Host 'Key removed from this terminal session.'
}
