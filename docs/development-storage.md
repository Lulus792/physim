# Lokale Entwicklungsdaten und Prüfnachweise

Auf dem Windows-Entwicklungsrechner bleiben Quellen, Testprogramme und kleine
versionierte Nachweise in `D:\Physim`. Seit dem erneuten Nutzerentscheid am
25. Oktober 2026 bleiben auch sämtliche generierten Physim-Daten auf D:.
`D:\Physim\build` ist ein echtes Verzeichnis. Darunter liegen `native` für
Programme und Zwischenprodukte, `validation` für Prüfläufe, `tmp` für temporäre
Dateien, `cache` für Caches, `archive` für alte geprüfte Läufe und `maintenance`
für Bereinigungsprotokolle. F: wird nach der Rückführung nicht mehr für Physim
verwendet. Das ist eine lokale Speicherregel, keine Voraussetzung für andere Rechner.

Aktueller [Wartungsnachlauf vom 26. Oktober](storage-maintenance-2026-10-26.md):
erneute Windows-/WSL-Pfadprüfung, gezielte Objektbereinigung und Aufbewahrung
kompakter Nachweise. Der historische Rückführungsbericht bleibt unverändert gültig.
Der [anschließende Bereinigungsbericht](storage-maintenance-followup-2026-10-26.md)
bestätigt erneut die D:-Regeln und quittiert die Entfernung ersetzter
Diagnose-Compilerobjekte. Die abgeschlossene Rückführung nicht erneut ausführen;
alte Umzugsskripte sind historische Belege.

Der [Nachlauf vom 28. Oktober](storage-maintenance-2026-10-28.md) entfernt
3.808 ersetzte SDK-Cachedateien eines erfolgreich abgeschlossenen Testlaufs
(589.485.744 Bytes). Programme, PDB-Symbole, Messläufe und eingefrorene Nachweise
bleiben erhalten; die aktuelle Projektprüfung ist kompakt dokumentiert.

Die [Bestandsprüfung vom 22. November](verification/storage-cleanup-2026-11-22.md)
erfasst zusätzlich ältere Testprojekte und doppelte Rohbilder. Sie verlinkt die
Wiederherstellung und die Freigabeentscheidung für die verbliebenen Bestände.

Entwicklungsbefehle erhalten die Umgebung nur für ihren eigenen Prozessbaum:

```powershell
python tools/with-artifacts.py --check
python tools/with-artifacts.py -- python tools/build.py --config Release --no-app --test --test-filter protocol_store
```

Unter `Alpine-Dev`, aus `/mnt/d/Physim`:

```sh
python3 tools/with-artifacts.py --check
python3 tools/with-artifacts.py -- python3 tools/build.py --config Debug --no-app --test --test-filter protocol_store
```

Der Wrapper setzt `PHYSIM_ARTIFACT_ROOT`, `TMPDIR`, `TMP`, `TEMP` und
`XDG_CACHE_HOME` und `PYTHONPYCACHEPREFIX`. Der direkte Builder verwendet dann standardmäßig
`<root>/native/<Konfiguration>`; Ergebnisse liegen im jeweiligen
Buildordner unter `test-results`. Ein explizites `--build-dir` hat Vorrang.
Andere Werkzeuge mit eigenen Ausgabeoptionen müssen ebenfalls einen Pfad unter
D: erhalten. Beliebige Programme, die feste Pfade verwenden, werden durch
Umgebungsvariablen allein nicht umgeleitet.

Ohne `--root` verwendet der Wrapper das `build`-Verzeichnis dieses Repositorys,
unter WSL entsprechend `/mnt/d/Physim/build`. Auch der direkte Builder verwendet
diesen Standard. Ein explizites `PHYSIM_ARTIFACT_ROOT` bezeichnet denselben Stamm.
Die ignorierte lokale Datei `.physim-storage.json` legt auf diesem Rechner
`artifact_root: "build"` und `blocked_roots: ["F:/", "/mnt/f"]` fest
(Formatversion 1). Wrapper und Builder weisen solche Pfade vor ihrer Verwendung
ab; das betrifft beim Builder auch SDL- und Installationspfade. Diese Prüfung
ersetzt keine Prüfung der Ausgabeoptionen fremder Programme.

Während eines Umzugs sperrt eine Datei `.physim-storage-migration` den betroffenen
Buildbaum für den direkten Builder. Während der Rückführung keine neuen Builds
in diesem Baum starten. Die Sperre erst nach
vollständigem Umzug und Integritätsprüfung entfernen.

Unix-Laufzeitverzeichnisse mit Sockets bleiben kurzzeitig im nativen
Linux-Dateisystem und werden nach dem Lauf entfernt. `XDG_RUNTIME_DIR` wird
deshalb nicht auf das Windows-Laufwerk gesetzt. Große Bild-, Log- oder
Compilerdateien gehören nicht in diese Laufzeitverzeichnisse.

Der [Nachlauf vom 5. November](storage-maintenance-2026-11-05.md) entfernt nur
einen ersetzten Analyse-Objektcache (248 Dateien, 105.475.284 logische Bytes).
99 Programme/Bibliotheksdateien bleiben hashgleich; aktuelle Buildcaches,
Referenzbilder und eingefrorene Nachweise bleiben erhalten.

## Nachweise mit weniger Bildern

Die [lokale Bestandsaufnahme vom5. November](verification/storage-inventory-2026-11-05.json)
erfasst536100 Projektdateien:83,80GB logische Dateigrößen und41,33GB tatsächlich
zugeordneter Speicher, einschließlich Git, Abhängigkeiten und aller lokalen
build*-Verzeichnisse. Davon entfallen40,47GB auf build*-Ordner. NTFS-Kompression
ist berücksichtigt. Die gemeinsame WSL-VHDX mit44,98GB wird separat ausgewiesen;
sie gehört auch zu NexaUI/NexaCloud. Die Messung löschte nichts. Diese datierte
Aufnahme nicht allein bei einem Kontextwechsel wiederholen.

Für die regelmäßige Pflege gelten die
[Dokumentations- und Übergaberegeln](development-workflow.md). Aktuellen Status im
kurzen Arbeitsstand halten, abgeschlossene Einzelheiten im Prüfindex verlinken.
Vor dem Einfrieren großer Laufzeitarchive ihren konkreten Beweis- oder
Wiederherstellungszweck prüfen; Text, Hashliste und vorhandene identische
Laufzeitreferenz genügen, wenn damit der tatsächliche Prüfumfang erhalten bleibt.
Bestehende ausdrücklich eingefrorene Archive werden dadurch nicht freigegeben.

Für neue native Prüfungen die [Berichtsvorlage](templates/native-validation.md)
und bei längeren Zustandsfolgen die [JSON-Vorlage](templates/native-validation.json)
verwenden. Nur die tatsächlich benötigten Abschnitte ausfüllen. Gemeinsame
Quell-, Laufzeit- und Umgebungsdaten einmal pro Lauf erfassen; die Anleitung
verlinkt den Ergebnisbericht, statt seine vollständigen Messwerte zu wiederholen.

Ein Prüfbericht enthält Auftrag und Akzeptanzkriterien, Quell-/Binärhash,
Plattform und Werkzeuge, genaue Befehle, Exitcode sowie Soll und Ist je
Prüfung. Geometrie, Farben, Fokuskennungen und Zustandswechsel lassen sich als
JSON dokumentieren. Ein Screenshot bleibt für die visuelle Gesamtwirkung
und für Unterschiede nötig, die diese Messwerte nicht vollständig erfassen.

Pro dargestelltem Designzustand genügt normalerweise eine gezielte Aufnahme.
Weitere Bilder brauchen einen eigenen Zweck, beispielsweise einen Fehler,
eine Gegenprobe oder ein anderes Theme. Erfolgreiche Tastatur- und
Filteraktionen werden als Zustandsfolge dokumentiert. Fehlerbelege und
Vergleichsreferenzen bleiben erhalten, bis der Befund geprüft geschlossen ist.
Alte erfolgreiche Rohbilder dürfen nach Abnahme entfernt werden, wenn ihre
Aussage bereits im kompakten Bericht und den ausgewählten Referenzen steckt.

Vor einem neuen Prüflauf für jedes geplante Bild einen eigenen Prüfzweck
festlegen: Designzustand, sichtbare Abweichung oder Gegenprobe. Wiederholte
Filter-, Auswahl- und Tastaturaktionen ohne neue visuelle Aussage als JSON-
Zustandsfolge erfassen. Ein Bildverzeichnis mit vielen erfolgreichen Schritten
ersetzt keinen Soll/Ist-Bericht. Vorhandene Rohbilder erst nach Prüfung ihrer
weiteren Verwendung entfernen; keine pauschale Löschung nach Dateialter.

Die Aufbewahrungsentscheidung im Bericht festhalten:

| Bestand | Weiteres Vorgehen |
| --- | --- |
| Referenz, offener Fehler, ausdrücklich eingefrorener Nachweis | Unverändert erhalten. |
| Erfolgreicher, noch nicht abgenommener visueller Lauf | Bis zur Abnahme erhalten. |
| Abgenommener Lauf mit ausgewähltem Bild und kompakten Messwerten | Redundante Rohbilder nach Referenzprüfung entfernen und Umfang quittieren. |
| Ersetzter Compilerobjekt-Cache ohne laufenden Nutzer | Nach Pfad-, Verwendungs- und Prozessprüfung entfernen; Programme, Bibliotheken und Debug-Symbole erhalten. |
| Quellen, Abhängigkeiten, Experimente, VM oder fremde Arbeit | Von der Artefaktbereinigung ausnehmen. |

Gleiche Programme nicht bei jedem Testschritt erneut archivieren. Ein
hashgeprüfter Laufzeitstand kann mehrere Prüfläufe bedienen; jeder Bericht
nennt dessen Hash und den passenden Quellstand. Vor dem Ersetzen eines für
offene Befunde benötigten Programms zuerst den bisherigen Stand sichern.
Komprimierte Archive nur gezielt wiederherstellen, damit nicht dauerhaft
Archiv und vollständige lose Kopie nebeneinander liegen.

## Archivierte alte Prüfläufe wiederherstellen

Die lokalen Archive unter `D:\Physim\build\archive\completed-tests-2026-10-25`
enthalten Originaldateien abgeschlossener Läufe, einschließlich alter
Fehlerbelege. `files.zip` enthält die Bytes, `index.jsonl` Dateinamen,
Größen, Änderungszeiten und SHA-256-Werte. `verified.json` sichert Archiv
und Index. Ein `ARCHIVED.json` im früheren Ergebnisordner nennt das Archiv.
Ein archivierter Lauf ist kein neu bestandener Test.

Zum Prüfen eines alten Befunds gezielt den benötigten Lauf oder eine einzelne
Datei wiederherstellen, beispielsweise:

```powershell
python tools/restore-test-archive.py D:/Physim/build/archive/completed-tests-2026-10-25/Release --destination D:/Physim/build/validation/restored --prefix run-BEISPIEL
```

`run-BEISPIEL` durch den tatsächlichen Pfad aus `index.jsonl` ersetzen.
Unter WSL die Pfade mit `/mnt/d/Physim/build` beginnen. Das Werkzeug prüft die
Prüfsummen und schreibt bestehende, abweichende Dateien nicht um. Es stellt
nur den angegebenen Lauf/Teilpfad wieder her. Für einen alten Nachweis
gegebenenfalls die archivierten Originale vor dessen historischem Prüfskript
wiederherstellen; eingefrorene Manifeste bleiben unverändert.

Historische Manifeste und `ARCHIVED.json` können noch den früheren F:-Ort
nennen. Die Rückführung ordnet `F:/Physim/build/<Pfad>` wieder
`D:/Physim/build/<Pfad>` zu; andere Gruppen wie `archive`, `validation`,
`dependencies` und `maintenance` liegen jetzt unter `D:/Physim/build/<Gruppe>`.
Das Wiederherstellungswerkzeug erhält den heutigen Archivordner als Argument.
Alte Steuerdateien mit fest eingebauten F:-Pfaden sind historische Belege und
dürfen nicht als aktuelle Anleitungen ausgeführt werden. Einzelheiten und der
Abschlussstatus stehen im [Wartungsbericht](storage-cleanup-2026-10-25.md).

Vor einer Bereinigung Eigentümer, laufende Prozesse, Referenzen und Inhalt
prüfen. Ein kurzer Bericht nennt Umfang, Pfade, erhaltene Belege, tatsächlich
freigegebenen Speicher und Verifikationen. Kopierte Daten erst nach
Prüfsummenvergleich am Ursprung entfernen. Freier Platz innerhalb der VM ist
gesondert vom freien Platz auf D: anzugeben; das Entfernen von Linux-Dateien
verkleinert die VHDX nicht automatisch.

`D:\WSL\Alpine-Dev\ext4.vhdx` sowie fremde Projekte und deren laufende Arbeiten
gehören nicht zur Physim-Bereinigung.
