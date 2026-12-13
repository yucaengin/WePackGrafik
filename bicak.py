"""Bıçak izi geometrisi: çizgi sınıflandırma (kesim/pilyaj/yok), mm koordinat, SVG ve PNG üretimi."""
import math
import re

from PIL import Image, ImageDraw, ImageFont

PT_MM = 25.4 / 72

KESIM_KELIME = ("cut", "kesim", "bicak", "bıçak", "bıcak", "knife", "die", "kontur", "contour", "stanz")
PILYAJ_KELIME = ("crease", "pilyaj", "rill", "big", "fold", "kat", "score", "perfor", "nut")
YOK_KELIME = ("dim", "ölçü", "olcu", "text", "yazı", "yazi", "measure", "annotation", "info", "bleed", "tasma")


def _ad(anahtar):
    return anahtar.split(":", 1)[1].lower() if ":" in anahtar else anahtar.lower()


def renk_gruplari(yollar):
    """Çizgili yolları renk anahtarına göre gruplar; her gruba otomatik rol önerir."""
    gruplar = {}
    for y in yollar:
        if not y["c"] or y["g"]:
            continue
        g = gruplar.setdefault(y["r"], {"anahtar": y["r"], "hex": y["h"], "adet": 0, "kesikli": 0, "uzunluk": 0.0, "kutu": None})
        g["adet"] += 1
        if y["d"]:
            g["kesikli"] += 1
        xs = [p[0] for p in y["p"]]
        ys = [p[1] for p in y["p"]]
        if xs:
            k = [min(xs), max(ys), max(xs), min(ys)]
            g["kutu"] = k if g["kutu"] is None else [min(g["kutu"][0], k[0]), max(g["kutu"][1], k[1]), max(g["kutu"][2], k[2]), min(g["kutu"][3], k[3])]
            for a, b in zip(y["p"], y["p"][1:]):
                g["uzunluk"] += math.hypot(b[0] - a[0], b[1] - a[1])
    liste = list(gruplar.values())
    for g in liste:
        ad = _ad(g["anahtar"])
        rol = None
        if g["anahtar"].startswith("spot:"):
            if any(k in ad for k in YOK_KELIME):
                rol = "yok"
            elif any(k in ad for k in PILYAJ_KELIME):
                rol = "pilyaj"
            elif any(k in ad for k in KESIM_KELIME):
                rol = "kesim"
        g["rol"] = rol
    adsiz = [g for g in liste if g["rol"] is None]
    if adsiz:
        # kesikli çoğunluk = pilyaj; en uzun düz çizgi grubu = kesim; geri kalanlar yok sayılır
        for g in adsiz:
            if g["kesikli"] * 2 > g["adet"]:
                g["rol"] = "pilyaj"
        duz = [g for g in adsiz if g["rol"] is None]
        if duz and not any(g["rol"] == "kesim" for g in liste):
            en = max(duz, key=lambda g: g["uzunluk"])
            en["rol"] = "kesim"
        for g in adsiz:
            if g["rol"] is None:
                g["rol"] = "yok"
    for g in liste:
        g.pop("kutu", None)
        g["uzunluk_mm"] = round(g.pop("uzunluk") * PT_MM)
    liste.sort(key=lambda g: -g["adet"])
    return liste


def isle(ham, roller):
    """ham: bicak_al.jsx çıktısı; roller: {anahtar: 'kesim'|'pilyaj'|'yok'}.
    Döner: sinir (pt), genislik/yukseklik (mm), svg yol verisi, düz pilyaj çizgileri."""
    secili = [y for y in ham["yollar"] if y["c"] and not y["g"] and roller.get(y["r"]) in ("kesim", "pilyaj")]
    if not secili:
        raise ValueError("Kesim çizgisi bulunamadı; renk rollerini kontrol edin.")
    xs = [p[i] for y in secili for p in y["p"] for i in (0, 2, 4)]
    ys = [p[i] for y in secili for p in y["p"] for i in (1, 3, 5)]
    sol, ust, sag, alt = min(xs), max(ys), max(xs), min(ys)

    def mm(x, y):
        return (round((x - sol) * PT_MM, 2), round((ust - y) * PT_MM, 2))

    yollar = []
    duz_pilyaj = []
    for y in secili:
        nk = y["p"]
        if not nk:
            continue
        d = []
        x0, y0 = mm(nk[0][0], nk[0][1])
        d.append(f"M{x0} {y0}")
        cifti = list(zip(nk, nk[1:]))
        if y["k"]:
            cifti.append((nk[-1], nk[0]))
        for a, b in cifti:
            c1 = mm(a[4], a[5])
            c2 = mm(b[2], b[3])
            e = mm(b[0], b[1])
            if c1 == mm(a[0], a[1]) and c2 == e:
                d.append(f"L{e[0]} {e[1]}")
            else:
                d.append(f"C{c1[0]} {c1[1]} {c2[0]} {c2[1]} {e[0]} {e[1]}")
        if y["k"]:
            d.append("Z")
        rol = roller[y["r"]]
        yollar.append({"rol": rol, "d": " ".join(d)})
        if rol == "pilyaj" and len(nk) == 2:
            a, b = mm(nk[0][0], nk[0][1]), mm(nk[1][0], nk[1][1])
            duz_pilyaj.append([a[0], a[1], b[0], b[1]])
    return {
        "sinir_pt": [sol, ust, sag, alt],
        "genislik": round((sag - sol) * PT_MM, 2),
        "yukseklik": round((ust - alt) * PT_MM, 2),
        "yollar": yollar,
        "pilyaj_cizgileri": duz_pilyaj,
    }


def svg_katman(geo, kalinlik=0.35):
    """Bıçak çizgilerini (mm koordinatlı) SVG <g> olarak verir."""
    p = []
    for y in geo["yollar"]:
        if y["rol"] == "kesim":
            p.append(f'<path d="{y["d"]}" fill="none" stroke="#e4007c" stroke-width="{kalinlik}"/>')
        else:
            p.append(f'<path d="{y["d"]}" fill="none" stroke="#e4007c" stroke-width="{kalinlik}" stroke-dasharray="2 1.2"/>')
    return '<g id="bicak">' + "".join(p) + "</g>"


_SAYI = re.compile(r"-?\d+(?:\.\d+)?")


def _noktalar(d, adim=8):
    """SVG yol verisini (yalnız M/L/C/Z) çoklu çizgiye çevirir."""
    parcalar = re.findall(r"[MLCZ][^MLCZ]*", d)
    cizgiler, mevcut, bas = [], [], None
    for p in parcalar:
        k = p[0]
        s = [float(v) for v in _SAYI.findall(p[1:])]
        if k == "M":
            if mevcut:
                cizgiler.append(mevcut)
            mevcut = [(s[0], s[1])]
            bas = mevcut[0]
        elif k == "L":
            mevcut.append((s[0], s[1]))
        elif k == "C":
            x0, y0 = mevcut[-1]
            for i in range(1, adim + 1):
                t = i / adim
                u = 1 - t
                x = u ** 3 * x0 + 3 * u * u * t * s[0] + 3 * u * t * t * s[2] + t ** 3 * s[4]
                y = u ** 3 * y0 + 3 * u * u * t * s[1] + 3 * u * t * t * s[3] + t ** 3 * s[5]
                mevcut.append((x, y))
        elif k == "Z" and bas:
            mevcut.append(bas)
    if mevcut:
        cizgiler.append(mevcut)
    return cizgiler


def png_ciz(geo, yol, en_px=2000):
    """Claude'un okuması için ızgaralı (10 mm) bıçak izi resmi çizer."""
    W, H = geo["genislik"], geo["yukseklik"]
    pay = 14
    olcek = en_px / (W + 2 * pay)
    boy = int((H + 2 * pay) * olcek)
    img = Image.new("RGB", (en_px, boy), "white")
    dr = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", max(12, int(olcek * 3.2)))
    except OSError:
        font = ImageFont.load_default()

    def p(x, y):
        return ((x + pay) * olcek, (y + pay) * olcek)

    x = 0
    while x <= W + 0.01:
        renk = (205, 215, 230) if x % 50 else (150, 170, 200)
        dr.line([p(x, -4), p(x, H + 4)], fill=renk, width=1)
        if x % 50 == 0:
            dr.text(p(x + 0.8, -12), f"{int(x)}", fill=(60, 80, 120), font=font)
        x += 10
    y = 0
    while y <= H + 0.01:
        renk = (205, 215, 230) if y % 50 else (150, 170, 200)
        dr.line([p(-4, y), p(W + 4, y)], fill=renk, width=1)
        if y % 50 == 0:
            dr.text(p(-13, y + 0.8), f"{int(y)}", fill=(60, 80, 120), font=font)
        y += 10
    for yo in geo["yollar"]:
        for c in _noktalar(yo["d"]):
            pts = [p(a, b) for a, b in c]
            if len(pts) < 2:
                continue
            if yo["rol"] == "kesim":
                dr.line(pts, fill=(0, 0, 0), width=3)
            else:
                # kesikli çiz
                for (a1, b1), (a2, b2) in zip(pts, pts[1:]):
                    L = math.hypot(a2 - a1, b2 - b1)
                    n = max(1, int(L / 14))
                    for i in range(0, n, 2):
                        t0, t1 = i / n, min(1, (i + 1) / n)
                        dr.line([(a1 + (a2 - a1) * t0, b1 + (b2 - b1) * t0), (a1 + (a2 - a1) * t1, b1 + (b2 - b1) * t1)], fill=(0, 110, 220), width=3)
    img.save(yol)
    return {"olcek_px_mm": olcek, "pay_mm": pay}


KOD = re.compile(r"(\d{1,4}\s*[A-ZÇĞİÖŞÜ]{1,3}\s*[A-ZÇĞİÖŞÜ]{2,5}\s*-\s*\d{2})")


def kod_ve_ad(dosya_adi, yazilar):
    """'126 K WE-26 SIRDEM 200 GR CAY KUTUSU.pdf' → ('126 K WE-26', 'SIRDEM 200 GR CAY KUTUSU')"""
    ad = re.sub(r"\.(pdf|eps|ai|svg)$", "", dosya_adi, flags=re.I).strip()
    m = KOD.match(ad)
    if m:
        kod = re.sub(r"\s+", " ", m.group(1).replace(" -", "-").replace("- ", "-")).strip()
        return kod, ad[m.end():].strip(" -_")
    for y in yazilar or []:
        m = KOD.search(y.upper())
        if m:
            return re.sub(r"\s+", " ", m.group(1)), ad
    return "", ad
