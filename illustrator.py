"""Illustrator'ı AppleScript üzerinden ExtendScript betikleriyle çalıştırır."""
import json
import os
import subprocess
import tempfile
import threading
import time

KLASOR = os.path.dirname(os.path.abspath(__file__))
JSX = os.path.join(KLASOR, "jsx")
_KILIT = threading.Lock()  # Illustrator aynı anda tek iş yapar


class IllustratorHatasi(Exception):
    pass


def _osa(*satirlar, zaman=20):
    try:
        r = subprocess.run(["osascript"] + [a for s in satirlar for a in ("-e", s)], capture_output=True, text=True, timeout=zaman)
        return r.stdout.strip()
    except (subprocess.SubprocessError, OSError):
        return ""


_UYKU_KAPALI = False


def uyku_kapat():
    """macOS App Nap gizli Illustrator'ı yavaşlatmasın (bir sonraki Illustrator açılışında geçerli)."""
    global _UYKU_KAPALI
    if not _UYKU_KAPALI:
        subprocess.run(["defaults", "write", "com.adobe.illustrator", "NSAppSleepDisabled", "-bool", "YES"], check=False)
        _UYKU_KAPALI = True


def arka_planda_tut():
    """Illustrator'ı ekranda göstermeden çalıştırır: kapalıysa gizli açar; açık ama kullanıcı başka uygulamadaysa gizler.
    Kullanıcı o an Illustrator'da çalışıyorsa dokunmaz."""
    uyku_kapat()
    calisiyor = _osa('application "Adobe Illustrator" is running') == "true"
    if not calisiyor:
        subprocess.run(["open", "-g", "-j", "-a", "Adobe Illustrator"], check=False)
        for _ in range(120):
            time.sleep(1)
            if _osa('application "Adobe Illustrator" is running') == "true":
                break
        time.sleep(3)
    on = _osa('tell application "System Events" to get name of first process whose frontmost is true')
    if on != "Adobe Illustrator":
        _osa('tell application "System Events" to set visible of process "Adobe Illustrator" to false')


def hazir_bekle(sure=240):
    """Illustrator Apple olaylarına yanıt verene kadar bekler (meşgulken komut gönderilirse derleme hatası çıkıyordu)."""
    son = time.time() + sure
    while time.time() < son:
        try:
            r = subprocess.run(["osascript", "-e", 'with timeout of 25 seconds', "-e", 'tell application "Adobe Illustrator" to «event miscDjxM» "1"', "-e", 'end timeout'],
                               capture_output=True, text=True, timeout=30)
            if r.returncode == 0:
                return True
        except subprocess.TimeoutExpired:
            pass
        time.sleep(3)
    raise IllustratorHatasi("Illustrator yanıt vermiyor (meşgul ya da açık bir pencere bekliyor). "
                            "Illustrator'da açık bir uyarı varsa kapatın ya da Illustrator'ı yeniden başlatıp tekrar deneyin.")


def calistir(betik, parametreler=None, zaman_asimi=900):
    with open(os.path.join(JSX, "lib.jsx"), encoding="utf-8") as f:
        lib = f.read()
    with open(os.path.join(JSX, betik), encoding="utf-8") as f:
        govde = f.read()
    # hata olursa betiğin açtığı belgeleri kapat (açık kalan belge sonraki denemeleri bozuyordu)
    kod = ("var P = " + json.dumps(parametreler or {}, ensure_ascii=False) + ";\n" + lib + "\ntry {\n" + govde
           + "\n} catch (_wpkHata) { wpkTemizle(); throw new Error((_wpkHata.message || String(_wpkHata))"
           + " + (_wpkHata.line ? \" (satir \" + _wpkHata.line + \")\" : \"\")); }")
    fd, yol = tempfile.mkstemp(suffix=".jsx", prefix="wepack_")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("﻿" + kod)  # BOM: ExtendScript dosyayı UTF-8 okusun
    try:
        with _KILIT:
            if os.environ.get("GRAFIK_ILLUSTRATOR_GORUNUR") != "1":
                arka_planda_tut()
            hazir_bekle()
            r = subprocess.run(
                [
                    "osascript",
                    "-e", "on run argv",
                    "-e", "set f to (POSIX file (item 1 of argv)) as alias",
                    "-e", f"with timeout of {zaman_asimi} seconds",
                    # ham olay kodu (do javascript = miscDjxM): Illustrator meşgulken sözlüğü okunamayınca "syntax error" vermesin
                    "-e", 'tell application "Adobe Illustrator" to «event miscDjxM» f',
                    "-e", "end timeout",
                    "-e", "end run",
                    yol,
                ],
                capture_output=True, text=True, timeout=zaman_asimi + 30,
            )
    finally:
        os.unlink(yol)
    if r.returncode != 0:
        mesaj = (r.stderr or r.stdout or "").strip()
        if "-1712" in mesaj:
            mesaj = "Illustrator zamanında yanıt vermedi (zaman aşımı). Illustrator'da açık bir uyarı olup olmadığına bakıp tekrar deneyin."
        elif "-1743" in mesaj or "not allowed" in mesaj.lower():
            mesaj = "Illustrator'ı yönetme izni yok. Sistem Ayarları › Gizlilik ve Güvenlik › Otomasyon'dan WePack Grafik için Adobe Illustrator'ı açın."
        raise IllustratorHatasi(mesaj)
    cikti = r.stdout.strip()
    try:
        return json.loads(cikti)
    except ValueError:
        raise IllustratorHatasi("Illustrator beklenmeyen yanıt verdi: " + cikti[:500])
