import Foundation
import Capacitor
import AVFoundation
import UIKit
import WebKit

// Нативные мелочи «Нард»:
//  keepAwake({on}) — экран не гаснет, пока идёт партия;
//  звук игры не прерывает музыку/подкаст и молчит в беззвучном режиме (категория ambient);
//  oldProgress() — прогресс из прежней версии, которая открывала сайт (у него своё хранилище);
//  splashDone({ms}) — убрать картинку запуска: она лежит поверх страницы, пока та не нарисуется (иначе мигает чёрный экран);
//  setIcon({name}) / getIcon() — золотая и серебряная иконки за турниры двора.
@objc(NardyNativePlugin)
public class NardyNativePlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "NardyNativePlugin"
    public let jsName = "NardyNative"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "keepAwake", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "oldProgress", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "splashDone", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "setIcon", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "getIcon", returnType: CAPPluginReturnPromise)
    ]

    override public func load() {
        try? AVAudioSession.sharedInstance().setCategory(.ambient, mode: .default, options: [.mixWithOthers])
        try? AVAudioSession.sharedInstance().setActive(true)
        coverWithSplash()
    }

    // Та же картинка и так же вписана, что в LaunchScreen, — подмену не видно. Если страница не отозвалась, уйдёт сама
    private var splash: UIImageView?
    private func coverWithSplash() {
        guard let web = bridge?.webView, let img = UIImage(named: "Splash") else { return }
        let v = UIImageView(image: img)
        v.contentMode = .scaleAspectFill
        v.clipsToBounds = true
        v.translatesAutoresizingMaskIntoConstraints = false
        web.addSubview(v)
        NSLayoutConstraint.activate([
            v.topAnchor.constraint(equalTo: web.topAnchor), v.bottomAnchor.constraint(equalTo: web.bottomAnchor),
            v.leadingAnchor.constraint(equalTo: web.leadingAnchor), v.trailingAnchor.constraint(equalTo: web.trailingAnchor)
        ])
        splash = v
        DispatchQueue.main.asyncAfter(deadline: .now() + 5) { [weak self] in self?.uncover(0.3) }
    }
    private func uncover(_ seconds: Double) {
        guard let v = splash else { return }
        splash = nil
        UIView.animate(withDuration: seconds, animations: { v.alpha = 0 }, completion: { _ in v.removeFromSuperview() })
    }
    @objc func splashDone(_ call: CAPPluginCall) {
        let ms = call.getDouble("ms") ?? 300
        DispatchQueue.main.async {
            self.uncover(ms / 1000)
            call.resolve()
        }
    }

    @objc func keepAwake(_ call: CAPPluginCall) {
        let on = call.getBool("on") ?? true
        DispatchQueue.main.async {
            UIApplication.shared.isIdleTimerDisabled = on
            call.resolve()
        }
    }

    // Невидимая страница прежнего сайта: только с неё видно его localStorage и вход Firebase (indexedDB)
    private var mover: ProgressMover?
    @objc func oldProgress(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            guard self.mover == nil else { call.reject("busy"); return }
            let m = ProgressMover { [weak self] json in
                self?.mover = nil
                if let j = json { call.resolve(["data": j]) } else { call.reject("unavailable") }
            }
            self.mover = m
            m.start(in: self.bridge?.viewController?.view)
        }
    }

    @objc func setIcon(_ call: CAPPluginCall) {
        let raw = call.getString("name") ?? ""
        let name: String? = raw.isEmpty ? nil : raw
        DispatchQueue.main.async {
            guard UIApplication.shared.supportsAlternateIcons else { call.reject("unsupported"); return }
            UIApplication.shared.setAlternateIconName(name) { error in
                if let e = error { call.reject(e.localizedDescription) } else { call.resolve() }
            }
        }
    }

    @objc func getIcon(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            call.resolve(["name": UIApplication.shared.alternateIconName ?? ""])
        }
    }
}

final class ProgressMover: NSObject, WKNavigationDelegate {
    private static let page = URL(string: "https://angel3330506.github.io/nardy/privacy.html")!
    private static let js = """
    const ls = {}; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); ls[k] = localStorage.getItem(k); }
    let fb = [];
    try {
      const names = (await indexedDB.databases()).map(d => d.name);
      if (names.includes('firebaseLocalStorageDb')) {
        const db = await new Promise((ok, no) => { const r = indexedDB.open('firebaseLocalStorageDb'); r.onsuccess = () => ok(r.result); r.onerror = no; });
        fb = await new Promise((ok, no) => { const r = db.transaction('firebaseLocalStorage').objectStore('firebaseLocalStorage').getAll(); r.onsuccess = () => ok(r.result); r.onerror = no; });
        db.close();
      }
    } catch (e) {}
    return JSON.stringify({ ls, fb });
    """
    private var web: WKWebView?
    private var done: ((String?) -> Void)?
    init(_ done: @escaping (String?) -> Void) { self.done = done }

    func start(in view: UIView?) {
        let w = WKWebView(frame: CGRect(x: 0, y: 0, width: 1, height: 1), configuration: WKWebViewConfiguration())
        w.isHidden = true
        w.navigationDelegate = self
        view?.addSubview(w)
        web = w
        w.load(URLRequest(url: ProgressMover.page, timeoutInterval: 10))
        DispatchQueue.main.asyncAfter(deadline: .now() + 15) { [weak self] in self?.finish(nil) }
    }
    private func finish(_ s: String?) {
        guard let d = done else { return }
        done = nil
        web?.navigationDelegate = nil; web?.stopLoading(); web?.removeFromSuperview(); web = nil
        d(s)
    }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        // открылась не та страница (например, вход в чужой Wi-Fi) — попробуем в другой раз
        guard webView.url?.host == ProgressMover.page.host else { finish(nil); return }
        webView.callAsyncJavaScript(ProgressMover.js, arguments: [:], in: nil, in: .defaultClient) { [weak self] r in
            if case .success(let v) = r { self?.finish(v as? String) } else { self?.finish(nil) }
        }
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { finish(nil) }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { finish(nil) }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { finish(nil) }
}
