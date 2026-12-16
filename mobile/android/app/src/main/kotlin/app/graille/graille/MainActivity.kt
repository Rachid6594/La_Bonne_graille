package app.graille.graille

import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private var canal: MethodChannel? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        canal = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "app.graille/natif").apply {
            setMethodCallHandler { appel, reponse ->
                when (appel.method) {
                    "cibleInitiale" -> reponse.success(prendreCible(intent))
                    "majWidget" -> {
                        GrailleWidget.enregistrer(this@MainActivity, appel.arguments as String)
                        reponse.success(null)
                    }
                    "poserWidget" -> reponse.success(poserWidget())
                    "icone" -> reponse.success(iconeActuelle())
                    "changerIcone" -> reponse.success(changerIcone(appel.arguments as String))
                    else -> reponse.notImplemented()
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        prendreCible(intent)?.let { canal?.invokeMethod("ouvrir", it) }
    }

    /** Lit la cible une seule fois, pour ne pas rouvrir l'écran à la rotation. */
    private fun prendreCible(intent: Intent?): String? {
        val cible = intent?.getStringExtra(EXTRA_OUVRIR)
        intent?.removeExtra(EXTRA_OUVRIR)
        return cible
    }

    private fun poserWidget(): Boolean {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return false
        val gestion = getSystemService(Context.APPWIDGET_SERVICE) as AppWidgetManager
        return gestion.isRequestPinAppWidgetSupported &&
            gestion.requestPinAppWidget(ComponentName(this, GrailleWidget::class.java), null, null)
    }

    private fun alias(nom: String) = ComponentName(packageName, "app.graille.graille.Icone$nom")

    private fun iconeActuelle(): String =
        ICONES.firstOrNull {
            packageManager.getComponentEnabledSetting(alias(it)) ==
                PackageManager.COMPONENT_ENABLED_STATE_ENABLED
        } ?: ICONES.first()

    private fun changerIcone(nom: String): Boolean {
        if (nom !in ICONES) return false
        // La nouvelle d'abord : il reste toujours une icône pour ouvrir l'app.
        packageManager.setComponentEnabledSetting(
            alias(nom),
            PackageManager.COMPONENT_ENABLED_STATE_ENABLED,
            PackageManager.DONT_KILL_APP,
        )
        ICONES.filter { it != nom }.forEach {
            packageManager.setComponentEnabledSetting(
                alias(it),
                PackageManager.COMPONENT_ENABLED_STATE_DISABLED,
                PackageManager.DONT_KILL_APP,
            )
        }
        return true
    }

    companion object {
        const val EXTRA_OUVRIR = "ouvrir"

        /** Mêmes noms que les activity-alias du manifeste. Ne pas renommer. */
        private val ICONES = listOf("Cochon", "Nuit", "Citron", "Braise")
    }
}
