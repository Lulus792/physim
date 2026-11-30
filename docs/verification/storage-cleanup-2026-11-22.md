# Alte Physim-Builds und Testbilder am 22. November 2026

Die Bestandsprüfung auf D: erfasste die Buildbäume, Artefaktarchive und Rohbilder
des Arbeitsstands `cbf8da31b156c6e74d913e755c85191512ed3cf3` einschließlich
lokaler Änderungen. Von 449 zuordenbaren Testberichten waren 217 vollständig
erfolgreich. Die übrigen Läufe, offene Fehler, Referenzen und eingefrorene
Quell- und Laufzeitarchive waren von der Löschung ausgenommen.

| Entfernte Ausgabe | Anzahl | Logische Bytes |
| --- | ---: | ---: |
| SDK-Objekte und Präprozessor-Cache aus alten Testprojekten | 1.848 | 208.987.097 |
| Bytegleiche BMP-/PNG-Kopien aus erfolgreichen Prüfläufen | 2 | 3.289.024 |
| Gesamt | 1.850 | 212.276.121 |

Die beiden Löschläufe meldeten auf D: zusammen 71.974.912 zusätzliche freie
Bytes. Die Dateimessung berücksichtigt NTFS-Kompression. Gleichzeitige
Datenträgernutzung kann den gemessenen Freiplatz beeinflussen. Jeder entfernte
Pfad wurde gegen Git, Reparse-Punkte, Größe, Änderungszeit und SHA-256 geprüft.
Der erste Bestandsscan meldete 26 überlange Windows-Pfade. Für die
Dateilöschung galten explizite geprüfte Pfadgrenzen. Diese langen Prüffälle
blieben erhalten.

## Wiederherstellung

Die Belege liegen unter `D:/NexaCloud-Development/worktrees/depot/test/three-project-storage-20261122`.
`physim-removed.jsonl` und `physim-next-removed.jsonl` enthalten je Datei
ursprünglichen Pfad, SHA-256 sowie `results.json` und dessen Hash. Für Bilder
steht unter `peer` der erhaltene bytegleiche Pfad. Die Wiederherstellung des
PNG `timeline-context-after.png` wurde aus dem angegebenen `peer` geprüft.
`physim-restore-sample.json` hält 92.086 Byte und die verifizierte SHA-256 fest.

Die Testprojektquellen, `physim.project`, der aufgezeichnete Compiler und die
Buildoptionen in `build/<Profil>/build.config` bilden die Grundlage für den
Wiederaufbau des Cache. Das Testprojekt mit dem passenden erhaltenen Physim-Build
öffnen und F5 ausführen. Für explizite Toolchain- und Profilwahl gilt die
[Build-Anleitung](../build.md#projekte-in-der-app-bauen). Die verbundenen C-Quellen,
Programme, PDBs und Testresultate blieben am ursprünglichen Ort.

## Künftige Prüfläufe

Je ausgeführtem Test Profil, Quellstand und Soll/Ist-Ergebnis in `results.json`
festhalten. Für die Sichtprüfung eine Aufnahme je unterschiedlichem relevanten
Zustand behalten. Erfolgreiche Wiederholungen mit gleichem Bild per Hash auf
diese Aufnahme beziehen. Rohbilder aus fehlgeschlagenen oder noch offenen Fällen
mit Befund und Pfad aufbewahren. Bei abgeschlossenen Testprojekten die erzeugten,
reproduzierbaren `sdk-*.obj` und `sdk-*.obj.i` mit der Abnahme freigeben.
Die [Speicherregeln](../development-storage.md#nachweise-mit-weniger-bildern)
beschreiben Vorprüfung und Aufbewahrung.
