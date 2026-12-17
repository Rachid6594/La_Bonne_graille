package app.graille.graille

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.widget.RemoteViews
import org.json.JSONArray
import java.util.Calendar

/** Widget d'accueil : un coin à la fois, rose le jour et sombre le soir. */
class GrailleWidget : AppWidgetProvider() {

    override fun onUpdate(context: Context, gestion: AppWidgetManager, ids: IntArray) {
        ids.forEach { gestion.updateAppWidget(it, dessiner(context)) }
    }

    override fun onReceive(context: Context, intent: Intent) {
        super.onReceive(context, intent)
        if (intent.action == ACTION_SUIVANT) {
            val p = prefs(context)
            p.edit().putInt(CLE_RANG, p.getInt(CLE_RANG, 0) + 1).apply()
            rafraichir(context)
        }
    }

    companion object {
        private const val ACTION_SUIVANT = "app.graille.graille.WIDGET_SUIVANT"
        private const val CLE_COINS = "coins"
        private const val CLE_RANG = "rang"

        private fun prefs(context: Context) =
            context.getSharedPreferences("widget", Context.MODE_PRIVATE)

        fun enregistrer(context: Context, coins: String) {
            val p = prefs(context)
            if (p.getString(CLE_COINS, null) == coins) return
            p.edit().putString(CLE_COINS, coins).apply()
            rafraichir(context)
        }

        private fun rafraichir(context: Context) {
            val gestion = AppWidgetManager.getInstance(context)
            gestion.updateAppWidget(
                ComponentName(context, GrailleWidget::class.java),
                dessiner(context),
            )
        }

        private fun dessiner(context: Context): RemoteViews {
            val heure = Calendar.getInstance().get(Calendar.HOUR_OF_DAY)
            val soir = heure >= 18 || heure < 5
            val vue = RemoteViews(
                context.packageName,
                if (soir) R.layout.widget_soir else R.layout.widget_jour,
            )
            vue.setTextViewText(
                R.id.moment,
                when {
                    soir -> "Ce soir, on va"
                    heure in 11..15 -> "Ce midi, on va"
                    else -> "Aujourd'hui, on va"
                },
            )
            val coins = JSONArray(prefs(context).getString(CLE_COINS, null) ?: "[]")
            val cible: String
            if (coins.length() == 0) {
                vue.setTextViewText(R.id.nom, "Ouvre Graille")
                vue.setTextViewText(R.id.detail, "pour voir les coins")
                cible = "surprise"
            } else {
                val c = coins.getJSONObject(
                    Math.floorMod(prefs(context).getInt(CLE_RANG, 0), coins.length()),
                )
                vue.setTextViewText(R.id.nom, c.getString("nom"))
                vue.setTextViewText(
                    R.id.detail,
                    "${c.getString("quartier")}, ${c.getString("note").lowercase()}",
                )
                cible = "coin:${c.getString("id")}"
            }
            vue.setOnClickPendingIntent(R.id.fond, ouvrir(context, cible))
            vue.setOnClickPendingIntent(
                R.id.suivant,
                PendingIntent.getBroadcast(
                    context,
                    0,
                    Intent(context, GrailleWidget::class.java).setAction(ACTION_SUIVANT),
                    PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
                ),
            )
            return vue
        }

        private fun ouvrir(context: Context, cible: String): PendingIntent =
            PendingIntent.getActivity(
                context,
                0,
                Intent(context, MainActivity::class.java)
                    .setAction(Intent.ACTION_VIEW)
                    // Rend chaque cible distincte pour Android.
                    .setData(Uri.fromParts("graille", cible, null))
                    .putExtra(MainActivity.EXTRA_OUVRIR, cible)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
    }
}
