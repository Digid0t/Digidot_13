# Digidot_13
Dein Alter Beamer will nicht mehr.keine teiber und nix, dann muss eine Lösung her.
# Acer C110 (QWV1101) Pico-Beamer als Live-Display unter Windows / Linux / macOS

Macht aus dem alten **Acer C110 USB-Pico-DLP-Beamer** wieder ein
funktionsfähiges Anzeigegerät, das den **Hauptmonitor live spiegelt** —
ganz ohne die seit Windows 8 nicht mehr funktionierende Acer-DisplayMate-Software.

Implementierung in **purem Python**, ~430 Zeilen Code. Das gesamte
USB-Wire-Protokoll des Actions-Micro-AM7212P-Chips ist nach Python
portiert. Kein C-Compiler, kein MSYS2, keine externen Binaries
(außer Zadig zum **einmaligen** Treiber-Setup auf Windows).

---

## Inhaltsverzeichnis

1. [Was ist das genau?](#was-ist-das-genau)
2. [Was du brauchst (Voraussetzungen)](#was-du-brauchst-voraussetzungen)
3. [Wie es funktioniert (für Laien erklärt)](#wie-es-funktioniert-für-laien-erklärt)
4. [Setup Windows — Schritt für Schritt](#setup-windows--schritt-für-schritt)
5. [Setup Linux — Schritt für Schritt](#setup-linux--schritt-für-schritt)
6. [Setup macOS — Schritt für Schritt](#setup-macos--schritt-für-schritt)
7. [Tägliche Verwendung](#tägliche-verwendung)
8. [Optionen / Befehlszeilen-Argumente](#optionen--befehlszeilen-argumente)
9. [Troubleshooting](#troubleshooting)
10. [Technische Details (für Interessierte)](#technische-details-für-interessierte)
11. [Die Geschichte: wie diese Lösung entstanden ist](#die-geschichte-wie-diese-lösung-entstanden-ist)
12. [Lizenz, Danksagung, Quellen](#lizenz-danksagung-quellen)

---

## Was ist das genau?

Der **Acer C110** (Modellnummer auf dem Aufkleber: **QWV1101**) ist ein
kleiner USB-Beamer von 2010/2011. Er hat **keinen HDMI- oder VGA-Eingang**.
Die einzige Verbindung zum PC ist ein USB-Kabel. Damit unterscheidet er
sich von „normalen" Beamern: Er braucht eine **Software** auf dem PC, die
Bildschirminhalte in kleine Bildchen zerlegt, komprimiert und über USB
zum Beamer schickt.

Diese Software hieß ursprünglich **Acer DisplayMate** und lag dem Beamer
auf einer CD bei. Sie funktioniert seit **Windows 8 nicht mehr**, weil sie
auf einer Treiber-Schnittstelle („Mirror Driver") aufgebaut war, die
Microsoft entfernt hat. Wenn du die CD verloren hast und Windows 10/11
nutzt, ist der Beamer nutzlos — bis jetzt.

**`beamer.py`** ist eine selbstgebaute Software, die das Acer-DisplayMate
ersetzt und unter Windows 10, Windows 11, Linux und macOS läuft.

### Was sie macht

- Erkennt den Beamer am USB-Bus
- Schaltet ihn vom internen „Setup-Modus" (zeigt nur das Demobild) in
  den **Display-Modus** um (sendet einen speziellen USB-Befehl, der
  von der Hersteller-Firmware verstanden wird)
- Macht **30 Mal pro Sekunde einen Schnappschuss deines Hauptbildschirms**,
  packt ihn als JPEG ein, und schickt ihn an den Beamer
- Läuft solange, bis du sie mit `Strg+C` beendest

Das Ergebnis: dein Bildschirm wird **live an die Wand geworfen**. Mausbewegung,
Fenster, Videos — alles wird mit ~7–10 Bildern pro Sekunde übertragen.
Das ist genug für Folien-Präsentationen, Code-Reviews oder Webseiten.
Für schnelle 3D-Spiele oder ruckelfreie Filme reicht es nicht.

---

## Was du brauchst (Voraussetzungen)

### Hardware

- **Acer C110 Pico-Beamer** mit USB-Kabel (Original-Y-Kabel mit zwei
  USB-Steckern ist optimal — siehe Helligkeits-Sektion)
- **PC mit Windows 10/11**, **Linux** oder **macOS**
- Mindestens **einen freien USB-Anschluss** am PC (zwei sind besser für
  volle Helligkeit — der Beamer zieht bei voller Lampe ~1.0 A, was viele
  Standard-USB-Ports schon ausreizt)

### Software

- **Python 3.10 oder neuer**
  (auf Windows: [python.org](https://www.python.org/downloads/),
  Häkchen „Add Python to PATH" während der Installation setzen)
- Die folgenden Python-Pakete (Setup-Befehl unten):
  - `pyusb` — spricht mit USB-Geräten
  - `libusb-package` — liefert die Windows-DLL für USB-Zugriff
  - `mss` — macht Bildschirm-Schnappschüsse (Windows + Linux + macOS)
  - `Pillow` — komprimiert Bilder zu JPEG
- **Zadig** (nur Windows, einmalig) — vertauscht den Standard-Microsoft-Treiber
  durch einen libusb-kompatiblen. Liegt als `zadig.exe` im Projektordner.

---

## Wie es funktioniert (für Laien erklärt)

Damit du verstehst, was beim Klicken passiert (und warum manche
Schritte beim ersten Mal nötig sind):

### Der Beamer hat zwei „Persönlichkeiten"

Wenn du den C110 einsteckst, meldet er sich beim PC zunächst als
**USB-Speicher** (eine virtuelle CD-ROM, auf der die Acer-DisplayMate-Setup-Datei
lag — das nennt man „ZeroCD"). Erst wenn der PC ihm einen
**bestimmten Geheim-Befehl** schickt, wechselt er in den **Display-Modus**
und nimmt dann Bilder entgegen.

Diesen Wechsel nennt man **Modeswitch**. Mein Skript macht das automatisch.

### Der Treiber-Schritt (nur Windows)

Windows weist beim Einstecken automatisch einen Standard-Treiber zu. Der
ist aber nur für „echte" USB-Sticks gedacht und blockiert den
Direktzugriff, den unser Skript braucht. **Zadig** ist ein kleines
Tool, das diesen Treiber durch **WinUSB** ersetzt — das ist auch ein
Microsoft-Treiber, aber einer, der direkten USB-Zugriff erlaubt.

Diesen Treiber-Tausch macht man **einmal pro USB-Modus** (`1101` und `c101`),
dann ist Ruhe. Linux und macOS brauchen das nicht — dort hat jedes Programm
mit den richtigen Rechten direkten Zugriff.

### Der eigentliche Stream

Sobald der Beamer im Display-Modus mit korrektem Treiber läuft, passiert
in einer Schleife immer das Gleiche:

1. **Schnappschuss machen** vom Hauptmonitor (Bibliothek `mss`,
   nutzt direkt Betriebssystem-API, sehr schnell)
2. **Skalieren** auf 800×480 Pixel (das ist die native Auflösung des
   Beamers — höher kann der Chip nicht)
3. **JPEG-komprimieren** (Bibliothek `Pillow`)
4. **Über USB schicken** mit einem 24-Byte-Header davor
   (Bibliothek `pyusb`)

Diese vier Schritte werden 8–15 Mal pro Sekunde ausgeführt. Daher Live-Spiegelung.

---

## Setup Windows — Schritt für Schritt

### Voraussetzung: Python installieren

Falls noch nicht da:

1. Browser öffnen, [python.org/downloads](https://www.python.org/downloads/)
   aufrufen
2. „Download Python 3.x.y" klicken (großer gelber Knopf)
3. Heruntergeladene `.exe` doppelklicken
4. **WICHTIG:** ganz unten Häkchen bei „**Add python.exe to PATH**" setzen,
   sonst funktioniert nichts
5. „Install Now" klicken, warten bis fertig, „Close"

### Schritt 1: Python-Pakete installieren

Eingabeaufforderung öffnen (Windows-Taste, „cmd" tippen, Enter), dann:

```
pip install pyusb libusb-package mss Pillow
```

Wenn das mit „pip ist kein interner oder externer Befehl" abbricht:
Python-Installation wiederholen und Häkchen „Add to PATH" setzen.

### Schritt 2: Beamer einstecken

USB-Kabel einstecken. Auf dem Beamer leuchtet eine LED, die Lampe
fährt hoch und zeigt das Demobild („Bitte Software installieren …").

Ein Popup mit **Acer-DisplayMate-Setup** könnte aufpoppen — **wegklicken,
ignorieren**. Das Skript ersetzt diese Software.

### Schritt 3: Zadig — Treiber für USB-ID `1DE1:1101`

1. Im Projektordner `zadig.exe` doppelklicken
2. **UAC-Sicherheitsabfrage** mit „Ja" bestätigen (Zadig braucht Admin-Rechte
   zum Treiber-Tausch)
3. In Zadig: Menü **`Options`** → Häkchen bei **„List All Devices"**
4. Im Dropdown ganz oben — **NICHT** nach Namen suchen, weil dutzende
   Einträge da sind. Stattdessen die Einträge durchklicken und unten
   links auf das **`USB ID`-Feld** schauen. Du suchst den Eintrag,
   bei dem dort **`1DE1`** und **`1101`** in den zwei kleinen Feldern stehen
5. Wenn gefunden: rechts daneben (großes Treiber-Feld) mit den kleinen
   Pfeiltasten **`WinUSB`** auswählen
6. Knopf **„Replace Driver"** klicken
7. Etwa 20 Sekunden warten — Erfolgsmeldung „Driver Installation: SUCCESS"

### Schritt 4: Beamer in Display-Modus bringen + Treiber für `1DE1:C101`

Eingabeaufforderung im Projektordner öffnen (Shift + Rechtsklick im
Explorer-Fenster → „PowerShell-Fenster hier öffnen" oder „Eingabeaufforderung
hier öffnen"). Dann:

```
python beamer.py
```

Das Skript schickt automatisch den Modeswitch — der Beamer wechselt
in den Display-Modus. Der Bildschirm geht ggf. **kurz schwarz** auf der
Wand (das ist normal — die Lampe wartet jetzt auf Bilddaten, statt das
Demo zu zeigen).

Im Geräte-Manager taucht jetzt ein Eintrag mit USB-ID **`1DE1:C101`**
auf — diesmal aber **mit gelbem Ausrufezeichen** (kein Treiber).

Das Skript wird ein paar Sekunden auf einen Treiber für C101 warten und
sich dann beenden. Mach den Zadig-Schritt erneut — diesmal für `C101`:

1. `zadig.exe` doppelklicken, UAC „Ja"
2. `Options` → „List All Devices"
3. Eintrag mit `USB ID` = `1DE1` `C101` suchen
   (jetzt einfach: es ist das einzige Gerät mit dem **gelben Ausrufezeichen**
   in der Liste, weil es noch keinen Treiber hat)
4. WinUSB einstellen → **„Install Driver"** klicken
5. ~20 Sek warten, SUCCESS

**Beide Treiber sind jetzt persistent in Windows registriert.** Ab jetzt
musst du Zadig nie wieder anfassen.

### Schritt 5: Mirror starten

Im Projektordner:

```
python beamer.py
```

Oder einfach **`BEAMER.bat`** doppelklicken.

Das Skript erkennt: Beamer ist auf `1101` mit WinUSB-Treiber → schickt
Modeswitch → öffnet `C101` (jetzt mit Treiber dank Schritt 4) → startet
Mirror.

**Schau auf die Wand**: dein Hauptmonitor wird gespiegelt.

Beenden mit **`Strg+C`** im Konsolenfenster.

---

## Setup Linux — Schritt für Schritt

(Anleitung für Debian / Ubuntu / Mint. Andere Distributionen analog,
nur Paket-Manager unterscheidet sich.)

### Schritt 1: System-Pakete installieren

Terminal öffnen:

```
sudo apt install python3 python3-pip libusb-1.0-0 usb-modeswitch
```

(`libusb-1.0-0` ist die System-Bibliothek; auf Linux ist sie ohnehin
meist schon da. `usb-modeswitch` ist nicht zwingend, aber das ist das
gängige Linux-Tool für genau solche Geräte und kann fallback dienen.)

### Schritt 2: Python-Pakete installieren

```
pip install --user pyusb libusb-package mss Pillow
```

(Auf neueren Distributionen wird `pip install` ohne `--user` blockiert,
weil das System-Python „extern verwaltet" ist. `--user` umgeht das,
indem es ins Home-Verzeichnis installiert. Alternativ: `python3 -m venv venv`
und in einer virtuellen Umgebung arbeiten.)

### Schritt 3: udev-Regel für non-root USB-Zugriff

Ohne diese Regel müsstest du `sudo python3 beamer.py` aufrufen, was
bei Bildschirm-Capture aber nicht klappt (der Capture läuft im X- oder
Wayland-User-Kontext). Daher: udev-Regel installieren.

Im Projektordner liegt schon eine vorgefertigte Regel unter
[`linux/99-am7xxx.rules`](linux/99-am7xxx.rules):

```
sudo cp linux/99-am7xxx.rules /etc/udev/rules.d/
sudo udevadm control --reload
sudo udevadm trigger
```

Falls du nicht in der Gruppe `plugdev` bist (sehr selten):

```
sudo usermod -aG plugdev "$USER"
```

Dann **abmelden und neu einloggen**, damit die Gruppe greift.

### Schritt 4: Beamer einstecken + ausprobieren

```
cd /pfad/zum/projekt
python3 beamer.py
```

Wenn der Beamer noch im Storage-Modus ist (`1de1:1101`), kümmert sich
**`usb_modeswitch`** automatisch um den Wechsel (durch die udev-Regel
getriggert) — falls nicht, macht es das Skript selbst per Bulk-Out.

### Wayland-Hinweis

`mss` greift unter Wayland (GNOME 41+, neuere Distributionen) **nicht
zuverlässig auf den Bildschirm zu**, weil Wayland die Capture-API absichtlich
abriegelt. Lösung:

- **Empfohlen:** einmalig auf X11 / Xorg umloggen. Auf der Anmeldemaske
  unten ein Zahnrad oder ähnliches Symbol, dort „Auf Xorg" oder „Xorg" wählen.
- **Oder:** `pipewire`-basiertes Capture (komplexer, distributionsabhängig).
  Wenn du das brauchst: in `linux/start_beamer.sh` ist ein Hinweis-Block.

### Schritt 5: Permanent loslegen

```
python3 beamer.py
```

Beenden mit `Strg+C`. Beim nächsten Start: nur den einen Befehl,
sonst nichts.

---

## Setup macOS — Schritt für Schritt

### Schritt 1: Homebrew + libusb

Falls nicht installiert: Terminal öffnen (Spotlight → „Terminal") und:

```
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

(Ein Mac-eigener Paketmanager — wird gebraucht, weil macOS keine USB-Bibliothek
mitbringt, die pyusb finden kann.)

Dann:

```
brew install libusb python
```

### Schritt 2: Python-Pakete

```
pip3 install --user pyusb libusb-package mss Pillow
```

### Schritt 3: Bildschirmaufzeichnungs-Berechtigung

Apple verlangt seit macOS 10.15 (Catalina), dass jede Anwendung explizit
die Erlaubnis bekommt, den Bildschirm aufzunehmen. Beim ersten Aufruf
von `beamer.py` taucht ein Popup auf:

> „Terminal" möchte den Bildschirm aufnehmen.

→ **„Systemeinstellungen öffnen"** klicken → in der Liste **„Terminal"**
(oder welches Programm `python3 beamer.py` startet) das Häkchen setzen
→ Terminal komplett beenden und neu öffnen.

### Schritt 4: USB-Berechtigung

Apple lässt USB-Direktzugriff per libusb ohne `sudo` zu, sofern keine
sensible Geräteklasse berührt wird. Der C110 fällt nicht darunter. Sollte
es trotzdem mit „Permission denied" abbrechen:

```
sudo python3 beamer.py
```

(In der Praxis ist `sudo` auf Mac für solche Geräte oft nicht nötig.)

### Schritt 5: Loslegen

```
python3 beamer.py
```

---

## Tägliche Verwendung

Nachdem das Setup einmal gemacht ist, ist das tägliche Vorgehen für alle
drei Betriebssysteme identisch:

1. Beamer-USB-Kabel einstecken (LED leuchtet, Demo-Bild auf der Wand)
2. Im Projektordner ausführen:
   ```
   python beamer.py
   ```
   (Windows: `python` oder `python3`, Linux/Mac: meist `python3`)

3. Demo-Bild verschwindet, Sekunden später erscheint dein Hauptmonitor
   gespiegelt
4. Wenn du fertig bist: **`Strg+C`** im Konsolenfenster

### WICHTIG: Beenden nur mit Strg+C

**Nicht** das Konsolenfenster über das X schließen. **Nicht** den Prozess
über den Task-Manager killen.

Hintergrund: Strg+C löst eine saubere Abschaltsequenz aus
(`Power → OFF`, USB-Endpunkte freigeben, Interface releasen). Brutales
Killen lässt den Beamer-Chip in einem unsauberen Zustand zurück und er
hängt sich auf — danach lässt er sich erst wieder ansprechen, wenn man
den USB-Stecker zieht und neu steckt.

---

## Optionen / Befehlszeilen-Argumente

| Argument | Default | Erklärung |
|---|---|---|
| `--power N` | `1` (low) | Helligkeit der Lampe. `0`=aus, `1`=niedrig, `2`=mittel, `3`=hoch, `4`=Turbo. **Werte ≥ 2 brauchen oft das Y-Kabel an zwei USB-Ports** — sonst zieht die Lampe zu viel Strom und der Beamer-Chip schaltet ab (sichtbar als „Pipe error" im Skript). |
| `--fps N` | `10` | Wunsch-Framerate. Real schaffen wir wegen USB 2.0 Full-Speed-Limit ~7–15 fps; höhere Werte bringen nichts. |
| `--quality N` | `80` | JPEG-Qualität 1–95. Höher = schärfer, aber größere Datei pro Frame, also weniger fps. Niedriger = flüssiger, aber matschiger. Sweet Spot 70–85. |
| `--monitor N` | `1` | Welcher Monitor gespiegelt werden soll. `1` = Hauptmonitor (Standard), `2` = zweiter Monitor, `0` = alle Monitore zu einem Riesen-Bild zusammengefasst. |

### Modi

| Aufruf | Zweck |
|---|---|
| `python beamer.py` | Desktop-Mirror (Default) |
| `python beamer.py test` | Buntes Testbild mit Frame-Zähler — gut zum Verifizieren |
| `python beamer.py info` | Nur USB-Status + native Auflösung anzeigen |

### Beispiel-Konfigurationen

```
python beamer.py --power 3 --fps 15 --quality 70
```
Helles Bild + flüssig (Y-Kabel empfohlen).

```
python beamer.py --power 1 --fps 5 --quality 90
```
Sehr dunkel + scharf, für stromschwache Ports.

```
python beamer.py --monitor 2
```
Zweiten Monitor spiegeln.

---

## Troubleshooting

### Beim Start: „No module named 'pyusb'" oder „No module named 'libusb_package'"

Pakete sind nicht im richtigen Python installiert. Wenn du PyCharm oder
Anaconda parallel hast, gibt es mehrere Python-Versionen, und `pip install`
hat in die falsche installiert. Lösung: explizit den richtigen Python
benutzen:

```
C:\Pfad\zu\deinem\python.exe -m pip install pyusb libusb-package mss Pillow
```

In PyCharm: in den Projekt-Einstellungen den Interpreter prüfen und ggf.
über das eingebaute Paket-Werkzeug installieren.

### Im Skript: „Access denied (insufficient permissions)" / Errno 13

Ein anderer Prozess hält den Beamer offen. Häufig: ein vorheriger Mirror,
der noch im Hintergrund läuft (z.B. aus PyCharm).

```powershell
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'beamer.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```

oder einfach Task-Manager → alle `python.exe` mit Befehlszeile `beamer.py`
beenden.

### Im Skript: „Pipe error" / Errno 32 / „STALL"

USB-Port liefert nicht genug Strom für die Lampen-Stufe. Der Chip stallt.
Lösungen:

- `--power 1` (niedrigste Stufe)
- Y-Kabel an zwei USB-Ports
- Aktiver USB-Hub mit eigenem Netzteil

### Im Skript: „Operation timed out" / Errno 10060

Beamer hängt im Display-Modus, antwortet nicht mehr. Häufige Ursache:
vorheriger Skript-Lauf wurde hart gekillt statt mit `Strg+C` beendet.

**Lösung: USB-Kabel ziehen, 2 Sek warten, einstecken.** Danach kommt der
Beamer als `1101` zurück, mein Skript macht den Modeswitch automatisch
und es läuft.

### Bild ist sehr dunkel / nicht sichtbar

`--power 3` (oder `4`). Wenn dann „Pipe error" → Y-Kabel an 2 Ports.

### Bild ist verzerrt (gequetscht)

Native Auflösung des Beamers ist 800×480 (5:3-Verhältnis). Dein Monitor
hat wahrscheinlich 16:9. Mein Skript skaliert plump auf 800×480 — daher
gestaucht. Wenn dich das stört: in `beamer.py` in `run_mirror()` einen
Letterbox-Schritt einbauen (skalieren mit Aspekt-Erhalt + schwarze Balken).

### Skript beendet sich sofort mit „Beamer aktuell nicht sichtbar"

USB-Kabel locker, Beamer hat keinen Strom, USB-Port defekt. An anderem
Port probieren.

### Im Geräte-Manager taucht nach Modeswitch ein Gerät mit gelbem Ausrufezeichen auf

Das ist `1DE1:C101` ohne Treiber. Beim **ersten** Setup ist das normal —
Zadig zum zweiten Mal nutzen (Schritt 4 oben). Danach permanent gelöst.

### Auf Linux/Wayland sehe ich den Modeswitch, aber `mss` capturet nichts (schwarz)

Wayland sperrt Bildschirm-Capture aus Sicherheitsgründen. Auf X11/Xorg
umloggen oder pipewire-Capture einbauen.

---

## Technische Details (für Interessierte)

### Hardware-Identifikation

| Eigenschaft | Wert |
|---|---|
| Modell-Marketing | Acer C110 (Pico DLP Projector) |
| Regulatorische Modell-ID | QWV1101 (auf Aufkleber) |
| Chip | Actions Micro AM7212P |
| Native Auflösung | 800 × 480 (WVGA, 5:3) |
| USB-Spec | USB 2.0 Full-Speed |
| USB VID:PID Storage-Modus | 1DE1 : 1101 (ZeroCD) |
| USB VID:PID Display-Modus | 1DE1 : C101 |
| Stromaufnahme | 5 V / 1.5 A (Lampe „high"); ~0.5 A (Lampe „low") |

### Verwendete Python-Bibliotheken

**`pyusb` (Version 1.3+)** — Python-Wrapper um libusb-1.0. Erlaubt es,
USB-Geräte zu öffnen, ihre Konfigurations-Deskriptoren zu lesen und
Bulk-/Control-Transfers zu schicken. Läuft auf Windows, Linux, macOS.

```python
dev = usb.core.find(idVendor=0x1DE1, idProduct=0xC101)
dev.set_configuration(2)
usb.util.claim_interface(dev, 0)
dev.write(0x01, jpeg_bytes)
dev.read(0x81, 24)
```

**`libusb-package` (1.0.26+)** — Bündelt für Windows die `libusb-1.0.dll`
direkt im Python-Wheel. Auf Linux/Mac normalerweise nicht nötig (System hat
libusb), aber harmlos. Stellt einen Backend-Ladekontext für pyusb bereit:

```python
import libusb_package
backend = libusb_package.get_libusb1_backend()
dev = usb.core.find(..., backend=backend)
```

**`mss` (10.x)** — „Multi-Screen-Shot". Sehr schneller, plattformübergreifender
Bildschirm-Grabber. Auf Windows nutzt sie `BitBlt` aus `gdi32.dll`, auf
macOS Quartz, auf Linux X11 oder pipewiregrab. Liefert pro Aufruf einen
frischen Snapshot:

```python
with mss.mss() as sct:
    raw = sct.grab(sct.monitors[1])     # Hauptmonitor
    # raw.rgb ist Bytes-Buffer in RGB
```

**`Pillow` (10+)** — Bild-Verarbeitung. Wir nutzen sie für: rohes Bytes-Buffer
in `Image`-Objekt umwandeln, auf 800×480 skalieren (LANCZOS-Algorithmus),
JPEG-encoden:

```python
img = Image.frombytes("RGB", (w, h), rgb_bytes)
img = img.resize((800, 480), Image.LANCZOS)
buf = io.BytesIO()
img.save(buf, format="JPEG", quality=80)
```

### Das AM7XXX-Wire-Protokoll

Der AM7212P-Chip kommuniziert über drei Endpunkte:

- **Konfiguration 2**, **Interface 0**
- **Endpoint 0x01** = Bulk OUT (PC → Beamer)
- **Endpoint 0x81** = Bulk IN (Beamer → PC)

Jede Nachricht beginnt mit einem **24-Byte-Header**:

```
Offset | Größe | Inhalt
-------+-------+-------------------------------------
0      | 4     | packet_type (uint32 little-endian)
4      | 1     | direction (0 = OUT, 1 = IN)
5      | 1     | header_data_len
6      | 1     | unknown2 = 0x3E (immer)
7      | 1     | unknown3 = 0x10 (immer)
8      | 16    | header_data (4 × uint32 LE, bedeutung-spezifisch)
```

Packet-Typen:

| Wert | Name | Bedeutung |
|---|---|---|
| 0x01 | DEVINFO | „Was bist du für ein Gerät?" → Antwort enthält native Auflösung |
| 0x02 | IMAGE | „Hier kommt ein Bild" → unmittelbar danach JPEG-Bytes |
| 0x04 | POWER | Lampen-Stufe setzen |
| 0x05 | ZOOM | Skalierungsmodus setzen |

**Image-Header (für packet_type 0x02):**

```
header_data[0] = format       (1 = JPEG, 2 = NV12)
header_data[1] = width        (z.B. 800)
header_data[2] = height       (z.B. 480)
header_data[3] = image_size   (Anzahl Bytes des nachfolgenden JPEGs)
```

**Init-Reihenfolge** (nach `set_configuration` + `claim_interface`):

1. DEVINFO senden, Antwort lesen → bekommt 800×480
2. ZOOM-Mode setzen (z.B. ZOOM_ORIGINAL = 0)
3. POWER-Mode setzen (z.B. POWER_LOW = 1)

Wichtig: **ZOOM vor POWER**. Sonst bleibt der Display in der Off-Phase
und nimmt zwar Bilder entgegen, projiziert sie aber nicht.

### Modeswitch-Befehl (1101 → C101)

Beim ZeroCD-Trick lauscht der Chip auf SCSI-Bulk-Only-Mass-Storage-CBW-Pakete.
Der **Mode-Switch-Befehl** ist ein vendor-spezifischer SCSI-Befehl in einem
gültigen CBW-Container, 32 Bytes lang. Die Magic-Bytes habe ich 1:1 aus
`libam7xxx/examples/am7xxx-modeswitch.c` übernommen:

```
55 53 42 43  08 70 52 89  00 00 00 00  00 00 0c ff
02 00 00 00  00 00 00 00  00 00 00 00  00 00 00 00
```

Die ersten 4 Bytes (`55 53 42 43`) = ASCII „USBC" = Magic für den Bulk-Only
Mass-Storage Command Block Wrapper. Danach Tag, Länge, Flags,
LUN, CB-Length und der eigentliche Vendor-Command. Sobald der Chip diesen
empfängt, macht er Bus-Reset und meldet sich neu mit PID `c101`.

Diesen Befehl schicken wir mit `dev.write(0x01, switch_command)` an den
Storage-Modus.

### Der gesamte Lebenszyklus eines Mirror-Aufrufs

```
1. Pyusb scant Bus, findet Gerät mit 1de1:1101 oder 1de1:c101
2. Falls 1101: Modeswitch-CBW raus, 5 Sek warten auf Re-Enumeration
3. Pyusb findet jetzt 1de1:c101
4. dev.reset() — beseitigt etwaige Reste vom letzten Lauf
5. set_configuration(2)
6. claim_interface(0)
7. clear_halt(0x01) + clear_halt(0x81) — STALL-State zurücksetzen
8. DEVINFO-Header senden, Antwort lesen → 800×480
9. ZOOM_ORIGINAL setzen (Header senden, keine Antwort lesen)
10. POWER_LOW setzen
11. Loop:
       - mss.grab(monitors[1]) → 4K-Buffer
       - Pillow → resize 800×480 → JPEG quality 80
       - 24-Byte IMAGE-Header senden
       - JPEG-Bytes senden (typisch 30–60 KB)
       - Sleep auf Ziel-Framerate
12. Bei Strg+C: POWER_OFF senden, release_interface, dispose_resources
```

### Warum so viel Robustness im Init?

Der AM7212P verzeiht keinen unsauberen Verbindungsabbruch. Wenn ein
Vorgänger-Prozess hart gekillt wurde (kein POWER_OFF, kein release):

- Der Chip glaubt, ein Image-Transfer ist noch unterwegs
- Der nächste Bulk-Out wird mit STALL beantwortet
- DEVINFO-Reads timeouten

Daher macht der Init: USB-Reset → Re-Find → set_config → claim_iface
→ clear_halt — bevor irgendein Daten-Paket hingeht. Das löst die meisten
Hänger.

---

## Die Geschichte: wie diese Lösung entstanden ist

(Damit zukünftige Verwender wissen, welche Sackgassen umgangen wurden,
und für die Audit-Möglichkeit der Magic-Bytes.)

### Ausgangslage

Der Anwender hat einen Acer-Pico-DLP-Beamer der Marke **QWV1101**, Anschluss
über USB (5 V / 1.5 A). Er wird vom PC erkannt, projiziert aber nur ein
internes Demobild — kein Desktop. Software-CD verloren. Anforderung:
funktionierende Lösung für Windows 10/11 (und Linux als Bonus), die den
Hauptbildschirm spiegelt.

### Hardware-Identifikation

Erste Recherche: „QWV" ist ein Acer-FCC-Präfix.
[Acer Community Forum](https://community.acer.com/en/discussion/155807/acer-c110-projector-on-windows-8-1)
und [ao2.it Blog](https://ao2.it/en/blog/2012/03/30/open-source-driver-usb-pico-projectors)
identifizieren `QWV1101` eindeutig als **Acer C110 mit Actions-Micro-AM7212P-Chip**.

Damit ist klar: Es gibt eine Open-Source-Lösung — **libam7xxx** von
Antonio Ospite, eine reverse-engineerte C-Bibliothek mit dem Tool
`am7xxx-play`, das via FFmpeg-Capture den Bildschirm spiegelt.

### Versuch 1: Native Tools (libam7xxx unter MSYS2)

Ursprünglicher Plan: MSYS2 + MinGW64 installieren, libam7xxx aus den
Quellen bauen, `am7xxx-play.exe` mit Zadig + WinUSB nutzen. Skripte
[`build_libam7xxx.sh`](linux/build_libam7xxx.sh-archive) und ein
`SETUP.txt` wurden vorbereitet. **Verworfen**, weil:

- MSYS2 ist 1 GB Toolchain
- DLL-Hantierung beim ersten Start fragil
- User wollte einfacher: „Nur native Tools einrichten" → später
  „dann bau was in Python"

### Versuch 2: Pure Python Port

Statt libam7xxx zu binden: das ganze Wire-Protokoll von C nach Python
portieren. Das Protokoll ist überschaubar — `am7xxx.c` hat 1212 Zeilen,
davon sind <300 für den eigentlichen Wire-Layer.

Quellen-Dateien: [`ref-libam7xxx/src/am7xxx.h`](ref-libam7xxx/src/am7xxx.h),
[`ref-libam7xxx/src/am7xxx.c`](ref-libam7xxx/src/am7xxx.c),
[`ref-libam7xxx/examples/am7xxx-modeswitch.c`](ref-libam7xxx/examples/am7xxx-modeswitch.c).

Python-Stack: `pyusb` (für USB), `libusb-package` (DLL für Windows),
`mss` (Capture), `Pillow` (JPEG). Alle pip-installierbar.

### Versuch 3: Treiber-Setup automatisieren

Erste Idee: pnputil + selbst geschriebene INF-Datei → `pnputil`
verweigert mit „keine Digitalsignatur" (Fehlercode `-536870353` = Driver
Signature Enforcement). Dann: existierende libwdi-INF (`oem93.inf` aus
Zadigs Treiberspeicher) per `UpdateDriverForPlugAndPlayDevices`-API mit
`INSTALLFLAG_FORCE` für die C101-PID forcieren → Win32-Fehler `0x103`
(`ERROR_NO_MORE_ITEMS`, weil die INF nur 1101 als HardwareID enthält).

**Erkenntnis:** Es gibt keinen automatischen Weg, ohne Test-Mode-Boot
einen unsignierten Treiber zu installieren. Ein einmaliger Zadig-Klick
ist die ehrliche minimale Lösung.

### Versuch 4: Modeswitch

Die Magic-Bytes für AM7212P-Modeswitch stehen in
`libam7xxx/examples/am7xxx-modeswitch.c`:

```c
"\x55\x53\x42\x43\x08\x70\x52\x89\x00\x00\x00\x00\x00\x00"
"\x0c\xff\x02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00";
```

Direkt nach Python portiert + via `dev.write(0x01, switch_command)`
geschickt → Beamer wechselte erfolgreich zu PID `c101`. Verifiziert
durch zweiten USB-Scan nach dem Senden.

### Versuch 5: Erste komplette Pipeline

Status nach Modeswitch + zweitem Zadig: `1de1:c101 mit libwdi-Treiber`.

```
Beamer offen: native 800x480
Mirror @ 10.0 fps, JPEG q=80
  [30 frames, 7.4 fps]
  [60 frames, 7.4 fps]
  [90 frames, 7.5 fps]
```

Datentransfer funktioniert, **aber Anwender sah nichts** — Bild zu dunkel,
weil `POWER_LOW` Default war (laut libam7xxx-Doku: „Low power consumption
but also low brightness").

### Versuch 6: Power-Mode hochfahren

`POWER_HIGH` (Stufe 3) gesetzt → erstes Bild projiziert: **„ES WECHSELT
FARBEN"**. Damit war bewiesen, dass die ganze Pipeline live arbeitet.

Komplikation: Direkt danach „Pipe error" beim Mirror-Loop, weil der Chip
zwischen den Tests in einen hängenden Zustand kam (mehrere harte Kills
ohne sauberes `close()`). Lösung: Beamer einmal physisch ab- und einstecken
+ `--power` per CLI-Argument konfigurierbar machen + Stall-Recovery
(`clear_halt` + Bulk-Out-Retry) im Code.

### Versuch 7: Stable Mirror

Nach sauberem Re-Plug:

```
Sende Modeswitch 1101 -> C101...
Beamer offen: native 800x480
Mirror @ 10.0 fps, JPEG q=80
  [30 frames, 7.4 fps]
  ...
  [390 frames, 7.5 fps]
```

390 Frames in 60 Sekunden ohne einen Fehler. Anschließend mit `--power 3`:
**450 Frames in 60 Sekunden, 8.0 fps stabil.** Damit war die Lösung
bewiesen.

### Aufgeräumter Endzustand

```
beamer/
├─ BEAMER.bat            ← Doppelklick-Wrapper
├─ beamer.py             ← All-in-One, ~430 LOC
├─ zadig.exe             ← einmaliges Treiber-Tool
├─ README.md             ← diese Datei
├─ linux/                ← Bonus: Linux-Skripte + udev-Regel
│  ├─ check_device.sh
│  ├─ start_beamer.sh
│  ├─ test_pattern.sh
│  └─ 99-am7xxx.rules
└─ ref-libam7xxx/        ← Original-libam7xxx-Source als Referenz
   └─ ...
```

Drei Dateien sind das eigentliche Programm; alles andere ist Backup
oder Hilfsmittel.

---

## Lizenz, Danksagung, Quellen

### Lizenz

`beamer.py` steht unter **GNU General Public License Version 2 (GPL-2)**,
weil das Wire-Protokoll (Header-Layout, Endpoints, Modeswitch-CBW,
Power-/Zoom-Bit-Tabellen) 1:1 aus **libam7xxx** übernommen wurde.
libam7xxx ist von **Antonio Ospite** und steht unter GPL-2.

Der Zadig-Bundle (`zadig.exe`) ist Eigenarbeit von **Pete Batard** und
liegt unter eigener Lizenz (libwdi: LGPL).

### Quellen

- libam7xxx: https://git.ao2.it/libam7xxx.git
- Mike-Ferguson-Fork mit Ubuntu-Patches: https://github.com/mikeferguson/libam7xxx
- Hintergrund-Blog: https://ao2.it/en/blog/2012/03/30/open-source-driver-usb-pico-projectors
- Zadig: https://zadig.akeo.ie
- libwdi (innen drin in Zadig): https://github.com/pbatard/libwdi
- pyusb: https://pyusb.github.io
- mss: https://python-mss.readthedocs.io
- Pillow: https://pillow.readthedocs.io
- Acer-C110-Forum-Diskussion (zur Bestätigung Modell-IDs):
  https://community.acer.com/en/discussion/155807/acer-c110-projector-on-windows-8-1

### Danksagung

Ohne **Antonio Ospite**'s libam7xxx wäre dieses Skript nicht entstanden.
Sein Reverse-Engineering-Aufwand hat die Magic-Bytes des AM7XXX-Protokolls
dokumentiert; mein Beitrag ist „nur" die Übersetzung nach Python und die
Verpackung in ein Single-File-Tool für Endanwender.
