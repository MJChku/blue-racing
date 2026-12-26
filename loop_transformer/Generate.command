#!/bin/zsh
set -eu
cd "${0:A:h}"
print 'Legacy scripted landscape renderer • Apple Metal'
print 'Try “cartoon fox in a balloon over a lake at sunrise” or “snowy mountains under an aurora”.'
read -r 'scene?Scene (Return for the balloon flight): '
read -r 'duration?Seconds (Return for 6): '
folder="outputs/$(date +%Y%m%d-%H%M%S)"
args=()
if [[ -n "$scene" ]]; then args+=("$scene"); fi
.venv/bin/python run.py "${args[@]}" --mode video --seconds "${duration:-6}" --out "$folder"
print "Saved $PWD/$folder/video.mp4"
if [[ -t 0 ]]; then
    open "$folder/video.mp4"
fi
