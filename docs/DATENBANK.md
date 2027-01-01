# SQLite-Datenbank

Im Docker-Betrieb liegt die Datenbank unter `/data/archive.sqlite` im Volume `archive`. [migrations.py](../archive/migrations.py) verwaltet alle Schemaänderungen des Archivs. SQLite speichert den letzten abgeschlossenen Schritt in `PRAGMA user_version`. Die Schritte 1 und 2 übernehmen unversionierte Archive und ergänzen den räumlichen Vorfilter. Schritt 3 übernimmt `provider_error`, bereinigt alte Parameter und Overpass-Daten und ergänzt die Fehlerverwaltung der Auswertungen. Die bisherige Marke `center_lat_version` wird als `spatial_bounds_version` übernommen. Schritt 4 ergänzt `height_check.quality`. Die regionalen OSM-Indizes und der separate Höhen-Cache werden getrennt verwaltet.

Die Tabelle `parameter` (Zeile mit `name = activities`) enthält den geordneten Aktivitätskatalog als JSON mit stabilen IDs, Symbolen, Farben, Status, Anzeige der Schwierigkeit, optionaler Höchstgeschwindigkeit (`max_speed` in km/h), Importvorgabe und Versionsnummer. Bei älteren Katalogen werden fehlende Geschwindigkeitsgrenzen anhand der Aktivitäts-ID ergänzt. Explizites `null` schaltet die Geschwindigkeitsprüfungen für diese Aktivität aus. Bis zur ersten Anpassung gelten die Vorgaben aus [metadata.py](../archive/metadata.py). Bei der Mehrfachbearbeitung werden alle Trackrevisionen in einer gemeinsamen Transaktion geprüft. Die Stichwortliste wird vor der Längenprüfung (2.000 Zeichen einschließlich Trennzeichen) normalisiert und dedupliziert. Notizen sind auf 10.000 Zeichen begrenzt.

Bei der Übernahme älterer Archive bleiben frühere Metadaten zunächst in `tracks.meta` gespeichert. Nicht unterstützte Felder bzw. Auswahlwerte werden beim Lesen ausgeblendet und beim nächsten Speichern eigener Angaben (auch als Mehrfachbearbeitung) entfernt. Die vorherige SQLite-Sicherung ermöglicht bei Bedarf die Auswertung der alten Werte.

## `tracks`

Ein Datensatz pro importierter GPX-Datei. Die Tabelle enthält sowohl das unveränderte Original als auch die Daten für Karte, Suche und Zusatzinformationen.

| Spalte | SQLite-Typ | Bedeutung |
| --- | --- | --- |
| `id` | TEXT, Primärschlüssel | SHA-256 der Originaldatei als Hex-Zeichenfolge. Identische Dateiinhalte werden unabhängig vom Namen nur einmal importiert. |
| `filename` | TEXT | Ursprünglicher Dateiname ohne Verzeichnispfad. Gleiche Namen sind möglich. |
| `title` | TEXT | Aus der GPX-Datei gelesener Trackname oder Dateiname ohne Endung. Ein manuell gepflegter Trackname steht in `meta`. |
| `start`, `finish` | TEXT, optional | Beim Import erste und letzte vorhandene Zeitangabe. Bei geänderten Endpunkten gilt deren Zeit oder `NULL` bei fehlender Zeit. |
| `km` | REAL | Streckenlänge in Kilometern. Lücken zwischen Segmenten werden nicht mitgerechnet. |
| `segments` | TEXT (JSON) | Liste von Tracksegmenten, jeweils als Liste von Koordinatenpaaren `[Breitengrad, Längengrad]`. Dient der Karte und der Umkreissuche. |
| `time_note` | TEXT, optional | Hinweis zu manuell ergänzten und geschätzten Zeitangaben im aktiven Bearbeitungsstand. |
| `edited` | BLOB, optional | Aktuelle GPX nach manueller Bearbeitung. Ohne Abweichung vom Import steht hier NULL. |
| `original` | BLOB | Unveränderte Bytes der importierten GPX-Datei. |
| `meta` | TEXT (JSON) | Eigene Angaben als Textwerte mit den Schlüsseln `Trackname`, `Aktivität` (ID), `Bewertung` (1–5), `Tourenform`, `Tags` (Stichwörter), `Wetter`, `Schwierigkeit` und `Notizen`. Mehrfachwerte sind kommasepariert. Standard ist `{}`. |
| `location_edits` | TEXT (JSON) | Manuelle Korrekturen je Track für `origin` und `destination` mit optionalen Feldern `town`, `region`, `country`. Standard `{}`. Gleicher Versionsschutz wie bei `meta`. |
| `description` | TEXT | Beschreibung aus GPX, leer falls nicht vorhanden. |
| `gpx_extra` | TEXT | OruxMaps-TEXTO aus der Original-GPX-Datei, leer ohne Zusatztext; NULL bis zur Nachberechnung. Ältere Sicherungen werden nach Wiederherstellung ergänzt. Die interne Versionsmarke `parameter.gpx_extra_version` veranlasst bei Änderungen des Extraktors einmalig eine erneute Auswertung. |
| `gap_m` | REAL | Luftlinie zwischen Start und Ziel in Metern. NULL bis zur Nachberechnung. |
| `center_lat`, `center_lon`, `radius_km` | REAL | Koordinaten des ersten Trackpunkts in Grad und Radius in Kilometern für die räumliche Vorauswahl. NULL bis zur Berechnung. Die Umkreissuche prüft dann die vollständige Geometrie. |
| `revision` | INTEGER | Beginnt bei `0` und steigt bei Änderungen der eigenen Angaben oder des Tracks. Verhindert, dass eine ältere Bearbeitung neuere Angaben überschreibt. |

## `extraction_errors`

Eine Zeile pro fehlgeschlagener Nachberechnung. `track_id` und `extractor` bilden den Primärschlüssel. `version` enthält die Auswertungsversion, `failed_at` den UTC-Zeitpunkt und `reason` die Kategorie XML, Geometrie oder Auswertung. Die betroffenen Zielfelder bleiben NULL. Für erfolgreiche Auswertungen wird keine Zeile benötigt.

Bei einer neuen Auswertungsversion, erfolgreicher manueller Wiederholung oder Tracklöschung werden die zugehörigen Fehler entfernt. Eine Geometrieänderung ersetzt die Geometriewerte und entfernt nur deren Fehler. Beim Wiederherstellen werden Fehler aus der Sicherung verworfen, damit fehlende Werte einmal neu geprüft werden. Technische Ausfälle wie SQLite-Fehler sperren keine Auswertung.

## `deleted_tracks`

Dauerhafte Löschvormerkung: `id` (SHA-256 der Original-GPX-Datei, Primärschlüssel), `deleted_at` (UTC-Zeitpunkt). Beim Löschen werden die Vormerkung und die Entfernung der Trackdaten einschließlich abhängiger Einträge in derselben Transaktion gespeichert. Gemeinsam verwendete Orts-/POI-Caches sowie unveränderte externe Sicherungen bleiben erhalten. Ein ausdrücklich bestätigter Neuimport entfernt die Vormerkung in derselben Transaktion wie das Einfügen des Tracks. Die Tabelle ist Bestandteil der SQLite-Sicherung; ältere Sicherungen ohne diese Tabelle bleiben wiederherstellbar.

## `track_edits`

Beim Teilen wird der erste Abschnitt als Bearbeitung abgelegt. Die beim Teilen erzeugte GPX-Datei mit dem gewählten Namen ist das Original des zweiten Tracks. Ihr Inhalt bestimmt dessen Track-ID. Beide Änderungen und die Zuordnung der Wegpunkte erfolgen in einer SQLite-Transaktion. Doppelte oder zuvor gelöschte Dateien führen zum Abbruch. Es gibt keine dauerhafte Verknüpfung zwischen den Teilen.

Der [Punkteditor](../archive/track_editor.py) speichert jeden Bearbeitungsstand unter dem zusammengesetzten Primärschlüssel `(id, revision)`.

| Spalte | SQLite-Typ | Bedeutung |
| --- | --- | --- |
| `id` | TEXT | Track-ID aus `tracks.id`. |
| `revision` | INTEGER | Revision des Tracks beim Speichern der Bearbeitung. |
| `stamp` | TEXT | Speicherzeit in UTC, standardmäßig `CURRENT_TIMESTAMP`. |
| `summary` | TEXT | Zusammenfassung der Änderungen für den Verlauf. |
| `points` | BLOB | Mit zlib komprimierter JSON-Stand der Trackpunkte. |

Jeder Originalpunkt referenziert sein nichtleeres Segment und seine Position im Import. Verschobene Punkte behalten die Referenz, die Messzeit und ihre GPX-Erweiterungen. Ergänzungen haben keine Originalposition. Bei geschätzter Zeit steht im Punkt zusätzlich `estimated` auf `true`. Eine aus dem Geländemodell übernommene Höhe trägt die Markierung `terrain: true`. Die bearbeitete GPX nennt die Modellquelle in `src` und erhält eine bereits vorhandene Quellenangabe. Die Sicherung enthält alle Stände. Das Zurücknehmen entfernt den letzten Stand, das Zurücksetzen den gesamten Verlauf des Tracks.

Die aktive GPX, Geometrie, Zeiten, Länge, Start-Ziel-Abstand, Höhenprüfung und Revision werden in einer Transaktion aktualisiert. Der Prüfstatus wird dabei zurückgesetzt. Neu gesetzte Endpunkte ohne Zeit haben NULL als Zeitwert. Bei geänderter Geometrie werden Kartenvorschau und Endkoordinaten ersetzt sowie streckenbezogene Orts- und POI-Ergebnisse verworfen. Gemeinsam verwendete Orts- und Gebietsdaten bleiben erhalten. Die Dublettenprüfung verwendet weiterhin den Hash des Imports.

## NAS-Sicherung und GPX-Export

Die Parameter `backup_path`, `backup_db`, `backup_gpx`, `backup_suffix`, `backup_year` und `backup_replace` bestimmen Ziel, Dateinamen, Gruppierung und manuelle Aktualisierung. `backup_schedule`, `backup_time`, `backup_keep` und `backup_auto_gpx` steuern die optionalen Automatiken. Die [Betriebsanleitung](SICHERUNG.md) beschreibt die Freigabe.

[archive/exports.py](../archive/exports.py) führt in `nas_file` ein Verzeichnis der geschriebenen Dateien. Der Primärschlüssel ist `(folder, name)`. Die Dateien selbst liegen außerhalb des Archivs.

| Spalte | SQLite-Typ | Bedeutung |
| --- | --- | --- |
| `folder` | TEXT | Zielordner unter `/backup`, ggf. mit Jahresordner. |
| `name` | TEXT | Dateiname im Zielordner. |
| `owner` | TEXT | Bei Sicherungen `manual` oder `scheduled`, bei GPX-Dateien Track-ID mit `-original` oder `-edit`. |
| `digest` | TEXT | SHA-256-Prüfsumme der geschriebenen Datei in Hexadezimaldarstellung. |
| `size` | INTEGER | Dateigröße in Bytes. |
| `modified` | INTEGER | Änderungszeit laut Dateisystem in Nanosekunden seit der Unix-Epoche. |
| `created` | TEXT | Zeitpunkt der letzten Ausgabe in UTC (ISO 8601). |
| `version` | INTEGER | Exportierte Bearbeitungsrevision, bei Originalen und Datenbanksicherungen `0`. |

- `backup_period` hält je Sicherungsordner (`folder`, TEXT, Primärschlüssel) den letzten erfolgreichen automatischen Sicherungstag (`period`, TEXT) fest.
- `export_queue` enthält je Track (`id`, TEXT, Primärschlüssel) die zuletzt zum automatischen Export vorgemerkte Revision (`revision`, INTEGER). Die Vormerkung wird mit der Trackänderung gespeichert und bei Erfolg nur für die verarbeitete Revision entfernt.

## `height_check`

Die [Höhenprüfung](../archive/height_checks.py) speichert pro unveränderlicher Track-ID die Regelversion, die Anzahl korrigierter Einzelwerte (`spikes`), auffälliger Abschnitte (`warnings`) und fehlender Höhen (`missing`). `empty` kennzeichnet Tracks ohne gültige Höhe. `reviewed` hält die manuelle Prüfung unabhängig von den Zusatzdaten fest. Die SQLite-Sicherung enthält auch diesen Status.

Die optionale Spalte `quality` enthält ein versioniertes JSON-Objekt. Es speichert je Art die Prüfmarkierung und Messwerte mit gegebenenfalls nullbasierten Segment- und Punktindizes. Für Geschwindigkeitswechsel enthält `change.candidates` ab Regelversion 3 den ersten bestätigten Wechsel und danach nur neue Höchstwerte des anhaltenden Tempos in zeitlicher Reihenfolge. Die Anzeige wählt den ersten Wert über der aktuellen Grenze. Für andere Arten genügt ein Messwert. Die Auswertung vergleicht ungerundete Werte, bei Gleichstand bleibt die frühere Stelle erhalten. Bei ausstehender Zusatzprüfung ist `quality` NULL, nach einem Fehler steht dort `{}` bis zum nächsten Start. Bestehende Höhendaten einschließlich Prüfstatus bleiben dabei erhalten. Dauer, Spitzengeschwindigkeit und Mindesttempo des auffälligen schnellen Abschnitts sind Messwerte, über deren Anzeige der aktuelle Filter bzw. die Aktivität entscheidet. Änderungen der Aktivität erfordern keine erneute GPX-Analyse. Bei geänderten Messregeln `track_quality.VERSION` erhöhen. Der Dienst ersetzt dann nur die Zusatzbefunde und behält die Höhenmarkierung. Beim Speichern, Rückgängigmachen oder Zurücksetzen im Punkteditor werden alle Ergebnisse samt Prüfstatus neu aufgebaut.

Fehlende Einträge werden beim Start und nach Importen ergänzt. Bei einem Neustart werden fehlgeschlagene Prüfungen (`failed`) wiederholt. Eine geänderte Höhenregelversion macht die bisherigen Ergebnisse einschließlich Prüfstatus ungültig. Änderungen der Glättungsstrecke und der Mindesthöhenänderung beeinflussen die Prüfung nicht.

## `parameter`

Die Abstände `waypoint_radius` (Standard 100 m) und `waypoint_duplicate` (Standard 20 m, 0 deaktiviert die Warnung) werden auch bei der Wiederherstellung älterer Sicherungen mit den Standardwerten ergänzt, falls sie fehlen. Vorschläge werden lokal aus der aktuellen Geometrie berechnet. Erst eine bestätigte Zuordnung erzeugt einen Eintrag in `track_waypoints`.

Eine Zeile pro globaler Einstellung: `name` (TEXT, Primärschlüssel) und `wert` (TEXT), beide Pflichtfelder. Beim Start ergänzt gpxTracks fehlende Vorgaben. Die bisherigen Werte `tiles` und `attribution` werden bei Bedarf in `basemaps` übernommen und anschließend entfernt. Eine vorhandene Kartenliste hat Vorrang. Bei einem Start mit ungültigen Karteneinstellungen bleiben die ursprünglichen Werte unter `invalid_basemaps`, `invalid_tiles` bzw. `invalid_attribution` erhalten. Beim erfolgreichen Speichern einer geänderten Kartenliste oder nach ausdrücklicher Auswahl der Löschoption entfernt die Anwendung diese drei Parameter in derselben Transaktion. Bis zur Löschung liefert die Einstellungs-API den Hinweis `invalid_maps=true`. Diese internen Parameter können Adressen und Schlüssel enthalten. Sie sind Bestandteil der Datenbanksicherung und werden weder in den öffentlichen Einstellungen noch im Ereignisprotokoll ausgegeben.

| Name | Bedeutung | Vorgabe |
| --- | --- | --- |
| `osm_mode` | Datenquelle für Orte und POIs (`local`, `hybrid`, `online`) | `online` |
| `osm_m` | Maximaler Abstand zur Ortslage in Metern (0–5000) | 750 |
| `osm_days` | Aktualisierung in Tagen (0 manuell, 7, 30, 90) | 0 |
| `backup_path` | Sicherungsziel innerhalb der Freigabe | `/backup` |
| `backup_db`, `backup_gpx` | Unterordner für Sicherungen und GPX-Dateien | `Datenbank`, `GPX` |
| `backup_suffix` | Dateizusatz für bearbeitete GPX-Dateien | `_bearbeitet` |
| `backup_year`, `backup_replace` | Jahresordner, manuelle Aktualisierung eigener Exporte | 1, 0 |
| `backup_schedule`, `backup_time` | Sicherungsintervall und Uhrzeit (Europe/Berlin) | `off`, `03:00` |
| `backup_keep`, `backup_auto_gpx` | Anzahl automatischer Sicherungen und GPX-Automatik | 14, 0 |
| `reverse` | HTTPS-Endpunkt zur automatischen Ortszuordnung | leer |
| `provider` | Anbieter: `custom` für eigene Adressen, `maps_co` für Geocode.maps.co | `custom` |
| `geocoder` | HTTPS-Suchadresse für die optionale Online-Ortssuche | leer bzw. einmalige Übernahme beim Update |
| `basemaps` | Geordnete JSON-Liste mit bis zu 16 Kartendiensten inklusive Quellenangaben und ggf. öffentlichem MapTiler-Schlüssel | `[]` |
| `tiles_enabled` | Hintergrundkarte bei eingerichteter Adresse laden (`1` ja, `0` nein) | `1` |
| `gpx_extra_version` | Interne Versionsnummer der OruxMaps-Textauswertung | `2` |
| `description_version`, `gap_m_version`, `spatial_bounds_version` | Interne Versionsnummern für Beschreibung, Start-Ziel-Abstand und die drei gemeinsam berechneten Suchgrenzen | `1` |
| `route_places` | Zwischenorte ermitteln (1/0) | 0 |
| `sample_m` | Abstand der Ortsstichproben in Metern | 1000 |
| `poi_log_all` | Auch kurze, kleine Overpass-Erfolge protokollieren (1/0) | 0 |
| `elevation_enabled` | Geglättete Höhenwerte in den Grunddaten (1/0). Das Diagramm zeigt immer die geglättete Kurve. | 1 |
| `elevation_window` | Glättungsstrecke in Metern (5–500) | 50 |
| `elevation_threshold` | Mindesthöhenänderung für Richtungswechsel in Metern (0–30) | 3 |
| `poi_auto` | Automatische POI-Downloads bei vorhandener Adresse (1/0) | 1 |
| `overpass` | Primäre Overpass-HTTPS-Adresse, leer deaktiviert den Dienst | leer |
| `poi_failover` | Automatischer Wechsel zwischen FOSSGIS und Private.coffee (1/0) | 1 |
| `poi_switch_after` | Aufeinanderfolgende Dienstfehler (1–7) | 3 |
| `poi_timeout` | Netzwerk-Timeout in Sekunden (30–180) | 90 |
| `poi_daily` | Abfragen je UTC-Tag (1–1000) | 100 |
| `poi_interval` | Mindestpause zwischen Abfragen in Sekunden (10–3600) | 10 |
| `loop_m` | Maximaler Start-Ziel-Abstand für Rundtouren in Metern (0–5000) | 100 |
| `radius` | Suchradius in km | 15 |
| `interval` | Mindestpause zwischen Ortsanfragen in Sekunden | 1.1 |

Die Oberfläche zeigt die aktiven Einstellungen. Die Einträge `saved_geocoder`, `saved_reverse` und `saved_overpass` merken sich zuvor verwendete Adressen, auch wenn der Dienst deaktiviert ist. Keine Geheimnisse eintragen. Angaben mit Nachkommastellen stehen mit Dezimalpunkt in SQLite.

## `track_preview`

`id` (TEXT, Primärschlüssel) entspricht `tracks.id`. `geometry` (TEXT, Pflichtfeld) enthält vereinfachte Segmente im JSON-Format von `tracks.segments`. Fehlende Vorschauen entstehen beim Abruf der Übersicht. Änderungen an Zusatzdaten erfordern keine Neuberechnung.

## `places_cache`

Zwischenspeicher für manuelle Ortsabfragen. Der gemeinsame Primärschlüssel besteht aus `provider` und `q`.

| Spalte | SQLite-Typ | Bedeutung |
| --- | --- | --- |
| `provider` | TEXT | Konfigurierter Suchendpunkt des Ortsdienstes. |
| `q` | TEXT | Normalisierter Suchbegriff: Leerraum vereinheitlicht, Groß-/Kleinschreibung ignoriert. |
| `data` | TEXT (JSON) | Trefferliste mit `name`, `lat` und `lon`. `[]` steht für eine erfolgreiche Abfrage ohne Treffer. |
| `expires` | REAL | Ablauf als Unix-Zeit in Sekunden: nach 180 Tagen bei Treffern, sonst nach einem Tag. |

## `places_limit`

Speichert die nächste zulässige externe Anfrage je Ortsdienst, auch über einen Containerneustart hinweg. Ein gültiger Cache-Treffer ist während einer Pause weiter verfügbar.

| Spalte | SQLite-Typ | Bedeutung |
| --- | --- | --- |
| `provider` | TEXT, Primärschlüssel | Konfigurierter Suchendpunkt. |
| `protected` | REAL | Frühester zulässiger Zeitpunkt nach manuellem Zurücksetzen (Unix-Sekunden). |
| `until` | REAL | Unix-Zeit in Sekunden, bis zu der Anfragen an diesen Endpunkt pausieren. |

## Tabellen ansehen

Lade in der Anwendung eine [SQLite-Sicherung](SICHERUNG.md) herunter und öffne sie in DB Browser for SQLite. So kannst du die Tabellen ansehen und Abfragen ausführen, ohne das laufende Archiv zu verändern:

```sql
SELECT filename, title, start, ROUND(km, 2) AS km, meta
FROM tracks
ORDER BY start DESC, filename
LIMIT 20;
```


## Ortszuordnung

[archive/locations.py](../archive/locations.py) legt die folgenden Tabellen an. Beide sind in der SQLite-Sicherung enthalten.

- `track_ends`: `id` (TEXT, Primärschlüssel) entspricht `tracks.id`. `origin` und `destination` (TEXT) sind gerundete Koordinatenpaare als Breite,Länge mit drei Nachkommastellen.
- `locality`: `provider` und `point` (TEXT) sowie `zoom` (INTEGER) bilden den Primärschlüssel. Zoom 10 gilt für Start/Ziel, 14 für Zwischenorte. Beim Update werden bekannte Endpunkte Zoom 10 zugeordnet, übrige Einträge Zoom 14. Bei alten Überschneidungen ist die ursprüngliche Abfrageart unbekannt; ggf. „Orte neu suchen“ nutzen. `label` (TEXT) enthält die verfügbaren Angaben zu Ort, Region und Land. NULL bedeutet noch kein Ergebnis; leerer Text steht für einen abgeschlossenen Nichttreffer. `town`, `region` und `country` (je TEXT, optional) enthalten die getrennten Angaben. Bestehende Beschriftungen mit drei durch Komma und Leerzeichen getrennten Teilen werden einmalig in dieser Reihenfolge übernommen. Sonstige alte Einträge bleiben als `label` erhalten. Manuelle Korrekturen stehen ausschließlich in `tracks.location_edits`. `failures` (INTEGER) zählt Fehlversuche, ab drei ruht der Eintrag. Erfolgreiche Ergebnisse bleiben gespeichert.
- `places_limit` speichert auch die Wartefristen der automatischen Zuordnung.

Das Höhenprofil wird aus der aktuellen Fassung berechnet. Bei bearbeiteten Tracks ist das `tracks.edited`, sonst `tracks.original`.

## `provider_error`

`provider` (TEXT, Primärschlüssel) und `code` (INTEGER) halten eine Ablehnung des Zugriffs durch Geocode.maps.co (401 oder 403) über Neustarts hinweg fest. Ersetzen oder Löschen des Schlüssels entfernt diesen Eintrag. Der Schlüssel selbst liegt [außerhalb der Datenbank](SICHERUNG.md).

## `events`

[archive/events.py](../archive/events.py) hält die jüngsten 5.000 Ereignisse in der SQLite-Datenbank. Sie sind Teil der Sicherung.

| Spalte | Typ | Bedeutung |
| --- | --- | --- |
| id | INTEGER PRIMARY KEY | Laufende Ereignisnummer |
| created | TEXT | UTC-Zeitpunkt |
| level | TEXT | Info, Warnung oder Fehler |
| area | TEXT | Funktionsbereich |
| message | TEXT | Ereignistext |
| filename | TEXT, optional | Dateiname beim Import |
| track_id | TEXT, optional | Zugehörige Track-ID für die Dateinamensanzeige |

Status der automatischen Rundtour-Erkennung und Entfernung zum Suchpunkt werden bei der Abfrage berechnet.

## Streckenauswertung

[archive/route.py](../archive/route.py) verwaltet vier Tabellen. Die SQLite-Sicherung enthält auch diese Daten.

| Tabelle | Schlüssel | Inhalt |
| --- | --- | --- |
| `poi_categories` | code | Pro Kategorie Aktivierung `enabled` (0/1) und Abstand `meters` (10–1000 m). Ersetzt `parameter.poi_m`. |
| `route_sample` | id, seq | Track-ID und laufende Nummer, gerundeter Koordinatenschlüssel `point` und Abfrageart `zoom` für `locality`, Streckenkilometer `km`, GPX-Segment `segment`. |
| `route_index` | id | Je Track: Ortsabstand `spacing`, Overpass-Adresse `provider`, Indexradius `radius` (1000 m), Gebiete `cells` und ungefilterte Treffer `hits` als JSON. `areas_done` zählt ausgewertete Teilgebiete einschließlich leerer Ergebnisse, `areas_total` alle benötigten Teilgebiete (NULL bei ausstehender Neuberechnung). `complete`: 0 offen, ggf. mit Teiltreffern, 1 fertig, −1 manuelle Wiederholung erforderlich, −2 automatische Wiederholung vorgemerkt. |
| `poi_area` | provider, cell | Gebiet im 0,1°-Raster mit Rand. `data` enthält benannte OSM-Objekte mit Kategorie und ggf. Umrissen als JSON, NULL bei offener Abfrage oder `split` als Verweis auf vier Teilgebiete mit Suffix `:0` bis `:3`. `failures` zählt technische Fehler, `timeouts` aufeinanderfolgende Zeitüberschreitungen. `retry_at`: 0 bereit, positive Unix-Zeit für Wiederholung, −1 gestoppt. Index `poi_schedule` für die Warteschlange. |
| `poi_health` | provider | UTC-Tag `day`, erfolgreiche und fehlerhafte Versuche `success` und `errors`, Stand der letzten manuellen Freigabe `offset`, Fehlerfolge `streak` und Pausengrund `reason`. |
| `poi_server` | provider | UTC-Tag `day`, Anzahl und Gesamtdauer der gemessenen Abrufe `samples` und `seconds`, aufeinanderfolgende Dienstfehler `outages`, letzter Start `started` (Unix-Sekunden). |
| `poi_usage` | provider | `day` ist der UTC-Tag seit Unix-Epoche, `requests` die Anzahl gestarteter Abfragen an diesem Tag. |

In `poi_area` und `route_index` verwenden FOSSGIS und Private.coffee als gemeinsamen Schlüssel die bisherige FOSSGIS-Adresse. Die übrigen Tabellen zählen je tatsächlichem Endpunkt. Das Tageskontingent summiert für beide Server die Aufrufe abzüglich manueller Freigaben. `places_limit` speichert auch die nächste erlaubte Overpass-Abfrage. Ortsstichproben und Endpunkte teilen sich den Cache `locality`.

## `reverse_health`

`provider` (TEXT, Primärschlüssel) und `streak` (INTEGER, maximal 5) speichern die Folge technischer Fehler bei der automatischen Ortszuordnung bis zur nächsten gültigen Antwort. Die konkrete Wartefrist liegt in `places_limit`.

## `track_refresh`

Manuelle Suchaufträge: `id` (Track), `kind` (places oder pois) und `target` (gerundete Position oder Gebietskennung) bilden den Primärschlüssel. `intermediate` kennzeichnet Zwischenorte. `status` ist open, done oder error. Ein neuer Auftrag ersetzt die letzte Ausführung für diesen Track und diese Suchart. Die bestehenden Wartefristen und Tageskontingente gelten auch für diese Aufträge.

## Regionaler OSM-Index

Das [separate Kommandozeilenwerkzeug](OSM-PILOT.md) erzeugt diese Datei. Sie liegt außerhalb des Archivs und ist aus dem regionalen OSM-Auszug neu erstellbar.

- `feature`: interne ID, eindeutige OSM-Kennung (Typ/ID), Name, Kategorie, Referenzpunkt (lat/lon), Geometrie und zusätzliche Namens- und Wissensverweise als JSON. Punkte haben keine zusätzliche Geometrie. Wege und Relationen speichern Linien mit Rollen als JSON (Breite, Länge), Gemeinden WKB-Flächen (Länge, Breite).
- `bounds`: RTree mit derselben ID und den äußeren Koordinaten west/east/south/north für die Vorauswahl.
- `locality`: OSM-Kennung, Name, Ortstyp, Referenzpunkt, Messgrundlage und optional Flächenringe als JSON. Die lokale Umkreissuche liest Ortsnamen und Referenzpunkte direkt aus installierten Regionen und fasst Treffer gleicher OSM-Kennung zusammen.
- `locality_bounds`: eigener RTree für die Ortsauswahl mit variablem Abstand. Indizes ohne Ortslagen erfordern einen Neuaufbau.
- `metadata`: Schlüssel/Wert für Quelldatei und Lizenzvermerk.

## Lokale Streckenauswertung

- `osm_track` speichert je Track-ID die abgeleiteten lokalen Daten als JSON und einen Fehlerindikator. Ein neuer Regionsstand oder geänderter Ortsradius führt zur Neuberechnung. Die POI-Auswahl filtert die vollständigen Treffer bei der Anzeige.
- `osm_version` enthält die Signatur der installierten Dateien für die Prüfung nach einem Neustart.
- `/data/osm/catalog.json` enthält nach einer manuellen Aktualisierung die Auswahl mit Gebietshierarchie, Downloadpfaden und Überschneidungen. Bei fehlender oder unlesbarer Datei greift die Anwendung auf `archive/regions.json` zurück. Die Kennungen bestehender Regionsdateien bleiben erhalten.
- Je Region liegt eine eigene Datei unter `/data/osm/<kennung>.sqlite` mit dem [Schema des regionalen Index](#regionaler-osm-index). Neu geladene Regionen enthalten zusätzlich die Geofabrik-Gebietsgrenze unter `metadata.outline` als WKB. Die Anwendung öffnet sie für die Auswertung schreibgeschützt.

## Separater Cache für Höhengewinne

`/data/gains.sqlite` enthält die Tabelle `gain`. Sie steht außerhalb von `archive.sqlite` und wird nicht in die SQLite-Archivsicherung aufgenommen. Fehlende oder veraltete Cachewerte werden im Hintergrund neu berechnet.

| Spalte | SQLite-Typ | Bedeutung |
| --- | --- | --- |
| `track_id` | TEXT, Primärschlüssel | ID des Tracks. |
| `content` | TEXT | SHA-256 der aktuellen GPX-Fassung. |
| `config` | TEXT | Version der Höhenberechnung und verwendete Höhenparameter. |
| `meters` | INTEGER, optional | Berechneter Höhengewinn in Metern, NULL bei fehlenden Werten. |

## Persönliche Wegpunkte

[waypoints.py](../archive/waypoints.py) legt drei Tabellen an.

- `waypoint_categories` speichert ID, Namen, Farbe, Version, Aktivstatus und Sortierposition einer Kategorie. Die zentrale Verwaltung prüft die Katalogversion bei Änderungen und zählt die Wegpunkte und unterschiedlichen Tracks je Kategorie. Beim Update von 1.1.0 legt die Anwendung die Tabellen automatisch mit dem Standardkatalog an.
- `waypoints` enthält UUID, Name, Beschreibung, Breite, Länge, optionale Höhe, Kategorie-ID, Zeitstempel, Status (`active`, 1 für aktiv, 0 für nicht mehr vorhanden) und Version. Beim Update und bei der Wiederherstellung älterer Sicherungen wird der Status mit 1 vorbelegt. Die Version schützt vor dem Überschreiben paralleler Änderungen.
- `track_waypoints` verknüpft Tracks und Punkte über den zusammengesetzten Primärschlüssel (track_id, waypoint_id). Pro Zuordnung stehen eine mehrzeilige Notiz (`note`, bis 4.000 Zeichen) und eine optionale lokale Besuchszeit (`visited_at`, `YYYY-MM-DDTHH:MM` ohne Zeitzone oder NULL) zur Verfügung. Beim Speichern prüft die Anwendung die gemeinsame Wegpunktversion. Beim Entfernen entfällt zuerst die Zuordnung, der Punkt erst mit der letzten Zuordnung.

Die zentrale Verwaltung prüft Version und bisherige Trackzuordnungen und speichert Änderungen gemeinsam in einer Transaktion. Erhaltene Zuordnungen behalten ihre Besuchsdaten. Die Funktion `points(c, key)` liefert die zugeordneten Punkte für die Trackansicht und für GPX-Kopien mit persönlichen Wegpunkten.
