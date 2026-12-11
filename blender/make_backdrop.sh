#!/bin/zsh
# Make a personal room backdrop.
#   ./make_backdrop.sh ayda "0.45,0.35,0.8"            # lilac wall
#   PHOTO_DIR=../img/yuyeon ./make_backdrop.sh yuyeon   # fills the polaroids with every .jpg in that folder
#   ./make_backdrop.sh sara "0.9,0.5,0.3" ~/pic.png    # orange wall + a photo on some polaroids (square-ish picture works best)
# Writes img/room_<name>.jpg, then set  backdrop: 'img/room_<name>.jpg'  in js/people.js.
# Takes roughly 15-30 minutes.
cd "$(dirname "$0")"
NAME="$1"; WALLC="${2:-0.72,0.30,0.42}"; PIC="$3"
[ -z "$NAME" ] && { echo "usage: $0 <name> [r,g,b] [photo.png]"; exit 1; }
DOF_F=0.1 SAMPLES=72 WALL="$WALLC" PHOTO_DIR="$PHOTO_DIR" PHOTO="$PIC" OUT_NAME="room_$NAME.jpg" \
  /Applications/Blender.app/Contents/MacOS/Blender -b -P build_room.py -- final
