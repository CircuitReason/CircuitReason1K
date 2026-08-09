#!/usr/bin/env bash
set -euo pipefail

CONFIG="${1:-configs/pipeline.yaml}"
python -m circuitreason.cli "$CONFIG"
