# Gaming-PC-Schnäppchen-Radar – zwei getrennte Programme

**Stand:** Technik-Grundgerüst eingerichtet. Nicht mit einem fertig verifizierten Kaufalarm verwechseln.

## Programm 1 – Windows 10, MediaMarkt und Saturn

Startdatei: `windows-starten.bat`. Sie öffnet das lokale `local_browser.py` mit Playwright und überwacht **ausschließlich MediaMarkt und Saturn**.

Ablauf:
1. `DDR5` suchen.
2. **Nur** den sichtbaren Filter `0% Finanzierung` auswählen.
3. **Preis aufsteigend** wählen, soweit das Shop-Menü die Option bereitstellt.
4. Prüfen, ob der Filter nach der Sortierung noch aktiv ist.
5. Sichtbare passende Gaming-PCs über ihre Produktseiten auf RTX-5070-Klasse oder besser, mindestens 32 GB DDR5, geeignete CPU und Produktpreis bis 2.000 € prüfen; Ergebnisse lokal in `local-data/candidates.json` speichern.
6. Etwa alle fünf Minuten wiederholen, solange Laptop und Browser laufen.

**Wichtig:** Die Filter-/Sortieraktion ist noch nicht auf diesem Laptop zuverlässig getestet. Die Preis- und Produkterkennung kann lückenhaft sein. Das Skript **verschickt noch keine echten Telegram-Deal-Nachrichten**, da die konkrete 0%-Finanzierung über mindestens 24 Monate, Verkäufer, Gesamtbetrag und Verfügbarkeit nicht automatisch ausreichend bestätigt werden.

[Schritt-für-Schritt-Anleitung Windows 10](WINDOWS-ANLEITUNG.md)

## Programm 2 – GitHub-Cloud, übrige Händler

Der aktive Workflow `.github/workflows/radar.yml` startet `radar.py` gemäß einem **ungefähren** Fünf-Minuten-Zeitplan. GitHub garantiert nicht, dass die Ausführung pünktlich stattfindet.

Aktive öffentliche Suchquellen: **Alternate, Amazon.de, CSL, MIFCOM, Dubaro, Memory PC**. **Cyberport** hat zusätzlich einen separaten, vom Nutzer fertig gefilterten Link: höchstens eine Listenabfrage je 15 Minuten, Produktseiten nur bei neuen oder geänderten Trefferkarten (maximal drei je Prüfung), 6 Stunden Pause nach 403/429. Die Ergebnisse sind nur Kandidaten; direkte Shopseiten können ebenfalls unzugänglich sein.

**Noch nicht zuverlässig erreichbar:** Cyberport war zuvor durch Cloudflare gesperrt; auch der neue sparsame Abfrageweg kann wieder blockiert werden. **notebooksbilliger** wird jetzt über den vom Nutzer übermittelten `/produkte/gaming`-Link höchstens alle 15 Minuten geprüft; neue oder veränderte Desktop-Angebote werden begrenzt auf drei Produktseiten pro Durchlauf untersucht. Dieser Link enthält auch Notebooks, RTX 5060 und RAM ab 28 GB – diese Artikel werden durch die nachgelagerte Prüfung ausgeschlossen. Es ist nicht bestätigt, dass die Seite aus GitHub Actions abrufbar ist. Keine Sperrumgehung. MediaMarkt und Saturn fehlen absichtlich in diesem Cloud-Skript, da deren direkte Anfragen vorher mit 403 verweigert wurden; sie liegen im Windows-Programm.

Cloud-Suche speichert Ergebnisdaten in `state.json`, ohne sie als bestätigte Finanzierung zu behandeln. Marktpreisvergleiche mit konkret lieferbaren Einzelkomponenten, über 2.000 € liegende Ausnahmedeals und Händler-spezifische Finanzierungsnachweise müssen noch implementiert werden.


**Caseking:** Der vom Nutzer vorgegebene Link zur ersten Seite `/pc-systeme` mit RTX 5070/5070 Ti/5080/5090 oder RX 9070 XT, DDR5 und `Price Ascending` ist fest eingebaut. Die Cloud prüft die Liste höchstens alle 15 Minuten und bis zu drei neue/geänderte Produktseiten pro Durchlauf; nach HTTP 403/429 pausiert sie sechs Stunden. Mindestgröße 32 GB RAM und echte 0%-Finanzierung über mindestens 24 Monate sind **nicht** durch die URL gefiltert und müssen auf der Produktseite bestätigt werden. Die Erkennung der Caseking-Produktkarten und die Cloud-Erreichbarkeit sind noch nicht live bestätigt.

## Telegram

Der separate Test-Workflow `.github/workflows/telegram-test.yml` wurde erfolgreich verwendet. Die GitHub-Secrets `TELEGRAM_BOT_TOKEN` und `TELEGRAM_CHAT_ID` sind nur dem GitHub-Workflow zugänglich, **nicht automatisch dem Laptop**. Die lokale Datei `local-data/telegram.json` wird nicht benötigt und sollte nicht erstellt werden, solange es keine geprüfte lokale Benachrichtigung gibt.

**Aktuell kein automatischer Kaufalarm**. Das gilt für beide Scanner und verhindert falsche Meldungen über verzinste Finanzierungen. Vor Freigabe müssen Verkäufer, Lagerstatus, effektiver Jahreszins = 0 %, Laufzeit mindestens 24 Monate, Gesamtbetrag einschließlich Kosten und Preis-Leistungs-Vergleich je Produkt bestätigt werden.

## Aktualisieren ohne Neuinstallation

Bei laufendem Windows-Scanner: schwarzes Fenster aktivieren, `Strg+C`, danach nur die neue `local_browser.py` in den bestehenden Installationsordner kopieren und `windows-starten.bat` erneut ausführen. Die bestehende Python-Umgebung bleibt gültig; eine erneute Einrichtung ist nur bei einer vollständig neu entpackten ZIP in einem anderen Ordner nötig.

## Kosten und Schutz

Zielbudget 0 €. Es werden keine TinyFish-Monitore gestartet. GitHub Actions unterliegt Limits, der Laptop verursacht Stromverbrauch. Browser darf nicht schlafen. Keine Käufe, Kreditvorgänge, privaten Account-Logins oder Anti-Bot-Umgehung. Das sichtbare Chrome kann durch die Automatisierung eine `--no-sandbox`-Warnung anzeigen: Nicht dauerhaft unbeaufsichtigt laufen lassen, solange die sichere Browserkonfiguration nicht geklärt ist. Repository ist öffentlich: **niemals Zugangstoken oder lokale Browserprofile hochladen**.

[GitHub Actions ansehen](https://github.com/osmanogluhans-boop/gaming-pc-deal-radar/actions)
