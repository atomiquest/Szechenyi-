#!/bin/bash
# The whole sky bake for other times of day and the files of the page (evening.py): about 10 minutes on two free cores, 0.8 GB, 1.2 GB for a moment
# at the start of every step. Every step is a process of its own; one that is killed for lack of memory is started again and goes on where it was.
# usage: PLAN=4 build/bake/evening.sh [draft|final] [resume]     then: evening.py pack        resume: keep what is finished already
# ROOM=3000: start a step only when `free -m` shows that many MB available (waits 10 minutes at most)
cd "$(dirname "$0")/../.."; export PLAN=${PLAN:-4} SKY=${SKY:-/tmp/light/cache8/}; q=${1:-final}; mkdir -p "$SKY"
[ "$2" = resume ] || rm -f "$SKY/$q".*.done "$SKY/$q.done" "$SKY"/part_*
room() { for i in $(seq 1 120); do [ "$(free -m | awk '/Mem/{print $7}')" -ge "${ROOM:-0}" ] && return; sleep 5; done; }
for s in radiosity seen volume ground walls; do
  [ -e "$SKY/$q.$s.done" ] && continue
  for k in $(seq 1 15); do room; python3 build/bake/evening.py sky $s $q >> "$SKY/$q.log" 2>&1 && break; echo "$s: once more" >> "$SKY/$q.log"; sleep 8; [ $k = 15 ] && exit 1; done
  touch "$SKY/$q.$s.done"
done
echo "all steps done" >> "$SKY/$q.log"; touch "$SKY/$q.done"
