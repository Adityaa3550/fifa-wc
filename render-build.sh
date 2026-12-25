#!/usr/bin/env bash
# Render's build command: bash render-build.sh
set -e
pip install -r requirements.txt
python -m app.prepare
