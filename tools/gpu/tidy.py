"""Moves the single frames of finished film jobs out of the way:  out/<job>/film  ->  _to_delete/<job>_film

Nothing is deleted. Both folders lie on the same drive, so a move is a rename and takes no time. Afterwards the folder _to_delete can be
deleted by hand (or a folder moved back, should the frames be wanted again).

Only a folder named `film` directly inside a job's folder is touched, and only if
  - the job has ended (done.json lies beside it),
  - everything below it is a numbered frame (0000.jpg, 0001.jpg, ...) inside one folder per take (beside the folders only
    their notes, <take>.json), and
  - the video of every take is there (out/<job>/<take>.mp4, not empty): frames without their video stay.
The videos stay where they are.

tidy.py OUT_FOLDER TARGET_FOLDER [dry]        dry: only says what it would move
"""
import os, re, sys

out, target = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
dry = len(sys.argv) > 3 and sys.argv[3] == 'dry'
FRAME = re.compile(r'^\d{4,6}\.jpg$')


def look(job):
    """(frames, bytes, None) for a film folder that may be moved, or (0, 0, reason)"""
    d = os.path.join(out, job); f = os.path.join(d, 'film')
    if not os.path.exists(os.path.join(d, 'done.json')): return 0, 0, 'the job has not ended'
    n = b = 0
    names = sorted(os.listdir(f)); takes = [x for x in names if os.path.isdir(os.path.join(f, x)) and not os.path.islink(os.path.join(f, x))]
    for x in names:                                 # beside the take folders only their small notes (<take>.json) may lie
        if x not in takes and not (x.endswith('.json') and x[:-5] in takes and os.path.isfile(os.path.join(f, x)) and not os.path.islink(os.path.join(f, x))):
            return 0, 0, 'holds something that is neither a take folder nor the note of one: ' + x
    for take in takes:
        t = os.path.join(f, take)
        video = os.path.join(d, take + '.mp4')
        if not os.path.isfile(video) or os.path.getsize(video) == 0: return 0, 0, 'the video of take ' + take + ' is missing'
        for name in os.listdir(t):
            p = os.path.join(t, name)
            if os.path.islink(p) or not os.path.isfile(p) or not FRAME.match(name): return 0, 0, 'holds something that is not a frame: ' + take + '/' + name
            n += 1; b += os.path.getsize(p)
    return n, b, None


moved = []; kept = []; frames = size = 0
for job in sorted(os.listdir(out)):
    f = os.path.join(out, job, 'film')
    if job.startswith('_') or os.path.islink(os.path.join(out, job)) or os.path.islink(f) or not os.path.isdir(f): continue
    n, b, why = look(job)
    dst = os.path.join(target, job + '_film')
    if why is None and os.path.exists(dst): why = 'a folder of that name is already in ' + os.path.basename(target)
    if why: kept.append((job, why)); continue
    if not dry:
        os.makedirs(target, exist_ok=True); os.rename(f, dst)
    moved.append((job, n, b)); frames += n; size += b

for job, n, b in moved: print('%s %-28s %6d frames %8.1f MB' % ('would move' if dry else 'moved', job, n, b / 1e6))
for job, why in kept: print('kept       %-28s %s' % (job, why))
print('%s: %d film folders, %d frames, %.2f GB, to %s' % ('DRY RUN, nothing moved' if dry else 'moved', len(moved), frames, size / 1e9, target))
print('kept: %d' % len(kept))
