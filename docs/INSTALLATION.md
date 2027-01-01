# Installation und Update auf dem NAS

## Sichere Bereitstellung

**Sicherheitshinweis:** gpxTracks besitzt keine integrierte Authentifizierung und keine Benutzer- oder Rollenverwaltung. Alle Personen und Geräte mit Netzwerkzugriff können über die Oberfläche und API sämtliche Tracks und persönliche Orts- und Zeitdaten lesen, herunterladen und verändern, Einstellungen ändern sowie das gesamte Archiv ersetzen. Die Anwendung ausschließlich in abgesicherten, vertrauenswürdigen Netzwerken oder über ein VPN für berechtigte Nutzer betreiben. Nicht direkt im Internet freigeben.

- Netzwerkzugriff per Firewall bzw. `GPX_BIND_IP` auf die vorgesehenen Schnittstellen und berechtigten Geräte beschränken. Gastnetze getrennt halten. Keine Internet-Portweiterleitungen einrichten.
- Bei Verwendung eines Reverse Proxys mit eigener Authentifizierung den gesamten Host schützen, insbesondere `/gpx/` und `/api/`. Ein direkter, ungeschützter Zugriff auf den Containerport darf die Zugriffskontrolle nicht umgehen. HTTPS allein beschränkt den Nutzerkreis nicht.
- Die Bestätigung einer Wiederherstellung und technische Schutzmaßnahmen gegen Anfragen fremder Webseiten ersetzen keine Zugriffskontrolle. Sicherungen ebenfalls vor unberechtigtem Zugriff schützen.

## Android-App installieren

1. Im Heimnetz oder VPN einen HTTPS-Host mit einem auf dem Smartphone vertrauenswürdigen Zertifikat einrichten. Den gesamten Host an gpxTracks weiterleiten. Die Pfade `/gpx/` und `/api/` beibehalten. Für große Dateien am Proxy mindestens 33 MiB pro Anfrage erlauben.
2. In Chrome auf Android `https://<Hostname>/gpx/` aufrufen und über das Menü **Zum Startbildschirm hinzufügen → Installieren** wählen. Die HTTP-Adresse der NAS-IP reicht dafür nicht aus.
3. Über das App-Symbol starten und prüfen, ob die Trackliste ohne Browserleiste erscheint. Zum Test eine GPX-Datei teilen und zunächst **Verwerfen** wählen.

Die App benötigt weiterhin eine Verbindung zum Server. Sie hält weder Karten noch Tracks für die Offline-Nutzung vor. Nach Serverupdates die App schließen und neu öffnen. Bei einer Änderung des Hostnamens die App über die neue Adresse installieren.

## Erste Installation

Voraussetzung ist Docker mit Compose auf dem NAS.

1. Das Release entpacken oder das Repository klonen und in den Ordner mit `compose.yaml` wechseln. Den Projektordner auch bei Updates beibehalten.
2. Optional die Datei `.env` neben `compose.yaml` anlegen. Ohne sie verwendet gpxTracks Port 8094 auf allen IPv4-Schnittstellen und ein separates Docker-Volume für Sicherungen. Für eine bestimmte lokale Adresse, einen anderen Port oder ein [externes Sicherungsziel](SICHERUNG.md#optionales-ziel-auf-dem-nas) nur die benötigten Zeilen übernehmen und anpassen.

   ```dotenv
   GPX_PORT=8095
   GPX_BIND_IP=127.0.0.1
   GPX_BACKUP_DIR=/volume1/Datensicherung/gpxTracks
   GPX_RESTORE_MAX_MIB=2048
   ```

   Mit `127.0.0.1` ist der Port nur auf dem Docker-Host erreichbar. Für direkten Zugriff aus dem Heimnetz die LAN-IP des NAS wählen oder die Zeile weglassen. Bei einem Proxy in einem anderen Container dessen Erreichbarkeit prüfen. Keine Portweiterleitung aus dem Internet einrichten.
3. Die Anwendung starten. Auf einem NAS je nach Berechtigung `sudo` voranstellen.

   ```bash
   docker compose up -d --build
   ```

4. Im Browser `http://<NAS-IP>:8094/gpx/` öffnen und unter **Einstellungen → Über gpxTracks** die Versionsnummer prüfen. Bei abweichendem Port oder lokaler IP-Bindung die Adresse entsprechend anpassen. Für einen Reverse Proxy den gesamten Host weiterleiten. Die Oberfläche liegt unter `/gpx/`, die API unter `/api/`.

Über **Importieren** GPX-Dateien hinzufügen oder unter **Sicherung** ein [bestehendes Archiv wiederherstellen](SICHERUNG.md#archiv-wiederherstellen). Tracklinien und Höhenprofil funktionieren ohne Hintergrundkarte. Für [lokale Ortsdaten](OSM.md) die benötigten Regionen installieren.

## Update

1. Eine [SQLite-Sicherung herunterladen und prüfen](SICHERUNG.md). Bisherige Version, Projektname, Einbindungen und `.env` festhalten. Bei sehr alten Installationen vor dem Austausch die [Hinweise für ältere Versionen](#hinweise-beim-überspringen-älterer-versionen) beachten.
2. Das Release-ZIP im bisherigen Projektordner entpacken, ohne eine weitere Ordnerebene anzulegen. Bei Git-Installation mit `git status --short` lokale Änderungen prüfen und sichern. Den zur gewünschten Release-Version gehörenden Tag wählen, hier für 1.6.0 nach Veröffentlichung des Tags.

   ```bash
   git fetch origin --tags
   git checkout --detach refs/tags/v1.6.0
   ```

   Bei einem Tag ist „detached HEAD“ normal. Wer einem Branch folgt, verwendet dort weiterhin `git pull --ff-only`.
3. Die neue `compose.yaml` mit der bisherigen Konfiguration vergleichen. Eigene Volume-Zuordnungen und Sonderoptionen übernehmen. Eine vorhandene `.env` mit `GPX_BACKUP_DIR` weiterverwenden.
4. Vor dem Start mit `docker compose config` insbesondere die Zuordnungen für `/data` und `/backup` kontrollieren. Danach neu bauen.

   ```bash
   docker compose up -d --build
   ```

5. Die Anwendung neu laden und die Version unter **Einstellungen → Über gpxTracks**, die Trackzahl und das Sicherungsziel prüfen. Bei der Android-Web-App die Anwendung schließen und erneut öffnen.

Die Daten liegen in `/data/archive.sqlite` im Volume `archive` mit Compose-Projektpräfix. Bei einem unerwartet leeren Archiv zuerst Projektname und Volume prüfen. `docker compose down -v` würde das Volume entfernen. Für die Rückkehr zu einer älteren Version deren passende Sicherung in einem separaten Volume prüfen.

### Update auf 1.6.0

- Beim ersten Start aktualisiert gpxTracks das Archiv auf Schema 4. Ein erneuter GPX-Import ist nicht erforderlich. Behalte die Sicherung vor dem Update für eine mögliche Rückkehr zur vorherigen Version.
- Die [Trackprüfung](BEDIENUNG.md#trackauffälligkeiten-prüfen) ergänzt die neuen Hinweise lokal im Hintergrund. Bis zum Abschluss können weitere Treffer hinzukommen. Bisherige Höhenhinweise und Prüfmarkierungen bleiben erhalten. Fehler siehst du unter **Protokoll**.
- Prüfe unter **Einstellungen → Aktivitäten** die [Höchstgeschwindigkeiten](BEDIENUNG.md#aktivitäten-verwalten). Änderungen wirken auch auf bereits importierte Tracks.
- Prüfe bei einem bearbeiteten Track die Originaldatei, den Bearbeitungsverlauf und die Wegpunktzuordnungen. Für einen Betrieb ohne externe Abfragen beachte die [Hinweise zum Höhenmodell](#optionales-höhenmodell-im-trackeditor).

### Hinweise beim Überspringen älterer Versionen

- **1.4.x oder älter** – Die räumlichen Suchgrenzen werden im Hintergrund ergänzt. Die Umkreissuche bleibt verfügbar. Prüfe das [Protokoll](BEDIENUNG.md#ereignisprotokoll) auf fehlerhafte Auswertungen und deaktivierte Karten. Eigene API-Anwendungen müssen [lange GPX-Texte separat abrufen](ARCHITEKTUR.md#datenfluss).
- **1.3.0 oder älter** – Die bisherige Hintergrundkarte wird übernommen. Die Kartendarstellung prüfen und die Seite nach der Nachberechnung der OruxMaps-Texte neu laden.
- **1.2.0 oder älter** – Vorhandene Wegpunkte gelten zunächst als aktiv. Sicherungen ohne Löschvormerkungen enthalten keinen Schutz vor dem Wiederimport früher gelöschter Tracks.
- **1.1.0 oder älter** – Vor der ersten Bearbeitung die eigenen Angaben prüfen. Trackart und Verkehrsmittel werden nicht automatisch zugeordnet. Frühere Wetter- und Schwierigkeitsangaben erscheinen nur bei passenden Auswahlwerten. Beim Speichern, auch bei Mehrfachbearbeitung, entfallen nicht mehr unterstützte Werte. Die ursprüngliche Sicherung aufbewahren.
- **1.0.0 oder älter** – Die eigene `compose.yaml` vor dem Entpacken oder Git-Wechsel außerhalb des Projektordners sichern und aus dem Arbeitsverzeichnis verschieben. Den bisherigen NAS-Sicherungspfad als `GPX_BACKUP_DIR` hinterlegen. Verweise auf `compose.backup.yaml` aus Startskripten und Aufgaben entfernen.

## Ortssuche aktivieren

Für die lokale Umkreissuche genügt eine [installierte OSM-Region](OSM.md) in der Betriebsart **Nur lokal** oder **Lokal mit Online-Ergänzung**. Die folgenden Schritte betreffen die optionale Online-Suche.

Für **Geocode.maps.co** siehe [Einrichtung mit API-Schlüssel](#geocodemapsco). Die folgenden Angaben beziehen sich auf **Nominatim-kompatibel · eigene Adressen**.

Unter **Einstellungen → Orte und Ortssuche** die Online-Ortssuche aktivieren, die vollständige HTTPS-Adresse eines öffentlichen Nominatim-kompatiblen Suchdienstes eintragen und speichern. Beispiel für gelegentliche manuelle Anfragen:

    https://nominatim.openstreetmap.org/search

Beim Update wird eine bisherige kompatible `GPX_GEOCODER_URL` beim ersten Start einmalig übernommen. Den alten Eintrag danach aus der lokalen `.env` entfernen. Compose reicht den Wert nur für die Migration weiter. Leere oder nicht unterstützte Adressen (etwa HTTP) bleiben deaktiviert. Der Server verbindet sich nur mit öffentlichen IP-Adressen über HTTPS auf Port 443 und folgt keinen Weiterleitungen. Keine Zugangsdaten, Abfrageparameter oder Fragmente in Dienstadressen verwenden.

[Nutzungsbedingungen](https://operations.osmfoundation.org/policies/nominatim/) beachten. Keine vertraulichen Suchbegriffe eingeben. Im Mischbetrieb löst nur **Weitere Orte online suchen** eine externe Ortssuche aus. In der Betriebsart **Online-Dienste** dazu **Ort online suchen** oder Enter im Ortsfeld verwenden. Anschließend den Ort auswählen. Die lokale Trackliste wird automatisch gefiltert.

Ergebnisse werden je Dienst und Suchbegriff 180 Tage, leere Trefferlisten einen Tag gespeichert. Ein einzelner Serverprozess begrenzt ausgehende Abfragen auf eine pro eingestellter Mindestpause (Standard und Minimum 1,1 Sekunden). Eine vom Dienst verlangte Wartezeit (429/503) bleibt auch nach Neustart erhalten.

## Hintergrundkarte einrichten

Unter **Einstellungen → Kartendarstellung** die gewünschten Quellen hinzufügen und speichern. Bei einer Neuinstallation ist zunächst kein Dienst eingerichtet. Eine bestehende Kartenliste bleibt beim Update erhalten.

- **Standardkarte** nutzt [OpenStreetMap](https://operations.osmfoundation.org/policies/tiles/).
- **Topografisch** nutzt [OpenTopoMap](https://www.opentopomap.org/about) mit Geländeschummerung und Höhenlinien.
- **Satellit (MapTiler)** benötigt einen eigenen [MapTiler-Cloud-Schlüssel](https://cloud.maptiler.com/account/keys/). Nur einen öffentlichen Browser-Schlüssel verwenden und beim Anbieter auf die verwendeten Domains beschränken. Er steht in den Einstellungen, in Datenbanksicherungen und in den Abrufen des Browsers. Keinen geheimen Schlüssel eintragen. Tarif, Kontingent und Lizenzbedingungen des Anbieters prüfen. Der Browser nutzt den Schlüssel für MapTiler-Satellitenbilder und in der 3D-Ansicht auch für das MapTiler-Höhenmodell.
- **Eigene Karte** benötigt eine HTTPS-Adresse mit je einem Platzhalter für `{z}`, `{x}` und `{y}`, etwa `https://tile.openstreetmap.org/{z}/{x}/{y}.png`. Keine Zugangsdaten, Suchparameter oder Fragmente eingeben. Die Quellenangabe als Text hinterlegen und die maximale native Zoomstufe des Dienstes beachten.

Bei älteren Archiven mit nur einer Kartenadresse übernimmt gpxTracks diese als erste Karte und ergänzt die fehlenden Vorlagen für Standardkarte und Topografie. Der Browser ruft Kacheln für den sichtbaren Ausschnitt direkt beim gewählten Anbieter ab. Dieser erfährt dabei die IP-Adresse und den Kartenausschnitt. Die Auswahl der Hintergrundkarte ist unabhängig von der lokalen Ortssuche. **Hintergrundkarte automatisch laden** abschalten, um alle Hintergrundkarten zu deaktivieren, ohne die Konfiguration zu löschen.

### Optionale 3D-Ansicht

MapLibre GL JS wird beim Frontend-Build lokal gebündelt. Beim Öffnen der 3D-Ansicht lädt der Browser das separate Modul und die Geländedaten. Beim ersten Aufruf bestätigst du den Hinweis mit **3D laden**. Dafür braucht der Browser WebGL 2 und Zugriff auf die jeweiligen Kartendienste. Ein zusätzlicher Container oder eine Datenbankmigration ist nicht erforderlich.

Bei aktiver Satellitenvorlage verwendet die Ansicht MapTiler Terrain RGB v2 unabhängig von der gewählten Hintergrundkarte. Diese Abrufe können das Kontingent belasten. Ohne aktive Satellitenvorlage ist kein Schlüssel erforderlich. Dann kommen die [Höhendaten von Mapzen](https://registry.opendata.aws/terrain-tiles/) über Amazon S3. Der Browser übermittelt dabei IP-Adresse und angeforderte Kacheln. Auch eigene HTTPS-XYZ-Karten können in 3D verwendet werden, sofern der Anbieter Kachelabrufe für WebGL (CORS) zulässt. Wenn die Karte nicht geladen werden kann, einen anderen Dienst wählen oder die Hintergrundkarte ausschalten. Der separate Höhendienst bleibt dabei aktiv. Sind alle Karten deaktiviert, wird auch die 3D-Ansicht nicht geladen.

### Optionales Höhenmodell im Trackeditor

Für **Höhenmodell anwenden** und **Höhenmodell verwenden** lädt der Browser Mapzen Terrain Tiles von Amazon S3. Das gilt auch bei deaktivierter Hintergrundkarte, bei **Nur lokal** und mit eingerichtetem MapTiler-Schlüssel. Die [Bedienungsanleitung](BEDIENUNG.md#aufzeichnungslücke-schließen) beschreibt die übertragenen Daten und die Grenzen der Höhenschätzung. Ohne diese Abrufe kannst du weiterhin linear interpolieren oder Höhen von Hand setzen.

## Start prüfen

```bash
sudo docker compose ps -a
sudo docker compose logs --tail=60 gpx
curl -I --max-time 5 http://127.0.0.1:8094/gpx/
```

Bei abweichender Konfiguration den Port anpassen. Bei `Restarting` zuerst die Logs prüfen. Antwortet die Anwendung direkt, aber nicht über HTTPS, den Proxy und die lokale DNS-Auflösung prüfen.


## Automatische Ortszuordnung

Bei eigenen Adressen ist die Reverse-Adresse zunächst leer. Die manuelle Ortssuche bleibt unabhängig davon verfügbar. Für die automatische Zuordnung ist ein öffentlich erreichbarer, für Serienabfragen zugelassener Nominatim-kompatibler HTTPS-Endpunkt mit JSONv2 und Adressdaten erforderlich (Pfad typischerweise `/reverse`, keine URL-Parameter oder Zugangsdaten). Die öffentliche Nominatim-Instanz von OpenStreetMap ist für diesen Hintergrundlauf gesperrt.

Vor dem Speichern die Mindestpause passend zum Anbieter einstellen. Das Speichern startet die Übermittlung gerundeter Start- und Zielkoordinaten für den gesamten Bestand und spätere Importe. Je unterschiedlicher Position und Dienst wird ein Ergebnis gespeichert. Bei gleichem Host teilen sich Suche und Zuordnung die Mindestpause. Bei HTTP 429/503 wartet die Anwendung mindestens 60 Sekunden und beachtet längere Retry-After-Fristen. Andere Fehler führen zu längeren Pausen; nach drei Fehlversuchen je Position ist ein manueller Neustart für diese Position erforderlich. Ein einzelner Anwendungsprozess ist vorgesehen.

## Geocode.maps.co

1. Bei [Geocode.maps.co](https://geocode.maps.co/) einen API-Schlüssel anlegen. gpxTracks über HTTPS im Heimnetz oder VPN öffnen.
2. Unter **Einstellungen → Orte und Ortssuche → Anbieter für Ortsdaten** den Eintrag **Geocode.maps.co** wählen. Schlüssel eingeben und **Online-Ortssuche für den Umkreis** aktivieren. Die Mindestpause von 1,1 Sekunden gilt für beide Suchrichtungen zusammen.
3. **Speichern** und mit **Ort online suchen** oder **Weitere Orte online suchen** einen neuen Ortsnamen ausprobieren. Speichern allein prüft den Schlüssel nicht.
4. Bei Bedarf unter **Einstellungen → Orte und Ortssuche → Start und Ziel automatisch zuordnen** die Verarbeitung des gesamten Bestands einschalten und speichern. Die oben beschriebenen Wartezeiten gelten auch hier.

Die Auswahl setzt die passenden Dienstadressen ein. Eigene Dienstadressen bleiben für einen späteren Wechsel gespeichert. Der Schlüssel wird als Bearer-Header ausschließlich an die [vorgesehenen Endpunkte](https://geocode.maps.co/docs/endpoints/) geschickt. Der Browser erhält nach dem Speichern nur den Speicherstatus. Bei HTTP 401/403 pausieren neue Anfragen bis zur erneuten Schlüsseleingabe. Bei leerem Schlüsselfeld bleibt der bisherige Wert erhalten. **Gespeicherten Geocode.maps.co-Schlüssel löschen** und speichern entfernt ihn und deaktiviert die zugehörigen Dienste.

## Entlang der Strecke

Bei der Erstinstallation sind beide Dienste ohne Adresse inaktiv. Bei der Erstaktivierung von Overpass ist **POIs automatisch abfragen** standardmäßig eingeschaltet. Bestehende Tracks werden beim Aktivieren automatisch berücksichtigt.

1. **Einstellungen → Orte und Ortssuche** öffnen. Für Zwischenorte die automatische Start-/Zielzuordnung einschalten und **Zwischenorte über den Ortsdienst ermitteln** wählen. Nur einen für Serienabfragen geeigneten Dienst verwenden. Bei Geocode.maps.co gilt der bisherige Schlüssel.
2. Unter **Einstellungen → Sehenswürdigkeiten** den Schalter **Overpass verwenden** aktivieren und unter **Primärer Server** [FOSSGIS](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html), [Private.coffee](https://overpass.private.coffee/) oder eine eigene öffentliche HTTPS-Overpass-Adresse ohne Schlüssel wählen. Bei den beiden vorgegebenen Servern ist der automatische Wechsel standardmäßig aktiv. Wer Gebietsausschnitte nur an einen Anbieter übermitteln möchte, schaltet den Wechsel aus. Der Server erhält rechteckige Gebietsausschnitte. Der API-Schlüssel des Ortsdienstes wird nicht an Overpass gesendet.
3. **Speichern** startet die Auswertung im Hintergrund. Bei 1.000 m Abstand benötigt ein Track von 15 km mit einem Segment bis zu 14 zusätzliche Ortsabfragen, sofern keine Punkte wiederverwendet werden. An den Ortsdienst gehen Koordinaten mit drei Nachkommastellen.

FOSSGIS und Private.coffee teilen sich ein lokales Kontingent von standardmäßig 100 Abfragen pro UTC-Tag und zehn Sekunden Mindestabstand zwischen den Starts. Eigene Endpunkte zählen separat. Die Einstellungen erlauben 1–1.000 Abrufe, 10–3.600 Sekunden Abstand und 1–7 aufeinanderfolgende Dienstfehler bis zum Wechsel. Das Zeitlimit für Verbindung und Empfang beträgt 90 Sekunden (30–180 s) je blockierendem Netzwerkvorgang. Die angeforderte Rechenzeit der Overpass-Abfrage bleibt bei 25 Sekunden. Auch manuelle Aufträge, Fehlversuche und Teilgebiete zählen mit. Um 00:00 UTC beginnt ein neuer Tag. Der Geocode.maps.co-Schlüssel gilt nur für Ortsdaten. Overpass erhält keinen Schlüssel.

Bei Antworten über 8 MiB oder zwei aufeinanderfolgenden Zeitüberschreitungen für ein fehlendes Gebiet wird dieses geviertelt (maximal drei Ebenen). Zu große Teilgebiete auf der letzten Ebene erfordern eine manuelle Prüfung. Technische Fehler verlängern die dienstweite Pause von einer auf bis zu 64 Minuten. Anbieterfristen haben Vorrang. Die lokale Auswertung bereits geladener Gebiete läuft weiter.

Unter **Protokoll → Strecke** erscheinen Fehler und erfolgreiche Overpass-Abrufe über 10 Sekunden oder über 2 MiB. Mit **Alle Overpass-Abrufe protokollieren** erscheinen auch die übrigen Abrufe. Jeder Messwert zeigt die Dauer in Sekunden einschließlich Verbindungsaufbau und Antwortverarbeitung sowie die gelesene Antwortgröße in Byte. Bei abgebrochenen Antworten steht „über 8 MiB“ oder „Größe unbekannt“. Bei Fehlern erscheinen zusätzlich Fehlertyp, ggf. HTTP-Status, Dienstpause und nächste Aktion. Lokale Cache-Treffer lösen keine Messung aus. [Steuerung und Wiederholungen](BEDIENUNG.md#poi-abfragen-steuern).

Zum Stoppen der Automatik den Haken bei Zwischenorten bzw. **POIs automatisch abfragen** entfernen und speichern. Um auch manuelle Online-Suchen über Overpass abzuschalten, **Overpass verwenden** abwählen. Die lokale Auswertung bleibt in den lokalen Betriebsarten verfügbar. Bereits laufende Anfragen können noch abschließen. Gespeicherte Gebietsdaten bleiben im Archiv; sie werden nicht regelmäßig neu abgerufen.

## Warnungen bei der Ortszuordnung

Unter **Protokoll → Ortszuordnung** unterscheiden die Meldungen Start/Ziel und Zwischenort. DNS-Fehler betreffen die Namensauflösung im Container, TLS-Fehler die verschlüsselte Verbindung. Bei ungültigem JSON oder fehlendem Adressfeld die Reverse-Adresse und das Antwortformat des Dienstes prüfen. HTTP 429 weist auf eine Begrenzung hin. Ein ausdrücklicher Nichttreffer („Unable to geocode“) oder eine Adresse ohne verwertbare Ortsangaben zählt unter **Dienste & Regionen → Online-Ortsdienst** als **ohne Treffer**. Er blockiert keine weiteren Positionen.

Bei aufeinanderfolgenden technischen Fehlern der automatischen Zuordnung wartet der Dienst über Positionen hinweg 1, 2, 4, 8 und dann jeweils 16 Minuten. Längere Mindestpausen oder vom Dienst verlangte Wartezeiten haben Vorrang. Eine verwertbare Antwort oder ein Nichttreffer setzt die Folge zurück.
