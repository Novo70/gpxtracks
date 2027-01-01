# Architektur von gpxTracks

Der Container betreibt einen Uvicorn-Prozess. FastAPI liefert die React-Oberfläche und die JSON-API aus. SQLite speichert das Archiv. Die regionalen OSM-Dateien haben ein eigenes Schema und lassen sich unabhängig vom Archiv ersetzen.

## Backend

Alle Pfade in der Tabelle beziehen sich auf `archive/`.

| Aufgabe | Zuständige Module |
| --- | --- |
| Anwendung und Lebenszyklus | `main.py` registriert Router und Middleware, startet Hintergrundaufgaben und koordiniert das exklusive Wiederherstellen. |
| HTTP | `routers/` bündelt Tracks, Editor, Höhen, Wegpunkte, Orte, Regionen und Einstellungen. `common.py` prüft und begrenzt Anfragedaten. |
| Import und Speicherung | `core.py` öffnet Datenbankverbindungen, importiert und löscht Tracks. `gpx_xml.py` liest GPX ohne DTD und schreibt XML mit lokalen Namensräumen. |
| Schema und Auswertungen | `migrations.py` aktualisiert das Archiv. `extractors/` registriert die Auswertungen. `backfill.py` ergänzt fehlende Werte. |
| Bearbeitung | `track_editor.py` verwaltet Änderungen und Historie. `track_split.py` teilt die gespeicherte Punktfolge und ordnet Wegpunkte zu. Die Importfunktionen `prepare_import` und `insert_import` trennen die GPX-Auswertung von der Schreibtransaktion. `metadata.py` prüft eigene Angaben und Aktivitäten. |
| Geometrie und Höhe | `geometry.py` berechnet Kugelabstände und Suchgrenzen. `proximity.py` prüft Wegpunktabstände. `overview.py` erzeugt Vorschauen. `elevation.py` und `height_checks.py` liefern Profil, Kennzahlen und Prüfhinweise. `track_quality.py` nutzt beim selben GPX-Durchlauf die Punktabstände und Zeiten pro Segment. |
| Orte und POIs | `places.py`, `locations.py`, `manual.py`, `route.py`, `overpass.py` und `categories.py` koordinieren Ortssuche, Streckenauswertung, Kategorien und Dienstpausen. |
| Regionale Daten | `regions.py`, `catalog.py`, `local_osm.py` und `osm_*.py` verwalten Quellen, Installation und lokale Abfragen. |
| Konfiguration | `settings.py` trennt öffentliche und gespeicherte Einstellungen. `basemaps.py` liefert Vorlagen und prüft Kartenquellen. `providers.py` verwaltet Dienstzugänge. |
| Austausch | `share.py` nimmt geteilte Dateien an. `exports.py` erzeugt GPX- und ZIP-Ausgaben und verwaltet NAS-Aufträge. `kml.py` schreibt KML. `waypoints.py` verwaltet persönliche Wegpunkte und Besuche. |
| Datensicherung | `backup.py` erstellt und prüft SQLite-Kopien. `restore.py` verwaltet die Vorschau, die vorherige Sicherung und den Austausch der Daten. `events.py` führt das Ereignisprotokoll. |

## Frontend

Unter `frontend/src/` verbindet `App.jsx` Navigation, Auswahl und Bearbeitungsdialoge. Die Hooks halten zusammengehörige Zustände und Nebenwirkungen beieinander.

| Modul | Aufgabe |
| --- | --- |
| `useTrackSearch.js`, `filters.js` | Suchfelder, Entfernungsfilter, verzögerte und abbrechbare Abfragen, lokale Filter und Sortierung |
| `useTrackSelection.js` | Aktiver Track und getrennte Anfragen nach Geometrie und Details. Ergebnisse gelten nur für die gewählte ID und Revision. |
| `useTrackOverview.js`, `useMapView.js` | Übersichtslinien, Kartendarstellung, Vollbild und geteilte Ansicht |
| `Basemaps.jsx`, `basemaps.js` | Auswahl und Konfiguration der vom Backend gelieferten Karten. Eine Vorlagen-URL bestimmt, welche Funktionen und Schlüsselparameter zulässig sind. |
| `Terrain.jsx`, `scene.js`, `terrainBase.js`, `terrainDirection.js`, `terrainNotice.js` | Im Kartenbereich ist jeweils nur Leaflet oder die bei Bedarf geladene MapLibre-Szene aktiv. Beide verwenden `MapTools.jsx` und die gemeinsame Profilposition aus `trackPosition.js`. Rasterkarte und Geländemodell haben getrennte Quellen. |
| `GapRepair.jsx`, `terrainGap.js`, `terrainSources.js` | Der Editor lädt das Höhenmodell auf Wunsch beim Schließen einer Lücke, beim Verlängern eines Segments oder nach Bestätigung für die Auswahl. Alle drei Verfahren teilen sich Abruf, Kachelcache und Randabgleich. Beim Verlängern und beim Lückenschluss verdichtet dieselbe Funktion den gezeichneten Weg. Die 3D-Ansicht und der Editor teilen die Quellendefinitionen. Für die GPX-Bearbeitung nutzt der Browser ausschließlich Terrarium-Kacheln auf Zoomstufe 13. Er interpoliert bilinear über Kachelgrenzen. `points.js` verteilt Zeit und Höhenkorrektur nach Wegstrecke. |
| `trackQuality.js`, `QualityReview.jsx`, `HeightCheck.jsx` | Prüfhinweise, Geschwindigkeits- und Dauergrenzen, Markierungen und Fortschritt der Hintergrundprüfung |
| `TrackEditor.jsx`, `SplitTrack.jsx`, `points.js` | Punktauswahl, Bearbeitungsverlauf, Höhen- und Zeitkorrekturen sowie Vorschau der Teilung |
| `Waypoints.jsx`, `WaypointLibrary.jsx`, `TrackSummary.jsx` | Wegpunktbearbeitung und Detailanzeige |
| `Services.jsx`, `Regions.jsx` | Dienststatus, lokale OSM-Regionen und Regionskatalog |

## Datenfluss

Beim Import bleiben die GPX-Originalbytes erhalten. Ihr SHA-256-Wert identifiziert den Track. Beschreibung und OruxMaps-Texte stammen aus dem Original. Abstand und Suchgrenzen beziehen sich auf die aktuelle Geometrie. Speichern, Rückgängig und Zurücksetzen aktualisieren die Geometriewerte in derselben Transaktion wie die Bearbeitung.

`GET /api/tracks` liefert die Liste einschließlich eigener Angaben. Seit 1.5.0 fehlen die Felder `description` und `gpx_extra` in der Listenantwort. Der Server durchsucht bei einer Textsuche weiterhin die Originalbeschreibung. `GET /api/tracks/{key}/details` liefert nur `description` und `gpx_extra`. Die Geometrie bleibt unter `/api/tracks/{key}/geometry` abrufbar. Die Zusatztexte gehören nicht zur Freitextsuche.

Die Liste liefert in `height_check.quality` die zusätzlichen Messwerte und in `max_speed` die wirksame Grenze in km/h. Die Oberfläche wendet die Grenze beim Filtern und Anzeigen an. `locations.osm_outside` ist bei einer erfolgreichen lokalen Auswertung genau dann wahr, wenn mindestens eine Stichprobe außerhalb aller installierten Auszüge liegt. Bei ausstehender, fehlgeschlagener oder abgeschalteter lokaler Prüfung fehlt das Feld. Bei aktivem Regionsfilter aktualisiert die Oberfläche die Abdeckung über `GET /api/locations/tracks`.

Die Umkreissuche prüft pro Track zunächst eine Kugelkappe um den ersten Punkt. Ihr Radius schließt alle Punkte ein. Bei weniger als einer Halbkugel bleiben auch die kürzeren Großkreisbögen zwischen den Punkten darin. Bei größeren Ausdehnungen und fehlenden Werten entfällt der Ausschluss. SQLite liefert nur die Kandidaten zur genauen Abstandsberechnung. Getrennte Segmente bleiben getrennt. Es gibt keinen räumlichen Index, die Vorauswahl prüft weiterhin eine Zeile pro Track.

## Übertragung der API-Daten

`compression.py` prüft vollständige JSON-Antworten unter `/api/` ab 1.024 Byte. Bei ausdrücklich akzeptiertem GZip wird Stufe 1 verwendet, sofern das Ergebnis kleiner ist. Ab 256 KiB übernimmt ein Hintergrundthread die Komprimierung. `Vary: Accept-Encoding` unterscheidet die Antwortvarianten. Streams, bereits kodierte Antworten und Dateidownloads werden durchgereicht.

## Start und Wiederherstellung

Die Schritte in `migrations.STEPS` laufen in einer gemeinsamen Transaktion. Version 0 umfasst leere und bisher unversionierte Archive. Schritt 1 vereinheitlicht die historischen Strukturen, Schritt 2 ergänzt den räumlichen Vorfilter. Schritt 3 übernimmt `provider_error`, entfernt `poi_m`, vereinigt die historischen Overpass-Spiegel, übernimmt die Versionsmarke der Suchgrenzen und legt `extraction_errors` an. Die historischen Overpass-Adressen sind im Migrationsschritt festgelegt. Eine spätere Änderung der aktiven Server beeinflusst die Übernahme nicht. Schritt 4 ergänzt die Spalte `height_check.quality`. Die Versionsnummer des Schemas ist unabhängig von der Anwendungsversion.

### Normalisierung beim Start

`settings.init()` ergänzt fehlende Vorgaben und prüft bei jedem Start die Kartenkonfiguration. `basemaps.normalize()` übernimmt verbliebene Altfelder nur bei Bedarf. Das erfasst auch Altfelder, die eine andere Programmversion erneut angelegt hat. Bei ungültigen Werten sichert die Anwendung die betroffenen Einstellungen intern und deaktiviert die Karten. Sie protokolliert den Fehler nach Abschluss der Transaktion ohne URLs oder Schlüssel.

### Gemeinsame Wartungssperre

`maintenance.exclusive()` sperrt mit `fcntl.flock` die Datei `archive-maintenance.lock` im Datenverzeichnis für die Dauer der GPX-Nachberechnung oder der Archivübernahme. Alle beteiligten Prozesse müssen dasselbe Datenverzeichnis verwenden. Die Datei bleibt bestehen. Das Schließen des Dateideskriptors oder das Ende des Prozesses gibt die Sperre frei.

Die automatische Nachberechnung wartet unterbrechbar. Der manuelle Befehl bricht bei Belegung ab. Die Wiederherstellung stoppt zuerst die Hintergrundaufgaben und fordert dann die Sperre vor der Rücksicherungskopie an. Bei einer externen Sperre liefert die API HTTP 409. Die Hintergrundaufgaben starten auch nach einem abgewiesenen Versuch wieder. Die Sperre gilt nicht für die Sicherungsvorschau oder normale Trackabfragen. Während der eigentlichen Wiederherstellung bleibt die bestehende API-Zugriffssperre aktiv.

### Prüfung einer Sicherung

Vor der Wiederherstellung prüft die Anwendung eine temporäre Kopie und aktualisiert deren Schema. Nach dem Abgleich mit dem aktiven Archiv folgen die fachlichen Prüfungen. Die Normalisierung der Kartenkonfiguration auf der Kopie bricht bei ungültigen Quellen ab. Erst die bestätigte Übernahme stoppt die Hintergrundaufgaben und ersetzt die Daten innerhalb einer Transaktion. Die räumlichen Suchgrenzen werden nach der Übernahme neu berechnet. Bis dahin bleibt die vollständige Abstandssuche verfügbar.
