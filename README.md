# WePack Grafik

Yerel kutu grafiği ve baskı onay PDF aracı (Claude + Adobe Illustrator).

- Sunucu: `server.py` (127.0.0.1:8770), arayüz `static/`
- Illustrator betikleri: `jsx/`
- Mac uygulaması: `mac/main.swift`, derleme `mac/derle.sh`

Kurulum: `python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt`

`veri/` (işler, grafik.db, API anahtarları) depoya alınmaz.
