param([string]$Destination = (Join-Path $PSScriptRoot 'csv-local'))
$ErrorActionPreference = 'Stop'
$manifest = Get-Content -Raw (Join-Path $PSScriptRoot 'source_manifest.json') | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path $Destination | Out-Null
foreach ($entry in $manifest.files) {
    Write-Host ('Downloading ' + $entry.file)
    $target = Join-Path $Destination $entry.file
    Invoke-WebRequest -UseBasicParsing -Uri $entry.url -OutFile ($target + '.part')
    Move-Item -Force ($target + '.part') $target
}
Write-Host ('Saved local exports to ' + $Destination)
