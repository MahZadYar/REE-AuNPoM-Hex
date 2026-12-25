# Build TikZ diagram to PDF and high-resolution PNG
# Usage: ./build_diagram.ps1                  -> NetDiag_v3.pdf & NetDiag_v3.png (300 DPI)
#        ./build_diagram.ps1 -Dpi 180         -> 180 DPI
param(
    [string]$Diagram = "NetDiag_v3.tex",
    [int]$Dpi = 300
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Base = [System.IO.Path]::GetFileNameWithoutExtension($Diagram)
$TexPath = Join-Path $ScriptDir $Diagram
$PdfPath = Join-Path $ScriptDir "$Base.pdf"
$PngPath = Join-Path $ScriptDir "$Base.png"

if (-not (Test-Path $TexPath)) {
    Write-Error "Source file not found: $TexPath"
    exit 1
}

Write-Host "Compiling $Diagram with xelatex..."
Push-Location $ScriptDir
try {
    # Attempt cleanup of existing outputs if not locked by a viewer
    try { if (Test-Path $PdfPath) { Remove-Item $PdfPath -Force -ErrorAction SilentlyContinue } } catch {}
    try { if (Test-Path $PngPath) { Remove-Item $PngPath -Force -ErrorAction SilentlyContinue } } catch {}
    
    $out = xelatex -interaction=nonstopmode -halt-on-error $Diagram
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $PdfPath)) {
        Write-Error "PDF compilation failed with exit code $LASTEXITCODE`n$out"
        exit 1
    }
    Write-Host "✓ Generated PDF: $PdfPath"

    Write-Host "Rendering raster PNG at $Dpi DPI..."
    pdftoppm -png -r $Dpi -singlefile $PdfPath $Base
    if (Test-Path $PngPath) {
        $sizeKb = [math]::Round((Get-Item $PngPath).Length / 1KB, 1)
        Write-Host "✓ Generated PNG ($Dpi DPI): $PngPath ($sizeKb KB)"
    }
    Remove-Item "$Base.aux", "$Base.log" -Force -ErrorAction SilentlyContinue
}
finally {
    Pop-Location
}
