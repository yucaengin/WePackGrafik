"""GS1 barkodları (EAN-13, EAN-8, ITF-14) — vektör SVG, mm.

Kurallar (GS1 UK "Barcoding – getting it right", GS1 General Specifications):
- EAN-13 %100: modül (X) 0,33 mm, 95 modül + sessiz alan sol 11 / sağ 7 → 37,29 mm; çubuk 22,85 mm, kılavuz çubuklar 5X uzun,
  okunur yazıyla toplam 25,93 mm. Ölçek %80–200 (mümkünse %80–120). Koli (oluklu) üstüne doğrudan baskıda en az %150.
- EAN-8 %100: 67 modül + 7/7 sessiz alan → 26,73 mm; çubuk 18,23 mm.
- ITF-14: X %100'de 1,016 mm, kalın/ince 2,5:1, sessiz alan 10X, çubuk yüksekliği 32 mm, çerçeve çubuğu (bearer) 4,83 mm.
  Oluklu levhaya doğrudan baskıda X ≥ 0,635 mm (%62,5–100).
- Çubuklar koyu tek renk (siyah, lacivert, koyu yeşil), zemin açık; kırmızı/turuncu/sarı çubuk okunmaz (tarayıcı kırmızı ışık).
"""
import html
import re

L_KOD = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
G_KOD = ["0100111", "0110011", "0011011", "0100001", "0011101", "0111001", "0000101", "0010001", "0001001", "0010111"]
R_KOD = ["1110010", "1100110", "1101100", "1000010", "1011100", "1001110", "1010000", "1000100", "1001000", "1110100"]
PARITE = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]
ITF_KOD = ["nnwwn", "wnnnw", "nwnnw", "wwnnn", "nnwnw", "wnwnn", "nwwnn", "nnnww", "wnnwn", "nwnwn"]

YER_ID = "barkod-yeri"
YER_RE = re.compile(r'<rect\b[^>]*\bid="barkod-yeri"[^>]*?(?:/>|>\s*</rect>)')
URETILMIS_RE = re.compile(r'<!--barkod:[^>]*-->.*?<!--/barkod-->', re.S)
ATTR_RE = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')
YAZI_FONT = "HelveticaNeue"


class BarkodHatasi(ValueError):
    pass


def kontrol_rakami(govde):
    """GS1 kontrol rakamı (sağdan 3,1,3,1… ağırlık)."""
    t = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(govde)))
    return str((10 - t % 10) % 10)


def coz(numara):
    """Numarayı temizler, türünü ve doğruluğunu bulur. Döner: (tür, rakamlar). Tür: EAN13 | EAN8 | ITF14."""
    n = re.sub(r"[\s\-.]", "", str(numara or ""))
    if not n:
        raise BarkodHatasi("Barkod numarası boş.")
    if not n.isdigit():
        raise BarkodHatasi(f"Barkod numarası yalnız rakam olmalı: {numara}")
    if len(n) == 12:            # UPC-A: başına 0 eklenince aynı sembol EAN-13 olarak basılır
        n = "0" + n
    if len(n) not in (8, 13, 14):
        raise BarkodHatasi(f"Barkod {len(n)} haneli; EAN-13 (13), EAN-8 (8), UPC-A (12) ya da ITF-14 (14) olmalı.")
    if kontrol_rakami(n[:-1]) != n[-1]:
        raise BarkodHatasi(f"Barkod numarası hatalı: son hane (kontrol rakamı) {kontrol_rakami(n[:-1])} olmalı, {n[-1]} yazılmış.")
    return {8: "EAN8", 13: "EAN13", 14: "ITF14"}[len(n)], n


# ölçüler %100 (mm): modül, sessiz sol/sağ (modül), çubuk yüksekliği, toplam yükseklik (okunur yazı dahil)
OLCU = {
    "EAN13": {"x": 0.33, "ssol": 11, "ssag": 7, "modul": 95, "cubuk": 22.85, "toplam": 25.93},
    "EAN8": {"x": 0.33, "ssol": 7, "ssag": 7, "modul": 67, "cubuk": 18.23, "toplam": 21.31},
}
ITF_X100 = 1.016
ITF_ORAN = 2.5
ITF_CUBUK = 32.0
ITF_BEARER100 = 4.83


def nominal(tur):
    """%100'de (genişlik, yükseklik) mm — sessiz alan ve okunur yazı dahil (ITF-14'te çerçeve dahil)."""
    if tur == "ITF14":
        X = ITF_X100
        cubuk_gen = (4 + 14 * (2 * ITF_ORAN + 3) + (ITF_ORAN + 2)) * X
        return cubuk_gen + 20 * X + 2 * ITF_BEARER100, ITF_CUBUK + 2 * ITF_BEARER100 + 5.5
    o = OLCU[tur]
    return (o["modul"] + o["ssol"] + o["ssag"]) * o["x"], o["toplam"]


def boyut(tur, olcek):
    """Belirli ölçekte gerçek (genişlik, yükseklik) mm — ITF-14'te çubuk yüksekliği ölçekle değişmez (32 mm)."""
    if tur == "ITF14":
        X = ITF_X100 * olcek
        B = max(2 * X, ITF_BEARER100 * olcek)
        cubuk_gen = (4 + 14 * (2 * ITF_ORAN + 3) + (ITF_ORAN + 2)) * X
        return cubuk_gen + 20 * X + 2 * B, ITF_CUBUK + 2 * B + 3.2 * max(olcek, 0.8) + 2.0
    W, H = nominal(tur)
    return W * olcek, H * olcek


def sigan_olcek(tur, w, h, en_az, en_cok):
    """w×h alana sığan en büyük ölçek (en_cok'u aşmaz); hiç sığmıyorsa None."""
    o = en_cok
    while o >= en_az - 1e-9:
        bw, bh = boyut(tur, o)
        if bw <= w + 0.01 and bh <= h + 0.01:
            return o
        o = round(o - 0.005, 4)
    return None


def olcek_araligi(tur, flekso):
    """(en az, en çok) ölçek. Ofsette hedef %100 (yer darsa %80'e kadar küçülür); kolide EAN %150–200; ITF-14 %62,5–100."""
    if tur == "ITF14":
        return 0.625, 1.0
    if flekso:                       # oluklu koli üstüne doğrudan: EAN en az %150
        return 1.5, 2.0
    return 0.8, 1.0


def _ean_desen(tur, n):
    if tur == "EAN13":
        p = PARITE[int(n[0])]
        sol = "".join((L_KOD if p[i] == "L" else G_KOD)[int(c)] for i, c in enumerate(n[1:7]))
        sag = "".join(R_KOD[int(c)] for c in n[7:13])
    else:
        sol = "".join(L_KOD[int(c)] for c in n[0:4])
        sag = "".join(R_KOD[int(c)] for c in n[4:8])
    desen = "101" + sol + "01010" + sag + "101"
    uzun = set(range(0, 3)) | set(range(3 + len(sol), 3 + len(sol) + 5)) | set(range(len(desen) - 3, len(desen)))
    return desen, uzun


def _dikdortgenler(desen, uzun, x0, X, kisa, uzun_boy):
    """Bitişik 1'leri tek dikdörtgen yapar."""
    out, i = [], 0
    while i < len(desen):
        if desen[i] == "1":
            j = i
            while j < len(desen) and desen[j] == "1":
                j += 1
            boy = uzun_boy if any(k in uzun for k in range(i, j)) else kisa
            out.append((x0 + i * X, j - i, boy))
            i = j
        else:
            i += 1
    return out


def svg_grubu(tur, n, olcek, renk_hex, zemin_hex="#ffffff"):
    """(svg, genişlik, yükseklik) — sol üst (0,0). Zemin: sessiz alanı da kapsayan kağıt (mürekkepsiz) dikdörtgen."""
    W, H = nominal(tur)
    W, H = W * olcek, H * olcek
    p = []
    if tur == "ITF14":
        X = ITF_X100 * olcek
        B = max(2 * X, ITF_BEARER100 * olcek)
        cubuk_h = ITF_CUBUK
        W, H = boyut(tur, olcek)
        yazi_b = 3.2 * max(olcek, 0.8)
        p.append(f'<rect x="0" y="0" width="{W:.3f}" height="{H:.3f}" fill="{zemin_hex}"/>')
        # çerçeve çubukları (bearer): dört kenar
        p.append(f'<rect x="0" y="0" width="{W:.3f}" height="{B:.3f}" fill="{renk_hex}"/>')
        p.append(f'<rect x="0" y="{B + cubuk_h:.3f}" width="{W:.3f}" height="{B:.3f}" fill="{renk_hex}"/>')
        p.append(f'<rect x="0" y="0" width="{B:.3f}" height="{cubuk_h + 2 * B:.3f}" fill="{renk_hex}"/>')
        p.append(f'<rect x="{W - B:.3f}" y="0" width="{B:.3f}" height="{cubuk_h + 2 * B:.3f}" fill="{renk_hex}"/>')
        elemanlar = [("b", 1), ("s", 1), ("b", 1), ("s", 1)]
        for i in range(0, 14, 2):
            a, b = ITF_KOD[int(n[i])], ITF_KOD[int(n[i + 1])]
            for k in range(5):
                elemanlar.append(("b", ITF_ORAN if a[k] == "w" else 1))
                elemanlar.append(("s", ITF_ORAN if b[k] == "w" else 1))
        elemanlar += [("b", ITF_ORAN), ("s", 1), ("b", 1)]
        x = B + 10 * X
        for tip, gen in elemanlar:
            g = gen * X
            if tip == "b":
                p.append(f'<rect x="{x:.3f}" y="{B:.3f}" width="{g:.3f}" height="{cubuk_h:.3f}" fill="{renk_hex}"/>')
            x += g
        yazi = f"{n[0]} {n[1:3]} {n[3:8]} {n[8:13]} {n[13]}"
        p.append(f'<text x="{W / 2:.3f}" y="{cubuk_h + 2 * B + yazi_b + 0.6:.3f}" font-family="{YAZI_FONT}" font-size="{yazi_b:.2f}" '
                 f'fill="{renk_hex}" text-anchor="middle">{yazi}</text>')
        return "".join(p), W, H
    o = OLCU[tur]
    X = o["x"] * olcek
    kisa, uzun_boy = o["cubuk"] * olcek, (o["cubuk"] + 5 * o["x"]) * olcek
    desen, uzun = _ean_desen(tur, n)
    x0 = o["ssol"] * X
    p.append(f'<rect x="0" y="0" width="{W:.3f}" height="{H:.3f}" fill="{zemin_hex}"/>')
    for x, m, boy in _dikdortgenler(desen, uzun, x0, X, kisa, uzun_boy):
        p.append(f'<rect x="{x:.3f}" y="0" width="{m * X:.3f}" height="{boy:.3f}" fill="{renk_hex}"/>')
    fb = 2.75 * olcek               # okunur yazı (≈ 8X)
    yb = H - 0.25 * olcek           # taban çizgisi
    yz = lambda x, s, anc="middle": (f'<text x="{x:.3f}" y="{yb:.3f}" font-family="{YAZI_FONT}" font-size="{fb:.2f}" '
                                     f'fill="{renk_hex}" text-anchor="{anc}">{s}</text>')
    yarim = 6 if tur == "EAN13" else 4
    sol_r, sag_r = (n[1:7], n[7:13]) if tur == "EAN13" else (n[0:4], n[4:8])
    for i, c in enumerate(sol_r):          # her rakam kendi 7 modülünün ortasında
        p.append(yz(x0 + (3 + 7 * i + 3.5) * X, c))
    for i, c in enumerate(sag_r):
        p.append(yz(x0 + (3 + 7 * yarim + 5 + 7 * i + 3.5) * X, c))
    if tur == "EAN13":
        p.append(yz(x0 - 1.5 * X, n[0], "end"))
        p.append(yz(x0 + 97 * X, "&gt;", "start"))   # sağ sessiz alan işareti
    return "".join(p), W, H


def _koyuluk(hex_):
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return r, 0.299 * r + 0.587 * g + 0.114 * b


def renk_sec(renkler, flekso):
    """Çubuk rengi. Ofsette K100 (yoksa eklenir); fleksoda listeden kırmızı ışıkta en koyu görünen renk.
    Döner: (hex, eklenecek renk ya da None, uyarı ya da None)."""
    kullanilan = {r["hex"].lower() for r in renkler}
    k100 = next((r for r in renkler if r["tip"] == "cmyk" and (r["c"], r["m"], r["y"]) == (0, 0, 0) and r["k"] >= 99.5), None)
    if not flekso:
        if k100:
            return k100["hex"].lower(), None, None
        for h in ("#1a1a1a", "#1b1b1b", "#1c1c1c", "#1d1d1d", "#1e1e1e"):
            if h not in kullanilan:
                return h, {"hex": h, "ad": "Black", "tip": "cmyk", "c": 0, "m": 0, "y": 0, "k": 100}, None
    adaylar = [r for r in renkler if not (r["tip"] == "cmyk" and r["c"] == r["m"] == r["y"] == r["k"] == 0)]
    if k100:
        return k100["hex"].lower(), None, None
    if not adaylar:
        h = "#1a1a1a" if "#1a1a1a" not in kullanilan else "#1b1b1b"
        return h, {"hex": h, "ad": "Black", "tip": "cmyk", "c": 0, "m": 0, "y": 0, "k": 100}, \
            "Barkod için siyah eklendi; flekso renk sayısını kontrol edin."
    en = min(adaylar, key=lambda r: (_koyuluk(r["hex"])[0], _koyuluk(r["hex"])[1]))
    uyari = None
    if _koyuluk(en["hex"])[0] > 100 or _koyuluk(en["hex"])[1] > 110:
        uyari = (f"Barkod için uygun koyu renk yok; '{en['ad']}' kullanıldı ve okunmayabilir. "
                 "Çubuklar siyah, lacivert ya da koyu yeşil olmalı (kırmızı, turuncu, sarı okunmaz).")
    return en["hex"].lower(), None, uyari


def yer_bilgisi(svg):
    """Claude'un ayırdığı barkod yeri: {x, y, w, h, transform} ya da None."""
    m = YER_RE.search(svg)
    if not m:
        return None
    a = dict(ATTR_RE.findall(m.group(0)))
    try:
        return {"x": float(a.get("x", 0)), "y": float(a.get("y", 0)), "w": float(a["width"]), "h": float(a["height"]),
                "transform": a.get("transform", "")}
    except (KeyError, ValueError):
        return None


def engel(svg, numara):
    """Barkod numarası girilmiş işte baskı dosyasını durduracak sorun. Döner: None ya da (tür, mesaj);
    tür "hatali" (kontrol rakamı/uzunluk) ya da "yer_yok" (tasarımda barkod yeri yok, barkod hiç basılmazdı)."""
    if not str(numara or "").strip():
        return None
    try:
        coz(numara)
    except BarkodHatasi as e:
        return "hatali", f"{e} Barkod düzeltilmeden (Bilgiler › Barkod) baskı dosyası alınmaz."
    if not YER_RE.search(svg) and not URETILMIS_RE.search(svg):
        return "yer_yok", ("Barkod numarası girili ama tasarımda barkod yeri yok; barkod basılmazdı. "
                           "Claude'dan barkod yeri ayırmasını isteyin ya da barkodu Bilgiler'den kaldırın.")
    return None


def uygula(svg, numara, renkler, flekso):
    """Barkod yerini (rect id="barkod-yeri") gerçek barkodla değiştirir.
    Döner: (svg, renkler, uyarılar, barkod {tür, x, y, w, h, transform} ya da None).
    Numara yoksa yerine kesikli çerçeveli "BARKOD" yer tutucu çizilir."""
    uyarilar = []
    yer = yer_bilgisi(svg)
    if not yer:
        sorun = engel(svg, numara)
        return svg, renkler, ([sorun[1]] if sorun else uyarilar), None
    renkler = list(renkler)
    renk, ek, u = renk_sec(renkler, flekso)
    if ek:
        renkler.append(ek)
    if not any(r["hex"].lower() == "#ffffff" for r in renkler):
        renkler.append({"hex": "#ffffff", "ad": "Kağıt", "tip": "cmyk", "c": 0, "m": 0, "y": 0, "k": 0})
    tr = f' transform="{html.escape(yer["transform"], quote=True)}"' if yer["transform"] else ""
    x, y, w, h = yer["x"], yer["y"], yer["w"], yer["h"]
    if not str(numara or "").strip():
        tutucu = (f'<g id="barkodtutucu"{tr}><rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="#ffffff" '
                  f'stroke="{renk}" stroke-width="0.3" stroke-dasharray="1.2 0.8"/>'
                  f'<text x="{x + w / 2:.2f}" y="{y + h / 2 + 1.2:.2f}" font-family="{YAZI_FONT}" font-size="3.4" fill="{renk}" '
                  f'text-anchor="middle">BARKOD</text></g>')
        return YER_RE.sub(lambda _m: tutucu, svg, count=1), renkler, ["Barkod numarası girilmedi; yer tutucu basılır (Bilgiler › Barkod)."], None
    try:
        tur, n = coz(numara)
    except BarkodHatasi as e:
        return svg, renkler, [str(e)], None
    if u:
        uyarilar.append(u)
    en_az, en_cok = olcek_araligi(tur, flekso)
    olcek = sigan_olcek(tur, w, h, en_az, en_cok)
    if olcek is None:
        bw, bh = boyut(tur, en_az)
        uyarilar.append(f"Barkod için ayrılan yer ({w:.0f}×{h:.0f} mm) küçük; barkod en küçük izinli boyda (%{en_az * 100:.1f}, "
                        f"{bw:.0f}×{bh:.0f} mm) kuruldu, taşmadığını kontrol edin.")
        olcek = en_az
    ic, gw, gh = svg_grubu(tur, n, olcek, renk)
    ox, oy = x + (w - gw) / 2, y + (h - gh) / 2
    grup = (f'<!--barkod:{tur}:{n}--><g id="barkod"{tr}><g transform="translate({ox:.3f} {oy:.3f})">{ic}</g></g><!--/barkod-->')
    ad = {"EAN13": "EAN-13", "EAN8": "EAN-8", "ITF14": "ITF-14"}[tur]
    uyarilar.append(f"Barkod {ad} {n} %{olcek * 100:.0f} boyda ({gw:.1f}×{gh:.1f} mm) çizildi.")
    return (YER_RE.sub(lambda _m: grup, svg, count=1), renkler, uyarilar,
            {"tur": tur, "x": ox, "y": oy, "w": gw, "h": gh, "transform": yer["transform"]})


def claude_icin(numara, flekso):
    """Claude'a barkod yeri için verilecek bilgi metni."""
    if not str(numara or "").strip():
        return ("Barkod numarası verilmedi: yine de barkod yerini ayır (EAN-13 için yaklaşık 38×26 mm); sistem yer tutucu çizer.")
    try:
        tur, n = coz(numara)
    except BarkodHatasi as e:
        return f"Barkod numarası hatalı ({e}); yine de EAN-13 için yaklaşık 38×26 mm yer ayır."
    en_az, en_cok = olcek_araligi(tur, flekso)
    W, H = boyut(tur, en_az if flekso else en_cok)
    W0, H0 = boyut(tur, en_az)
    ad = {"EAN13": "EAN-13", "EAN8": "EAN-8", "ITF14": "ITF-14"}[tur]
    return (f"Barkod: {ad} {n}. Sistem gerçek barkodu çizer; sen yalnız yerini ayır: "
            f'<rect id="{YER_ID}" x=".." y=".." width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/> '
            f"(en az {W0:.1f}×{H0:.1f} mm; sessiz alanlar dahil).")
