"""Tasarım SVG'sini birleştirme (varlıklar, montaj tekrarı), baskı kontrolleri, künye ve ölçü SVG'leri."""
import base64
import html
import io
import math
import os
import re
import shutil
import textwrap
from datetime import date

from PIL import Image

import bicak
import metin

TASMA = 6.0          # varsayılan tasarım alanı payı (mm); işe göre geo["pay"] kullanılır
TASMA_KARTON = 5.0   # We Pack standardı (01.12.2026): karton işlerde 5 mm taşma
TASMA_SIVAMA = 7.0   # sıvamalı işlerde 7 mm taşma


OFSET_DALGA = ("E", "B", "E+B")                  # sıvamalı ofset işte ondüle dalga cinsi
FLEKSO_DALGA = ("E", "B", "C", "E+B", "B+C")     # flekso levhada dalga cinsi


def dalga_norm(s):
    """'e dalga' → 'E', 'EB' / 'B+E' → 'E+B', 'bc dalga' → 'B+C'; tanınmayan yazı olduğu gibi kalır."""
    s0 = (s or "").strip()
    k = s0.upper().replace("DALGA", "").replace("İ", "I").replace(" ", "").replace("/", "+")
    harf = "".join(c for c in k if c in "EBCF")
    if not harf or len(harf) != len(k.replace("+", "")):
        return s0
    harfler = sorted(set(harf), key="EBCF".index)
    v = "+".join(harfler)
    return v if v in FLEKSO_DALGA else s0


def dalga_yazi(is_):
    d = dalga_norm(is_.get("ondule"))
    return f"{d} Dalga" if d in FLEKSO_DALGA else (d or "")


def ondule_var(is_):
    """Ondüle (dalga cinsi + kalitesi) yalnız ofset sıvamalı işlerde sorulur/yazılır; flekso'da Levha Kalitesi var."""
    return bool(is_.get("sivama")) and is_.get("baski_turu") != "flekso"
TASMA_FLEKSO = 10.0  # flekso (oluklu) işlerde 10 mm taşma


def bos_geo(G, Y):
    """Engin (11.12.2026): bıçaksız hazır tasarım. Dosyada da işte de bıçak yoksa tasarımın kendi kutusu kadar sanal alan:
    çizgi yok, taşma payı yok. Bu sürümden yalnız onay PDF'i alınır."""
    return {"sinir_pt": [0, Y / bicak.PT_MM, G / bicak.PT_MM, 0], "genislik": round(G, 2), "yukseklik": round(Y, 2),
            "yollar": [], "pilyaj_cizgileri": [], "bicaksiz": True, "gereken": 0.0, "pay": 0.0, "tasma_pt": 0}


def tasma_ayari(is_):
    """İşin taşma payı: gereken (mm), tasarım alanı payı (gereken + 1 mm), baskı PDF taşması (tam punto, yukarı yuvarlı)."""
    import math
    if is_.get("baski_turu") == "flekso":
        g = TASMA_FLEKSO
    else:
        g = TASMA_SIVAMA if is_.get("sivama") else TASMA_KARTON
    return {"gereken": g, "pay": g + 1.0, "tasma_pt": math.ceil(g * 72 / 25.4)}
OLCU_PAY = 30.0

# Makas payı (ofset): karton kenarından bıçak çizgisine. Önce 18 mm; sığmazsa 12 mm'ye kadar iner; karşı kenarda en az 5 mm kalmalı.
# 12 mm'nin altı Engin'in kararı: işte "Makas payı (elle)" girilmeden çıktı alınmaz.
MAKAS_IDEAL = 18.0
MAKAS_EN_AZ = 12.0
MAKAS_KARSI = 5.0


def karton_olcusu(yazi):
    """'70x100', '70 × 100 cm', '700x1000 mm' → (kısa, uzun) mm. Anlaşılmazsa None."""
    sayilar = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", yazi or "")]
    if len(sayilar) < 2 or min(sayilar[:2]) <= 0:
        return None
    a, b = sayilar[0], sayilar[1]
    birim = re.search(r"(?<![a-zçğıöşü])(mm|cm)(?![a-zçğıöşü])", (yazi or "").lower())
    if birim:  # birim açıkça yazılmışsa o kullanılır
        if birim.group(1) == "cm":
            a, b = a * 10, b * 10
    elif max(a, b) <= 200:  # birim yok: küçük sayılar cm sayılır
        a, b = a * 10, b * 10
    return (min(a, b), max(a, b))


def _mm_yaz(v):
    return (f"{v:.1f}".rstrip("0").rstrip(".")).replace(".", ",")


def makas_hesapla(is_, geo):
    """Ofset işte karton ebadına göre makas payı.
    Dönüş None (flekso) ya da {durum: tamam|yok|az|sigmiyor, mm, kenar, metin, mesaj}."""
    import math
    if is_.get("baski_turu") == "flekso":
        return None
    k = karton_olcusu(is_.get("karton_ebadi"))
    if not k:
        return {"durum": "yok", "mesaj": "Karton ebadı girilmedi; makas payı hesaplanmadı."}
    kisa, uzun = k
    w, h = float(geo["genislik"]), float(geo["yukseklik"])
    adaylar = []  # (kalan pay, makas kenarı): makas kartonun uzun kenarında, pay kısa kenar boyunca harcanır
    if w <= uzun and h <= kisa:
        adaylar.append((kisa - h - MAKAS_KARSI, "alt"))
    if h <= uzun and w <= kisa:
        adaylar.append((kisa - w - MAKAS_KARSI, "sol"))
    karton = f"{_mm_yaz(kisa / 10)}×{_mm_yaz(uzun / 10)} cm"
    bicak_ = f"{_mm_yaz(w)}×{_mm_yaz(h)} mm"
    elle = is_.get("makas_elle")
    if not adaylar:
        if elle:
            return {"durum": "tamam", "mm": float(elle), "kenar": "alt", "elle": True, "metin": f"MAKAS {_mm_yaz(float(elle))} mm",
                    "mesaj": f"Makas payı elle {_mm_yaz(float(elle))} mm. Dikkat: bıçak ({bicak_}) {karton} kartona sığmıyor."}
        return {"durum": "sigmiyor", "mesaj": f"Bıçak ({bicak_}) {karton} kartona sığmıyor."}
    pay, kenar = max(adaylar)
    mm = max(0.0, min(MAKAS_IDEAL, math.floor(pay * 2) / 2))
    if elle:
        mm = float(elle)
        return {"durum": "tamam", "mm": mm, "kenar": kenar, "elle": True, "metin": f"MAKAS {_mm_yaz(mm)} mm",
                "mesaj": f"Makas payı elle {_mm_yaz(mm)} mm ({'alt' if kenar == 'alt' else 'sol'} kenar)."}
    if mm < MAKAS_EN_AZ:
        return {"durum": "az", "mm": mm, "kenar": kenar,
                "mesaj": f"{karton} kartonda makas payı en çok {_mm_yaz(max(mm, 0))} mm kalıyor (bıçak {bicak_}, karşı kenar 5 mm). "
                         f"12 mm'nin altı için karar senin: işin 'Makas payı (elle)' alanına mm yaz ya da karton ebadını değiştir."}
    return {"durum": "tamam", "mm": mm, "kenar": kenar, "metin": f"MAKAS {_mm_yaz(mm)} mm",
            "mesaj": f"Makas payı {_mm_yaz(mm)} mm ({'alt' if kenar == 'alt' else 'sol'} kenar), {karton} karton."}
KLASOR = os.path.dirname(os.path.abspath(__file__))

IMG_RE = re.compile(r"<image\b[^>]*?(?:xlink:)?href\s*=\s*\"varlik:(\d+)\"[^>]*?/?>(?:\s*</image>)?", re.S)
ATTR_RE = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')
HEX_RE = re.compile(r'(?:fill|stroke|stop-color)\s*[=:]\s*"?\s*(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\b')
FONT_RE = re.compile(r'font-family\s*[=:]\s*"?\'?([^";\']+)')
BOYUT_RE = re.compile(r'font-size\s*[=:]\s*"?([\d.]+)')
CIZGI_RE = re.compile(r'stroke-width\s*[=:]\s*"?([\d.]+)')


def _hex6(h):
    h = h.lower()
    if len(h) == 4:
        h = "#" + "".join(c * 2 for c in h[1:])
    return h


def hex_cmyk(h):
    h = _hex6(h)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    k = 1 - max(r, g, b)
    if k >= 0.999:
        return 0, 0, 0, 100
    c = (1 - r - k) / (1 - k)
    m = (1 - g - k) / (1 - k)
    y = (1 - b - k) / (1 - k)
    return round(c * 100), round(m * 100), round(y * 100), round(k * 100)


def _yeniden_adlandir(svg, ek):
    ids = set(re.findall(r'\bid="([^"]+)"', svg))
    for i in ids:
        svg = svg.replace(f'id="{i}"', f'id="{i}{ek}"').replace(f"url(#{i})", f"url(#{i}{ek})").replace(f'href="#{i}"', f'href="#{i}{ek}"')
    return svg


def _logo_ic(svg_metin, ek):
    """Illustrator'ın SVG çıktısından viewBox ve iç içeriği alır."""
    svg_metin = re.sub(r"<\?xml.*?\?>|<!--.*?-->|<!DOCTYPE.*?>", "", svg_metin, flags=re.S)
    m = re.search(r"<svg\b([^>]*)>(.*)</svg>", svg_metin, re.S)
    if not m:
        return None, ""
    attrs = dict(ATTR_RE.findall(m.group(1)))
    vb = attrs.get("viewBox")
    if not vb and attrs.get("width") and attrs.get("height"):
        vb = f"0 0 {float(re.sub('[a-z]', '', attrs['width']))} {float(re.sub('[a-z]', '', attrs['height']))}"
    return vb, _yeniden_adlandir(m.group(2), ek)


def _resim_veri_uri(yol, en_fazla=6000):
    img = Image.open(yol)
    img.load()
    if max(img.size) > en_fazla:
        img.thumbnail((en_fazla, en_fazla))
    b = io.BytesIO()
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        img.convert("RGBA").save(b, "PNG")
        tur = "png"
    else:
        img.convert("RGB").save(b, "JPEG", quality=95)
        tur = "jpeg"
    return f"data:image/{tur};base64," + base64.b64encode(b.getvalue()).decode()


def varliklari_coz(svg, varliklar, mod):
    """mod 'onizleme': tarayıcı adresleri; mod 'baski': gömülü veri / iç içe vektör."""
    def degistir(m):
        vid = int(m.group(1))
        v = varliklar.get(vid)
        attrs = dict(ATTR_RE.findall(m.group(0)))
        if not v:
            return f'<!-- varlık {vid} yok -->'
        if mod == "onizleme":
            return re.sub(r'(?:xlink:)?href\s*=\s*"varlik:\d+"', f'href="/api/varlik/{vid}/onizleme"', m.group(0))
        if v.get("vektor") and os.path.exists(v["vektor"]):
            with open(v["vektor"], encoding="utf-8", errors="replace") as f:
                vb, ic = _logo_ic(f.read(), f"_v{vid}_{abs(hash(m.group(0))) % 10000}")
            if vb:
                dis = " ".join(
                    f'{k}="{attrs[k]}"' for k in ("x", "y", "width", "height", "preserveAspectRatio") if k in attrs
                )
                sar = []
                if "transform" in attrs:
                    sar.append(f'transform="{attrs["transform"]}"')
                if "clip-path" in attrs:
                    sar.append(f'clip-path="{attrs["clip-path"]}"')
                ic_svg = f'<svg {dis} viewBox="{vb}" overflow="visible">{ic}</svg>'
                return f'<g {" ".join(sar)}>{ic_svg}</g>' if sar else ic_svg
        uri = _resim_veri_uri(v["dosya"])
        return re.sub(r'(?:xlink:)?href\s*=\s*"varlik:\d+"', f'xlink:href="{uri}"', m.group(0))

    return IMG_RE.sub(degistir, svg)


def birlestir(surum, geo, varliklar, mod, bicak_ekle=False):
    G, Y = geo["genislik"], geo["yukseklik"]
    TASMA = geo.get("pay", 6.0)
    ic = surum["svg"]
    if surum.get("tekrar"):
        parcalar = [f'<g id="birim">{ic}</g>']
        for i, t in enumerate(surum["tekrar"], 1):
            parcalar.append(f'<g transform="{html.escape(t, quote=True)}">{_yeniden_adlandir(ic, f"_t{i}")}</g>')
        ic = "".join(parcalar)
    ic = varliklari_coz(ic, varliklar, mod)
    ek = bicak.svg_katman(geo) if bicak_ekle else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{G + 2 * TASMA}mm" height="{Y + 2 * TASMA}mm" viewBox="{-TASMA} {-TASMA} {G + 2 * TASMA} {Y + 2 * TASMA}">'
        f'<g id="grafik">{ic}</g>{ek}</svg>'
    )


def renkleri_tamamla(surum, logo_renkleri):
    """Tasarımda geçen ama listede olmayan hex renklerini ekler; uyarı döner."""
    renkler = list(surum.get("renkler") or [])
    bilinen = {_hex6(r["hex"]) for r in renkler}
    uyarilar = []
    for r in logo_renkleri:
        h = _hex6(r["hex"])
        if h not in bilinen:
            renkler.append(r)
            bilinen.add(h)
    eksik = []
    for h in sorted({_hex6(h) for h in HEX_RE.findall(surum["svg"])}):
        if h not in bilinen:
            c, m, y, k = hex_cmyk(h)
            renkler.append({"hex": h, "ad": f"C{c} M{m} Y{y} K{k}", "tip": "cmyk", "c": c, "m": m, "y": y, "k": k})
            bilinen.add(h)
            eksik.append(h)
    if eksik:
        uyarilar.append(f"{len(eksik)} renk listede yoktu, yaklaşık CMYK'ya çevrildi: {', '.join(eksik)}")
    for r in renkler:
        r["hex"] = _hex6(r["hex"])
    return renkler, uyarilar


def kontrol(is_, surum, geo, varliklar, font_adlari):
    u = []
    svg = surum["svg"]
    flekso = is_["baski_turu"] == "flekso"
    renkler = [r for r in surum.get("renkler", []) if not (r["c"] == 0 and r["m"] == 0 and r["y"] == 0 and r["k"] == 0)]
    if flekso:
        spot = {r["ad"].strip().lower() for r in renkler}
        if is_.get("renk_sayisi") and len(spot) > int(is_["renk_sayisi"]):
            u.append(f"Flekso: {len(spot)} renk kullanılmış, sınır {is_['renk_sayisi']}.")
        if "Gradient" in svg:
            u.append("Flekso işinde renk geçişi var.")
        for vid in {int(i) for i in re.findall(r'varlik:(\d+)', svg)}:
            v = varliklar.get(vid)
            if v and v["tur"] == "foto":
                u.append("Flekso işinde fotoğraf var; baskı kalitesini matbaayla teyit edin.")
                break
    en_kucuk = 3.5 if flekso else 2.1
    kucukler = [float(s) for s in BOYUT_RE.findall(svg) if float(s) < en_kucuk - 0.01]
    if kucukler:
        u.append(f"{len(kucukler)} yazı {en_kucuk} mm'den ({'10' if flekso else '6'} pt) küçük; en küçüğü {min(kucukler):.2f} mm.")
    ince = 0.35 if flekso else 0.1
    incel = [float(s) for s in CIZGI_RE.findall(svg) if 0 < float(s) < ince - 0.001]
    if incel:
        u.append(f"{len(incel)} çizgi {ince} mm'den ince.")
    if font_adlari:
        yok = sorted({f.strip() for f in FONT_RE.findall(svg)} - set(font_adlari))
        if yok:
            u.append("Bu Mac'te olmayan font: " + ", ".join(yok))
    for m in IMG_RE.finditer(svg):
        v = varliklar.get(int(m.group(1)))
        if not v or v.get("vektor") or not v.get("px"):
            continue
        a = dict(ATTR_RE.findall(m.group(0)))
        try:
            gen_mm = float(a.get("width", "0"))
            boy_mm = float(a.get("height", "0"))
        except ValueError:
            continue
        if gen_mm <= 0 or boy_mm <= 0:
            continue
        pw, ph = v["px"]
        # meet: görsel kutuya sığar; slice: kutuyu doldurur
        if "slice" in a.get("preserveAspectRatio", ""):
            olcek_mm = max(gen_mm / pw, boy_mm / ph)
        else:
            olcek_mm = min(gen_mm / pw, boy_mm / ph)
        dpi = 25.4 / olcek_mm if olcek_mm else 0
        sinir = 150 if flekso else 250
        if dpi and dpi < sinir:
            u.append(f"'{v['ad']}' çözünürlüğü düşük: yaklaşık {int(dpi)} dpi (en az {sinir}).")
    if "BARKOD" in svg and 'id="barkod-yeri"' not in svg:
        u.append("Barkod yer tutucusu var; gerçek barkod eklenmeli.")
    if geo and geo.get("genislik") and geo.get("yukseklik"):
        uz, kisa = max(geo["genislik"], geo["yukseklik"]), min(geo["genislik"], geo["yukseklik"])
        if uz > 1400 or kisa > 1000:
            u.append(f"Bıçak açınımı {geo['genislik']:.0f}×{geo['yukseklik']:.0f} mm; kesim makinesine (100×140 cm) sığmıyor.")
    u += baski_kontrolleri(is_, surum)
    return u


PT = 25.4 / 72


def _renk_bilgi(renkler):
    """hex → (renk, plaka sayısı, açık mı, toplam mürekkep)."""
    out = {}
    for r in renkler or []:
        h = _hex6(r["hex"])
        if r["tip"] == "spot":
            ad = r["ad"].lower()
            acik = any(k in ad for k in ("white", "beyaz", "opak"))
            out[h] = (r, 1, acik, None)
        else:
            kanal = [r.get(a) or 0 for a in ("c", "m", "y", "k")]
            out[h] = (r, sum(1 for v in kanal if v >= 10), sum(kanal) <= 15, sum(kanal))
    return out


def _svg_agaci(svg):
    import xml.etree.ElementTree as ET
    try:
        return ET.fromstring('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">' + svg + "</svg>")
    except ET.ParseError:
        return None


def _oz_sayi(v, varsayilan=None):
    m = re.match(r"\s*(-?[\d.]+)", v or "")
    return float(m.group(1)) if m else varsayilan


def _gez(el, miras, out):
    """Miras alınan fill/font-size/stroke ile yazı ve kontur öğelerini toplar."""
    tag = el.tag.split("}")[-1]
    if tag in ("defs", "clipPath", "linearGradient", "radialGradient"):
        return
    m = dict(miras)
    for a in ("fill", "stroke", "stroke-width", "font-size"):
        if el.get(a) is not None:
            m[a] = el.get(a)
    if el.get("id"):
        m["id"] = el.get("id")
    if tag == "text":
        metin_ = "".join(el.itertext()).strip()
        parcalar = [(m, metin_)]
        for ts in el.iter():
            if ts is el or ts.tag.split("}")[-1] != "tspan":
                continue
            if ts.get("fill") or ts.get("font-size"):
                m2 = dict(m)
                for a in ("fill", "font-size"):
                    if ts.get(a) is not None:
                        m2[a] = ts.get(a)
                parcalar.append((m2, "".join(ts.itertext()).strip()))
        for mm_, t_ in parcalar:
            if t_:
                out["yazi"].append((mm_, t_))
        return
    if tag in ("rect", "circle", "ellipse", "line", "polyline", "polygon", "path"):
        if m.get("stroke") not in (None, "none") and _oz_sayi(m.get("stroke-width"), 1.0) > 0:
            out["kontur"].append(m)
    for c in el:
        _gez(c, m, out)


def baski_kontrolleri(is_, surum):
    """Toplam mürekkep, kayıt (küçük yazı çok plakadan), negatif yazı/çizgi, flekso ton sınırları."""
    flekso = is_["baski_turu"] == "flekso"
    u = []
    bilgi = _renk_bilgi(surum.get("renkler"))
    # toplam mürekkep (TAC)
    tac_sinir = 260 if flekso else 300
    asan = [f"{r['ad']} (%{t:g})" for r, _, _, t in bilgi.values() if t is not None and t > tac_sinir]
    if asan:
        u.append(f"Toplam mürekkep %{tac_sinir}'ü aşıyor: {', '.join(asan[:4])}. Kartonda kurumaz, çıkar; değerleri düşürün.")
    if flekso:
        dusuk = [r["ad"] for r, _, _, t in bilgi.values() if t is not None and any(0 < (r.get(a) or 0) < 5 for a in ("c", "m", "y", "k"))]
        if dusuk:
            u.append(f"Fleksoda %5'in altındaki tonlar basılmaz ya da lekeli çıkar: {', '.join(dusuk[:4])}.")
    agac = _svg_agaci(surum.get("svg", ""))
    if agac is None:
        return u
    out = {"yazi": [], "kontur": []}
    for c in agac:
        _gez(c, {}, out)
    kayit, negatif = [], []
    neg_sinir = 10 * PT if flekso else 7 * PT
    for m, t in out["yazi"]:
        if (m.get("id") or "").startswith("barkod"):
            continue
        b = _oz_sayi(m.get("font-size"), 0)
        f = _hex6(m.get("fill", "")) if (m.get("fill") or "").startswith("#") else None
        if not b or not f or f not in bilgi:
            continue
        _, plaka, acik, _ = bilgi[f]
        if acik:
            if b < neg_sinir - 0.01:
                negatif.append((t, b))
            continue
        if (flekso and plaka >= 2 and b < 12 * PT) or (not flekso and ((plaka >= 2 and b < 7 * PT) or (plaka >= 3 and b < 10 * PT))):
            kayit.append((t, b))
    if kayit:
        u.append(f"{len(kayit)} küçük yazı birden çok plakadan kurulu (renkler kayarsa bulanık çıkar): "
                 + ", ".join(f'"{t[:18]}" {b / PT:.0f} pt' for t, b in kayit[:3])
                 + ". Küçük yazıda tek renk kullanın (K100 ya da spot).")
    if negatif:
        u.append(f"{len(negatif)} negatif (açık renk) yazı {neg_sinir / PT:.0f} pt'den küçük: "
                 + ", ".join(f'"{t[:18]}" {b / PT:.1f} pt' for t, b in negatif[:3])
                 + ". Koyu zeminde mürekkep dolar, okunmaz.")
    # ek işlem (varak / gofre / lokal lak) ince detay: kalıp ince çizgiyi ve küçük yazıyı basamaz
    islem_re = re.compile(r"(varak|gofre|lokallak)\d")
    i_yazi = [(t, _oz_sayi(m.get("font-size"), 0)) for m, t in out["yazi"] if islem_re.match(m.get("id") or "")]
    i_yazi = [(t, b) for t, b in i_yazi if b and b < 8 * PT - 0.01]
    if i_yazi:
        u.append("Ek işlem (varak/gofre/lokal lak) yazısı 8 pt'den küçük: "
                 + ", ".join(f'"{t[:18]}" {b / PT:.1f} pt' for t, b in i_yazi[:3]) + ". Kalıp basamaz; en az 8, tercihen 10 pt.")
    i_ince = sum(1 for m in out["kontur"] if islem_re.match(m.get("id") or "") and _oz_sayi(m.get("stroke-width"), 1.0) < 0.35 - 0.001)
    if i_ince:
        u.append(f"Ek işlem (varak/gofre/lokal lak) öğesinde {i_ince} çizgi 1 pt'den (0,35 mm) ince; kalıpta kaybolur.")
    ince_neg = 0.4 if flekso else 0.15
    n_ince = sum(1 for m in out["kontur"] if (m.get("stroke") or "").startswith("#") and _hex6(m["stroke"]) in bilgi
                 and bilgi[_hex6(m["stroke"])][2] and _oz_sayi(m.get("stroke-width"), 1.0) < ince_neg - 0.001)
    if n_ince:
        u.append(f"{n_ince} açık renk (negatif) çizgi {ince_neg} mm'den ince; koyu zeminde kaybolur.")
    # aynı spot renk iki farklı adla: gereksiz ikinci kalıp
    gruplar = {}
    for r in surum.get("renkler") or []:
        if r.get("tip") == "spot" and r["ad"].strip().upper() not in ISLEM_SPOTLARI:
            n = re.sub(r"\s+|^PANTONE|^PMS", "", r["ad"].strip().upper())
            gruplar.setdefault(n, set()).add(r["ad"].strip())
    cift = [sorted(a) for a in gruplar.values() if len(a) > 1]
    if cift:
        u.append("Aynı spot renk farklı adlarla tanımlı (ayrı kalıp çıkar): " + "; ".join(" / ".join(a) for a in cift[:3]) + ". Tek ad kullanın.")
    return u


def _t(x, y, metin, boyut=3.2, font="HelveticaNeue", renk="#13314b", ek=""):
    return f'<text x="{x:.2f}" y="{y:.2f}" font-family="{font}" font-size="{boyut}" fill="{renk}" {ek}>{html.escape(str(metin))}</text>'


KAPLAMALAR = ["Mat Selefon", "Parlak Selefon", "Dispersiyon Lak", "UV Lak", "Lokal Lak", "Gofre", "Varak", "Soft Touch"]
LAC, CAM, SOLUK, KIRMIZI = "#0a4c7e", "#05b8f5", "#6b8095", "#d0312d"


ISLEM_SPOTLARI = ("VARAK", "GOFRE", "LOKAL LAK", "LAKSIZ ALAN")


def plakalar(renkler, fotolu):
    """Tasarımda kullanılan baskı plakaları: (cmyk kümesi, spot listesi)."""
    cmyk = set("CMYK") if fotolu else set()
    spot = []
    for r in renkler:
        if r["tip"] == "spot" and r["ad"].strip().upper() in ISLEM_SPOTLARI:
            continue                      # ek işlem kalıbı (varak vb.): mürekkep plakası değil
        if r["tip"] == "spot":
            if r["ad"] not in [s["ad"] for s in spot]:
                spot.append(r)
            continue
        for harf, alan in (("C", "c"), ("M", "m"), ("Y", "y"), ("K", "k")):
            if (r.get(alan) or 0) > 0.5:
                cmyk.add(harf)
    return cmyk, spot


def _onay_kutusu(x, y, metin, boyut=2.6):
    return (f'<rect x="{x:.2f}" y="{y - 2.6:.2f}" width="3" height="3" rx="0.5" fill="#ffffff" stroke="{LAC}" stroke-width="0.3"/>'
            + _t(x + 4.2, y, metin, boyut, "HelveticaNeue", "#13314b"))


def kunye_svg(is_, renkler, onay_no, dosya_adi, logo_yolu, fotolu=False, degisiklik=""):
    """Onay PDF'inin üst bloğu (mm): iş bilgileri, plakalar, kaplama, kontrol listesi, onay alanı, uyarı."""
    G = 300.0
    p = []
    bilgi_g = 150.0
    # --- sol çerçeve: kimlik + iş bilgileri
    p.append(f'<rect x="0.2" y="0.2" width="{bilgi_g}" height="66" rx="6" fill="#ffffff" stroke="{LAC}" stroke-width="0.45"/>')
    if logo_yolu and os.path.exists(logo_yolu):
        with open(logo_yolu, "rb") as f:
            d = base64.b64encode(f.read()).decode()
        p.append(f'<image x="5" y="9" width="34" height="22" preserveAspectRatio="xMidYMid meet" xlink:href="data:image/png;base64,{d}"/>')
    p.append(_t(22, 40, "GRAFİK ONAY FORMU", 2.6, "HelveticaNeue-Bold", LAC, 'text-anchor="middle"'))
    p.append(f'<rect x="7" y="45" width="30" height="13" rx="2.5" fill="{LAC}"/>')
    p.append(_t(22, 50.2, "ONAY", 2.3, "HelveticaNeue", "#b8e8fc", 'text-anchor="middle"'))
    p.append(_t(22, 55.8, f"{onay_no:03d}", 4.4, "HelveticaNeue-Bold", "#ffffff", 'text-anchor="middle"'))
    p.append(f'<line x1="44" y1="5" x2="44" y2="61.5" stroke="{LAC}" stroke-width="0.35"/>')
    baski = "Ofset" if is_["baski_turu"] == "ofset" else "Flekso"
    cm, sp = plakalar(renkler, fotolu)
    renk_adet = len(cm) + len(sp)
    b_ = metin.baslik
    satirlar = [
        ("Müşteri Adı", b_(is_.get("musteri") or "") or "—"),
        ("İşin Adı", b_(is_.get("urun") or "") or "—"),
        ("Bıçak No", is_.get("bicak_kodu") or "—"),
        ("Kutu Ölçüsü", b_(is_.get("ebat") or "") or "—"),
        (("Oluklu Levha", " · ".join(x for x in (dalga_yazi(is_), b_(is_.get("levha_kalitesi") or "")) if x) or "—")
         if is_.get("baski_turu") == "flekso" else
         (("Karton / Ondüle" if ondule_var(is_) else "Karton"),
          " · ".join(x for x in (b_(is_.get("malzeme") or ""),
                                 " ".join(y for y in (dalga_yazi(is_), b_(is_.get("ondule_kalite") or "")) if y) if ondule_var(is_) else "") if x) or "—")),
        ("Baskı / Renk Adet", " · ".join(x for x in (baski, "Sıvamalı" if is_.get("sivama") else "", f"{renk_adet} Renk" if renk_adet else "",
                                                    f"Taşma {tasma_ayari(is_)['gereken']:g} mm") if x)),
        ("Tarih", date.today().strftime("%d.%m.%Y")),
        ("Onay Tarihi", ""),
    ]
    for n, (a, b) in enumerate(satirlar):
        y = 9.5 + n * 7.0
        p.append(_t(48, y, a, 2.8, "HelveticaNeue", "#13314b"))
        p.append(_t(78, y, ":", 2.8))
        b = str(b)
        bo = 2.8 if len(b) <= 46 else max(2.0, 2.8 * 46 / len(b))   # uzun değer: kesme yerine küçült
        p.append(_t(80.5, y, b[:int(46 * 2.8 / bo)], bo, "HelveticaNeue-Medium" if b else "HelveticaNeue"))
        p.append(f'<line x1="48" y1="{y + 2.3:.2f}" x2="{bilgi_g - 5}" y2="{y + 2.3:.2f}" stroke="#c8d5e1" stroke-width="0.25"/>')
    # --- sağ çerçeve: plakalar + kaplama
    x0 = bilgi_g + 3
    gen = G - x0
    p.append(f'<rect x="{x0}" y="0.2" width="{gen - 0.2}" height="66" rx="6" fill="#ffffff" stroke="{LAC}" stroke-width="0.45"/>')
    p.append(_t(x0 + 5, 8, "CMYK Renkler", 3.0, "HelveticaNeue-Medium", LAC))
    plaka_renk = {"C": "#00a0e3", "M": "#e5007e", "Y": "#ffed00", "K": "#1d1d1b"}
    plaka_ad = {"C": "CYAN", "M": "MAGENTA", "Y": "YELLOW", "K": "BLACK"}
    for n, h in enumerate("CMYK"):
        cx, cy = x0 + 11 + n * 15, 18.5
        if h in cm:
            p.append(f'<circle cx="{cx}" cy="{cy}" r="6" fill="{plaka_renk[h]}"/>')
            yz = "#1d1d1b" if h == "Y" else "#ffffff"
        else:
            p.append(f'<circle cx="{cx}" cy="{cy}" r="6" fill="#ffffff" stroke="#c8d5e1" stroke-width="0.35"/>')
            yz = "#c8d5e1"
        p.append(_t(cx, cy + 0.8, plaka_ad[h], 1.7, "HelveticaNeue-Bold", yz, 'text-anchor="middle"'))
    p.append(f'<line x1="{x0 + 4}" y1="28" x2="{x0 + 64}" y2="28" stroke="#c8d5e1" stroke-width="0.3"/>')
    p.append(_t(x0 + 5, 34, "Spot Renkler", 3.0, "HelveticaNeue-Medium", LAC))
    gosterilen = sp[:4] + [None] * max(0, 4 - len(sp[:4]))
    for n, r in enumerate(gosterilen):
        cx, cy = x0 + 11 + n * 15, 44
        if r:
            p.append(f'<circle cx="{cx}" cy="{cy}" r="6" fill="{r["hex"]}" stroke="#c8d5e1" stroke-width="0.2"/>')
            ad = re.sub(r"(?i)^pantone\s*", "P. ", r["ad"])
            p.append(_t(cx, cy + 10, ad[:14], 1.9, "HelveticaNeue-Medium", "#13314b", 'text-anchor="middle"'))
        else:
            p.append(f'<circle cx="{cx}" cy="{cy}" r="6" fill="#ffffff" stroke="#c8d5e1" stroke-width="0.35"/>')
    if len(sp) > 4:
        p.append(_t(x0 + 5, 62, "+ " + ", ".join(s["ad"] for s in sp[4:])[:60], 1.9))
    kx = x0 + 70
    p.append(f'<line x1="{kx - 3}" y1="5" x2="{kx - 3}" y2="61.5" stroke="#c8d5e1" stroke-width="0.3"/>')
    p.append(_t(kx, 8, "Kaplama / Ek İşlem", 3.0, "HelveticaNeue-Medium", LAC))
    secili = {metin.tr_kucuk(k.strip()) for k in (is_.get("laminasyon") or "").split(",") if k.strip()}
    for n, k in enumerate(KAPLAMALAR):
        bx, by = kx + (n % 2) * 37, 12 + (n // 2) * 12.2
        var = metin.tr_kucuk(k) in secili
        p.append(f'<rect x="{bx}" y="{by}" width="34" height="9" rx="4.5" fill="{LAC if var else "#ffffff"}" stroke="{LAC if var else "#c8d5e1"}" stroke-width="0.35"/>')
        p.append(_t(bx + 17, by + 5.8, k, 2.4, "HelveticaNeue-Medium", "#ffffff" if var else "#9aabbb", 'text-anchor="middle"'))
    # --- alt bant: kontrol listesi + onay alanı
    y1 = 71
    p.append(f'<rect x="0.2" y="{y1}" width="{G - 0.2}" height="20" rx="5" fill="#f4f8fb" stroke="#c8d5e1" stroke-width="0.3"/>')
    p.append(_t(5, y1 + 7, "Lütfen kontrol edin:", 2.7, "HelveticaNeue-Bold", LAC))
    for n, k in enumerate(["Yazılar ve yazım", "Renkler", "Barkod", "Ölçüler / bıçak", "Logo ve görseller"]):
        p.append(_onay_kutusu(5 + n * 30, y1 + 14.5, k))
    ox = 160
    p.append(f'<line x1="{ox - 4}" y1="{y1 + 3}" x2="{ox - 4}" y2="{y1 + 17}" stroke="#c8d5e1" stroke-width="0.3"/>')
    p.append(_onay_kutusu(ox, y1 + 8, "ONAYLIYORUM", 3.0))
    p.append(_onay_kutusu(ox, y1 + 15.5, "DÜZELTME VAR", 3.0))
    p.append(_t(ox + 40, y1 + 6.5, "İmza / Kaşe / Ad Soyad", 2.3, "HelveticaNeue", SOLUK))
    p.append(f'<line x1="{ox + 40}" y1="{y1 + 16.5}" x2="{G - 6}" y2="{y1 + 16.5}" stroke="{SOLUK}" stroke-width="0.25" stroke-dasharray="1 0.8"/>')
    # --- uyarı ve değişiklik notu
    y2 = y1 + 27
    uyari = ("Lütfen renkleri, yazıları, resimleri, barkodları ve ölçüleri dikkatlice kontrol edip onaylayınız. Hatalı onay neticesinde "
             "üretilen ürünlerde maddi sorumluluk müşteriye aittir, iadesi kabul edilemez. Bilgisayar ekranındaki ve dijital "
             "çıktıdaki renkler ile baskı renkleri arasında farklılıklar görülebilir.")
    p.append(_t(0.5, y2, "BİLGİ:", 3.0, "HelveticaNeue-Bold", KIRMIZI))
    satirlar_u = textwrap.wrap(uyari, 175)
    for n, s_ in enumerate(satirlar_u):
        p.append(_t(13 if n == 0 else 0.5, y2 + n * 4.3, s_, 2.75, "HelveticaNeue", "#13314b"))
    H = y2 + len(satirlar_u) * 4.3
    if degisiklik:
        H += 3
        p.append(f'<rect x="0.2" y="{H}" width="{G - 0.2}" height="{6 + 4 * min(3, len(textwrap.wrap(degisiklik, 150)))}" rx="3" fill="#fff4e3" stroke="#f0c27a" stroke-width="0.3"/>')
        p.append(_t(4, H + 5.2, f"Bu onayda değişenler (ONAY {onay_no:03d}):", 2.8, "HelveticaNeue-Bold", "#b45f00"))
        for n, s_ in enumerate(textwrap.wrap(degisiklik, 150)[:3]):
            p.append(_t(4, H + 9.4 + n * 4, s_, 2.7, "HelveticaNeue", "#13314b"))
        H += 6 + 4 * min(3, len(textwrap.wrap(degisiklik, 150))) + 1
    p.append(_t(G, H + 4, dosya_adi, 1.8, "HelveticaNeue", "#9aabbb", 'text-anchor="end"'))
    H += 5
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{G}mm" height="{H:.1f}mm" '
            f'viewBox="0 0 {G} {H:.1f}">{"".join(p)}</svg>')


def _ok(x1, y1, x2, y2, metin, dikey=False, renk="#0089cf", boyut=3.4):
    """Ölçü oku: iki uçta ok, ortada yazı; çizgi yazının olduğu yerde kesilir."""
    a = min(boyut * 0.42, 2.4)
    yari = len(str(metin)) * boyut * 0.29 + boyut * 0.3
    kal = max(0.25, min(boyut * 0.05, 0.45))
    p = []
    if dikey:
        cy = (y1 + y2) / 2
        for u1, u2 in ((y1, cy - yari), (cy + yari, y2)):
            if u2 > u1:
                p.append(f'<line x1="{x1:.2f}" y1="{u1:.2f}" x2="{x1:.2f}" y2="{u2:.2f}" stroke="{renk}" stroke-width="{kal:.2f}"/>')
        p.append(f'<polygon points="{x1},{y1} {x1 - a / 2},{y1 + a * 1.6} {x1 + a / 2},{y1 + a * 1.6}" fill="{renk}"/>')
        p.append(f'<polygon points="{x2},{y2} {x2 - a / 2},{y2 - a * 1.6} {x2 + a / 2},{y2 - a * 1.6}" fill="{renk}"/>')
        tx = x1 + boyut * 0.36
        p.append(f'<text x="{tx:.2f}" y="{cy:.2f}" font-family="HelveticaNeue" font-size="{boyut:.2f}" fill="{renk}" text-anchor="middle" transform="rotate(-90 {tx:.2f} {cy:.2f})">{metin}</text>')
    else:
        cx = (x1 + x2) / 2
        for u1, u2 in ((x1, cx - yari), (cx + yari, x2)):
            if u2 > u1:
                p.append(f'<line x1="{u1:.2f}" y1="{y1:.2f}" x2="{u2:.2f}" y2="{y1:.2f}" stroke="{renk}" stroke-width="{kal:.2f}"/>')
        p.append(f'<polygon points="{x1},{y1} {x1 + a * 1.6},{y1 - a / 2} {x1 + a * 1.6},{y1 + a / 2}" fill="{renk}"/>')
        p.append(f'<polygon points="{x2},{y2} {x2 - a * 1.6},{y2 - a / 2} {x2 - a * 1.6},{y2 + a / 2}" fill="{renk}"/>')
        p.append(f'<text x="{cx:.2f}" y="{y1 + boyut * 0.36:.2f}" font-family="HelveticaNeue" font-size="{boyut:.2f}" fill="{renk}" text-anchor="middle">{metin}</text>')
    return "".join(p)


def _sayi(v):
    return f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def _sadelestir_acik(pts, tol):
    """Açık çizgi için Douglas-Peucker (yoğunlaştırılmış düz çizgileri yeniden iki noktaya indirir)."""
    if len(pts) < 3:
        return pts
    tut = [False] * len(pts)
    tut[0] = tut[-1] = True
    yigin = [(0, len(pts) - 1)]
    while yigin:
        a, c = yigin.pop()
        (x0, y0), (x1, y1) = pts[a], pts[c]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1e-9
        en, ei = -1, -1
        for i in range(a + 1, c):
            dd = abs(dy * (pts[i][0] - x0) - dx * (pts[i][1] - y0)) / L
            if dd > en:
                en, ei = dd, i
        if en > tol:
            tut[ei] = True
            yigin += [(a, ei), (ei, c)]
    return [q for q, t in zip(pts, tut) if t]


def _poligonda(x, y, pl):
    ic = False
    for (x1, y1), (x2, y2) in zip(pl, pl[1:] + pl[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            ic = not ic
    return ic


def olcu_svg(geo, tek=None):
    """Teknik çizim: bıçak izi (kesim siyah, pilyaj kırmızı kesikli) + toplam ve panel ölçüleri. Tasarımın altına konur.
    tek (montajda onay için yerlesim.tek_acinim): yalnız o ünite(ler), kutusunun sol üstü sıfır noktası olur."""
    yollar_svg = []
    for yo in geo["yollar"]:
        if yo["rol"] == "kesim":
            yollar_svg.append(f'<path d="{yo["d"]}" fill="none" stroke="#231f20" stroke-width="0.3"/>')
        else:
            yollar_svg.append(f'<path d="{yo["d"]}" fill="none" stroke="#e30613" stroke-width="0.3" stroke-dasharray="2 1.2"/>')
    if tek:
        x0, y0, x1, y1 = tek["kutu"]
        pler = tek["poligonlar"]
        G, Y = x1 - x0, y1 - y0
        pc = []
        for c in geo["pilyaj_cizgileri"]:
            ax, ay, bx, by = c[0], c[1], c[2], c[3]
            if abs(ay - by) < 0.2:
                ax, bx = max(min(ax, bx), x0), min(max(ax, bx), x1)
            elif abs(ax - bx) < 0.2:
                ay, by = max(min(ay, by), y0), min(max(ay, by), y1)
            if (abs(ay - by) < 0.2 and bx - ax < 1) or (abs(ax - bx) < 0.2 and by - ay < 1):
                continue
            if any(_poligonda((ax + bx) / 2, (ay + by) / 2, pl) for pl in pler):
                pc.append((ax - x0, ay - y0, bx - x0, by - y0))
        geo = dict(geo, genislik=G, yukseklik=Y, pilyaj_cizgileri=pc)
        # çizgileri ünite sınırında kes (kırpma maskesi değil: Illustrator gizli kalan parçayı da boyuta sayıyor)
        kx0, ky0, kx1, ky1 = x0 - 1, y0 - 1, x1 + 1, y1 + 1
        yollar_svg = []
        for yo in geo["yollar"]:
            stil = ('fill="none" stroke="#231f20" stroke-width="0.3"' if yo["rol"] == "kesim"
                    else 'fill="none" stroke="#e30613" stroke-width="0.3" stroke-dasharray="2 1.2"')
            for c in bicak._noktalar(yo["d"], 12):
                yogun = []
                for (ax, ay), (bx, by) in zip(c, c[1:]):
                    n = max(1, int(math.hypot(bx - ax, by - ay) / 0.8))
                    yogun += [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n)]
                if c:
                    yogun.append(c[-1])
                parca, akim = [], []
                for x, y in yogun:
                    if kx0 <= x <= kx1 and ky0 <= y <= ky1 and any(_poligonda(x, y, pl) for pl in pler):
                        akim.append((x, y))
                    else:
                        if len(akim) > 1:
                            parca.append(akim)
                        akim = []
                if len(akim) > 1:
                    parca.append(akim)
                for pr in parca:
                    pr = _sadelestir_acik(pr, 0.05)
                    yollar_svg.append(f'<path d="M{" L".join(f"{x - x0:.2f} {y - y0:.2f}" for x, y in pr)}" {stil}/>')
    G, Y, M = geo["genislik"], geo["yukseklik"], OLCU_PAY
    b = max(3.4, min(9.0, max(G, Y) / 70))      # ölçü yazısı büyüklüğü bıçağa göre
    p = list(yollar_svg)
    ince = 'stroke="#0089cf" stroke-width="0.15"'
    p.append(_ok(0, -M + b * 1.2, G, -M + b * 1.2, f"{_sayi(G)} mm", boyut=b))
    p.append(f'<line x1="0" y1="{-M + b * 0.4:.2f}" x2="0" y2="-1" {ince}/><line x1="{G}" y1="{-M + b * 0.4:.2f}" x2="{G}" y2="-1" {ince}/>')
    p.append(_ok(G + M - b * 1.2, 0, G + M - b * 1.2, Y, f"{_sayi(Y)} mm", dikey=True, boyut=b))
    p.append(f'<line x1="{G + 1}" y1="0" x2="{G + M - b * 0.4:.2f}" y2="0" {ince}/><line x1="{G + 1}" y1="{Y}" x2="{G + M - b * 0.4:.2f}" y2="{Y}" {ince}/>')
    dikey = sorted({round(c[0], 1) for c in geo["pilyaj_cizgileri"] if abs(c[0] - c[2]) < 0.2 and abs(c[1] - c[3]) > 10})
    yatay = sorted({round(c[1], 1) for c in geo["pilyaj_cizgileri"] if abs(c[1] - c[3]) < 0.2 and abs(c[0] - c[2]) > 10})

    def birlestir_yakin(l):
        s = []
        for v in l:
            if not s or v - s[-1] > 1.0:
                s.append(v)
        return s

    dikey, yatay = birlestir_yakin(dikey), birlestir_yakin(yatay)
    # panel genişlikleri: en geniş pilyaj bandının ortasında (bıçak içinde), büyük ve okunaklı
    if len(yatay) >= 2:
        a0, c0 = max(zip(yatay, yatay[1:]), key=lambda t: t[1] - t[0])
        orta_y = (a0 + c0) / 2
    else:
        orta_y = Y / 2
    for a, c in zip(dikey, dikey[1:]):
        if c - a >= 8:
            p.append(_ok(a, orta_y, c, orta_y, _sayi(c - a), boyut=min(b * 1.15, (c - a) / 5)))
    # panel yükseklikleri: solda, bıçağın dışında zincir ölçü
    x_sol = -M * 0.45
    for a, c in zip(yatay, yatay[1:]):
        if c - a >= 6:
            p.append(_ok(x_sol, a, x_sol, c, _sayi(c - a), dikey=True, boyut=min(b, (c - a) / 3.2)))
    for y in yatay:
        p.append(f'<line x1="{x_sol - 2:.2f}" y1="{y}" x2="-1" y2="{y}" {ince}/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{G + 2 * M}mm" height="{Y + 2 * M}mm" '
            f'viewBox="{-M} {-M} {G + 2 * M} {Y + 2 * M}">{"".join(p)}</svg>')


def tasma_kontrol(png_yolu, geo, harita_yolu=None):
    """Illustrator'ın çizdiği tasarım PNG'sinde (bıçaksız, tasarım alanı TASMA kadar taşmalı) kesim hattı boyunca
    içi boyalı olup dışı GEREKEN_TASMA mm boyunca boyalı olmayan yerleri bulur. Döner: (uyarı listesi, sorunlu uzunluk mm)."""
    import math
    from PIL import ImageDraw
    img = Image.open(png_yolu).convert("RGB")
    G, Y = geo["genislik"], geo["yukseklik"]
    TASMA, GEREKEN_TASMA = geo.get("pay", 6.0), geo.get("gereken", 5.0)
    s = img.width / (G + 2 * TASMA)

    def px(x, y):
        return ((x + TASMA) * s, (y + TASMA) * s)

    maske = Image.new("L", img.size, 0)
    md = ImageDraw.Draw(maske)
    cizgiler = [c for yo in geo["yollar"] if yo["rol"] == "kesim" for c in bicak._noktalar(yo["d"], 12)]
    for c in cizgiler:
        if len(c) > 1:
            md.line([px(*q) for q in c], fill=255, width=max(2, int(0.4 * s)))
    ImageDraw.floodfill(maske, (1, 1), 128)
    W_, H_ = img.size
    pix, mpx = img.load(), maske.load()

    def deger(m, x, y):
        X, Y_ = int(round(x)), int(round(y))
        if 0 <= X < W_ and 0 <= Y_ < H_:
            return m[X, Y_]
        return None

    def boyali(x, y):
        v = deger(pix, x, y)
        return v is not None and min(v) < 238

    sorunlu = []
    for c in cizgiler:
        for (x1, y1), (x2, y2) in zip(c, c[1:]):
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 0.2:
                continue
            nx, ny = -(y2 - y1) / L, (x2 - x1) / L
            for k in range(int(L) + 1):
                t_ = min(1.0, (k + 0.5) / max(L, 1))
                x, y = x1 + (x2 - x1) * t_, y1 + (y2 - y1) * t_
                a, b = deger(mpx, *px(x + nx * 1.5, y + ny * 1.5)), deger(mpx, *px(x - nx * 1.5, y - ny * 1.5))
                if (a == 128) == (b == 128):
                    continue                     # iki yanı da içeride/dışarıda: iç kesim, delik
                ox, oy = (nx, ny) if a == 128 else (-nx, -ny)
                if not boyali(*px(x - ox * 1.0, y - oy * 1.0)):
                    continue                     # içerisi baskısız: taşma gerekmez
                if not (boyali(*px(x + ox * 1.6, y + oy * 1.6)) and boyali(*px(x + ox * (GEREKEN_TASMA - 0.2), y + oy * (GEREKEN_TASMA - 0.2)))):
                    sorunlu.append((x, y))
    uyarilar = []
    if sorunlu:
        # yakın noktaları bölgelere topla
        bolgeler = []
        for x, y in sorunlu:
            for b_ in bolgeler:
                if abs(b_["x"] - x) < 25 and abs(b_["y"] - y) < 25:
                    b_["n"] += 1
                    break
            else:
                bolgeler.append({"x": x, "y": y, "n": 1})
        bolgeler.sort(key=lambda b_: -b_["n"])
        yerler = ", ".join(f"x {int(b_['x'])} / y {int(b_['y'])} mm" for b_ in bolgeler[:4])
        uyarilar.append(f"Taşma eksik: kesim hattının yaklaşık {len(sorunlu)} mm'sinde zemin {GEREKEN_TASMA:g} mm dışarı taşmıyor "
                        f"({len(bolgeler)} bölge; ör. {yerler}). Taşma haritasına bakın.")
        if harita_yolu:
            h = img.copy()
            hd = ImageDraw.Draw(h)
            for c in cizgiler:
                if len(c) > 1:
                    hd.line([px(*q) for q in c], fill=(228, 0, 124), width=max(1, int(0.25 * s)))
            r = max(3, int(1.2 * s))
            for x, y in sorunlu:
                X, Y_ = px(x, y)
                hd.ellipse([X - r, Y_ - r, X + r, Y_ + r], outline=(230, 30, 30), width=max(2, r // 3))
            h.save(harita_yolu)
    elif harita_yolu and os.path.exists(harita_yolu):
        os.remove(harita_yolu)
    return uyarilar, len(sorunlu)


def bicakli_onizleme(png_yolu, geo, hedef):
    """Bıçaksız tasarım PNG'sinin üstüne bıçak çizgilerini çizer (arayüz ve Claude için)."""
    from PIL import ImageDraw
    img = Image.open(png_yolu).convert("RGB")
    TASMA = geo.get("pay", 6.0)
    s = img.width / (geo["genislik"] + 2 * TASMA)
    d = ImageDraw.Draw(img)
    for yo in geo["yollar"]:
        for c in bicak._noktalar(yo["d"], 12):
            pts = [((x + TASMA) * s, (y + TASMA) * s) for x, y in c]
            if len(pts) < 2:
                continue
            if yo["rol"] == "kesim":
                d.line(pts, fill=(228, 0, 124), width=max(1, int(0.25 * s)))
            else:
                for (a1, b1), (a2, b2) in zip(pts, pts[1:]):
                    import math
                    L = math.hypot(a2 - a1, b2 - b1)
                    n = max(1, int(L / (2.5 * s)))
                    for i in range(0, n, 2):
                        t0, t1 = i / n, min(1, (i + 1) / n)
                        d.line([(a1 + (a2 - a1) * t0, b1 + (b2 - b1) * t0), (a1 + (a2 - a1) * t1, b1 + (b2 - b1) * t1)], fill=(228, 0, 124), width=max(1, int(0.2 * s)))
    img.save(hedef)


# ---------------------------------------------------------------- baskı künyesi (fire alanında)
# Engin'in künyesinden (Desktop/Künye.pdf) türetildi, 06.12.2026: solda We Pack logosu, sağda iki sütun etiket/değer.
# Standart değil: boş ya da gereksiz satır yazılmaz (yapıştırmasız işte birleştirme, sıvamasız işte ondüle…),
# yükseklik satır sayısına göre değişir. Logo renkli; tek renkli işte künyenin tamamı o renkte (bkz. kunye_renk).
ONDULE_KISA = 5.0          # ondüle levha kartondan en ve boyda 5'er mm kısa (Engin)
KUNYE_G = 151.1            # mm
_KUNYE_LOGO_G = 36.0       # logo hücresi
_KUNYE_SATIR = 6.2
_KUNYE_MIN_Y = 25.0
_KUNYE_LOGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sablon", "kunye_logo_renkli.svg")
_AV = "/System/Library/Fonts/Avenir Next Condensed.ttc"
_AV_DEMI = (_AV, 2)        # AvenirNextCondensed-DemiBold — etiketler
_AV_MED = (_AV, 5)         # AvenirNextCondensed-Medium — değerler
LOGO_ACIK_CMYK = (72, 0, 0, 0)       # logo açık mavisi (#03B8FF)
LOGO_KOYU_CMYK = (100, 65, 0, 30)    # logo lacivert (#004C7F)
_GEREKSIZ = {"", "-", "—", "yok", "yapıştırmasız", "yapistirmasiz", "laminasyonsuz", "selefonsuz", "kaplamasız", "kaplamasiz"}
_font_onbellek = {}


def _em_genislik(metin_, font):
    try:
        from PIL import ImageFont
        if font not in _font_onbellek:
            _font_onbellek[font] = ImageFont.truetype(font[0], 1000, index=font[1])
        return _font_onbellek[font].getlength(metin_) / 1000
    except Exception:
        return len(metin_) * 0.5


def _olcu_yaz(a, b):
    def f(v):
        return f"{v:.1f}".rstrip("0").rstrip(".")
    return f"{f(a)}*{f(b)} mm"


def _dolu(v):
    return (v or "").strip().lower() not in _GEREKSIZ


def kunye_degerleri(is_, renkler, fotolu=False):
    """Künye: (ürün adı, [(etiket, değer)]) — yalnız dolu ve işe uyan satırlar, ikişer ikişer okunacak sırada."""
    b_ = metin.baslik
    flekso = is_.get("baski_turu") == "flekso"
    cm, sp = plakalar(renkler or [], fotolu)
    renk = " + ".join(x for x in (("CMYK" if cm == set("CMYK") else "".join(h for h in "CMYK" if h in cm)),
                                  " + ".join(s["ad"].replace("PANTONE", "P").strip() for s in sp)) if x)
    olcu = karton_olcusu(is_.get("karton_ebadi") or "")
    alanlar = [("TARİH", date.today().strftime("%d.%m.%Y")), ("BIÇAK KODU", is_.get("bicak_kodu") or "")]
    if flekso:
        alanlar.append(("LEVHA", " · ".join(x for x in (dalga_yazi(is_), b_(is_.get("levha_kalitesi") or "")) if x)))
    else:
        alanlar += [("KARTON", b_(is_.get("malzeme") or "")), ("KARTON EBAT", _olcu_yaz(*olcu) if olcu else "")]
        if ondule_var(is_):
            alanlar += [("ONDÜLE", " · ".join(x for x in (dalga_yazi(is_), b_(is_.get("ondule_kalite") or "")) if x)),
                        ("ONDÜLE EBAT", _olcu_yaz(olcu[0] - ONDULE_KISA, olcu[1] - ONDULE_KISA) if olcu else "")]
    lam = ", ".join(x.strip() for x in (is_.get("laminasyon") or "").split(",") if _dolu(x))
    alanlar += [("ADET", b_(is_.get("adet") or "")), ("RENK", renk), ("LAMİNASYON", lam),
                ("BİRLEŞTİRME", b_(is_.get("birlestirme") or ""))]
    return b_(is_.get("urun") or "") or "-", [(a, v) for a, v in alanlar if _dolu(v)]


def kunye_renk(renkler, fotolu=False):
    """Künyenin basılacağı renk(ler). CMYK işte logo renkli, yazılar K100; tek renkli (ya da CMYK'sız) işte
    künyenin tamamı tek plakada — ek kalıp çıkmasın diye en koyu plaka seçilir."""
    cm, sp = plakalar(renkler or [], fotolu)
    if {"C", "M", "K"} <= cm:
        return {"mod": "renkli", "acik": list(LOGO_ACIK_CMYK), "koyu": list(LOGO_KOYU_CMYK)}
    if "K" in cm or not (cm or sp):
        return {"mod": "tek", "cmyk": [0, 0, 0, 100]}
    if sp:
        def parlaklik(r):
            h = _hex6(r["hex"])
            return 0.299 * int(h[1:3], 16) + 0.587 * int(h[3:5], 16) + 0.114 * int(h[5:7], 16)
        s = min(sp, key=parlaklik)
        return {"mod": "tek", "spot": s["ad"], "cmyk": [s.get(a) or 0 for a in "cmyk"]}
    harf = next(h for h in "CMY" if h in cm)
    return {"mod": "tek", "cmyk": [100 if h == harf else 0 for h in "CMYK"]}


def baski_kunye_svg(is_, renkler, fotolu=False):
    """Baskı dosyasının firesine konan We Pack künyesi. Döner: (svg metni, genişlik mm, yükseklik mm).
    Yazı ve çizgiler siyah çizilir, logo iki renk grubunda (logoacik / logokoyu); Illustrator kunye_renk'e göre boyar."""
    urun, alanlar = kunye_degerleri(is_, renkler, fotolu)
    G, LG = KUNYE_G, _KUNYE_LOGO_G
    satir = 1 + (len(alanlar) + 1) // 2
    R = max(_KUNYE_SATIR, _KUNYE_MIN_Y / satir)
    Y = round(R * satir, 2)
    orta = LG + (G - LG) / 2
    ince = 'stroke="#000000" stroke-width="0.2" fill="none"'
    p = [f'<rect x="0.15" y="0.15" width="{G - 0.3:.2f}" height="{Y - 0.3:.2f}" stroke="#000000" stroke-width="0.3" fill="none"/>',
         f'<line x1="{LG}" y1="0" x2="{LG}" y2="{Y}" {ince}/>']
    for i in range(1, satir):
        p.append(f'<line x1="{LG}" y1="{R * i:.2f}" x2="{G}" y2="{R * i:.2f}" {ince}/>')
    if satir > 1:
        p.append(f'<line x1="{orta:.2f}" y1="{R:.2f}" x2="{orta:.2f}" y2="{Y}" {ince}/>')
    # logo (vektör, iki renk grubu)
    try:
        with open(_KUNYE_LOGO, encoding="utf-8") as f:
            ls = f.read()
        lw, lh = (float(v) for v in re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', ls).groups())
        ic = re.search(r"<svg[^>]*>(.*)</svg>", ls, re.S).group(1)
        k = min((LG - 6) / lw, (Y - 6) / lh)
        p.append(f'<g transform="translate({(LG - lw * k) / 2:.3f} {(Y - lh * k) / 2:.3f}) scale({k:.6f})">{ic}</g>')
    except (OSError, AttributeError):
        p.append(_t(LG / 2, Y / 2 + 2, "WE PACK", 5, "ArialMT", "#000000", 'text-anchor="middle"'))

    ET, DE = 2.5, 3.7                               # etiket / değer punto (mm)

    def yazi(x, yb, s, boyut, ps, font, maks):
        sx, g = 1.0, _em_genislik(s, font) * boyut
        if g > maks:
            sx = max(0.62, maks / g)                 # önce yatay daralt, yetmezse küçült
            if g * sx > maks:
                boyut = boyut * maks / (g * sx)
        return (f'<text transform="matrix({sx:.4f} 0 0 1 {x:.2f} {yb:.2f})" x="0" y="0" font-family="{ps}" '
                f'font-size="{boyut:.3f}" fill="#000000">{html.escape(str(s))}</text>')

    def et_g(e):
        return _em_genislik(e, _AV_DEMI) * ET

    pad = 1.8
    sol_et = [a for i, (a, _) in enumerate(alanlar) if i % 2 == 0] + ["ÜRÜN ADI"]
    sag_et = [a for i, (a, _) in enumerate(alanlar) if i % 2 == 1]
    sutun = [(LG, max(et_g(e) for e in sol_et) + 2.4, orta - LG),
             (orta, (max(et_g(e) for e in sag_et) + 2.4) if sag_et else 0, G - orta)]

    def hucre(x0, et_gen, gen, sira, et, deg):
        yb = R * sira + R / 2 + DE * 0.36
        return (yazi(x0 + pad, yb, et, ET, "AvenirNextCondensed-DemiBold", _AV_DEMI, et_gen)
                + yazi(x0 + pad + et_gen, yb, deg, DE, "AvenirNextCondensed-Medium", _AV_MED, gen - et_gen - 2 * pad))

    p.append(hucre(LG, sutun[0][1], G - LG, 0, "ÜRÜN ADI", urun))
    for i, (et, deg) in enumerate(alanlar):
        x0, eg, gen = sutun[i % 2]
        p.append(hucre(x0, eg, gen, 1 + i // 2, et, deg))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{G}mm" height="{Y}mm" viewBox="0 0 {G} {Y}">'
           + "".join(p) + "</svg>")
    return svg, G, Y


_ESKI_KUNYE = re.compile(r'<g\b[^>]*\bid="[^"]*(?:k[uü]nye|baski_?bilgi)[^"]*"[^>]*>', re.I)
_G_ETIKET = re.compile(r"<g\b[^>]*?(/?)>|</g>")


def eski_kunyeyi_cikar(svg):
    """Claude'un tasarıma çizdiği künye grubunu (id'sinde 'künye' geçen <g>) çıkarır; We Pack künyesi baskı
    dosyasına sistemce eklenir, tek künye kalsın (Engin, 06.12.2026). Döner: (svg, çıkarıldı mı)."""
    cikti = False
    while True:
        m = _ESKI_KUNYE.search(svg)
        if not m:
            break
        derin, i = 1, m.end()
        while derin:
            t_ = _G_ETIKET.search(svg, i)
            if not t_:
                break
            if t_.group(0) == "</g>":
                derin -= 1
            elif not t_.group(1):
                derin += 1
            i = t_.end()
        if derin:
            break
        svg = svg[:m.start()] + svg[i:]
        cikti = True
    return svg, cikti


def kunyesiz_renkler(renkler):
    return [r for r in (renkler or []) if "künye" not in (r.get("ad") or "").lower() and "kunye" not in (r.get("ad") or "").lower()]


def kunye_yeri(geo, kw=KUNYE_G, kh=25.0, kenar=None):
    """Künye için bıçak sınır kutusu içinde, kesim hattının dışında (fire) boş yer arar; sol alta en yakın olanı seçer.
    Tasarımın taşma payı + 3 mm uzakta durur. Döner: {x, y (mm, bıçak sol üstüne göre, künyenin sol üstü), dondur, olcek, disarida}."""
    from PIL import Image, ImageDraw, ImageFilter
    G, Y = geo["genislik"], geo["yukseklik"]
    bos = geo.get("pay", 6.0) + 3.0
    B = int(bos) + 4
    W, H = int(G) + 2 * B + 2, int(Y) + 2 * B + 2
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for yo in geo["yollar"]:
        if yo["rol"] != "kesim":
            continue
        for c in bicak._noktalar(yo["d"], 10):
            if len(c) > 1:
                d.line([(x + B, y + B) for x, y in c], fill=255, width=2)
    ImageDraw.floodfill(m, (0, 0), 128)
    engel = m.point(lambda v: 0 if v == 128 else 255)          # 255: bıçağın içi ya da çizgisi
    boyut = 2 * int(round(bos)) + 1
    engel = engel.filter(ImageFilter.MaxFilter(boyut if boyut % 2 else boyut + 1))
    px = engel.load()
    x0, y0, x1, y1 = B, B, B + int(G), B + int(Y)
    gw, gh = x1 - x0, y1 - y0
    # toplam tablo (summed-area) — engelli hücre sayısı
    sat = [[0] * (gw + 1) for _ in range(gh + 1)]
    for j in range(gh):
        satir, ust, alt = 0, sat[j], sat[j + 1]
        for i in range(gw):
            satir += 1 if px[x0 + i, y0 + j] else 0
            alt[i + 1] = ust[i + 1] + satir
    en_iyi = None
    for olcek in (1.0, 0.85, 0.7):
        for dondur in (False, True):
            w, h = (kh, kw) if dondur else (kw, kh)
            w, h = int(w * olcek + 0.999), int(h * olcek + 0.999)
            if w > gw or h > gh:
                continue
            for j in range(0, gh - h + 1):
                for i in range(0, gw - w + 1):
                    if sat[j + h][i + w] - sat[j][i + w] - sat[j + h][i] + sat[j][i]:
                        continue
                    puan = i + (gh - (j + h))               # sol alta yakınlık
                    if en_iyi is None or puan < en_iyi[0]:
                        en_iyi = (puan, i, j, dondur)
            if en_iyi:
                return {"x": float(en_iyi[1]), "y": float(en_iyi[2]), "dondur": en_iyi[3], "olcek": olcek, "disarida": False}
    # bıçağın içinde yer yok: makas kenarı olmayan yan kenarın dışına, döndürülmüş
    w, h = kh, kw
    x = G + bos if kenar == "sol" else -bos - w
    return {"x": float(x), "y": float(max(0.0, Y - h)), "dondur": True, "olcek": 1.0, "disarida": True}


# ---------------------------------------------------------------- hazır tasarım: bıçak + taşma payı dışını kırp
def kirpma_maskesi(geo, pay, s=2):
    """Bıçağın içi (fire boşlukları hariç) + kesim hattından `pay` mm dışarısı = 255. Döner: (maske, B kenar mm, s px/mm).
    Maske pikseli (u, v) → mm: (u / s - B, v / s - B). Kesim hattı kapanmıyorsa (iç alan çok küçük) bıçak kutusu + pay."""
    from PIL import ImageDraw
    G, Y = geo["genislik"], geo["yukseklik"]
    B = pay + 3.0
    W, H = int((G + 2 * B) * s) + 2, int((Y + 2 * B) * s) + 2

    def px(x, y):
        return ((x + B) * s, (y + B) * s)

    cizgiler = [[px(*q) for q in c] for yo in geo["yollar"] if yo["rol"] == "kesim" for c in bicak._noktalar(yo["d"], 12) if len(c) > 1]
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for c in cizgiler:
        d.line(c, fill=255, width=3)
    ImageDraw.floodfill(m, (0, 0), 128)
    # bıçağın içindeki kapalı alanlar: pilyaj içeren ya da büyük olanlar ürün; küçük ve pilyajsızlar fire
    # (pencere, montajda parçaların arası). Firedeki eski künye, notlar da basılmasın.
    p_ = m.load()
    etiketler, e = [], 1
    adim = max(2, int(2 * s))
    for yy in range(0, H, adim):
        for xx in range(0, W, adim):
            if p_[xx, yy] == 0 and e <= 254:
                ImageDraw.floodfill(m, (xx, yy), e)
                etiketler.append(e)
                e += 1 if e != 127 else 2
    fire = set()
    if len(etiketler) > 1:
        hist = m.histogram()
        en_buyuk = max(hist[k] for k in etiketler)
        urun = {k for k in etiketler if hist[k] >= 0.25 * en_buyuk}
        for yo in geo["yollar"]:
            if yo["rol"] != "pilyaj":
                continue
            for c in bicak._noktalar(yo["d"], 12):
                for q in c:
                    u, v = px(*q)
                    if 0 <= u < W and 0 <= v < H:
                        urun.add(p_[int(u), int(v)])
        fire = set(etiketler) - urun
    m = m.point(lambda v: 0 if v == 128 or v in fire else 255)
    ic = m.histogram()[255] / float((G * s) * (Y * s) or 1)
    d = ImageDraw.Draw(m)
    if ic < 0.25:
        d.rectangle([px(-pay, -pay), px(G + pay, Y + pay)], fill=255)
        return m, B, s
    r = pay * s
    for c in cizgiler:
        d.line(c, fill=255, width=int(2 * r), joint="curve")
        for (x, y) in (c[0], c[-1]):
            d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return m, B, s


_YOL_RE = re.compile(r"[MmLlHhVvZz]|-?\d*\.?\d+(?:e-?\d+)?")


def _svg_cokgenler(d, tx=0.0, ty=0.0):
    """vtracer çokgen yolu (M/L/H/V/Z, göreli dahil) → [[(x, y), …], …]"""
    out, cur, x, y, kom, sayilar = [], [], 0.0, 0.0, "M", []
    toks = _YOL_RE.findall(d)
    i = 0
    while i < len(toks):
        t = toks[i]
        if t in "MmLlHhVvZz" and len(t) == 1:
            kom = t
            i += 1
            if kom in "Zz":
                if cur:
                    out.append(cur)
                cur = []
            continue
        if kom in "MmLl":
            a, b = float(toks[i]), float(toks[i + 1])
            i += 2
            if kom in "ml":
                x, y = x + a, y + b
            else:
                x, y = a, b
            if kom in "Mm":
                if cur:
                    out.append(cur)
                cur = []
                kom = "l" if kom == "m" else "L"
            cur.append((x + tx, y + ty))
        elif kom in "Hh":
            a = float(t); i += 1
            x = x + a if kom == "h" else a
            cur.append((x + tx, y + ty))
        elif kom in "Vv":
            a = float(t); i += 1
            y = y + a if kom == "v" else a
            cur.append((x + tx, y + ty))
        else:
            i += 1
    if cur:
        out.append(cur)
    return out


def kirpma_cokgenleri(geo, pay):
    """Kırpma maskesinin dış hatları, mm (bıçak sol üstüne göre). Illustrator'da kırpma yolu olur."""
    import tempfile
    import vtracer
    m, B, s = kirpma_maskesi(geo, pay)
    k = tempfile.mkdtemp(prefix="wepack_kirp_")
    png, svg = os.path.join(k, "m.png"), os.path.join(k, "m.svg")
    m.point(lambda v: 0 if v else 255).convert("L").save(png)
    c = vtracer.Config.bw()
    c.mode = "polygon"
    c.filter_speckle = 16
    vtracer.convert_file(png, svg, c)
    metin = open(svg, encoding="utf-8").read()
    shutil.rmtree(k, ignore_errors=True)
    cokgenler = []
    for p in re.findall(r"<path\b[^>]*>", metin):
        if re.search(r'fill="#(?:fff|ffffff|FFFFFF)"', p):
            continue
        dm = re.search(r'\sd="([^"]+)"', p)
        tm = re.search(r'translate\(([-\d.]+)[ ,]+([-\d.]+)\)', p)
        tx, ty = (float(tm.group(1)), float(tm.group(2))) if tm else (0.0, 0.0)
        for alt in (_svg_cokgenler(dm.group(1), tx, ty) if dm else []):
            if len(alt) >= 3:                  # dış hatlar + delikler (fire pencereleri); Illustrator'da çift-tek kuralıyla
                cokgenler.append([(round(u / s - B, 2), round(v / s - B, 2)) for u, v in alt])
    return cokgenler


def hazir_onizleme(png_yolu, alan_mm, geo, pay, hedef):
    """Hazır tasarım PNG'sini kırpma maskesiyle beyazlatır (baskıda olacağı gibi). alan_mm: [x, y, gen, yük] bıçak çerçevesinde."""
    img = Image.open(png_yolu).convert("RGB")
    m, B, s = kirpma_maskesi(geo, pay)
    x, y, w, h = alan_mm
    kutu = (int(round((x + B) * s)), int(round((y + B) * s)), int(round((x + w + B) * s)), int(round((y + h + B) * s)))
    tuval = Image.new("L", (kutu[2] - kutu[0], kutu[3] - kutu[1]), 0)
    tuval.paste(m, (-kutu[0], -kutu[1]))
    tuval = tuval.resize(img.size, Image.BILINEAR)
    beyaz = Image.new("RGB", img.size, (255, 255, 255))
    Image.composite(img, beyaz, tuval).save(hedef)
