[CmdletBinding()]
param(
    [string]$Project = (Get-Location).Path,
    [switch]$Check,
    [switch]$Ensure
)

$ErrorActionPreference = 'Stop'

function Test-StoreAlias {
    param([string]$Path)
    if (-not $Path) { return $false }
    return ($Path -match '(?i)\\WindowsApps\\')
}

function Get-CommandPath {
    param($Command)
    if ($null -ne $Command.Path) { return $Command.Path }
    return $Command.Source
}

function Test-PythonCandidate {
    param(
        [string]$Exe,
        [string[]]$PrefixArgs = @()
    )
    $probe = "import sys; import tkinter, venv; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)"
    try {
        & $Exe @PrefixArgs -c $probe *> $null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

function New-PythonCommand {
    param(
        [string]$Exe,
        [string[]]$PrefixArgs = @()
    )
    return [pscustomobject]@{
        Exe  = $Exe
        Args = @($PrefixArgs)
    }
}

$python = $null

$homeDir = $env:USERPROFILE
if (-not $homeDir) { $homeDir = $HOME }

if ($homeDir) {
    $cachePython = Join-Path $homeDir '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
    if ((Test-Path -LiteralPath $cachePython -PathType Leaf) -and
        (-not (Test-StoreAlias $cachePython)) -and
        (Test-PythonCandidate -Exe $cachePython)) {
        $python = New-PythonCommand -Exe $cachePython
    }
}

if (-not $python) {
    $py = @(Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue) | Select-Object -First 1
    if ($py) {
        $pyPath = Get-CommandPath $py
        if ((-not (Test-StoreAlias $pyPath)) -and
            (Test-PythonCandidate -Exe $pyPath -PrefixArgs @('-3.12'))) {
            $python = New-PythonCommand -Exe $pyPath -PrefixArgs @('-3.12')
        }
    }
}

if (-not $python) {
    foreach ($name in @('python.exe', 'python3.exe')) {
        $commands = @(Get-Command $name -CommandType Application -ErrorAction SilentlyContinue)
        foreach ($cmd in $commands) {
            $cmdPath = Get-CommandPath $cmd
            if ((-not (Test-StoreAlias $cmdPath)) -and
                (Test-PythonCandidate -Exe $cmdPath)) {
                $python = New-PythonCommand -Exe $cmdPath
                break
            }
        }
        if ($python) { break }
    }
}

if (-not $python) {
    [Console]::Error.WriteLine('Install Python 3.12 with Tcl/Tk from https://www.python.org/downloads/windows/ and retry.')
    exit 1
}

$setup = Join-Path $PSScriptRoot 'setup_windows.py'
if (-not (Test-Path -LiteralPath $setup -PathType Leaf)) {
    [Console]::Error.WriteLine('setup_windows.py was not found next to launch.ps1.')
    exit 1
}

$setupArgs = @('--project', $Project)
if ($Check) { $setupArgs += '--check' }
if ($Ensure) { $setupArgs += '--ensure' }

$allArgs = @()
if ($python.Args) { $allArgs += $python.Args }
$allArgs += @('-B', $setup)
$allArgs += $setupArgs

try {
    $pythonExe = $python.Exe
    & $pythonExe @allArgs
    exit $LASTEXITCODE
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
