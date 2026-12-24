// Barre des tâches Novara — appliquée par novara-first-login et par Paramètres > Barre des tâches.
//   qdbus org.kde.plasmashell /PlasmaShell evaluateScript "$(cat script.js)"
// Les marqueurs @…@ sont remplacés par novara.taskbar.render() à partir de ~/.config/novara/settings.json.
// Deux capsules flottantes épurées : au centre (menu, recherche, applications), à droite (réseau, son, heure, Centre de contrôle).
// « Aligné à gauche » : une seule barre pleine largeur.

var old = panels();
for (var i = 0; i < old.length; i++) { old[i].remove(); }

var centered = ("@ALIGN@" == "center");
var sw = 1366;
try { sw = screenGeometry(0).width; } catch (e) {}

function newBar(align, len) {
  var b = new Panel;
  b.location = "@LOCATION@";
  b.height = @HEIGHT@;
  b.floating = true;
  b.hiding = "@HIDING@";
  b.alignment = align;
  b.lengthMode = "fill";
  if (len > 0) { try { b.minimumLength = len; b.maximumLength = len; } catch (e) {} }
  try { b.opacity = "@OPACITY@"; } catch (e) { /* propriété absente de cette version : ignoré */ }
  return b;
}

function launcher(bar, icon, command, label) {
  var w = bar.addWidget("org.novara.launcher");
  try {
    w.currentConfigGroup = ["General"];
    w.writeConfig("icon", icon);
    w.writeConfig("command", command);
    w.writeConfig("label", label);
  } catch (e) {}
  return w;
}

var bar = newBar(centered ? "center" : "left", centered ? Math.min(Math.round(sw * 0.42), 760) : 0);

// --- Menu Novara, recherche, applications ---
launcher(bar, "novara-logo", "novara-menu", "");
launcher(bar, "edit-find", "novara-menu", "Rechercher");
var tasks = bar.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", @LAUNCHERS@);
tasks.writeConfig("showToolTips", "true");
tasks.writeConfig("indicateAudioStreams", "true");

// --- Réseau, son, heure, Centre de contrôle ---
var side = bar;
if (centered) {
  side = newBar("right", 280);
} else {
  bar.addWidget("org.kde.plasma.panelspacer");
}
side.addWidget("org.kde.plasma.systemtray");
side.addWidget("org.kde.plasma.digitalclock");
launcher(side, "preferences-system", "novara-quick", "");
