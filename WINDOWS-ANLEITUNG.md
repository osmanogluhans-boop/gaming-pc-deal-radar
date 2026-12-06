# Windows 10 – Lokale Browserüberwachung

Diese Variante läuft auf **deinem Laptop** mit einem **sichtbaren Chrome-Fenster**. Sie ersetzt nicht die GitHub-Cloudsuche, sondern ergänzt sie insbesondere bei MediaMarkt, Saturn, Cyberport und notebooksbilliger.

## Einrichtung (ohne Programmieren)

1. Auf GitHub oben **Code → Download ZIP** wählen, die ZIP-Datei im Explorer **Alle extrahieren**.
2. **Python 3** von der offiziellen Website [python.org/downloads/windows](https://www.python.org/downloads/windows/) installieren, falls noch nicht vorhanden. Beim Installieren ggf. **Add Python to PATH** aktivieren. Vorhandenes Chrome wird automatisch bevorzugt.
3. Im entpackten Ordner `windows-einrichten.bat` doppelklicken. Dadurch wird eine eigene Python-Umgebung und der kostenlose Browser-Treiber Playwright installiert.
4. Danach `windows-starten.bat` doppelklicken. Ein Browserfenster öffnet sich und besucht nacheinander die vier wichtigen Händler-Suchseiten.
5. Das schwarze Fenster und den Laptop **offen und wach** lassen. Unter Windows 10 in **Einstellungen → System → Netzbetrieb und Energiesparen** den Standby am Netzbetrieb geeignet einstellen. Bildschirm darf ausgehen, der Laptop darf nicht schlafen.
6. Bei Bedarf `Strg+C` im schwarzen Fenster zum Beenden.

**Wichtig:** Das Skript arbeitet nur mit öffentlichen Seiten. Keine Umgehung von Captchas, Login-Schranken oder Zugriffssperren. Wenn ein Händler auch im sichtbaren Browser blockiert, wird das protokolliert und nicht erzwungen.

## Wo sehe ich die Ergebnisse?

Unter `local-data/candidates.json` stehen *mögliche* Produktlinks; unter `local-data/browser-monitor.log` stehen die Prüfungsergebnisse und eventuelle Zugriffsfehler. Es handelt sich **nicht** um bestätigte Schnäppchen. Der aktuelle Stand bestätigt weder produktbezogene Verfügbarkeit noch Gesamtpreis und Finanzierung.

**Keine Telegram-Deal-Nachrichten:** Das Skript verschickt aus Sicherheitsgründen keine unbestätigten Angebote. Die bereits eingerichtete Telegram-Testverbindung in GitHub bleibt unverändert. Echte Kaufalarme dürfen erst erfolgen, wenn 0 % effektiver Jahreszins für mindestens 24 Monate samt Gesamtkosten für das Produkt nachweisbar sind.

## Kosten, Grenzen und Datenschutz

- Die verwendeten Programme sind kostenlos. Stromverbrauch des Laptops fällt an.
- Fünf Minuten sind das **Zielintervall**, solange Windows und Browser laufen. Jede Abfrage dauert Zeit; Sleep oder Händlerlimits können Lücken verursachen.
- Die lokale Browser-Umgebung legt ihre Daten unter `local-data/` ab. Dort können auch lokale Browserdaten gespeichert sein. Diesen Ordner **niemals ins öffentliche GitHub-Repository hochladen**.
- **Kein Telegram-Token und keine Amazon-Passwörter** in Dateien des Repositories kopieren.
- Hier ist keine Fernsteuerung oder Ferninstallation auf deinem Laptop möglich. Du musst die beiden BAT-Dateien einmal selbst ausführen.

## Fehlersuche

- Meldung "Python wurde nicht gefunden": Offizielles Python installieren und danach Setup erneut starten.
- Chrome startet nicht: Das Skript versucht automatisch den mitinstallierten Chromium-Browser.
- Händlerseite zeigt Zugangsschutz: Nicht umgehen; alternative erlaubte Datenquellen nötig.
- Nur leere Kandidatenliste: Der Test allein beweist keine vollständige Händlerabdeckung. Logdatei prüfen.

## Preissortierung / weitere Suchseiten

Das lokale Skript fordert für MediaMarkt und Saturn `sort=currentprice+asc` an (**günstigste Preise zuerst**). Ob der Shop den Parameter annimmt, muss im sichtbaren Browser geprüft werden; der Monitor behauptet keine bestätigte Sortierung. Pro Shop werden höchstens zwei öffentlich verlinkte Ergebnisseiten gelesen, falls ein eindeutiger „Weiter“-Link angeboten wird. Die Kandidatenliste ist weiterhin **kein bestätigter Marktpreisvergleich** und die Finanzierungsprüfung ist nicht implementiert. Cyberport bleibt nach der Cloudflare-Sperre pausiert; notebooksbilliger bleibt wegen fehlerhafter URLs pausiert. Das Skript stoppt zusätzliche Abrufe bei erkannten Sperrseiten.

Bei bereits installierter Umgebung genügt es, die aktualisierte Datei `local_browser.py` zu ersetzen und danach `windows-starten.bat` erneut auszuführen. `windows-einrichten.bat` muss dafür nicht erneut ausgeführt werden.

## Aktualisierung Dezember 2026: gezielte Händlerfilter

Die lokale Suche verwendet jetzt **`ddr5`** statt `gaming pc rtx 5070` für MediaMarkt und Saturn. Sie fordert **Preis aufsteigend** an und versucht den in der Seitenleiste sichtbaren **0%-Finanzierung-Checkboxfilter** sowie die Checkboxen für RTX 5070/5070 Ti/5080/5090 und RX 9070/9070 XT zu aktivieren. Sind Checkboxen nicht verfügbar oder werden nicht bestätigt, wird das im Log festgehalten. Ob die Händler die GPU-Mehrfachauswahl unterstützen, ist noch nicht live getestet. Auch ein aktivierter 0%-Filter ist **kein Beweis** für eine echte 0%-Finanzierung über mindestens 24 Monate beim konkreten PC.

Die RTX 4070 ist bewusst nicht als Mindest-GPU übernommen, weil der ursprüngliche Suchauftrag RTX-5070-Leistung oder besser voraussetzt. Keine automatischen Kaufalarme ohne ausreichende Finanzierungsprüfung.
