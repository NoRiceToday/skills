#!/usr/bin/env bash
# Usage: assemble.sh <template.html> <out.html>
# Copies the template and replaces the line `/* @base */` with base.css.
set -euo pipefail
[[ $# -eq 2 ]] || { echo "usage: $0 <template.html> <out.html>" >&2; exit 2; }
base="$(cd "$(dirname "$0")/.." && pwd)/base.css"
grep -q '/\* @base \*/' "$1" || { echo "no /* @base */ line in $1" >&2; exit 1; }
awk -v base="$base" '/\/\* @base \*\//{ while ((getline l < base) > 0) print l; next } { print }' "$1" > "$2"
echo "$2"
