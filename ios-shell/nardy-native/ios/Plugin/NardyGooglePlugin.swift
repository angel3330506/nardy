import Foundation
import Capacitor
import GoogleSignIn

// Вход через Google в айфоновском приложении «Нарды» (GoogleSignIn).
// signIn() → {idToken, accessToken}: страница входит в Firebase сама (signInWithCredential).
// Клиент — «iOS client for am.nardy.game» проекта nardy-c0996: GIDClientID и URL-схема прописаны в Info.plist (ios.yml).
@objc(NardyGooglePlugin)
public class NardyGooglePlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "NardyGooglePlugin"
    public let jsName = "NardyGoogle"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "signIn", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "signOut", returnType: CAPPluginReturnPromise)
    ]

    override public func load() {
        NotificationCenter.default.addObserver(self, selector: #selector(openURL(_:)), name: .capacitorOpenURL, object: nil)
    }

    @objc func openURL(_ note: Notification) {
        guard let o = note.object as? [String: Any], let url = o["url"] as? URL else { return }
        _ = GIDSignIn.sharedInstance.handle(url)
    }

    @objc func signIn(_ call: CAPPluginCall) {
        guard let id = Bundle.main.object(forInfoDictionaryKey: "GIDClientID") as? String else { call.reject("no-client-id"); return }
        DispatchQueue.main.async {
            guard let vc = self.bridge?.viewController else { call.reject("no-view"); return }
            GIDSignIn.sharedInstance.configuration = GIDConfiguration(clientID: id)
            GIDSignIn.sharedInstance.signIn(withPresenting: vc) { result, error in
                if let e = error as NSError? {
                    let cancel = e.domain == kGIDSignInErrorDomain && e.code == GIDSignInError.canceled.rawValue
                    call.reject(cancel ? "canceled" : e.localizedDescription, cancel ? "canceled" : nil)
                    return
                }
                guard let r = result, let t = r.user.idToken?.tokenString else { call.reject("no-token"); return }
                call.resolve(["idToken": t, "accessToken": r.user.accessToken.tokenString])
            }
        }
    }

    @objc func signOut(_ call: CAPPluginCall) {
        GIDSignIn.sharedInstance.signOut()
        call.resolve()
    }
}
