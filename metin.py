"""We Pack yazım standardı: girilen verilerde her kelimenin ilk harfi büyük (Türkçe kurallarıyla)."""
import re

BIRIMLER = {"mm", "cm", "m", "g", "gr", "kg", "mg", "ml", "cl", "lt", "l", "mic", "mikron"}
KISALTMALAR = {"UV", "PAP", "CMYK", "RGB", "PET", "PP", "PE", "PVC", "EAN", "QR", "LDPE", "HDPE", "FSC", "TSE", "ISO", "AŞ", "LLC", "GMBH", "BV", "USA", "UK", "AB",
               "BC", "CB", "EB", "BE", "EE", "BB", "CC", "CE", "EC", "EF", "FE"}  # çift dalga kodları


def tr_kucuk(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


def tr_buyuk(s):
    return s.replace("i", "İ").replace("ı", "I").upper()


def _kelime(k):
    if not k:
        return k
    return tr_buyuk(k[0]) + tr_kucuk(k[1:])


def baslik(s):
    """'SIRDEM 200 GR ÇAY KUTUSU' → 'Sırdem 200 gr Çay Kutusu'; 'uv lak' → 'UV Lak'; 'a.ş.' → 'A.Ş.'"""
    if not s:
        return s
    parcalar = re.split(r"(\s+)", s.strip())
    out = []
    onceki_sayi = False
    for p in parcalar:
        if not p or p.isspace():
            out.append(p)
            continue
        cekirdek = p.strip(".,;:()")
        if onceki_sayi and p in ("x", "X", "*", "×"):
            out.append("×")                                # 115 × 75 × 110 mm
            continue                                       # sonraki sayı için onceki_sayi korunur
        if any(ch.isdigit() for ch in p):
            out.append(p)                                  # kod, ölçü, gramaj: olduğu gibi
        elif onceki_sayi and tr_kucuk(cekirdek) in BIRIMLER:
            out.append(tr_kucuk(p))                        # 200 gr, 110 mm
        elif tr_buyuk(cekirdek).replace(".", "") in KISALTMALAR:
            out.append(tr_buyuk(p))                        # UV, PAP, A.Ş.
        elif re.fullmatch(r"(?:[^\W\d_]\.)+", p):
            out.append(tr_buyuk(p))                        # A.Ş. gibi noktalı kısaltma
        elif len(cekirdek) == 1 and cekirdek.isalpha() and cekirdek.isupper():
            out.append(p)                                  # Pantone 287 C, K harfi
        else:
            out.append(re.sub(r"[^\W\d_]+", lambda m: _kelime(m.group(0)) if m.start() == 0 or p[m.start() - 1] in "-/(" else tr_kucuk(m.group(0)), p))
        onceki_sayi = bool(re.search(r"\d$", p))
    return "".join(out)


if __name__ == "__main__":
    for t in ["SIRDEM 200 GR ÇAY KUTUSU", "sırdem gıda san. ve tic. a.ş.", "350 g krome karton", "uv lak", "115 × 75 × 110 MM",
              "pantone 287 C + siyah", "şok'a özel", "mr. waffle altıgen yılbaşı kutusu", "MAT SELEFON", "e-ticaret / kargo kutusu"]:
        print(f"{t!r:45} → {baslik(t)!r}")
