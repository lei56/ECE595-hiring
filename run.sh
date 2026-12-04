#!/usr/bin/bash
set -euo pipefail

PYTHON_BIN="${PYTHON_BIN:-python3}"
CONFIG_FILE="config/config.json"

# Clean templates → /data/resume/sg
echo "Cleaning templates in $CONFIG_FILE..."
"$PYTHON_BIN" src/clean_templates.py --config "$CONFIG_FILE"

# Populate templates → /data/resume/us
echo "Populating templates in $CONFIG_FILE..."
"$PYTHON_BIN" src/populate_templates.py --config "$CONFIG_FILE" 

# Run experiments, raw results → /data/raw, processed results → /data/processed
echo "Running wrapper with config $CONFIG_FILE..."
"$PYTHON_BIN" src/llm_wrapper.py --config "$CONFIG_FILE"

# Generate plots → /data/plots