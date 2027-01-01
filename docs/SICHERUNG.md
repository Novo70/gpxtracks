# Sicherung und Wiederherstellung

**Sicherheitshinweis:** Auch Funktionen für Download und Wiederherstellung sind ohne Authentifizierung erreichbar. Die Anwendung und ihre Sicherungsdateien nur berechtigten Personen in abgesicherten Netzwerken zugänglich machen. [Sichere Bereitstellung](INSTALLATION.md#sichere-bereitstellung).

## Sicherung in der Anwendung

Die SQLite-Sicherung enthält die lokalen Tracktreffer, aber keine installierten [Regionsdatenbanken](OSM.md). Diese bei Bedarf neu laden. Der separate Cache `gains.sqlite` für berechnete Höhengewinne ist ebenfalls nicht enthalten und wird bei Bedarf neu aufgebaut. Bei vollständigen Volume-Sicherungen kann der Ordner `osm/` ausgelassen werden. Nach Wiederherstellung mit Online-Ergänzung ohne Regionen können für alle Tracks Online-Abfragen anfallen.

Die SQLite-Sicherung enthält die Kartenliste einschließlich eines eingetragenen öffentlichen MapTiler-Schlüssels. Die persönliche Kartenauswahl und die Bestätigung des 3D-Hinweises bleiben im jeweiligen Browser.

Der Geocode.maps.co-Schlüssel liegt separat im Datenvolume unter `/data/maps-co.key` (nur für den Dateieigentümer lesbar und schreibbar). Die heruntergeladene SQLite-Sicherung enthält ihn nicht. Nach einer Wiederherstellung in einem frischen Volume den Schlüssel erneut unter **Einstellungen** eingeben. Ein vollständiges Backup des Docker-Volumes enthält dagegen auch die Schlüsseldatei.

Über **Sicherung → Sicherung herunterladen** eine konsistente Kopie der SQLite-Datenbank herunterladen. Sie enthält sämtliche zuletzt gespeicherten Tracks, GPX-Originale, Bearbeitungsverläufe, Prüfmarkierungen, eigene Angaben, persönliche Wegpunkte mit Kategorien und Trackzuordnungen, Einstellungen, Kartenvorschauen, Löschvormerkungen für zuvor gelöschte Tracks und die zwischengespeicherten Ortsabfragen. Die Anwendung kann dabei weiterlaufen. Die Datei außerhalb des Docker-Volumes aufbewahren.

## Archiv wiederherstellen

**Die Wiederherstellung ersetzt das gesamte Archiv einschließlich Einstellungen, persönlicher Wegpunkte und Bearbeitungsverlauf.** Es gibt keine Zusammenführung. Auch die Löschvormerkungen werden durch den Stand der Sicherung ersetzt; bei älteren Sicherungen ohne Löschvormerkungen ist diese Liste anschließend leer. Nur vertrauenswürdige eigene SQLite-Sicherungen verwenden. Ein GPX-ZIP ist keine Datenbanksicherung.

1. Andere Fenster mit gpxTracks schließen. Laufende Importe abwarten. Bei Bedarf das aktuelle Archiv zusätzlich herunterladen.
2. Unter **Sicherung → Sicherung prüfen und wiederherstellen** eine Sicherung im ausgewählten Sicherungsverzeichnis prüfen oder über **Andere Sicherungsdatei auswählen und prüfen** eine SQLite-Sicherung aus einem vom Gerät erreichbaren Speicherort wählen. Die Prüfung kontrolliert die SQLite-Integrität und die Prüfsummen der Originaldateien. Trackzahl, eigene Angaben und bis zu fünf Beispieltracks mit dem erwarteten Stand vergleichen. Die Beispiele dienen der Orientierung und entsprechen den ersten Einträgen in der Reihenfolge der Datenbankprüfung. Die Prüfung umfasst das gesamte Archiv. Wer nur prüfen möchte, kann hier aufhören.
3. **Archiv aus dieser Sicherung wiederherstellen …** aufklappen. Die aktuelle und die neue Trackzahl prüfen. Auch ein leeres Archiv kann ein gefülltes ersetzen. Zur Bestätigung `ERSETZEN` eingeben und **Archiv jetzt ersetzen** wählen. Nur die zuletzt geprüfte temporäre Kopie ist für 15 Minuten gültig. Eine weitere Prüfung oder ein Neustart macht die Vorschau ungültig.
4. Während der Übernahme pausieren die Hintergrunddienste. gpxTracks sichert den bisherigen Stand unter `/data/before-restore.sqlite` und ersetzt die Tabellen in einer gemeinsamen SQLite-Transaktion. Bei einem Fehler in der Transaktion bleibt das aktive Archiv erhalten. Die Seite lädt nach Erfolg neu. Bei einem Verbindungsabbruch zuerst den Stand und das Protokoll prüfen.
5. Trackzahl, Bearbeitungen, eigene Angaben und persönliche Wegpunkte sowie Online-Dienste und das Sicherungsziel kontrollieren. Online-Abfragen und Regionsaktualisierungen können mit den eingelesenen Einstellungen wieder anlaufen. Zeitplan und automatischer GPX-Export sind nach der Übernahme ausgeschaltet. Offene Exportaufträge werden verworfen. Gewünschte Automatiken wieder aktivieren.

**Zurück zum vorherigen Stand** – Unter **Sicherung** die Schaltfläche **Stand vor der letzten Wiederherstellung herunterladen** verwenden. Die heruntergeladene Datei wie oben prüfen und einspielen. Es gibt genau eine solche Rücksicherungskopie. Die nächste Wiederherstellung ersetzt sie. Dateien im Sicherungsordner werden beim Einspielen nicht ersetzt.

**Ältere Sicherungen** – Die Prüfung aktualisiert bei Bedarf das Schema einer temporären Kopie. Die ausgewählte Datei bleibt unverändert. Bei einer Sicherung vor Schema 4 werden die zusätzlichen Trackprüfungen nach der Wiederherstellung im Hintergrund nachgeholt. Bereits gespeicherte Höhenprüfmarkierungen bleiben erhalten. Neuere unbekannte Schemaversionen und ungültige Kartenkonfigurationen werden abgewiesen. Bei abweichenden Tabellen ist gegebenenfalls nur eine Prüfung möglich. Ältere Stände dann zuerst in einer getrennten Installation aktualisieren.

- Fehlen die Wegpunkttabellen in einer unterstützten älteren Sicherung, ist die Wegpunktliste nach der Übernahme leer und enthält nur die Standardkategorien. Auch bisherige Besuchsnotizen entfallen.
- Die bisherige Hintergrundkarte wird bei Bedarf übernommen. Fehlende GPX-Zusatztexte und räumliche Suchgrenzen werden im Hintergrund berechnet. Fehlgeschlagene Auswertungen werden einmal erneut versucht. Die Umkreissuche bleibt verfügbar. Nach Abschluss die Seite neu laden.

Läuft beim Bestätigen eine manuelle GPX-Nachberechnung, bleibt das Archiv unverändert. Warte das Ende der Nachberechnung ab, prüfe die Sicherung erneut und bestätige anschließend die Wiederherstellung.

Ältere Sicherungen können noch deaktivierte Kartenwerte einschließlich privater Adressen und Schlüssel enthalten. Das Bereinigen der Kartendarstellung aktualisiert keine bereits erstellte Sicherung. Nach einer Rücksicherung erscheint der Hinweis bei Bedarf wieder.

Für die Vorschau braucht der Container temporären Speicher für die Sicherung und gegebenenfalls das SQLite-Transaktionsprotokoll der Migration. Im Datenvolume zusätzlich Platz für die Kopie des bisherigen Archivs und das SQLite-Transaktionsprotokoll freihalten. Die Grenze für die Prüfung beträgt standardmäßig 2048 MiB je Datei. Auch die Rücksicherungskopie muss zum erneuten Einlesen unter diese Grenze passen. Bei Bedarf in `.env` beispielsweise `GPX_RESTORE_MAX_MIB=4096` setzen und `docker compose up -d` ausführen. Upload-Limit und Zeitüberschreitung eines Reverse Proxys beachten.

## Optionales Ziel auf dem NAS

Ohne weitere Einrichtung liegt `/backup` im Docker-Volume `backups`. Dieses übersteht eine Neuerstellung des Containers, schützt aber nicht vor dem Ausfall des NAS. Eine Kopie auf einem anderen Gerät aufbewahren. Beim Wechsel des Ziels bleiben die bisherigen Dateien am alten Speicherort. Sie werden nicht automatisch kopiert. Für Test und Produktion getrennte Ordner verwenden.

1. Einen eigenen Ordner anlegen, beispielsweise `/volume1/Datensicherung/gpxTracks`. Dem Containerbenutzer mit UID und GID 10001 Lesen, Schreiben und Verzeichniszugriff erlauben. Das Dateisystem muss Hardlinks unterstützen. Wegen der Orts- und Zeitdaten nur berechtigten Personen Zugriff geben.
2. In `.env` neben der mitgelieferten `compose.yaml` den absoluten Pfad angeben.

   ```dotenv
   GPX_BACKUP_DIR=/volume1/Datensicherung/gpxTracks
   ```

3. Mit `docker compose config` den Pfad kontrollieren und mit `docker compose up -d` übernehmen. Keine zweite Compose-Datei verwenden.
4. Unter **Einstellungen → Sicherung & Export** als Sicherungsverzeichnis `/backup` oder einen Unterordner wie `/backup/Test` wählen. **Verzeichnis prüfen** legt die Unterordner für Datenbank und GPX-Dateien an und entfernt die Testdateien wieder. Die Einstellungen speichern.
5. Unter **Sicherung** das angezeigte Ziel prüfen, **Jetzt auf NAS sichern** und anschließend **Ausgewählte Sicherung prüfen** wählen. Auch bereits vorhandene reguläre Dateien mit der Endung `.sqlite` können geprüft werden.

### Zeitplan und Aufbewahrung

Die Automatik ist anfangs ausgeschaltet. Wählbar sind täglich, montags oder am ersten Tag eines Monats. Die Uhrzeit gilt für Europe/Berlin. Läuft der Container erst später am fälligen Tag, holt er den Termin an diesem Tag nach. Vergangene Tage werden übersprungen. Eine erfolgreiche automatische Sicherung pro Tag und Zielordner genügt. Die Dateien tragen Zeitstempel und eine zusätzliche Kennung.

Nach erfolgreicher automatischer Sicherung bleiben standardmäßig 14 automatische Kopien im jeweiligen Zielordner erhalten. Die Bereinigung betrifft nur registrierte automatische Kopien, deren Dateigröße, Änderungszeit und SHA-256 noch übereinstimmen. Manuelle Sicherungen bleiben erhalten. Für einen Ausfall des NAS eine weitere Kopie außerhalb dieses Geräts vorsehen.

### GPX-Sammelexport

Unter **Sicherung → GPX-Export** die Auswahl treffen und in den Sicherungsordner exportieren oder eine ZIP-Datei herunterladen.

- **Nur bearbeitete Tracks** enthält die aktiven Fassungen aus dem Punkteditor. Reine Änderungen an eigenen Angaben und Ortsbezeichnungen zählen nicht als GPX-Bearbeitung.
- **Alle Tracks in der aktuellen Fassung** verwendet die Bearbeitung, soweit vorhanden, sonst das Original.
- **Alle Originaldateien** liefert die unveränderten Originale. Bei einem geteilten Track ist das für Teil 1 die vollständige Aufzeichnung und für Teil 2 die beim Teilen erzeugte GPX-Datei.

Nach dem [Teilen](BEDIENUNG.md#track-teilen) enthält **Nur bearbeitete Tracks** den ersten Teil. Der zweite zählt erst nach einer eigenen Bearbeitung dazu. Für beide Teilstrecken ohne Überlappung direkt nach dem Teilen **Alle Tracks in der aktuellen Fassung** wählen. Prüfmarkierungen und Bearbeitungsverläufe lassen sich nur aus der SQLite-Sicherung wiederherstellen.

Bearbeitete Dateien erhalten standardmäßig den Zusatz `_bearbeitet`. Der eingestellte Zusatz gilt auch beim Einzeldownload aus den Trackdetails. Die optionale Gruppierung nach Jahr nutzt das Jahr der gespeicherten Startzeit oder `Ohne Datum`. Bei Namenskonflikten ergänzt gpxTracks eine Kennung. Frühere Dateien bleiben bei einem Wechsel von Verzeichnis, Dateizusatz oder Gruppierung erhalten. Der ZIP-Download benötigt temporären Platz im Container und verändert den NAS-Exportstand nicht.

Beim manuellen Export überspringt die Anwendung bereits exportierte Dateien, sofern die Aktualisierung in den Einstellungen ausgeschaltet ist. **Nach jeder Trackbearbeitung** aktiviert separat die automatische Aktualisierung eigener GPX-Exporte. Vor dem Ersetzen prüft die Anwendung den gespeicherten Dateistand einschließlich Prüfsumme. Extern veränderte Dateien bleiben stehen. Das Zurücksetzen auf das Original löscht keine GPX-Datei auf dem NAS.

Die ZIP-Dateinamen unterscheiden Umfang und Fassung. `gpxTracks_Alle_Originale.zip` enthält alle Originale. `gpxTracks_Alle_Aktuell.zip` enthält für jeden Track die bearbeitete Fassung, sofern vorhanden, sonst das Original. `gpxTracks_Nur_Bearbeitete.zip` enthält ausschließlich die im Trackeditor geänderten Tracks. Bei einer Mehrfachauswahl steht im Dateinamen „Auswahl“ anstelle von „Alle“.

Automatische Exporte werden nach dem Speichern im Hintergrund verarbeitet. Bei einem Fehler bleibt die Bearbeitung in der Datenbank erhalten und die Anwendung versucht es nach fünf Minuten erneut. Das Ausschalten der Automatik verwirft offene Aufträge. Erfolge und Fehler erscheinen im **Protokoll** unter **Sicherung**. NAS-Exporte und reguläre GPX-Downloads enthalten keine zusätzlich erfassten persönlichen Wegpunkte. Für alle Tracks unter **Alle Tracks in der aktuellen Fassung** den Download **ZIP mit persönlichen Wegpunkten** wählen. Einzelne Tracks und eine Mehrfachauswahl lassen sich ebenfalls mit Wegpunkten herunterladen. Diese Dateien enthalten persönliche Beschreibungen. Besuchsnotizen werden nur auf Wunsch als GPX-Kommentar ergänzt. Im Einzeltrack den standardmäßig ausgeschalteten Schalter **Besuchsnotizen einschließen** aktivieren, bei ZIP-Dateien die entsprechende Exportvariante mit Besuchsnotizen wählen. Die SQLite-Sicherung enthält zusätzlich den optionalen Besuchszeitpunkt. Vor dem Teilen prüfen. Eigene Trackangaben und Bearbeitungsverlauf fehlen in allen GPX-Exporten. Für eine Wiederherstellung daher zusätzlich die SQLite-Sicherung aufbewahren.

## Testwiederherstellung in einem eigenen Compose-Projekt

Für eine Probe auf demselben NAS ein neues Projekt mit eigenen Volumes und freiem Port verwenden. Im Verzeichnis der unveränderten `compose.yaml` ausführen. Die leere Variable `GPX_BACKUP_DIR` verhindert die Übernahme des produktiven NAS-Pfads aus `.env`.

```bash
probe="gpx-restore-$(date +%Y%m%d-%H%M%S)"
sudo env GPX_BACKUP_DIR= GPX_PORT=8095 docker compose -p "$probe" up -d --build
```

Unter `http://<NAS-IP>:8095/gpx/` über **Andere Sicherungsdatei auswählen und prüfen** die SQLite-Sicherung wie oben einspielen. Bei abweichender Netzwerkbindung die Adresse anpassen. Die Online-Einstellungen der Sicherung können Abfragen auslösen. Trackzahl, eigene Angaben, persönliche Wegpunkte und ihre Kategorien, den Bearbeitungsverlauf und beide GPX-Downloads eines bearbeiteten Tracks kontrollieren. In derselben Shell mit `sudo env GPX_BACKUP_DIR= GPX_PORT=8095 docker compose -p "$probe" down` beenden. Die Testvolumes bleiben erhalten.
