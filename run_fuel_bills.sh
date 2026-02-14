#!/bin/bash
# Use project venv (so imgkit works). Install imgkit if needed, then generate PNG fuel bills.
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "No .venv found. Run first:  ./setup_venv.sh"
  exit 1
fi

if ! .venv/bin/python -c "import imgkit" 2>/dev/null; then
  echo "Installing imgkit into .venv..."
  .venv/bin/pip install imgkit
fi

if ! command -v wkhtmltoimage &>/dev/null; then
  echo "wkhtmltoimage not found. Install from: https://wkhtmltopdf.org/downloads.html"
  echo "  (Right-click the .pkg → Open to get past macOS security.)"
  exit 1
fi

echo "Generating PNG bills..."
.venv/bin/python fuel_bills.py
echo "Done. Check the out/ folder."
