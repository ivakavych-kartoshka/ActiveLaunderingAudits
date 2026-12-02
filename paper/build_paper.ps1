$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    New-Item -ItemType Directory -Force -Path build | Out-Null
    function Invoke-LatexPass {
        pdflatex --disable-installer -interaction=nonstopmode -halt-on-error -file-line-error -output-directory=build main.tex
        if ($LASTEXITCODE -ne 0) { throw 'pdfLaTeX failed. Inspect build/main.log.' }
    }
    Invoke-LatexPass
    bibtex build/main
    if ($LASTEXITCODE -ne 0) { throw 'BibTeX failed. Inspect build/main.blg.' }
    Invoke-LatexPass
    Invoke-LatexPass
    Copy-Item -LiteralPath build/main.pdf -Destination main.pdf -Force
} finally {
    Pop-Location
}
