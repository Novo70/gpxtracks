# gpxTracks

Mit gpxTracks archivierst du GPX-Tracks auf dem eigenen NAS oder Server. Du kannst Tracks auf der Karte vergleichen, im Höhenprofil untersuchen und im Track-Editor korrigieren. Beim Bearbeiten bleibt die importierte Originaldatei erhalten.

## Sicherheitshinweis

gpxTracks besitzt keine integrierte Authentifizierung und keine Benutzer- oder Rollenverwaltung. Alle Personen und Geräte mit Netzwerkzugriff können über die Oberfläche und API sämtliche Tracks und persönliche Orts- und Zeitdaten lesen, herunterladen und verändern, Einstellungen ändern sowie das gesamte Archiv ersetzen. Die Anwendung ausschließlich in abgesicherten, vertrauenswürdigen Netzwerken oder über ein VPN für berechtigte Nutzer betreiben. Nicht direkt im Internet freigeben.

Der Port ist standardmäßig auf allen IPv4-Schnittstellen des Hosts verfügbar. Netzwerkzugriff durch Firewall oder eine geeignete IP-Bindung beschränken. Ein vorgeschalteter Proxy mit eigener Authentifizierung muss auch die API schützen. [Hinweise zur sicheren Bereitstellung](docs/INSTALLATION.md#sichere-bereitstellung).

## Schnellstart

Das Projekt mit Docker Compose im Ordner der `compose.yaml` starten.

```bash
docker compose up -d --build
```

Im Browser `http://<NAS-IP>:8094/gpx/` öffnen und **Importieren** wählen. Beim [Update](docs/INSTALLATION.md#update) zuerst eine Sicherung erstellen und die bisherigen Volume-Zuordnungen beibehalten.

## Funktionen

- gpxTracks als [Web-App auf Android installieren](docs/INSTALLATION.md#android-app-installieren) und GPX-Dateien über das Teilen-Menü importieren. Dafür sind HTTPS und eine Verbindung zum Server erforderlich.
- Direkt in der Karte zwischen 2D und [3D](docs/BEDIENUNG.md#einen-track-in-3d-ansehen) wechseln, die Laufrichtung einblenden und die Position mit dem Höhenprofil abgleichen. Für die Geländeansicht ruft der Browser externe Karten- und Höhendaten ab.
- Den aktuellen Track als KML für Google Earth exportieren, auf Wunsch mit persönlichen Wegpunkten.
- OruxMaps-Zusatztexte wie Wetterberichte aus der Originaldatei in den Trackdetails lesen.
- Tracks nach Bestätigung löschen. Beim Sammelimport werden identische, zuvor gelöschte Dateien erkannt und nur auf Wunsch erneut importiert.
- Tracks mit Aktivität, Tourenform, Bewertung, Wetter, Schwierigkeit, Stichwörtern und Notizen ergänzen sowie nach diesen und weiteren Kriterien suchen und filtern.
- Persönliche Wegpunkte auf der Karte anlegen, bearbeiten und mit eigenen Kategorien versehen. Nahe Wegpunkte finden, mehreren Tracks zuordnen und für jeden Besuch eine eigene Notiz hinterlegen. Ausgewählte Tracks als ZIP und aktuelle GPX-Kopien mit persönlichen Wegpunkten herunterladen.
- Lokale OpenStreetMap-Regionen für Orte und Sehenswürdigkeiten installieren. Online-Dienste und Hintergrundkarte sind optional.
- Mit der [Trackprüfung](docs/BEDIENUNG.md#trackauffälligkeiten-prüfen) GPS-Ausreißer, Lücken sowie auffällige Höhen, Geschwindigkeiten und Aufzeichnungszeiten finden. Über die Filter auch die lokale OSM-Abdeckung prüfen.
- Im [Trackeditor](docs/BEDIENUNG.md#track-bearbeiten) Punkte korrigieren, Aufzeichnungslücken schließen und [Tracks teilen](docs/BEDIENUNG.md#track-teilen). Auf Wunsch Geländehöhen von Mapzen über AWS für neue oder vorhandene Punkte übernehmen.
- SQLite-Sicherungen und GPX-Exporte herunterladen oder auf dem NAS ablegen. Die SQLite-Sicherung umfasst auch die eigenen Angaben und persönlichen Wegpunkte. Ein Archiv lässt sich nach einer Prüfung vollständig wiederherstellen.

Für den Betrieb ohne externe Abfragen die [Hinweise zu lokalen Daten](docs/OSM.md) beachten. Sicherungen enthalten persönliche Orts- und Zeitdaten. Eine Kopie außerhalb des NAS aufbewahren.

## Dokumentation

- [Installation und Update](docs/INSTALLATION.md)
- [Bedienung](docs/BEDIENUNG.md)
- [Lokale OpenStreetMap-Daten](docs/OSM.md)
- [Sicherung, GPX-Export und Wiederherstellung](docs/SICHERUNG.md)
- [Gesamte Dokumentation](docs/README.md)
- [Änderungsprotokoll](CHANGELOG.md)

## Einblicke

Die Abbildungen zeigen künstlich erzeugte Beispieldaten ohne Hintergrundkarte.

![Track mit eigenen Angaben, persönlichen Wegpunkten und Höhenprofil](docs/bilder/eigene-angaben.png)

Weitere Ansichten: [Grunddaten](docs/bilder/track.png) · [Drei-Spalten-Ansicht](docs/bilder/track-split.png) · [Track-Editor und Höhenprofil](docs/bilder/editor.png) · [Sicherung mit Prüfbericht](docs/bilder/backup.png)

## Geschichte von gpxTracks

Die Datenbank meiner aufgezeichneten Wander- und Radrouten habe ich ursprünglich in Microsoft Access aufgebaut. Diese Access-Datenbank habe ich schrittweise um weitere Funktionen erweitert und dort über VBA-Makros Abfragen von Orts- und POI-Daten integriert. Später habe ich mit Hilfe von KI ein Webfrontend zu dieser Datenbank aufgebaut.

Um die Flexibilität zu verbessern und mich vom proprietären Access zu lösen, habe ich die Anwendung dann - ebenfalls mit KI-Unterstützung - zu einer unabhängigen Web-Anwendung weiterentwickelt, die über VPN auch mobil erreichbar ist. Dadurch kann ich z. B. direkt im Urlaub die Tracks in die Datenbank aufnehmen und bei Bedarf nachbearbeiten.

Für die fehlerfreie Funktionsfähigkeit kann ich keine Garantie übernehmen.

## Lizenz

Der Anwendungscode von gpxTracks steht unter der [GNU Affero General Public License, Version 3](LICENSE) (`AGPL-3.0-only`). Für eingebundene Bibliotheken und Daten gelten die jeweiligen eigenen Lizenzen. Der Frontend-Build erzeugt die Lizenzhinweise unter `/gpx/THIRD-PARTY.md`. Hinweise zu OpenStreetMap und Geofabrik stehen in der [Datendokumentation](docs/OSM.md).
