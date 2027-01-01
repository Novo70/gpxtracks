# Lokale OpenStreetMap-Daten

## Erste Region installieren

1. Die [Anwendung installieren oder aktualisieren](INSTALLATION.md). Die Regionsverwaltung ist im Dienst `gpx` enthalten.
2. Unter **Einstellungen → Datenquellen** die Betriebsart **Nur lokal** wählen und speichern. Für Gebiete ohne lokale Abdeckung ist alternativ **Lokal mit Online-Ergänzung** verfügbar.
3. **Dienste & Regionen → Lokale OSM-Regionen** öffnen. Unter **Land oder Gebiet** und **Region** den passenden Auszug wählen, zum Beispiel Deutschland und Hessen. **Herunterladen** startet den Import sofort.
4. Unter **Lokale Auswertung** den Fortschritt prüfen und nach Abschluss **Ansicht aktualisieren** wählen. **Neu auswerten** berechnet die lokalen Treffer erneut, ohne die Region herunterzuladen. Meldungen stehen unter **Protokoll → OSM**.

## Welche Daten verlassen das NAS?

| Betriebsart | Streckenauswertung |
| --- | --- |
| Nur lokal | Start, Ziel, Zwischenorte und Sehenswürdigkeiten stammen aus installierten Regionen. Ohne passende Region bleiben lokale Ergebnisse leer. |
| Lokal mit Online-Ergänzung | Die konfigurierten Online-Dienste ergänzen Gebiete außerhalb der lokalen Abdeckung. Ohne installierte Regionen kann das alle Tracks betreffen. |
| Online-Dienste | Die aktivierten Dienste und ihre Adressen bestimmen die Auswertung. Ohne Adresse bleibt der jeweilige Dienst aus. |

Die Online-Ergänzung benötigt die entsprechenden aktivierten Dienste unter **Einstellungen → Orte und Ortssuche** und **Einstellungen → Sehenswürdigkeiten**. Bestehende Anbieterlimits bleiben wirksam. Beim Wechsel der Betriebsart werden ausstehende Streckenaufträge zurückgesetzt. Bereits gesendete Anfragen lassen sich nicht zurückholen.

Bei Online-Ergänzung werden gerundete Ortskoordinaten und Overpass-Kartenausschnitte übermittelt. Abdeckung bezieht sich auf die Gebietsgrenze des Auszugs. Fehlende Einzelobjekte innerhalb dieser Grenze lösen keine zusätzliche Abfrage aus. Für POIs wird die Strecke alle 100 m und an Segmentenden geprüft. Ein Kartenausschnitt an der Grenze kann auch lokal abgedeckte Teile enthalten. Bei sehr kurzen Grenzübertritten oder Rundung kann die Zuordnung abweichen.

Die [Umkreissuche](BEDIENUNG.md#tracks-suchen-und-anzeigen) verwendet in den lokalen Betriebsarten vorhandene Ortsnamen und Koordinaten aus den Regionsdatenbanken. Dafür ist kein erneuter Download erforderlich. Im Mischbetrieb wird der eingegebene Ortsname erst über **Weitere Orte online suchen** an den konfigurierten Dienst übermittelt. Für einen Offline-Einsatz **Nur lokal** wählen, unter **Einstellungen → Kartendarstellung** das automatische Laden der Hintergrundkarte abschalten und die Aktualisierung auf **Nur manuell** lassen. Die Auswahl **Keine Hintergrundkarte** allein genügt in 3D nicht, da für das Gelände weiterhin externe Höhendaten abgerufen werden. Auch im [Trackeditor](BEDIENUNG.md#höhen-für-einen-vorhandenen-bereich-ersetzen) für einen Betrieb ohne externe Abrufe auf das Höhenmodell verzichten. Die Trackprüfung selbst läuft lokal. Das Laden von Regionsdaten erfordert Internet und übermittelt die gewählte Region an Geofabrik.

## Regionen verwalten

Unter **Land oder Gebiet** ein Land wählen, dann unter **Region** den passenden Auszug. Je nach Land stehen auch kleinere Gebiete wie **Bayern › Oberbayern** zur Verfügung. Installierte Auszüge sind markiert. Bestehende Datenbanken für Hessen und Thüringen bleiben beim Update erhalten.

Für **Spanien** die beiden Inselgruppen nacheinander herunterladen. Für Mallorca **Balearen (inkl. Mallorca)** wählen, für La Palma **Kanarische Inseln (inkl. La Palma)**. Beide Pakete enthalten jeweils die gesamte Inselgruppe. **Spanien gesamt** enthält die Balearen, lässt die Kanaren aber aus. Bei deutlichen Überschneidungen mit installierten Auszügen erscheint vor einem neuen Download eine Warnung. Kleine Überlappungen an Gebietsgrenzen können unbemerkt bleiben.

Die Auswahl funktioniert offline mit dem mitgelieferten europäischen Katalog aus dem [Geofabrik-Index](https://download.geofabrik.de/index-v1.json). Unter **Dienste & Regionen → Lokale OSM-Regionen → Regionskatalog** siehst du die Anzahl der verfügbaren Länder und Regionen. **Regionsliste aktualisieren** lädt die Auswahlliste neu und lässt installierte Kartendaten unverändert. Das angezeigte Datum bezieht sich auf die letzte erfolgreiche Aktualisierung der Liste. Schlägt die Aktualisierung fehl, bleibt die bisherige Liste verfügbar.

Auch bei **Nur lokal** fragt die Anwendung beim Wechsel zu einem konkreten Auszug dessen Downloadgröße bei Geofabrik ab. Dabei wird der gewählte Auszug übermittelt. Trackdaten bleiben bei dieser Abfrage auf dem NAS. Die Größe bezieht sich auf die komprimierte PBF-Datei. Der Download ist auch bei unbekannter Größe möglich.

Pro Region entsteht eine SQLite-Datei unter `/data/osm/`. Regionsaktionen starten sofort. Änderungen an Betriebsart, Abstand und Aktualisierungsintervall werden über **Speichern** in der Kopfzeile übernommen. Unter **Einstellungen → Orte und Ortssuche → Max. Abstand zur Ortslage (m)** sind 0 bis 5.000 m möglich. Die Vorgabe beträgt 750 m. Kategorien und POI-Radien gelten für beide Datenquellen.

Ein Download zeigt den Fortschritt in MiB, danach folgen Prüfsummenvergleich und Verarbeitung in fünf Phasen. Der Import kann mehrere Minuten dauern. Der Importprozess und temporäre Dateien benötigen zusätzlichen Arbeitsspeicher und Platz für die PBF sowie die neue Datenbank. Auf kleinen NAS einzelne Bundesländer wählen. Ein Gesamtimport großer Länder kann den verfügbaren Arbeitsspeicher überschreiten.

Wenn sich die Geometrie eines einzelnen OSM-Objekts wegen eines Topologiefehlers nicht verarbeiten lässt, überspringt der Import diese Geometrie und protokolliert die OSM-ID im Containerprotokoll.

Die Anwendung lässt einen Import gleichzeitig zu und ersetzt eine Region erst nach erfolgreicher Prüfung. Bei einem Fehler bleiben bisherige Regionsdaten erhalten. Abgebrochene temporäre Importe werden vor dem nächsten Import bereinigt. Die automatische Aktualisierung ist zunächst aus. Bei 7, 30 oder 90 Tagen zählt das Alter der jeweiligen Datei. Fällige Regionen werden nacheinander aktualisiert. Nach einem Fehler wartet die laufende Anwendung 24 Stunden bis zum nächsten automatischen Versuch. Manuelle Wiederholung ist sofort möglich.

**Entfernen** löscht die ausgewählte Regionsdatei und veranlasst eine neue Auswertung. GPX-Dateien und manuelle Ortskorrekturen bleiben erhalten. Im Mischbetrieb können dadurch neue Online-Abfragen entstehen.

## Bei Downloadproblemen

Bei vorübergehenden Verbindungsfehlern versucht die Anwendung den betroffenen Schritt bis zu dreimal. Bei einer unterbrochenen PBF-Übertragung kann sie innerhalb desselben Imports ab dem letzten gespeicherten Byte fortsetzen, sofern der Server eine eindeutige Dateiversion und Teilabrufe unterstützt. Wenn der Server die gesamte Datei zurückgibt, beginnt die Übertragung von vorn. Ein Neustart des Containers beendet den laufenden Versuch.

Eine zu kurze Übertragung wird mit empfangener und erwarteter Bytezahl gemeldet. Scheitert nur der Abruf der Prüfsumme, bleibt die PBF während der Wiederholungen erhalten. Bei abweichender MD5-Prüfsumme wird die Datei einmal vollständig neu geladen. Weicht die Prüfsumme erneut ab, endet der Import ohne Austausch der Regionsdatenbank.

Unter **Protokoll → OSM** stehen Warnungen und die abschließende Meldung. Bei wiederholten Fehlern vor einem Containerwechsel im Compose-Projektordner die technischen Details prüfen.

```bash
sudo docker compose logs --no-color --tail=150 gpx
```

## Ergebnisse lesen

Unter **Weitere Filter → Eigene Angaben → Tracks außerhalb installierter OSM-Regionen** findest du im lokalen und hybriden Betrieb Strecken mit mindestens einer nicht abgedeckten Stichprobe. Auch wenn Start und Ziel sowie einzelne POIs bekannt sind, kann die Strecke zwischendurch die Region verlassen. Die Streckendetails nennen die Anzahl der Stichproben außerhalb der Regionen. Während der Neuauswertung ist die Trefferliste noch unvollständig.

Für Start und Ziel zählt die nächstgelegene Ortslage innerhalb des eingestellten Abstands. Bei einem Stadtteil (`suburb` oder `quarter`) ergänzt gpxTracks den Gemeindenamen, wenn Endpunkt und Stadtteil derselben eindeutigen Gemeinde zugeordnet sind. So erscheint beispielsweise **Marburg (Biegenviertel)**, auch wenn der Ortspunkt von Marburg außerhalb des Suchradius liegt. Dörfer und Weiler behalten ihren Namen. Die Gruppierung im Höhenprofil bleibt davon unabhängig.

Die Trackdetails zeigen Streckenorte, Gemeinden und POIs. Im Höhenprofil verbinden nummerierte Markierungen die Positionen mit der Legende. Nahe Markierungen teilen sich einen Eintrag. Der Ortsabstand bezieht sich auf kartierte Ortsflächen, eindeutig zugeordnete Wohngebiete oder ersatzweise Ortspunkte. Die [Regeln für Stadtteile und Rückkehr](OSM-PILOT.md#ortsnamen-für-das-höhenprofil) gelten auch hier. Die Textsuche berücksichtigt Einzelorte, Gemeinden und sichtbare POIs. Manuelle Ortskorrekturen haben Vorrang.

Orts- und Verwaltungsdaten sind je nach Region unterschiedlich vollständig. Die Gemeindeerkennung verwendet OSM-Verwaltungsebene 8. Bei gemeinsamen Auszügen und überlappenden Gebieten ist die angezeigte Länder- oder Regionsangabe eine Näherung.

Daten von [© OpenStreetMap-Mitwirkende, ODbL](https://www.openstreetmap.org/copyright), Auszüge von [Geofabrik](https://download.geofabrik.de/).

Der mitgelieferte Katalog `archive/regions.json` enthält eine Auswahl aus dem [Geofabrik-Index](https://download.geofabrik.de/technical.html) mit deutschen Anzeigenamen und Beziehungen der Regionen untereinander. Quelle der Daten © Geofabrik GmbH und OpenStreetMap-Mitwirkende, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Die Anwendungslizenz gilt für den Programmcode. Die regionalen PBF-Dateien sind nicht im Repository enthalten.
