# Gaming-PC-Schnäppchen-Radar

Zwei getrennte Suchprogramme mit maximal 0 € zusätzlichem Dienstebudget. Das Projekt ist **ein Test-/Kandidatenradar**, noch kein fertiger Telegram-Dealalarm.

## 1. Windows: MediaMarkt und Saturn

`local_browser.py` benutzt die beiden **vom Nutzer fertig gefilterten URLs**. Keine interaktiven Grafikkarten-, Finanzierungs- oder Sortier-Klicks mehr. Enthalten sind:

- Suchbegriff `ddr5`
- RTX 5070 / 5070 Ti / 5080 / 5090
- Kampagnenfilter `0% Finanzierung`
- `sort=currentprice+asc`, also Preis aufsteigend

Der lokale Browser öffnet die Suchseite und speichert mögliche Gaming-PCs unter `local-data/candidates.json`. Er vergleicht Produktkarten mit dem vorherigen Durchlauf und öffnet **bis zu fünf neue oder geänderte Produktseiten** pro Prüfung, statt dieselben Detailseiten immer erneut zu öffnen. Prüfintervall etwa fünf Minuten, sofern der Laptop eingeschaltet ist und die Shops die Seite zugänglich machen.

**Wichtig:** Die gewählte 0%-Finanzierungsaktion belegt **nicht** 0% effektiven Jahreszins für den konkreten Artikel mit mindestens 24 Monaten Laufzeit. Dazu fehlen verlässliche Produktnachweise. **Telegram-Dealalarme sind deshalb deaktiviert.**

### Windows aktualisieren

Wer das Programm schon installiert hat: laufendes schwarzes Fenster mit `Strg+C` beenden, **nur `local_browser.py` aktualisieren**, danach `windows-starten.bat` starten. **Keine Neuinstallation und kein Filter-Einrichtungsprogramm.**

Wer es **neu** einrichtet: [Repository als ZIP herunterladen](https://github.com/osmanogluhans-boop/gaming-pc-deal-radar/archive/refs/heads/main.zip), entpacken, `windows-einrichten.bat` einmal starten, anschließend `windows-starten.bat`.

[Ausführliche Windows-Anleitung](WINDOWS-ANLEITUNG.md)

## 2. GitHub-Cloud: weitere Shops

`.github/workflows/radar.yml` führt `radar.py` nach geplantem Fünf-Minuten-Takt **best effort** aus, ohne den Laptop. Die Regel ist nicht minutengenau garantiert.

- Öffentliche Händlersuchen: Alternate, Amazon.de, CSL, MIFCOM, Dubaro, Memory PC. Produktfunde auf diesen Seiten sind **nicht garantiert**.
- Cyberport: vom Nutzer gefilterter URL; höchstens alle 15 Minuten eine Listenabfrage, dann bis zu drei neue/geänderte Produktseiten pro Prüfung. **Tatsächlicher Cloud-Scan vom 6.12.2026: Zugang blockiert.** Nach HTTP 403/429 sechs Stunden Pause. Keine Umgehung.
- notebooksbilliger: vom Nutzer gefilterter URL mit RTX-5060- und Notebook-Treffern; für die Produktprüfung werden nur Desktop-PCs der RTX-5070-Klasse oder besser und 32+ GB DDR5 akzeptiert. **Tatsächlicher Cloud-Scan vom 6.12.2026: HTTP 404**. Nach 404 pausiert der Händler für 24 Stunden; eine funktionierende URL muss noch bestätigt werden.
- **Caseking entfernt**, weil die gewünschte 0%-Finanzierung nicht angeboten wird.

Mögliche Ergebnisse und Statusmeldungen sind in `state.json` gespeichert. Dies sind technische Zustände und keine Bestätigung von Finanzierungsangeboten.

[Cloud-Läufe prüfen](https://github.com/osmanogluhans-boop/gaming-pc-deal-radar/actions)

## Telegram und Kaufkriterien

Der Testworkflow `Telegram-Verbindung testen` wurde bereits erfolgreich ausgeführt. GitHub-Secrets `TELEGRAM_BOT_TOKEN` und `TELEGRAM_CHAT_ID` sind gespeichert, ohne dass sie im öffentlichen Repository stehen. Auf dem Windows-Laptop müssen keine Bot-Zugangsdaten eingerichtet werden.

**Automatische Kaufmeldungen sind aktuell bewusst nicht freigegeben.** Ein Angebot muss neben dem Preis die Produktdaten (RTX 5070/RX 9070 oder besser, 32+ GB DDR5, taugliche CPU), Verkäufer, Verfügbarkeit, Gebühren und produktbezogene echte 0%-Finanzierung über mindestens 24 Monate erfüllen. Gewünschter Preis maximal 2.000 €, außergewöhnliche Deals bis 2.100 € müssten gesondert beurteilt werden.

Ein bloßer Filter `0% Finanzierung` oder ein Shop-Banner belegt diese Bedingungen nicht. Ein bestätigter Telegram-Test beweist nur, dass Nachrichten grundsätzlich zugestellt werden können.

## Kosten, Datenschutz und Sicherheit

Keine kostenpflichtigen Monitorservices, kein Login in Händlerkonten, keine Kreditanträge, keine Käufe, keine CAPTCHA-Umgehung. Kostenfreie GitHub-Workflows unterliegen GitHub-Limits. Das lokale Skript fordert jetzt `chromium_sandbox=True` und beendet sich, wenn Chrome damit nicht starten kann. Ob es auf dem Windows-Laptop funktioniert und die Warnung verschwindet, muss vor Ort geprüft werden. Keine Sandbox-Abschaltung als Ausweichlösung. `local-data/` und `.venv/` dürfen nicht ins öffentliche Repository hochgeladen werden.
