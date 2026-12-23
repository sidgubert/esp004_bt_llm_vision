#!/usr/bin/env bash
# Monta dist/anonymous.zip para a revisão duplo-cega e falha se sobrar alguma identificação.
set -euo pipefail
cd "$(dirname "$0")/.."
out=dist/anonymous
rm -rf "$out" "$out.zip"
mkdir -p "$out/paper" "$out/results"
cp -r src config scripts tests assets requirements.txt requirements-lock.txt .env.example "$out/"
cp paper/generate_figures.py "$out/paper/"
cp results/*.csv results/*.jsonl "$out/results/"
find "$out" -name __pycache__ -prune -exec rm -rf {} +
rm "$out/scripts/make_anonymous.sh"
sed '/<!-- identidade -->/,/<!-- \/identidade -->/d; /v1_2026-12-18/d' README.md > "$out/README.md"
if grep -rniE 'gubert|sidnelson|diaz|díaz|amado|erivando|soares marques|ifba|ppgesp|esp004|vit[oó]ria da conquista|/home/|@gmail|AIza' "$out"; then
    echo "ERRO: identificação encontrada acima" >&2
    exit 1
fi
(cd dist && zip -qr anonymous.zip anonymous)
echo "[OK] $out.zip ($(du -h "$out.zip" | cut -f1))"
