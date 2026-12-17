#!/bin/bash
set -eu
cd "$(dirname "$0")"
if ! command -v python3.11 >/dev/null; then
  echo "Install Python 3.11 from python.org and reopen Terminal."
  exit 1
fi
python3.11 -m venv work/mac
work/mac/bin/python -m pip install -r app/mac.txt
work/mac/bin/python app/setup.py
exec bash Start.command
