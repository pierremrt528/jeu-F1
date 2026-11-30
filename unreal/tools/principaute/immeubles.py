# Immeubles texturés du Circuit de Principauté (ajoutés à Content/Data/decor.json) : chaque face porte un type de texture
# T (0 couleur seule, 1 atlas ancien, 2 atlas moderne, 3 mur-rideau clair, 4 mur-rideau sombre, 5 tuiles) ; le jeu calcule
# les UV (travées × étages de 3,4 m, voir BuildDecorMeshes dans GPMDecor.cpp) et M_GPM_Decor applique les textures.
# Emprise 20 × 20 m centrée, pied à y = 0 (le jeu met à l'échelle : largeur, profondeur, hauteur des étages).
#   be-m-F : Belle Époque à toit mansardé d'ardoise, lucarnes et cheminées (F = 4, 6, 8 étages)
#   be-t-F : maison ou immeuble ancien à toit de tuiles en croupe (F = 2, 3, 5, 7)
#   res-F  : résidence moderne blanche à balcons filants, deux derniers étages en retrait (F = 6, 10, 16, 24)
#   bur-c-F, bur-s-F : tour de bureaux à mur-rideau clair ou sombre (F = 8, 14, 22)
import os, json, math

FL = 3.4
# palette des décors (PPAL de GPMDecor.cpp) : 0 teinte de l'instance, 1 blanc, 2 gris clair, 3 gris foncé, 5 vitre,
# 9 orange (tuiles), 12 vitre sombre, 14 pierre beige, 15 ardoise
K_TINT, K_WHITE, K_GREY, K_DARK, K_GLASS, K_TILE, K_DGLASS, K_STONE, K_SLATE = 0, 1, 2, 3, 5, 9, 12, 14, 15


class Mesh:
    def __init__(s):
        s.P = []; s.N = []; s.K = []; s.T = []; s.I = []

    def face(s, pts, K, inside, T=0):
        nx = ny = nz = 0.0
        for a in range(len(pts)):
            x1, y1, z1 = pts[a]; x2, y2, z2 = pts[(a + 1) % len(pts)]
            nx += (y1 - y2) * (z1 + z2); ny += (z1 - z2) * (x1 + x2); nz += (x1 - x2) * (y1 + y2)
        l = math.sqrt(nx * nx + ny * ny + nz * nz)
        if l < 1e-9:
            return
        nx /= l; ny /= l; nz /= l
        c = [sum(p[i] for p in pts) / len(pts) for i in range(3)]
        if (c[0] - inside[0]) * nx + (c[1] - inside[1]) * ny + (c[2] - inside[2]) * nz < 0:
            nx, ny, nz = -nx, -ny, -nz
        b = len(s.K)
        for p in pts:
            s.P += [round(p[0], 3), round(p[1], 3), round(p[2], 3)]
            s.N += [round(nx, 3), round(ny, 3), round(nz, 3)]
            s.K.append(K); s.T.append(T)
        for t in range(1, len(pts) - 1):
            s.I += [b, b + t, b + t + 1]

    def box(s, x0, x1, y0, y1, z0, z1, K, T=0, Ktop=None, Ttop=0, top=True, bottom=False, sides=(1, 1, 1, 1)):
        c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        if top:
            s.face([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], K if Ktop is None else Ktop, c, Ttop)
        if bottom:
            s.face([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], K, c)
        if sides[0]: s.face([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], K, c, T)
        if sides[1]: s.face([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], K, c, T)
        if sides[2]: s.face([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], K, c, T)
        if sides[3]: s.face([(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)], K, c, T)

    def out(s):
        return {'P': s.P, 'N': s.N, 'K': s.K, 'T': s.T, 'I': s.I, 'ad': -1}


def walls(m, F, T, h=10.0):
    H = F * FL
    m.box(-h, h, 0, H, -h, h, K_TINT, T, top=False)
    return H


def mansard(F):
    m = Mesh()
    H = walls(m, F, 1)
    # corniche de pierre en saillie, puis brisis d'ardoise (pente raide) et terrasson
    m.box(-10.55, 10.55, H, H + 0.55, -10.55, 10.55, K_STONE, bottom=True, top=False)
    y0, y1, a, b = H + 0.55, H + 3.9, 10.3, 7.6
    c = (0, (y0 + y1) / 2, 0)
    for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if sx:
            pts = [(sx * a, y0, -a), (sx * a, y0, a), (sx * b, y1, b), (sx * b, y1, -b)]
        else:
            pts = [(-a, y0, sz * a), (a, y0, sz * a), (b, y1, sz * b), (-b, y1, sz * b)]
        m.face(pts, K_SLATE, c)
    m.face([(-b, y1, -b), (b, y1, -b), (b, y1, b), (-b, y1, b)], K_GREY, (0, y1 - 1, 0))
    # lucarnes : 4 par côté, fenêtre vitrée encadrée de pierre, petit toit d'ardoise
    for side in range(4):
        for k in range(4):
            u = -6.3 + k * 4.2
            d0, d1 = 9.6, 8.4     # avant et arrière de la lucarne (distance au centre)
            ly0, ly1 = y0 + 0.5, y0 + 2.5
            def P(uu, yy, dd):
                return [(dd, yy, uu), (-dd, yy, -uu), (uu, yy, dd), (-uu, yy, -dd)][side]
            ins = P(u, (ly0 + ly1) / 2, 7.0)
            m.face([P(u - 0.8, ly0, d0), P(u + 0.8, ly0, d0), P(u + 0.8, ly1, d0), P(u - 0.8, ly1, d0)], K_STONE, ins)
            m.face([P(u - 0.5, ly0 + 0.25, d0 + 0.02), P(u + 0.5, ly0 + 0.25, d0 + 0.02), P(u + 0.5, ly1 - 0.35, d0 + 0.02), P(u - 0.5, ly1 - 0.35, d0 + 0.02)], K_DGLASS, ins)
            for e in (-0.8, 0.8):
                m.face([P(u + e, ly0, d0), P(u + e, ly0, d1), P(u + e, ly1, d1), P(u + e, ly1, d0)], K_STONE, P(u, (ly0 + ly1) / 2, (d0 + d1) / 2))
            m.face([P(u - 0.95, ly1, d0 + 0.15), P(u + 0.95, ly1, d0 + 0.15), P(u + 0.95, ly1 + 0.6, d1), P(u - 0.95, ly1 + 0.6, d1)], K_SLATE, P(u, ly1 - 1, d1))
    # cheminées
    for x, z in ((-4.5, 3.0), (4.8, -2.5)):
        m.box(x - 0.6, x + 0.6, y1 - 0.4, y1 + 1.6, z - 0.9, z + 0.9, K_TINT)
        m.box(x - 0.7, x + 0.7, y1 + 1.6, y1 + 1.8, z - 1.0, z + 1.0, K_STONE)
    return m


def hip(F):
    m = Mesh()
    H = walls(m, F, 1)
    m.box(-10.45, 10.45, H, H + 0.4, -10.45, 10.45, K_STONE, bottom=True, top=False)
    # toit en croupe de tuiles, débord de 0,9 m, faîtage le long de x, sous-face blanche
    e, y0, y1, r = 10.9, H + 0.4, H + 0.4 + 4.4, 4.0
    c = (0, y0 - 1, 0)
    m.face([(-e, y0, e), (e, y0, e), (r, y1, 0), (-r, y1, 0)], K_TILE, c, 5)
    m.face([(-e, y0, -e), (e, y0, -e), (r, y1, 0), (-r, y1, 0)], K_TILE, c, 5)
    m.face([(e, y0, -e), (e, y0, e), (r, y1, 0)], K_TILE, c, 5)
    m.face([(-e, y0, -e), (-e, y0, e), (-r, y1, 0)], K_TILE, c, 5)
    m.face([(-e, y0, -e), (e, y0, -e), (e, y0, e), (-e, y0, e)], K_WHITE, (0, y0 + 1, 0))
    m.box(2.5, 3.4, y1 - 1.6, y1 + 0.9, -1.8, -0.9, K_TINT)
    return m


def residence(F):
    m = Mesh()
    lo = F - 2
    H0 = lo * FL
    m.box(-10, 10, 0, H0, -10, 10, K_TINT, 2, Ktop=K_GREY)
    # balcons filants : dalles blanches en saillie sur les deux grandes façades, à chaque étage
    for f in range(1, lo + 1):
        y = f * FL
        for sz in (1, -1):
            z0, z1 = (10.0, 11.3) if sz > 0 else (-11.3, -10.0)
            m.box(-10.25, 10.25, y - 0.22, y + 0.04, z0, z1, K_WHITE, bottom=True, sides=(sz > 0, sz < 0, 1, 1))
        # bandeau des pignons
        for sx in (1, -1):
            x0, x1 = (10.0, 10.12) if sx > 0 else (-10.12, -10.0)
            m.box(x0, x1, y - 0.22, y + 0.04, -10.0, 10.0, K_WHITE, top=False, sides=(0, 0, sx < 0, sx > 0))
    # deux étages en retrait (terrasse), acrotères, édicules techniques
    m.box(-6.67, 6.67, H0, F * FL, -6.67, 6.67, K_TINT, 2, Ktop=K_GREY)
    for (x0, x1, z0, z1) in ((-10, 10, 9.8, 10), (-10, 10, -10, -9.8), (-10, -9.8, -10, 10), (9.8, 10, -10, 10)):
        m.box(x0, x1, H0, H0 + 1.1, z0, z1, K_WHITE)
    m.box(-2.5, 2.5, F * FL, F * FL + 2.2, -1.5, 2.0, K_GREY)
    m.box(-6.67, 6.67, F * FL, F * FL + 0.5, 6.5, 6.67, K_WHITE)
    return m


def bureau(F, T):
    m = Mesh()
    H = F * FL
    m.box(-10, 10, FL, H, -10, 10, K_TINT, T, Ktop=K_GREY)
    # rez-de-chaussée vitré en retrait sous une dalle, acrotère et locaux techniques
    m.box(-9.2, 9.2, 0, FL, -9.2, 9.2, K_DGLASS, top=False)
    m.box(-10.2, 10.2, FL - 0.35, FL, -10.2, 10.2, K_WHITE, bottom=True, top=False)
    for (x0, x1, z0, z1) in ((-10, 10, 9.7, 10), (-10, 10, -10, -9.7), (-10, -9.7, -10, 10), (9.7, 10, -10, 10)):
        m.box(x0, x1, H, H + 1.2, z0, z1, K_DARK)
    m.box(-4, 4, H, H + 3.0, -3, 3, K_GREY)
    return m


MODELS = {}
for F in (4, 6, 8):
    MODELS['be-m-%d' % F] = mansard(F)
for F in (2, 3, 5, 7):
    MODELS['be-t-%d' % F] = hip(F)
for F in (6, 10, 16, 24):
    MODELS['res-%d' % F] = residence(F)
for F in (8, 14, 22):
    MODELS['bur-c-%d' % F] = bureau(F, 3)
    MODELS['bur-s-%d' % F] = bureau(F, 4)

if __name__ == '__main__':
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'GrandPrixManager', 'Content', 'Data', 'decor.json')
    d = json.load(open(p))
    for k, m in MODELS.items():
        d[k] = m.out()
        print('%-10s %5d sommets %5d triangles' % (k, len(m.K), len(m.I) // 3))
    json.dump(d, open(p, 'w'), separators=(',', ':'))
