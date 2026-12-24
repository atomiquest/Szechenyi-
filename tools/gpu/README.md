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
folder's own profile (`.chrome`) or a Playwright test profile. Your own browser has neither and is never touched.

Options of a job besides its kind: `timeout` (seconds), `window` (`hidden`, `headless`, `shown`), `fresh` (a new browser profile: every
shader is compiled again), `overlay` (`{"js/fog.js": "candidates/x.js"}`: the page with some files exchanged, to try a candidate beside the
page as it is), and for a film `fps` and `crf`.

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
