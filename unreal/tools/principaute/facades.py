# Textures des façades du jeu Unreal (Tools/Textures) : deux atlas de 4 × 4 cases (une case = une travée de 3,2 m sur un
# étage de 3,4 m ; rangée du bas = rez-de-chaussée), dessinés sur la photo d'enduit « Painted Plaster Wall » (Poly Haven,
# CC0), plus les photos de façades vitrées (ambientCG, CC0) et de tuiles (Poly Haven, CC0) recadrées.
# Alpha des atlas : 255 = enduit teinté par la couleur de l'immeuble, 128 = pierre, bois, métal (non teinté, mat),
# ~100 = volets peints, < 24 = vitres (brillantes). Lu par M_GPM_Decor (Tools/gpm_assets.py).
#   python3 facades.py <dossier des photos téléchargées>
import os, sys
import numpy as np
from PIL import Image

SRC = sys.argv[1] if len(sys.argv) > 1 else 'photos/'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'GrandPrixManager', 'Tools', 'Textures')
C = 256
rng = np.random.default_rng(7)


def hexc(h):
    return np.array([(h >> 16) & 255, (h >> 8) & 255, h & 255], np.float32)


plaster = np.asarray(Image.open(os.path.join(SRC, 'painted_plaster_wall_diff_1k.jpg')).convert('RGB')).astype(np.float32)
plaster = plaster / plaster.mean((0, 1)) * 186.0          # gris neutre clair (teinté par le jeu)


class Atlas:
    def __init__(self):
        self.rgb = np.zeros((4 * C, 4 * C, 3), np.float32)
        self.a = np.zeros((4 * C, 4 * C), np.float32)

    def cell(self, c, r):
        """Case (colonne c, étage r : 0 = rez-de-chaussée en bas de l'image)."""
        return Cell(self, c * C, (3 - r) * C)

    def save(self, name):
        img = np.dstack([np.clip(self.rgb, 0, 255), np.clip(self.a, 0, 255)]).astype(np.uint8)
        Image.fromarray(img, 'RGBA').save(os.path.join(OUT, name), optimize=True)
        print(name)


class Cell:
    def __init__(self, at, x, y):
        self.at, self.x, self.y = at, x, y
        ox, oy = rng.integers(0, 1024 - C, 2)
        self.at.rgb[y:y + C, x:x + C] = plaster[oy:oy + C, ox:ox + C]
        self.at.a[y:y + C, x:x + C] = 255

    def sl(self, x0, y0, x1, y1):
        x0, x1 = int(max(0, min(x0, x1))), int(min(C, max(x0, x1)))
        y0, y1 = int(max(0, min(y0, y1))), int(min(C, max(y0, y1)))
        return slice(self.y + y0, self.y + y1), slice(self.x + x0, self.x + x1)

    def rect(self, x0, y0, x1, y1, col, a=128, noise=4.0):
        s = self.sl(x0, y0, x1, y1)
        h, w = self.at.rgb[s].shape[:2]
        if h <= 0 or w <= 0:
            return
        self.at.rgb[s] = hexc(col) + rng.normal(0, noise, (h, w, 1))
        self.at.a[s] = a

    def shade(self, x0, y0, x1, y1, k0, k1=None, vertical=True):
        """Assombrit (ombre portée, tableau de fenêtre) avec un dégradé k0 → k1."""
        s = self.sl(x0, y0, x1, y1)
        h, w = self.at.rgb[s].shape[:2]
        if h <= 0 or w <= 0:
            return
        k1 = k0 if k1 is None else k1
        t = np.linspace(0, 1, h if vertical else w)
        g = (k0 + (k1 - k0) * t)
        g = g[:, None, None] if vertical else g[None, :, None]
        self.at.rgb[s] *= g

    def glass(self, x0, y0, x1, y1, tint=0x2b3a48, curtain=None):
        s = self.sl(x0, y0, x1, y1)
        h, w = self.at.rgb[s].shape[:2]
        t = np.linspace(0, 1, h)[:, None, None]
        base = hexc(tint)
        sky = base * 1.9 + 20
        col = sky * (1 - t) ** 1.6 + base * (1 - (1 - t) ** 1.6)
        col = np.broadcast_to(col, (h, w, 3)).copy()
        # reflet en biais
        xx = np.arange(w)[None, :] + np.arange(h)[:, None] * 0.6
        col += (np.sin(xx / max(4, w) * 3.0 + rng.uniform(0, 6)) > 0.7)[:, :, None] * 14
        if curtain is not None:   # voilage clair derrière la vitre, sur les côtés
            cw = max(2, w // 4)
            col[:, :cw] = col[:, :cw] * 0.45 + hexc(curtain) * 0.55
            col[:, -cw:] = col[:, -cw:] * 0.45 + hexc(curtain) * 0.55
        self.at.rgb[s] = col + rng.normal(0, 2, (h, w, 1))
        self.at.a[s] = 10

    def frame(self, x0, y0, x1, y1, col=0xebe7de, t=3, mullions=(1, 2)):
        nx, ny = mullions
        self.rect(x0, y0, x1, y0 + t, col)
        self.rect(x0, y1 - t, x1, y1, col)
        self.rect(x0, y0, x0 + t, y1, col)
        self.rect(x1 - t, y0, x1, y1, col)
        for k in range(1, nx + 1):
            xm = x0 + (x1 - x0) * k / (nx + 1)
            self.rect(xm - t / 2, y0, xm + t / 2, y1, col)
        for k in range(1, ny + 1):
            ym = y0 + (y1 - y0) * k / (ny + 1)
            self.rect(x0, ym - 1, x1, ym + 1, col)

    def shutter(self, x0, y0, x1, y1, col):
        self.rect(x0, y0, x1, y1, col, a=100, noise=3)
        for yy in range(int(y0) + 3, int(y1) - 2, 6):   # lames des persiennes
            self.shade(x0 + 2, yy, x1 - 2, yy + 2, 0.72)
        self.shade(x0, y0, x0 + 2, y1, 0.6, vertical=False)
        self.shade(x1 - 2, y0, x1, y1, 0.6, vertical=False)

    def railing(self, x0, y0, x1, y1, col=0x26282b, step=9):
        self.rect(x0, y0, x1, y0 + 4, col)
        self.rect(x0, y1 - 3, x1, y1, col)
        for xx in np.arange(x0 + 3, x1 - 2, step):
            self.rect(xx, y0, xx + 2, y1, col)
        for xx in np.arange(x0 + 3 + step / 2, x1 - step / 2, step * 2):   # volutes simplifiées
            self.rect(xx - 3, (y0 + y1) / 2 - 3, xx + 5, (y0 + y1) / 2 + 2, col)


# ---------------------------------------------------------------- façades anciennes (Belle Époque)
def ancien():
    at = Atlas()
    STONE = 0xeee5d1
    SHUT = [0x4e6b4f, 0x5f7d5c, 0x6c7f86, 0x7a5b40, 0x4f7a78, 0x5a6e55]
    CURT = [0xf3efe6, 0xe9dfcf, 0xf6f1ea, None]
    for r in (1, 2, 3):
        for c in range(4):
            k = (r * 4 + c)
            ce = at.cell(c, r)
            balcony = (r == 1 and c != 2) or (r == 2 and c == 3) or (r == 3 and c == 1)
            wx0, wx1 = 86, 170
            wy0, wy1 = (46, 226) if balcony else (54, 198)
            # cordon de pierre en haut de l'étage (entre deux étages), ombre dessous
            ce.rect(0, 0, C, 7, STONE)
            ce.shade(0, 7, C, 14, 0.82, 1.0)
            # encadrement de pierre, linteau (fronton léger un étage sur deux), appui
            ce.rect(wx0 - 11, wy0 - 10, wx1 + 11, wy1 + (0 if balcony else 9), STONE)
            if r == 1:
                ce.rect(wx0 - 17, wy0 - 24, wx1 + 17, wy0 - 10, STONE)
                ce.shade(wx0 - 17, wy0 - 10, wx1 + 17, wy0 - 4, 0.7, 1.0)
            else:
                ce.rect(wx0 - 4, wy0 - 18, wx1 + 4, wy0 - 10, STONE)   # clé et corniche du linteau
                ce.rect(124, wy0 - 22, 132, wy0 - 8, 0xe2d8c2)
            # tableau (profondeur de l'ouverture) puis vitre et menuiseries
            ce.rect(wx0, wy0, wx1, wy1, 0x8d8579)
            closed = (k % 5 == 3)
            half = (k % 7 == 2)
            ce.glass(wx0 + 5, wy0 + 5, wx1 - 5, wy1, tint=[0x27333d, 0x2f3a44, 0x232c33][k % 3], curtain=CURT[k % 4])
            ce.frame(wx0 + 5, wy0 + 5, wx1 - 5, wy1, mullions=(1, 2 if balcony else 1))
            ce.shade(wx0 + 5, wy0 + 5, wx1 - 5, wy0 + 22, 0.55, 1.0)   # ombre du linteau sur la vitre
            sc = SHUT[k % len(SHUT)]
            if closed:
                ce.shutter(wx0 + 4, wy0 + 4, 128, wy1, sc)
                ce.shutter(128, wy0 + 4, wx1 - 4, wy1, sc)
            else:
                if half:
                    ce.shutter(wx0 + 4, wy0 + 4, 128, wy1, sc)
                else:
                    ce.shutter(wx0 - 52, wy0 + 2, wx0 - 11, wy1 - 2, sc)
                ce.shutter(wx1 + 11, wy0 + 2, wx1 + 52, wy1 - 2, sc)
            if balcony:
                # balcon de pierre en saillie (dalle et consoles) et garde-corps en fer forgé
                ce.rect(wx0 - 30, 226, wx1 + 30, 238, STONE)
                ce.shade(wx0 - 30, 238, wx1 + 30, 250, 0.55, 1.0)
                for xx in (wx0 - 24, wx1 + 16):
                    ce.rect(xx, 238, xx + 8, 252, 0xe2d8c2)
                ce.railing(wx0 - 28, 176, wx1 + 28, 226)
            else:
                ce.rect(wx0 - 14, wy1, wx1 + 14, wy1 + 8, STONE)        # appui de fenêtre
                ce.shade(wx0 - 14, wy1 + 8, wx1 + 14, wy1 + 16, 0.7, 1.0)
            if (k % 6 == 1) and not closed:   # jardinière fleurie
                ce.rect(wx0 + 2, wy1 - 16, wx1 - 2, wy1 - 2, 0x8a5a3c)
                for i in range(18):
                    x = rng.uniform(wx0 + 4, wx1 - 8); y = rng.uniform(wy1 - 26, wy1 - 14)
                    ce.rect(x, y, x + 6, y + 6, [0xc8344a, 0xe86b8a, 0x3f7d3a, 0x4f8f3f][i % 4], a=128, noise=10)
    # rez-de-chaussée : bossages, boutiques à store rayé, porte cochère en arc, vitrine
    for c in range(4):
        ce = at.cell(c, 0)
        for yy in range(30, C, 28):   # bossages (joints creux horizontaux)
            ce.shade(0, yy, C, yy + 3, 0.68)
        ce.rect(0, 0, C, 12, STONE)
        ce.shade(0, 12, C, 20, 0.75, 1.0)
        if c == 1:
            # porte cochère : arc de pierre, double porte en bois, imposte vitrée
            ce.rect(70, 40, 186, C, STONE)
            ce.rect(82, 52, 174, C, 0x4a2f20)
            ce.glass(86, 56, 170, 100, tint=0x222a30)
            ce.frame(86, 56, 170, 100, col=0x3a2518, t=3, mullions=(3, 0))
            for xx in (86, 129):
                ce.rect(xx, 108, xx + 41, C - 6, 0x5a3a26)
                ce.shade(xx + 4, 114, xx + 37, 170, 0.8)
                ce.shade(xx + 4, 178, xx + 37, C - 12, 0.8)
            ce.rect(124, 140, 132, 150, 0xc9a24a)   # heurtoir
        else:
            awn = [(0xb3262e, 0xf1ede4), None, (0x1f4f3a, 0xf1ede4), (0x1d3557, 0xece6d6)][c]
            ce.rect(18, 40, 238, C, 0x2a2a2a)
            ce.glass(26, 96, 230, C - 30, tint=[0x30383f, 0, 0x2c3530, 0x283038][c], curtain=0xd9cdb4 if c == 2 else None)
            ce.frame(26, 96, 230, C - 30, col=0x1f2326, t=4, mullions=(2, 0))
            ce.rect(18, C - 30, 238, C, 0x6b655c)                    # allège
            ce.rect(18, 40, 238, 70, [0x7a1c22, 0x2d2a26, 0x173d2c, 0x162a46][c])   # bandeau d'enseigne
            ce.rect(60, 50, 196, 60, 0xd9c89a)                       # lettres (simple bande, pas de marque)
            if awn:
                for i in range(11):                                  # store rayé en saillie (vu de face)
                    ce.rect(18 + i * 20, 70, 38 + i * 20, 112, awn[i % 2], noise=3)
                ce.shade(18, 70, 238, 112, 1.1, 0.8)
                for i in range(11):                                  # lambrequin festonné
                    ce.rect(20 + i * 20, 112, 36 + i * 20, 120, awn[i % 2], noise=3)
                ce.shade(26, 120, 230, 150, 0.45, 1.0)
    at.save('facade-ancien.png')


# ---------------------------------------------------------------- façades modernes (résidences à balcons filants)
def moderne():
    at = Atlas()
    SLAB = 0xf2f0ea
    for r in (1, 2, 3):
        for c in range(4):
            k = r * 4 + c
            ce = at.cell(c, r)
            # sous-face de la dalle du balcon du dessus (ombre), baie vitrée coulissante, dalle et garde-corps
            ce.rect(0, 0, C, 26, 0xd8d5ce)
            ce.shade(0, 0, C, 26, 0.55, 0.8)
            ce.glass(14, 26, 242, 218, tint=[0x2a3a46, 0x31414c, 0x263540, 0x2d3d3a][k % 4], curtain=[0xf1ece2, None, 0xe6dccb, 0xf4f1ea][k % 4])
            ce.frame(14, 26, 242, 218, col=0xb8bcc0, t=4, mullions=(2, 0))
            ce.shade(14, 26, 242, 70, 0.6, 1.0)
            if k % 3 == 1:                                     # store banne baissé
                col = [0xe9c46a, 0x5b8db8, 0xd8d2c4][k % 3]
                for i in range(12):
                    ce.rect(14 + i * 19, 26, 33 + i * 19, 96, col if i % 2 == 0 else 0xf3efe6, noise=3)
                ce.shade(14, 96, 242, 130, 0.5, 1.0)
            if k % 4 == 2:                                     # plantes sur le balcon
                for i in range(40):
                    x = rng.uniform(20, 236); y = rng.uniform(140, 206)
                    ce.rect(x, y, x + 9, y + 9, [0x2f5d2a, 0x3f7a35, 0x4f8a3e][i % 3], a=128, noise=12)
            ce.rect(0, 0, 14, C, 0xffffff, a=255)              # trumeaux (couleur de l'immeuble)
            ce.rect(242, 0, C, C, 0xffffff, a=255)
            ce.at.rgb[ce.sl(0, 0, 14, C)] = plaster[:C, :14] * 1.08
            ce.at.rgb[ce.sl(242, 0, C, C)] = plaster[:C, 300:314] * 1.08
            # garde-corps en verre feuilleté sur la dalle
            s = ce.sl(10, 158, 246, 222)
            ce.at.rgb[s] = ce.at.rgb[s] * 0.55 + hexc(0x9fb9bf) * 0.45
            ce.at.a[s] = 18
            ce.rect(10, 154, 246, 160, 0xc9ccd0)               # main courante
            ce.rect(0, 222, C, C, SLAB)                        # nez de dalle
            ce.shade(0, 222, C, 228, 1.08, 1.0)
    for c in range(4):
        ce = at.cell(c, 0)
        ce.rect(0, 0, C, 22, SLAB)
        ce.shade(0, 22, C, 40, 0.5, 1.0)
        if c in (0, 2):
            ce.glass(24, 40, 232, C, tint=0x26323a)
            ce.frame(24, 40, 232, C, col=0x9aa0a6, t=4, mullions=(3 if c == 0 else 1, 0))
        elif c == 1:
            ce.rect(30, 60, 226, C, 0x9a9890)                  # porte de garage
            for yy in range(66, C, 12):
                ce.shade(30, yy, 226, yy + 3, 0.7)
        else:
            ce.glass(40, 60, 216, C, tint=0x1f2a30, curtain=0xe8e0d0)
            ce.frame(40, 60, 216, C, col=0x2a2e33, t=5, mullions=(1, 0))
            ce.rect(40, 30, 216, 52, 0x2a2e33)
    at.save('facade-moderne.png')


def photos():
    def fit(src, dst, size=1024):
        im = Image.open(os.path.join(SRC, src)).convert('RGB').resize((size, size), Image.LANCZOS)
        im.save(os.path.join(OUT, dst), quality=90, optimize=True)
        print(dst)
    fit('Facade006_1K-JPG_Color.jpg', 'verre-clair.jpg')     # ambientCG Facade006
    fit('Facade001_1K-JPG_Color.jpg', 'verre-sombre.jpg')    # ambientCG Facade001
    fit('clay_roof_tiles_diff_1k.jpg', 'tuiles.jpg')         # Poly Haven Clay Roof Tiles


ancien()
moderne()
photos()
