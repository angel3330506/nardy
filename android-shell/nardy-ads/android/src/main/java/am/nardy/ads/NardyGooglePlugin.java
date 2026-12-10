package am.nardy.ads;

import android.app.Activity;
import android.os.CancellationSignal;
import androidx.core.content.ContextCompat;
import androidx.credentials.ClearCredentialStateRequest;
import androidx.credentials.Credential;
import androidx.credentials.CredentialManager;
import androidx.credentials.CredentialManagerCallback;
import androidx.credentials.CustomCredential;
import androidx.credentials.GetCredentialRequest;
import androidx.credentials.GetCredentialResponse;
import androidx.credentials.exceptions.ClearCredentialException;
import androidx.credentials.exceptions.GetCredentialCancellationException;
import androidx.credentials.exceptions.GetCredentialException;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption;
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential;

/**
 * Вход через Google в Android-приложении «Нарды» (Credential Manager).
 * signIn() → {idToken}: токен отдаём странице, а она входит в Firebase сама (signInWithCredential).
 * Клиент — «Web client» проекта Firebase nardy-c0996; Android-клиент с SHA-1 ключа подписи создан там же.
 */
@CapacitorPlugin(name = "NardyGoogle")
public class NardyGooglePlugin extends Plugin {
    static final String WEB_CLIENT_ID = "35601586775-v743ndr4rcd7tdcu5eo2l19m8vq4eu9k.apps.googleusercontent.com";

    @PluginMethod
    public void signIn(PluginCall call) {
        Activity a = getActivity();
        GetSignInWithGoogleOption opt = new GetSignInWithGoogleOption.Builder(WEB_CLIENT_ID).build();
        GetCredentialRequest req = new GetCredentialRequest.Builder().addCredentialOption(opt).build();
        CredentialManager.create(a).getCredentialAsync(a, req, new CancellationSignal(), ContextCompat.getMainExecutor(a),
            new CredentialManagerCallback<GetCredentialResponse, GetCredentialException>() {
                @Override public void onResult(GetCredentialResponse r) {
                    Credential c = r.getCredential();
                    if (c instanceof CustomCredential && GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL.equals(c.getType())) {
                        try {
                            GoogleIdTokenCredential g = GoogleIdTokenCredential.createFrom(c.getData());
                            JSObject o = new JSObject(); o.put("idToken", g.getIdToken()); call.resolve(o);
                        } catch (Exception e) { call.reject("bad-token", e); }
                    } else call.reject("bad-credential");
                }
                @Override public void onError(GetCredentialException e) {
                    boolean cancel = e instanceof GetCredentialCancellationException;
                    call.reject(cancel ? "canceled" : String.valueOf(e.getMessage()), cancel ? "canceled" : e.getType());
                }
            });
    }

    @PluginMethod
    public void signOut(PluginCall call) {
        CredentialManager.create(getContext()).clearCredentialStateAsync(new ClearCredentialStateRequest(), new CancellationSignal(),
            ContextCompat.getMainExecutor(getContext()),
            new CredentialManagerCallback<Void, ClearCredentialException>() {
                @Override public void onResult(Void v) { call.resolve(); }
                @Override public void onError(ClearCredentialException e) { call.resolve(); }
            });
    }
}
