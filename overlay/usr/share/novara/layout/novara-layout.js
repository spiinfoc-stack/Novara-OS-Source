// Barre des tâches Novara (style Windows 11) — appliquée par novara-first-login et par Réglages > Barre des tâches.
//   qdbus org.kde.plasmashell /PlasmaShell evaluateScript "$(cat script.js)"
// Les marqueurs @…@ sont remplacés par novara.taskbar.render() à partir de ~/.config/novara/settings.json.
// Gauche : logo Novara + recherche. Centre : applications. Droite : zone de notification, réseau, son, batterie, horloge.

var old = panels();
for (var i = 0; i < old.length; i++) { old[i].remove(); }

var bar = new Panel;
bar.location = "@LOCATION@";
bar.height = @HEIGHT@;
bar.floating = true;
bar.hiding = "@HIDING@";
bar.alignment = "center";
bar.lengthMode = "fill";
try { bar.opacity = "@OPACITY@"; } catch (e) { /* propriété absente de cette version : ignoré */ }

// --- Gauche : logo Novara (menu) + recherche intégrée ---
var menu = bar.addWidget("org.kde.plasma.kickoff");
try {
  menu.currentConfigGroup = ["General"];
  menu.writeConfig("icon", "novara-logo");
  menu.writeConfig("favoritesDisplay", "0");
} catch (e) {}
try { bar.addWidget("org.novara.searchbar"); } catch (e) {}

// --- Centre : applications épinglées et ouvertes ---
if ("@ALIGN@" == "center") { bar.addWidget("org.kde.plasma.panelspacer"); }
var tasks = bar.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", @LAUNCHERS@);
tasks.writeConfig("showToolTips", "true");
tasks.writeConfig("indicateAudioStreams", "true");
bar.addWidget("org.kde.plasma.panelspacer");

// --- Droite : zone de notification (réseau, son, batterie), horloge, Centre de contrôle ---
bar.addWidget("org.kde.plasma.systemtray");
bar.addWidget("org.kde.plasma.digitalclock");
try {
  var cc = bar.addWidget("org.kde.plasma.icon");
  cc.currentConfigGroup = ["General"];
  cc.writeConfig("url", "applications:novara-control-center.desktop");
} catch (e) {}
