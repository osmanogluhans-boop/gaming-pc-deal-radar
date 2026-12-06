# Windows 10 – Suche mit einmalig gespeicherten Shopfiltern

Der automatische Klick auf **0% Finanzierung** hat nachweislich nicht funktioniert. Anstatt weitere unzuverlässige Klickversuche einzubauen, stellen wir die Suche **einmal manuell im sichtbaren Browser** ein und speichern ihre gefilterte Suchadresse.

## Einmalige Einrichtung

1. Im bisherigen Programm das schwarze Fenster aktivieren und mit **Strg + C** beenden.
2. Auf GitHub **Code → Download ZIP** wählen und die Dateien in einen neuen Ordner entpacken. In einem neuen Ordner zunächst **windows-einrichten.bat** ausführen. Wer nur aktualisiert, kann die drei Dateien `filter-einmal-einrichten.bat`, `filter_einmal_einrichten.py` und `local_browser.py` in den bisherigen Programmordner kopieren und muss Python nicht erneut einrichten.
3. **filter-einmal-einrichten.bat** doppelklicken.
4. Ein Chrome-Fenster öffnet zuerst **MediaMarkt**. Hier **DDR5** suchen, **0% Finanzierung** ankreuzen und **Preis aufsteigend** auswählen.
5. Zurück im schwarzen Fenster **Enter** drücken. Das Programm versucht die gefilterte Suchadresse zu überprüfen und sicher unter `local-data/shop-urls.json` zu speichern.
6. Das Gleiche für **Saturn** ausführen. Wenn die Bestätigung nicht gelingt, **nicht** so tun, als sei die Suche gefiltert: das Programm erklärt, was in der Adresse fehlt. Du kannst diesen Shop überspringen und uns einen Screenshot der sichtbaren Filter sowie die öffentliche URL zeigen.
7. Nach erfolgreicher Einrichtung **windows-starten.bat** doppelklicken. Das Programm ruft nur gespeicherte gefilterte Suchadressen auf und prüft mögliche Gaming-PCs.

## Was bereits funktioniert – und was nicht

- Die Cloud-Suche ist separat unter GitHub Actions eingerichtet und versucht andere öffentliche Händler zu prüfen.
- Der lokale Scanner prüft **nur** MediaMarkt und Saturn. Cyberport ist wegen Cloudflare gesperrt; notebooksbilliger wurde wegen ungültiger Adressen ausgesetzt.
- Der lokale Filter-Speichermechanismus ist noch **nicht an deinem Laptop getestet**. Nicht jeder Shop kodiert alle gesetzten Filter in der URL. Wenn die Filter nicht dauerhaft in der URL erhalten bleiben, ist dieser Weg nicht zuverlässig.
- Eine ausgewählte Shop-Checkbox beweist **keine** echte 0%-Finanzierung über mindestens 24 Monate für den konkreten Händlerartikel.
- **Automatische Telegram-Deal-Benachrichtigungen sind noch nicht aktiv.** Verkäufer, Lieferbarkeit, Gesamtpreis, individuelle Finanzierung und Wertvergleich können noch nicht sicher genug bestätigt werden.

## Sicherheit und Kosten

- Kein neuer Telegram-Token und keine Shop-Zugangsdaten erforderlich. Keine Käufe, Anmeldungen, Kreditanträge oder Umgehung von Sperrseiten.
- Daten bleiben im lokalen Ordner `local-data/`, der im öffentlichen Git-Repository ignoriert wird.
- Kostenloses Programm; Laptop benötigt Strom und muss eingeschaltet bleiben. Das Fünf-Minuten-Intervall ist ein Ziel, kein garantierter Takt.
- Bei einer Chrome-Warnung zu `--no-sandbox` diese Browserautomatisierung **nicht dauerhaft unbeaufsichtigt** laufen lassen, bis wir die Browser-Sicherheit geklärt haben.
