#!/bin/bash
set -euo pipefail

# Local Server Starter Script for NEAT-AI Explore
#
# Uses Python 3 (standard library only) to serve this repo over HTTP.
#
# Usage:
#   ./helpers/server.sh [port] [dir]
#
# Defaults:
# - port: 8000
# - dir:  docs  (matches the deployed GitHub Pages / PWA output)

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Change to project root directory
cd "$PROJECT_ROOT"

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
  echo "❌ Error: Python 3 is not installed or not in PATH"
  echo "Please install Python 3 from https://www.python.org/"
  exit 1
fi

# Get args or use defaults
PORT="${1:-8000}"
DIR="${2:-docs}"

echo "🚀 Starting NEAT-AI Explore local server"
echo "📁 Project root: $PROJECT_ROOT"
echo "📦 Serving dir:   $DIR"
echo "🌐 URL:           http://localhost:$PORT"
echo "⏹️  Press Ctrl+C to stop the server"
echo ""

exec python3 "$SCRIPT_DIR/server.py" "$PORT" "$DIR"

