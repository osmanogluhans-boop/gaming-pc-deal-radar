# Windows 10: einfacher DDR5-Schnäppchen-Scanner

## Genau das macht die aktuelle lokale Version
1. Öffnet MediaMarkt und Saturn mit **Suchbegriff DDR5**, Sortierung **Preis aufsteigend**.
2. Klickt **nur** den sichtbaren Filter **0% Finanzierung** an.
3. Liest die angezeigten PC-Links, öffnet mögliche Produkte und prüft auf RTX 5070/5070 Ti/5080/5090 oder RX 9070/9070 XT, mindestens 32 GB DDR5, Gaming-CPU und Produktpreis bis 2.000 Euro.
4. Schreibt potenzielle Treffer in `local-data/candidates.json` und einen Prüfbericht in `local-data/browser-monitor.log`.
5. Wiederholt die Prüfung ungefähr alle fünf Minuten, solange der Laptop läuft und nicht schläft.

**Einschränkung:** Eine Shop-Checkbox „0% Finanzierung“ beweist nicht, dass der konkrete Artikel 0% effektiven Jahreszins über mindestens 24 Monate bei diesem Verkäufer bietet. Die aktuelle Version prüft zwar Preisdaten und sucht Hinweise auf Konditionen auf Produktseiten, kann sie aber noch nicht hinreichend sicher bestätigen. **Deshalb werden noch keine automatischen Telegram-Deal-Nachrichten verschickt.** Wir sollen keine vermeintlich passenden Angebote melden, die im Checkout doch Zinsen oder andere Kosten haben.

Cyberport bleibt wegen der Cloudflare-Sperre pausiert; notebooksbilliger wegen nicht funktionierender Adressen.

## Installation und Aktualisierung
- Auf [GitHub](https://github.com/osmanogluhans-boop/gaming-pc-deal-radar) **Code → Download ZIP** wählen, ZIP **Alle extrahieren**.
- Falls Python fehlt, von [python.org/downloads/windows](https://www.python.org/downloads/windows/) installieren.
- Bei neuer ZIP in neuem Ordner: zuerst `windows-einrichten.bat`, danach `windows-starten.bat` ausführen.
- Bei bestehender Installation: ausschließlich `local_browser.py` austauschen, dann `windows-starten.bat`.
- Mit `Strg+C` im schwarzen Fenster beenden.

## Sicherheit
- Der Browser wird sichtbar gesteuert. Keine CAPTCHA-Umgehung, keine Anmeldung, keine Käufe und keine Finanzierung beantragen.
- `local-data/` ist per `.gitignore` von Git ausgenommen. Niemals Token oder private Browserdateien ins öffentliche GitHub-Repository hochladen.
- Chrome kann die Warnung `--no-sandbox` anzeigen. Diese Version daher nicht dauerhaft unbeaufsichtigt laufen lassen, bis der sichere Browserstart geklärt ist.
- Geplante fünf Minuten sind nicht garantiert; Seitenabrufe können scheitern, Suchergebnisse ändern sich.
