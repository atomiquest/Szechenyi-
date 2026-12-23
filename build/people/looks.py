"""python3 looks.py -> cache/looks.json: where each figure looks, his height and extent above the water. place.py needs it;
run it again when a pose in cast.py changes."""
import sys, json, os
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import cast, figure
I = {}
for c in cast.CAST:
    g = figure.Figure(c); g.morph(); g.pose(); A = g.Y; T = A[A[:, 1] > -.05]
    I[c['name']] = dict(kind=g.kind, look=g.Hr.apply([0, 0, 1.]).round(3).tolist(), head=g.tohead([[0, g.V[:13380, 1].max() - .115, .05]])[0].round(3).tolist(), hi=round(float(A[:, 1].max()), 3),
                        x=[round(float(T[:, 0].min()), 2), round(float(T[:, 0].max()), 2)], z=[round(float(T[:, 2].min()), 2), round(float(T[:, 2].max()), 2)])
json.dump(I, open(D + '/cache/looks.json', 'w')); print(len(I), 'figures')
