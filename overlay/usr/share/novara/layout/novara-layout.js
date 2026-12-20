// Disposition du bureau Novara : barre supérieure + dock flottant.
// Appliquée au premier login par novara-first-login via :
//   qdbus org.kde.plasmashell /PlasmaShell evaluateScript "$(cat script.js)"
// Les marqueurs @DOCK_LOCATION@ et @DOCK_HIDING@ sont remplacés par le script
// selon ~/.config/novara/dock.conf (location=bottom|left|right ; hiding=none|autohide).

var old = panels();
for (var i = 0; i < old.length; i++) { old[i].remove(); }

// --- Barre supérieure ---
var top = new Panel;
top.location = "top";
top.height = 30;
top.floating = false;
top.addWidget("org.kde.plasma.kickoff");
top.addWidget("org.kde.plasma.appmenu");
top.addWidget("org.kde.plasma.panelspacer");
top.addWidget("org.kde.plasma.digitalclock");
top.addWidget("org.kde.plasma.panelspacer");
top.addWidget("org.kde.plasma.systemtray");

// --- Dock ---
var dock = new Panel;
dock.location = "@DOCK_LOCATION@";
dock.height = 56;
dock.alignment = "center";
dock.lengthMode = "fit";
dock.floating = true;
dock.hiding = "@DOCK_HIDING@";
var tasks = dock.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", [
  "applications:org.kde.dolphin.desktop",
  "applications:firefox.desktop",
  "applications:novara-store.desktop",
  "applications:novara-terminal.desktop",
  "applications:novara-control-center.desktop"
]);
tasks.writeConfig("showToolTips", "true");
