# Windows 10 – letzter Einrichtungsschritt

**MediaMarkt und Saturn sind mit den von dir fertig eingestellten URLs schon eingebaut.** Du musst in den Shops nichts erneut anklicken und keine alte Filter-Einrichtung verwenden.

## Wenn das Radar bereits auf deinem Laptop installiert ist

1. Im bisherigen schwarzen Fenster **Strg + C** drücken, damit das alte Programm stoppt.
2. [Neue Datei `local_browser.py` herunterladen](https://raw.githubusercontent.com/osmanogluhans-boop/gaming-pc-deal-radar/main/local_browser.py) und im **bestehenden Programmordner** die alte `local_browser.py` ersetzen.
3. `windows-starten.bat` doppelklicken. Das sichtbare Chrome-Fenster sollte zuerst die gefilterte MediaMarkt-Suche und danach die gefilterte Saturn-Suche öffnen.

**Keine Neuinstallation und kein weiteres Einrichtungsprogramm.**

## Falls du ganz neu beginnst

1. [Projekt-ZIP herunterladen](https://github.com/osmanogluhans-boop/gaming-pc-deal-radar/archive/refs/heads/main.zip), herunterladen und vollständig entpacken.
2. `windows-einrichten.bat` einmal doppelklicken und die Python-/Chromium-Installation abschließen.
3. `windows-starten.bat` doppelklicken.

## Was du im schwarzen Fenster sehen solltest

- Logmeldungen mit `MediaMarkt: ... PC-Links` und `Saturn: ... PC-Links`.
- Wenn ein Händler seinen Link verändert und die Filter nicht mehr erkennbar sind: entsprechende Warnung und Screenshot unter `local-data/filter-debug-<händler>.png`.
- Produktkandidaten: `local-data/candidates.json`, Protokoll: `local-data/browser-monitor.log`.
- Wiederholte Prüfung ungefähr alle fünf Minuten. Das Programm untersucht nur **bis zu fünf neue oder veränderte Produktseiten** pro Händler und Runde; nicht auf jeder Runde dieselben Artikel.

## Wichtige Einschränkungen

- Das Shop-Häkchen bei `0% Finanzierung` ist **noch kein Nachweis** für eine gültige Finanzierung mit 0 % effektivem Jahreszins, mindestens 24 Monaten und ohne Zusatzgebühren beim einzelnen Artikel.
- Es gibt **noch keinen automatischen Telegram-Schnäppchenalarm**. Der Bot wurde zwar getestet, aber die Prüfung echter Finanzierungskonditionen ist noch nicht zuverlässig.
- Die Cloud-Überwachung mit Cyberport und notebooksbilliger braucht keine Windows-Installation, doch Cyberport war zuletzt blockiert und notebooksbilliger lieferte HTTP 404.
- Der neue Browserstart fordert mit `chromium_sandbox=True` ausdrücklich die Chrome-Sandbox an. **Falls Chrome nicht sicher startet, stoppt das Radar**, statt auf einen ungeschützten Browser auszuweichen. Prüfe, ob die bisherige `--no-sandbox`-Warnung verschwunden ist. Bei Startfehler bitte eine Fehlermeldung/Screenshot teilen; Sandbox nicht deaktivieren. Laptop und Browser dürfen für den lokalen Scanner nicht schlafen.
- Keine Shop-Logins, Käufe oder Kreditanträge durch den Scanner.

[GitHub Actions – Cloudstatus](https://github.com/osmanogluhans-boop/gaming-pc-deal-radar/actions)
