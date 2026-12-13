"""Uygulama simgesi: lacivert zemin üzerinde açılmış kutu bıçak izi (kesim beyaz, pilyaj camgöbeği) ve kalem ucu."""
from PIL import Image, ImageDraw
S = 1024
m = 100
zemin = Image.new("RGBA", (S, S), (0, 0, 0, 0))
g = Image.new("RGBA", (S, S))
gd = ImageDraw.Draw(g)
for i in range(S):
    t = max(0, min(1, (i - m) / 824))
    gd.line([(0, i), (S, i)], fill=(int(10 - 5 * t), int(76 + 50 * t), int(126 + 70 * t), 255))
maske = Image.new("L", (S, S), 0)
ImageDraw.Draw(maske).rounded_rectangle([m, m, m + 823, m + 823], radius=185, fill=255)
zemin.paste(g, mask=maske)
ust = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(ust)
u = 122
W = [1.0, 0.62, 1.0, 0.62]          # ön, yan, arka, yan
H = 1.45
x0 = 470 - (sum(W) + 0.22) * u / 2 + 0.22 * u
y0 = 470 - H * u / 2
xs = [x0]
for w in W:
    xs.append(xs[-1] + w * u)
ya, yb = y0, y0 + H * u
# panel dolgusu (yarı saydam beyaz)
d.rectangle([xs[0], ya, xs[-1], yb], fill=(255, 255, 255, 38))
# kapak (ön panel üstü) ve dip (arka panel altı)
kh, th = 0.62 * u, 0.22 * u
d.rectangle([xs[0], ya - kh, xs[1], ya], fill=(255, 255, 255, 38))
d.rectangle([xs[2], yb, xs[3], yb + kh], fill=(255, 255, 255, 38))
B = (255, 255, 255, 255)
C = (5, 184, 245, 255)
w = 13
def cizgi(p, renk=B):
    d.line(p, fill=renk, width=w, joint="curve")
def kesik(p1, p2, n=5):
    for i in range(n):
        a, b = i / n, (i + 0.55) / n
        d.line([(p1[0] + (p2[0] - p1[0]) * a, p1[1] + (p2[1] - p1[1]) * a), (p1[0] + (p2[0] - p1[0]) * b, p1[1] + (p2[1] - p1[1]) * b)], fill=C, width=11)
# dış kesim hattı
dis = [
    (xs[0], ya), (xs[0], ya - kh), (xs[0] + 0.12 * u, ya - kh - th), (xs[1] - 0.12 * u, ya - kh - th), (xs[1], ya - kh), (xs[1], ya),
    (xs[4], ya), (xs[4], yb), (xs[3], yb), (xs[3], yb + kh), (xs[3] - 0.12 * u, yb + kh + th), (xs[2] + 0.12 * u, yb + kh + th),
    (xs[2], yb + kh), (xs[2], yb), (xs[0], yb), (xs[0] - 0.22 * u, yb - 0.15 * u), (xs[0] - 0.22 * u, ya + 0.15 * u), (xs[0], ya),
]
cizgi(dis)
# pilyajlar
for x in xs[1:-1]:
    kesik((x, ya), (x, yb), 6)
kesik((xs[0], ya), (xs[0], yb), 6)
kesik((xs[0], ya), (xs[1], ya), 4)
kesik((xs[0], ya - kh), (xs[1], ya - kh), 4)
kesik((xs[2], yb), (xs[3], yb), 4)
kesik((xs[2], yb + kh), (xs[3], yb + kh), 4)
img = Image.alpha_composite(zemin, ust)
# kalem ucu
d = ImageDraw.Draw(img)
cx, cy = 790, 720
uc = [(cx, cy - 150), (cx + 78, cy - 10), (cx + 30, cy + 120), (cx - 30, cy + 120), (cx - 78, cy - 10)]
d.polygon([(x + 6, y + 8) for x, y in uc], fill=(0, 30, 60, 90))
d.polygon(uc, fill=(255, 255, 255, 255))
d.line([(cx, cy - 150), (cx, cy + 10)], fill=(10, 76, 126, 255), width=10)
d.ellipse([cx - 17, cy + 2, cx + 17, cy + 36], fill=(10, 76, 126, 255))
d.rounded_rectangle([cx - 38, cy + 120, cx + 38, cy + 175], radius=8, fill=C)
img.save("ikon_1024.png")
