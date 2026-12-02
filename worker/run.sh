#!/bin/sh
# Starts the Student Central worker with the project's virtual environment, from any folder (macOS/Linux)
cd "$(dirname "$0")/.." && exec venv/bin/python worker/fill_check_request.py
