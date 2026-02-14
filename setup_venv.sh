#!/bin/bash
# Use a venv so imgkit can be installed (Homebrew Python blocks pip install system-wide).
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "Creating .venv..."
  python3 -m venv .venv
fi
echo "Activating .venv and installing imgkit..."
.venv/bin/pip install --upgrade pip
.venv/bin/pip install imgkit
echo "Done. Run the script with:  .venv/bin/python fuel_bills.py"
echo "Or run:  ./run_fuel_bills.sh"
