#!/usr/bin/env bash
# Builds serial-card-promo-30s.mp4. Needs blender, kicad-cli, uv and ffmpeg.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build/{fw,fonts,frames}

fetch() { [ -f "$1" ] || { curl -fsSL -o "$1.part" "$2" && mv "$1.part" "$1"; }; }
FONTS=https://raw.githubusercontent.com/google/fonts/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl
fetch build/fonts/inter.ttf "$FONTS/inter/Inter%5Bopsz,wght%5D.ttf"
fetch build/fonts/mono.ttf "$FONTS/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf"
# Laptop model by Framework Computer, CC BY 4.0.
fetch build/fw/fw13pro.stp "https://raw.githubusercontent.com/FrameworkComputer/Framework-Laptop-13/f09bb7e2e7dfc6ac78a091f5b1e58a3904282dbe/Framework%20Laptop%2013%20Pro%20CAD.stp"
[ -f build/fw/fw13pro.glb ] || uv run -q --python 3.12 --with cadquery-ocp==8.0.1.1.0 python step_to_glb.py build/fw/fw13pro.stp build/fw/fw13pro.glb 0.05

PCB=../serial-card/hardware/serial-card.kicad_pcb
kicad-cli pcb export glb "$PCB" -o build/board.glb -f --include-tracks --include-pads --include-zones --include-silkscreen --include-soldermask --subst-models
kicad-cli pcb export glb "$PCB" -o build/tracks.glb -f --include-tracks --no-board-body --no-components

uv run -q --with pillow python terminal.py
for shot in macro build hero; do blender -b --python-exit-code 1 -P studio.py -- $shot; done
for shot in dock sense; do blender -b --python-exit-code 1 -P laptop.py -- $shot; done
for shot in macro build dock sense hero; do blender -b build/$shot.blend -a; done

uv run -q --with numpy python sound.py
uv run -q --with numpy --with pillow python finish.py
