"""Terrain réel autour des 23 vrais circuits -> Content/Data/tracks/<id>_land.json (lu par GPMScenery.cpp, puis par reels.py
pour le relief du tracé). Réseau nécessaire (pip install rasterio scipy). Sources libres, en accès direct sur AWS :
  - relief : Copernicus GLO-30 (DSM 30 m, © DLR / Airbus, programme Copernicus de l'UE, accès libre) ;
  - occupation du sol : ESA WorldCover 2021 v200 (10 m, CC BY 4.0, © ESA WorldCover project / Copernicus Sentinel).
Grille fine (30 m, tracé + 1,1 km) : altitude du sol (arbres et immeubles retirés) et classe du sol ; grille lointaine
(250 m, ±10 km) : collines et montagnes de l'horizon, lacs et mer. Repère du jeu (m) : x = −est, z = nord.
Ordre : python3 land.py [ids…] puis python3 reels.py (le tracé prend ce relief), puis export-data (README)."""
import json, math, os, sys, numpy as np, rasterio
from rasterio.windows import from_bounds
from scipy import ndimage
import reels

os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR'); os.environ.setdefault('GDAL_HTTP_MERGE_CONSECUTIVE_RANGES', 'YES')
# classes WorldCover -> lettre : t arbres, s arbustes, g herbe, f cultures, b bâti, n sol nu, w eau, m marais
CLS = {10: 't', 20: 's', 30: 'g', 40: 'f', 50: 'b', 60: 'n', 70: 'g', 80: 'w', 90: 'm', 95: 't', 100: 'g'}
BIAS = {10: 9.0, 95: 6.0, 50: 5.0}   # hauteur des arbres / immeubles vue par le radar (m), retirée du DSM


def dem_url(a, o):
    n = f"Copernicus_DSM_COG_10_{'N' if a >= 0 else 'S'}{abs(a):02d}_00_{'E' if o >= 0 else 'W'}{abs(o):03d}_00_DEM"
    return f'/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif'


def wc_url(a, o):
    a -= a % 3; o -= o % 3
    n = f"ESA_WorldCover_10m_2021_v200_{'N' if a >= 0 else 'S'}{abs(a):02d}{'E' if o >= 0 else 'W'}{abs(o):03d}_Map"
    return f'/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/{n}.tif'


def sample(url, lon, lat, fill, bilinear, tile=1, alt=None):
    """Valeurs du raster aux points (lon, lat), tuile par tuile ; tuile absente (mer) -> fill."""
    out = np.full(lon.shape, float(fill)); ka = np.floor(lat / tile).astype(int) * tile; ko = np.floor(lon / tile).astype(int) * tile
    for a, o in set(zip(ka.ravel(), ko.ravel())):
        m = (ka == a) & (ko == o)
        try: src = rasterio.open(url(int(a), int(o)))
        except Exception:
            print('  tuile absente', url(int(a), int(o)).rsplit('/', 1)[-1], file=sys.stderr)
            if alt: out[m] = alt(lon[m], lat[m])
            continue
        with src:
            w = from_bounds(lon[m].min() - .002, lat[m].min() - .002, lon[m].max() + .002, lat[m].max() + .002, transform=src.transform)
            r = src.read(1, window=w, boundless=True, fill_value=fill).astype(float); tr = src.window_transform(w)
        c, rr = ~tr * (lon[m], lat[m])
        if bilinear:
            c = c - .5; rr = rr - .5
            c0 = np.clip(np.floor(c).astype(int), 0, r.shape[1] - 2); r0 = np.clip(np.floor(rr).astype(int), 0, r.shape[0] - 2)
            fc = np.clip(c - c0, 0, 1); fr = np.clip(rr - r0, 0, 1)
            out[m] = (r[r0, c0] * (1 - fc) + r[r0, c0 + 1] * fc) * (1 - fr) + (r[r0 + 1, c0] * (1 - fc) + r[r0 + 1, c0 + 1] * fc) * fr
        else:
            out[m] = r[np.clip(rr.astype(int), 0, r.shape[0] - 1), np.clip(c.astype(int), 0, r.shape[1] - 1)]
    return out


def terrarium(lon, lat, z=13):
    """Repli quand une tuile Copernicus manque (l'Azerbaïdjan n'est pas dans la version publique) : tuiles Terrarium
    (Mapzen / AWS Terrain Tiles, SRTM et autres sources libres), altitude = R·256 + G + B/256 − 32768, bilinéaire."""
    import io, urllib.request
    from PIL import Image
    n = 2 ** z; px = (lon + 180) / 360 * n * 256
    py = (1 - np.log(np.tan(np.radians(lat)) + 1 / np.cos(np.radians(lat))) / math.pi) / 2 * n * 256
    out = np.zeros(lon.shape); cache = {}
    def tile(tx, ty):
        if (tx, ty) not in cache:
            url = f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{tx}/{ty}.png'
            a = np.asarray(Image.open(io.BytesIO(urllib.request.urlopen(url, timeout=60).read())).convert('RGB'), float)
            cache[tx, ty] = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
        return cache[tx, ty]
    def at(x, y):
        x = np.floor(x).astype(int); y = np.floor(y).astype(int); v = np.zeros(x.shape)
        for k in np.ndindex(x.shape): v[k] = tile(x[k] // 256, y[k] // 256)[y[k] % 256, x[k] % 256]
        return v
    x = px - .5; y = py - .5; fx = x - np.floor(x); fy = y - np.floor(y)
    return (at(x, y) * (1 - fx) + at(x + 1, y) * fx) * (1 - fy) + (at(x, y + 1) * (1 - fx) + at(x + 1, y + 1) * fx) * fy


def to_lonlat(geo, x, z):
    q = ((np.stack([x, z], -1) - geo['mt']) @ geo['R']) / geo['s'] + geo['mq']   # inverse de la similitude de reels.build
    return geo['lon0'] - q[..., 0] / geo['mlon'], geo['lat0'] + q[..., 1] / geo['mlat']


def classes(geo, X, Z, cell, k):
    """Classe dominante de chaque cellule (k × k sous-points)."""
    off = (np.arange(k) + .5) / k - .5; dx, dz = [a.ravel()[:, None, None] for a in np.meshgrid(off, off)]
    S = sample(wc_url, *to_lonlat(geo, X + dx * cell, Z + dz * cell), 80, False, 3).astype(int); vals = np.array(sorted(CLS))
    cnt = np.stack([(S == v).sum(0) for v in vals]); return vals[cnt.argmax(0)]


def water_levels(H, C, min_cells):
    """Plans d'eau : un niveau par étendue d'eau (les petites mares deviennent de l'herbe)."""
    lab, n = ndimage.label(C == 80, structure=np.ones((3, 3)))
    for k in range(1, n + 1):
        m = lab == k
        if m.sum() < min_cells: C[m] = 30; continue
        H[m] = np.percentile(H[m], 30)
    return H, C


def grid(geo, x0, z0, nx, nz, cell, k, opening, sigma):
    X, Z = np.meshgrid(x0 + np.arange(nx) * cell, z0 + np.arange(nz) * cell)
    D = sample(dem_url, *to_lonlat(geo, X, Z), 0, True, alt=lambda lo, la: terrarium(lo, la, 13 if cell < 100 else 11))
    C = classes(geo, X, Z, cell, k)
    H = D - np.vectorize(lambda c: BIAS.get(c, 0.0))(C)
    H = ndimage.gaussian_filter(ndimage.grey_opening(H, size=(opening, opening)), sigma)
    return water_levels(H, C, 3 if cell < 100 else 2)


def enc(H, C, ref, **head):
    return {**head, 'h': [int(round(v)) for v in ((H - ref) * 10).ravel()], 'c': ''.join(CLS[int(c)] for c in C.ravel())}


def run(cid, src, opts, elev):
    _, _, geo = reels.build(cid, src, opts, elev); X, Z = geo['X'], geo['Z']
    cell = 30.0; m = 1100.0
    x0 = math.floor((X.min() - m) / cell) * cell; z0 = math.floor((Z.min() - m) / cell) * cell
    nx = int((X.max() + m - x0) / cell) + 2; nz = int((Z.max() + m - z0) / cell) + 2
    street = opts.get('street')
    H, C = grid(geo, x0, z0, nx, nz, cell, 3, 7 if street else 3, 1.0)
    fine = {'x0': x0, 'z0': z0, 'cell': cell, 'nx': nx, 'nz': nz}
    ref = float(reels.profile(X, Z, {**fine, 'h': (H * 10).round().ravel().tolist()}, street)[0])
    fc = 250.0; R = 10000.0; cx = (X.min() + X.max()) / 2; cz = (Z.min() + Z.max()) / 2
    fx0 = math.floor((cx - R) / fc) * fc; fz0 = math.floor((cz - R) / fc) * fc; fn = int(2 * R / fc) + 2
    FH, FC = grid(geo, fx0, fz0, fn, fn, fc, 5, 3, 0.8)
    out = {'src': 'Relief : Copernicus GLO-30 (programme Copernicus de l\'UE). Sol : ESA WorldCover 2021 (CC BY 4.0).',
           'fine': enc(H, C, ref, **fine), 'far': enc(FH, FC, ref, x0=fx0, z0=fz0, cell=fc, nx=fn, nz=fn)}
    json.dump(out, open(os.path.join(reels.LAND, cid + '_land.json'), 'w'), separators=(',', ':'))
    share = {CLS[v]: round(float((C == v).mean()) * 100) for v in np.unique(C)}
    print(cid, f'{nx}x{nz}', 'sol', share, 'relief', round(float(H.min() - ref)), round(float(H.max() - ref)),
          'horizon', round(float(FH.min() - ref)), round(float(FH.max() - ref)), file=sys.stderr, flush=True)


if __name__ == '__main__':
    want = set(sys.argv[1:])
    for row in reels.CFG:
        if not want or row[0] in want: run(row[0], row[1], row[8], row[9])
