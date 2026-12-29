#!/usr/bin/env bash
# Two-pass loudness master for a finished video.
# Usage: bash master.sh in.mp4 out.mp4 [target_lufs]   (default -14, true peak -1.5)
# Video is copied untouched; audio gets high-pass, gentle compression, loudness and a limiter.
set -euo pipefail
IN="$1"; OUT="$2"; I="${3:--14}"
PRE="highpass=f=28,acompressor=threshold=0.08:ratio=2.2:attack=10:release=180"
STATS=$(ffmpeg -hide_banner -i "$IN" -vn -af "$PRE,loudnorm=I=$I:TP=-1.5:LRA=11:print_format=json" -f null - 2>&1 | sed -n '/^{/,/^}/p')
get(){ echo "$STATS" | sed -n "s/.*\"$1\" : \"\(.*\)\".*/\1/p"; }
LN="loudnorm=I=$I:TP=-1.5:LRA=11:measured_I=$(get input_i):measured_TP=$(get input_tp):measured_LRA=$(get input_lra):measured_thresh=$(get input_thresh):offset=$(get target_offset):linear=true"
ffmpeg -hide_banner -y -i "$IN" -c:v copy -af "$PRE,$LN,alimiter=limit=0.84:level=false" -c:a aac -b:a 320k -ar 48000 -movflags +faststart "$OUT"
ffmpeg -hide_banner -i "$OUT" -vn -af ebur128=peak=true -f null - 2>&1 | grep -E "I:|Peak:" | tail -2
