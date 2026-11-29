# Attach the CUDA installer of the local build to the release, together with its .sha256 file.
#
#   powershell -ExecutionPolicy Bypass -File build.ps1 -Cuda
#   powershell -ExecutionPolicy Bypass -File tools\publish_upload.ps1
#
# The updater reads `releases/latest` and takes the asset `YoFunscripter-Setup-<version>.exe`,
# so exactly one setup file must be in the release, and it must be the CUDA build: the CI
# workflow keeps its CPU build as an artifact only. A CPU asset of the same name that is
# already in the release (a release built by the older workflow) is removed here before the
# upload, because GitHub answers `422 already_exists` to a second asset with the name a
# release already has. The token is taken from the git credential manager, the same one
# `git push` uses. A CUDA installer is about 1.7 GB, so the upload is done by `curl.exe`,
# which streams the file: a PowerShell string of that size does not fit in memory.

param(
    [long]$ReleaseId
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$creds = "protocol=https`nhost=github.com`n" | git credential fill
$token = ($creds | Select-String "^password=").Line.Substring(9)
if (-not $ReleaseId) { $ReleaseId = [long](Get-Content "build\release_id.txt" -Raw).Trim() }

# the release must carry the CUDA build, so a CPU build of `build.ps1` without `-Cuda` is not
# uploaded: the CUDA wheels of torch are the marker (build.ps1 checks the same marker before
# PyInstaller runs, and a CPU build has no cudart in the frozen tree)
if (-not (Get-ChildItem "dist\yoFunscripter\_internal\torch\lib\cudart*.dll" -ErrorAction SilentlyContinue)) {
    throw "dist is not a CUDA build: run build.ps1 -Cuda before publishing. The release needs the 1.7 GB CUDA installer, not the 300 MB CPU one"
}

# a CPU installer of the same name (an older release built by the CI workflow) must be gone
# first, so the upload of the CUDA build has the name free
$release = Invoke-RestMethod `
    -Uri "https://api.github.com/repos/flynet/yoFunscripter/releases/$ReleaseId" `
    -Headers @{ Authorization = "token $token" }
foreach ($asset in $release.assets) {
    if ($asset.name -like "YoFunscripter-Setup-*") {
        Invoke-RestMethod -Method Delete -Uri $asset.url `
            -Headers @{ Authorization = "token $token" } | Out-Null
        Write-Host ("removed the release asset $($asset.name) " +
                    "($([math]::Round($asset.size / 1MB, 1)) MB)")
    }
}

$uploaded = @()
foreach ($file in Get-ChildItem "dist\install\YoFunscripter-Setup-*") {
    $out = Join-Path $env:TEMP ("asset-" + $file.Name + ".json")
    if (Test-Path $out) { Remove-Item -Force $out }
    $url = "https://uploads.github.com/repos/flynet/yoFunscripter/releases/$ReleaseId" +
           "/assets?name=" + $file.Name
    # `--data-binary @file` streams the file; the response body is the asset, saved to a
    # file so the JSON is not swallowed by the console
    & curl.exe -sS -X POST $url -H "Authorization: token $token" `
        -H "Content-Type: application/octet-stream" --data-binary "@$($file.FullName)" `
        -o $out -w "%{http_code}"
    if (-not (Test-Path $out)) { throw "curl wrote no response for $($file.Name)" }
    $body = [System.IO.File]::ReadAllText($out)
    if ($body -notmatch '"id"') { throw "upload of $($file.Name) failed: $body" }
    $asset = $body | ConvertFrom-Json
    $uploaded += $asset
    Remove-Item -Force $out
    Write-Host "uploaded $($file.Name) ($([math]::Round($file.Length / 1MB, 1)) MB) as asset $($asset.id)"
}

Write-Host "release assets:"
foreach ($asset in $uploaded) { Write-Host "  $($asset.name)" }
