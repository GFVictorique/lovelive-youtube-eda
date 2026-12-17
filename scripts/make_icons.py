#!/usr/bin/env python3
"""Generate PNG PWA icons (192/512) into the given output directory."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

out = Path(sys.argv[1] if len(sys.argv) > 1 else 'icons')
out.mkdir(parents=True, exist_ok=True)
for size in (192, 512):
    img = Image.new('RGB', (size, size), (233, 30, 99))
    d = ImageDraw.Draw(img)
    # simple gradient bands + bar-chart motif (no font dependency)
    for y in range(size):
        r = int(255 - 60 * y / size); g = int(122 - 90 * y / size); b = int(168 - 20 * y / size)
        d.line([(0, y), (size, y)], fill=(r, max(g, 20), b))
    bars = [0.42, 0.62, 0.82, 0.52]
    bw = size * 0.11; gap = size * 0.06; x = size * 0.18; base = size * 0.84
    for h in bars:
        d.rounded_rectangle([x, base - size * h * 0.55, x + bw, base], radius=int(size * 0.02), fill=(255, 255, 255))
        x += bw + gap
    # music-note dot + stem
    d.ellipse([size*0.34, size*0.20, size*0.52, size*0.38], fill=(255, 255, 255))
    d.rectangle([size*0.48, size*0.08, size*0.54, size*0.30], fill=(255, 255, 255))
    img.save(out / f'icon-{size}.png')
print(f'icons written to {out}')
