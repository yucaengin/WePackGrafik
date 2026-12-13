// WePack Grafik — Dock uygulaması: yerel sunucuyu başlatır ve arayüzü pencerede gösterir.
import Cocoa
import WebKit

let PORT = 8770
let KLASOR = (NSHomeDirectory() as NSString).appendingPathComponent("Library/Application Support/WePack/Grafik")
let ADRES = URL(string: "http://127.0.0.1:\(PORT)/")!

final class Uygulama: NSObject, NSApplicationDelegate, WKUIDelegate, WKNavigationDelegate, NSWindowDelegate {
    var pencere: NSWindow!
    var web: WKWebView!
    var sunucu: Process?

    func applicationDidFinishLaunching(_ n: Notification) {
        menuKur()
        let ayar = WKWebViewConfiguration()
        ayar.preferences.setValue(true, forKey: "developerExtrasEnabled")
        web = WKWebView(frame: .zero, configuration: ayar)
        web.uiDelegate = self
        web.navigationDelegate = self
        web.allowsMagnification = true
        pencere = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1560, height: 980),
                           styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        pencere.title = "WePack Grafik"
        pencere.contentView = web
        pencere.delegate = self
        pencere.center()
        pencere.setFrameAutosaveName("WePackGrafikPencere")
        pencere.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        web.loadHTMLString("<html><body style='font:15px -apple-system;color:#0a4c7e;display:flex;align-items:center;justify-content:center;height:90vh'>WePack Grafik açılıyor…</body></html>", baseURL: nil)
        DispatchQueue.global().async { self.sunucuyuHazirla() }
    }

    func calisiyorMu() -> Bool {
        var istek = URLRequest(url: ADRES.appendingPathComponent("api/durum"))
        istek.timeoutInterval = 1.0
        let sem = DispatchSemaphore(value: 0)
        var tamam = false
        URLSession.shared.dataTask(with: istek) { _, yanit, _ in
            tamam = (yanit as? HTTPURLResponse)?.statusCode == 200
            sem.signal()
        }.resume()
        _ = sem.wait(timeout: .now() + 2)
        return tamam
    }

    func sunucuyuHazirla() {
        if !calisiyorMu() {
            let p = Process()
            p.executableURL = URL(fileURLWithPath: KLASOR + "/.venv/bin/python")
            p.arguments = [KLASOR + "/server.py"]
            p.currentDirectoryURL = URL(fileURLWithPath: KLASOR)
            let gunlukKlasor = (NSHomeDirectory() as NSString).appendingPathComponent("Library/Logs/wepack")
            try? FileManager.default.createDirectory(atPath: gunlukKlasor, withIntermediateDirectories: true)
            let gunluk = gunlukKlasor + "/grafik.log"
            if !FileManager.default.fileExists(atPath: gunluk) { FileManager.default.createFile(atPath: gunluk, contents: nil) }
            if let h = FileHandle(forWritingAtPath: gunluk) { h.seekToEndOfFile(); p.standardOutput = h; p.standardError = h }
            do { try p.run(); sunucu = p } catch {
                DispatchQueue.main.async { self.hata("Sunucu başlatılamadı: \(error.localizedDescription)") }
                return
            }
            for _ in 0..<60 { if calisiyorMu() { break }; Thread.sleep(forTimeInterval: 0.25) }
        }
        DispatchQueue.main.async {
            if self.calisiyorMu() { self.web.load(URLRequest(url: ADRES)) }
            else { self.hata("Sunucu yanıt vermedi. Günlük: ~/Library/Logs/wepack/grafik.log") }
        }
    }

    func hata(_ m: String) {
        let a = NSAlert(); a.messageText = "WePack Grafik"; a.informativeText = m; a.runModal()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ n: Notification) {
        if let p = sunucu, p.isRunning { p.terminate() }
    }

    // dış bağlantılar tarayıcıda açılsın
    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if let u = a.request.url, let h = u.host, h != "127.0.0.1", u.scheme?.hasPrefix("http") == true {
            NSWorkspace.shared.open(u); decisionHandler(.cancel); return
        }
        decisionHandler(.allow)
    }

    func webView(_ w: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction, windowFeatures f: WKWindowFeatures) -> WKWebView? {
        if let u = a.request.url { NSWorkspace.shared.open(u) }
        return nil
    }

    func webView(_ w: WKWebView, runOpenPanelWith p: WKOpenPanelParameters, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = p.allowsMultipleSelection
        panel.canChooseDirectories = false
        panel.beginSheetModal(for: pencere) { r in completionHandler(r == .OK ? panel.urls : nil) }
    }

    func webView(_ w: WKWebView, runJavaScriptAlertPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = NSAlert(); a.messageText = m; a.beginSheetModal(for: pencere) { _ in completionHandler() }
    }

    func webView(_ w: WKWebView, runJavaScriptConfirmPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert(); a.messageText = m
        a.addButton(withTitle: "Tamam"); a.addButton(withTitle: "Vazgeç")
        a.beginSheetModal(for: pencere) { r in completionHandler(r == .alertFirstButtonReturn) }
    }

    @objc func yenile() { web.reload() }

    func menuKur() {
        let ana = NSMenu()
        let uyg = NSMenuItem(); ana.addItem(uyg)
        let um = NSMenu()
        um.addItem(withTitle: "WePack Grafik Hakkında", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        um.addItem(.separator())
        um.addItem(withTitle: "Gizle", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        um.addItem(withTitle: "WePack Grafik'ten Çık", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        uyg.submenu = um
        let duz = NSMenuItem(); ana.addItem(duz)
        let dm = NSMenu(title: "Düzen")
        dm.addItem(withTitle: "Geri Al", action: Selector(("undo:")), keyEquivalent: "z")
        dm.addItem(withTitle: "Yinele", action: Selector(("redo:")), keyEquivalent: "Z")
        dm.addItem(.separator())
        dm.addItem(withTitle: "Kes", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        dm.addItem(withTitle: "Kopyala", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        dm.addItem(withTitle: "Yapıştır", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        dm.addItem(withTitle: "Tümünü Seç", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        duz.submenu = dm
        let gor = NSMenuItem(); ana.addItem(gor)
        let gm = NSMenu(title: "Görünüm")
        gm.addItem(withTitle: "Yenile", action: #selector(yenile), keyEquivalent: "r")
        gm.addItem(withTitle: "Tam Ekran", action: #selector(NSWindow.toggleFullScreen(_:)), keyEquivalent: "f")
        gor.submenu = gm
        let pen = NSMenuItem(); ana.addItem(pen)
        let pm = NSMenu(title: "Pencere")
        pm.addItem(withTitle: "Küçült", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        pm.addItem(withTitle: "Kapat", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        pen.submenu = pm
        NSApp.mainMenu = ana
    }
}

let app = NSApplication.shared
let temsilci = Uygulama()
app.delegate = temsilci
app.setActivationPolicy(.regular)
app.run()
