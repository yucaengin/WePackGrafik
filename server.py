#!/usr/bin/env python3
"""WePack Grafik — yerel sunucu (yalnız 127.0.0.1).

Grafik işleri: bıçak izi + malzemeler → Claude tasarımı → Illustrator'da baskı dosyası ve müşteri onay PDF'i.
Veriler veri/grafik.db ve veri/isler/<id>/ altında; çıktılar MÜŞTERİ VERİLERİ/GRAFİK ÇALIŞMALARI/<bölge>/<müşteri>/.
"""
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
import unicodedata
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from PIL import Image

KLASOR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KLASOR)
import ai  # noqa: E402
import barkod  # noqa: E402
import bicak  # noqa: E402
import illustrator  # noqa: E402
import metin  # noqa: E402
import posta  # noqa: E402
import tasarim  # noqa: E402
import yerlesim  # noqa: E402

VERI = os.environ.get("GRAFIK_VERI") or os.path.join(KLASOR, "veri")
DB_YOLU = os.path.join(VERI, "grafik.db")
ISLER = os.path.join(VERI, "isler")
STATIK = os.path.join(KLASOR, "static")
MUSTERI_VERILERI = os.path.expanduser("~/Desktop/MÜŞTERİ VERİLERİ")
GRAFIK_KOK = os.environ.get("GRAFIK_CIKTI") or os.path.join(MUSTERI_VERILERI, "GRAFİK ÇALIŞMALARI")
BICAK_KOK = os.path.join(MUSTERI_VERILERI, "BIÇAK İZLERİ")
YEDEK = os.environ.get("GRAFIK_YEDEK") or os.path.expanduser("~/WePack Yedekleri/Grafik")
PORT = int(os.environ.get("GRAFIK_PORT", "8770"))
LOGO = os.path.join(STATIK, "logo.png")

VEKTOR_UZANTI = {".ai", ".eps", ".pdf", ".svg"}
RESIM_UZANTI = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".gif", ".webp", ".bmp", ".psd"}

TURLER = {
    ".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml",
    ".gif": "image/gif", ".webp": "image/webp", ".pdf": "application/pdf",
}

KILIT = threading.Lock()


def nfc(s):
    return unicodedata.normalize("NFC", s or "")


# ---------------------------------------------------------------- veritabanı

def baglan():
    db = sqlite3.connect(DB_YOLU, timeout=30)
    db.row_factory = sqlite3.Row
    return db


def kur():
    os.makedirs(ISLER, exist_ok=True)
    with baglan() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS isler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                musteri TEXT NOT NULL DEFAULT '',
                bolge TEXT NOT NULL DEFAULT 'Yurtiçi',
                urun TEXT NOT NULL DEFAULT '',
                bicak_kodu TEXT NOT NULL DEFAULT '',
                ebat TEXT NOT NULL DEFAULT '',
                baski_turu TEXT NOT NULL DEFAULT 'ofset',
                renk_sayisi INTEGER,
                renk_notu TEXT NOT NULL DEFAULT '',
                malzeme TEXT NOT NULL DEFAULT '',
                laminasyon TEXT NOT NULL DEFAULT '',
                kapsam TEXT NOT NULL DEFAULT 'yerlesim',
                aciklama TEXT NOT NULL DEFAULT '',
                durum TEXT NOT NULL DEFAULT 'taslak',
                bicak TEXT,
                onaylanan_surum INTEGER,
                onay_tarihi TEXT,
                olusturma TEXT NOT NULL,
                guncelleme TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS varliklar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                is_id INTEGER NOT NULL REFERENCES isler(id),
                tur TEXT NOT NULL,
                ad TEXT NOT NULL,
                dosya TEXT,
                vektor TEXT,
                onizleme TEXT,
                metin TEXT,
                aciklama TEXT NOT NULL DEFAULT '',
                kaynak TEXT NOT NULL DEFAULT 'yuklendi',
                bilgi TEXT,
                silindi INTEGER NOT NULL DEFAULT 0,
                olusturma TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS surumler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                is_id INTEGER NOT NULL REFERENCES isler(id),
                no INTEGER NOT NULL,
                istek TEXT NOT NULL DEFAULT '',
                temel_no INTEGER,
                svg TEXT NOT NULL,
                renkler TEXT NOT NULL,
                tekrar TEXT NOT NULL DEFAULT '[]',
                aciklama TEXT NOT NULL DEFAULT '',
                uyarilar TEXT NOT NULL DEFAULT '[]',
                kullanim TEXT,
                olusturma TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ciktilar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                is_id INTEGER NOT NULL REFERENCES isler(id),
                surum_no INTEGER NOT NULL,
                onay_no INTEGER NOT NULL,
                ai TEXT, baski_pdf TEXT, onay_pdf TEXT, onay_png TEXT, baski_png TEXT,
                uyarilar TEXT NOT NULL DEFAULT '[]',
                olusturma TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ayarlar (anahtar TEXT PRIMARY KEY, deger TEXT);
            CREATE TABLE IF NOT EXISTS eposta (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uidvalidity INTEGER NOT NULL,
                uid INTEGER NOT NULL,
                mesaj_id TEXT NOT NULL DEFAULT '',
                gonderen_ad TEXT NOT NULL DEFAULT '',
                gonderen TEXT NOT NULL DEFAULT '',
                konu TEXT NOT NULL DEFAULT '',
                tarih TEXT NOT NULL DEFAULT '',
                metin TEXT NOT NULL DEFAULT '',
                ekler TEXT NOT NULL DEFAULT '[]',
                durum TEXT NOT NULL DEFAULT 'yeni',
                is_id INTEGER,
                notlar TEXT,
                eklenme TEXT NOT NULL,
                UNIQUE(uidvalidity, uid)
            );
            """
        )
        kolonlar = {r[1] for r in db.execute("PRAGMA table_info(ciktilar)")}
        if "musteri_notu" not in kolonlar:
            db.execute("ALTER TABLE ciktilar ADD COLUMN musteri_notu TEXT NOT NULL DEFAULT ''")
        is_kolon = {r[1] for r in db.execute("PRAGMA table_info(isler)")}
        if "sivama" not in is_kolon:
            db.execute("ALTER TABLE isler ADD COLUMN sivama INTEGER NOT NULL DEFAULT 0")
        if "karton_ebadi" not in is_kolon:
            db.execute("ALTER TABLE isler ADD COLUMN karton_ebadi TEXT NOT NULL DEFAULT ''")
        if "makas_elle" not in is_kolon:
            db.execute("ALTER TABLE isler ADD COLUMN makas_elle REAL")
        if "ondule" not in is_kolon:
            # "malzeme" sütunu artık Karton'u tutar; sıvamalı/flekso işlerde oluklu levha ayrı: Ondüle
            db.execute("ALTER TABLE isler ADD COLUMN ondule TEXT NOT NULL DEFAULT ''")
        if "adet" not in is_kolon:
            db.execute("ALTER TABLE isler ADD COLUMN adet TEXT NOT NULL DEFAULT ''")
        if "birlestirme" not in is_kolon:
            db.execute("ALTER TABLE isler ADD COLUMN birlestirme TEXT NOT NULL DEFAULT ''")
        if "ondule_kalite" not in is_kolon:
            # ofset sıvamalı: ondule = dalga cinsi, ondule_kalite = ondülenin malzeme kalitesi
            db.execute("ALTER TABLE isler ADD COLUMN ondule_kalite TEXT NOT NULL DEFAULT ''")
        if "levha_kalitesi" not in is_kolon:
            # flekso işlerde karton/ondüle yerine tek alan; eski flekso işlerin malzeme/ondüle yazısı buraya taşınır
            db.execute("ALTER TABLE isler ADD COLUMN levha_kalitesi TEXT NOT NULL DEFAULT ''")
            db.execute("UPDATE isler SET levha_kalitesi = TRIM(malzeme || ' ' || ondule) WHERE baski_turu='flekso'")
        if "barkod" not in is_kolon:
            db.execute("ALTER TABLE isler ADD COLUMN barkod TEXT NOT NULL DEFAULT ''")
        if "paneller" not in {r[1] for r in db.execute("PRAGMA table_info(surumler)")}:
            db.execute("ALTER TABLE surumler ADD COLUMN paneller TEXT")
        if "bicak_ref" not in {r[1] for r in db.execute("PRAGMA table_info(surumler)")}:
            db.execute("ALTER TABLE surumler ADD COLUMN bicak_ref TEXT")
        if "onaylanan_onay" not in {r[1] for r in db.execute("PRAGMA table_info(isler)")}:
            db.execute("ALTER TABLE isler ADD COLUMN onaylanan_onay INTEGER")
        # eski serbest yazılmış dalga cinslerini liste değerine çevir ("E Dalga" → "E")
        for rid, od in db.execute("SELECT id, ondule FROM isler WHERE ondule != ''").fetchall():
            yeni = tasarim.dalga_norm(od)
            if yeni != od:
                db.execute("UPDATE isler SET ondule=? WHERE id=?", (yeni, rid))


def simdi():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ayar(anahtar, varsayilan=""):
    with baglan() as db:
        r = db.execute("SELECT deger FROM ayarlar WHERE anahtar=?", (anahtar,)).fetchone()
    return r["deger"] if r and r["deger"] is not None else varsayilan


def ayar_yaz(anahtar, deger):
    with baglan() as db:
        db.execute("INSERT INTO ayarlar(anahtar, deger) VALUES(?,?) ON CONFLICT(anahtar) DO UPDATE SET deger=excluded.deger", (anahtar, deger))


def yedekle():
    try:
        os.makedirs(YEDEK, exist_ok=True)
        if os.path.exists(DB_YOLU):
            hedef = os.path.join(YEDEK, f"grafik-{datetime.now():%Y%m%d-%H%M%S}.db")
            src = sqlite3.connect(DB_YOLU)
            dst = sqlite3.connect(hedef)
            src.backup(dst)
            dst.close()
            src.close()
            eski = sorted(f for f in os.listdir(YEDEK) if f.startswith("grafik-") and f.endswith(".db"))
            for f in eski[:-60]:
                os.remove(os.path.join(YEDEK, f))
    except Exception:
        traceback.print_exc()


# ---------------------------------------------------------------- yardımcılar

def is_klasoru(is_id, *alt):
    k = os.path.join(ISLER, str(is_id), *alt)
    os.makedirs(k if not os.path.splitext(k)[1] else os.path.dirname(k), exist_ok=True)
    return k


def guvenli_ad(s, uzunluk=120):
    s = nfc(s)
    s = re.sub(r'[\\/:*?"<>|\n\r\t]+', " ", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s[:uzunluk] or "dosya"


def is_getir(is_id):
    with baglan() as db:
        r = db.execute("SELECT * FROM isler WHERE id=?", (is_id,)).fetchone()
    if not r:
        raise Hata(404, "İş bulunamadı.")
    d = dict(r)
    d["bicak"] = json.loads(d["bicak"]) if d["bicak"] else None
    return d


def varliklar_getir(is_id):
    with baglan() as db:
        rows = db.execute("SELECT * FROM varliklar WHERE is_id=? AND silindi=0 ORDER BY id", (is_id,)).fetchall()
    out = {}
    for r in rows:
        d = dict(r)
        d["bilgi"] = json.loads(d["bilgi"]) if d["bilgi"] else {}
        d["px"] = d["bilgi"].get("px")
        out[d["id"]] = d
    return out


def surum_getir(is_id, no):
    with baglan() as db:
        r = db.execute("SELECT * FROM surumler WHERE is_id=? AND no=?", (is_id, no)).fetchone()
    if not r:
        raise Hata(404, "Sürüm bulunamadı.")
    d = dict(r)
    for k in ("renkler", "tekrar", "uyarilar"):
        d[k] = json.loads(d[k] or "[]")
    d["paneller"] = json.loads(d["paneller"]) if d.get("paneller") else None
    d["kullanim"] = json.loads(d["kullanim"]) if d["kullanim"] else None
    d["bicak_ref"] = json.loads(d["bicak_ref"]) if d.get("bicak_ref") else None
    return d


def geo_getir(is_):
    if not is_.get("bicak") or not is_["bicak"].get("roller"):
        raise Hata(400, "Önce bıçak izini ekleyin.")
    with open(is_klasoru(is_["id"], "bicak", "ham.json"), encoding="utf-8") as f:
        ham = json.load(f)
    geo = bicak.isle(ham, is_["bicak"]["roller"])
    geo.update(tasarim.tasma_ayari(is_))
    return geo


def bicak_ref(is_):
    """İşin şu anki bıçağının kimliği: {yukleme, roller}. Her grafik sürümü oluşturulduğu bıçağa bununla bağlanır.
    Bıçağın ham verisi bicak/arsiv/<yukleme>.json'da saklanır (bıçak değişse de eski sürüm kendi bıçağıyla çizilir).
    Bu düzenden önce yüklenmiş bıçağa ilk kullanımda kimlik verilir."""
    b = is_.get("bicak")
    if not b or not b.get("roller"):
        return None
    if not b.get("yukleme"):
        b["yukleme"] = int(b.get("zaman") or time.time()) * 1000
        with baglan() as db:
            db.execute("UPDATE isler SET bicak=? WHERE id=?", (json.dumps(b, ensure_ascii=False), is_["id"]))
    arsiv = is_klasoru(is_["id"], "bicak", "arsiv", f"{b['yukleme']}.json")
    if not os.path.exists(arsiv):
        shutil.copyfile(is_klasoru(is_["id"], "bicak", "ham.json"), arsiv)
    return {"yukleme": b["yukleme"], "roller": dict(b["roller"])}


def bicak_ref_json(is_):
    try:
        r = bicak_ref(is_)
    except OSError:
        r = None
    return json.dumps(r) if r else None


def surum_bicak_eski(is_, surum):
    """Sürüm, işin şu anki bıçağından başka bir bıçağa (ya da başka renk rollerine) göre mi hazırlandı?"""
    ref = (surum or {}).get("bicak_ref")
    b = is_.get("bicak") or {}
    if not ref or not b.get("roller"):
        return False
    return ref.get("yukleme") != b.get("yukleme") or ref.get("roller") != b.get("roller")


def surum_geo(is_, surum, varliklar):
    """Sürümün çizileceği alan: bıçaksız yüklenen hazır tasarımda tasarımın kendi kutusu; sürüm başka bir bıçağa
    göre hazırlandıysa o bıçak (geo["eski_bicak"] = True); yoksa işin bıçağı."""
    hv = hazir_bul(surum, varliklar) if surum else None
    if hv and hv["bilgi"]["hazir"].get("mod") == "bicaksiz":
        return tasarim.bos_geo(*hv["bilgi"]["hazir"]["bicak_mm"])
    if surum and surum_bicak_eski(is_, surum):
        ref = surum["bicak_ref"]
        yol = is_klasoru(is_["id"], "bicak", "arsiv", f"{ref['yukleme']}.json")
        if not os.path.exists(yol):
            raise Hata(409, f"v{surum.get('no', '')} için kullanılan eski bıçak izi bulunamadı.")
        with open(yol, encoding="utf-8") as f:
            geo = bicak.isle(json.load(f), ref["roller"])
        geo.update(tasarim.tasma_ayari(is_))
        geo["eski_bicak"] = True
        return geo
    return geo_getir(is_)


def makas_bilgi(is_):
    """İş ekranı için makas payı özeti (bıçak yoksa None)."""
    try:
        return tasarim.makas_hesapla(is_, geo_getir(is_))
    except (Hata, OSError, ValueError, KeyError):
        return None


def fontlar(yenile=False):
    l = ayar("fontlar")
    if l and not yenile:
        return json.loads(l)
    liste = illustrator.calistir("fontlar.jsx", {}, zaman_asimi=300)
    ayar_yaz("fontlar", json.dumps(liste, ensure_ascii=False))
    return liste


def fontlar_metni(liste):
    aileler = {}
    for ps, aile, stil in liste:
        if not aile or aile.startswith(".") or ps.startswith("."):
            continue
        aileler.setdefault(aile, []).append(f"{stil}={ps}")
    return "\n".join(f"{a}: " + "; ".join(sorted(set(s))) for a, s in sorted(aileler.items(), key=lambda x: x[0].lower()))


BASLIK_ALANLARI = ("musteri", "urun", "ebat", "malzeme", "ondule_kalite", "levha_kalitesi", "adet", "birlestirme", "renk_notu", "laminasyon")


def standartla(d):
    """We Pack yazım standardı: başlık alanlarında her kelimenin ilk harfi büyük; dalga cinsi E / B / C / E+B / B+C."""
    for a in BASLIK_ALANLARI:
        if isinstance(d.get(a), str):
            d[a] = metin.baslik(nfc(d[a]))
    if isinstance(d.get("ondule"), str):
        d["ondule"] = tasarim.dalga_norm(d["ondule"])
    return d


class Hata(Exception):
    def __init__(self, kod, mesaj):
        super().__init__(mesaj)
        self.kod = kod
        self.mesaj = mesaj


# ---------------------------------------------------------------- uzun işler

GOREVLER = {}


def gorev_baslat(ad, fn, *args):
    gid = uuid.uuid4().hex[:12]
    GOREVLER[gid] = {"id": gid, "ad": ad, "durum": "calisiyor", "mesaj": "Başladı…", "sonuc": None, "baslangic": time.time()}

    def ilerleme(m):
        GOREVLER[gid]["mesaj"] = m

    def kos():
        try:
            GOREVLER[gid]["sonuc"] = fn(*args, ilerleme)
            GOREVLER[gid]["durum"] = "bitti"
            GOREVLER[gid]["mesaj"] = "Bitti"
        except (Hata, ai.AIHatasi, illustrator.IllustratorHatasi, ValueError) as e:
            GOREVLER[gid]["durum"] = "hata"
            GOREVLER[gid]["mesaj"] = getattr(e, "mesaj", None) or str(e)
        except Exception as e:  # beklenmeyen
            traceback.print_exc()
            GOREVLER[gid]["durum"] = "hata"
            GOREVLER[gid]["mesaj"] = "Beklenmeyen hata: " + str(e)[:300]

    threading.Thread(target=kos, daemon=True).start()
    return {"gorev": gid}


# ---------------------------------------------------------------- bıçak izi

def bicak_isle(is_id, kaynak_yol, dosya_adi, ilerleme, uz=None):
    """Yeni bıçak izi önce geçici klasörde işlenir; Illustrator okuyup kesim çizgisi bulunursa eskisinin yerine geçer.
    Hata olursa işin mevcut bıçağı ve önizlemesi olduğu gibi kalır."""
    hedef_k = is_klasoru(is_id, "bicak")
    yeni_k = is_klasoru(is_id, "bicak_yeni")
    shutil.rmtree(yeni_k, ignore_errors=True)
    os.makedirs(yeni_k)
    try:
        uz = uz or os.path.splitext(dosya_adi)[1].lower()
        hedef = os.path.join(yeni_k, "kaynak" + uz)
        shutil.copyfile(kaynak_yol, hedef)
        ilerleme("Illustrator bıçak izini okuyor…")
        ham = illustrator.calistir("bicak_al.jsx", {"src": hedef, "png": os.path.join(yeni_k, "orijinal.png")})
        if not ham or not ham.get("yollar"):
            raise Hata(400, "Bıçak izinde çizgi bulunamadı; işin mevcut bıçağı korundu.")
        with open(os.path.join(yeni_k, "ham.json"), "w", encoding="utf-8") as f:
            json.dump(ham, f)
        gruplar = bicak.renk_gruplari(ham["yollar"])
        roller = {g["anahtar"]: g["rol"] for g in gruplar}
        kod, ad = bicak.kod_ve_ad(nfc(dosya_adi), ham.get("yazilar"))
        bilgi = {"dosya_adi": nfc(dosya_adi), "gruplar": gruplar, "roller": roller, "yazilar": ham.get("yazilar", [])[:20]}
        bilgi.update(bicak_yenile(is_id, ham, roller, klasor=yeni_k))
    except BaseException:
        shutil.rmtree(yeni_k, ignore_errors=True)
        raise
    # başarılı: eski bıçak dosyaları yenileriyle değişir (arsiv/ kalır), yeni bıçağın ham verisi arşive de girer
    bilgi["yukleme"] = int(time.time() * 1000)
    os.makedirs(os.path.join(hedef_k, "arsiv"), exist_ok=True)
    shutil.copyfile(os.path.join(yeni_k, "ham.json"), os.path.join(hedef_k, "arsiv", f"{bilgi['yukleme']}.json"))
    for f in os.listdir(hedef_k):
        if os.path.isfile(os.path.join(hedef_k, f)):
            os.remove(os.path.join(hedef_k, f))
    for f in os.listdir(yeni_k):
        os.replace(os.path.join(yeni_k, f), os.path.join(hedef_k, f))
    shutil.rmtree(yeni_k, ignore_errors=True)
    with baglan() as db:
        db.execute(
            "UPDATE isler SET bicak=?, bicak_kodu=CASE WHEN bicak_kodu='' THEN ? ELSE bicak_kodu END, "
            "urun=CASE WHEN urun='' THEN ? ELSE urun END, guncelleme=? WHERE id=?",
            (json.dumps(bilgi, ensure_ascii=False), kod, metin.baslik(ad), simdi(), is_id),
        )
    return bilgi


def bicak_yenile(is_id, ham, roller, klasor=None):
    geo = bicak.isle(ham, roller)
    bicak.png_ciz(geo, os.path.join(klasor, "izgara.png") if klasor else is_klasoru(is_id, "bicak", "izgara.png"))
    return {"genislik": geo["genislik"], "yukseklik": geo["yukseklik"], "zaman": int(time.time())}


BICAK_ONBELLEK = {"zaman": 0, "liste": []}


def bicak_kutuphanesi(sorgu):
    if time.time() - BICAK_ONBELLEK["zaman"] > 120:
        liste = []
        for kok, _, dosyalar in os.walk(BICAK_KOK):
            for f in dosyalar:
                if os.path.splitext(f)[1].lower() in (".pdf", ".eps", ".ai") and not f.startswith("."):
                    yol = os.path.join(kok, f)
                    liste.append({"ad": nfc(f), "klasor": nfc(os.path.relpath(kok, BICAK_KOK)), "yol": yol, "zaman": os.path.getmtime(yol)})
        liste.sort(key=lambda x: -x["zaman"])
        BICAK_ONBELLEK.update(zaman=time.time(), liste=liste)
    kelimeler = [k for k in nfc(sorgu).lower().split() if k]
    sonuc = [x for x in BICAK_ONBELLEK["liste"] if all(k in (x["ad"] + " " + x["klasor"]).lower() for k in kelimeler)]
    return sonuc[:60]


def musteri_klasorleri():
    out = {}
    for bolge in ("Yurtiçi", "Yurtdışı"):
        k = os.path.join(GRAFIK_KOK, bolge)
        try:
            out[bolge] = sorted((nfc(d) for d in os.listdir(k) if os.path.isdir(os.path.join(k, d)) and not d.startswith(".")), key=str.lower)
        except OSError:
            out[bolge] = []
    return out


# ---------------------------------------------------------------- varlıklar

def varlik_ekle(is_id, tur, ad, veri, kaynak="yuklendi", aciklama="", ilerleme=None):
    ad = guvenli_ad(ad, 80)
    with baglan() as db:
        vid = db.execute(
            "INSERT INTO varliklar(is_id, tur, ad, aciklama, kaynak, olusturma) VALUES(?,?,?,?,?,?)",
            (is_id, tur, ad, aciklama, kaynak, simdi()),
        ).lastrowid
    k = is_klasoru(is_id, "varliklar")
    dosya = os.path.join(k, f"{vid}{os.path.splitext(ad)[1].lower()}")  # Illustrator PNG adlarındaki boşlukları değiştiriyor
    with open(dosya, "wb") as f:
        f.write(veri)
    try:
        bilgi = varlik_hazirla(vid, dosya, ilerleme)
    except Exception:
        with baglan() as db:
            db.execute("UPDATE varliklar SET silindi=1 WHERE id=?", (vid,))
        raise
    return bilgi


def varlik_hazirla(vid, dosya, ilerleme=None):
    uz = os.path.splitext(dosya)[1].lower()
    bilgi = {}
    vektor = None
    onizleme = dosya + ".onizleme.png"
    if uz in VEKTOR_UZANTI:
        if ilerleme:
            ilerleme("Illustrator vektör dosyayı açıyor…")
        vektor = dosya + ".vektor.svg"
        r = illustrator.calistir("vektor_al.jsx", {"src": dosya, "svg": vektor, "png": onizleme})
        bilgi["oran"] = r["genislik_pt"] / max(r["yukseklik_pt"], 0.01)
        bilgi["mm"] = [round(r["genislik_pt"] * bicak.PT_MM, 1), round(r["yukseklik_pt"] * bicak.PT_MM, 1)]
        bilgi["renkler"] = logo_renkleri(r.get("renkler", []), vektor)
        if r.get("raster"):
            bilgi["icinde_bitmap"] = True
    elif uz in RESIM_UZANTI:
        img = Image.open(dosya)
        img.load()
        bilgi["px"] = list(img.size)
        bilgi["oran"] = img.size[0] / max(img.size[1], 1)
        bilgi["mod"] = img.mode
        t = img.copy()
        t.thumbnail((1400, 1400))
        if t.mode not in ("RGB", "RGBA"):
            t = t.convert("RGBA")
        t.save(onizleme, "PNG")
        if uz in (".psd", ".tif", ".tiff", ".bmp", ".webp", ".gif"):
            # Illustrator'a gömmek için PNG/JPEG kopyası
            donus = dosya + (".png" if img.mode in ("RGBA", "LA", "P") else ".jpg")
            if donus.endswith(".png"):
                img.convert("RGBA").save(donus, "PNG")
            else:
                img.convert("RGB").save(donus, "JPEG", quality=95)
            dosya = donus
    else:
        raise Hata(400, "Bu dosya türü desteklenmiyor: " + uz)
    with baglan() as db:
        db.execute("UPDATE varliklar SET dosya=?, vektor=?, onizleme=?, bilgi=? WHERE id=?",
                   (dosya, vektor, onizleme, json.dumps(bilgi), vid))
    return {"id": vid, **bilgi}


def _hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def logo_renkleri(liste, svg_yolu):
    """Vektör logodaki renkleri, SVG'de gerçekte geçen hex ile eşleştirip palete uygun hale getirir."""
    try:
        with open(svg_yolu, encoding="utf-8", errors="replace") as f:
            mevcut = {tasarim._hex6(h) for h in tasarim.HEX_RE.findall(f.read())}
    except OSError:
        mevcut = set()
    out = []
    for r in liste:
        h = r["hex"].lower()
        if mevcut and h not in mevcut:
            hr = _hex_rgb(h)
            en = min(mevcut, key=lambda m: sum((a - b) ** 2 for a, b in zip(_hex_rgb(m), hr)))
            if sum((a - b) ** 2 for a, b in zip(_hex_rgb(en), hr)) <= 75:
                h = en
        if "c" in r:
            c, m, y, k = r["c"], r["m"], r["y"], r["k"]
        else:
            c, m, y, k = tasarim.hex_cmyk(h)
        spot = r["anahtar"].startswith("spot:")
        out.append({"hex": h, "ad": r["ad"] if spot else f"C{round(c)} M{round(m)} Y{round(y)} K{round(k)}",
                    "tip": "spot" if spot else "cmyk", "c": c, "m": m, "y": y, "k": k})
    return out


def logo_vektorlestir(vid, renk, mod, ilerleme):
    with baglan() as db:
        v = db.execute("SELECT * FROM varliklar WHERE id=?", (vid,)).fetchone()
    if not v:
        raise Hata(404, "Varlık bulunamadı.")
    if v["vektor"] and v["kaynak"] != "vektorlestirildi":
        raise Hata(400, "Bu dosya zaten vektörel.")
    kaynak = v["dosya"]
    ilerleme("Illustrator logoyu vektöre çeviriyor…")
    svg = kaynak + f".iz{renk}{mod}.svg"
    png = kaynak + f".iz{renk}{mod}.png"
    r = illustrator.calistir("logo_vektor.jsx", {"src": kaynak, "svg": svg, "png": png, "renk": int(renk), "mod": mod})
    bilgi = json.loads(v["bilgi"] or "{}")
    bilgi["vektor_bilgi"] = {"yol_sayisi": r["yol_sayisi"], "renk": renk, "mod": mod}
    bilgi["oran"] = r["genislik_pt"] / max(r["yukseklik_pt"], 0.01)
    bilgi["renkler"] = [
        {"hex": h, "ad": "C{} M{} Y{} K{}".format(*tasarim.hex_cmyk(h)), "tip": "cmyk",
         **dict(zip("cmyk", tasarim.hex_cmyk(h)))}
        for h in r.get("renkler", [])
    ]
    with baglan() as db:
        db.execute("UPDATE varliklar SET vektor=?, kaynak='vektorlestirildi', bilgi=? WHERE id=?", (svg, json.dumps(bilgi), vid))
        db.execute("UPDATE varliklar SET onizleme=? WHERE id=?", (png, vid))
    return {"id": vid, "yol_sayisi": r["yol_sayisi"], "renkler": r.get("renkler", [])}


# ---------------------------------------------------------------- tasarım

def baglanti():
    """Claude'a nasıl bağlanılır: 'abonelik' (Claude Code girişi, ek ücret yok) ya da 'api' (API anahtarı)."""
    return ayar("baglanti", "abonelik")


_ABONELIK = {"t": 0, "d": None}


def abonelik_durumu(taze=False):
    if taze or not _ABONELIK["d"] or time.time() - _ABONELIK["t"] > 60:
        _ABONELIK["d"], _ABONELIK["t"] = ai.abonelik_durumu(), time.time()
    return _ABONELIK["d"]


def claude_hazir():
    return bool(ayar("claude_anahtar")) if baglanti() == "api" else abonelik_durumu()["giris"]


def maliyet(k):
    if not k or k.get("abonelik"):
        return 0
    return round((k["girdi"] * 4 + k["cikti"] * 20 + k["onbellek_okuma"] * 0.2 + k["onbellek_yazma"] * 5) / 1e6, 3)


def tasarim_icerigi(is_, geo, varliklar, istek, temel):
    flekso = is_["baski_turu"] == "flekso"
    satirlar = [
        "# İş",
        f"Müşteri: {is_['musteri'] or '-'}",
        f"Ürün: {is_['urun'] or '-'}",
        f"Bıçak kodu: {is_['bicak_kodu'] or '-'}",
        f"Kutu ölçüsü: {is_['ebat'] or '-'}",
        f"Baskı: {'FLEKSO (oluklu koli)' if flekso else 'OFSET (karton kutu, CMYK)'}"
        + (f", en fazla {is_['renk_sayisi']} renk" if flekso and is_.get("renk_sayisi") else ""),
        f"Renk notu: {is_['renk_notu'] or '-'}",
        *([f"Oluklu levha: {tasarim.dalga_yazi(is_) or 'dalga cinsi belirtilmedi'}, kalite: {is_.get('levha_kalitesi') or '-'}"] if flekso else
          [f"Karton: {is_['malzeme'] or '-'}" + (" (SIVAMALI: baskılı karton oluklu levhaya sıvanır)" if is_.get("sivama") else "")]
          + ([f"Ondüle: {tasarim.dalga_yazi(is_) or 'dalga cinsi belirtilmedi'}, kalite: {is_.get('ondule_kalite') or '-'}"] if is_.get("sivama") else [])),
        f"Taşma payı: {geo['gereken']:g} mm — zemin kesim çizgisinden en az bu kadar dışarı taşmalı. Çizim alanı her yönde {geo['pay']:g} mm: "
        f"viewBox \"{-geo['pay']:g} {-geo['pay']:g} {geo['genislik'] + 2 * geo['pay']:g} {geo['yukseklik'] + 2 * geo['pay']:g}\"",
        f"Kaplama / ek işlem: {is_['laminasyon'] or '-'}",
        barkod.claude_icin(is_.get("barkod"), flekso),
        f"Kapsam: {'TAM TASARIM (metin ve tasarımı sen oluşturabilirsin)' if is_['kapsam'] == 'tasarim' else 'YALNIZ YERLEŞİM (yalnız verilen malzemeleri kullan)'}",
        f"Genel açıklama: {is_['aciklama'] or '-'}",
    ]
    icerik = [{"type": "text", "text": "\n".join(satirlar)}]
    icerik.append({"type": "text", "text": (
        f"# Bıçak izi\nBoyut: {geo['genislik']} × {geo['yukseklik']} mm. Aşağıdaki resimde 10 mm ızgara, sol ve üstte mm etiketleri var; "
        "siyah = kesim, kesikli mavi = pilyaj.")})
    icerik.append(ai.resim_blogu(is_klasoru(is_["id"], "bicak", "izgara.png"), en=2000))
    yol_metni = "\n".join(f"{y['rol'].upper()}: {y['d']}" for y in geo["yollar"])
    duz = "\n".join(f"({c[0]}, {c[1]}) → ({c[2]}, {c[3]})" for c in geo["pilyaj_cizgileri"])
    icerik.append({"type": "text", "text": f"Bıçak çizgileri (mm, SVG yol verisi):\n{yol_metni}\n\nDüz pilyaj çizgileri:\n{duz}"})
    if varliklar:
        icerik.append({"type": "text", "text": "# Malzemeler (varlıklar)"})
        resim_sayisi = 0
        for v in varliklar.values():
            b = v["bilgi"] or {}
            tanim = f"Varlık {v['id']} — tür: {v['tur']} — ad: {v['ad']}"
            if v["tur"] == "metin":
                icerik.append({"type": "text", "text": tanim + f"\nMetin:\n{v['metin'] or ''}"})
                continue
            if v.get("vektor"):
                tanim += f" — vektörel, en/boy oranı {b.get('oran', 1):.3f}"
            elif b.get("px"):
                tanim += f" — bitmap {b['px'][0]}×{b['px'][1]} px, oran {b.get('oran', 1):.3f}"
            if v["aciklama"]:
                tanim += f" — not: {v['aciklama']}"
            if v["tur"] == "referans":
                tanim += " — YALNIZ STİL ÖRNEĞİ, tasarıma yerleştirme"
            icerik.append({"type": "text", "text": tanim})
            if v.get("onizleme") and os.path.exists(v["onizleme"]) and resim_sayisi < 16:
                icerik.append(ai.resim_blogu(v["onizleme"], en=900))
                resim_sayisi += 1
    if temel:
        icerik.append({"type": "text", "text": (
            f"# Önceki sürüm (No {temel['no']})\nBu sürümü temel al; yalnız istenen değişikliği yap, gerisini aynen koru.\n"
            f"Önceki istek: {temel['istek'] or '-'}\nRenkler: {json.dumps(temel['renkler'], ensure_ascii=False)}\n"
            f"Tekrar: {json.dumps(temel['tekrar'])}\nSVG:\n{temel['svg']}")})
        png = is_klasoru(is_["id"], "surumler", f"{temel['no']}.png")
        if os.path.exists(png):
            icerik.append({"type": "text", "text": "Önceki sürümün Illustrator'daki görünümü (pembe: bıçak çizgileri; düz = kesim, kesikli = pilyaj):"})
            icerik.append(ai.resim_blogu(png, en=1800))
    icerik.append({"type": "text", "text": "# İstek\n" + (istek or "Bu iş için tasarımı hazırla.")})
    return icerik


RENDER_ONEKLERI = ("Taşma eksik", "Barkod EAN-", "Barkod ITF-", "Barkod için", "Barkod numarası", "Barkod katlama",
                   "Barkod yapıştırma", "Güvenli alan:", "Yapıştırma kanadında", "Ek işlem kesim", "Ek işlem barkod")


def surum_render(is_id, no, geo, varliklar, surum, is_=None):
    """Sürümü Illustrator'da çizer: bıçaklı önizleme PNG'si (arayüz ve Claude için), taşma kontrolü, barkod,
    yazıların gerçek sınırlarıyla yer kontrolleri (güvenli alan, yapıştırma kanadı, barkod). Döner: bu kontrollerin uyarıları."""
    is_ = is_ or is_getir(is_id)
    flekso = is_["baski_turu"] == "flekso"
    svg_ic, renkler, b_uyari, bk = barkod.uygula(surum["svg"], is_.get("barkod"), surum.get("renkler") or [], flekso)
    s2 = dict(surum, svg=svg_ic, renkler=renkler)
    svg = is_klasoru(is_id, "surumler", f"{no}.svg")
    birlesik = tasarim.birlestir(s2, geo, varliklar, "baski", bicak_ekle=False)
    with open(svg, "w", encoding="utf-8") as f:
        f.write(birlesik)
    islem_adlari = sorted(set(re.findall(r'id="((?:varak|gofre|lokallak)\d+(?:_t\d+)?)"', birlesik)))
    yalin = is_klasoru(is_id, "surumler", f"{no}_grafik.png")
    uyarilar, yazilar, islemler = [], None, []
    try:
        en = int(min(4000, max(1800, (geo["genislik"] + 2 * geo["pay"]) * 6)))
        r = illustrator.calistir("svg_png.jsx", {"src": svg, "png": yalin, "en_px": en, "pay_mm": geo["pay"], "yazilar": True,
                                                 "islem_adlari": islem_adlari})
        yazilar = r.get("yazilar") or []
        islemler = r.get("islemler") or []
    except illustrator.IllustratorHatasi:
        traceback.print_exc()
    if yazilar is not None and geo.get("bicaksiz"):
        tasarim.bicakli_onizleme(yalin, geo, is_klasoru(is_id, "surumler", f"{no}.png"))
    elif yazilar is not None:
        tasarim.bicakli_onizleme(yalin, geo, is_klasoru(is_id, "surumler", f"{no}.png"))
        uyarilar, _ = tasarim.tasma_kontrol(yalin, geo, is_klasoru(is_id, "surumler", f"{no}_tasma.png"))
        barkodlar = []
        if bk:
            barkodlar = yerlesim.birim_kutulari(yerlesim.donustur_kutu([bk["x"], bk["y"], bk["x"] + bk["w"], bk["y"] + bk["h"]], bk["transform"]),
                                                surum.get("tekrar"))
        try:
            y_u, _, _ = yerlesim.yer_kontrolleri(is_, geo, yazilar, barkodlar, surum.get("paneller"), surum.get("tekrar"), islemler)
            uyarilar += y_u
        except Exception:
            traceback.print_exc()
    uyarilar += b_uyari
    with baglan() as db:
        r = db.execute("SELECT uyarilar FROM surumler WHERE is_id=? AND no=?", (is_id, no)).fetchone()
        if r is not None:
            eski = [u for u in json.loads(r["uyarilar"] or "[]") if not u.startswith(RENDER_ONEKLERI)]
            db.execute("UPDATE surumler SET uyarilar=? WHERE is_id=? AND no=?", (json.dumps(uyarilar + eski, ensure_ascii=False), is_id, no))
    return uyarilar


def klise_uyarisi(is_id, is_):
    """Fleksoda klişe bir kez yapılır: daha önce baskıya çıkmış işte grafik değişirse yeni klişe maliyeti doğar."""
    if is_["baski_turu"] != "flekso":
        return []
    with baglan() as db:
        n = db.execute("SELECT COUNT(*) FROM ciktilar WHERE is_id=?", (is_id,)).fetchone()[0]
    return ["Bu iş daha önce baskıya çıktı: fleksoda grafik değişikliği yeni klişe demektir (maliyet ve süre); müşteriye bildirin."] if n else []


def tasarla(is_id, istek, temel_no, ilerleme):
    is_ = is_getir(is_id)
    geo = geo_getir(is_)
    varliklar = varliklar_getir(is_id)
    temel = surum_getir(is_id, temel_no) if temel_no else None
    ilerleme("Fontlar hazırlanıyor…")
    fl = fontlar()
    icerik = tasarim_icerigi(is_, geo, varliklar, istek, temel)
    ilerleme("Claude tasarlıyor… (1-4 dakika sürebilir)")
    if baglanti() == "api":
        sonuc, kullanim = ai.tasarla(ayar("claude_anahtar"), ayar("model", ai.VARSAYILAN_MODEL), fontlar_metni(fl), icerik,
                                     efor=ayar("efor", "high"), ilerleme=ilerleme)
    else:
        sonuc, kullanim = ai.tasarla_abonelik(ayar("model", ai.VARSAYILAN_MODEL), fontlar_metni(fl), icerik,
                                              efor=ayar("efor", "high"), ilerleme=ilerleme)
    sonuc["svg"], kunye_cikti = tasarim.eski_kunyeyi_cikar(sonuc["svg"])   # tek künye: sistemin eklediği
    if kunye_cikti:
        sonuc["renkler"] = tasarim.kunyesiz_renkler(sonuc.get("renkler"))
    logo_r = [r for v in varliklar.values() for r in (v["bilgi"] or {}).get("renkler", []) if f"varlik:{v['id']}" in sonuc["svg"]]
    renkler, u1 = tasarim.renkleri_tamamla(sonuc, logo_r)
    sonuc["renkler"] = renkler
    u2 = tasarim.kontrol(is_, sonuc, geo, varliklar, {f[0] for f in fl})
    uyarilar = list(sonuc.get("uyarilar", [])) + u1 + u2 + klise_uyarisi(is_id, is_)
    if kunye_cikti:
        uyarilar.append("Tasarımdaki künye kaldırıldı; We Pack künyesi baskı dosyasına otomatik eklenir.")
    with baglan() as db:
        no = (db.execute("SELECT COALESCE(MAX(no),0) FROM surumler WHERE is_id=?", (is_id,)).fetchone()[0]) + 1
        db.execute(
            "INSERT INTO surumler(is_id, no, istek, temel_no, svg, renkler, tekrar, aciklama, uyarilar, kullanim, paneller, bicak_ref, olusturma) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (is_id, no, istek or "", temel_no, sonuc["svg"], json.dumps(renkler, ensure_ascii=False), json.dumps(sonuc.get("tekrar", [])),
             sonuc.get("aciklama", ""), json.dumps(uyarilar, ensure_ascii=False), json.dumps(kullanim),
             json.dumps(sonuc.get("paneller") or [], ensure_ascii=False), bicak_ref_json(is_), simdi()),
        )
        db.execute("UPDATE isler SET guncelleme=?, durum=CASE WHEN durum='onaylandi' THEN durum ELSE durum END WHERE id=?", (simdi(), is_id))
    ilerleme("Illustrator önizlemesi hazırlanıyor…")
    surum_render(is_id, no, geo, varliklar, {"svg": sonuc["svg"], "tekrar": sonuc.get("tekrar", []), "renkler": renkler,
                                             "paneller": sonuc.get("paneller")}, is_=is_)
    return {"no": no, "maliyet": maliyet(kullanim)}


HAZIR_UZANTI = (".pdf", ".ai", ".eps", ".svg")
SUREC_RENK = {"C": ("#00aeef", 100, 0, 0, 0), "M": ("#ec008c", 0, 100, 0, 0), "Y": ("#fff200", 0, 0, 100, 0), "K": ("#231f20", 0, 0, 0, 100)}
SUREC_AD = {"C": "Cyan", "M": "Magenta", "Y": "Yellow", "K": "Black"}


def hazir_isle(is_id, kaynak_yol, dosya_adi, ilerleme):
    """Engin (07.12.2026): müşterinin baskıya hazır tasarımı. Claude çalışmaz; dosya yeni sürüm olur.
    Dosyada bıçak (Cut/Kesim/Bıçak adlı spot ya da katman) varsa işin bıçağı oradan alınır ve tasarım birebir hizalı kalır;
    yoksa işteki bıçağın ortasına oturtulur. Bıçak + taşma payı dışı (eski künye, renk skalası, notlar) basılmaz.
    Çıktıda asıl dosya Illustrator'da olduğu gibi konur (renkler, Pantone'lar, fotoğraflar dokunulmaz)."""
    dosya_adi = nfc(dosya_adi)
    uz = os.path.splitext(dosya_adi)[1].lower()
    if uz not in HAZIR_UZANTI:
        raise Hata(400, "Hazır tasarım PDF, AI, EPS ya da SVG olmalı.")
    with baglan() as db:
        vid = db.execute("INSERT INTO varliklar(is_id, tur, ad, aciklama, kaynak, olusturma) VALUES(?,?,?,?,?,?)",
                         (is_id, "hazir", guvenli_ad(dosya_adi, 80), "Hazır tasarım", "yuklendi", simdi())).lastrowid
    try:
        return _hazir_isle(is_id, vid, kaynak_yol, dosya_adi, uz, ilerleme)
    except Exception:
        with baglan() as db:
            db.execute("UPDATE varliklar SET silindi=1 WHERE id=?", (vid,))
        raise


def _hazir_isle(is_id, vid, kaynak_yol, dosya_adi, uz, ilerleme):
    k = is_klasoru(is_id, "hazir", str(vid))
    kaynak = os.path.join(k, "kaynak" + uz)
    shutil.copyfile(kaynak_yol, kaynak)
    is_ = is_getir(is_id)
    pay = tasarim.tasma_ayari(is_)["pay"]
    try:
        eski_geo = geo_getir(is_)
    except (Hata, OSError, ValueError):
        eski_geo = None
    ilerleme("Illustrator hazır tasarımı okuyor…")
    r = illustrator.calistir("hazir_al.jsx", {"src": kaynak, "bicak_ai": os.path.join(k, "bicak.ai"), "png": os.path.join(k, "tam.png"),
                                              "pay_pt": pay * 72 / 25.4, "px_mm": 8}, zaman_asimi=1800)
    if r.get("hata"):
        raise Hata(400, r["hata"])
    uyarilar = []
    if r["kalip"]:
        ilerleme("Dosyadaki bıçak işe alınıyor…")
        bicak_isle(is_id, os.path.join(k, "bicak.ai"), dosya_adi, ilerleme, uz=".ai")
        is_ = is_getir(is_id)
        geo = geo_getir(is_)
        G, Y = geo["genislik"], geo["yukseklik"]
        renk_adi = ", ".join(r.get("bicak_spot") or []) or "bıçak katmanı"
        uyarilar.append(f"Bıçak dosyanın içinden alındı ({renk_adi}): {G:g} × {Y:g} mm, {r['kesim']} kesim / {r['pilyaj']} pilyaj çizgisi.")
        if eski_geo and (abs(eski_geo["genislik"] - G) > 1 or abs(eski_geo["yukseklik"] - Y) > 1):
            uyarilar.append(f"Dikkat: dosyadaki bıçak ({G:g} × {Y:g} mm) işteki önceki bıçaktan "
                            f"({eski_geo['genislik']:g} × {eski_geo['yukseklik']:g} mm) farklı; dosyadaki kullanıldı.")
        alan_mm = [-pay, -pay, G + 2 * pay, Y + 2 * pay]
    elif not eski_geo:
        # Engin (11.12.2026): bıçak şartı yok. Tasarım olduğu gibi alınır; bu sürümden yalnız onay PDF'i çıkar
        vb = r["icerik"]
        G, Y = round((vb[2] - vb[0]) * bicak.PT_MM, 2), round((vb[1] - vb[3]) * bicak.PT_MM, 2)
        geo = tasarim.bos_geo(G, Y)
        pay = 0.0
        alan_mm = [0, 0, G, Y]
        uyarilar.append("Dosyada da işte de bıçak yok: tasarım olduğu gibi alındı. Bu sürümden yalnız onay PDF'i alınır "
                        "(bıçak çizgisi ve ölçülü çizim olmadan). Baskı dosyası gerekirse önce bıçak izini ekleyip dosyayı yeniden yükleyin.")
    else:
        geo = eski_geo
        G, Y = geo["genislik"], geo["yukseklik"]
        vb = r["icerik"]
        w, h = (vb[2] - vb[0]) * bicak.PT_MM, (vb[1] - vb[3]) * bicak.PT_MM
        alan_mm = [G / 2 - w / 2, Y / 2 - h / 2, w, h]
        uyarilar.append("Dosyada bıçak çizgisi yoktu; tasarım işteki bıçağın ortasına oturtuldu. Bıçak çizgileriyle hizasını önizlemede kontrol edin.")
    if r.get("silinen"):
        uyarilar.append(f"Baskıya girmeyen {r['silinen']} nesne (bıçak, ölçü, not, gizli katman) ayıklandı; "
                        "bıçak + taşma payı dışında kalanlar (eski künye, renk skalası vb.) basılmaz.")
    if r.get("eksik_font"):
        uyarilar.append("Bu bilgisayarda olmayan font: " + ", ".join(r["eksik_font"][:6])
                        + ". Yazılar başka fontla basılır; müşteriden yazıları eğriye çevrilmiş dosya isteyin ya da fontu yükleyin.")
    if r.get("rgb"):
        uyarilar.append("Dosya RGB; baskıdan önce CMYK'ya çevrilmeli (müşteriye/tasarımcıya bildirin)." if geo.get("bicaksiz")
                        else "Dosya RGB; baskı dosyasında CMYK'ya çevrilir, renkleri kontrol edin.")
    if r.get("beyaz_ustbaski"):
        uyarilar.append(f"Dosyada {r['beyaz_ustbaski']} beyaz nesne üst baskıya (overprint) ayarlı; baskıda kaybolurdu. "
                        "Baskı dosyasında üst baskıları otomatik kaldırılır.")
    ilerleme("Önizleme hazırlanıyor…")
    onz = os.path.join(k, "onizleme.png")
    tasarim.hazir_onizleme(os.path.join(k, "tam.png"), alan_mm, geo, pay, onz)
    t = Image.open(onz)
    px = list(t.size)
    t.thumbnail((1400, 1400))
    kucuk = os.path.join(k, "kucuk.png")
    t.save(kucuk)
    bilgi = {"px": px, "oran": px[0] / max(px[1], 1),
             "hazir": {"kaynak": kaynak, "mod": "bicak" if r["kalip"] else ("bicaksiz" if geo.get("bicaksiz") else "orta"), "alan_mm": [round(v, 2) for v in alan_mm],
                       "bicak_mm": [G, Y], "kanallar": r.get("kanallar", ""), "foto": r.get("foto", 0)}}
    with baglan() as db:
        db.execute("UPDATE varliklar SET dosya=?, onizleme=?, bilgi=? WHERE id=?", (onz, kucuk, json.dumps(bilgi), vid))
    renkler = []
    for h in ("CMYK" if r.get("kanallar") == "CMYK" else r.get("kanallar", "")):
        hx, c, m, y, kk = SUREC_RENK[h]
        renkler.append({"hex": hx, "ad": SUREC_AD[h], "tip": "cmyk", "c": c, "m": m, "y": y, "k": kk})
    for sp in r.get("spotlar", []):
        renkler.append({"hex": sp["hex"], "ad": sp["ad"], "tip": "spot", "c": sp.get("c", 0), "m": sp.get("m", 0), "y": sp.get("y", 0), "k": sp.get("k", 0)})
    x, y_, w, h = alan_mm
    svg = f'<image id="hazir{vid}" href="varlik:{vid}" x="{x:.2f}" y="{y_:.2f}" width="{w:.2f}" height="{h:.2f}" preserveAspectRatio="none"/>'
    with baglan() as db:
        no = (db.execute("SELECT COALESCE(MAX(no),0) FROM surumler WHERE is_id=?", (is_id,)).fetchone()[0]) + 1
        db.execute(
            "INSERT INTO surumler(is_id, no, istek, temel_no, svg, renkler, tekrar, aciklama, uyarilar, bicak_ref, olusturma) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (is_id, no, "Hazır tasarım: " + dosya_adi, None, svg, json.dumps(renkler, ensure_ascii=False), "[]",
             f"Müşterinin hazır tasarımı ({dosya_adi}) olduğu gibi kullanıldı; Claude çalışmadı. "
             + ("Bıçak yok: yalnız onay PDF'i alınabilir." if geo.get("bicaksiz") else
                "Baskı dosyasında asıl dosya konur, We Pack künyesi ve makas payı eklenir; yalnız onay PDF'i de alınabilir."),
             json.dumps(uyarilar, ensure_ascii=False), None if geo.get("bicaksiz") else bicak_ref_json(is_getir(is_id)), simdi()))
        db.execute("UPDATE isler SET guncelleme=? WHERE id=?", (simdi(), is_id))
    ilerleme("Illustrator önizlemesi ve taşma kontrolü…")
    surum_render(is_id, no, geo, varliklar_getir(is_id), {"svg": svg, "tekrar": []})
    return {"no": no}


def hazir_bul(surum, varliklar):
    """Sürümde hazır tasarım varsa varlığı döner."""
    for vid in {int(x) for x in re.findall(r"varlik:(\d+)", surum["svg"])}:
        v = varliklar.get(vid)
        if v and v["tur"] == "hazir" and (v.get("bilgi") or {}).get("hazir"):
            return v
    return None


def svg_kaydet(is_id, no, svg_metni, renkler):
    """Elle düzenlenen SVG'yi yeni sürüm olarak kaydeder."""
    is_ = is_getir(is_id)
    temel = surum_getir(is_id, no)
    yeni = {"svg": svg_metni, "renkler": renkler if renkler is not None else temel["renkler"], "tekrar": temel["tekrar"],
            "paneller": temel.get("paneller"), "bicak_ref": temel.get("bicak_ref")}
    r, u = tasarim.renkleri_tamamla(yeni, [])
    with baglan() as db:
        yeni_no = (db.execute("SELECT COALESCE(MAX(no),0) FROM surumler WHERE is_id=?", (is_id,)).fetchone()[0]) + 1
        db.execute(
            "INSERT INTO surumler(is_id, no, istek, temel_no, svg, renkler, tekrar, aciklama, uyarilar, paneller, bicak_ref, olusturma) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (is_id, yeni_no, "Elle düzenleme", no, svg_metni, json.dumps(r, ensure_ascii=False), json.dumps(temel["tekrar"]),
             "Sürüm " + str(no) + " elle düzenlendi.", json.dumps(u, ensure_ascii=False),
             json.dumps(temel.get("paneller") or [], ensure_ascii=False),
             json.dumps(temel["bicak_ref"]) if temel.get("bicak_ref") else bicak_ref_json(is_), simdi()),
        )
    yeni["renkler"] = r
    v_ = varliklar_getir(is_id)
    surum_render(is_id, yeni_no, surum_geo(is_, yeni, v_), v_, yeni, is_=is_)
    return {"no": yeni_no, "is": is_["id"]}


# ---------------------------------------------------------------- çıktı

_COP_JS = (
    'function run(a){ObjC.import("Foundation");var e=$();'
    'var ok=$.NSFileManager.defaultManager.trashItemAtURLResultingItemURLError($.NSURL.fileURLWithPath(a[0]),null,e);'
    'return ok?"tamam":"hata"}')


def copa_tasi(yol):
    """Dosyayı macOS Çöp Sepeti'ne taşır (Finder'dan "Geri Koy" ile dönebilir). Başarılıysa True."""
    if not os.path.exists(yol):
        return False
    try:
        r = subprocess.run(["osascript", "-l", "JavaScript", "-e", _COP_JS, yol], capture_output=True, text=True, timeout=30)
        return r.stdout.strip() == "tamam" and not os.path.exists(yol)
    except Exception:
        return False


def eski_ciktilari_temizle(is_id, onay_no, klasor, taban, yalniz_onay=False):
    """Engin (06.12.2026): yeni baskı/onay dosyası kaydedilince eski sürümler bilgisayarda kalmasın.
    Müşteri klasöründeki eski .ai / BASKI / ONAY dosyaları Çöp Sepeti'ne, uygulama içi önizlemeler silinir,
    eski kayıtlar listeden kalkar. Onay numarası kaldığı yerden artmaya devam eder."""
    tasinan, kalan = set(), []
    with baglan() as db:
        eskiler = [dict(r) for r in db.execute("SELECT * FROM ciktilar WHERE is_id=? AND onay_no<?", (is_id, onay_no))]
    # yalnız onay alınınca (Engin 11.12.2026) baskı dosyası olan eski çıktılar korunur; yalnız eski "yalnız onay"lar gider
    korunan = {c["onay_no"] for c in eskiler if yalniz_onay and (c.get("ai") or c.get("baski_pdf"))}
    eskiler = [c for c in eskiler if c["onay_no"] not in korunan]
    ck = is_klasoru(is_id, "ciktilar")
    for c in eskiler:
        hepsi = True
        for a in ("ai", "baski_pdf", "onay_pdf"):
            y = c.get(a) or ""
            if y and os.path.exists(y):
                if copa_tasi(y):
                    tasinan.add(c["onay_no"])
                else:
                    hepsi = False
                    kalan.append(os.path.basename(y))
        for a in ("onay_png", "baski_png"):
            try:
                os.remove(c.get(a) or "")
            except OSError:
                pass
        for on in ("tasarim", "kunye", "olcu", "baski_kunye"):
            try:
                os.remove(os.path.join(ck, f"{on}_{c['onay_no']}.svg"))
            except OSError:
                pass
        if hepsi:
            with baglan() as db:
                db.execute("DELETE FROM ciktilar WHERE id=?", (c["id"],))
    # Dosya adına göre süpürme yapılmaz: aynı müşteride aynı ürün adı + bıçak kodlu başka bir işin dosyaları da
    # "… vN" adını taşıyabilir. Yalnız bu işe kayıtlı dosyalar taşınır; yarıda kalan çıktı cikti_al'da kendi dosyalarını temizler.
    return sorted(tasinan), kalan


LAKLI = ("mat selefon", "parlak selefon", "dispersiyon lak", "uv lak", "soft touch")
ISLEM_KAPLAMA = {"varak": "varak", "gofre": "gofre", "lokallak": "lokal lak"}


def ek_islemler(is_, geo, surum, tasarim_metni, bk, uyarilar, hazir=False):
    """Baskı dosyasındaki ek işlem kalıpları. Döner: (islemler [[svg id, tür]], laksız kutular [[x0,y0,x1,y1] mm]).
    Lak/selefon varsa yapıştırma kanadı (tutkal tutsun) ve barkod çevresi laksız; Claude'un 'laksiz' alanları da.
    Varak / gofre / lokal lak yalnız iş kaplamasında seçiliyse."""
    kap = {metin.tr_kucuk(k.strip()) for k in (is_.get("laminasyon") or "").split(",") if k.strip()}
    lakli = any(k in kap for k in LAKLI)
    islemler = []
    for i in re.findall(r'id="((?:varak|gofre|lokallak|laksiz)\d+(?:_t\d+)?)"', tasarim_metni):
        tur = re.match(r"[a-z]+", i).group(0)
        if (tur == "laksiz" and lakli) or (tur in ISLEM_KAPLAMA and ISLEM_KAPLAMA[tur] in kap):
            islemler.append([i, tur])
    laksiz = []
    if lakli:
        try:
            kanatlar, kaynak = yerlesim.yapistirma_kanatlari(geo, surum.get("paneller"), surum.get("tekrar"))
        except Exception:
            traceback.print_exc()
            kanatlar, kaynak = [], None
        for p in kanatlar:
            laksiz.append(p["kutu"])
        if bk:
            k = yerlesim.donustur_kutu([bk["x"], bk["y"], bk["x"] + bk["w"], bk["y"] + bk["h"]], bk["transform"])
            for b in yerlesim.birim_kutulari(k, surum.get("tekrar")):
                laksiz.append([b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2])
        parca = []
        if kanatlar:
            parca.append(f"yapıştırma kanadı ({len(kanatlar)}" + (", geometriden tahmin" if kaynak == "tahmin" else "") + ")")
        if bk:
            parca.append("barkod")
        n_c = sum(1 for _, t in islemler if t == "laksiz")
        if n_c:
            parca.append(f"tarih/parti alanı ({n_c})")
        if parca:
            uyarilar.append("Laksız alan kalıbı (ayrı katman, 'LAKSIZ ALAN' spotu): " + ", ".join(parca) + ".")
        if not kanatlar:
            uyarilar.append("Yapıştırma kanadı otomatik bulunamadı; kanadın laksız/selefonsuz kalmasını matbaayla netleştirin.")
    for tur, ad in (("varak", "Varak"), ("gofre", "Gofre"), ("lokallak", "Lokal lak")):
        n = sum(1 for _, t in islemler if t == tur)
        if n:
            uyarilar.append(f"{ad} kalıbı ayrı katmanda ({n} öğe).")
        elif ISLEM_KAPLAMA[tur] in kap and not hazir:
            uyarilar.append(f"Kaplamada {ad.lower()} seçili ama tasarımda {ad.lower()} işaretli öğe yok; kalıbı matbaa hazırlar.")
    return islemler, laksiz


def _illustrator_cikti(is_id, bicaksiz, yalniz_onay, roller, geo, tasarim_bos, tasarim_svg, surum, hazir_p, kunye, olcu,
                       makas, baski_kunye, kunye_yer, fotolu, islemler, laksiz, tek, yollar):
    return illustrator.calistir("baski_hazirla.jsx", {
        "src": None if bicaksiz else os.path.join(is_klasoru(is_id, "bicak"), next(f for f in os.listdir(is_klasoru(is_id, "bicak")) if f.startswith("kaynak"))),
        "yalniz_onay": yalniz_onay, "bicaksiz_pt": [geo["sinir_pt"][2], geo["sinir_pt"][1]] if bicaksiz else None,
        "kesim": [k for k, v in roller.items() if v == "kesim"],
        "pilyaj": [k for k, v in roller.items() if v == "pilyaj"],
        "sinir": geo["sinir_pt"], "tasma_mm": geo["pay"], "tasma_pt": geo["tasma_pt"],
        "tasarim_svg": None if tasarim_bos else tasarim_svg, "renkler": surum["renkler"], "hazir": hazir_p,
        "kunye_svg": kunye, "olcu_svg": olcu, "olcu_pay_mm": tasarim.OLCU_PAY, "ozgun_olcu": False, "teknik_bosluk_mm": 20,
        "makas": {"metin": makas["metin"], "kenar": makas["kenar"]} if makas and makas["durum"] == "tamam" else None,
        "baski_kunye_svg": baski_kunye, "kunye_yer": kunye_yer, "kunye_renk": tasarim.kunye_renk(surum["renkler"], fotolu),
        "islemler": islemler, "laksiz": laksiz,
        "tek": {"kutu": tek["kutu"], "poligonlar": tek["poligonlar"]} if tek else None,
        **yollar,
    }, zaman_asimi=3600)


def cikti_al(is_id, no, musteri_notu, ilerleme, yalniz_onay=False):
    """yalniz_onay (Engin 11.12.2026): grafik başka yerde hazırlanmış; yalnız We Pack onay formu üretilir.
    .ai / BASKI yazılmaz, künye ve makas eklenmez, karton/makas payı çıktıyı durdurmaz."""
    is_ = is_getir(is_id)
    if not is_["musteri"].strip():
        raise Hata(400, "Müşteri adını girin (çıktı klasörü müşteri adına göre açılır).")
    varliklar = varliklar_getir(is_id)
    surum = surum_getir(is_id, no)
    geo = surum_geo(is_, surum, varliklar)
    if geo.get("eski_bicak"):
        raise Hata(409, f"v{no} işin önceki bıçak izine göre hazırlandı; bıçak (ya da renk rolleri) sonradan değişti. "
                        "Yazı ve logolar yeni bıçakta yanlış panele denk gelebileceği için bu sürümden çıktı alınmaz. "
                        "Claude'dan bu sürümü yeni bıçağa uyarlamasını isteyin ya da hazır tasarımı yeniden yükleyin.")
    bicaksiz = bool(geo.get("bicaksiz"))
    if bicaksiz and not yalniz_onay:
        raise Hata(400, "Bu sürüm bıçaksız yüklendi; yalnız onay PDF'i alınabilir. Baskı dosyası için önce bıçak izini ekleyip "
                        "hazır tasarımı yeniden yükleyin.")
    surum["svg"], kunye_cikti = tasarim.eski_kunyeyi_cikar(surum["svg"])   # eski sürümlerde Claude'un künyesi kalmasın
    if kunye_cikti:
        surum["renkler"] = tasarim.kunyesiz_renkler(surum["renkler"])
    with baglan() as db:
        onay_no = (db.execute("SELECT COALESCE(MAX(onay_no),0) FROM ciktilar WHERE is_id=?", (is_id,)).fetchone()[0]) + 1
    bolge = is_["bolge"] if is_["bolge"] in ("Yurtiçi", "Yurtdışı") else "Yurtiçi"
    musteri = guvenli_ad(is_["musteri"], 80)
    mevcut = musteri_klasorleri().get(bolge, [])
    eslesen = next((m for m in mevcut if metin.tr_kucuk(m) == metin.tr_kucuk(musteri)), None)
    klasor = os.path.join(GRAFIK_KOK, bolge, eslesen or musteri)
    os.makedirs(klasor, exist_ok=True)
    taban = guvenli_ad(" ".join(x for x in (is_["bicak_kodu"], metin.tr_buyuk(is_["urun"])) if x).strip() or f"Grafik {is_id}")
    while True:
        ek = f" v{onay_no}"
        adlar = {"ai": f"{taban}{ek}.ai", "baski_pdf": f"{taban}{ek} BASKI.pdf", "onay_pdf": f"{taban}{ek} ONAY.pdf"}
        if yalniz_onay:
            adlar = {"onay_pdf": adlar["onay_pdf"]}
        if not any(os.path.exists(os.path.join(klasor, a)) for a in adlar.values()):
            break
        onay_no += 1
    yollar = {k: os.path.join(klasor, a) for k, a in adlar.items()}
    ck = is_klasoru(is_id, "ciktilar")
    yollar["onay_png"] = os.path.join(ck, f"onay_{onay_no}.png")
    yollar["baski_png"] = None if yalniz_onay else os.path.join(ck, f"baski_{onay_no}.png")
    yollar.setdefault("ai", None)
    yollar.setdefault("baski_pdf", None)
    hazir_v, hazir_p, ek_uyari = hazir_bul(surum, varliklar), None, []
    flekso = is_["baski_turu"] == "flekso"
    if hazir_v:
        if str(is_.get("barkod") or "").strip():
            ek_uyari.append("Barkod numarası girili; hazır tasarımda barkod sistemce çizilmez. Dosyadaki barkodun numarasını kontrol edin.")
    else:
        sorun = barkod.engel(surum["svg"], is_.get("barkod"))
        if sorun and not yalniz_onay:
            raise Hata(400, sorun[1])
    surum["svg"], surum["renkler"], b_uyari, bk = barkod.uygula(surum["svg"], is_.get("barkod"), surum["renkler"], flekso)
    ek_uyari += [u for u in b_uyari if not u.startswith(("Barkod EAN-", "Barkod ITF-"))]
    if hazir_v:
        hb = hazir_v["bilgi"]["hazir"]
        mod = hb["mod"]
        if mod == "bicaksiz":
            mod = "orta"
        elif mod == "bicak" and (abs(hb["bicak_mm"][0] - geo["genislik"]) > 0.5 or abs(hb["bicak_mm"][1] - geo["yukseklik"]) > 0.5):
            mod = "orta"
            ek_uyari.append("İşin bıçağı hazır tasarım yüklendikten sonra değişmiş; tasarım bıçağın ortasına oturtuldu, hizayı kontrol edin.")
        hazir_p = {"src": hb["kaynak"], "mod": mod, "kirp": [] if bicaksiz else tasarim.kirpma_cokgenleri(geo, geo["pay"])}
        surum["svg"] = tasarim.IMG_RE.sub(lambda m_: "" if int(m_.group(1)) == hazir_v["id"] else m_.group(0), surum["svg"])
    tasarim_bos = not re.search(r"<(?:path|rect|circle|ellipse|line|polyline|polygon|text|image|use)\b", surum["svg"])
    tasarim_svg = os.path.join(ck, f"tasarim_{onay_no}.svg")
    tasarim_metni = tasarim.birlestir(surum, geo, varliklar, "baski")
    # renk işaretleyicileri: Illustrator "aynı rengi seç" ile renkleri hızlı bulur, sonra siler (baski_hazirla.jsx)
    isaret = "".join(
        f'<rect id="wpkf{n}" x="0" y="0" width="1" height="1" fill="{r_["hex"]}" stroke="none"/>'
        f'<rect id="wpks{n}" x="0" y="0" width="1" height="1" fill="none" stroke="{r_["hex"]}"/>'
        for n, r_ in enumerate(surum["renkler"]))
    son = tasarim_metni.rfind("</svg>")
    if son > 0:
        tasarim_metni = tasarim_metni[:son] + isaret + tasarim_metni[son:]
    with open(tasarim_svg, "w", encoding="utf-8") as f:
        f.write(tasarim_metni)
    islemler, laksiz = ([], []) if bicaksiz else ek_islemler(is_, geo, surum, tasarim_metni, bk, ek_uyari, hazir=bool(hazir_p))
    kunye = os.path.join(ck, f"kunye_{onay_no}.svg")
    with open(kunye, "w", encoding="utf-8") as f:
        fotolu = any(v["tur"] == "foto" and not v.get("vektor") and f"varlik:{vid}" in surum["svg"] for vid, v in varliklar.items())
        f.write(tasarim.kunye_svg(is_, surum["renkler"], onay_no, adlar["onay_pdf"], LOGO, fotolu=fotolu, degisiklik=(musteri_notu or "").strip()))
    baski_kunye = None
    if not yalniz_onay:
        baski_kunye = os.path.join(ck, f"baski_kunye_{onay_no}.svg")
        with open(baski_kunye, "w", encoding="utf-8") as f:
            bk_svg, kunye_g, kunye_y = tasarim.baski_kunye_svg(is_, surum["renkler"], fotolu=fotolu)
            f.write(bk_svg)
    tek = None
    try:
        tek = None if bicaksiz else yerlesim.tek_acinim(geo, surum.get("paneller"))
    except Exception:
        traceback.print_exc()
    if tek:
        ek_uyari.append(f"Onay formunda montajın ({tek['adet']} ünite) yalnız tek açınımı gösterildi"
                        + (f" (her parçadan bir tane, {tek['cesit']} parça)" if tek["cesit"] > 1 else "")
                        + ("." if yalniz_onay else "; baskı dosyası montajın tamamı."))
        if not yalniz_onay and not hazir_p and not tasarim_bos and not surum.get("tekrar") and tek["adet"] > tek["cesit"]:
            ek_uyari.append(f"Dikkat: tasarım montajın yalnız bir ünitesinde; baskı dosyasında diğer {tek['adet'] - tek['cesit']} ünite boş. "
                            "Baskıya göndermeden önce Claude'a \"tasarımı montajdaki diğer ünitelere çoğalt\" deyin.")
    olcu = None
    if not bicaksiz:
        olcu = os.path.join(ck, f"olcu_{onay_no}.svg")
        with open(olcu, "w", encoding="utf-8") as f:
            f.write(tasarim.olcu_svg(geo, tek))
    roller = {} if bicaksiz else is_["bicak"]["roller"]
    makas, kunye_yer = None, None
    if not yalniz_onay:
        makas = tasarim.makas_hesapla(is_, geo)
        if makas and makas["durum"] in ("az", "sigmiyor"):
            raise Hata(400, makas["mesaj"])
        if makas and makas["durum"] == "yok":
            ek_uyari.append(makas["mesaj"])
        kunye_yer = tasarim.kunye_yeri(geo, kunye_g, kunye_y, kenar=(makas or {}).get("kenar"))
        if kunye_yer["disarida"]:
            ek_uyari.append("Künye bıçağın içindeki firede yer bulamadı; bıçağın yan kenarının dışına kondu. Kartonda yer olduğundan emin olun.")
        elif kunye_yer["olcek"] < 1:
            ek_uyari.append(f"Künye firede tam boyda yer bulamadı; %{round(kunye_yer['olcek'] * 100)} küçültülerek kondu.")
    ilerleme("Illustrator onay PDF'ini hazırlıyor…" if yalniz_onay else "Illustrator baskı dosyasını ve onay PDF'ini hazırlıyor…")
    try:
        r = _illustrator_cikti(is_id, bicaksiz, yalniz_onay, roller, geo, tasarim_bos, tasarim_svg, surum, hazir_p, kunye, olcu,
                               makas, baski_kunye, kunye_yer, fotolu, islemler, laksiz, tek, yollar)
    except BaseException:
        # yarıda kalan çıktı: bu çalıştırmanın yazdığı dosyalar (adları önceden boş olduğu doğrulandı) temizlenir
        for k_ in ("ai", "baski_pdf", "onay_pdf"):
            if yollar.get(k_) and os.path.exists(yollar[k_]):
                copa_tasi(yollar[k_])
        for k_ in ("onay_png", "baski_png"):
            try:
                os.remove(yollar.get(k_) or "")
            except OSError:
                pass
        raise
    print(f"çıktı süreleri (sn), iş {is_id} v{onay_no}:", r.get("sureler"), flush=True)
    r["uyarilar"] = ek_uyari + r.get("uyarilar", [])
    if makas and makas["durum"] == "tamam":
        r["uyarilar"].insert(0, makas["mesaj"])
    with baglan() as db:
        cid = db.execute(
            "INSERT INTO ciktilar(is_id, surum_no, onay_no, ai, baski_pdf, onay_pdf, onay_png, baski_png, uyarilar, musteri_notu, olusturma) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (is_id, no, onay_no, yollar["ai"] or "", yollar["baski_pdf"] or "", yollar["onay_pdf"], yollar["onay_png"], yollar["baski_png"] or "",
             json.dumps(r.get("uyarilar", []), ensure_ascii=False), musteri_notu or "", simdi()),
        ).lastrowid
        db.execute("UPDATE isler SET durum=CASE WHEN durum IN ('taslak','revize') THEN 'onayda' ELSE durum END, guncelleme=? WHERE id=?", (simdi(), is_id))
    tasinan, kalan = eski_ciktilari_temizle(is_id, onay_no, klasor, unicodedata.normalize("NFC", taban), yalniz_onay)
    if tasinan or kalan:
        bilgi = []
        if tasinan:
            bilgi.append("Eski sürümler (" + ", ".join(f"v{n}" for n in tasinan) + ") Çöp Sepeti'ne taşındı.")
        if kalan:
            bilgi.append("Şu eski dosyalar taşınamadı (açık olabilir): " + ", ".join(kalan))
        r["uyarilar"] = r.get("uyarilar", []) + bilgi
        with baglan() as db:
            db.execute("UPDATE ciktilar SET uyarilar=? WHERE id=?", (json.dumps(r["uyarilar"], ensure_ascii=False), cid))
    return {"id": cid, "onay_no": onay_no, "klasor": klasor, "uyarilar": r.get("uyarilar", [])}


# ---------------------------------------------------------------- e-posta (grafik@ gelen kutusu, salt-okunur)

POSTA = os.path.join(VERI, "eposta")
POSTA_ARALIK = 180   # sn: arka planda kontrol sıklığı
POSTA_DURUM = {"son_kontrol": "", "hata": "", "calisiyor": False}
POSTA_KILIT = threading.Lock()
EPOSTA_VARSAYILAN = {"eposta_sunucu": "imap.hostinger.com", "eposta_port": "993", "eposta_kullanici": "grafik@wepackglobal.com"}


def posta_yeni_sayisi():
    try:
        with baglan() as db:
            rows = db.execute("SELECT ekler FROM eposta WHERE durum='yeni'").fetchall()
        return sum(1 for r in rows if any(not e.get("imza") for e in json.loads(r[0] or "[]")))
    except sqlite3.Error:
        return 0


def posta_ayari():
    return {k: ayar(k, EPOSTA_VARSAYILAN.get(k, "")) for k in ("eposta_sunucu", "eposta_port", "eposta_kullanici", "eposta_sifre")}


def posta_ayarli():
    a = posta_ayari()
    return bool(a["eposta_sunucu"] and a["eposta_kullanici"] and a["eposta_sifre"])


def posta_esitle(ilerleme=None):
    """Gelen kutusundaki yeni e-postaları getirip kaydeder. Döner: {yeni: adet}."""
    if not posta_ayarli():
        raise Hata(400, "E-posta ayarları eksik. Ayarlar › E-posta bölümünü doldurun.")
    if not POSTA_KILIT.acquire(blocking=False):
        return {"yeni": 0, "mesgul": True}
    POSTA_DURUM["calisiyor"] = True
    yeni = 0
    try:
        a = posta_ayari()
        m = posta.baglan(a["eposta_sunucu"], a["eposta_port"], a["eposta_kullanici"], a["eposta_sifre"])
        try:
            uidv_once = int(ayar("eposta_uidvalidity", "0") or 0)
            son = int(ayar("eposta_son_uid", "0") or 0)
            uidv, uidler = posta.yeni_uidler(m, uidv_once, son)
            if uidv != uidv_once:
                son = 0
            for n, uid in enumerate(uidler):
                if ilerleme:
                    ilerleme(f"E-postalar getiriliyor… {n + 1}/{len(uidler)}")
                with baglan() as db:
                    if db.execute("SELECT 1 FROM eposta WHERE uidvalidity=? AND uid=?", (uidv, uid)).fetchone():
                        son = max(son, uid)
                        continue
                ham = posta.getir(m, uid)
                if ham is None:
                    continue
                if ham == b"":
                    c = {"mesaj_id": "", "gonderen_ad": "", "gonderen": "", "konu": "(40 MB'tan büyük e-posta indirilmedi)",
                         "tarih": simdi()[:16], "metin": "", "ekler": []}
                else:
                    c = posta.coz(ham)
                with baglan() as db:
                    eid = db.execute(
                        "INSERT INTO eposta(uidvalidity, uid, mesaj_id, gonderen_ad, gonderen, konu, tarih, metin, ekler, eklenme) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (uidv, uid, c["mesaj_id"], c["gonderen_ad"], c["gonderen"], c["konu"], c["tarih"], c["metin"], "[]", simdi()),
                    ).lastrowid
                k = os.path.join(POSTA, str(eid))
                os.makedirs(k, exist_ok=True)
                ekler = []
                for no, e in enumerate(c["ekler"]):
                    dosya = os.path.join(k, f"{no}{os.path.splitext(e['ad'])[1].lower()}")
                    with open(dosya, "wb") as f:
                        f.write(e["veri"])
                    ekler.append({"no": no, "ad": e["ad"], "tur": e["tur"], "boyut": e["boyut"], "imza": e["imza"], "dosya": dosya})
                with baglan() as db:
                    db.execute("UPDATE eposta SET ekler=? WHERE id=?", (json.dumps(ekler, ensure_ascii=False), eid))
                son = max(son, uid)
                yeni += 1
            ayar_yaz("eposta_uidvalidity", str(uidv))
            ayar_yaz("eposta_son_uid", str(son))
        finally:
            posta._kapat(m)
        POSTA_DURUM["hata"] = ""
    except posta.PostaHatasi as e:
        POSTA_DURUM["hata"] = str(e)
        raise Hata(400, str(e))
    except (OSError, posta.imaplib.IMAP4.error) as e:
        POSTA_DURUM["hata"] = "E-posta okunamadı: " + str(e)[:200]
        raise Hata(400, POSTA_DURUM["hata"])
    finally:
        POSTA_DURUM["son_kontrol"] = simdi()
        POSTA_DURUM["calisiyor"] = False
        POSTA_KILIT.release()
    return {"yeni": yeni}


def posta_dongusu():
    while True:
        time.sleep(20)
        try:
            if posta_ayarli():
                posta_esitle()
        except Exception:
            pass
        time.sleep(POSTA_ARALIK)


def eposta_getir(eid):
    with baglan() as db:
        r = db.execute("SELECT * FROM eposta WHERE id=?", (eid,)).fetchone()
    if not r:
        raise Hata(404, "E-posta bulunamadı.")
    d = dict(r)
    d["ekler"] = json.loads(d["ekler"] or "[]")
    return d


def ek_onizleme(e):
    png = e["dosya"] + ".onizleme.png"
    if not os.path.exists(png) and not os.path.exists(png + ".yok"):
        if not posta.onizleme_uret(e["dosya"], png):
            open(png + ".yok", "w").close()
    return png if os.path.exists(png) else None


def _ekleri_ise_aktar(is_id, ep, roller, ilerleme):
    """roller: {ek no: rol}. Bıçak önce işlenir. Döner: uyarılar listesi."""
    uyarilar = []
    ekler = {e["no"]: e for e in ep["ekler"]}
    sira = sorted(roller.items(), key=lambda x: 0 if x[1] == "bicak" else (2 if x[1] == "hazir" else 1))
    for no, rol in sira:
        e = ekler.get(int(no))
        if not e or rol == "yok" or not os.path.exists(e["dosya"]):
            continue
        uz = os.path.splitext(e["ad"])[1].lower()
        try:
            if rol == "bicak":
                if uz not in (".pdf", ".eps", ".ai", ".svg"):
                    uyarilar.append(f"{e['ad']}: bıçak izi PDF, EPS, AI ya da SVG olmalı; eklenmedi.")
                    continue
                bicak_isle(is_id, e["dosya"], e["ad"], lambda m, a=e["ad"]: ilerleme(f"{a}: {m}"))
            elif rol == "hazir":
                if uz not in HAZIR_UZANTI:
                    uyarilar.append(f"{e['ad']}: hazır tasarım PDF, AI, EPS ya da SVG olmalı; eklenmedi.")
                    continue
                hazir_isle(is_id, e["dosya"], e["ad"], lambda m, a=e["ad"]: ilerleme(f"{a}: {m}"))
            else:
                if uz not in VEKTOR_UZANTI | RESIM_UZANTI:
                    uyarilar.append(f"{e['ad']}: bu dosya türü malzeme olarak eklenemez.")
                    continue
                ilerleme(f"{e['ad']} ekleniyor…")
                with open(e["dosya"], "rb") as f:
                    varlik_ekle(is_id, rol if rol in ("logo", "foto", "referans", "diger") else "diger", e["ad"], f.read(),
                                kaynak="eposta", ilerleme=lambda m, a=e["ad"]: ilerleme(f"{a}: {m}"))
        except (Hata, illustrator.IllustratorHatasi, OSError, ValueError) as x:
            uyarilar.append(f"{e['ad']}: {getattr(x, 'mesaj', None) or x}")
    return uyarilar


def eposta_is_olustur(eid, ilerleme):
    ep = eposta_getir(eid)
    if ep["is_id"]:
        raise Hata(400, "Bu e-postadan zaten iş oluşturuldu.")
    ilerleme("Ekler hazırlanıyor…")
    m = musteri_klasorleri()
    satirlar = [
        "# E-posta",
        f"Gönderen: {ep['gonderen_ad']} <{ep['gonderen']}>",
        f"Tarih: {ep['tarih']}",
        f"Konu: {ep['konu']}",
        "", "## Metin", (ep["metin"] or "(boş)")[:15000],
        "", "## Ekler",
    ]
    satirlar += [f"{e['no']}. {e['ad']} ({e['tur']}, {round(e['boyut'] / 1024)} KB){' — satır içi küçük görsel, büyük olasılıkla imza' if e['imza'] else ''}"
                 for e in ep["ekler"]] or ["(ek yok)"]
    satirlar += ["", "## Müşteri klasörleri", "Yurtiçi: " + "; ".join(m["Yurtiçi"]), "Yurtdışı: " + "; ".join(m["Yurtdışı"])]
    icerik = [{"type": "text", "text": "\n".join(satirlar)}]
    gorsel = 0
    for e in ep["ekler"]:
        if e["imza"] or gorsel >= 8:
            continue
        png = ek_onizleme(e)
        if png:
            icerik.append({"type": "text", "text": f"Ek {e['no']} önizlemesi: {e['ad']}"})
            icerik.append(ai.resim_blogu(png, en=900))
            gorsel += 1
    ilerleme("Claude e-postayı okuyor…")
    r = ai.yapisal_cagri(baglanti(), ayar("claude_anahtar"), ayar("model", ai.VARSAYILAN_MODEL), ai.EPOSTA_SISTEM, icerik,
                         ai.EPOSTA_SEMA, efor="medium")
    kaplama = ", ".join(k for k in tasarim.KAPLAMALAR if any(k.lower() == str(x).lower() for x in r.get("kaplamalar", [])))
    aciklama = (r.get("aciklama") or "").strip()
    kaynak = f"Kaynak e-posta: {ep['tarih']} · {ep['gonderen_ad'] or ep['gonderen']} · {ep['konu']}"
    d = standartla({"musteri": r.get("musteri", ""), "urun": r.get("urun", ""), "ebat": r.get("ebat", ""), "malzeme": r.get("karton", ""),
                    "ondule": r.get("ondule", ""), "ondule_kalite": r.get("ondule_kalite", ""),
                    "levha_kalitesi": r.get("levha_kalitesi", ""), "adet": r.get("adet", ""),
                    "birlestirme": r.get("birlestirme", ""),
                    "renk_notu": r.get("renk_notu", ""), "laminasyon": kaplama})
    with baglan() as db:
        iid = db.execute(
            "INSERT INTO isler(musteri, bolge, urun, ebat, malzeme, ondule, ondule_kalite, levha_kalitesi, adet, birlestirme, renk_notu, laminasyon, baski_turu, kapsam, sivama, aciklama, karton_ebadi, olusturma, guncelleme) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (nfc(d["musteri"]), r.get("bolge") or "Yurtiçi", nfc(d["urun"]), nfc(d["ebat"]), nfc(d["malzeme"]), nfc(d["ondule"]),
             nfc(d["ondule_kalite"]), nfc(d["levha_kalitesi"]), nfc(d["adet"]), nfc(d["birlestirme"]), nfc(d["renk_notu"]), d["laminasyon"],
             r.get("baski_turu") or "ofset", r.get("kapsam") or "yerlesim", 1 if r.get("sivama") else 0,
             nfc((aciklama + "\n\n" + kaynak).strip()), nfc((r.get("karton_ebadi") or "").strip()), simdi(), simdi()),
        ).lastrowid
        db.execute("UPDATE eposta SET durum='is', is_id=? WHERE id=?", (iid, eid))
    roller = {int(x["no"]): x["rol"] for x in r.get("ekler", []) if isinstance(x.get("no"), int)}
    bicaklar = [n for n, rl in roller.items() if rl == "bicak"]
    for n in bicaklar[1:]:
        roller[n] = "diger"
    uyarilar = _ekleri_ise_aktar(iid, ep, roller, ilerleme)
    eksik = list(r.get("eksikler") or [])
    if r.get("is_degil"):
        eksik.insert(0, "Claude'a göre bu e-posta bir grafik işi olmayabilir: " + (r.get("neden") or ""))
    with baglan() as db:
        db.execute("UPDATE eposta SET notlar=? WHERE id=?", (json.dumps({"eksikler": eksik, "uyarilar": uyarilar}, ensure_ascii=False), eid))
    return {"is_id": iid, "eksikler": eksik, "uyarilar": uyarilar}


def eposta_ise_ekle(eid, is_id, roller, ilerleme):
    ep = eposta_getir(eid)
    is_getir(is_id)
    uyarilar = _ekleri_ise_aktar(is_id, ep, {int(k): v for k, v in roller.items()}, ilerleme)
    with baglan() as db:
        db.execute("UPDATE eposta SET durum='is', is_id=? WHERE id=?", (is_id, eid))
        db.execute("UPDATE isler SET guncelleme=? WHERE id=?", (simdi(), is_id))
    return {"is_id": is_id, "uyarilar": uyarilar}


# ---------------------------------------------------------------- HTTP

class Isleyici(BaseHTTPRequestHandler):
    server_version = "WePackGrafik/1"

    def log_message(self, fmt, *args):
        pass

    def _json(self, veri, kod=200):
        b = json.dumps(veri, ensure_ascii=False).encode()
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _dosya(self, yol, tur=None):
        if not yol or not os.path.isfile(yol):
            return self._json({"hata": "Dosya yok"}, 404)
        tur = tur or TURLER.get(os.path.splitext(yol)[1].lower(), "application/octet-stream")
        with open(yol, "rb") as f:
            b = f.read()
        self.send_response(200)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _govde(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def _jgovde(self):
        b = self._govde()
        return json.loads(b) if b else {}

    def do_GET(self):
        self._yonlendir("GET")

    def do_POST(self):
        self._yonlendir("POST")

    def do_PUT(self):
        self._yonlendir("PUT")

    def do_DELETE(self):
        self._yonlendir("DELETE")

    def _yonlendir(self, yontem):
        u = urlparse(self.path)
        yol = unquote(u.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if not yol.startswith("/api/"):
                if yontem != "GET":
                    return self._json({"hata": "Yok"}, 404)
                hedef = os.path.normpath(os.path.join(STATIK, yol.lstrip("/") or "index.html"))
                if not hedef.startswith(STATIK) or not os.path.isfile(hedef):
                    hedef = os.path.join(STATIK, "index.html")
                return self._dosya(hedef)
            p = yol[5:].strip("/").split("/")
            return self._api(yontem, p, q)
        except Hata as e:
            return self._json({"hata": e.mesaj}, e.kod)
        except (ai.AIHatasi, illustrator.IllustratorHatasi, ValueError) as e:
            return self._json({"hata": str(e)}, 400)
        except Exception as e:
            traceback.print_exc()
            return self._json({"hata": "Beklenmeyen hata: " + str(e)[:300]}, 500)

    def _api(self, Y, p, q):
        # --- genel
        if p == ["durum"]:
            return self._json({"surum": 1, "claude": claude_hazir(), "baglanti": baglanti(), "gemini": bool(ayar("gemini_anahtar")),
                               "pexels": bool(ayar("pexels_anahtar")), "grafik_kok": GRAFIK_KOK,
                               "posta_yeni": posta_yeni_sayisi()})
        if p == ["ayarlar"]:
            if Y == "GET":
                def maske(a):
                    v = ayar(a)
                    return ("•••• " + v[-4:]) if v else ""
                return self._json({"claude_anahtar": maske("claude_anahtar"), "gemini_anahtar": maske("gemini_anahtar"),
                                   "pexels_anahtar": maske("pexels_anahtar"), "model": ayar("model", ai.VARSAYILAN_MODEL),
                                   "efor": ayar("efor", "high"), "gemini_model": ayar("gemini_model", ai.GEMINI_MODEL),
                                   "baglanti": baglanti(), "abonelik": abonelik_durumu(True),
                                   **{k: posta_ayari()[k] for k in ("eposta_sunucu", "eposta_port", "eposta_kullanici")},
                                   "eposta_sifre": "••••••••" if ayar("eposta_sifre") else ""})
            d = self._jgovde()
            for k in ("claude_anahtar", "gemini_anahtar", "pexels_anahtar", "model", "efor", "gemini_model", "baglanti",
                      "eposta_sunucu", "eposta_port", "eposta_kullanici", "eposta_sifre"):
                if k in d and d[k] is not None and not str(d[k]).startswith("••••"):
                    ayar_yaz(k, str(d[k]).strip())
            return self._json({"tamam": True})
        if p == ["ayarlar", "dene"] and Y == "POST":
            if baglanti() == "api":
                model = ai.baglanti_dene(ayar("claude_anahtar"), ayar("model", ai.VARSAYILAN_MODEL))
            else:
                model = ai.baglanti_dene_abonelik(ayar("model", ai.VARSAYILAN_MODEL))
                abonelik_durumu(True)
            return self._json({"tamam": True, "model": model})
        if p == ["ayarlar", "posta-dene"] and Y == "POST":
            a = posta_ayari()
            try:
                adet = posta.dene(a["eposta_sunucu"], a["eposta_port"], a["eposta_kullanici"], a["eposta_sifre"])
            except posta.PostaHatasi as e:
                raise Hata(400, str(e))
            return self._json({"tamam": True, "adet": adet})

        # --- e-posta
        if p == ["posta"] and Y == "GET":
            hepsi = q.get("hepsi") == "1"
            with baglan() as db:
                rows = db.execute("SELECT id, gonderen_ad, gonderen, konu, tarih, substr(metin, 1, 160) AS ozet, ekler, durum, is_id "
                                  "FROM eposta ORDER BY tarih DESC, id DESC LIMIT 400").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                ekler = json.loads(d.pop("ekler") or "[]")
                d["ek_sayisi"] = sum(1 for e in ekler if not e.get("imza"))
                if hepsi or d["ek_sayisi"] or d["durum"] == "is":
                    out.append(d)
            return self._json({"ayarli": posta_ayarli(), **POSTA_DURUM, "epostalar": out})
        if p == ["posta", "yenile"] and Y == "POST":
            return self._json(gorev_baslat("posta", posta_esitle))
        if p[:1] == ["posta"] and len(p) >= 2 and p[1].isdigit():
            eid = int(p[1])
            alt = p[2:]
            if not alt and Y == "GET":
                d = eposta_getir(eid)
                for e in d["ekler"]:
                    e.pop("dosya", None)
                d["notlar"] = json.loads(d["notlar"]) if d.get("notlar") else None
                return self._json(d)
            if not alt and Y == "PUT":
                durum = self._jgovde().get("durum")
                if durum not in ("yeni", "yoksay"):
                    raise Hata(400, "Geçersiz durum.")
                with baglan() as db:
                    db.execute("UPDATE eposta SET durum=? WHERE id=? AND durum!='is'", (durum, eid))
                return self._json({"tamam": True})
            if len(alt) == 3 and alt[0] == "ek" and alt[2] in ("onizleme", "dosya"):
                e = next((x for x in eposta_getir(eid)["ekler"] if x["no"] == int(alt[1])), None)
                if not e:
                    raise Hata(404, "Ek yok.")
                if alt[2] == "dosya":
                    return self._dosya(e["dosya"])
                png = ek_onizleme(e)
                return self._dosya(png) if png else self._json({"hata": "Önizleme yok"}, 404)
            if alt == ["is"] and Y == "POST":
                return self._json(gorev_baslat("eposta-is", eposta_is_olustur, eid))
            if alt == ["ekle"] and Y == "POST":
                d = self._jgovde()
                return self._json(gorev_baslat("eposta-ekle", eposta_ise_ekle, eid, int(d["is_id"]), d.get("roller", {})))
        if p == ["fontlar"] and Y == "POST":
            return self._json(gorev_baslat("fontlar", lambda ilerleme: {"adet": len(fontlar(True))}))
        if p == ["musteriler"]:
            return self._json(musteri_klasorleri())
        if p == ["bicak-kutuphanesi"]:
            return self._json(bicak_kutuphanesi(q.get("q", "")))
        if p[:1] == ["gorev"] and len(p) == 2:
            g = GOREVLER.get(p[1])
            if not g:
                raise Hata(404, "Görev yok.")
            return self._json({**g, "sure": int(time.time() - g["baslangic"])})
        if p == ["ac"] and Y == "POST":
            d = self._jgovde()
            hedef = os.path.realpath(d.get("yol", ""))
            izinli = [os.path.realpath(GRAFIK_KOK), os.path.realpath(VERI)]
            if not any(hedef.startswith(i) for i in izinli) or not os.path.exists(hedef):
                raise Hata(400, "Bu dosya açılamaz.")
            arg = ["open", "-R", hedef] if d.get("finder") else (["open", "-a", "Adobe Illustrator", hedef] if d.get("illustrator") else ["open", hedef])
            subprocess.run(arg, check=False)
            return self._json({"tamam": True})

        # --- işler
        if p == ["isler"]:
            if Y == "GET":
                with baglan() as db:
                    rows = db.execute(
                        "SELECT i.id, i.musteri, i.urun, i.bicak_kodu, i.baski_turu, i.durum, i.guncelleme, i.bolge, "
                        "(SELECT MAX(no) FROM surumler s WHERE s.is_id=i.id) AS son_surum, "
                        "(SELECT MAX(onay_no) FROM ciktilar c WHERE c.is_id=i.id) AS son_onay "
                        "FROM isler i ORDER BY i.guncelleme DESC").fetchall()
                return self._json([dict(r) for r in rows])
            d = standartla(self._jgovde())
            with baglan() as db:
                iid = db.execute(
                    "INSERT INTO isler(musteri, bolge, urun, baski_turu, kapsam, sivama, olusturma, guncelleme) VALUES(?,?,?,?,?,?,?,?)",
                    (nfc(d.get("musteri", "")), d.get("bolge", "Yurtiçi"), nfc(d.get("urun", "")), d.get("baski_turu", "ofset"),
                     d.get("kapsam", "yerlesim"), 1 if d.get("sivama") else 0, simdi(), simdi()),
                ).lastrowid
            return self._json({"id": iid})
        if p[:1] == ["isler"] and len(p) >= 2:
            iid = int(p[1])
            alt = p[2:]
            if not alt:
                if Y == "GET":
                    is_ = is_getir(iid)
                    with baglan() as db:
                        s = [dict(r) for r in db.execute("SELECT no, istek, temel_no, aciklama, uyarilar, kullanim, olusturma, svg, bicak_ref FROM surumler WHERE is_id=? ORDER BY no", (iid,))]
                        c = [dict(r) for r in db.execute("SELECT * FROM ciktilar WHERE is_id=? ORDER BY onay_no", (iid,))]
                    v_hepsi = varliklar_getir(iid)
                    for x in s:
                        hv_ = hazir_bul({"svg": x.pop("svg") or ""}, v_hepsi)
                        x["bicaksiz"] = bool(hv_ and hv_["bilgi"]["hazir"].get("mod") == "bicaksiz")
                        br_ = x.pop("bicak_ref", None)
                        x["eski_bicak"] = (not x["bicaksiz"]) and surum_bicak_eski(is_, {"bicak_ref": json.loads(br_) if br_ else None})
                        x["uyarilar"] = json.loads(x["uyarilar"] or "[]")
                        x["tasma_haritasi"] = os.path.exists(os.path.join(ISLER, str(iid), "surumler", f"{x['no']}_tasma.png"))
                        x["illustrator_png"] = os.path.exists(os.path.join(ISLER, str(iid), "surumler", f"{x['no']}.png"))
                        k = json.loads(x.pop("kullanim")) if x.get("kullanim") else None
                        x["maliyet"] = maliyet(k)
                    for x in c:
                        x["uyarilar"] = json.loads(x["uyarilar"] or "[]")
                    v = list(varliklar_getir(iid).values())
                    is_["makas"] = makas_bilgi(is_)
                    return self._json({"is": is_, "surumler": s, "ciktilar": c, "varliklar": v})
                if Y == "PUT":
                    d = standartla(self._jgovde())
                    alanlar = ["musteri", "bolge", "urun", "bicak_kodu", "ebat", "baski_turu", "renk_sayisi", "renk_notu",
                               "malzeme", "ondule", "ondule_kalite", "levha_kalitesi", "adet", "birlestirme", "laminasyon", "kapsam", "aciklama", "durum", "onaylanan_surum", "onaylanan_onay", "sivama",
                               "karton_ebadi", "makas_elle", "barkod"]
                    if "makas_elle" in d:
                        try:
                            d["makas_elle"] = float(str(d["makas_elle"]).replace(",", ".")) if d["makas_elle"] not in (None, "") else None
                        except ValueError:
                            d["makas_elle"] = None
                        if d["makas_elle"] is not None and d["makas_elle"] <= 0:
                            d["makas_elle"] = None
                    set_, deg = [], []
                    for a in alanlar:
                        if a in d:
                            set_.append(f"{a}=?")
                            deg.append(nfc(d[a]) if isinstance(d[a], str) else d[a])
                    if d.get("durum") == "onaylandi":
                        set_.append("onay_tarihi=?")
                        deg.append(simdi())
                    if set_:
                        with baglan() as db:
                            db.execute(f"UPDATE isler SET {', '.join(set_)}, guncelleme=? WHERE id=?", deg + [simdi(), iid])
                    return self._json({"tamam": True, "degerler": {a: d[a] for a in BASLIK_ALANLARI if a in d},
                                       "makas": makas_bilgi(is_getir(iid))})
                if Y == "DELETE":
                    with baglan() as db:
                        db.execute("DELETE FROM varliklar WHERE is_id=?", (iid,))
                        db.execute("DELETE FROM surumler WHERE is_id=?", (iid,))
                        db.execute("DELETE FROM ciktilar WHERE is_id=?", (iid,))
                        db.execute("DELETE FROM isler WHERE id=?", (iid,))
                    shutil.rmtree(os.path.join(ISLER, str(iid)), ignore_errors=True)
                    return self._json({"tamam": True})
            if alt == ["bicak"] and Y == "POST":
                if self.headers.get("X-Dosya-Adi"):
                    ad = unquote(self.headers["X-Dosya-Adi"])
                    if os.path.splitext(ad)[1].lower() not in (".pdf", ".eps", ".ai", ".svg"):
                        raise Hata(400, "Bıçak izi PDF, EPS, AI ya da SVG olmalı.")
                    gecici = is_klasoru(iid, "gecici_bicak" + os.path.splitext(ad)[1].lower())
                    with open(gecici, "wb") as f:
                        f.write(self._govde())
                    return self._json(gorev_baslat("bicak", bicak_isle, iid, gecici, ad))
                d = self._jgovde()
                kaynak = os.path.realpath(d.get("yol", ""))
                if not kaynak.startswith(os.path.realpath(BICAK_KOK)) or not os.path.isfile(kaynak):
                    raise Hata(400, "Bıçak izi bulunamadı.")
                return self._json(gorev_baslat("bicak", bicak_isle, iid, kaynak, os.path.basename(kaynak)))
            if alt == ["hazir"] and Y == "POST":
                ad = unquote(self.headers.get("X-Dosya-Adi", "dosya"))
                if os.path.splitext(ad)[1].lower() not in HAZIR_UZANTI:
                    raise Hata(400, "Hazır tasarım PDF, AI, EPS ya da SVG olmalı.")
                gecici = is_klasoru(iid, "gecici_hazir" + os.path.splitext(ad)[1].lower())
                with open(gecici, "wb") as f:
                    f.write(self._govde())
                return self._json(gorev_baslat("hazir", hazir_isle, iid, gecici, ad))
            if alt == ["bicak", "roller"] and Y == "PUT":
                is_ = is_getir(iid)
                b = is_["bicak"]
                b["roller"].update(self._jgovde())
                for g in b["gruplar"]:
                    g["rol"] = b["roller"].get(g["anahtar"], g["rol"])
                with open(is_klasoru(iid, "bicak", "ham.json"), encoding="utf-8") as f:
                    ham = json.load(f)
                b.update(bicak_yenile(iid, ham, b["roller"]))
                with baglan() as db:
                    db.execute("UPDATE isler SET bicak=?, guncelleme=? WHERE id=?", (json.dumps(b, ensure_ascii=False), simdi(), iid))
                return self._json(b)
            if alt == ["bicak", "svg"]:
                geo = geo_getir(is_getir(iid))
                G, H = geo["genislik"], geo["yukseklik"]
                svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-3 -3 {G + 6} {H + 6}">{bicak.svg_katman(geo, 0.4)}</svg>')
                b = svg.encode()
                self.send_response(200)
                self.send_header("Content-Type", "image/svg+xml")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
                return
            if alt == ["bicak", "orijinal"]:
                return self._dosya(is_klasoru(iid, "bicak", "orijinal.png"))
            if alt == ["varlik"] and Y == "POST":
                tur = q.get("tur", "logo")
                if tur == "metin":
                    d = self._jgovde()
                    with baglan() as db:
                        vid = db.execute("INSERT INTO varliklar(is_id, tur, ad, metin, aciklama, olusturma) VALUES(?,?,?,?,?,?)",
                                         (iid, "metin", guvenli_ad(d.get("ad") or "Metin", 80), d.get("metin", ""), d.get("aciklama", ""), simdi())).lastrowid
                    return self._json({"id": vid})
                ad = unquote(self.headers.get("X-Dosya-Adi", "dosya"))
                veri = self._govde()
                aciklama = unquote(self.headers.get("X-Aciklama", ""))
                if os.path.splitext(ad)[1].lower() in VEKTOR_UZANTI:
                    return self._json(gorev_baslat("varlik", lambda ilerleme: varlik_ekle(iid, tur, ad, veri, aciklama=aciklama, ilerleme=ilerleme)))
                return self._json(varlik_ekle(iid, tur, ad, veri, aciklama=aciklama))
            if alt == ["foto-ara"]:
                return self._json(ai.pexels_ara(ayar("pexels_anahtar"), q.get("q", ""), int(q.get("sayfa", 1))))
            if alt == ["foto-ekle"] and Y == "POST":
                d = self._jgovde()
                veri = ai.indir(d["url"])
                ad = guvenli_ad(d.get("ad") or "pexels", 50) + ".jpg"
                return self._json(varlik_ekle(iid, "foto", ad, veri, kaynak="pexels", aciklama=d.get("aciklama", "")))
            if alt == ["foto-uret"] and Y == "POST":
                d = self._jgovde()

                def uret(ilerleme):
                    ilerleme("Gemini fotoğrafı üretiyor…")
                    veri = ai.foto_uret(ayar("gemini_anahtar"), d["istem"], d.get("oran", "1:1"), ayar("gemini_model", ai.GEMINI_MODEL))
                    return varlik_ekle(iid, "foto", guvenli_ad(d["istem"], 40) + ".png", veri, kaynak="gemini", aciklama=d["istem"])

                return self._json(gorev_baslat("foto", uret))
            if alt == ["tasarla"] and Y == "POST":
                d = self._jgovde()
                return self._json(gorev_baslat("tasarla", tasarla, iid, d.get("istek", ""), d.get("temel_no")))
            if len(alt) >= 2 and alt[0] == "surum":
                no = int(alt[1])
                if len(alt) == 2:
                    return self._json(surum_getir(iid, no))
                if alt[2] == "svg":
                    is_ = is_getir(iid)
                    s_, v_ = surum_getir(iid, no), varliklar_getir(iid)
                    svg = tasarim.birlestir(s_, surum_geo(is_, s_, v_), v_, "onizleme", bicak_ekle=True)
                    b = svg.encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/svg+xml")
                    self.send_header("Content-Length", str(len(b)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(b)
                    return
                if alt[2] == "png":
                    return self._dosya(is_klasoru(iid, "surumler", f"{no}.png"))
                if alt[2] == "tasma":
                    return self._dosya(is_klasoru(iid, "surumler", f"{no}_tasma.png"))
                if alt[2] == "kontrol" and Y == "POST":
                    is_ = is_getir(iid)
                    s_ = surum_getir(iid, no)
                    v_ = varliklar_getir(iid)
                    return self._json(gorev_baslat("kontrol", lambda ilerleme: {"uyarilar": surum_render(iid, no, surum_geo(is_, s_, v_), v_, s_, is_=is_)}))
                if alt[2] == "duzenle" and Y == "POST":
                    d = self._jgovde()
                    return self._json(svg_kaydet(iid, no, d["svg"], d.get("renkler")))
                if alt[2] == "cikti" and Y == "POST":
                    d = self._jgovde()
                    return self._json(gorev_baslat("cikti", cikti_al, iid, no, d.get("not", ""), bool(d.get("yalniz_onay"))))
            if len(alt) == 3 and alt[0] == "cikti":
                with baglan() as db:
                    c = db.execute("SELECT * FROM ciktilar WHERE id=? AND is_id=?", (int(alt[1]), iid)).fetchone()
                if not c:
                    raise Hata(404, "Çıktı yok.")
                return self._dosya(c["onay_png"] if alt[2] == "onay" else c["baski_png"])
        if p[:1] == ["varlik"] and len(p) >= 3:
            vid = int(p[1])
            with baglan() as db:
                v = db.execute("SELECT * FROM varliklar WHERE id=?", (vid,)).fetchone()
            if not v:
                raise Hata(404, "Varlık yok.")
            if p[2] == "onizleme":
                if v["vektor"] and q.get("tur") != "png" and os.path.exists(v["vektor"]):
                    return self._dosya(v["vektor"], "image/svg+xml")
                return self._dosya(v["onizleme"] or v["dosya"])
            if p[2] == "kaynak":
                return self._dosya(v["onizleme"] if v["kaynak"] == "vektorlestirildi" else v["onizleme"])
            if p[2] == "vektor" and Y == "POST":
                d = self._jgovde()
                return self._json(gorev_baslat("vektor", logo_vektorlestir, vid, int(d.get("renk", 6)), d.get("mod", "renk")))
            if p[2] == "vektor-geri" and Y == "POST":
                with baglan() as db:
                    db.execute("UPDATE varliklar SET vektor=NULL, kaynak='yuklendi', onizleme=dosya || '.onizleme.png' WHERE id=?", (vid,))
                return self._json({"tamam": True})
            if p[2] == "sil" and Y == "POST":
                with baglan() as db:
                    db.execute("UPDATE varliklar SET silindi=1 WHERE id=?", (vid,))
                return self._json({"tamam": True})
            if p[2] == "guncelle" and Y == "PUT":
                d = self._jgovde()
                with baglan() as db:
                    for a in ("tur", "aciklama", "metin", "ad"):
                        if a in d:
                            db.execute(f"UPDATE varliklar SET {a}=? WHERE id=?", (d[a], vid))
                return self._json({"tamam": True})
        raise Hata(404, "Bilinmeyen adres: /api/" + "/".join(p))


def main():
    kur()
    yedekle()
    if os.environ.get("GRAFIK_POSTA_KAPALI") != "1":
        threading.Thread(target=posta_dongusu, daemon=True).start()
    sunucu = ThreadingHTTPServer(("127.0.0.1", PORT), Isleyici)
    sunucu.daemon_threads = True
    print(f"WePack Grafik http://127.0.0.1:{PORT}", flush=True)
    sunucu.serve_forever()


if __name__ == "__main__":
    main()
