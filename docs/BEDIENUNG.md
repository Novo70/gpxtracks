# Bedienung

**Sicherheitshinweis:** gpxTracks besitzt keine integrierte Authentifizierung und keine Benutzer- oder Rollenverwaltung. Alle Personen und Geräte mit Netzwerkzugriff können über die Oberfläche und API sämtliche Tracks und persönliche Orts- und Zeitdaten lesen, herunterladen und verändern, Einstellungen ändern sowie das gesamte Archiv ersetzen. Die Anwendung ausschließlich in abgesicherten, vertrauenswürdigen Netzwerken oder über ein VPN für berechtigte Nutzer betreiben. Nicht direkt im Internet freigeben.

Unter **Einstellungen → Über gpxTracks** findest du Version, Lizenz, Bedienungsanleitung und Versionshistorie. Die Kopfzeile zeigt das **gpxTracks**-Logo und auf Unterseiten zusätzlich den Seitennamen. In der Hauptansicht öffnest du dort die Verwaltungsseiten. Auf schmalen Bildschirmen findest du sie im **Menü**. Mit **← Zurück** oder der Zurück-Taste des Browsers kehrst du zur vorherigen Ansicht zurück. Du kannst auch direkt zwischen Seiten wechseln, etwa von `#einstellungen` zu `#dienste`.

## GPX-Dateien unter Android teilen

Nach der [Installation](INSTALLATION.md#android-app-installieren) im Recorder oder Dateimanager **Teilen → gpxTracks** wählen. Dabei werden die Dateien bereits an den Server übertragen. Prüfe die Namen und wähle **Jetzt importieren** oder **Verwerfen**. Erst die Bestätigung übernimmt die Dateien ins Archiv. Verlassen der Importansicht verwirft die Auswahl. Bei Verbindungsabbruch erneut teilen.

Pro Freigabe sind bis zu zehn GPX-Dateien mit zusammen höchstens 32 MiB möglich. Falls die Quell-App einen anderen Dateityp meldet und gpxTracks im Teilen-Menü fehlt, die GPX-Datei speichern und über **Importieren** auswählen.

## Tracks importieren

Unter **Importieren** eine oder mehrere Dateien auf die Ablagefläche ziehen oder über **GPX-Dateien auswählen** öffnen. Der Import startet sofort. Je nach Einstellungen ergänzt gpxTracks anschließend Orte und Sehenswürdigkeiten im Hintergrund. Die Anwendung zeigt den Fortschritt; den Tab bis zum Abschluss offen lassen. Nach einem Abbruch kann dieselbe Auswahl erneut importiert werden. Dieselben Dateiinhalte werden auch nach Umbenennung als Duplikat erkannt. Gleichnamige Dateien mit anderem Inhalt bleiben erhalten. Ein Fehler bei einer Datei verhindert den Import der übrigen nicht.

Nach dem Import zeigt die Liste für jede Datei das Ergebnis. Mit **Track öffnen** gelangst du auch bei einem Duplikat zum vorhandenen Track. Bei mehreren neuen Tracks zeigt **Importierte Tracks anzeigen** diese gemeinsam auf der Karte und in der Liste. Beide Aktionen lösen die bisherige Suche ab. Mit **×** am Filter **Letzter Import** erweiterst du die Auswahl wieder auf den Bestand.

Pro Datei (bis 32 MiB) entsteht ein Eintrag. Tracksegmente bleiben getrennt; Lücken zwischen ihnen zählen nicht zur Streckenlänge. Reine Wegpunkt- oder Routendateien ohne Trackpunkte werden abgewiesen.

## Tracks suchen und anzeigen

**Tracks suchen** filtert Liste und Übersicht nach einer kurzen Tippause. Das Suchfeld durchsucht die im Archiv vorhandenen Namen, Dateinamen, Beschreibungen, Orte, Sehenswürdigkeiten und eigene Angaben einschließlich Notizen sowie Besuchsnotizen der diesem Track zugeordneten Wegpunkte. So findest du mit „Marburg“ Tracks, in deren Daten der Name vorkommt. **Strg+K** (Mac: **⌘K**) setzt den Fokus ins Suchfeld. **Esc** im Suchfeld oder **×** rechts im Feld löscht nur den Suchtext.

**Umkreissuche** und **Weitere Filter** lassen sich einzeln aufklappen. Der Browser merkt sich beide Klappzustände. Gültige Änderungen wirken automatisch. Unter der Suche entfernt **×** an einem aktiven Filter nur dieses Kriterium. **Zurücksetzen** löscht die gesamte Suche. Bei einer leeren Trefferliste ist dafür auch **Suche zurücksetzen** verfügbar.

Die Liste lässt sich nach Datum, Name, Länge, Dauer, Höhengewinn oder bei einer Umkreissuche nach Abstand sortieren. Die Dauer enthält Pausen. Fehlende Höhengewinne berechnet der Server im Hintergrund und speichert sie für weitere Starts. Neue oder geänderte Tracks und geänderte Höhenparameter können eine Neuberechnung auslösen. Bis dahin steht dort „…“, bei fehlenden Werten „–“. Bei aktiven Höhenmetern als Filter erscheinen passende Tracks nach und nach.

Fahre in der Übersicht mit der Maus über einen Eintrag oder eine Linie. Derselbe Track wird in der jeweils anderen Ansicht hervorgehoben. Die Strecke erscheint kräftig blau und breiter, die übrigen Tracks treten in den Hintergrund. Erst ein Klick öffnet den Track.

- **Umkreissuche** aufklappen, um Tracks in der Nähe eines Punktes zu finden. Unter **Mittelpunkt** einen Ortsnamen eingeben und einen Treffer anklicken oder mit den Pfeiltasten und Enter auswählen. Bei Bedarf den Radius ändern. Der Mittelpunkt ist der gespeicherte Ortspunkt, bei Ortsflächen gegebenenfalls ein Punkt innerhalb der Fläche.
- Alternativ **Punkt auf Karte wählen** und in die Karte klicken oder unter **Koordinaten eingeben** Breite und Länge eingeben, z. B. `51.3, 9.5`. Beides funktioniert unabhängig von Ortsdiensten.
- Ein aktiver Umkreis bleibt mit Mittelpunkt und Radius in der Überschrift sichtbar. **×** entfernt nur den Umkreis. Beispiel für eine Kombination mit **Weitere Filter** ist die Eingabe „Burg“ unter **Tracks suchen** im Umkreis von 20 km um Marburg mit mindestens 5 km Tracklänge.

Bei **Nur lokal** und **Lokal mit Online-Ergänzung** erscheinen ab zwei Zeichen bis zu zwölf Vorschläge aus installierten Regionen. Gleichnamige Orte lassen sich anhand der Gebietsangaben und bei Bedarf der Koordinaten unterscheiden. Die lokale Suche kennt Ortsnamen, keine Straßenadressen. Der Mischbetrieb bietet bei eingerichtetem [Ortsdienst](INSTALLATION.md#ortssuche-aktivieren) zusätzlich **Weitere Orte online suchen**. Bei **Online-Dienste** startet **Ort online suchen** oder Enter im Ortsfeld die Abfrage. Beim Tippen gehen keine Anfragen an externe Anbieter.

Standardmäßig sind die Treffer nach dem kürzesten Abstand vom Suchmittelpunkt zur Strecke sortiert. **Abstand** ist die Luftlinie zum nächsten Punkt auf dem Track, nicht die Streckenlänge oder Anfahrtsdistanz. Lücken zwischen Segmenten zählen nicht. Ohne Umkreis gilt wieder die zeitliche Sortierung.

Die Umkreissuche berücksichtigt den Streckenverlauf, nicht nur Start und Ziel. Ein vorhandener Textfilter schränkt die Umkreissuche zusätzlich ein. **Zurücksetzen** setzt die Suche zurück.

### Übersicht und Einzeltrack

Die Übersicht zeigt die Treffer der Liste, anfangs den gesamten Bestand. Die Legende zeigt die unter **Einstellungen → Aktivitäten** festgelegten Farben. Beim ersten Aufruf können die vereinfachten Vorschauen etwas Zeit benötigen. Beim Überfahren einer Strecke erscheinen Name, Startdatum und Länge. Eine Linie oder einen Listeneintrag auswählen, um den vollständigen Track mit Details zu öffnen. Der Pfeil **Zur Übersicht** links vom Tracknamen behält die Suche bei. Auf dem Smartphone zwischen **Liste** und **Karte** wechseln.

In der Einzeltrackansicht und im Track-Editor markieren **Start** (grün) und **Ziel** (rot) die Endpunkte. Blaue Pfeile zeigen die Laufrichtung. Bei einer Rundtour bleiben beide Beschriftungen sichtbar, auch wenn Start und Ziel zusammenfallen. In der Übersicht bleiben die Linien ohne Pfeile und Beschriftungen.

### Kartenwerkzeuge

Am rechten Kartenrand findest du die Werkzeuge. **Ganzer Track** passt den Kartenausschnitt wieder an den gesamten Track an. **Vollbild** nutzt das gesamte Browserfenster. Mit **Esc** oder der Schaltfläche oben rechts kehrst du zurück. Am großen Bildschirm lässt sich die **Trackliste** ausblenden. Auf dem Smartphone dienen dazu **Liste** und **Karte**.

**Laufrichtung** schaltet die Pfeile um. Start und Ziel bleiben sichtbar. **Sehenswürdigkeiten** blendet vorhandene Treffer aus oder ein. Wählst du einen Treffer in den Details, erscheinen die Markierungen wieder. Über das Ebenensymbol **Hintergrundkarte** wechselst du in der Übersicht, am einzelnen Track und im Trackeditor die Karte. **Keine Hintergrundkarte** blendet die Kacheln aus. Der Kartenausschnitt und die eingeblendeten Tracks und Wegpunkte bleiben erhalten. Die Auswahl wird für diesen Browser gespeichert und geht dem voreingestellten Standard vor. Ist der Dienst nicht mehr aktiv, erscheint die erste aktive Karte.

### Weitere Filter

Unter **Weitere Filter** lassen sich Zeitraum, Kilometer- und Höhengewinngrenzen mit Aktivität, Mindestbewertung, Schwierigkeit, Tourenform und Wetter kombinieren. Die Grenzen zählen mit. Maßgeblich sind Startdatum und ungerundete Länge des aktuellen Tracks. Ohne Startzeit erscheint ein Track nur bei leerem Zeitraum. Bei mehreren Wetterlagen genügt eine Übereinstimmung.

Stichwörter mit Enter, **+**, Komma oder Semikolon trennen. Die Suche verlangt standardmäßig alle eingegebenen Stichwörter. Für alternative Treffer **Mindestens ein Stichwort (ODER)** aktivieren. Der Filter **Eigene Angaben** findet Tracks mit Notizen, ohne Aktivität, ohne Bewertung, ohne eigenen Tracknamen oder ganz ohne eigene Angaben. Ein automatisch angezeigter GPX-Name zählt dabei nicht als eigener Name.

Unter **Eigene Angaben → Bearbeitete Tracks** findest du alle Tracks mit einer gespeicherten Bearbeitung im Trackeditor, darunter auch früher geschlossene Lücken. **Unbearbeitete Tracks** zeigt die übrigen Tracks. Änderungen an Notizen oder Bewertungen zählen dabei nicht. Nach dem Zurücksetzen auf das Original gilt der Track wieder als unbearbeitet.

Im lokalen und hybriden Betrieb findest du unter **Eigene Angaben → Tracks außerhalb installierter OSM-Regionen** auch teilweise abgedeckte Tracks. Ein einziger Prüfpunkt außerhalb aller installierten Regionen genügt. Die lokale Auswertung prüft Start und Ende jedes Segments und dazwischen alle 100 m. Kürzere Grenzübertritte können daher unentdeckt bleiben. Ohne installierte Region erscheinen alle erfolgreich ausgewerteten Tracks. Ausstehende und fehlgeschlagene Auswertungen zählen nicht als Treffer. Beim Aktivieren des Filters und während er sichtbar ist, aktualisiert gpxTracks die Regionsabdeckung automatisch. Nach Änderungen an Regionen kann die lokale Auswertung noch laufen. Den Fortschritt zeigt **Dienste & Regionen**.

### Trackauffälligkeiten prüfen

Unter **Weitere Filter → Trackauffälligkeiten** findest du alle Hinweise gemeinsam oder eine einzelne Art. **Alle Höhenauffälligkeiten** fasst die bisherigen Filter für korrigierte Einzelmessungen, auffällige Messreihen und fehlende Höhenangaben zusammen. **Nur ungeprüfte Auffälligkeiten** berücksichtigt die gewählte Art. Ohne weitere Auswahl genügt ein beliebiger offener Hinweis. Die farbigen Hinweise in der Trackliste erscheinen nur bei aktiver Prüfungssuche.

In den Trackdetails zeigt **Trackprüfung** beim Geschwindigkeitswechsel den ersten passenden Abschnitt, bei den übrigen Hinweisen jeweils den stärksten Treffer. Bei einem örtlich zuordenbaren Hinweis öffnet die Schaltfläche den markierten Punkt im Editor. Bei großen Punktabständen ist das der Punkt vor der Lücke, sodass du direkt **Lücke schließen** wählen kannst. Bei Zeitlücken wird der Punkt nach der Lücke markiert, bei einem Tempowechsel der Beginn des schnellen Abschnitts. Eine Pause, eine echte Spitzkehre oder eine lange Tour kann beabsichtigt sein. Die Prüfungen ändern keine Punkte.

| Hinweis | Kriterium |
|---|---|
| GPS-Ausreißer | Beide Nachbarpunkte sind mindestens 100 m vom Einzelpunkt entfernt. Ihr gegenseitiger Abstand beträgt weniger als 25 % der kürzeren Teilstrecke. |
| Großer Punktabstand | Mindestens 500 m zwischen zwei aufeinanderfolgenden Punkten. Die beiden Strecken eines GPS-Ausreißers zählen weder als Abstand noch für das Tempo. |
| Zeitlücke | Mindestens 600 s (10 Minuten) zwischen zwei Punkten. |
| Lange Aufzeichnung | Mehr als 12 Stunden vom ersten bis zum letzten Punkt einschließlich Pausen. Im Dauerfilter stehen 6, 8, 12, 16 und 24 Stunden zur Wahl. |
| Hohe Geschwindigkeit | Eine Teilstrecke von mindestens 10 m überschreitet die für den Track geltende Höchstgeschwindigkeit. |
| Geschwindigkeitswechsel | Mindestens 3 aufeinanderfolgende Teilstrecken über mindestens 60 s liegen durchgehend über der Höchstgeschwindigkeit. Das Tempo beträgt dabei mindestens das 2-Fache des mittleren Tempos der 3 vorherigen Teilstrecken. Maßgeblich ist der erste Abschnitt, der beide Bedingungen erfüllt. Angezeigt wird sein niedrigstes Tempo. Ein späterer schnellerer Abschnitt verschiebt den Trennpunkt nicht. |

Die Grenze für beide Hinweise legst du unter **Einstellungen → Aktivitäten** fest. Erhöhst du die Grenze, kann ein späterer Wechsel zum ersten passenden Treffer werden. Der Prüfstatus gilt weiterhin für die gesamte Hinweisart im Track. Ohne zugeordnete Aktivität gilt die niedrigste eingetragene Grenze. Außer bei der Gesamtdauer bleiben Segmentgrenzen getrennt. Zeitprüfungen benötigen gültige Zeitstempel mit Zeitzone. Bei rückwärts laufender oder gleicher Zeit und bei Zeitlücken entfällt die Geschwindigkeitsberechnung für das betroffene Punktpaar.

**Als geprüft markieren** gilt geräteübergreifend für die jeweilige Art im Track. Die Höhenhinweise prüfst du weiterhin gemeinsam unter **Details zur Höhenberechnung**. Ein Track bleibt bei der Suche nach ungeprüften Auffälligkeiten sichtbar, solange ein passender Hinweis offen ist. Zum Rückgängigmachen den Filter für ungeprüfte Auffälligkeiten entfernen und **Prüfstatus zurücksetzen** wählen.

Beim ersten Start nach dem Update auf 1.6.0 prüft gpxTracks den Bestand lokal im Hintergrund. Vorhandene Höhenhinweise und ihr Prüfstatus bleiben währenddessen und bei Fehlern der Zusatzprüfung sichtbar. Neue Dateien werden nach dem Import automatisch berücksichtigt. Während die Fortschrittsanzeige läuft, können weitere Treffer hinzukommen. Fehlgeschlagene Prüfungen stehen im Protokoll und werden beim nächsten Start erneut versucht.

## Einen Track in 3D ansehen

Einen Track öffnen und in der Kartenleiste **3D → 3D laden** wählen. Der Hinweis im Kartenbereich nennt vor dem Abruf die beteiligten Dienste und weist bei aktivem MapTiler-Satellitendienst auf den möglichen Verbrauch des MapTiler-Kontingents durch Höhendaten hin. Die Ansicht benötigt WebGL 2 und eine Internetverbindung. Bei abgeschalteten Karten zuerst unter **Kartendarstellung** das automatische Laden und mindestens eine Karte aktivieren.

- Mit **Diesen Hinweis zukünftig nicht mehr anzeigen** und **3D laden** wird die Bestätigung im jeweiligen Browser gespeichert. Beim Wechsel der verfügbaren 3D-Kartendienste erscheint der Hinweis erneut. Unter **Einstellungen → Kartendarstellung** lässt er sich über **3D-Hinweis wieder anzeigen** jederzeit zurücksetzen.
- Zum Drehen und Neigen mit gedrückter rechter Maustaste ziehen oder zwei Finger verwenden. Mit **−** und **+** neben **Neigung** lässt sich der Blickwinkel schrittweise ändern. **Ganzer Track** setzt den Ausschnitt zurück.
- Die 3D-Ansicht übernimmt zunächst die ausgewählte 2D-Hintergrundkarte. In der Werkzeugleiste stehen die aktivierten Standard-, Topografie-, Satelliten- und eigenen Karten sowie **Keine Hintergrundkarte** zur Verfügung. Beim Ausschalten der Hintergrundkarte werden weiterhin Höhendaten abgerufen. Änderungen der Kartenauswahl in 3D lassen die 2D-Auswahl unverändert. Eigene Anbieter müssen Kachelabrufe für WebGL (CORS) zulassen.
- Die Linie folgt dem Gelände, auch bei Brücken und Tunneln. Sie zeigt keine gemessenen GPS-Höhen. Start und Ziel sind beschriftet. Eingeblendete zugeordnete Wegpunkte erscheinen violett, Sehenswürdigkeiten orange. Einen Punkt antippen, um den Namen anzuzeigen.
- Bei ausbleibenden Karten- oder Höhendaten erscheint ein Hinweis. Bei Problemen mit Höhendaten steht dort **Gelände aus** zur Verfügung. Die Karte bleibt dreh- und neigbar. **Gelände ein** aktiviert das Höhenmodell erneut.
- **2D** wechselt im gleichen Kartenbereich zurück. Die Aufteilung von Trackliste, Karte, Höhenprofil und Details bleibt beim Umschalten erhalten. **Vollbild** funktioniert in beiden Ansichten. **Esc** beendet das Vollbild und lässt die gewählte Kartenansicht bestehen.
- **Laufrichtung** blendet die blauen Richtungspfeile auch in 3D ein oder aus. Die Pfeile folgen dem Track beim Drehen, Neigen und Zoomen. Die Einstellung bleibt beim Wechsel zwischen 2D und 3D erhalten.
- Die Positionsmarkierung verbindet Karte und Höhenprofil auch in 3D. Ein Klick auf die Strecke fixiert die Markierung. **Ganzer Track** hebt sie auf.
- Beim gezielten Anzeigen eines Wegpunkts oder einer auffälligen Höhenstelle aus den Details wechselt die Karte in die 2D-Ansicht. Zum Bearbeiten den normalen Trackeditor verwenden. Bei einer leeren Karte oder langsamer Darstellung kann die 2D-Ansicht unabhängig weiterverwendet werden.

## Einen Track in Google Earth ansehen

Unter **Trackdetails → GPX-Dateien und Export → KML für Google Earth** die Datei herunterladen und in Google Earth öffnen oder importieren. gpxTracks stellt dabei keine Verbindung zu Google her. Die Datei enthält den Tracknamen und den aktuellen, gegebenenfalls bearbeiteten Verlauf. Google Earth legt die Linie auf das Gelände. Die gemessenen Höhen und Zeiten der Trackpunkte werden nicht exportiert. Aufzeichnungslücken bleiben getrennt. Das Original bleibt erhalten.

**KML mit persönlichen Wegpunkten** ergänzt Namen und Positionen aller zugeordneten Wegpunkte, auch der ausgeblendeten. Beschreibungen, Besuchsnotizen und Zeitstempel bleiben außen vor. Die KML-Datei enthält genaue Standortdaten. Beim Import in einen externen Dienst können diese an den Anbieter gelangen.

## Einstellungen

**Einstellungen** öffnet eine eigene Seite. Beim ersten Aufruf sind alle Bereiche geschlossen. Die Kurzinfos neben den Überschriften zeigen unter anderem die Datenquelle und den Suchradius. Einzelne Bereiche lassen sich unabhängig voneinander öffnen. **Alle aufklappen** und **Alle zuklappen** ändern alle Bereiche gleichzeitig. Der Browser merkt sich die Auswahl für die Sitzung im aktuellen Tab.

- **Datenquellen** legt die Betriebsart und das Aktualisierungsintervall fest.
- **Aktivitäten** verwaltet Aktivitätsnamen, Symbole, Kartenfarben, Höchstgeschwindigkeiten, Reihenfolge, Aktivierung und Standard für neue Importe.
- **Persönliche Wegpunkte** legt den Suchradius entlang der Strecke (10 bis 1.000 m, Standard 100 m) und den Abstand für den Dublettenhinweis (0 bis 100 m, Standard 20 m, 0 schaltet den Hinweis aus) fest.
- **Wegpunktkategorien** verwaltet die Namen, Farben, Reihenfolge und Aktivierung persönlicher Wegpunktkategorien. Die Nutzung wird pro Kategorie in Wegpunkten und unterschiedlichen Tracks angezeigt.
- **Allgemein** enthält den Standardradius und die Grenze für Rundtouren.
- **Kartendarstellung** verwaltet bis zu 16 Kartenquellen. Füge eine Vorlage oder eine eigene XYZ-Karte hinzu. Über **Kartendienst bearbeiten** änderst du Name, Quelle und maximale native Zoomstufe. Bei stärkerem Zoom vergrößert die Anwendung die letzten verfügbaren Kacheln. Der Schalter am Namen bestimmt, ob der Dienst zur Auswahl steht. **Als Standard** setzt ihn an die erste Stelle. Änderungen mit **Speichern** übernehmen.
- **Höhenberechnung** steuert die Glättung.
- **Orte und Ortssuche** enthält den Anbieter, Suchadressen und die automatische Online-Zuordnung einschließlich Zwischenorten.
- **Sehenswürdigkeiten** enthält Overpass und die direkt sichtbaren Kategorien mit Suchradien für lokale und online gefundene Ziele.
- **Sicherung & Export** legt die Unterordner im Sicherungsziel, die Dateinamen und die optionalen Automatiken fest.

Unter **Dienste & Regionen → Lokale OSM-Regionen** findest du die Regionsdownloads und den Regionskatalog. Eigene Abschnitte zeigen die lokale Auswertung und den Status der Online-Dienste. Diese Aktionen wirken sofort. Bei deaktivierten Diensten öffnest du den jeweiligen Abschnitt und springst über die Schaltfläche zur passenden Einstellungsgruppe. Im Modus **Nur lokal** führt der Sprung für Online-Dienste zuerst zu **Datenquellen**. Beim Abschalten eines Dienstes bleiben eigene Adressen für das nächste Einschalten gespeichert.

Unter **Sicherung** kannst du SQLite-Sicherungen erstellen, prüfen und nach Bestätigung als vollständiges Archiv wiederherstellen sowie bearbeitete Tracks, aktuelle Fassungen oder Originaldateien gesammelt im Sicherungsordner oder als ZIP speichern. Die [Anleitung zur Sicherung](SICHERUNG.md) beschreibt die Einrichtung.

In der gpxTracks-Kopfzeile wird **Speichern** aktiv, sobald du etwas änderst. Es übernimmt die Änderungen für alle Geräte und führt zur vorherigen Ansicht zurück. Bei ungespeicherten Änderungen öffnet sich ein Dialog. **Abbrechen** oder die Escape-Taste lässt die Eingaben zur weiteren Bearbeitung stehen. **Verwerfen** wechselt ohne Speichern zum gewählten Ziel. **Speichern** wechselt erst nach erfolgreicher Übernahme dorthin.

Bereits gestartete Aktionen wie Regionsimporte laufen weiter. Bei der Rückkehr zur Trackansicht bleiben Suchfelder, Auswahl und Scrollposition erhalten, sofern der Track weiterhin zu den Filtern passt.

### Suchradius und Dienste

Nach Änderungen andere offene Fenster neu laden. Der Standardradius (0,1–1000 km) gilt beim Öffnen und bei **Zurücksetzen**. Die Mindestpause für neue Ortsanfragen lässt sich auf 1,1–3600 Sekunden setzen. Zum Abschalten der Online-Ortssuche unter **Orte und Ortssuche** den Schalter **Online-Ortssuche für den Umkreis** ausschalten und speichern. Wenn im Browser keine eigene Auswahl gespeichert ist, lädt die Standardkarte automatisch. Zum Abschalten **Hintergrundkarte automatisch laden** in den Einstellungen abwählen und speichern. Die Tracklinien bleiben sichtbar. [Adressen und Einrichtung](INSTALLATION.md#ortssuche-aktivieren).

## Quellenangaben

Bei aktiven OSM-Datenquellen steht der verlinkte Hinweis auf OpenStreetMap unten rechts auf der Karte, auch ohne Hintergrundkarte. Ein weiterer Lizenzhinweis steht unter **Dienste & Regionen**. Die Quellenangabe eines anderen Kartenanbieters wird bei aktiver Hintergrundkarte zusätzlich angezeigt.

## Platz für Karte und Trackdetails

Ziehe am großen Bildschirm die Trennlinie über **Trackdetails** nach oben, um mehr Angaben zu sehen. Nach unten vergrößerst du die Karte. Deine Aufteilung bleibt im Browser gespeichert. Ein Doppelklick auf den Griff stellt die Standardaufteilung wieder her. Mit der Tastatur erreichst du den Griff über Tab. Die Pfeiltasten ↑ und ↓ verschieben ihn, Enter setzt ihn zurück.

Ab 1280 Pixel Fensterbreite schaltet das Symbol **Nebeneinander anzeigen** neben der Überschrift der Trackdetails auf drei Spalten um. Die Trackliste bleibt links. Karte und Höhenprofil teilen sich den übrigen Platz mit den Trackdetails, zunächst je zur Hälfte. Ziehe den senkrechten Griff nach links oder rechts, um die Breiten anzupassen (30–70 %). Mit Tab und den Pfeiltasten ← und → ist der Griff auch per Tastatur bedienbar. Doppelklick oder Enter setzt die Breiten auf 50:50 zurück. Der Browser merkt sich die Aufteilung und das Breitenverhältnis. **Untereinander anzeigen** kehrt zur bisherigen Ansicht zurück. In kleineren Fenstern und bei eingeklappten Trackdetails wird automatisch die vertikale Ansicht verwendet.

Die Schaltfläche **Trackdetails maximieren** rechts neben der Überschrift blendet Karte und Höhenprofil aus. Die Trackliste bleibt verfügbar, sodass du mehrere Tracks nacheinander ansehen kannst. Mit **Aufteilung wiederherstellen** oder Esc kehrst du zurück. Bei der Auswahl eines Kartenpunkts aus den Details erscheint die Karte automatisch wieder.

Auf dem Smartphone scrollst du durch Karte, Höhenprofil und Trackdetails gemeinsam. Zum freien Verschieben der Karte öffnest du **Vollbild**. Die Zoomtasten und das Antippen eines Trackpunkts bleiben in der normalen Ansicht verfügbar.

## Eigene Angaben und Originaldatei

Mit **Trackdetails** unter der Karte kannst du die Angaben einklappen und die Karte vergrößern. Beim Aufklappen bleiben offene Eingaben erhalten. Der Browser merkt sich die geöffneten Abschnitte auch beim Trackwechsel. **Grunddaten** und **Start, Ziel und Streckenverlauf** sind beim ersten Aufruf geöffnet. Du kannst **Eigene Angaben**, persönliche Wegpunkte, Sehenswürdigkeiten, Details zur Höhenberechnung, die Originalbeschreibung, Zusatzinformationen aus der GPX-Datei, GPX-Dateien und die manuelle Aktualisierung je nach Verfügbarkeit einzeln aufklappen.

Die Ansicht zeigt ausgefüllte eigene Angaben und die Tourenform. Diese steht ausschließlich unter **Eigene Angaben**, auch wenn noch keine Angaben erfasst wurden. Ohne manuelle Zuordnung erscheint die ermittelte Rund- oder Streckentour. Ob die automatische Zuordnung verwendet wird, ist im Bearbeitungsmodus erkennbar. Aktivität, Bewertung, Schwierigkeit, Wetter und Tourenform stehen bei ausreichender Breite nebeneinander. Trackname, Stichwörter und Notizen nutzen die volle Breite. Die Anordnung passt sich auch bei geteilter Kartenansicht und auf dem Smartphone der verfügbaren Breite an.

Neben dem Tracknamen **Angaben bearbeiten** wählen. Alle Felder sind optional. Die Trackdetails öffnen sich automatisch. Der Bearbeitungsmodus zeigt nur eigene Angaben und die Ortskorrekturen. Karte und Höhenprofil bleiben verfügbar, sofern die Trackdetails nicht maximiert sind; nach Speichern oder Abbrechen erscheinen die übrigen Abschnitte wieder in ihrem bisherigen Aufklappzustand. Auf schmalen Bildschirmen zeigt der Stift diese Aktion an. Mit **Änderungen speichern** bestätigen. Nach erfolgreichem Speichern erscheinen die Werte direkt in der Ansicht. Bei einem Fehler bleiben die Eingaben zur Korrektur geöffnet. **Abbrechen** verwirft Eingaben. Während der Bearbeitung ist die Suche gesperrt. Bei Trackwechsel oder Seitenwechsel können offene Änderungen gespeichert oder verworfen werden.

- **Aktivität** und **Schwierigkeit** aus der Liste auswählen. Unter **Tourenform** kannst du die automatische Einordnung überschreiben, etwa mit „Hin- und Rückweg“.
- **Bewertung** durch Anklicken eines Sterns setzen. Ein erneuter Klick auf denselben Stern entfernt die Bewertung. Unter **Wetter** lassen sich mehrere Bedingungen an- und abwählen.
- **Stichwörter** aus den Vorschlägen übernehmen oder frei eingeben. Enter oder **+** bestätigt die Eingabe, **×** entfernt ein Stichwort. Beim Speichern wird auch die letzte Eingabe übernommen. Die gespeicherten Stichwörter dürfen zusammen mit den Trennzeichen bis zu 2.000 Zeichen umfassen.
- **Notizen** bieten Platz für bis zu 10.000 Zeichen einschließlich Absätzen. Die Originalbeschreibung bleibt separat erhalten.

### Mehrere Tracks bearbeiten oder exportieren

Die Trefferliste eingrenzen und rechts neben der Sortierung auf das Listensymbol **Mehrere Tracks bearbeiten oder exportieren** klicken. Einzelne Tracks oder alle Treffer markieren. Beide Bereiche verwenden dieselbe Auswahl.

- **Mehrfachbearbeitung** – Eine Aktivität festlegen, die Zuordnung entfernen oder unverändert lassen. Neue Stichwörter ergänzen die bisherigen, doppelte Einträge werden ignoriert. Vor dem Speichern die Anzahl auf der Schaltfläche prüfen. Wenn jemand zwischenzeitlich einen ausgewählten Track geändert hat, bleibt die gesamte Auswahl unverändert. Dann die Seite neu laden und die Auswahl wiederholen.
- **GPX-Export** – Die Fassung wählen und **Auswahl als ZIP** anklicken. Beim Öffnen ist immer die aktuelle Fassung ohne zusätzliche persönliche Wegpunkte vorausgewählt. Alternativ stehen Originaldateien und aktuelle Fassungen mit persönlichen Wegpunkten zur Wahl. Besuchsnotizen erfordern eine eigene Auswahl. Persönliche Angaben vor der Weitergabe prüfen. Der Export übernimmt keine ungespeicherten Änderungen an Aktivität oder Stichwörtern.

### Aktivitäten verwalten

**Höchstgeschwindigkeit (km/h)** gilt für beide Geschwindigkeitsprüfungen. Die Vorgaben sind 15 für Wandern und Spaziergang, 35 für Laufen und 90 für Fahrradtour und Mountainbike. Weitere Aktivitäten starten ohne Grenze. Du kannst einen positiven Wert eingeben oder das Feld leeren, um beide Prüfungen für diese Aktivität auszuschalten. Umbenennen ändert die Grenze nicht. Änderungen wirken nach dem Speichern auch auf den Bestand.

Bei Tracks ohne Aktivität gilt der kleinste eingetragene Wert, auch wenn die zugehörige Aktivität deaktiviert ist. Sind alle Felder leer, entfallen beide Geschwindigkeitsprüfungen.

Unter **Einstellungen → Aktivitäten** Namen, Symbol und Kartenfarbe anpassen, mit den Pfeilen sortieren oder eine neue Aktivität anlegen. **Schwierigkeit** steuert die Anzeige des Felds bei neuen Angaben. Bereits vergebene Werte bleiben bearbeitbar. Die Standardaktivität gilt nur für neue Importe. Eine genutzte Aktivität kann deaktiviert werden. Zum Löschen zunächst alle betroffenen Tracks über die Suche finden und neu zuordnen. Änderungen oben mit **Speichern** übernehmen.

Beim Überspringen älterer Versionen vor dem Speichern die [Update-Hinweise zu früheren Auswahlwerten](INSTALLATION.md#hinweise-beim-überspringen-älterer-versionen) beachten.

### Originaldatei

**Original-GPX herunterladen** liefert bei importierten Tracks die unveränderte Eingabedatei. Nach dem Teilen liegt die vollständige Aufzeichnung bei Teil 1. Bei Teil 2 erhältst du die beim Teilen erzeugte GPX-Datei mit dem damals gewählten Namen.


## Tracks löschen

In der Einzeltrackansicht am Ende der Trackdetails **Verwaltung → Track löschen** auswählen und bestätigen. Der Track einschließlich eigener Angaben, Streckenbearbeitungen, Besuchsnotizen und ausschließlich ihm zugeordneter persönlicher Wegpunkte wird aus der Datenbank entfernt. Mit anderen Tracks verknüpfte Wegpunkte bleiben erhalten. Externe GPX-Dateien und Sicherungen werden nicht gelöscht.

Die Datenbank merkt sich den SHA-256-Hash der ursprünglichen GPX-Datei. Beim nächsten Import wird die identische Datei auch unter anderem Namen als **zuvor gelöscht** angezeigt und übersprungen. Über **Erneut importieren** und eine weitere Bestätigung kann sie aus dem Importergebnis als neuer Track übernommen werden; frühere eigene Angaben und Änderungen werden nicht wiederhergestellt. Inhaltlich geänderte GPX-Dateien (auch bearbeitete Exporte) haben einen anderen Hash und gelten als neue Dateien. Eine ältere SQLite-Sicherung kann den Stand vor der Löschung wiederherstellen.

## Track bearbeiten

Neben dem Tracknamen öffnet **Track bearbeiten** den Punkteditor. Auf schmalen Bildschirmen zeigt das Streckensymbol diese Aktion an. Am großen Bildschirm stehen die Werkzeuge links und die Karte mit Trackname, Legende und Höhenprofil rechts. Auf schmalen Bildschirmen folgen die Werkzeuge unter dem Höhenprofil. Die Kopfzeile enthält **Rückgängig** und **Wiederholen** als Pfeilsymbole, **Abbrechen** und **Speichern …**. Bei einer Auffälligkeit in **Details zur Höhenberechnung** führt **Im Editor öffnen** direkt zum Punkt oder zu den Messungen zwischen den beiden Randpunkten. Die Randpunkte bleiben für die Interpolation erhalten. Die graue Linie zeigt den Import, Blau den Arbeitsstand und Orange die Auswahl. Grün beschriftet den Start und Rot das Ziel des Arbeitsstands. Auch bei einer Rundtour bleiben beide Bezeichnungen sichtbar. Die blauen Pfeile zeigen die Aufzeichnungsrichtung. Der orange Kreis markiert die Auswahl. Im Editor siehst du die einzelnen Höhen vor automatischer Ausreißerprüfung und Glättung.

Die Werkzeugleiste und darunter der Hinweis auf noch nicht gespeicherte Änderungen bleiben beim Scrollen immer sichtbar. Über die Überschriften lassen sich Höhenprofil, **Punkte genau wählen** und die Abschnitte für Höhe, Zeitangaben, gespeicherte Änderungen und Tastenkürzel einzeln auf- und zuklappen. Der Browser merkt sich, welche Abschnitte offen sind. Die Zeitangaben erscheinen bei neu ergänzten Start- oder Zielpunkten.

Ein Klick auf **Höhenprofil** unter der Karte klappt das Diagramm ein und vergrößert die Karte. Ein weiterer Klick blendet es wieder ein. Die Auswahl bleibt dabei erhalten.

Der Hinweis unter der Werkzeugleiste fasst die noch nicht gespeicherten Änderungen zusammen, z. B. „1 entfernt · 3 Höhen geändert“. Die Werkzeugleiste legt fest, was ein Klick in die Karte bewirkt: **Auswählen**, **Bereich**, **Ergänzen**, **Entfernen** oder **Lücke schließen**. Ein aktives Werkzeug zeigt oben in der Karte einen kurzen Hinweis mit **Fertig**. Mit **Esc** verlässt du das Werkzeug. Beim Schließen einer Lücke mit Höhenmodell **Höhen laden** wählen, damit der Editor die Geländehöhen übernimmt. Mit **Esc** bleiben die bisher eingezeichneten Punkte mit ihren vorläufigen Höhen erhalten.

1. Auf Karte oder Höhenprofil einen Punkt wählen. Beim Überfahren des Profils oder der Strecke in der Karte mit der Maus werden Kilometer, Höhe und Punktnummer angezeigt. Ein roter Punkt markiert den zugehörigen Trackpunkt in der Karte und eine Hilfslinie die Position im Höhenprofil. Die Vorschau verändert die Auswahl nicht. Das Profil zeigt die Höhen des aktuellen Arbeitsstands vor Glättung mit Höhen- und Kilometerachse. Mit den Pfeilen neben der Punktnummer oder den Pfeiltasten der Tastatur zum vorigen oder nächsten Punkt wechseln. Für mehrere Punkte im Profil mit gedrückter Maustaste ziehen, in der Karte mit Umschalt-Klick erweitern, mit Umschalt + Pfeiltaste schrittweise erweitern oder **Bereich** wählen und Anfang und Ende anklicken. Die Auswahl bleibt im Ausgangssegment. **In Karte zeigen** zoomt auf die Auswahl, **Alle Punkte** bzw. **Ganzes Segment** wählt alles. Unter **Punkte genau wählen** lassen sich Segment und Punktnummern eingeben.
2. Unter **Höhe** setzt **Setzen** der gesamten Auswahl dieselbe Höhe. **Addieren** verschiebt sie um den eingegebenen Betrag, z. B. −5 m. **Interpolieren** berechnet die Höhen anhand der Entfernung zwischen den beiden angrenzenden Punkten. **Glätten** ersetzt jede Höhe der Auswahl durch den Mittelwert aus ihr und bis zu zwei Nachbarn auf jeder Seite. Dafür sind mindestens drei Punkte nötig. Punkte ohne Höhe bleiben leer. **Originalhöhe** stellt die importierte Höhe wieder her und entfernt die Höhenangabe an neu eingefügten Punkten.
3. Mit dem Werkzeug **Entfernen** löscht ein Einzelklick den getroffenen Punkt nach einer kurzen Verzögerung. Ein Doppelklick zoomt nur. Ein roter Punkt zeigt vorher, welcher Punkt getroffen wird. Weil die Punkte bei geringer Vergrößerung zu dicht liegen, zoomt ein Klick zunächst auf die Stelle heran. Für mehrere Punkte bleibt das Werkzeug aktiv, während im Höhenprofil ein Bereich gezogen oder in der Karte mit Umschalt-Klick erweitert wird. Darunter entfernt **Punkt … entfernen** bzw. **… ausgewählte Punkte entfernen** die Auswahl, auch mit der Taste **Entf** in jedem Werkzeug. Innerhalb eines Segments werden die verbleibenden Nachbarn direkt verbunden. **Track ab Punkt … beginnen** und **Track bei Punkt … beenden** kürzen den Track. Dabei entfallen auch frühere bzw. spätere Segmente. Mindestens zwei Punkte müssen übrig bleiben.
4. **Ergänzen** verlängert das ausgewählte Segment. Bei mehreren Segmenten lässt sich das gewünschte Segment im Werkzeug auswählen. **Vor dem Start** markiert den bisherigen Anfang. Von dort aus rückwärts zeichnen. Bei **Am Ende** in Laufrichtung weiterzeichnen. Für fehlende Punkte zwischen zwei vorhandenen Punkten **Lücke schließen** verwenden.
   - **Ohne Höhenangaben** ist voreingestellt. Jeder Klick setzt einen Punkt ohne Höhe.
   - **Feste Höhe vorgeben** verwendet für jeden neuen Punkt den eingetragenen Meterwert.
   - **Höhenmodell verwenden** lädt bei jedem Kartenklick die benötigten Mapzen-Kacheln von AWS, soweit sie noch nicht im Zwischenspeicher liegen. Es gelten dieselben Datenschutzhinweise wie beim Schließen von Lücken. Der Editor ergänzt Punkte im Abstand von höchstens 25 m und übernimmt den Höhenversatz am bisherigen Rand. Fehlt dort die Höhe, gelten die Modellwerte direkt. Bei einem Ladefehler wird für diesen Klick kein Punkt hinzugefügt. **Rückgängig** entfernt alle mit dem letzten Klick gesetzten Punkte zusammen.
5. Ein einzeln ausgewählter Punkt hat in der Karte einen orangefarbenen Griff. Zum Verschieben den Griff ziehen. Während des Ziehens zeigt die Karte die neuen Verbindungslinien und die Verschiebung in Metern. Höhe und Messzeit bleiben erhalten. **Zurück an Originalposition** setzt die Koordinaten eines importierten Punkts zurück.
6. Neu ergänzte Punkte am Anfang oder Ende haben zunächst keine Zeit. Die Zeitwerkzeuge gelten für den Anfang und das Ende des gesamten Tracks. Mit **Startzeit ergänzen** oder **Zielzeit ergänzen** Datum und Uhrzeit in der Zeitzone deines Geräts eingeben oder einen Vorschlag berechnen lassen. Die Schätzung lässt sich vor der Übernahme ändern. Erst **Startzeit übernehmen** bzw. **Zielzeit übernehmen** wendet den Wert auf den Arbeitsstand an. **Zeiten entfernen** löscht die Zeiten der ergänzten Punkte am jeweiligen Ende.

Die Schätzung nutzt bis zu 500 m der angrenzenden Aufzeichnung im selben Segment. Intervalle über zwei Minuten, Geschwindigkeiten außerhalb von 0,5 bis 180 km/h und starke Abweichungen vom typischen Tempo entfallen. Mindestens zwei geeignete Intervalle sind nötig. Die App verteilt die Zeiten der neuen Punkte nach Wegstrecke. Fehlt am angrenzenden Messpunkt die Zeit, kann nur der äußere Punkt eine manuelle Zeit erhalten. Ohne Zeit am neuen Start oder Ziel bleiben Dauer und Durchschnittsgeschwindigkeit offen. Ein Hinweis bei den Grunddaten kennzeichnet ergänzte und geschätzte Zeiten.

Ab Zoomstufe 17 erscheinen im Kartenausschnitt blaue Trackpunkte, ab Stufe 19 größere Punkte. Grün zeigt Ergänzungen, Violett Änderungen, Grau die ursprünglichen Positionen verschobener Punkte und Orange die Auswahl.

### Track teilen

Hast du nach der Wanderung die Rückfahrt mit aufgezeichnet, öffne den Geschwindigkeitswechsel aus der Trackprüfung oder wähle den Übergang selbst im Editor. Mit den Pfeiltasten kannst du den Trennpunkt korrigieren. Speichere offene Änderungen vor dem Teilen.

1. Wähle einen einzelnen Punkt zwischen Start und Ziel und klicke in der Punktauswahl auf **Track teilen**.
2. Prüfe Länge und Dauer beider Teile. Der Trennpunkt gehört zu beiden Tracks. Vorhandene Segmentgrenzen bleiben erhalten.
3. Vergib Namen und Aktivitäten. Teil 1 übernimmt zunächst die bisherige Aktivität, Teil 2 startet ohne Aktivität. Eigene Aktivitäten wie „Busfahrt“ kannst du vorab unter **Einstellungen → Aktivitäten** anlegen.
4. Bestätige mit **Track teilen**. Die bisherigen Suchfilter gelten weiter. Setze sie bei Bedarf zurück, um beide Teile zu sehen.

Teil 1 behält das Original, die Bearbeitungshistorie und die weiteren eigenen Angaben. Teil 2 erhält eine eigenständige GPX-Datei aus dem gespeicherten Stand. Sie enthält den gewählten Tracknamen und ist die Originaldatei von Teil 2. Aus ihrem Inhalt wird die neue Track-ID berechnet. Manuelle Ortsangaben bleiben beim ursprünglichen Start bzw. Ziel. Persönliche Wegpunkte mit Besuchsnotizen und Besuchszeit folgen dem näheren Teil, bei Gleichstand Teil 1. Prüfe die Zuordnung besonders bei gemeinsam befahrenen Strecken.

**Rückgängig** und **Original wiederherstellen** ändern nur die Punktfolge des ersten Tracks. Der zweite Track bleibt erhalten. Namen, Aktivitäten, Ortsangaben und Wegpunktzuordnungen werden dabei nicht zurückgesetzt. So können sich die beiden Tracks anschließend überlappen.

### Aufzeichnungslücke schließen

Ist der Weg während einer Aufnahme ausgefallen und zeigt der Track eine gerade Verbindung, lässt sich der tatsächliche Verlauf nachzeichnen.

1. Den letzten Punkt **vor** der Lücke auswählen. Alternativ beide direkt aufeinanderfolgenden Randpunkte markieren. Die Pfeile zeigen, in welcher Richtung der Weg aufgezeichnet wurde.
2. In der Werkzeugleiste **Lücke schließen** wählen. Die gestrichelte Linie führt zum nächsten Punkt desselben Segments. Das Werkzeug bleibt am Segmentende und bei einer größeren Auswahl deaktiviert.
3. Den Weg vom ersten zum zweiten Randpunkt mit einem oder mehreren Klicks nachzeichnen. Den zweiten Randpunkt selbst auslassen. **Rückgängig** entfernt den letzten Schritt.
4. Unter **Höhenberechnung** das Verfahren wählen. **Linear interpolieren** ist vorausgewählt und funktioniert offline. Bei **Höhenmodell verwenden** ergänzt der Editor entlang der gezeichneten Linie Punkte im Abstand von höchstens 25 m. Bei Kurven den Weg genau nachzeichnen.
5. Mit **Lücke fertig** oder **Höhen laden und Lücke abschließen** beenden. Im Höhenprofil das Ergebnis prüfen und über **Speichern …** vergleichen und speichern.

[Beispiel mit zwei eingefügten Punkten](bilder/reparatur.png)

Beim Zeichnen interpoliert gpxTracks die Höhen zunächst linear nach Wegstrecke. Fehlt eine Randhöhe, bleiben die neuen Höhen zunächst leer. Beide Verfahren schätzen die Zeit nach Wegstrecke ohne Pausenerkennung. Fehlen Zeitstempel oder steigen sie nicht an, bleiben die neuen Zeiten leer. Getrennte GPX-Segmente werden nicht verbunden.

Beim Schließen einer Lücke lädt **Höhenmodell verwenden** erst beim Abschluss die benötigten [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) von Amazon S3, auch bei eingerichteter MapTiler-Karte. AWS erhält die IP-Adresse und die Kachelnummern des betreffenden Gebiets. Die GPX-Datei wird nicht übertragen. Ein MapTiler-Schlüssel und die 3D-Ansicht sind dafür nicht erforderlich. [Quellen und Nutzungshinweise](https://github.com/tilezen/joerd/blob/master/docs/attribution.md) bei der Weitergabe beachten.

Die gemessenen Randpunkte bleiben unverändert. gpxTracks gleicht den Unterschied zwischen Modell und Messung an beiden Enden gleitend nach Wegstrecke aus. Bei nur einer Randhöhe gilt deren Versatz für die ganze Lücke. Ohne Randhöhen gelten die Modellwerte direkt. Es sind Schätzungen des Geländes. Bei Brücken, Tunneln und steilen Hängen kann der tatsächliche Weg deutlich davon abweichen. Die bearbeitete GPX-Datei nennt die Quelle an ergänzten Modellpunkten im Feld `src`.

**Rückgängig** nimmt die Übernahme des Modells in einem Schritt zurück. Bei fehlenden Kacheln bleibt der Entwurf erhalten. Erneut versuchen oder **Linear interpolieren** wählen. Große Lücken mit mehr als 5.000 Punkten einschließlich Randpunkten oder mehr als 64 Höhenkacheln bitte in kürzeren Abschnitten bearbeiten.

### Höhen für einen vorhandenen Bereich ersetzen

1. Im Editor mit **Bereich** oder durch Ziehen im Höhenprofil die zu korrigierenden Punkte auswählen. Bei einer früher linear geschlossenen Lücke nur die eingefügten Punkte markieren. Die gemessenen Randpunkte außerhalb der Auswahl dienen zum Abgleich.
2. Unter **Höhe** auf **Höhenmodell anwenden** klicken. Der Browser lädt dafür dieselben Mapzen-Kacheln von AWS wie beim Schließen einer Lücke. Es gelten dieselben Größenlimits und Einschränkungen bei Brücken und Tunneln.
3. Falls die Rückfrage erscheint, mit **Höhen übernehmen** bestätigen. Wählst du dabei **Diesen Hinweis zukünftig nicht mehr anzeigen**, überspringt der Browser die Rückfrage bei der nächsten Anwendung. Unter **Einstellungen → Kartendarstellung → Höhenmodell-Hinweis wieder anzeigen** lässt sich der Hinweis für diesen Browser wieder aktivieren.
4. Das Höhenprofil prüfen und speichern oder die Korrektur mit **Rückgängig** verwerfen. Bei Ladefehlern bleibt die Auswahl unverändert.

Der Editor ersetzt die Höhen einschließlich des ersten und letzten markierten Punkts, auch wenn dort Messwerte vorliegen. Positionen, Zeiten und Punktzahl bleiben gleich. Bei großen Punktabständen kann das Profil deshalb Details des Geländes auslassen. Auch ein einzelner Punkt lässt sich korrigieren. Ohne Nachbarhöhen außerhalb der Auswahl, etwa beim gesamten Segment, werden die Modellwerte direkt übernommen. Die bearbeitete GPX nennt die Modellquelle bei geänderten Höhen zusätzlich zu einer eventuell vorhandenen Quelle.

### Änderungen prüfen und speichern

**Rückgängig** und **Wiederholen** betreffen die letzten 40 Schritte der laufenden Bearbeitung. **Speichern …** öffnet **Änderungen prüfen** mit der Zusammenfassung und dem Vergleich von Anzahl der Punkte, Länge, Dauer, Auf- und Abstieg und automatischer Rundtour-Erkennung. Geänderte Werte sind hervorgehoben. Erst **Änderungen speichern** speichert. **Abbrechen** fragt bei offenen Änderungen vor dem Verwerfen nach und nennt dabei die Zusammenfassung.

**Tastenkürzel** im Editor, solange kein Eingabefeld aktiv ist:

| Taste | Wirkung |
|---|---|
| ← / → | Voriger / nächster Punkt |
| Umschalt + ← / → | Auswahl erweitern |
| Umschalt + Klick in die Karte | Auswahl bis zum Punkt erweitern |
| Entf | Auswahl entfernen |
| F | Auswahl in der Karte zeigen |
| Esc | Werkzeug beenden bzw. Auswahl auf den ersten Punkt verkleinern |
| Strg + Z / Strg + Y (Mac: ⌘) | Rückgängig / Wiederholen |

Die Trackansicht und Suche verwenden danach den gespeicherten Stand. Die Trackprüfung läuft erneut und setzt die Prüfmarkierungen zurück. Dadurch kann der Track aus einer gefilterten Liste verschwinden. Bei geänderter Strecke werden Orte und Sehenswürdigkeiten entsprechend der Konfiguration neu ausgewertet. Manuelle Ortsangaben bleiben erhalten. Prüfe sie bei geändertem Start oder Ziel.

**Gespeicherte Änderungen** zeigt den Verlauf. Ohne offene Bearbeitung kannst du die letzte Speicherung zurücknehmen oder den gesamten Bearbeitungsverlauf mit **Original wiederherstellen** löschen. Beide Aktionen haben eine Vorschau. Die importierte Datei bleibt immer über **Original-GPX herunterladen** verfügbar. Für die geänderte Fassung gibt es **Bearbeitete GPX herunterladen** mit dem unter **Sicherung & Export** eingestellten Dateizusatz (Standard `_bearbeitet`). Die GPX-Beschreibung stammt weiterhin vom Import und kann frühere Streckenwerte enthalten.

## Grunddaten eines Tracks

Über der Karte steht der selbst vergebene Trackname, ersatzweise der Name aus der GPX-Datei oder der Dateiname ohne Endung. Den vollständigen Dateinamen findest du beim Download des Originals.

**Grunddaten** zeigt Länge, Dauer, Durchschnittsgeschwindigkeit, Höhengewinn, Höhenverlust und den höchsten Punkt. Unter **Start, Ziel und Streckenverlauf** findest du Start- und Zielzeit der aktuellen Fassung mit Datum in der Zeitzone des Browsers. Die Durchschnittsgeschwindigkeit entspricht der gesamten Streckenlänge geteilt durch die Zeit zwischen diesen beiden Zeitpunkten, einschließlich Pausen. Fehlen Zeitstempel an den Streckenenden, kann der Wert abweichen. Ohne positive Zeitspanne wird keine Geschwindigkeit angezeigt. Ein Strich steht für fehlende Werte. Höhengewinn und Höhenverlust stammen aus dem Höhenprofil.

## Höhenprofil

Direkt unter der Karte kannst du das Profil ein- und ausklappen. Die Ansicht bleibt im Browser gespeichert. Fahre über die Kurve oder die Tracklinie, um dieselbe Position auf beiden Flächen zu sehen. Die Anzeige nennt Strecke, geglättete Höhe und, sofern vorhanden, die Zeit am nächstgelegenen Trackpunkt in der Zeitzone des Browsers. Bei Überlagerungen wird der zuletzt betrachtete Abschnitt bevorzugt.

Klicken oder Antippen fixiert die Position. Ein weiterer Klick versetzt sie. **Esc**, **×** oder ein Klick neben die Strecke hebt die Fixierung auf. Ein Doppelklick im Profil vergrößert den Kartenausschnitt an der Stelle. **Ganzer Track** stellt die Übersicht des Tracks wieder her.

Das **Höhenprofil** zeigt immer die geglättete Kurve. Höhenachse, Kilometerachse und Ortsmarken passen sich der verfügbaren Breite an. Die beiden Punkte markieren die niedrigste und höchste gemessene Höhe nach Ausreißerprüfung. Sie können neben der geglätteten Linie liegen. Bei gleichen Extremwerten zählt jeweils die erste Position. Unter **Details zur Höhenberechnung** findest du die Erklärung der Markierungen, die Streckenkilometer und den Vergleich mit den ungeglätteten Werten der aktuellen Fassung. Im Track-Editor siehst du die Werte vor Glättung und automatischer Korrektur.

Vor der Glättung prüft gpxTracks alle Höhenmessungen innerhalb jedes zusammenhängenden Abschnitts auf einzelne Sprünge. Die beiden Nachbarhöhen dürfen höchstens 5 m auseinanderliegen. Der Sprung muss auf beiden Seiten jeweils größer als 20 m und größer als die zugehörige horizontale Entfernung sein. Für die Auswertung ersetzt gpxTracks einen solchen Messwert durch einen Zwischenwert, gewichtet nach der zurückgelegten Strecke. Bei identischer Position aller drei Punkte gilt der Mittelwert der Nachbarhöhen. Randpunkte und direkt aufeinanderfolgende auffällige Werte bleiben unverändert. Die Prüfung ist eine Näherung und kann auch eine echte, sehr steile Spitze erfassen.

Die Korrektur gilt für die Extremwerte, die Profilkurve und die geglätteten Summen für Auf- und Abstieg. Die Glättungsstrecke beeinflusst die Extremwerte nicht. Bei Korrekturen zeigt **Details zur Höhenberechnung** deren Anzahl an. Die Spalte **Original** zeigt die importierten Messwerte, bei manuell geänderten Tracks steht dort **Bearbeitet** mit den Werten der gespeicherten Fassung. Die automatische Ausreißerprüfung verändert keine der beiden GPX-Dateien.

Unter **Details zur Höhenberechnung** stehen für jede korrigierte Einzelmessung der Streckenkilometer sowie die ursprüngliche und die interpolierte Höhe. Wähle **Auf Karte zeigen**, um den Messpunkt zu markieren. Bei einer auffälligen Messreihe wird der gesamte Abschnitt hervorgehoben. Der Marker zeigt darin den Punkt mit der größten Höhenabweichung vom Mittelwert der beiden Randhöhen. **Ganzer Track** entfernt die Markierung und zeigt wieder den vollständigen Track. Die Kartenansicht ändert den Prüfstatus nicht.

Die Einzelheiten **auffälliger Höhenmessreihen** erscheinen in den aufgeklappten Details. Die Trackliste zeigt die Hinweise bei aktiver [Prüfungssuche](#trackauffälligkeiten-prüfen). Der Hinweis nennt den Streckenabschnitt und ändert keine Höhenwerte. Innerhalb von höchstens 250 m müssen mindestens zwei aufeinanderfolgende Messungen mindestens 20 m über oder unter beiden Randhöhen liegen. Die Randhöhen dürfen höchstens 3 m voneinander abweichen. Vor und nach dem Ausschlag müssen jeweils vier Messpunkte einschließlich des Randpunkts in einem Höhenbereich von höchstens 5 m liegen. Auch ein echter Geländeeinschnitt oder eine Kuppe kann diese Bedingungen erfüllen.

Unter **Einstellungen → Höhenberechnung** legst du für alle Tracks fest, welche Werte in den Grunddaten stehen. Die Glättung ist standardmäßig aktiv. Nach dem Speichern wird auch ein geöffneter Track neu berechnet.

- **Glättungsstrecke** (5–500 m, Standard 50 m): Die Anwendung interpoliert Höhen entlang der Strecke in Meterabständen und mittelt sie um jeden Messpunkt. Anfang und Ende jedes zusammenhängenden Abschnitts bleiben erhalten.
- **Mindesthöhenänderung** (0–30 m, Standard 3 m): Für Auf- und Abstieg zählt ein Richtungswechsel erst nach dieser Gegenbewegung vom letzten Hoch- oder Tiefpunkt. Viele kleine Schritte bergauf zählen zusammen. Der Endpunkt wird immer berücksichtigt. Bei 0 m zählen alle Änderungen der geglätteten Kurve.

Größere Werte unterdrücken mehr Messrauschen, können aber kleine Anstiege verdecken. Ohne Glättung werden alle positiven und negativen Höhenunterschiede der aktuellen Trackfassung summiert. Segmentgrenzen und fehlende Höhen unterbrechen die Berechnung. Die Auswertung läuft lokal ohne Neuimport oder externen Höhendienst. Die GPX-Datei und die Angaben in ihrer Beschreibung bleiben unverändert.

## Start und Ziel automatisch zuordnen

Bei **Nur lokal** bestimmt gpxTracks die Orte aus den [installierten Regionen](OSM.md). Für die optionale Online-Zuordnung gilt Folgendes.

Bei [Geocode.maps.co](INSTALLATION.md#geocodemapsco) unter **Einstellungen** den Haken bei **Start und Ziel automatisch zuordnen** setzen. Bei einem eigenen Anbieter eine [Reverse-Adresse einrichten](INSTALLATION.md#automatische-ortszuordnung). Das NAS arbeitet nach dem Speichern im Hintergrund weiter, auch bei geschlossenem Browser. Die Anzeige unter **Dienste & Regionen → Online-Ortsdienst** zählt eindeutige Positionen. Solange Zuordnungen ausstehen, aktualisieren sich die Ortsangaben der Liste und der geöffneten Trackdetails alle fünf Sekunden aus der lokalen Datenbank. **Trackliste aktualisieren** führt die aktuelle Suche erneut aus, etwa wenn neue Treffer hinzugekommen sind. Über die Textsuche sind Orts-, Regions- und Ländernamen auffindbar.

Für die Online-Zuordnung werden Start und Ziel auf drei Nachkommastellen gerundet. An Ortsgrenzen kann der Nachbarort erscheinen. Eigene Angaben bleiben erhalten. Bei Fehlern unter **Dienste & Regionen → Online-Ortsdienst** den Dienst prüfen und **Fehler erneut versuchen** wählen. Zum Stoppen die automatische Zuordnung ausschalten und speichern. Bereits gestartete Anfragen können noch abschließen. Ergebnisse sind nur bei ausgewähltem Dienst sichtbar und werden bei erneuter Auswahl wiederverwendet.

## Ortsinformationen ansehen und korrigieren

Einen Track öffnen. Unter **Start, Ziel und Streckenverlauf** erscheinen nur ausgefüllte Ortsangaben. Fehlen sie vollständig, zeigt eine Zeile den Status. **Zeiten und Koordinaten** lässt sich dann separat aufklappen. Die Koordinaten zeigen Breite und Länge der aktuellen Trackfassung mit sechs Nachkommastellen. Für Online-Abfragen verwendet der Server gerundete Werte.

- **Angaben bearbeiten** öffnet die Felder für Ort, Region und Land. Nur die abweichenden Werte eingeben. Die automatische Angabe erscheint als Platzhalter. Ohne automatische Angabe bleibt das Eingabefeld leer.
- **Änderungen speichern** übernimmt die Änderungen für diesen Track. Andere Tracks am selben Ort bleiben unverändert. Liste und Textsuche berücksichtigen die Korrekturen.
- Ein Feld leeren oder **Korrekturen zurücksetzen** wählen und erneut speichern, um die automatischen Werte zu verwenden. Zum Verschieben eines Punkts **Track bearbeiten** wählen.

Bei erfolgreicher automatischer Zuordnung stehen die Ortsdaten direkt unter Start und Ziel. **Manuell** kennzeichnet eigene Korrekturen. Bei **Bestandsangabe** konnte eine ältere Beschriftung nicht eindeutig aufgeteilt werden. Sie bleibt zur Kontrolle sichtbar. Bei **Dienst pausiert** wartet das NAS automatisch. Bei **Fehlgeschlagen** unter Einstellungen den Dienst prüfen und **Fehler erneut versuchen** wählen. Manuelle Angaben bleiben auch bei ausgeschalteter Automatik sichtbar.

## Persönliche Wegpunkte

[Beispielansicht mit eigenen Angaben und persönlichen Wegpunkten](bilder/eigene-angaben.png)

Beim Öffnen eines Tracks zeigt **Persönliche Wegpunkte** bereits in der eingeklappten Überschrift, wie viele weitere Punkte in der Nähe liegen. Entscheidend ist der kürzeste Abstand zum aktuellen Streckenverlauf, auch zwischen zwei Messpunkten. Lücken zwischen Segmenten zählen nicht. Im aufgeklappten Abschnitt kannst du mit **Zuordnen** einen vorhandenen Punkt übernehmen. Die Zuordnung erfolgt immer manuell.

Weitere Wegpunkte sind auf der Karte zunächst ausgeblendet. Aktiviere **Auf Karte anzeigen** bei den weiteren Punkten oder klicke auf einen Namen. Farbige Ringe markieren Vorschläge, ausgefüllte Kreise die zugeordneten Punkte. Ein Klick auf einen Ring zeigt Beschreibung, bisherige Tracks und die Schaltfläche zum Zuordnen.

Beim Anlegen prüft die Anwendung nach der Positionswahl den Abstand zu vorhandenen persönlichen Wegpunkten. Du kannst einen passenden Punkt übernehmen, abbrechen oder **Trotzdem neu anlegen** wählen. Bereits zugeordnete Punkte und Punkte außerhalb des Track-Suchradius erscheinen nur als Hinweis.

Im Abschnitt **Persönliche Wegpunkte** kannst du mit **+ Wegpunkt** eine Position auf der Karte wählen. Gib einen Namen ein, wähle eine Kategorie und ergänze bei Bedarf eine Beschreibung. Erst **Speichern** übernimmt den Punkt.

- Ein Klick auf den Namen in der Liste zentriert die Karte. Ein Klick auf den farbigen Punkt öffnet seine Details.
- Über **Bearbeiten → Position korrigieren** zeigt die Karte den bisherigen Standort und den zulässigen Bereich. Bei der Auswahl siehst du die Entfernung zur zuletzt gespeicherten Position. Bis einschließlich 10 m genügt **Speichern**. Über 10 m bis einschließlich 30 m ist eine Bestätigung erforderlich. Bei mehreren zugeordneten Tracks oder wenn ein Track dadurch erstmals außerhalb des Suchradius liegt, erfolgt die Rückfrage auch bei kleineren Korrekturen. Alle Zuordnungen bleiben bestehen.
- Bei mehr als 30 m legst du einen neuen Wegpunkt an. Wenn etwa eine Rastbank versetzt wurde, kennzeichne den alten Standort als **Nicht mehr vorhanden**. Er bleibt auf bisherigen Tracks mit allen Besuchsdaten sichtbar und entfällt bei Vorschlägen und Dublettenhinweisen. Über **Wegpunkte** kannst du ihn weiterhin historischen Tracks im Suchradius zuordnen oder wieder auf **Aktiv** setzen.
- **Löschen** erfordert eine Bestätigung. Bei zwischenzeitlichen Änderungen oder Löschung in einer anderen Sitzung zeigt der Dialog einen Konflikt an. Mit **Wegpunkte neu laden** verwirfst du die ungespeicherten Eingaben und lädst nur die aktuellen Wegpunkte des Tracks; anschließend kannst du den Eintrag erneut öffnen.
- **Auf Karte anzeigen** schaltet die persönlichen Punkte unabhängig von OSM-Sehenswürdigkeiten ein und aus.
- Unter **Einstellungen → Wegpunktkategorien** legst du Kategorien an. Änderungen an Namen und Farben gelten für alle zugeordneten Wegpunkte; bei verwendeten Kategorien erscheint ein Hinweis auf die betroffenen Wegpunkte und Tracks. Nur unbenutzte Kategorien sind löschbar. Deaktivierte Kategorien bleiben an bestehenden Wegpunkten erhalten und sind für neue Zuordnungen nicht auswählbar. Mindestens eine Kategorie muss aktiv bleiben.

Beim Anlegen und Bearbeiten gelten die **Allgemeinen Angaben** für alle Tracks, die diesen Wegpunkt verwenden. Unter **Angaben zu diesem Track** kannst du eine mehrzeilige **Notiz zum Besuch** (bis 4.000 Zeichen) und optional Datum und Uhrzeit des Besuchs eintragen. Gib die Ortszeit manuell ein. Die Anzeige bleibt auch bei einem Wechsel der Zeitzone gleich. Leere die Felder und speichere, um die Angaben zu entfernen. Enthält ein Textfeld unzulässige XML-Zeichen (z. B. aus älteren Einträgen), nennt die Fehlermeldung das betroffene Feld. Korrigiere den Text vor dem Speichern.

In der Trackansicht und im Karten-Popup siehst du nur die Angaben zum aktuellen Track. Die zentrale Verwaltung zeigt sie jeweils beim zugehörigen Track. Beim Lösen einer Zuordnung entfallen auch die betreffenden Besuchsdaten. Eine neue Zuordnung beginnt mit leeren Besuchsfeldern.

Unter **Wegpunkte** in der Hauptnavigation findest du persönliche Wegpunkte aller Tracks. Die kompakte Liste zeigt Name, Kategorie und Anzahl der zugeordneten Tracks. Inaktive Wegpunkte sind als **Nicht mehr vorhanden** gekennzeichnet. Klicke auf einen Wegpunkt, um Beschreibung, Trackzuordnungen und Besuchsnotizen auf- oder zuzuklappen. **Bearbeiten** bleibt direkt erreichbar. Suche nach Name, Beschreibung oder Besuchsnotiz und filtere nach Kategorie und Status. Die Suche berücksichtigt auch eingeklappte Inhalte. Mit einem Tracknamen öffnest du den zugehörigen Track und setzt die bisherige Suche zurück.

Unter **Bearbeiten** kannst du den Wegpunkt weiteren Tracks zuordnen. Zugeordnete Tracks stehen immer oben, auch nach einer Verkleinerung des Radius. Weitere Tracks erscheinen innerhalb des Suchradius nach Abstand sortiert. Die Suche nach Trackname, Datei oder Datum filtert die weiteren Tracks und lässt die Auswahl bestehen. Mindestens ein Track muss markiert bleiben. Name, Beschreibung, Kategorie und Position gelten für alle Zuordnungen. Die Position änderst du in der Trackansicht. Dort entfernt **Zuordnung lösen** nur die Verknüpfung zum aktuellen Track. Beim letzten Track entfernt **Löschen** auch den Punkt. **Überall löschen** in der zentralen Verwaltung löscht ihn nach Bestätigung für alle Tracks.

Wenn dem Track persönliche Wegpunkte zugeordnet sind, lädt unter **GPX-Dateien und Export** der Link **Aktuelle GPX mit persönlichen Wegpunkten** eine Kopie der bearbeiteten Fassung oder, falls unbearbeitet, des Originals herunter. Sie enthält zusätzlich die persönlichen Wegpunkte samt allgemeiner Beschreibung (`<desc>`), Kategorie und Position, auch bei nicht mehr vorhandenen Wegpunkten. Sind Besuchsnotizen vorhanden, ergänzt der standardmäßig ausgeschaltete Schalter **Besuchsnotizen einschließen** auf Wunsch die jeweilige Notiz dieses Tracks (`<cmt>`). Bitte die persönlichen Inhalte vor der Weitergabe prüfen. Der manuell erfasste Besuchszeitpunkt bleibt im Archiv. Vorhandene GPX-Wegpunkte bleiben erhalten. Bekannte Erweiterungen von Garmin, OsmAnd und Cluetrust erhalten lesbare XML-Präfixe; unbekannte Namensräume können automatisch vergebene Präfixe erhalten. Die gespeicherten Dateien bleiben unverändert. Beim erneuten Import entsteht aus einer geänderten Datei ein eigener Track. Der Import übernimmt eingebettete Wegpunkte nicht in die zentrale Verwaltung. Die [SQLite-Sicherung](SICHERUNG.md) umfasst die Wegpunkte und Zuordnungen.

## GPX-Beschreibung und Tourenform

Unter den eigenen Angaben steht, sofern vorhanden, der zunächst zugeklappte Abschnitt **Originalbeschreibung der GPX-Datei**. Die übernommenen Angaben können von den berechneten Werten abweichen. Unter **GPX-Dateien und Export** lässt sich die Originaldatei herunterladen. Absätze, Zeilenumbrüche, Hervorhebungen, Überschriften, Listen und HTTP(S)-Links werden formatiert angezeigt. Eingebettete Bilder und Skripte werden nicht geladen. Die Textsuche erfasst die Beschreibung ebenfalls. Die Anwendung bevorzugt die erste nicht leere Trackbeschreibung, dann die Beschreibung in den Metadaten und zuletzt die des GPX-Dokuments. Beschreibungen einzelner Wegpunkte werden nicht als Trackbeschreibung verwendet.

Direkt danach erscheint **Zusatzinformationen aus der GPX-Datei**, wenn die Originaldatei nicht leere OruxMaps-Texterweiterungen (TEXTO) auf Dokument-, Metadaten-, Track- oder Wegpunktebene enthält. Der Text wird mit seinen Zeilenumbrüchen angezeigt, auch wenn keine Originalbeschreibung vorhanden ist. OruxMaps speichert Wetterinformationen beispielsweise am Start- oder Endwegpunkt. ICON-Werte, andere Wegpunktinformationen und Erweiterungen einzelner Trackpunkte werden nicht angezeigt. Bestehende Tracks werden nach dem Update im Hintergrund ergänzt; bei Bedarf die Ansicht neu laden. Die eigenen Angaben zum Wetter und die Originaldatei bleiben unverändert.

Die Trackliste zeigt einen Kreispfeil für Rundtouren und Hin- und Rückwege sowie einen geraden Pfeil für Streckentouren. Beim Überfahren des Symbols erscheint die Bezeichnung. Die automatische Zuordnung stuft einen Track mit positiver Länge als Rundtour ein, wenn Start und Ziel höchstens 100 m Luftlinie auseinanderliegen. Den Grenzwert unter **Einstellungen → Allgemein** zwischen 0 und 5000 m ändern. Die manuelle Tourenform hat in der Liste, der Detailansicht und der Suche Vorrang.

## Ereignisprotokoll

Meldet das System ungültige Karteneinstellungen, startet gpxTracks mit leerer Kartenliste. Unter **Einstellungen → Kartendarstellung** die gewünschten Quellen neu einrichten, das automatische Laden bei Bedarf aktivieren und speichern. Sobald du eine geänderte Kartenliste erfolgreich speicherst, entfernt gpxTracks die ungültigen Werte aus dem Archiv. Wenn du keine neue Karte einrichten möchtest, wähle **Alte Werte beim Speichern auch ohne neue Karte löschen** und speichere. Solange die Werte noch vorhanden sind, zeigt die Kartendarstellung einen Hinweis an. Das Ändern anderer Einstellungen oder der Kartensichtbarkeit allein entfernt die Werte nicht. Frühere Sicherungen bleiben unverändert.

Bei Fehlern in der GPX-Nachberechnung zeigt das Protokoll den betroffenen Track an. Unabhängige Auswertungen laufen weiter. Eine fehlerhafte Auswertung wird beim nächsten Start mit derselben Version übersprungen. Nach Behebung der Ursache kann die Administration im Verzeichnis der Compose-Datei die fehlgeschlagenen Auswertungen erneut starten.

```bash
docker compose exec gpx python -m archive.retry_extractions
```

Der Befehl meldet die Anzahl erfolgreicher und weiterhin fehlerhafter Tracks. Er verändert keine Originaldateien. Läuft schon eine Nachberechnung oder eine Wiederherstellung, beendet sich der Befehl mit einer Meldung und Status 2. Nach Abschluss des laufenden Vorgangs kannst du ihn erneut starten. Status 0 bedeutet Erfolg, Status 1 weist auf weiterhin fehlerhafte Tracks hin.

**Protokoll** zeigt die neuesten Ereignisse zuerst in der lokalen Zeit des Browsers. Nach Stufe und Bereich filtern, mit **Ältere** und **Neuere** blättern und mit **Aktualisieren** zum aktuellen Stand wechseln. Für abgewiesene Dateien **Import** und **Fehler** wählen, für Wartezeiten des Hintergrunddienstes **Ortszuordnung** und **Warnung**.

Das Protokoll erfasst unter anderem Importergebnisse, Änderungen an Tracks und Einstellungen, Sicherungsvorgänge sowie Probleme der Ortszuordnung. Es enthält Dateinamen, aber keine API-Schlüssel, GPX-Inhalte oder Suchtexte aus den Anfragen. Es bleiben maximal 5.000 Einträge erhalten.

## Orte und Sehenswürdigkeiten entlang der Strecke

Unter **Einstellungen → Datenquellen** die Datenquelle auswählen. Die [Anleitung zur Regionsverwaltung](OSM.md) erklärt lokale Auswertung, Online-Ergänzung, Höhenprofil und Aktualisierung. Die folgenden Online-Einstellungen gelten nur in den Betriebsarten mit Online-Diensten.

Nach der [Einrichtung](INSTALLATION.md#entlang-der-strecke) einen Track öffnen. Je nach Einstellungen zeigen die Trackdetails **Orte** und **Sehenswürdigkeiten (Anzahl)** in Streckenreihenfolge. Die Listen aktualisieren sich während der Verarbeitung automatisch. Auf der Karte markieren orange Punkte die Sehenswürdigkeiten. Eine Sehenswürdigkeit in der Liste anklicken, um die Karte darauf zu zentrieren.

- **Orte:** Der Ortsdienst ordnet Stichproben alle 1.000 m sowie die Segmentenden zu. Aufeinanderfolgende gleiche Angaben werden gebündelt. Kilometerangaben sind Näherungswerte. Sie zeigen, wo der Ort erstmals erkannt wurde, nicht die genaue Ortsgrenze. Kurze Durchfahrten können fehlen, und der Dienst kann statt eines Ortsteils die Gemeinde nennen. Den Abstand bei Bedarf auf 250 bis 10.000 m einstellen.
- **Sehenswürdigkeiten:** Pro Kategorie gilt ein eigener Höchstabstand zum Track. Bei Flächen zählt die kürzeste Entfernung zur verfügbaren Geometrie, innerhalb der Fläche 0 m. Ohne Umriss kann nur die gespeicherte Position berücksichtigt werden. Die Kilometerangabe beschreibt die nächste Annäherung. Das ist kein Nachweis eines Besuchs. Mehrfach passierte Objekte erscheinen einmal. Die Daten stammen von [OpenStreetMap-Mitwirkenden](https://www.openstreetmap.org/copyright).
- **Tracks suchen:** Im Freitextfeld z. B. einen Ortsnamen, einen Burgnamen oder „Aussichtspunkt“ eingeben. Umkreis und weitere Filter sind kombinierbar. Die Suche nutzt nur bereits ausgewertete Daten aktiver Dienste. Bei laufender Verarbeitung die Suche später durch Ändern des Suchbegriffs oder Neuladen der Anwendung aktualisieren.

Die Abstände werden lokal näherungsweise berechnet. Segmentlücken werden nicht verbunden. Unter **Einstellungen → Sehenswürdigkeiten** Kategorien auswählen, je Kategorie 10 bis 1.000 ganze Meter eintragen und speichern. Die Auswahl gilt für Karte, Details und Textsuche. **Standardwerte wiederherstellen** setzt die Auswahl und alle Abstände im Formular zurück. Anschließend speichern.

| Standard | Kategorien und Abstände |
| --- | --- |
| Aktiv | Burgen und Schlösser 300 m, Ruinen 250 m |
| Aktiv | Aussichtstürme, touristische Attraktionen, Gipfel und Wasserfälle je 200 m |
| Aktiv | Aussichtspunkte, Museen, historische Gebäude, archäologische Fundstätten und Naturdenkmäler je 150 m |
| Aktiv | Höhlen 100 m, Denkmäler und Gedenkstätten 75 m |
| Aus | Kirchen 100 m, Kunstwerke 50 m, Galerien 75 m, Stolpersteine 25 m, Freizeitparks und Zoos 200 m |

Die Auswahl filtert lokal. Das NAS lädt auch inaktive Kategorien mit, damit Änderungen keine neuen Abfragen auslösen. Wie vollständig die Treffer sind, hängt von den Namen und Kennzeichnungen in OpenStreetMap ab. Die Kategorie „Historische Gebäude“ erfasst z. B. als historisch gekennzeichnete Gebäude, nicht automatisch jede Kirche.

## POI-Abfragen steuern

Unter **Einstellungen → Sehenswürdigkeiten → Overpass für Sehenswürdigkeiten** den primären Server wählen. Bei bereits eingetragener Adresse von overpass-api.de bleibt FOSSGIS der Hauptserver. Private.coffee übernimmt bei einer Störung, sofern der automatische Wechsel aktiv ist. Du kannst die Rollen durch die Auswahl des anderen Servers tauschen. Beide verwenden dieselben gespeicherten Gebiete. Eine eigene Adresse hat einen separaten Cache und keinen automatischen Ersatz.

Nach standardmäßig drei aufeinanderfolgenden Dienstfehlern (z. B. HTTP 502) kann der jeweils andere Server während der lokalen Fehlerpause übernehmen. Nach Ablauf der Pause wird zuerst wieder der Hauptserver versucht. Der Mindestabstand, das Tageskontingent und vom Anbieter vorgegebene Wartezeiten gelten für beide zusammen. HTTP 502, ungültiges JSON, HTML-Fehlerseiten und gemeldete Datenbank-Verbindungsfehler bei HTTP 200 lassen das Gebiet und ggf. den manuellen Auftrag offen, ohne einen Fehlversuch des Gebiets zu verbrauchen.

**Server vergleichen:** Automatische POI-Abfragen und automatischen Serverwechsel abwählen, Hauptserver auswählen und speichern. Für denselben Track jeweils **POIs neu suchen** ausführen. Erst nach Abschluss auf den zweiten Server wechseln. Unter den Einstellungen stehen die heutigen Abrufe, Erfolge, Fehler und die mittlere Dauer aller gemessenen Versuche je Server (inklusive Fehlern). Schnelle Fehler können den Durchschnitt senken. Für den Vergleich erfolgreicher Abrufe das Protokoll verwenden. Nach dem Test die gewünschten Automatiken wieder einschalten.

Für einen Live-Test unter **Einstellungen → Sehenswürdigkeiten** die Option **Alle Overpass-Abrufe protokollieren** einschalten und speichern. Danach wieder ausschalten und speichern. Standardmäßig erscheinen bei erfolgreichen Abrufen nur Messwerte über 10 Sekunden oder über 2 MiB im Protokoll. Fehler werden immer protokolliert. Die Tagesstatistik zählt alle Abrufe.

Unter **Einstellungen → Sehenswürdigkeiten** die Overpass-Adresse eingetragen lassen und **POIs automatisch abfragen** abwählen. Nach dem Speichern bleiben Treffer, Suche und lokale Auswertung verfügbar. Bereits gestartete Abfragen und manuelle Aufträge laufen weiter. Für einen Test am gewünschten Track **POIs neu suchen** wählen. Zum Fortsetzen der automatischen Abfragen den Haken wieder setzen und speichern.

In den Trackdetails zeigt z. B. **3 von 5 Gebieten ausgewertet · Ergebnis noch unvollständig**, dass für zwei Gebiete noch Daten fehlen. Die bisher gefundenen Sehenswürdigkeiten erscheinen bereits in der Liste, auf der Karte und in der Textsuche, auch bei ausgeschalteter Automatik. Nach weiteren Auswertungen eine bereits ausgeführte Suche erneut starten. Ein Gebiet ohne Treffer zählt als ausgewertet. Bei Viertelung zählen die vier Teilgebiete anstelle des ursprünglichen Gebiets; die Gesamtzahl kann deshalb steigen.

**Vollständig** bedeutet, dass alle benötigten Gebiete ausgewertet wurden, auch wenn keine Sehenswürdigkeit gefunden wurde. **Unvollständig** umfasst Tracks mit Teilergebnissen oder zurückgestellten Fehlern. **Offen** umfasst Tracks ohne Auswertung, auch noch nicht vorbereitete Tracks. Mehrere Tracks können sich ein Gebiet teilen. Die Anzahl vorgemerkter Gebiete ist deshalb keine Trackzahl. Zeiten werden in der Zeitzone des Browsers angezeigt.

Fehlende Gebiete erhalten bei technischen Fehlern nach 1, 6 und dann dreimal nach jeweils 24 Stunden einen neuen Versuch. Dienstpausen und Tageskontingent können ihn verschieben. Bei HTTP 429/502/503 wartet die Anwendung ohne den Fehlversuchszähler des Gebiets zu erhöhen. Bei endgültigen Fehlern **Fehlgeschlagene Gebiete erneut versuchen** wählen und die Automatik aktivieren. Wenn eine manuelle Aktualisierung vorhandener Daten scheitert, bleiben diese erhalten. Bei Bedarf die manuelle Suche erneut starten.

Unter **Dienste & Regionen** stehen folgende Aktionen bereit.

- **Lokale Ortsdienst-Pausen zurücksetzen**: nach einem Schlüsselwechsel zuerst den neuen Schlüssel speichern. Die Schaltfläche hebt lokale Fehlerpausen für die gespeicherten Ortsdienste auf. Bereits fehlgeschlagene Positionen bei Bedarf über **Fehler erneut versuchen** anstoßen.
- **Lokale POI-Pausen zurücksetzen**: lokale Fehlerpause beenden und vorgemerkte Gebiete wieder zulassen. Das Tageskontingent bleibt bestehen.
- **Tageskontingent erneut freigeben**: nur bei ausgeschöpftem lokalem Limit. Nach Bestätigung steht das eingestellte Kontingent erneut zur Verfügung (Standard: 100 Abfragen). Die Tagesstatistik einschließlich der bisherigen Versuche bleibt erhalten.

Die Aktionen wirken sofort und werden protokolliert. Mindestabstände, vom Anbieter gesetzte Wartezeiten und nicht eindeutig zuordenbare Altfristen bleiben wirksam.

## Suche für einen einzelnen Track wiederholen

Zuerst die gewünschten Einstellungen speichern. In der Karte oder Liste den Track wählen und **Orts- und POI-Daten aktualisieren** unter dem GPX-Download öffnen. Der Abschnitt ist standardmäßig zugeklappt. Fortschritt, Pausen und Fehler manueller Aufträge bleiben in der Überschrift sichtbar.

- **Orte neu suchen** fragt Start und Ziel sowie, falls aktiviert, Zwischenorte im gespeicherten Abstand erneut ab. Identische gerundete Punkte zählen einmal. Manuelle Ortskorrekturen behalten Vorrang; automatische Werte sind beim Bearbeiten als Platzhalter sichtbar, wenn das Korrekturfeld leer ist.
- **POIs neu suchen** lädt die betroffenen Gebiete neu und berechnet die Treffer mit den aktuellen Kategorieabständen. Auch bereits gespeicherte Gebiete verbrauchen dabei erneut Abfragen des Tageskontingents.

Der jeweilige Dienst muss aktiviert sein. Der Auftrag läuft im Hintergrund bevorzugt vor der regulären Warteschlange und bleibt beim Wechsel des Tracks erhalten. Die Anzeige zählt bearbeitete Positionen bzw. Gebiete, nicht Treffer. Pausen und Fehler erscheinen direkt am Track. Bei einem technischen Fehler bleiben bisherige Ergebnisse für den betroffenen Punkt oder das Gebiet erhalten. Eine erfolgreiche Antwort ohne Treffer kann alte Angaben ersetzen. Der Cache für gleiche Positionen und Gebiete wird gemeinsam genutzt. Für andere Tracks wird keine neue Abfrage gestartet.

Die letzte Auswertung steht unter den Schaltflächen. Die Freitextsuche bei Bedarf erneut ausführen. Beim Wechsel des Dienstes oder der zugehörigen Streckeneinstellungen werden zugehörige manuelle Aufträge verworfen.
