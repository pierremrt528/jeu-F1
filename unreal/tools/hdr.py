import numpy as np, re, sys

def read_hdr(path):
    f = open(path, 'rb').read()
    i = 0
    hdr_end = f.index(b'\n\n') + 2
    head = f[:hdr_end].decode('latin1')
    j = f.index(b'\n', hdr_end)
    res = f[hdr_end:j].decode()
    m = re.match(r'-Y (\d+) \+X (\d+)', res)
    H, W = int(m.group(1)), int(m.group(2))
    data = np.frombuffer(f, dtype=np.uint8, offset=j + 1)
    out = np.empty((H, W, 4), np.uint8)
    p = 0
    for y in range(H):
        if not (data[p] == 2 and data[p + 1] == 2):
            raise ValueError('non-RLE scanline')
        p += 4
        for c in range(4):
            x = 0
            row = out[y, :, c]
            while x < W:
                n = int(data[p]); p += 1
                if n > 128:
                    n -= 128
                    row[x:x + n] = data[p]; p += 1
                else:
                    row[x:x + n] = data[p:p + n]; p += n
                x += n
    e = out[..., 3].astype(np.int32)
    scale = np.where(e > 0, np.ldexp(1.0, e - 136), 0.0).astype(np.float32)
    rgb = out[..., :3].astype(np.float32) * scale[..., None]
    return rgb

if __name__ == '__main__':
    from PIL import Image
    for name in sys.argv[1:]:
        a = read_hdr(name + '.hdr')
        H, W, _ = a.shape
        L = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
        y, x = np.unravel_index(np.argmax(L), L.shape)
        el = 90 - 180 * (y + 0.5) / H
        az = 360 * (x + 0.5) / W
        sky = L[:H // 2]
        print(name, W, H, 'soleil el %.1f az %.1f max %.0f' % (el, az, L.max()), 'médiane ciel %.3f' % np.median(sky))
        np.save(name + '.npy', a[:H // 2 + H // 16].astype(np.float16))
        v = a / (np.median(sky) * 2.2)
        v = v / (1 + v) * 1.4
        img = (np.clip(v, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)
        Image.fromarray(img[:H // 2]).resize((1024, 256)).save(name + '-apercu.jpg', quality=85)
