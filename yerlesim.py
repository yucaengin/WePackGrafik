"""Bıçak izinden paneller ve yer kontrolleri.

- Paneller: kesim + pilyaj çizgileriyle ayrılan kapalı alanlar (raster, taşkın dolgu). Her panelin mm kutusu ve maskesi.
- Yapıştırma kanadı: Claude'un panel haritasından (tür "yapistirma"), yoksa geometriden tahmin (tek birimlik bıçakta).
- Yer kontrolleri: yazı kesim/pilyaja güvenli alandan yakın mı, yapıştırma kanadında yazı var mı, barkod katlamaya yakın mı.
"""
import math
import re

from PIL import Image, ImageDraw

import bicak

S_PANEL = 2.0     # px/mm panel etiketleme
S_CIZGI = 4.0     # px/mm çizgi yakınlık kontrolü
_ONBELLEK = {}


def _anahtar(geo):
    return (round(geo["genislik"], 2), round(geo["yukseklik"], 2), tuple(y["d"][:200] + str(len(y["d"])) for y in geo["yollar"]))


def _cizgiler(geo, roller=("kesim", "pilyaj")):
    return [c for yo in geo["yollar"] if yo["rol"] in roller for c in bicak._noktalar(yo["d"], 12) if len(c) > 1]


def cizgi_maskesi(geo):
    """Kesim + pilyaj çizgileri (255) — (maske, B kenar mm, s px/mm)."""
    k = ("cizgi",) + _anahtar(geo)
    if k in _ONBELLEK:
        return _ONBELLEK[k]
    s, B = S_CIZGI, 2.0
    W, H = int((geo["genislik"] + 2 * B) * s) + 2, int((geo["yukseklik"] + 2 * B) * s) + 2
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for c in _cizgiler(geo):
        d.line([((x + B) * s, (y + B) * s) for x, y in c], fill=255, width=2)
    _ONBELLEK[k] = (m, B, s)
    return _ONBELLEK[k]


def cizgiye_yakin(geo, kutu, mesafe):
    """kutu [x0, y0, x1, y1] mm; kutunun mesafe mm çevresinde kesim/pilyaj çizgisi var mı."""
    m, B, s = cizgi_maskesi(geo)
    x0, y0, x1, y1 = kutu
    a = (int((x0 - mesafe + B) * s), int((y0 - mesafe + B) * s), int(math.ceil((x1 + mesafe + B) * s)), int(math.ceil((y1 + mesafe + B) * s)))
    a = (max(0, a[0]), max(0, a[1]), min(m.width, a[2]), min(m.height, a[3]))
    if a[2] <= a[0] or a[3] <= a[1]:
        return False
    return m.crop(a).getbbox() is not None


def en_yakin_cizgi(geo, kutu, en_fazla=25.0):
    """Kutuya en yakın çizginin uzaklığı (mm, 0,25 mm adım; en_fazla'dan uzaksa None)."""
    lo, hi = 0.0, en_fazla
    if not cizgiye_yakin(geo, kutu, hi):
        return None
    if cizgiye_yakin(geo, kutu, 0):
        return 0.0
    while hi - lo > 0.25:
        orta = (lo + hi) / 2
        if cizgiye_yakin(geo, kutu, orta):
            hi = orta
        else:
            lo = orta
    return round(hi, 1)


def paneller(geo):
    """Bıçağın kapalı alanları. Döner: liste {no, kutu [x0,y0,x1,y1] mm, alan mm², maske (L, kutu kırpması), s, B}."""
    k = ("panel",) + _anahtar(geo)
    if k in _ONBELLEK:
        return _ONBELLEK[k]
    s, B = S_PANEL, 3.0
    G, Y = geo["genislik"], geo["yukseklik"]
    W, H = int((G + 2 * B) * s) + 2, int((Y + 2 * B) * s) + 2
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for c in _cizgiler(geo):
        d.line([((x + B) * s, (y + B) * s) for x, y in c], fill=255, width=2)
    ImageDraw.floodfill(m, (0, 0), 254)          # dış: 254, çizgi: 255, iç (henüz etiketsiz): 0
    sonuc, no = [], 0
    adim = max(2, int(1.5 * s))
    px = m.load()
    for yy in range(0, H, adim):
        for xx in range(0, W, adim):
            if px[xx, yy] != 0:
                continue
            ImageDraw.floodfill(m, (xx, yy), 1)
            tek = m.point(lambda v: 255 if v == 1 else 0)
            kutu = tek.getbbox()
            alan_px = tek.histogram()[255]
            m.paste(253, mask=tek)                     # işlendi
            if not kutu or alan_px < (3 * s) ** 2:     # 3×3 mm'den küçük kırıntı
                continue
            no += 1
            # çizgi kalınlığı kadar (1 px) geri ekle
            x0, y0, x1, y1 = kutu
            sonuc.append({"no": no, "kutu": [round((x0 - 1) / s - B, 2), round((y0 - 1) / s - B, 2), round((x1 + 1) / s - B, 2), round((y1 + 1) / s - B, 2)],
                          "alan": round(alan_px / (s * s), 1), "maske": tek.crop(kutu), "ox": x0, "oy": y0, "s": s, "B": B})
    _ONBELLEK[k] = sonuc
    return sonuc


def panel_bul(pler, x, y):
    """mm noktasını içeren panel (yoksa None)."""
    for p in pler:
        x0, y0, x1, y1 = p["kutu"]
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        u, v = int((x + p["B"]) * p["s"]) - p["ox"], int((y + p["B"]) * p["s"]) - p["oy"]
        mk = p["maske"]
        for du, dv in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)):
            uu, vv = u + du, v + dv
            if 0 <= uu < mk.width and 0 <= vv < mk.height and mk.getpixel((uu, vv)):
                return p
    return None


def kutu_panelde(p, kutu, oran=0.5):
    """kutunun en az `oran`ı panelin içinde mi (örnekleme)."""
    x0, y0, x1, y1 = kutu
    n, ic = 0, 0
    for i in range(7):
        for j in range(7):
            x, y = x0 + (x1 - x0) * (i + 0.5) / 7, y0 + (y1 - y0) * (j + 0.5) / 7
            n += 1
            if panel_bul([p], x, y):
                ic += 1
    return n and ic / n >= oran


# ---------------------------------------------------------------- SVG dönüşümleri (montaj tekrarı, döndürme)

def _matris(t):
    """SVG transform metni → (a, b, c, d, e, f)."""
    M = (1, 0, 0, 1, 0, 0)

    def carp(A, Bm):
        a1, b1, c1, d1, e1, f1 = A
        a2, b2, c2, d2, e2, f2 = Bm
        return (a1 * a2 + c1 * b2, b1 * a2 + d1 * b2, a1 * c2 + c1 * d2, b1 * c2 + d1 * d2, a1 * e2 + c1 * f2 + e1, b1 * e2 + d1 * f2 + f1)

    for ad, arg in re.findall(r"(\w+)\s*\(([^)]*)\)", t or ""):
        v = [float(x) for x in re.findall(r"-?\d*\.?\d+(?:e-?\d+)?", arg)]
        if ad == "translate":
            T = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif ad == "scale":
            T = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif ad == "rotate":
            r = math.radians(v[0])
            R = (math.cos(r), math.sin(r), -math.sin(r), math.cos(r), 0, 0)
            if len(v) >= 3:
                T = carp(carp((1, 0, 0, 1, v[1], v[2]), R), (1, 0, 0, 1, -v[1], -v[2]))
            else:
                T = R
        elif ad == "matrix" and len(v) == 6:
            T = tuple(v)
        else:
            continue
        M = carp(M, T)
    return M


def donustur_kutu(kutu, transform):
    """[x0,y0,x1,y1] → dönüşümden sonra eksene hizalı kutu."""
    if not transform:
        return list(kutu)
    a, b, c, d, e, f = _matris(transform)
    x0, y0, x1, y1 = kutu
    pts = [(a * x + c * y + e, b * x + d * y + f) for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
    return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]


def birim_kutulari(kutu, tekrar):
    """İlk birimdeki kutu + montaj tekrarlarındaki karşılıkları."""
    return [list(kutu)] + [donustur_kutu(kutu, t) for t in (tekrar or [])]


# ---------------------------------------------------------------- yapıştırma kanadı

def yapistirma_kanatlari(geo, claude_paneller=None, tekrar=None):
    """Yapıştırma kanadı panelleri. Döner: (panel listesi, kaynak 'claude' | 'tahmin' | None)."""
    pler = paneller(geo)
    if not pler:
        return [], None
    if claude_paneller:
        bulunan = []
        for cp in claude_paneller:
            if cp.get("tur") != "yapistirma":
                continue
            kutu = [cp["x"], cp["y"], cp["x"] + cp["w"], cp["y"] + cp["h"]]
            for k in birim_kutulari(kutu, tekrar):
                p = panel_bul(pler, (k[0] + k[2]) / 2, (k[1] + k[3]) / 2)
                if p and p not in bulunan:
                    bulunan.append(p)
        if bulunan:
            return bulunan, "claude"
        if any(cp.get("tur") == "yapistirma" for cp in claude_paneller):
            return [], None
        if tekrar:
            return [], None
    if tekrar:
        return [], None
    # geometriden: büyük panellerin dizildiği eksenin ucunda, o eksene dik uzanan tek dar panel
    buyuk = [p for p in pler if p["alan"] >= 0.3 * max(q["alan"] for q in pler)]
    if len(buyuk) < 2:
        return [], None
    cx = [(p["kutu"][0] + p["kutu"][2]) / 2 for p in buyuk]
    cy = [(p["kutu"][1] + p["kutu"][3]) / 2 for p in buyuk]
    yatay = (max(cx) - min(cx)) >= (max(cy) - min(cy))
    en_uzun = max(max(p["kutu"][2] - p["kutu"][0], p["kutu"][3] - p["kutu"][1]) for p in buyuk)
    sx0, sy0 = min(p["kutu"][0] for p in pler), min(p["kutu"][1] for p in pler)
    sx1, sy1 = max(p["kutu"][2] for p in pler), max(p["kutu"][3] for p in pler)
    adaylar = []
    for p in pler:
        x0, y0, x1, y1 = p["kutu"]
        w, h = x1 - x0, y1 - y0
        kisa, uzun = (w, h) if yatay else (h, w)       # kanat diziliş eksenine dik uzanır
        uc = (x0 <= sx0 + 1.5 or x1 >= sx1 - 1.5) if yatay else (y0 <= sy0 + 1.5 or y1 >= sy1 - 1.5)
        if 6 <= kisa <= 50 and uzun >= 2.5 * kisa and uzun >= 0.5 * en_uzun and uc:
            adaylar.append(p)
    if len(adaylar) == 1:
        return adaylar, "tahmin"
    return [], None


# ---------------------------------------------------------------- kontroller

def guvenli_alan_mm(is_):
    return 5.0 if is_.get("baski_turu") == "flekso" else 3.0


def yer_kontrolleri(is_, geo, yazilar, barkodlar, claude_paneller=None, tekrar=None, islemler=None):
    """yazilar: [{metin, kutu [x0,y0,x1,y1] mm}] (Illustrator'da eğriye çevrilmiş gerçek sınırlar);
    barkodlar: [[x0,y0,x1,y1]] mm. Döner: uyarı listesi (her biri YER_ONEK ile başlar)."""
    u = []
    D = guvenli_alan_mm(is_)
    G, Y = geo["genislik"], geo["yukseklik"]
    yakin = []
    for t in yazilar:
        k = t["kutu"]
        if k[2] < -1 or k[3] < -1 or k[0] > G + 1 or k[1] > Y + 1:
            continue                        # bıçak dışı (fire) — taşma/künye kontrolleri ayrı
        if any(b[0] - 0.5 <= k[0] and k[2] <= b[2] + 0.5 and b[1] - 0.5 <= k[1] and k[3] <= b[3] + 0.5 for b in barkodlar):
            continue                        # barkodun okunur rakamları
        if cizgiye_yakin(geo, k, D - 0.3):
            yakin.append((t["metin"], en_yakin_cizgi(geo, k, D)))
    if yakin:
        orn = ", ".join(f'"{m[:24]}" ({d:g} mm)' if d is not None else f'"{m[:24]}"' for m, d in yakin[:4])
        u.append(f"Güvenli alan: {len(yakin)} yazı kesim/pilyaj çizgisine {D:g} mm'den yakın ya da üstünde: {orn}"
                 + (" …" if len(yakin) > 4 else "") + ". Kesimde kayabilir, katlamada kırılır.")
    kanatlar, kaynak = yapistirma_kanatlari(geo, claude_paneller, tekrar)
    if kanatlar:
        kanatta = [t["metin"] for t in yazilar if any(kutu_panelde(p, t["kutu"], 0.3) for p in kanatlar)]
        if kanatta:
            u.append(f"Yapıştırma kanadında {len(kanatta)} yazı var: " + ", ".join(f'"{m[:20]}"' for m in kanatta[:3])
                     + ". Kanat kutunun içinde kalır, tutkal mürekkep üstünde iyi tutmaz.")
    bd = 19.0 if is_.get("baski_turu") == "flekso" else 8.0
    for b in barkodlar:
        if b[2] < 0 or b[0] > G or b[3] < 0 or b[1] > Y:
            continue
        mes = en_yakin_cizgi(geo, b, bd)
        if mes is not None and mes < bd - 0.3:
            u.append(f"Barkod katlama/kesim çizgisine {mes:g} mm uzakta; en az {bd:g} mm olmalı (GS1"
                     + (", koli dik kenarı" if bd > 10 else "") + ").")
        if kanatlar and any(kutu_panelde(p, b, 0.2) for p in kanatlar):
            u.append("Barkod yapıştırma kanadına denk geliyor; kutu kapanınca görünmez.")
    # ek işlem (varak / gofre / lokal lak): pilyaj ve kesimden en az 3 mm içeride, barkodun üstünde değil
    AD = {"varak": "Varak", "gofre": "Gofre", "lokallak": "Lokal lak"}
    yakin_i, barkodda = [], []
    for it in islemler or []:
        k = it["kutu"]
        if k[2] < -1 or k[3] < -1 or k[0] > G + 1 or k[1] > Y + 1:
            continue
        ad = AD.get(re.match(r"[a-z]+", it["ad"]).group(0), it["ad"])
        if cizgiye_yakin(geo, k, 3.0 - 0.3):
            yakin_i.append((ad, en_yakin_cizgi(geo, k, 3.0)))
        if any(k[0] < b[2] and b[0] < k[2] and k[1] < b[3] and b[1] < k[3] for b in barkodlar):
            barkodda.append(ad)
    if yakin_i:
        u.append("Ek işlem kesim/pilyaj çizgisine 3 mm'den yakın: " + ", ".join(sorted({a for a, _ in yakin_i}))
                 + ". Katlamada varak çatlar, kalıp kayabilir; öğeyi çizgiden uzaklaştırın.")
    if barkodda:
        u.append("Ek işlem barkodun üstüne geliyor (" + ", ".join(sorted(set(barkodda))) + "); barkod okunmaz.")
    return u, kanatlar, kaynak


YER_ONEKLERI = ("Güvenli alan:", "Yapıştırma kanadında", "Barkod katlama", "Barkod yapıştırma", "Ek işlem kesim", "Ek işlem barkod")


# ---------------------------------------------------------------- montaj: tek açınım (onay formu için)
def _kontur(img):
    """İkili maskenin (L, 0/255, kenarları boş) dış sınırı — Moore komşu izleme. Döner: [(x, y)] piksel."""
    w, h = img.size
    p = img.load()
    bas = None
    for y in range(h):
        for x in range(w):
            if p[x, y]:
                bas = (x, y)
                break
        if bas:
            break
    if not bas:
        return []
    Y = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
    nokta, cur, b = [bas], bas, 4
    ikinci, sinir = None, 4 * (w + h) * 8
    for _ in range(sinir):
        bul = None
        for k in range(1, 9):
            d = (b + k) % 8
            n = (cur[0] + Y[d][0], cur[1] + Y[d][1])
            if 0 <= n[0] < w and 0 <= n[1] < h and p[n]:
                onceki = (cur[0] + Y[(b + k - 1) % 8][0], cur[1] + Y[(b + k - 1) % 8][1])
                bul = (n, Y.index((onceki[0] - n[0], onceki[1] - n[1])))
                break
        if not bul:
            break                                  # tek piksel
        n, b = bul
        if cur == bas and ikinci is not None and n == ikinci:
            break
        if ikinci is None:
            ikinci = n
        nokta.append(n)
        cur = n
    return nokta


def _sadelestir(pts, tol):
    """Kapalı çokgen için Douglas-Peucker (yinelemeli)."""
    if len(pts) < 4:
        return pts
    pts = pts + [pts[0]]
    tut = [False] * len(pts)
    tut[0] = tut[-1] = True
    yigin = [(0, len(pts) - 1)]
    while yigin:
        a, c = yigin.pop()
        (x0, y0), (x1, y1) = pts[a], pts[c]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        en, ei = -1, -1
        for i in range(a + 1, c):
            x, y = pts[i]
            dd = abs(dy * (x - x0) - dx * (y - y0)) / L if L else math.hypot(x - x0, y - y0)
            if dd > en:
                en, ei = dd, i
        if en > tol:
            tut[ei] = True
            yigin += [(a, ei), (ei, c)]
    return [q for q, t in zip(pts[:-1], tut[:-1]) if t]


def birimler(geo):
    """Kesim çizgileriyle ayrılan parçalar (montajda her ünite bir parça). Döner: [{kutu mm, alan mm², maske, ox, oy}]."""
    k = ("birim",) + _anahtar(geo)
    if k in _ONBELLEK:
        return _ONBELLEK[k]
    s, B = S_PANEL, 3.0
    G, Y = geo["genislik"], geo["yukseklik"]
    W, H = int((G + 2 * B) * s) + 2, int((Y + 2 * B) * s) + 2
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for c in _cizgiler(geo, ("kesim",)):
        d.line([((x + B) * s, (y + B) * s) for x, y in c], fill=255, width=2)
    ImageDraw.floodfill(m, (0, 0), 254)
    px = m.load()
    out = []
    adim = max(2, int(2 * s))
    for yy in range(0, H, adim):
        for xx in range(0, W, adim):
            if px[xx, yy] != 0:
                continue
            ImageDraw.floodfill(m, (xx, yy), 1)
            tek = m.point(lambda v: 255 if v == 1 else 0)
            kutu = tek.getbbox()
            alan = tek.histogram()[255]
            m.paste(253, mask=tek)
            if not kutu or alan < (10 * s) ** 2:
                continue
            x0, y0, x1, y1 = kutu
            out.append({"kutu": [round(x0 / s - B, 1), round(y0 / s - B, 1), round(x1 / s - B, 1), round(y1 / s - B, 1)],
                        "alan": alan / (s * s), "maske": tek.crop(kutu), "ox": x0, "oy": y0, "s": s, "B": B})
    _ONBELLEK[k] = out
    return out


def tek_acinim(geo, claude_paneller=None):
    """Montajlı bıçakta müşteriye gösterilecek tek açınım. Aynı ölçüdeki parçalar montaj tekrarı sayılır, her birinden
    biri seçilir (ortak montajda her farklı parçadan bir tane). Montaj değilse None.
    Döner: {kutu [x0,y0,x1,y1] mm, poligonlar [[[x, y], …]] mm (kesim hattının ~1 mm dışı), adet (ünite), cesit}."""
    from PIL import ImageFilter
    bl = birimler(geo)
    if len(bl) < 2:
        return None
    G, Y = geo["genislik"], geo["yukseklik"]
    # bütün montajı çevreleyen kesim (fire çerçevesi) varsa aradaki fire bir parça olur: at
    def tam_kaplar(b):
        x0, y0, x1, y1 = b["kutu"]
        return x0 < 3 and y0 < 3 and x1 > G - 3 and y1 > Y - 3
    cerceve = [b for b in bl if tam_kaplar(b)]
    if cerceve:
        buyuk_ic = [b for b in bl if not tam_kaplar(b) and b["alan"] >= 0.1 * max(c["alan"] for c in cerceve)]
        if len(buyuk_ic) >= 2:
            bl = [b for b in bl if not tam_kaplar(b)]
    en = max(b["alan"] for b in bl)
    bl = [b for b in bl if b["alan"] >= 0.15 * en]
    gruplar = []
    for b in bl:
        w, h = sorted((b["kutu"][2] - b["kutu"][0], b["kutu"][3] - b["kutu"][1]))
        for g in gruplar:
            a = g[0]
            wa, ha = sorted((a["kutu"][2] - a["kutu"][0], a["kutu"][3] - a["kutu"][1]))
            if abs(a["alan"] - b["alan"]) <= 0.03 * max(a["alan"], b["alan"]) and abs(wa - w) <= 3 and abs(ha - h) <= 3:
                g.append(b)
                break
        else:
            gruplar.append([b])
    if all(len(g) == 1 for g in gruplar):
        return None                                # montaj yok (tek ünite ya da hepsi farklı parçalar)
    merkezler = [(p["x"] + p["w"] / 2, p["y"] + p["h"] / 2) for p in (claude_paneller or []) if p.get("w") and p.get("h")]

    def icinde(b, x, y):
        u, v = int((x + b["B"]) * b["s"]) - b["ox"], int((y + b["B"]) * b["s"]) - b["oy"]
        return 0 <= u < b["maske"].width and 0 <= v < b["maske"].height and b["maske"].getpixel((u, v)) > 0

    secilen = []
    for g in gruplar:
        aday = [b for b in g if any(icinde(b, x, y) for x, y in merkezler)]
        secilen.append(aday[0] if aday else min(g, key=lambda b: (round(b["kutu"][1] / 20), b["kutu"][0])))
    poligonlar = []
    for b in secilen:
        s, Bk, pad = b["s"], b["B"], 4
        mk = Image.new("L", (b["maske"].width + 2 * pad, b["maske"].height + 2 * pad), 0)
        mk.paste(b["maske"], (pad, pad))
        mk = mk.filter(ImageFilter.MaxFilter(5))          # çizgi kalınlığı + ~0,5 mm: kesim hattı görünür kalsın
        pts = _sadelestir(_kontur(mk), 0.6)
        poligonlar.append([[round((b["ox"] - pad + x + 0.5) / s - Bk, 2), round((b["oy"] - pad + y + 0.5) / s - Bk, 2)] for x, y in pts])
    xs = [q[0] for pl in poligonlar for q in pl]
    ys = [q[1] for pl in poligonlar for q in pl]
    return {"kutu": [round(min(xs), 2), round(min(ys), 2), round(max(xs), 2), round(max(ys), 2)], "poligonlar": poligonlar,
            "adet": sum(len(g) for g in gruplar), "cesit": len(gruplar)}
