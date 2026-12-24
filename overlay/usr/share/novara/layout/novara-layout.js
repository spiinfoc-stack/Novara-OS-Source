// Barre des tâches Novara — appliquée par novara-first-login et par Paramètres > Barre des tâches.
//   qdbus org.kde.plasmashell /PlasmaShell evaluateScript "$(cat script.js)"
// Les marqueurs @…@ sont remplacés par novara.taskbar.render() à partir de ~/.config/novara/settings.json.
// Une capsule flottante centrée (menu Novara, recherche, applications) ; à droite : zone de notification, horloge, Centre de contrôle.

var old = panels();
for (var i = 0; i < old.length; i++) { old[i].remove(); }

var bar = new Panel;
bar.location = "@LOCATION@";
bar.height = @HEIGHT@;
bar.floating = true;
bar.hiding = "@HIDING@";
var centered = ("@ALIGN@" == "center");
bar.alignment = centered ? "center" : "left";
// Centré : la capsule s'adapte à son contenu ; à gauche : la barre occupe toute la largeur.
bar.lengthMode = "fill";
if (centered) {
  // capsule : longueur bornée et centrée (Plasma 5.27 n'a pas de mode « adapté au contenu »)
  try {
    var sw = screenGeometry(bar.screen).width;
    var len = Math.min(sw - 120, 1180);
    bar.minimumLength = len; bar.maximumLength = len;
  } catch (e) {}
}
try { bar.opacity = "@OPACITY@"; } catch (e) { /* propriété absente de cette version : ignoré */ }

function launcher(icon, command, label) {
  var w = bar.addWidget("org.novara.launcher");
  try {
    w.currentConfigGroup = ["General"];
    w.writeConfig("icon", icon);
    w.writeConfig("command", command);
    w.writeConfig("label", label);
  } catch (e) {}
  return w;
}

// --- Menu Novara et recherche ---
launcher("novara-logo", "novara-menu", "");
launcher("edit-find", "novara-menu", "Rechercher");

// --- Applications épinglées et ouvertes ---
var tasks = bar.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", @LAUNCHERS@);
tasks.writeConfig("showToolTips", "true");
tasks.writeConfig("indicateAudioStreams", "true");

// --- Zone de notification, horloge, Centre de contrôle (en bas à droite) ---
bar.addWidget("org.kde.plasma.panelspacer");
try { bar.addWidget("org.novara.sysstat"); } catch (e) {}
bar.addWidget("org.kde.plasma.systemtray");
bar.addWidget("org.kde.plasma.digitalclock");
launcher("preferences-system", "novara-quick", "");
