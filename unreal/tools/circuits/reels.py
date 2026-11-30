"""Vrais circuits du championnat (tracés réels, noms inventés) -> js/reels.js
Source des tracés : reels.json (lon/lat, github.com/bacinger/f1-circuits, licence MIT, (c) Tomislav Bacinger) ;
chaque tracé commence sur la ligne de départ, dans le sens de la course (sauf `rev`).
Traitement (comme unreal/tools/principaute/reel.py) : spline à 1 m, courbure lissée puis bornée (rayon >= 15 m sur l'axe,
l'excès d'un virage est étalé sur ses voisins), boucle refermée, longueur officielle, relief d'après des repères
(fraction du tour, altitude en m, valeurs approchées), pont au croisement d'un tracé en huit.
Lancer : python3 reels.py  (puis node unreal/tools/export-data.mjs)"""
import json, math, sys, numpy as np

KMAX = 1 / 15.0
# id du jeu : (source, nom, type, thème, largeur, dégagement, stands, options, relief [(fraction, altitude)])
CFG = [
 ('lacaustral', 'au-1953', 'Circuit du Lac Austral', 'Parc · autour d’un lac', 'parc', 13, 5, 1.0, {}, [(0, 0), (.3, 2), (.6, 1), (1, 0)]),
 ('delta', 'cn-2004', 'Circuit du Delta', 'Plaine · escargot et longue ligne droite', 'plaine', 14, 11, 1.3, {}, [(0, 0), (.5, 3), (1, 0)]),
 ('grandhuit', 'jp-1962', 'Circuit du Grand Huit', 'Collines · tracé en huit, pont', 'campagne', 12, 7, 1.0, {},
  [(0, 0), (.08, -8), (.18, 4), (.27, 14), (.33, 20), (.40, 16), (.47, 9), (.58, 18), (.66, 30), (.75, 30), (.84, 18), (.93, 4), (1, 0)]),
 ('perles', 'bh-2002', 'Circuit des Perles', 'Désert · freinages appuyés', 'crepuscule', 15, 12, 1.3, {}, [(0, 0), (.25, 6), (.5, 12), (.75, 4), (1, 0)]),
 ('lagune', 'sa-2021', 'Circuit de la Lagune', 'Urbain · le plus rapide des tracés en ville', 'nuitport', 12, 3.5, 1.2, {'street': True}, [(0, 0), (.5, 2), (1, 0)]),
 ('stade', 'us-2022', 'Autodrome du Stade', 'Urbain · autour du stade', 'tropique', 13, 4, 1.0, {'street': True}, [(0, 0), (.4, 3), (.7, 1), (1, 0)]),
 ('ilefleuve', 'ca-1978', 'Circuit de l’Île du Fleuve', 'Île · chicanes et mur des champions', 'parc', 12, 4, 0.9, {}, [(0, 0), (.5, 2), (1, 0)]),
 ('levant', 'es-1991', 'Circuit du Levant', 'Collines sèches · circuit d’essais', 'vignes', 14, 10, 1.1, {},
  [(0, 0), (.07, -4), (.15, 5), (.25, 10), (.30, 3), (.45, 24), (.60, 10), (.66, 6), (.80, 16), (.90, 6), (1, 0)]),
 ('alpages', 'at-1969', 'Circuit des Alpages', 'Montagne · court et en montée', 'alpin', 14, 10, 1.0, {},
  [(0, 0), (.10, 18), (.25, 62), (.45, 40), (.65, 18), (.85, 5), (1, 0)]),
 ('aerodrome', 'gb-1948', 'Circuit de l’Aérodrome', 'Ancien aérodrome · très rapide', 'bocage', 15, 12, 1.4, {}, [(0, 0), (.3, 3), (.6, 4), (.85, 1), (1, 0)]),
 ('foretrouge', 'be-1925', 'Circuit de la Forêt Rouge', 'Forêt · le grand toboggan', 'sapins', 13, 9, 1.0, {},
  [(0, 0), (.015, 3), (.10, -35), (.125, -8), (.31, 68), (.40, 40), (.50, 20), (.57, 10), (.70, -30), (.83, -20), (.96, -3), (1, 0)]),
 ('vallon', 'hu-1986', 'Circuit du Vallon', 'Cuvette chaude · très sinueux', 'steppe', 13, 9, 1.0, {},
  [(0, 0), (.10, -10), (.16, -15), (.30, 5), (.50, 15), (.75, -5), (1, 0)]),
 ('dunes', 'nl-1948', 'Circuit des Dunes', 'Dunes · virages relevés', 'cote', 12, 6, 0.8, {},
  [(0, 0), (.10, 2), (.25, 8), (.40, 12), (.55, 6), (.70, 10), (.85, 3), (1, 0)]),
 ('parcroyal', 'it-1922', 'Autodrome du Parc Royal', 'Parc · temple de la vitesse', 'automne', 14, 10, 1.4, {}, [(0, 0), (.4, 4), (.7, 2), (1, 0)]),
 ('meseta', 'es-2026', 'Circuit de la Meseta', 'Urbain · virage relevé', 'ville', 13, 5, 1.0, {}, [(0, 0), (.3, 8), (.6, -4), (1, 0)]),
 ('vieilleville', 'az-2016', 'Circuit de la Vieille Ville', 'Urbain · remparts et très longue ligne droite', 'port', 11, 3, 1.2, {'street': True},
  [(0, 0), (.20, 2), (.30, 8), (.40, 25), (.50, 22), (.60, 10), (.75, 2), (1, 0)]),
 ('baienuit', 'sg-2008', 'Circuit de la Baie', 'Urbain · course de nuit', 'nuitport', 12, 3.5, 1.0, {'street': True, 'rev': True}, [(0, 0), (.5, 2), (1, 0)]),
 ('grandranch', 'us-2012', 'Circuit du Grand Ranch', 'Collines · montée vers le 1er virage', 'steppe', 15, 12, 1.3, {},
  [(0, 0), (.04, 30), (.08, 15), (.20, 5), (.30, 2), (.45, -5), (.60, -8), (.75, 0), (1, 0)]),
 ('hautsplateaux', 'mx-1962', 'Autodrome des Hauts Plateaux', 'Altitude · stade dans le dernier secteur', 'parc', 14, 9, 1.2, {}, [(0, 0), (.4, 3), (.7, 2), (1, 0)]),
 ('deuxlacs', 'br-1940', 'Circuit des Deux Lacs', 'Cuvette · descentes et montée des stands', 'parc', 13, 8, 1.0, {},
  [(0, 0), (.08, -15), (.20, -25), (.30, -35), (.50, -15), (.60, -20), (.65, -25), (.70, -30), (.78, -32), (1, 0)]),
 ('neons', 'us-2023', 'Circuit des Néons', 'Urbain · boulevard illuminé', 'nuitville', 14, 4, 1.2, {'street': True}, [(0, 0), (.5, 1), (1, 0)]),
 ('peninsule', 'qa-2004', 'Circuit de la Péninsule', 'Désert · courbes rapides', 'crepuscule', 14, 12, 1.2, {}, [(0, 0), (.5, 3), (1, 0)]),
 ('marina', 'ae-2009', 'Circuit de la Marina', 'Marina · course au crépuscule', 'crepuscule', 14, 7, 1.1, {}, [(0, 0), (.5, 3), (1, 0)]),
]
SRC = json.load(open('reels.json'))


def catmull(P, step=1.0):
    n = len(P); out = []
    for i in range(n):
        p0, p1, p2, p3 = P[(i - 1) % n], P[i], P[(i + 1) % n], P[(i + 2) % n]
        tj = lambda ti, a, b: ti + max(1e-6, np.linalg.norm(b - a)) ** 0.5
        t0 = 0; t1 = tj(t0, p0, p1); t2 = tj(t1, p1, p2); t3 = tj(t2, p2, p3)
        for t in np.linspace(t1, t2, max(2, int(np.linalg.norm(p2 - p1) / 0.25)), endpoint=False):
            A1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1; A2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            A3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            B1 = (t2 - t) / (t2 - t0) * A1 + (t - t0) / (t2 - t0) * A2; B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
            out.append((t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2)
    Q = np.vstack([out, out[:1]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
    s = np.arange(0, d[-1], step)
    return np.c_[np.interp(s, d, Q[:, 0]), np.interp(s, d, Q[:, 1])]


def circ(a, b):  # convolution circulaire par un noyau centré b (longueur impaire)
    r = len(b) // 2; k = np.zeros(len(a)); k[:r + 1] = b[r:]; k[-r:] = b[:r]
    return np.real(np.fft.ifft(np.fft.fft(a) * np.fft.fft(k)))


def build(cid, src, opts, elev):
    S = SRC['circuits'][src]; ll = np.array(S['lonlat'], float); lat0 = math.radians(ll[0, 1])
    mlat = 111132.95 - 559.85 * math.cos(2 * lat0); mlon = 111412.84 * math.cos(lat0) - 93.5 * math.cos(3 * lat0)
    P = np.c_[-(ll[:, 0] - ll[0, 0]) * mlon, (ll[:, 1] - ll[0, 1]) * mlat]     # x = -est, z = nord (comme la Principauté)
    if np.allclose(P[0], P[-1]): P = P[:-1]
    if opts.get('rev'): P = np.vstack([P[:1], P[1:][::-1]])
    Q = catmull(P); n = len(Q)
    d = np.roll(Q, -1, 0) - Q; h = np.arctan2(d[:, 0], d[:, 1])
    k = (np.roll(h, -1) - h + math.pi) % (2 * math.pi) - math.pi
    g = np.exp(-0.5 * (np.arange(-9, 10) / 3.0) ** 2); k = circ(k, g / g.sum())
    for _ in range(40000):
        ex = np.sign(k) * np.maximum(0, np.abs(k) - KMAX)
        if np.abs(ex).max() < 1e-6: break
        k -= ex; k += 0.5 * (np.roll(ex, 1) + np.roll(ex, -1))
    hh = h[0] + np.r_[0, np.cumsum(k)[:-1]]
    X = np.cumsum(np.r_[0, np.sin(hh[:-1] + k[:-1] / 2)]); Z = np.cumsum(np.r_[0, np.cos(hh[:-1] + k[:-1] / 2)])
    ex_ = X[-1] + math.sin(hh[-1]) - X[0]; ez_ = Z[-1] + math.cos(hh[-1]) - Z[0]
    f = np.arange(n) / n; X -= ex_ * f; Z -= ez_ * f
    sc = S['length'] / n; X *= sc; Z *= sc; L = S['length']
    # relief : repères linéaires puis lissés (±40 m)
    fr = np.arange(n) / n; A = np.interp(fr, [e[0] for e in elev], [e[1] for e in elev])
    w = np.ones(81) / 81; A = circ(circ(A, w), w)
    # croisement (tracé en huit) : la 2e portion passe dessus, au moins 9 m plus haut
    cross = []
    for i in range(0, n, 3):
        dd = np.hypot(X - X[i], Z - Z[i]); j = np.arange(n)
        m = (dd < 6) & (np.minimum(abs(j - i), n - abs(j - i)) > 200 / sc) & (j > i)
        if m.any(): cross.append((i, int(j[m][np.argmin(dd[m])])))
    if cross:
        i, j = cross[len(cross) // 2]; need = 9.5 - (A[j] - A[i])
        if need > 0:
            t = (np.minimum(abs(np.arange(n) - j), n - abs(np.arange(n) - j))) * sc
            A += need * np.exp(-0.5 * (t / 120.0) ** 2)
    # points de contrôle : pas selon le rayon (3 à 16 m)
    pts = []; s = 0.0
    while s < L - 2:
        i = int(s / sc) % n; rr = 1 / max(1e-4, np.abs(k[[(i + q) % n for q in range(-8, 9)]]).max())
        pts.append([round(float(X[i]), 1), round(float(Z[i]), 1), round(float(A[i]), 2)])
        s += max(3.0, min(16.0, rr * 0.25))
    return pts, {'rmin': round(1 / np.abs(k).max(), 1), 'close': round(math.hypot(ex_, ez_), 1), 'alt': (round(A.min(), 1), round(A.max(), 1)),
                 'cross': len(cross), 'n': len(pts)}


if __name__ == '__main__':
    lines = ['// Vrais circuits du championnat : tracés réels (github.com/bacinger/f1-circuits, licence MIT, © Tomislav Bacinger),',
             '// noms inventés, sans aucune marque. Généré par unreal/tools/circuits/reels.py (ne pas modifier à la main).',
             '// points [x, z, altitude] en mètres (x = −est, z = nord), ligne de départ au premier point ; theme = clé de THEMES (data.js).',
             'export const REELS = [']
    for cid, src, name, typ, theme, width, runoff, pit, opts, elev in CFG:
        pts, info = build(cid, src, opts, elev)
        print(cid, src, info, file=sys.stderr)
        head = {'id': cid, 'pit': pit, 'name': name, 'type': typ, 'width': width, 'runoff': runoff, 'theme': theme, 'real': True}
        if opts.get('street'): head['street'] = True
        h = json.dumps(head, ensure_ascii=False)[1:-1]
        lines.append('  { ' + h + ', start: ' + json.dumps(pts[0][:2]) + ',')
        lines.append('    points: ' + json.dumps(pts, separators=(',', ':')) + ' },')
    lines.append('];')
    open('../../../js/reels.js', 'w').write('\n'.join(lines) + '\n')
