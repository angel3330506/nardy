package am.nardy.ads;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import ru.rustore.sdk.review.RuStoreReviewManager;
import ru.rustore.sdk.review.RuStoreReviewManagerFactory;

/**
 * Окно оценки RuStore прямо в игре (RuStore Review SDK).
 * review() → {ok:true}, когда окно показано и закрыто; ошибка (нет RuStore, лимит, отзыв уже есть) — reject,
 * и страница тогда открывает карточку игры в RuStore, как раньше.
 */
@CapacitorPlugin(name = "NardyReview")
public class NardyReviewPlugin extends Plugin {
    @PluginMethod
    public void review(PluginCall call) {
        RuStoreReviewManager m = RuStoreReviewManagerFactory.INSTANCE.create(getContext());
        m.requestReviewFlow()
            .addOnSuccessListener(info -> m.launchReviewFlow(info)
                .addOnSuccessListener(u -> { JSObject o = new JSObject(); o.put("ok", true); call.resolve(o); })
                .addOnFailureListener(t -> call.reject(String.valueOf(t.getMessage()))))
            .addOnFailureListener(t -> call.reject(String.valueOf(t.getMessage())));
    }
}
