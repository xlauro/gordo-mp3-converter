$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$FfmpegVersion = "9.1"
$FfmpegUrl = "https://github.com/GyanD/codexffmpeg/releases/download/$FfmpegVersion/ffmpeg-$FfmpegVersion-essentials_build.zip"
$FfmpegSha256 = "b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd"

$BuildDir = Join-Path $Root "build"
$FfmpegZip = Join-Path $BuildDir "ffmpeg-$FfmpegVersion-essentials_build.zip"
$FfmpegExe = Join-Path $BuildDir "ffmpeg.exe"

New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null

# Baixa o ffmpeg fixado apenas se ainda nao estiver no cache com hash valido
$NeedDownload = $true
if (Test-Path $FfmpegZip) {
    $ExistingHash = (Get-FileHash -Path $FfmpegZip -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($ExistingHash -eq $FfmpegSha256) {
        $NeedDownload = $false
    } else {
        Remove-Item -Force $FfmpegZip
    }
}

if ($NeedDownload) {
    Write-Host "Baixando ffmpeg $FfmpegVersion..."
    Invoke-WebRequest -Uri $FfmpegUrl -OutFile $FfmpegZip
    $ActualHash = (Get-FileHash -Path $FfmpegZip -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($ActualHash -ne $FfmpegSha256) {
        Remove-Item -Force $FfmpegZip
        throw "SHA256 invalido para ffmpeg: esperado $FfmpegSha256, obtido $ActualHash"
    }
}

# Extrai apenas ffmpeg.exe do zip
Write-Host "Extraindo ffmpeg.exe..."
Add-Type -AssemblyName System.IO.Compression.FileSystem
$Zip = [System.IO.Compression.ZipFile]::OpenRead($FfmpegZip)
try {
    $Entry = $Zip.Entries | Where-Object { $_.FullName -match '[/\\]bin[/\\]ffmpeg\.exe$' } | Select-Object -First 1
    if (-not $Entry) {
        throw "ffmpeg.exe nao encontrado dentro de $FfmpegZip"
    }
    [System.IO.Compression.ZipFileExtensions]::ExtractToFile($Entry, $FfmpegExe, $true)
} finally {
    $Zip.Dispose()
}

# Limpa saidas anteriores
if (Test-Path (Join-Path $Root "dist\Converter MP3")) {
    Remove-Item -Recurse -Force (Join-Path $Root "dist\Converter MP3")
}
if (Test-Path (Join-Path $Root "Output")) {
    Remove-Item -Recurse -Force (Join-Path $Root "Output")
}

Write-Host "Empacotando com PyInstaller..."
$IconPath = Join-Path $Root "app\icone.ico"
$AppDir = Join-Path $Root "app"
$EntryScript = Join-Path $Root "app\converter_mp3.pyw"

& uv run --frozen pyinstaller `
    --onedir `
    --noconsole `
    --noconfirm `
    --clean `
    --name "Converter MP3" `
    --icon $IconPath `
    --paths $AppDir `
    --specpath $BuildDir `
    --add-binary "$FfmpegExe;." `
    --add-data "$IconPath;." `
    --collect-all tkinterdnd2 `
    $EntryScript

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller falhou com codigo $LASTEXITCODE"
}

$DistExe = Join-Path $Root "dist\Converter MP3\Converter MP3.exe"
$BundledFfmpeg = Join-Path $Root "dist\Converter MP3\_internal\ffmpeg.exe"
$BundledIcon = Join-Path $Root "dist\Converter MP3\_internal\icone.ico"
$BundledTkdnd = Join-Path $Root "dist\Converter MP3\_internal\tkinterdnd2"
foreach ($Required in @($DistExe, $BundledFfmpeg, $BundledIcon, $BundledTkdnd)) {
    if (-not (Test-Path $Required)) {
        throw "Arquivo ou pasta obrigatoria ausente no bundle: $Required"
    }
}

# Localiza o compilador do Inno Setup
$Iscc = $null
$IsccCmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($IsccCmd) {
    $Iscc = $IsccCmd.Source
} else {
    $Candidates = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles}\Inno Setup 6\ISCC.exe",
        "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe"
    )
    $Iscc = $Candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}

if (-not $Iscc) {
    throw "Inno Setup (ISCC.exe) nao encontrado. Instale o Inno Setup 6 para gerar o instalador."
}

Write-Host "Gerando instalador com Inno Setup ($Iscc)..."
& $Iscc (Join-Path $Root "installer.iss")
if ($LASTEXITCODE -ne 0) {
    throw "ISCC.exe falhou com codigo $LASTEXITCODE"
}

$Installer = Join-Path $Root "Output\Instalador-Converter-MP3.exe"
if (-not (Test-Path $Installer)) {
    throw "Instalador nao encontrado: $Installer"
}

$SizeMB = [math]::Round((Get-Item $Installer).Length / 1MB, 2)
Write-Host "Build concluido: $Installer ($SizeMB MB)"
