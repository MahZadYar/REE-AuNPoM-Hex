<#
.SYNOPSIS
    Builds the ACS Table of Contents (TOC) graphic directly to out/toc-graphic.{pdf,png}
    from real COMSOL/ASSTEROID data plates and the TikZ/LuaLaTeX master composer.
#>
$ErrorActionPreference = "Stop"
$srcDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$pkgDir  = Split-Path -Parent $srcDir
$outDir  = Join-Path $pkgDir "out"
$rootDir = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $pkgDir))
$tikzScripts = Join-Path $rootDir ".agents\skills\tikz-diagrams\scripts"

if (-not (Test-Path $outDir)) {
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null
}

function Invoke-Checked {
    param([string]$Label, [scriptblock]$Command)
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "$Label failed with exit code $LASTEXITCODE"
    }
}

Push-Location $srcDir
try {
    Write-Host "[1/5] Exporting Python vector data plates..." -ForegroundColor Cyan
    Invoke-Checked "export_toc_plates.py" { python "export_toc_plates.py" }

    $safetyScript = Join-Path $tikzScripts "check_tikz_safety.py"
    if (Test-Path $safetyScript) {
        Write-Host "[2/5] Running TikZ static safety check..." -ForegroundColor Cyan
        Invoke-Checked "check_tikz_safety.py" { python $safetyScript "toc-graphic.tex" }
    } else {
        Write-Warning "check_tikz_safety.py not found at $safetyScript"
    }

    Write-Host "[3/5] Compiling toc-graphic.tex with LuaLaTeX..." -ForegroundColor Cyan
    Invoke-Checked "lualatex" { lualatex -interaction=nonstopmode -halt-on-error "toc-graphic.tex" }

    $srcPdf = Join-Path $srcDir "toc-graphic.pdf"
    $outPdf = Join-Path $outDir "toc-graphic.pdf"
    Copy-Item $srcPdf $outPdf -Force

    Write-Host "[4/5] Rendering 600 DPI PNG and verifying exact ACS page size..." -ForegroundColor Cyan
    $outPng = Join-Path $outDir "toc-graphic.png"
    $pyRender = @"
import pymupdf
doc = pymupdf.open(r'$outPdf')
page = doc[0]
w_cm = page.rect.width * 2.54 / 72.0
h_cm = page.rect.height * 2.54 / 72.0
print(f'PDF size: {page.rect.width:.2f} x {page.rect.height:.2f} pt = {w_cm:.3f} x {h_cm:.3f} cm')
assert abs(w_cm - 8.25) < 0.05 and abs(h_cm - 4.45) < 0.05, f'Unexpected size: {w_cm} x {h_cm} cm'
pix = page.get_pixmap(dpi=600, alpha=True)
pix.save(r'$outPng')
print(f'PNG rendered: {pix.width} x {pix.height} px (600 DPI)')
doc.close()
"@
    Invoke-Checked "pymupdf render" { python -c $pyRender }

    $visualScript = Join-Path $tikzScripts "check_tikz_visual.py"
    if (Test-Path $visualScript) {
        Write-Host "[5/5] Running TikZ rendered visual QA..." -ForegroundColor Cyan
        $qaJson = Join-Path $outDir "toc-graphic-visual-qa.json"
        & python $visualScript $outPdf --mode compact --report $qaJson
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "check_tikz_visual.py reported issues (exit $LASTEXITCODE); inspect QA report and PNG."
        }
    }

    Write-Host "[TOC Build Complete] $outPdf & $outPng" -ForegroundColor Green
}
finally {
    Pop-Location
}
