# Gaming-PC Deal Radar

Kostenloses, vorsichtiges Recherche-/Monitoring-Grundgerüst für Fertig-Gaming-PCs.

## Stand
- Ein geplanter GitHub-Actions-Workflow läuft laut Zeitplan alle fünf Minuten **best effort** (GitHub darf geplante Läufe verzögern oder auslassen).
- Das Python-Programm versucht öffentliche Händler-Suchseiten zu lesen, erkennt mögliche PCs mit RTX 5070 / 5070 Ti / 5080 / 5090 oder RX 9070 / 9070 XT, 32+ GB DDR5 und geeigneter CPU, und hält Kandidaten in `state.json` fest.
- Es sendet **derzeit absichtlich keine Kauf-Benachrichtigungen**. Die produktbezogene Verfügbarkeit, der vollständige Preis, die Bonitäts-/Kontoabhängigkeit sowie echte 0%-Finanzierung über mindestens 24 Monate können aus allgemeinen Shop-Bannern und Suchergebnisseiten nicht ausreichend sicher bestätigt werden. Technisch wird `verified_financing: false` gesetzt. Es wäre irreführend, ungeprüfte Angebote als bestätigte Deals zu verschicken.
- Händler können automatisierte Zugriffe blockieren oder Inhalte erst per JavaScript anzeigen. Diese Version umgeht keine Zugangssperren, CAPTCHAs oder Logins.
- Preisvergleiche mit real lieferbaren Komponenten und eine zusätzliche Prüfung besonderer Angebote bis 2100 € sind noch nicht implementiert.
- Keine Käufe, Kreditabschlüsse oder Zugriff auf Amazon-/Kundenkonten.

## Telegram sicher einrichten
1. [Repository Actions Secrets](https://github.com/osmanogluhans-boop/gaming-pc-deal-radar/settings/secrets/actions) öffnen.
2. Unter **New repository secret** den Namen `TELEGRAM_BOT_TOKEN` erstellen. Als **Value** ausschließlich den erneuerten Token einfügen. Niemals im Code, README, Chat oder Issue speichern.
3. Dem Bot `/start` senden. Die eigene Telegram-`chat_id` über eine sichere Methode ermitteln und als zweites Secret `TELEGRAM_CHAT_ID` speichern. Eine Telefonnummer ist nicht nötig.
4. Über [Actions](https://github.com/osmanogluhans-boop/gaming-pc-deal-radar/actions) prüfen, ob der Workflow aktiv ist, und ggf. manuell ausführen. Die Secrets allein lösen bewusst keine Testnachricht aus.

## Kosten / Grenzen
Öffentliche Repositories können GitHub-hosted Standard-Runner nach den geltenden GitHub-Freikontingenten kostenlos einsetzen. Preisgrenzen, Drosselung und Nutzungsbedingungen sind zu beachten. Fünf-Minuten-Abfragen sind nicht garantiert; Fehler und Zugriffsblockaden werden protokolliert. Keine laufenden kostenpflichtigen TinyFish-Monitore.

## Nächste Ausbaustufe
Ein auf Händler-/Produktseite bezogener Nachweis für Laufzeit, 0% effektiven Jahreszins und Gesamtpreis muss vor einer automatischen Benachrichtigung strukturiert validiert werden. Dazu sind pro Händler verlässliche Quellen und Tests nötig. Für personalisierte Amazon-Ratenangebote ist eine automatische Bestätigung ohne Kontozugriff nicht möglich.

## Lokaler Windows-10-Browsermonitor

Für die vier besonders wichtigen Händler steht jetzt eine kostenlose Windows-Variante bereit: **[Windows-Installationsanleitung](WINDOWS-ANLEITUNG.md)**. GitHub **Code → Download ZIP**, entpacken, `windows-einrichten.bat` und danach `windows-starten.bat` ausführen. Läuft nur bei eingeschaltetem und wachem Laptop. Die lokale Variante sammelt zunächst Kandidaten und **sendet keine unbestätigten Telegram-Schnäppchenmeldungen**.
