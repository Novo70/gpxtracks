# Optionales OSM-Kommandozeilenwerkzeug

Für den normalen Betrieb genügt die [Regionsverwaltung der Webanwendung](OSM.md). Dieses optionale Werkzeug erstellt und durchsucht einen isolierten Index im Arbeitsverzeichnis `/pilot`. Es hat keinen Zugriff auf das Datenvolume der Anwendung. Der automatische Download verwendet Hessen. Mit `build --pbf` ist auch ein eigener regionaler Auszug möglich.

## Separaten Index erstellen

Im Projektordner einen eigenen Testordner außerhalb des Repositories vorbereiten. Eine passende GPX-Datei unter `../osm-test/test.gpx` ablegen.

```bash
mkdir -p ../osm-test
docker build -f Dockerfile.osm -t gpx-osm-test .
docker run --rm -u "$(id -u):$(id -g)" -v "$PWD/../osm-test:/pilot" gpx-osm-test build
docker run --rm --network none -u "$(id -u):$(id -g)" -v "$PWD/../osm-test:/pilot:ro" gpx-osm-test query test.gpx
```

Falls Docker erhöhte Rechte braucht, den Docker-Befehlen `sudo` voranstellen. Das Verzeichnis muss für den angemeldeten Benutzer beschreibbar sein. Bei Problemen mit dem Download die [Hessen-Datei von Geofabrik](https://download.geofabrik.de/europe/germany/hessen.html) separat als `hessen.osm.pbf` ablegen und statt `build` die Option `build --pbf hessen.osm.pbf` verwenden. Die MD5-Prüfung erfolgt nur beim automatischen Download. Dann wird die PBF nach dem Import entfernt. Ein erneuter Aufbau ersetzt die bisherige Indexdatei erst nach erfolgreicher Erstellung. Nicht gleichzeitig mehrfach starten.

Die letzte JSON-Zeile des Imports enthält Dauer, Dateigrößen, maximalen Prozessspeicher (Linux) und Anzahl pro Kategorie. Die Abfrage zeigt zuerst Dauer, Ortslagen, Gemeinden, ungedeckte Stichproben und Anzahl, danach jeden Treffer mit Streckenkilometer und Abstand in Metern. Zeiten enthalten weder Containerstart noch Ausgabe. Die Ausgabe kann genaue Positionen enthalten.

Optional: Mit `query test.gpx --compare overpass.json` eine vollständige Overpass-JSON-Antwort mit `out geom` für dasselbe Gebiet vergleichen. Bei mehreren Gebieten müssen alle Elemente in einer gemeinsamen elements-Liste enthalten sein. Der Vergleich zählt gemeinsame und listet abweichende OSM-IDs nach Anwendung der Standardfilter. Unterschiedliche Datenstände und Gebietsgrenzen können Abweichungen verursachen.

## Entfernung zu Ortschaften einstellen

Nach einem Code-Update das Image neu bauen. Enthält der Index bereits Ortslagen (Tabelle `locality`), kann er unverändert weiterverwendet werden. Ältere Datenbanken einmal mit `build` neu erstellen. Jede Abfrage kann einen eigenen Abstand verwenden. Ohne Angabe gelten 750 Meter. Für 250 Meter genügt folgender Aufruf.

```bash
docker run --rm --network none -u "$(id -u):$(id -g)" -v "$PWD/../osm-test:/pilot:ro" gpx-osm-test query test.gpx --place-meters 250
```

Der Wert muss eine ganze Zahl ab 0 sein. Bei 0 muss der Track die zugeordnete Fläche oder den Ortspunkt berühren. Gemeindegrenzen und POI-Radien bleiben unabhängig davon. Die erste JSON-Zeile enthält den verwendeten Radius in `place_meters` und die nach Streckenkilometern sortierten Treffer in `places`. Pro OSM-Objekt erscheint der geringste Abstand (`meters`) mit zugehöriger Position (`km`). Bei längerer Durchquerung ist diese Position kein verlässlicher Ortseingang.

Die Suche umfasst Städte, Dörfer, Weiler und Stadtviertel (`city`, `town`, `village`, `hamlet`, `suburb`, `quarter`). Das Feld `basis` gibt an, worauf sich die Messung bezieht.

| Wert | Bezug |
| --- | --- |
| `place` | Benannte OSM-Ortsfläche, bei gleichnamigem Ortspunkt innerhalb der Fläche mit diesem zusammengeführt |
| `residential` | Wohngebiet mit genau einem der berücksichtigten Ortspunkte |
| `node` | Ortspunkt, wenn keine passende Fläche vorliegt |

Wohngebiete sind eine Näherung. Bei mehreren passenden Flächen gleicher Art wird die größte verwendet. Weitere Siedlungsteile können fehlen. Beim Ortspunkt kann der Abstand zum bebauten Rand deutlich kleiner sein als der ausgegebene Wert. Verwaltungsgrenzen dienen ausschließlich der getrennten Gemeindeauswertung (`municipalities`).

## Ortsnamen für das Höhenprofil

Die erste JSON-Zeile enthält zusätzlich `profile_places`. Das Feld beschreibt die gruppierten Orte im Höhenprofil. Jeder Eintrag enthält den Namen, die Position auf der Strecke (`km`), den kleinsten Abstand der Gruppe (`meters`) und die OSM-Kennungen der zugehörigen Einzeltreffer (`members`). Über diese Kennungen lassen sich die ursprünglichen Namen unter `places` nachschlagen.

- Stadtteile (`suburb`, `quarter`) werden einer Stadt zugeordnet, wenn ihre Referenzpunkte eindeutig im selben Gemeindegebiet liegen, der Stadtname dem Gemeindenamen entspricht und ihre Streckenpositionen im selben GPX-Segment höchstens 500 m auseinanderliegen. Dörfer und Weiler bleiben eigenständig.
- Bei einer Durchquerung zählen die direkten Begegnungen. Weitere Annäherungen ohne Berührung der Ortslage entfallen für dieses Objekt. Liegt der Track vollständig außerhalb, gilt der eingestellte Suchradius.
- Eine erneute Begegnung im selben Segment setzt einen aufgezeichneten Punkt mehr als 100 m außerhalb der Ortslage bzw. des Suchradius voraus. Diese Toleranz verhindert Mehrfachmeldungen am Rand. Bei wenigen Trackpunkten können kurze Ausflüge unentdeckt bleiben.
- Start und Rückkehr werden an den jeweiligen Streckenenden angezeigt, sofern sie innerhalb der betreffenden Ortsfläche liegen. GPX-Segmente werden getrennt ausgewertet. Fehlende Strecken dazwischen werden nicht ergänzt.

## Auswertung

Der Import liest die Datei mehrfach, damit nur benötigte Knoten im Speicher bleiben. Die [separate SQLite-Datei](DATENBANK.md#regionaler-osm-index) enthält benannte Objekte aus den 18 POI-Kategorien, einschließlich standardmäßig ausgeblendeter Kategorien. Ein räumlicher Index liefert Kandidaten; die vorhandene Streckenberechnung berücksichtigt Linien, Flächen und Segmentlücken. Es gelten die Standardradien aus `archive/categories.py`. Alternative Namen und Wikipedia-/Wikidata-Verweise werden übernommen, soweit vorhanden; es werden keine externen Beschreibungen geladen.

Gemeinden werden anhand von Verwaltungsflächen (admin_level 8) alle 100 m sowie an Segmentenden geprüft. Der Kilometer bezeichnet die erste Stichprobe, keine exakte Grenzquerung. Kurze Durchquerungen können fehlen. Fehlende Referenzen (`incomplete`), ungültige Flächen, verschachtelte Relationen und Ausschnittgrenzen können Lücken verursachen. Auch null ungedeckte Stichproben sind kein Nachweis vollständiger POI-Abdeckung.

Daten: [© OpenStreetMap-Mitwirkende, ODbL](https://www.openstreetmap.org/copyright), regionaler Auszug von Geofabrik.
