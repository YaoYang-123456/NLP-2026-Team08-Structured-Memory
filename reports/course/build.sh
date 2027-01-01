#!/bin/bash
set -eu
cd "$(dirname "$0")"
out="${1:-../../output/course}"
mkdir -p "$out"
export TEXINPUTS="../templates/jos:${TEXINPUTS:-}:"
source='\input{main.tex}'
if [ -n "${2:-}" ]; then
  source="\\def\\MemberFile{$(realpath "$2")}\\input{main.tex}"
fi
for pass in 1 2; do
  xelatex -no-shell-escape -halt-on-error -interaction=nonstopmode -jobname=team08 -output-directory="$out" "$source" >"$out/compile.log" || { tail -35 "$out/compile.log"; exit 1; }
done
grep -E 'Output written|Overfull|Missing character|undefined' "$out/compile.log" || true
