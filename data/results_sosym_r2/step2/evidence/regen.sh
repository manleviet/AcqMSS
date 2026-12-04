#!/bin/bash
# Regenerate bias config + bias files of the five evaluated models into $1 (run from
# the repo root), then compare each file's sha256 with the committed one under data/.
set -e
OUT=$1; mkdir -p "$OUT/bias-config" "$OUT/bias"
TOML=$OUT/bias_files.toml
printf '[settings]\noutput_dir = "%s"\noutput_format = "both"\nsave_statistics = true\nverbose = false\n' "$OUT/bias" > "$TOML"
for m in REAL-FM-7 fqa arcade-game REAL-FM-4 busybox-1.18.0; do
  mode=$(python3 -c "import yaml;print(yaml.safe_load(open('data/bias-config/$m.yaml'))['cross_tree_candidates']['cross_tree_mode'])")
  PYTHONPATH=. uv run --no-sync python -m apps.generate_bias_config "data/fms/$m.uvl" "$OUT/bias-config/$m.yaml" --cross-tree-mode "$mode" > /dev/null 2>&1
  printf '\n[[models]]\nconfig = "%s"\n' "$OUT/bias-config/$m.yaml" >> "$TOML"
done
PYTHONPATH=. uv run --no-sync python -m apps.generate_bias_files "$TOML" > "$OUT/bias_files.log" 2>&1
for f in "$OUT"/bias-config/*.yaml "$OUT"/bias/*; do
  rel=${f#$OUT/}; c=data/$rel
  a=$(shasum -a 256 < "$f" | cut -c1-16); b=$(shasum -a 256 < "$c" | cut -c1-16)
  if [ "$a" = "$b" ]; then echo "IDENTICAL $rel $a"; else echo "DIFFERS   $rel new=$a committed=$b"; fi
done
