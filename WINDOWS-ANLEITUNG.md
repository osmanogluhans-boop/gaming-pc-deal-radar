# Windows 10 – fertige Händler-Suchlinks

## MediaMarkt ist eingerichtet

Der vom Nutzer manuell zusammengestellte MediaMarkt-Link ist jetzt direkt im Scanner gespeichert. Er enthält:
- Suche `ddr5`
- Grafikkartenfilter RTX 5070 / 5070 Ti / 5080 / 5090
- Kampagnenfilter `0% Finanzierung`
- `sort=currentprice+asc` (Preis aufsteigend)

Du musst für MediaMarkt die Filter **nicht erneut anklicken** und **nicht** das Programm `filter-einmal-einrichten.bat` ausführen.

## Saturn steht noch aus

Bitte einen separat manuell gefilterten Saturn-Link senden. Bis dahin bleibt Saturn im lokalen Skript übersprungen (sofern kein bereits gespeicherter gültiger Saturn-Link vorhanden ist).

## Aktualisierung auf dem Windows-10-Laptop

1. Im laufenden schwarzen Fenster `Strg+C` drücken.
2. Nur die aktuelle `local_browser.py` aus GitHub herunterladen und im bisherigen Installationsordner ersetzen. Die vorhandene Datei `filter_einmal_einrichten.py` muss im Ordner bleiben, weil sie vom lokalen Scanner zur URL-Kontrolle verwendet wird.
3. `windows-starten.bat` doppelklicken. Eine neue Einrichtung ist im bisherigen Ordner nicht nötig.
4. Prüfen, ob die Ergebnisse tatsächlich die gesetzten Shopfilter enthalten. Händler können die Filter im Laufe der Zeit verändern.

**Noch kein geprüfter Deal-Alarm:** Das Skript kann mögliche Geräte und Preise sammeln, aber die konkrete produktbezogene Verfügbarkeit, vollständigen Kosten, Verkäufer und echte 0%-Finanzierung über mindestens 24 Monate noch nicht durchgehend sicher bestätigen. Deshalb sind automatische Telegram-Deal-Nachrichten weiterhin deaktiviert.

**Cloud:** Das getrennte GitHub-Suchprogramm bleibt unverändert. Cyberport ist wegen Cloudflare-Sperre pausiert und notebooksbilliger wegen fehlerhafter Suchadressen.

**Sicherheit:** Das sichtbare Chrome kann eine `--no-sandbox`-Warnung anzeigen; diesen automatisierten Browser vorerst nicht dauerhaft unbeaufsichtigt lassen, bis eine sichere Startkonfiguration getestet ist. Keine Zugangsdaten veröffentlichen, keine Händler-Sperren umgehen.