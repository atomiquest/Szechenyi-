"""Water drops on skin: tileable normal map (r, g) with cover (b), 9 cm wide, 512 texels -> site/tex/people_drops.jpg"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import numpy as np, cv2
N, W = 512, .09; rng = np.random.default_rng(12); h = np.zeros((N, N), np.float32); m = np.zeros((N, N), np.float32); P = []; mm = W / N; yy, xx = np.mgrid[0:N, 0:N]
for i in range(1500):
    r = .00045 + .0020 * rng.random() ** 3.2; x, y = rng.random(2) * W; run = rng.random() < .10 and r > .0011; e = rng.uniform(1.15, 1.5)
    if any(np.hypot((x - a + W / 2) % W - W / 2, (y - b + W / 2) % W - W / 2) < (r + q) * 1.12 for a, b, q in P) or len(P) > 260: continue
    P.append((x, y, r)); dx = ((xx + .5) * mm - x + W / 2) % W - W / 2; dy = ((yy + .5) * mm - y + W / 2) % W - W / 2; wob = 1 + .10 * np.sin(3 * np.arctan2(dy, dx) + rng.uniform(0, 6)); d = np.hypot(dx, dy / np.where(dy > 0, 1.0, e)) / (r * wob); q = np.clip(1 - d * d, 0, 1); h = np.maximum(h, r * .62 * np.sqrt(q)); m = np.maximum(m, np.clip((1 - d) * r / mm + .5, 0, 1))
    if run:                                              # a trail above the drop
        L = rng.uniform(.012, .03); w = r * .55; t = np.clip(-dy / L, 0, 1); d = np.abs(dx + .0012 * np.sin(dy * 300 + x * 900)) / (w * (1 - .5 * t)); q = np.clip(1 - d * d, 0, 1) * (dy < 0) * (dy > -L); h = np.maximum(h, r * .22 * np.sqrt(q)); m = np.maximum(m, np.clip((1 - d) * w / mm + .5, 0, 1) * (dy < 0) * (dy > -L) * .8)
b = cv2.GaussianBlur(np.tile(h, (3, 3)), (0, 0), .9)[N:2 * N, N:2 * N]; gx = (np.roll(b, -1, 1) - np.roll(b, 1, 1)) / (2 * mm); gy = (np.roll(b, -1, 0) - np.roll(b, 1, 0)) / (2 * mm); n = np.stack([-gx, -gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
o = np.dstack([m * 255, (n[..., 1] * .5 + .5) * 255, (n[..., 0] * .5 + .5) * 255]); cv2.imwrite(ROOT+'/site/tex/people_drops.jpg', o.clip(0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 88, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]); print(len(P), 'drops, cover', round(float((m > .5).mean()), 3)); import os; print(os.path.getsize(ROOT+'/site/tex/people_drops.jpg') // 1000, 'kB')
