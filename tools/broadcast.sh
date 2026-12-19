#!/usr/bin/env bash
# FM broadcast voice chain: HPF 80 Hz, warmth 135 Hz, presence 4 kHz,
# fast heavy compression, limiter, then two-pass loudness to -14 LUFS.
# Usage: broadcast.sh in.wav out.mp3
set -euo pipefail
IN="$1"; OUT="$2"
CHAIN="highpass=f=80:poles=2,\
equalizer=f=135:t=o:w=1.0:g=3.5,\
equalizer=f=4000:t=o:w=1.2:g=3,\
acompressor=threshold=-26dB:ratio=6:attack=2:release=90:knee=4:makeup=8,\
alimiter=limit=0.89:attack=1:release=40:level=disabled"
M=$(ffmpeg -hide_banner -i "$IN" -af "$CHAIN,loudnorm=I=-14:TP=-1:LRA=7:print_format=json" -f null - 2>&1 | sed -n '/^{/,/^}/p')
g(){ echo "$M" | python3 -c "import sys,json;print(json.load(sys.stdin)['$1'])"; }
ffmpeg -hide_banner -loglevel error -y -i "$IN" -af "$CHAIN,loudnorm=I=-14:TP=-1:LRA=7:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true,aresample=44100" -ac 2 -b:a 192k "$OUT"
