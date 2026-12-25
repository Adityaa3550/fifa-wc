#!/usr/bin/env bash
# Render's start command: bash render-start.sh. The settings keep memory use low.
export MALLOC_ARENA_MAX=2 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
exec python -m streamlit run app/main.py --server.address 0.0.0.0 --server.port "${PORT:-10000}" --server.headless true --server.fileWatcherType none
