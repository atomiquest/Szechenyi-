#!/bin/bash
# Fetches the free material that some of the scripts read into ext/ (about 180 MB, not part of this repository).
set -euo pipefail
cd "$(dirname "$0")/.."; mkdir -p ext

get() {      # folder, repository, commit, parts of it
  local to=ext/$1 url=https://github.com/$2.git at=$3; shift 3
  if [ -e "$to" ]; then echo "$to: already there"; return; fi
  git clone --quiet --filter=blob:none --no-checkout "$url" "$to"
  git -C "$to" sparse-checkout set "$@"
  git -C "$to" checkout --quiet "$at"
  echo "$to: $(du -sh --exclude=.git "$to" | cut -f1)"
}

# Statues (props/): not copyrighted, see Assets/ThreeDScans/Acknowledgement.txt there
get ThreeDScans keijiro/ThreeDScans d7c6be2a997fb38ec850d7a0f03fa627bd736216 Assets/ThreeDScans/{Athena,Hermes,MarblePlayer,Nymph,Penelope,SphepherdBoy}
# People (people/): body, shapes, skeleton, skins and masks of the MakeHuman project, CC0
get makehuman makehumancommunity/makehuman a8bc2d54ff0ac92e78ff71431b1023eda42bf482 makehuman/data/{3dobjs,rigs,targets}
get makehuman-data makehuman-js/makehuman-data e5d1a42cb469025a6d2b3ecea3e0252e6feccc1f public/data/skins
get mpfb2 makehumancommunity/mpfb2 30c159e4632ce72a6c0c6ec9650987cf432608cc src/mpfb/data/textures
