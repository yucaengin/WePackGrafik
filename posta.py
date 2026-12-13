"""grafik@ posta kutusunu yalnız okur (IMAP, salt-okunur): e-postaları ve eklerini getirir.

Posta kutusunda hiçbir şeyi değiştirmez: okundu işareti koymaz (BODY.PEEK), silmez, taşımaz.
"""
import email
import email.policy
import html
import imaplib
import os
import re
import subprocess
import unicodedata
from datetime import datetime, timedelta
from email.utils import getaddresses, parsedate_to_datetime

ILK_GUN = 30            # ilk eşitlemede geriye kaç gün
EN_BUYUK = 40 * 1024 * 1024   # bundan büyük e-postalar indirilmez
IMZA_SINIRI = 15 * 1024       # bundan küçük satır içi görseller imza/simge sayılır


class PostaHatasi(Exception):
    pass


def _nfc(s):
    return unicodedata.normalize("NFC", s or "")


def baglan(sunucu, port, kullanici, sifre):
    if not (sunucu and kullanici and sifre):
        raise PostaHatasi("E-posta ayarları eksik. Ayarlar › E-posta bölümünü doldurun.")
    try:
        m = imaplib.IMAP4_SSL(sunucu, int(port or 993), timeout=40)
    except OSError as e:
        raise PostaHatasi(f"E-posta sunucusuna bağlanılamadı ({sunucu}): {e}")
    try:
        m.login(kullanici, sifre)
    except imaplib.IMAP4.error:
        raise PostaHatasi("E-posta kullanıcı adı ya da şifresi kabul edilmedi.")
    return m


def dene(sunucu, port, kullanici, sifre):
    m = baglan(sunucu, port, kullanici, sifre)
    try:
        t, d = m.select("INBOX", readonly=True)
        if t != "OK":
            raise PostaHatasi("Gelen kutusu açılamadı.")
        return int(d[0] or 0)
    finally:
        _kapat(m)


def _kapat(m):
    try:
        m.logout()
    except Exception:
        pass


def yeni_uidler(m, uidvalidity_onceki, son_uid):
    """Gelen kutusunu salt-okunur açar; işlenecek UID'leri döndürür: (uidvalidity, [uid...])."""
    t, _ = m.select("INBOX", readonly=True)
    if t != "OK":
        raise PostaHatasi("Gelen kutusu açılamadı.")
    t, d = m.response("UIDVALIDITY")
    uidv = int(d[0]) if d and d[0] else 0
    if uidv and uidv == uidvalidity_onceki and son_uid:
        t, d = m.uid("SEARCH", None, f"UID {int(son_uid) + 1}:*")
    else:
        tarih = (datetime.now() - timedelta(days=ILK_GUN)).strftime("%d-%b-%Y")
        t, d = m.uid("SEARCH", None, "SINCE", tarih)
    if t != "OK":
        raise PostaHatasi("Gelen kutusunda arama yapılamadı.")
    uidler = [int(x) for x in (d[0] or b"").split()]
    if uidv == uidvalidity_onceki and son_uid:
        uidler = [u for u in uidler if u > int(son_uid)]   # "N:*" en son e-postayı her zaman döndürür
    return uidv, sorted(uidler)


def getir(m, uid):
    """Bir e-postanın ham baytlarını okundu işareti koymadan getirir; çok büyükse None."""
    t, d = m.uid("FETCH", str(uid), "(RFC822.SIZE)")
    if t != "OK" or not d or d[0] is None:
        return None
    boy = re.search(rb"RFC822\.SIZE (\d+)", d[0] if isinstance(d[0], bytes) else d[0][0])
    if boy and int(boy.group(1)) > EN_BUYUK:
        return b""
    t, d = m.uid("FETCH", str(uid), "(BODY.PEEK[])")
    if t != "OK":
        return None
    for parca in d:
        if isinstance(parca, tuple) and len(parca) >= 2:
            return parca[1]
    return None


def _html_metin(h):
    h = re.sub(r"(?is)<(script|style|head)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>", "\n", h)
    h = re.sub(r"(?s)<[^>]+>", " ", h)
    h = html.unescape(h)
    h = re.sub(r"[ \t ]+", " ", h)
    return re.sub(r"\n\s*\n+", "\n\n", h).strip()


def guvenli_ad(s, uzunluk=100):
    s = _nfc(s)
    s = re.sub(r'[\\/:*?"<>|\n\r\t\x00]+', " ", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s[:uzunluk] or "ek"


def coz(ham):
    """Ham e-postayı çözer: başlıklar, düz metin ve ekler (bayt olarak)."""
    msg = email.message_from_bytes(ham, policy=email.policy.default)
    gonderen = getaddresses([str(msg.get("From", ""))])
    ad, adres = gonderen[0] if gonderen else ("", "")
    try:
        tarih = parsedate_to_datetime(str(msg.get("Date"))).astimezone().strftime("%Y-%m-%d %H:%M")
    except Exception:
        tarih = datetime.now().strftime("%Y-%m-%d %H:%M")
    duz, htm, ekler = [], [], []
    for parca in msg.walk():
        if parca.is_multipart():
            continue
        tur = parca.get_content_type()
        yer = (parca.get_content_disposition() or "").lower()
        dosya = parca.get_filename()
        if not dosya and yer != "attachment" and tur in ("text/plain", "text/html"):
            try:
                icerik = parca.get_content()
            except Exception:
                icerik = (parca.get_payload(decode=True) or b"").decode("utf-8", "replace")
            (duz if tur == "text/plain" else htm).append(str(icerik))
            continue
        if tur.startswith("multipart/") or tur == "message/delivery-status":
            continue
        veri = parca.get_payload(decode=True) or b""
        if not veri:
            continue
        if not dosya:
            uz = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif", "application/pdf": ".pdf"}.get(tur, "")
            if not uz:
                continue
            dosya = f"ek{len(ekler) + 1}{uz}"
        imza = bool(parca.get("Content-ID")) and yer != "attachment" and tur.startswith("image/") and len(veri) < IMZA_SINIRI * 4
        if tur.startswith("image/") and len(veri) < IMZA_SINIRI:
            imza = True
        ekler.append({"ad": guvenli_ad(_nfc(str(dosya))), "tur": tur, "boyut": len(veri), "imza": imza, "veri": veri})
    metin = "\n".join(duz).strip() or _html_metin("\n".join(htm))
    return {
        "mesaj_id": str(msg.get("Message-ID", "")).strip(),
        "gonderen_ad": _nfc(ad), "gonderen": (adres or "").lower(),
        "konu": _nfc(str(msg.get("Subject", "")).strip()) or "(konusuz)",
        "tarih": tarih, "metin": _nfc(metin)[:60000], "ekler": ekler,
    }


def onizleme_uret(yol, hedef_png, en=600):
    """Ek dosyanın küçük önizlemesi: görseller Pillow ile, PDF/AI/EPS macOS Quick Look ile."""
    uz = os.path.splitext(yol)[1].lower()
    try:
        if uz in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".psd"):
            from PIL import Image
            img = Image.open(yol)
            img.thumbnail((en, en))
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA")
            img.save(hedef_png, "PNG")
            return True
        if uz in (".pdf", ".ai", ".eps", ".svg"):
            k = os.path.dirname(hedef_png)
            subprocess.run(["qlmanage", "-t", "-s", str(en), "-o", k, yol], capture_output=True, timeout=40)
            uret = os.path.join(k, os.path.basename(yol) + ".png")
            if os.path.exists(uret):
                os.replace(uret, hedef_png)
                return True
    except Exception:
        pass
    return False
