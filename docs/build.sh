#!/usr/bin/env bash
set -euo pipefail

# Ensure tools:
# - mermaid-cli (mmdc)
# - pandoc
# - a PDF engine (wkhtmltopdf or weasyprint or xelatex)
# Recommended: npm i -g @mermaid-js/mermaid-cli

HERE=$(cd "$(dirname "$0")" && pwd)
DIAG_DIR="$HERE/diagrams"
OUT_DIR="$HERE"

mkdir -p "$DIAG_DIR"

render_mermaid() {
  local in_file="$1"
  local out_file="$2"
  if command -v mmdc >/dev/null 2>&1; then
    echo "Rendering $in_file via local mmdc..."
    mmdc -i "$in_file" -o "$out_file" -b transparent -w 1600
  elif command -v docker >/dev/null 2>&1; then
    echo "Rendering $in_file via Docker (minlag/mermaid-cli)..."
    docker run --rm -v "$DIAG_DIR":/data minlag/mermaid-cli \
      -i "/data/$(basename "$in_file")" -o "/data/$(basename "$out_file")" -b transparent -w 1600
  elif command -v curl >/dev/null 2>&1; then
    echo "Rendering $in_file via Kroki (web service)..."
    curl -s -X POST https://kroki.io/mermaid/png \
      -H "Content-Type: text/plain" \
      --data-binary @"$in_file" -o "$out_file"
  else
    echo "ERROR: No Mermaid renderer found. Install one of:"
    echo "  - npm i -g @mermaid-js/mermaid-cli (provides 'mmdc')"
    echo "  - Docker (uses minlag/mermaid-cli image)"
    echo "  - Or ensure 'curl' is available for Kroki fallback"
    exit 1
  fi
}

# Render diagrams to PNG
render_mermaid "$DIAG_DIR/component.mmd" "$DIAG_DIR/component.png"
render_mermaid "$DIAG_DIR/sequence.mmd" "$DIAG_DIR/sequence.png"

# Choose PDF engine
PDF_ENGINE=${PDF_ENGINE:-wkhtmltopdf}
if ! command -v pandoc >/dev/null 2>&1; then
  echo "ERROR: pandoc is not installed. Install it, e.g. 'brew install pandoc' or see https://pandoc.org/installing.html"
  exit 1
fi

if ! command -v "$PDF_ENGINE" >/dev/null 2>&1; then
  echo "WARNING: PDF engine '$PDF_ENGINE' not found. Trying 'weasyprint'..."
  if command -v weasyprint >/dev/null 2>&1; then
    PDF_ENGINE=weasyprint
  else
    echo "WARNING: 'weasyprint' not found. Falling back to 'xelatex' (requires LaTeX)."
    PDF_ENGINE=xelatex
  fi
fi

# Build PDF via pandoc
pandoc "$HERE/REPORT.md" \
  -o "$OUT_DIR/AEGIS_Sentinel_Architecture.pdf" \
  --from markdown \
  --pdf-engine="$PDF_ENGINE" \
  -V margin-left=20mm -V margin-right=20mm -V margin-top=20mm -V margin-bottom=20mm \
  -V title="AEGIS Sentinel: Architecture & Design"

echo "PDF generated: $OUT_DIR/AEGIS_Sentinel_Architecture.pdf" 