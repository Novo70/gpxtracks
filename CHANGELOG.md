# Changelog

## Unveröffentlicht

## 1.6.0 – 2027-01-01

### Trackprüfung und Suche

- Die Trackprüfung erkennt jetzt auch GPS-Ausreißer, große Punktabstände, Zeitlücken, lange Aufzeichnungen, hohe Geschwindigkeiten und anhaltende Geschwindigkeitswechsel. Hinweise lassen sich je Art als geprüft markieren und direkt an der Fundstelle im Editor öffnen.
- Unter **Einstellungen → Aktivitäten** lässt sich die Höchstgeschwindigkeit je Aktivität festlegen. Bei Tracks ohne Aktivität gilt die niedrigste eingetragene Grenze. Bei einem Tempowechsel zeigt der Editor den Beginn der ersten passenden schnellen Phase.
- Unter **Weitere Filter → Eigene Angaben** kannst du bearbeitete und unbearbeitete Tracks auswählen. Im lokalen und hybriden Betrieb findest du dort auch Tracks, die ganz oder teilweise außerhalb installierter OSM-Regionen liegen. Der Filter aktualisiert die Abdeckung automatisch.

### Trackeditor

- Eine Aufzeichnung lässt sich am ausgewählten Punkt in zwei eigenständige Tracks teilen. Die Vorschau zeigt Länge und Dauer beider Teile. Namen und Aktivitäten kannst du getrennt vergeben. Beim Rückgängigmachen bleibt Teil 2 erhalten.
- **Lücke schließen** rekonstruiert fehlende Abschnitte zwischen vorhandenen Punkten. Bei einem großen Punktabstand führt die Trackprüfung direkt zum Anfang der Lücke. **Ergänzen** verlängert den Anfang oder das Ende eines Segments.
- Für beide Werkzeuge und für bereits vorhandene Punkte kannst du Höhen aus dem Geländemodell übernehmen. Der Browser lädt dafür Mapzen-Höhenkacheln von AWS. Bei einer bestehenden Auswahl bleiben Punktzahl, Positionen und Zeiten unverändert.

### Update

- Das Archiv wird automatisch auf Schema 4 aktualisiert. Die neuen Prüfungen laufen beim ersten Start lokal im Hintergrund. Bisherige Höhenhinweise und ihr Prüfstatus bleiben erhalten. Siehe [Update-Anleitung](docs/INSTALLATION.md#update).

## 1.5.0 – 2026-12-30

### Karte und Bedienung

- Zwischen 2D und 3D direkt im Kartenbereich wechseln. Trackliste, Details und Höhenprofil behalten ihre Aufteilung. Vollbild, Laufrichtung und die Positionsmarkierung im Höhenprofil funktionieren in beiden Ansichten.
- Die 3D-Ansicht übernimmt die gewählte 2D-Karte. Auch die Standardkarte und eigene XYZ-Dienste mit CORS-Unterstützung sind auswählbar. Bei aktiver Satellitenvorlage verwendet das Gelände für alle Karten MapTiler-Höhendaten.
- Die Wegpunktübersicht zeigt die Anzahl der zugeordneten Tracks. Beschreibung, Tracks und Besuchsnotizen lassen sich je Wegpunkt aufklappen und bleiben durchsuchbar.
- Der Regionskatalog befindet sich unter **Dienste & Regionen → Lokale OSM-Regionen**.

### Suche und Übertragung

- Die Trackliste lädt Originalbeschreibung und GPX-Zusatztexte erst bei Auswahl eines Tracks. Die Suche berücksichtigt weiterhin die Originalbeschreibung.
- Bei der Umkreissuche schließt ein räumlicher Vorfilter weit entfernte Tracks vor der aufwendigen Abstandsberechnung aus. Größere JSON-Antworten werden bei Unterstützung durch den Client mit GZip komprimiert.

### Update und Kompatibilität

- Vor dem Update eine SQLite-Sicherung aufbewahren. Beim ersten Start aktualisiert gpxTracks das Archiv automatisch und ergänzt die Suchgrenzen im Hintergrund. Bei der Wiederherstellung wird eine temporäre Kopie der Sicherung aktualisiert.
- Fehlerhafte GPX-Auswertungen blockieren andere Berechnungen nicht mehr. Die betroffenen Tracks stehen im Protokoll. Fehlgeschlagene Auswertungen lassen sich gezielt wiederholen. Wiederherstellung und Nachberechnung können nicht gleichzeitig laufen.
- Ungültige Kartenquellen werden beim Start deaktiviert. Unter **Einstellungen → Kartendarstellung** lassen sich die gespeicherten Altwerte ersetzen oder löschen.
- **Änderung für API-Clients** – Die Felder `description` und `gpx_extra` sind von `GET /api/tracks` nach `GET /api/tracks/{key}/details` umgezogen.

## 1.4.0 – 2026-12-28

### Karten und 3D-Ansicht

- Unter **Einstellungen → Kartendarstellung** bis zu 16 Kartendienste verwalten und eine Standardkarte wählen. In Trackansicht und Editor zwischen Standardkarte, Topografie, MapTiler-Satellitenbildern und eigenen XYZ-Karten wechseln. Der Browser merkt sich die Auswahl.
- Einzelne Tracks mit Start, Ziel, Wegpunkten und Sehenswürdigkeiten in 3D ansehen, drehen und neigen. Bei fehlenden Höhendaten lässt sich das Gelände vorübergehend ausschalten. Der Hinweis auf externe Kartendienste lässt sich je Browser ausblenden und in den Einstellungen wieder aktivieren.

### Android und Export

- gpxTracks über HTTPS als Web-App auf Android installieren. Über **Teilen** übertragene GPX-Dateien vor dem Import prüfen oder verwerfen. Die App benötigt weiterhin eine Verbindung zum Server.
- Den aktuellen Track als KML für Google Earth herunterladen, auf Wunsch mit den Namen und Positionen persönlicher Wegpunkte.
- Die Smartphone-Trackliste zeigt den OpenStreetMap-Hinweis nicht mehr doppelt. Bei Verbindungsproblemen weist die App auf die Netzwerkverbindung hin.

### GPX-Zusatzinformationen und Update

- Die Trackdetails zeigen vorhandene OruxMaps-Texte unter der Originalbeschreibung an. Dazu gehören auch Wetterberichte an GPX-Wegpunkten.
- Vor dem [Update](docs/INSTALLATION.md#update) eine SQLite-Sicherung erstellen. Die bisherige Hintergrundkarte wird übernommen. gpxTracks prüft vorhandene Originaldateien im Hintergrund auf Zusatztexte. Ein erneuter Import entfällt.

## 1.3.0 – 2026-12-23

### Trackverwaltung

- Unter **Verwaltung** am Ende der Trackdetails lassen sich Tracks nach Rückfrage endgültig löschen. Eine SHA-256-Löschvormerkung verhindert den unbeabsichtigten Wiederimport identischer Originaldateien. Ein erneuter Import ist nach Bestätigung möglich.

### Persönliche Wegpunkte und Besuche

- Wegpunkte zentral suchen, nach Kategorie und Status filtern, bearbeiten, mehreren Tracks zuordnen und gezielt lösen oder löschen. Die Datumsanzeige ist in der Wegpunktverwaltung und der Mehrfachauswahl vereinheitlicht.
- Nahe Wegpunkte direkt am Track anzeigen und zuordnen. Einstellbare Abstände für Vorschläge und Dublettenhinweise.
- Besuchsnotizen und optionale Besuchszeiten pro Track erfassen und Notizen durchsuchen. Nach Änderungen aktualisiert sich die laufende Textsuche.
- Positionen um höchstens 30 m korrigieren. Bei mehr als 10 m, mehreren Tracks oder beim Verlassen des Suchradius ist eine Bestätigung erforderlich.
- **Nicht mehr vorhanden** erhält bisherige Zuordnungen und Besuchsdaten und beendet Vorschläge für diesen Wegpunkt.
- Beim Speichern von Wegpunkttexten mit unzulässigen XML-Zeichen nennt die Fehlermeldung das betroffene Feld.

### GPX-Export

- Der Auswahldialog trennt Mehrfachbearbeitung und GPX-Export in klar beschriftete Bereiche mit eigenen Aktionsschaltflächen. Beim Öffnen ist die aktuelle Fassung ohne zusätzliche Wegpunkte ausgewählt.
- Einzelne Tracks, eine Auswahl oder alle Tracks mit persönlichen Wegpunkten herunterladen. Der Einzeltrack bietet diesen Download nur bei zugeordneten Wegpunkten an. Besuchsnotizen sind nur auf ausdrückliche Auswahl enthalten, im Einzeltrack über einen Schalter. Hinweise vor der Weitergabe und eindeutige ZIP-Dateinamen ergänzen die Downloads.
- Trackeditor und Wegpunktexport verwenden für GPX 1.0 und 1.1 den Standardnamensraum und für bekannte Erweiterungen von Garmin, OsmAnd und Cluetrust lesbare Präfixe. Ungültige XML-Zeichen aus älteren Wegpunkttexten werden in der Exportkopie ersetzt.

### Hinweise zum Update

- Vor dem [Update](docs/INSTALLATION.md#update) eine [SQLite-Sicherung](docs/SICHERUNG.md) erstellen. Bestehende Wegpunkte werden automatisch als aktiv übernommen.

## 1.2.0 – 2026-12-21

### Eigene Angaben und Suche

- Tracks mit Aktivität, Tourenform, Sternebewertung, Schwierigkeit, Wetter, Stichwörtern und Notizen ergänzen. Die automatische Rundtour-Erkennung bleibt als Vorgabe erhalten. In der Übersicht kennzeichnen frei konfigurierbare Aktivitätsfarben die Tracks.
- Eigene Angaben gezielt filtern und Notizen über die Textsuche finden. Stichwörter lassen sich gemeinsam (UND) oder alternativ (ODER) suchen. Aktivitäten und neue Stichwörter über die Mehrfachbearbeitung mehreren ausgewählten Tracks zuordnen.
- Im Bearbeitungsmodus erscheinen nur eigene Angaben und Ortskorrekturen. Karte und Höhenprofil bleiben verfügbar; die übrigen Detailabschnitte behalten ihren Klappzustand.

### Persönliche Wegpunkte

- Persönliche Wegpunkte auf der Karte anlegen, benennen, beschreiben, verschieben und löschen. Die Positionswahl lässt sich auch ohne eingerichtete Hintergrundkarte abbrechen. Bei Bearbeitungskonflikten können die Wegpunkte des Tracks direkt neu geladen werden. Die Anzahl erscheint erst nach erfolgreichem Laden. Die Markierungen sind unabhängig von automatisch ermittelten Sehenswürdigkeiten einblendbar.
- Wegpunktkategorien zentral in den Einstellungen verwalten, farblich unterscheiden, sortieren und deaktivieren. Die Anzeige nennt die Zahl der zugeordneten Wegpunkte und Tracks und weist auf die Auswirkungen von Änderungen hin. Verwendete Kategorien bleiben erhalten; die Einstellungen erklären die Löschbeschränkung.
- Kategorien und Suchradien für automatisch ermittelte Sehenswürdigkeiten sind direkt in der Einstellungsgruppe sichtbar.

### Hinweise zum Update

- Vor dem [Update](docs/INSTALLATION.md#update) eine [SQLite-Sicherung](docs/SICHERUNG.md) erstellen. Die neuen Tabellen werden beim Start automatisch angelegt. Original-GPX-Dateien und gespeicherte Streckenbearbeitungen bleiben erhalten.
- Die bisherigen Freitextfelder Trackart und Verkehrsmittel werden nicht automatisch einer Aktivität oder Tourenform zugeordnet. Frühere Wetter- und Schwierigkeitswerte bleiben nur bei passenden Auswahlwerten sichtbar; nicht unterstützte Angaben entfallen beim nächsten Speichern eigener Angaben (auch bei Mehrfachbearbeitung). Die Sicherung vor dem Update aufbewahren.
- Eigene Angaben, persönliche Wegpunkte und deren Kategorien sind Bestandteil der SQLite-Sicherung. Die GPX-Exporte enthalten noch keine zusätzlich erfassten persönlichen Wegpunkte. Die trackübergreifende Wegpunktverwaltung und der erweiterte GPX-Export sind für spätere Versionen vorgesehen.

## 1.1.0 – 2026-12-19

### Suche und Trackliste

- Sofortsuche mit kombinierbaren, einzeln entfernbaren Filtern und gespeicherten Klappzuständen. Mit Strg+K (Mac: ⌘K) gelangst du direkt ins Suchfeld, mit Esc im Suchfeld löschst du den Suchtext.
- Sortierbare Trackliste mit Länge, Dauer, Höhengewinn sowie Symbolen für Rundtracks und Streckentracks. Höhenauffälligkeiten erscheinen in der Liste bei gezielter Suche. Die Trackliste und die Übersichtskarte heben denselben Track beim Überfahren mit der Maus hervor.

### Karte, Höhenprofil und Trackdetails

- Karte, Höhenprofil und Trackdetails lassen sich in der Höhe anpassen; auf breiten Bildschirmen können Karte und Details nebeneinander mit einstellbarer Breite angezeigt werden. Die Aufteilung bleibt im Browser gespeichert. Trackdetails lassen sich maximieren; auf schmalen Bildschirmen scrollen Karte, Profil und Details gemeinsam.
- Interaktives Höhenprofil: Auf der Karte und im Profil wird die jeweils zugehörige Position angezeigt und lässt sich fixieren. Ein Doppelklick im Profil zoomt auf die Strecke. Der Track-Editor verwendet einheitliche Höhen- und Kilometerachsen sowie denselben roten Positionsmarker.
- Kartenwerkzeuge für Vollbild, Seitenleiste, Richtungspfeile, Sehenswürdigkeiten und Hintergrundkarte. Kompakte Kennzahlen und Ortsangaben, aufklappbare Detailabschnitte und Bearbeitungsaktionen direkt neben dem Tracknamen.

### Import, Sicherung und Betrieb

- Einzelne OSM-Geometrien mit Topologiefehlern brechen den Regionsimport nicht mehr ab. Ihre OSM-IDs stehen im Containerprotokoll.
- GPX-Import per Drag & Drop mit Fortschritt und Ergebnis je Datei. Importierte und bereits vorhandene Tracks lassen sich direkt öffnen, mehrere neue Tracks gemeinsam anzeigen.
- Einheitliche Download-Schaltflächen, verständlichere Hinweise zum Sicherungsverzeichnis, zur Auswahl externer Sicherungsdateien und zum Prüfbericht.
- Höhengewinne werden für spätere Starts lokal zwischengespeichert. Die Bearbeitung von Zusatzdaten bleibt geöffnet, wenn eine laufende Höhenberechnung die gefilterte Liste verändert.
- Übersichtliche Hauptnavigation; Versionsangabe, Lizenz und Hilfe unter **Einstellungen → Über gpxTracks**. Ausdrücklicher Sicherheitshinweis zur fehlenden integrierten Authentifizierung in der Anwendung und Dokumentation.

### Hinweise zum Update

Vor dem [Update](docs/INSTALLATION.md#update) eine [Sicherung](docs/SICHERUNG.md) erstellen. Das Archivformat bleibt unverändert. Die einmalige Übernahme älterer Hessen-Pilotdaten entfällt; Regionen lassen sich weiterhin über die Regionsverwaltung installieren.

## 1.0.1 – 2026-12-18

- Track-Editor überarbeitet: Werkzeugleiste mit Auswählen, Bereich, Ergänzen, Entfernen und Lücke schließen statt Auswahlliste „Kartenklick“. In schmalen Spalten stehen die Werkzeuge in zwei Zeilen. Bei **Entfernen** löscht ein Einzelklick den getroffenen Punkt, ein Doppelklick zoomt nur. Darunter stehen Auswahl entfernen und Kürzen. Ausgewählte Punkte lassen sich direkt am Griff verschieben.
- Übersichtliche Auswahlkarte mit Navigation, „In Karte zeigen“ und „Alle Punkte“. Werkzeugleiste und Hinweis auf ungespeicherte Änderungen bleiben beim Scrollen sichtbar, geänderte Werte sind in der Speichervorschau hervorgehoben.
- Neu im Editor: Höhen glätten, Umschalt-Klick zum Erweitern, Profil-Hover mit Markierung in der Karte und Tastenkürzel. Höhenprofil und Abschnitte lassen sich einklappen, der Zustand bleibt im Browser gespeichert. Bei geschlossenem Profil erhält die Karte mehr Platz.
- Einzeltrackansicht und Track-Editor zeigen Start, Ziel und Richtungspfeile einheitlich an. Im Editor lassen sich Aufzeichnungslücken mit Kartenklicks schließen. Höhe und Zeit der neuen Punkte werden nach Wegstrecke interpoliert.
- Installation mit einer Compose-Datei. Ein separates Docker-Volume oder ein über `GPX_BACKUP_DIR` eingebundener Ordner dient als Sicherungsziel. Beim [Update](docs/INSTALLATION.md#update) die bisherige lokale Compose-Datei vorher sichern.
- SQLite-Sicherungen vom Gerät oder aus dem Sicherungsordner prüfen und nach ausdrücklicher Bestätigung wiederherstellen. Der vorherige Stand bleibt als Download verfügbar.
- Größenlimit für Sicherungsprüfungen, konfigurierbare IP-Bindung und Schutz vor Einbettung in fremde Seiten. Build-Werkzeuge aktualisiert und den privaten Repository-Link aus Ortsanfragen entfernt.
- Anwendungslizenz AGPL-3.0-only hinterlegt. Karten mit Leaflet direkt eingebunden. Schnellstart, Ansichten mit Beispieldaten und automatisierte Prüfungen in GitHub Actions ergänzt.
- Die Titelleiste zeigt das neue gpxTracks-Logo (Tracksymbol mit Schriftzug, als SVG) neben der Versionsnummer. Das Favicon verwendet dasselbe Tracksymbol.

## 1.0.0 – 2026-12-17

Erstes reguläres Release von gpxTracks. Die folgenden Funktionen fassen die Entwicklung seit den Vorabständen `v0.1` bis `v0.7` zusammen.

### Tracks archivieren und finden

- Mehrere GPX-Dateien importieren, identische Dateien erkennen und Originale unverändert herunterladen.
- Tracks mit Namen, Trackart, Tags, Wetter, Schwierigkeit und Verkehrsmittel ergänzen. Manuelle Ortskorrekturen bleiben auch bei einer neuen Zuordnung erhalten.
- Freitext, Zeitraum, Länge, Zusatzdaten und Höhenauffälligkeiten kombinieren. Die Umkreissuche unterstützt Ortsnamen, Koordinaten und Kartenklicks.
- Übersichtskarte, Einzeltrack und aufklappbare Trackdetails nutzen. Auf dem Smartphone lässt sich zwischen Liste und Karte wechseln.

### Orte und Sehenswürdigkeiten

- Regionale OpenStreetMap-Daten direkt auf dem NAS verwalten. Die lokale Auswertung erkennt Ortschaften, Stadtteile, Gemeinden und Sehenswürdigkeiten entlang der Strecke.
- Lokale Daten, Online-Dienste oder eine Kombination auswählen. Für Ortslagen und POI-Kategorien lassen sich eigene Abstände festlegen.
- Unter **Dienste & Regionen** den Katalog aktualisieren, Regionen installieren, Fortschritt prüfen und fehlgeschlagene Abfragen wiederholen.

### Höhenprofil und Track-Editor

- Geglättete Höhenkurve mit geprüften Extremwerten und Streckenorten anzeigen. Die Details erläutern die Berechnung und verknüpfen auffällige Messungen mit Karte und Editor.
- Einzelne Ausreißer werden für die Auswertung korrigiert. Auffällige Messreihen werden zur Prüfung markiert. Hinweise in der Trackliste erscheinen nur bei gezielter Suche.
- Punkte verschieben, einfügen oder entfernen, Start und Ziel kürzen und Höhen für einzelne Punkte oder markierte Bereiche ändern. Zeiten ergänzter Abschnitte lassen sich eingeben oder schätzen.
- Vor dem Speichern die Auswirkungen vergleichen. Gespeicherte Änderungen lassen sich zurücknehmen oder vollständig auf das Original zurücksetzen.

### Sicherung und Betrieb

- Konsistente SQLite-Sicherungen herunterladen oder direkt auf dem NAS erstellen und prüfen. Automatische Sicherungen mit Zeitplan und Aufbewahrung sind optional.
- Bearbeitete Tracks, aktuelle Fassungen oder Originaldateien als ZIP oder direkt auf das NAS exportieren. Auf Wunsch aktualisiert gpxTracks bearbeitete GPX-Dateien nach dem Speichern.
- Einheitliche Kopfzeilen mit Versionsnummer, thematisch gruppierte Einstellungen und ein filterbares Betriebsprotokoll. Die Weboberfläche und die API melden dieselbe Version. Der Dateizusatz für bearbeitete Tracks gilt für Einzel- und Sammelexporte.

- Neues Symbol für den Browser-Tab. Historische Access-Dateien bei `git archive` ausgeschlossen und fünf Python-Cachedateien entfernt.
- Anleitung an die Orts- und POI-Listen angepasst, Git-Updates per Release-Tag beschrieben und Datenbankspalten für Bearbeitungen und NAS-Exporte ergänzt.

### Hinweise zum Umstieg

Vor dem [Update](docs/INSTALLATION.md#update) eine [Sicherung](docs/SICHERUNG.md) erstellen. Projektname, Datenvolume, eigene Compose-Datei und `.env` beibehalten. Beim Start ergänzt die Anwendung fehlende Datenbankstrukturen. Ein GPX-Neuimport ist nicht erforderlich.

Der direkte NAS-Export benötigt einen beschreibbaren Ordner unter `/backup`. Downloads funktionieren auch ohne diese Freigabe. Die SQLite-Sicherung enthält die Trackoriginale und den Bearbeitungsverlauf. Installierte OSM-Regionen und der separat gespeicherte API-Schlüssel sind darin nicht enthalten.
