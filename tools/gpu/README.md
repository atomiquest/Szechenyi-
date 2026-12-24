# Tests on a real graphics card

The scripts in this folder open the page in a browser and look at it: stills from given eye points, the flicker of a view, key N from the
start to the end, the film. On Windows they use the installed Chrome (or Edge) on the fast graphics card of the computer; elsewhere, or with
`BATH_GPU=soft`, the software renderer that comes with playwright (see `bath.py`).

## The worker

`start_gpu_worker.cmd` in the top folder makes a Python environment in `.venv` (playwright, numpy, opencv, an ffmpeg; nothing outside this
folder) and starts `worker.py`. The worker

1. unpacks new files that arrive as `inbox/*.zip` (each zip once),
2. runs the jobs in `jobs/*.json` one after the other (only the kinds listed at the top of `worker.py`; a job cannot start anything else),
3. writes what a job made to `out/<job name>/`, with `log.txt` and, at the end, `done.json`.

`out/_worker/info.json` says which card the browser drew on at the start. Close the window to stop it.

`out/_worker/status.json` holds the job that runs now, those that wait and the last 80 that ended. A file `jobs/_cancel` (any content) ends
the running job. A job that runs past its `timeout` is ended together with the browser it started. At its start, and after such an end,
the worker stops browsers that an earlier run of its own left behind: only `chrome.exe` / `msedge.exe` whose command line names this
folder's own profiles (`.chrome_2` and others whose names begin with `.chrome`) or a Playwright test profile. Your own browser has neither and is never touched.

A job of the kind `tidy` (`{"type": "tidy"}`, or with `"dry": true` to see first what it would do) moves the single frames of finished
film jobs out of the way: `out/<job>/film` becomes `_to_delete/<job>_film`. It deletes nothing and leaves the videos where they are; a
film folder is moved only if the job has ended, every take's video is there and the folder holds nothing but numbered frames. Delete
`_to_delete` by hand when you no longer want the frames.

Options of a job besides its kind: `timeout` (seconds), `window` (`hidden`, `headless`, `shown`), `fresh` (a new browser profile: every
shader is compiled again), `profile` (`"profile": "clean"`: a second browser profile kept between runs, `.chrome_clean` in this folder), `overlay` (`{"js/fog.js": "candidates/x.js"}`: the page with some files exchanged, to try a candidate beside the
page as it is), and for a film `fps` and `crf`.

The test browser keeps its profile, and with it the shader cache, in `.chrome_2`. A profile that has seen very many shader variants
stops being a fair test: on 24 Dec 2026 the first profile (`.chrome`, two days of candidates) kept dropping the newest large program
from its cache, so the page seemed to start in 10 s instead of 5 s every time, while in a clean profile it started in 4 to 5 s. When
start times look odd, try `"profile": "clean"` in the job before blaming the page; the old folder `.chrome` can be deleted.

`&gltime` in the query of an `info` or `page` job (gltime.py) says which shader program costs time at the start: for every program the
time from linkProgram until the link is complete and the time of its first draw, and for a material built more than once the lines by
which the builds differ.

Two switches in the query of `stills.py`: `&tprobe` times every picture, prints whether the PC is on mains power and samples the card's own
totals once a second into `load.csv` (nvidia-smi: load, memory, temperature, power; no list of programs). `&handover` hands control back
to the browser every 8 pictures, as the tool did until 24 Dec 2026: with the window hidden that could block for 10 to 30 s at a time while
the card sat idle, so by default the pictures of a view are now drawn in one go.

## By hand

    .venv\Scripts\python tools\gpu\info.py site
    .venv\Scripts\python tools\gpu\stills.py site out\mine 1920 1080 views.json "?test&q=max&rt=full&tex=2048"
    .venv\Scripts\python tools\gpu\flicker.py site out\fl jobs.json "?test&q=high&rt=full&tex=1024" 1280 800
    .venv\Scripts\python tools\gpu\show.py site out\show "?test&q=high&rt=full&tex=1024" 1280 800
    .venv\Scripts\python tools\gpu\film2.py site day,lamps,leda,you 1080 1920 2048
