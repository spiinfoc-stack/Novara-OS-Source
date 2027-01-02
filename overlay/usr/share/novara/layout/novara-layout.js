// Barre Novara : QUATRE capsules indépendantes (panneaux Plasma séparés). Appliquée par novara-first-login et Paramètres > Barre des tâches.
//   qdbus org.kde.plasmashell /PlasmaShell evaluateScript "$(cat script.js)"
// Les marqueurs @…@ sont remplacés par novara.taskbar.render() à partir de ~/.config/novara/settings.json.
//   1. Novara (logo + recherche)  2. Applications  3. Système (réseau, Bluetooth, son, batterie, Quick Settings)  4. Informations (clavier, notifications, date/heure)
// Plasma 5.27 gère les panneaux flottants (clé floating=1 de plasmashellrc, écrite par novara.taskbar) ; le thème « novara » fournit les éléments floating-*.

var old = panels();
for (var i = 0; i < old.length; i++) { old[i].remove(); }

var sw = 1366;
try { sw = screenGeometry(0).width; } catch (e) {}

var H = @HEIGHT@;               // hauteur de la capsule
var P = 10;                     // espace flottant (px) autour de la capsule, ajouté par Plasma (floating-hint-*-margin du thème)
var compact = (sw < 1100);
var showLabel = (@SEARCH@ && !compact);
var cell = H + 6;               // largeur d'une icône d'application
var novW = showLabel ? 304 : 150;
var sysW = compact ? 190 : 214;
var infW = (@DATE@ ? 226 : 190);
if (compact) { infW -= 20; }
var slots = Math.max(3, Math.min(14, @SLOTS@));
var appsW = slots * cell + 40;
var avail = sw - novW - sysW - infW - 8 * P;
if (appsW > avail - 16) { appsW = Math.max(3 * cell + 40, avail - 16); }

function newBar(x, w) {
  var b = new Panel;
  b.location = "@LOCATION@";
  b.height = H;
  b.hiding = "@HIDING@";
  b.alignment = "left";
  try { b.lengthMode = "custom"; } catch (e) {}
  // Plasma 5.27 : la longueur d'un panneau flottant INCLUT l'espace flottant (P de chaque côté) -> capsule = longueur - 2P
  try { b.minimumLength = w + 2 * P; b.maximumLength = w + 2 * P; } catch (e) {}
  try { b.length = w + 2 * P; } catch (e) {}
  try { b.offset = Math.max(0, Math.round(x)); } catch (e) {}
  try { b.opacity = "@OPACITY@"; } catch (e) { /* propriété absente de cette version : ignoré */ }
  return b;
}

function launcher(bar, icon, command, label, badge, px) {
  var w = bar.addWidget("org.novara.launcher");
  try {
    w.currentConfigGroup = ["General"];
    w.writeConfig("icon", icon);
    w.writeConfig("command", command);
    w.writeConfig("label", label);
    w.writeConfig("badge", badge ? "true" : "false");
    w.writeConfig("iconpx", String(px || 0));
  } catch (e) {}
  return w;
}

// positions horizontales : chaque fenêtre de panneau = capsule + P de chaque côté (alignement à gauche + décalage)
var wNov = novW + 2 * P, wApps = appsW + 2 * P, wSys = sysW + 2 * P, wInf = infW + 2 * P;
var xNov, xApps, xSys, xInf;
if ("@LAYOUT@" == "center") {
  var total = wNov + wApps + wSys + wInf;
  xNov = (sw - total) / 2; xApps = xNov + wNov; xSys = xApps + wApps; xInf = xSys + wSys;
} else {
  xNov = 0; xInf = sw - wInf; xSys = xInf - wSys;
  xApps = Math.round((sw - wApps) / 2);
  if (xApps < wNov) { xApps = wNov; }
  if (xApps + wApps > xSys) { xApps = xSys - wApps; }
}

// « single » = UNE grande barre flottante centrée ; « bar » = barre compacte FLOTTANTE alignée à droite (style ChromeOS) : applications et indicateurs regroupés, jamais pleine largeur
var single = ("@LAYOUT@" == "single"), classic = ("@LAYOUT@" == "bar");
function newOne() {
  var b = new Panel;
  b.location = "@LOCATION@";
  b.height = H;
  b.hiding = "@HIDING@";
  var w1 = Math.min(sw, 1400 + 2 * P);      // fenêtre = capsule + 2P
  var off = Math.round((sw - w1) / 2);
  if (classic) {
    var nw = showLabel ? 304 : 2 * cell + 16;             // logo + recherche (pastille ou icône)
    var aw = slots * cell + 16;                           // applications épinglées / ouvertes
    var yw = compact ? 150 : 170;                         // système
    var iw = (@DATE@ ? 200 : 150);                        // informations
    w1 = Math.min(sw, nw + aw + yw + iw + 2 * P);
    off = 0;                                              // décalage depuis le bord droit
    b.alignment = "right";
  } else {
    b.alignment = "left";
  }
  try { b.lengthMode = "custom"; b.minimumLength = w1; b.maximumLength = w1; b.length = w1; b.offset = off; } catch (e) {}
  try { b.opacity = "@OPACITY@"; } catch (e) {}
  return b;
}
var one = (single || classic) ? newOne() : null;

// --- 1. Novara : logo, menu Démarrer, recherche ---
var pNov = one ? one : newBar(xNov, novW);
launcher(pNov, "novara-logo", "novara-menu", "", false, Math.round(H * 0.70));
launcher(pNov, "edit-find", "novara-menu", showLabel ? "Rechercher" : "", false);

// --- 2. Applications : épinglées, ouvertes, indicateurs d'activité ---
var pApps = one ? one : newBar(xApps, appsW);
var tasks = pApps.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", @LAUNCHERS@);
tasks.writeConfig("showToolTips", "true");
tasks.writeConfig("indicateAudioStreams", "true");
tasks.writeConfig("groupingStrategy", "0");

// --- 3. Système : réseau, Bluetooth, son, batterie, Quick Settings ---
var pSys = one ? one : newBar(xSys, sysW);
var tray = pSys.addWidget("org.kde.plasma.systemtray");
try {
  var tid = tray.readConfig("SystrayContainmentId");
  if (tid) {
    var tc = desktopById(tid);
    tc.currentConfigGroup = ["General"];
    tc.writeConfig("extraItems", "org.kde.plasma.networkmanagement,org.kde.plasma.bluetooth,org.kde.plasma.volume,org.kde.plasma.battery");
  }
} catch (e) { /* configuration du plateau indisponible : il garde son contenu par défaut */ }
launcher(pSys, "preferences-system", "novara-quick", "", false);

// --- 4. Informations : clavier, notifications (pastille du nombre), date et heure ---
var pInf = one ? one : newBar(xInf, infW);
try { pInf.addWidget("org.kde.plasma.keyboardlayout"); } catch (e) {}
launcher(pInf, "preferences-system-notifications", "novara-quick", "", true);
var clock = pInf.addWidget("org.kde.plasma.digitalclock");
try {
  clock.currentConfigGroup = ["Appearance"];
  clock.writeConfig("showDate", @DATE@ ? "true" : "false");
  clock.writeConfig("dateFormat", "custom");
  clock.writeConfig("customDateFormat", "dd/MM/yyyy");
  clock.writeConfig("dateDisplayFormat", "BelowTime");
  clock.writeConfig("boldText", "true");
  clock.writeConfig("use24hFormat", "2");
} catch (e) {}
