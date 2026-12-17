#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [[ ! -x work/mac/bin/python ]]; then
  echo "Run bash Setup.command first."
  exit 1
fi
exec work/mac/bin/python app/mac.py
