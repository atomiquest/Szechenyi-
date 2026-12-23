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

## By hand

    .venv\Scripts\python tools\gpu\info.py site
    .venv\Scripts\python tools\gpu\stills.py site out\mine 1920 1080 views.json "?test&q=max&rt=full&tex=2048"
    .venv\Scripts\python tools\gpu\flicker.py site out\fl jobs.json "?test&q=high&rt=full&tex=1024" 1280 800
    .venv\Scripts\python tools\gpu\show.py site out\show "?test&q=high&rt=full&tex=1024" 1280 800
    .venv\Scripts\python tools\gpu\film2.py site day,lamps,leda,you 1080 1920 2048
