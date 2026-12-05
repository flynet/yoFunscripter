# Build of yoFunscripter: the version, the program, the installer.
#
#   powershell -ExecutionPolicy Bypass -File build.ps1           # CPU build (small)
#   powershell -ExecutionPolicy Bypass -File build.ps1 -Cuda     # GPU build for a CUDA box
#
# Output: dist\yoFunscripter\ (the program with the static ffmpeg.exe and ffprobe.exe in
# _internal\bin, models\model_v3.pt + models\model_v2.pt + models\model_v1.pt, configs\) and
# dist\install\YoFunscripter-Setup-<version>.exe with its .sha256 file. Run "uv sync"
# first.
#
# -Cuda replaces the CPU torch wheels of the venv with the cu126 wheels of the PyTorch
# index before PyInstaller runs: the CUDA build is over 2.5 GB, so the default build of
# the repository ships CPU wheels and the GPU machine gets its own build.

param(
    [switch]$Cuda
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$utf8 = New-Object System.Text.UTF8Encoding($false)

# --- 1. the version from the git tag -----------------------------------------
# git writes to stderr when the repository has no tags; the native command must not
# stop the script, so the preference is relaxed for this call.
$version = "1.0.0"
$ErrorActionPreference = "Continue"
$tag = (git describe --tags --abbrev=0) 2>$null
if ($LASTEXITCODE -eq 0 -and $tag) {
    $version = ($tag -replace "^v", "").Trim()
}
$ErrorActionPreference = "Stop"
$LASTEXITCODE = 0
Write-Host "Version: $version"

$versionFile = "src\yofunscripter\_version.py"
$versionLines = @(
    '"""Version of the application.',
    '',
    '``build.ps1`` writes this file from ``git describe --tags``; in development',
    'it stays ``1.0.0``. The updater compares this value with the latest release.',
    '"""',
    '',
    "VERSION = `"$version`""
)
[System.IO.File]::WriteAllText((Join-Path $PWD $versionFile), ($versionLines -join "`n"), $utf8)

# --- 2. the version resource for the .exe ------------------------------------
$numbers = ($version -replace "[^0-9.]", ".").Split(".")
$parts = @(0, 0, 0, 0)
for ($i = 0; $i -lt 4 -and $i -lt $numbers.Length; $i++) {
    if ($numbers[$i] -match "^\d+$") { $parts[$i] = [int]$numbers[$i] }
}
$tuple = "(" + ($parts -join ", ") + ")"
$tupleText = ($parts -join ".")

New-Item -ItemType Directory -Force -Path "build" | Out-Null
$template = Get-Content "version_info.template.txt" -Raw
$filled = $template.Replace("VERSION_TUPLE", $tuple).Replace("VERSION_STRING", $version)
[System.IO.File]::WriteAllText((Join-Path $PWD "build\version_info.txt"), $filled, $utf8)

# --- 3. the torch wheels of the venv -----------------------------------------
# The default venv has the CPU wheels (torchcpu index of pyproject.toml). A CUDA box
# needs the cu126 wheels: they are taken from the PyTorch index, not from PyPI.
# `uv pip install` without `--reinstall` prints "Audited 2 packages" and installs
# nothing, because the CPU wheels already satisfy the requirement.
if ($Cuda) {
    Write-Host "CUDA build: installing the cu126 wheels of torch and torchvision"
    $ErrorActionPreference = "Continue"
    uv pip install --reinstall torch torchvision --index-url https://download.pytorch.org/whl/cu126
    $code = $LASTEXITCODE
    $ErrorActionPreference = "Stop"
    if ($code -ne 0) { throw "torch CUDA install failed" }
    # the check of the wheels: a CPU torch in the venv makes a CUDA build that cannot use
    # the GPU, and the installer is over 2.5 GB, so building it is pointless
    $wheels = (& ".venv\Scripts\python.exe" -c "import torch; print(torch.__version__)" 2>$null)
    Write-Host "torch in the venv: $wheels"
    if ($wheels -notmatch "cu126") { throw "the venv has $wheels, not the cu126 wheels" }
}

# --- 4. the static ffmpeg and ffprobe of the build ---------------------------
# The program drives ffmpeg with `-progress` and `-/filter_complex <file>`, so it needs
# the full build with ffprobe; the imageio-ffmpeg binary has no ffprobe. The app resolves
# only the bundled copy and never looks at PATH (a machine with its own ffmpeg in PATH
# would cut with it and fail with "Unrecognized option" when that build differs), so the
# binaries are shipped by the spec inside `_internal\bin`.
#
# Only the two exes travel: the build must be the STATIC one of tools\fetch_ffmpeg.ps1,
# never the ffmpeg of the machine. A shared build (ffmpeg.exe + avcodec-*.dll, the BtbN
# shared zip of D:\ffmpeg) starts on the build machine only because its DLLs sit in the
# same folder there, and dies on a clean machine with 0xC0000135 (STATUS_DLL_NOT_FOUND).
# The check below runs the binaries with a PATH that has nothing but Windows, so a shared
# build stops the build here, not the user's first cut.
$ffDir = Join-Path $PSScriptRoot "tools\ffmpeg"
if (-not (Test-Path (Join-Path $ffDir "ffmpeg.exe")) -or
    -not (Test-Path (Join-Path $ffDir "ffprobe.exe"))) {
    Write-Host "ffmpeg/ffprobe not in tools\ffmpeg: downloading the official static build"
    & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "tools\fetch_ffmpeg.ps1")
}
$machinePath = $env:PATH
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
try {
    foreach ($name in @("ffmpeg.exe", "ffprobe.exe")) {
        $path = Join-Path $ffDir $name
        if (-not (Test-Path $path)) { throw "$name is missing after fetch_ffmpeg.ps1" }
        $ErrorActionPreference = "Continue"
        # the whole output is read: `Select-Object -First 1` closes the pipe early and a
        # static ffmpeg can die of it with a non-zero code that is not a real failure
        $output = (& $path -hide_banner -version 2>&1)
        $code = $LASTEXITCODE
        $ErrorActionPreference = "Stop"
        # `$binVersion`, never `$version`: the app version comes from the git tag and is the
        # name of the installer, and the banner of ffprobe made an installer called
        # "YoFunscripter-Setup-ffprobe version N-129398... Copyright (c) ... .exe"
        $binVersion = @($output) | Select-Object -First 1
        if ($code -ne 0 -or -not $binVersion) {
            throw "$path does not start without the DLLs of the machine (exit $code): " +
                  "replace tools\ffmpeg with the static build of tools\fetch_ffmpeg.ps1"
        }
        Write-Host "$($name): $binVersion"
    }
} finally {
    $env:PATH = $machinePath
}

# --- 5. PyInstaller ----------------------------------------------------------
# uv and PyInstaller write progress on stderr: NativeCommandError must not stop the
# script, the exit code is the real check. `--no-sync` keeps the venv as it is: a plain
# `uv run` syncs the project and puts the CPU torch wheels back over the cu126 ones.
#
# PATH is filtered to the directories that exist. PyInstaller resolves the DLL
# dependencies of every binary through PATH, and a dead entry makes it stop with
# `FileNotFoundError` on a file of that directory. The machine has `C:\Users\Home\miniconda3`
# in PATH with no folder behind it, and `libcrypto-3-x64.dll` is a dependency of `_ssl.pyd`,
# so the CUDA build died on `miniconda3\Library\bin\libcrypto-3-x64.dll`. The real file is
# in the uv python install, which stays in PATH and is found after the filter.
$before = ($env:PATH -split ";") | Where-Object { $_ }
$alive = $before | Where-Object { Test-Path $_ }
$env:PATH = ($alive -join ";")
Write-Host "PATH: $($alive.Count) entries kept, $($before.Count - $alive.Count) dead entries dropped"
if (Test-Path "dist") { Remove-Item -Recurse -Force "dist" }
$ErrorActionPreference = "Continue"
uv run --no-sync pyinstaller --clean --noconfirm yofunscripter.spec
$code = $LASTEXITCODE
$ErrorActionPreference = "Stop"
if ($code -ne 0) { throw "PyInstaller failed" }

# --- 6. the binaries of the build -------------------------------------------
# The spec puts tools\ffmpeg into `_internal\bin`; a build without them cannot cut, so
# the missing file stops the build before the 1.8 GB installer is written.
foreach ($name in @("ffmpeg.exe", "ffprobe.exe")) {
    $shipped = "dist\yoFunscripter\_internal\bin\$name"
    # `${shipped}`: `$shipped:` would be read as a drive-qualified variable reference
    if (-not (Test-Path $shipped)) { throw "the build has no ${shipped}: the app cannot cut" }
}
Write-Host "binaries: _internal\bin\ffmpeg.exe, _internal\bin\ffprobe.exe"

# --- 7. Inno Setup ----------------------------------------------------------
# The version is the contract with the updater (SETUP_PREFIX + version), and Inno Setup
# builds the file name of the installer from it, so a value that is not a dotted number
# stops the build before the installer is written.
if ($version -notmatch "^\d+(\.\d+)*$") {
    throw "the version is not a number: '$version' (from git describe --tags)"
}
$iscc = Get-Command "iscc.exe" -ErrorAction SilentlyContinue
if (-not $iscc) {
    # the per-user install created by winget without administrator rights
    $candidates = @(
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    )
    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) { $iscc = $candidate; break }
    }
}
if (-not $iscc) {
    Write-Warning "Inno Setup not found: the installer is not built. Install it with: winget install -e --id JRSoftware.InnoSetup"
    exit 0
}

& $iscc "/DProductVersion=$version" "/DVersionTuple=$tupleText" "installer\yofunscripter.iss"
$code = $LASTEXITCODE
if ($code -ne 0) { throw "Inno Setup failed" }

# --- 8. SHA-256 of the installer -------------------------------------------
# The prefix YoFunscripter-Setup- is the contract with the updater (constants.py).
$setup = "dist\install\YoFunscripter-Setup-$version.exe"
if (-not (Test-Path $setup)) { throw "installer not produced: $setup" }
$hash = (Get-FileHash -Algorithm SHA256 $setup).Hash.ToLower()
$hashFile = "$setup.sha256"
# No byte-order mark: the file is plain text, so `sha256sum -c` and Get-FileHash
# comparisons read it as is (Set-Content -Encoding utf8 adds a BOM in Windows 5.1).
[System.IO.File]::WriteAllText($hashFile, "$hash  $(Split-Path $setup -Leaf)`n", [System.Text.UTF8Encoding]::new($false))
Write-Host "Installer: $setup"
Write-Host "SHA-256:   $hash"
