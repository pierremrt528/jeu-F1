# Ciels photo du jeu Unreal : HDRI Poly Haven (CC0) → images 4096 × 1024 sRGB (de +90° à −6°), exposition normalisée,
# hautes lumières compressées ; affiche la position du soleil dans chaque photo (u, hauteur) reprise dans GPMSky.cpp.
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hdr import read_hdr
from PIL import Image
SRC = sys.argv[1] if len(sys.argv) > 1 else 'hdri/'   # dossier des .hdr 4K téléchargés sur Poly Haven (partly, sunflowers, clear, autumn, citrus, overcast)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'GrandPrixManager', 'Tools', 'Textures', '')
SKIES = [('partly', 'ciel-nuages', 0.30), ('sunflowers', 'ciel-cumulus', 0.30), ('clear', 'ciel-clair', 0.30),
         ('autumn', 'ciel-automne', 0.30), ('citrus', 'ciel-crepuscule', 0.26), ('overcast', 'ciel-couvert', 0.24)]
BOTTOM = -6.0
for src, out, target in SKIES:
    a = read_hdr(SRC + src + '.hdr')
    H, W, _ = a.shape
    rows = int(round(H * (90 - BOTTOM) / 180))
    a = a[:rows]
    L = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    y, x = np.unravel_index(np.argmax(L[:H // 2]), L[:H // 2].shape)
    el = 90 - 180 * (y + 0.5) / H
    u = (x + 0.5) / W
    m = np.median(L[:H // 2])
    v = a * (target / m)
    k = 0.55
    v = np.where(v < k, v, k + (1 - k) * (1 - np.exp(-(v - k) / (1 - k))))
    s = np.where(v <= 0.0031308, 12.92 * v, 1.055 * np.power(np.maximum(v, 0), 1 / 2.4) - 0.055)
    img = Image.fromarray((np.clip(s, 0, 1) * 255 + 0.5).astype(np.uint8)).resize((4096, 1024), Image.LANCZOS)
    img.save(OUT + out + '.jpg', quality=90, optimize=True)
    print('%-16s soleil u=%.4f el=%.1f  médiane=%.3f' % (out, u, el, m))
