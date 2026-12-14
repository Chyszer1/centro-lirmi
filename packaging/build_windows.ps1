param(
    [switch]$SkipUiBuild,
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$Version = (python -c "import sys; sys.path.insert(0, 'server'); import version; print(version.APP_VERSION)").Trim()
Write-Host "Building Centro Lirmi v$Version..." -ForegroundColor Cyan

if (-not $SkipUiBuild) {
    $npm = Get-Command npm -ErrorAction SilentlyContinue
    if ($npm) {
        Push-Location (Join-Path $RepoRoot "ui")
        if (-not (Test-Path "node_modules")) {
            npm ci --no-audit --no-fund
        }
        npm run build
        Pop-Location
    }
}

$VenvDir = if (Test-Path (Join-Path $RepoRoot ".venv")) { Join-Path $RepoRoot ".venv" } else { Join-Path $RepoRoot ".venv-build" }
$VenvPy = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    $uv = Get-Command uv -ErrorAction SilentlyContinue
    if ($uv) {
        & $uv.Source venv $VenvDir
    } else {
        python -m venv $VenvDir
    }
}

$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
if ($uvCmd) {
    & $uvCmd.Source pip install --python $VenvPy -r (Join-Path $RepoRoot "requirements.txt") pyinstaller
} else {
    & $VenvPy -m pip install --upgrade pip
    & $VenvPy -m pip install -r (Join-Path $RepoRoot "requirements.txt") pyinstaller
}

& $VenvPy -m PyInstaller --noconfirm --clean (Join-Path $RepoRoot "packaging\centro_lirmi.spec")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$DistDir = Join-Path $RepoRoot "dist"
$AppBundle = Join-Path $DistDir "CentroLirmi"
$LegacyAssetsDir = Join-Path $AppBundle "assets"
New-Item -ItemType Directory -Path $LegacyAssetsDir -Force | Out-Null
Copy-Item (Join-Path $RepoRoot "assets\centro_lirmi.ico") (Join-Path $LegacyAssetsDir "centro_lirmi.ico") -Force
$ZipName = "centro-lirmi-win64-app-v$Version.zip"
$ZipPath = Join-Path $DistDir $ZipName
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $AppBundle "*") -DestinationPath $ZipPath -CompressionLevel Optimal

$ZipHash = (Get-FileHash -Path $ZipPath -Algorithm SHA256).Hash.ToLower()
"$ZipHash  $ZipName" | Set-Content -Path "$ZipPath.sha256" -Encoding ASCII
Write-Host "Created update zip: $ZipPath ($ZipHash)" -ForegroundColor Green

if (-not $SkipInstaller) {
    $isccCandidates = @(
        (Get-Command iscc -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue),
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    ) | Where-Object { $_ -and (Test-Path $_) }

    if ($isccCandidates) {
        $iscc = $isccCandidates[0]
        & $iscc "/DAppVersion=$Version" (Join-Path $RepoRoot "packaging\centro_lirmi.iss")
        if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed." }
        $SetupName = "CentroLirmi-Setup-v$Version.exe"
        $SetupPath = Join-Path $DistDir $SetupName
        $SetupHash = (Get-FileHash -Path $SetupPath -Algorithm SHA256).Hash.ToLower()
        "$SetupHash  $SetupName" | Set-Content -Path "$SetupPath.sha256" -Encoding ASCII
        Write-Host "Created installer: $SetupPath ($SetupHash)" -ForegroundColor Green
    } else {
        Write-Warning "Inno Setup 6 (ISCC.exe) no encontrado; se omitió el .exe instalador."
    }
}
