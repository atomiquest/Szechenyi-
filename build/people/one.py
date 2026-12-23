"""python3 one.py NAME...  Builds single figures into the cache (about 15 s each on a free core); pack.py then only assembles."""
import sys, cast, pack
for c in cast.CAST:
    if c['name'] in sys.argv[1:]: pack.build(c, True)
import resource; print('peak MB', resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024)
