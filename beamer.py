"""Acer C110 (QWV1101) Pico-Beamer All-in-One.

Macht alles in einem Aufruf:
  1) erkennt USB-Status
  2) macht Modeswitch (Storage 1101 -> Display c101) wenn noetig
  3) startet Zadig EINMALIG falls Treiber fehlt -- wartet automatisch
  4) spiegelt den Hauptmonitor an den Beamer (oder zeigt Testbild)

Aufruf:
  python beamer.py            # Desktop-Mirror (Default)
  python beamer.py test       # Testbild
  python beamer.py info       # nur Geraete-Info ausgeben
  python beamer.py --fps 5    # Mirror mit anderer Framerate

Voraussetzung (einmalig): pip install pyusb libusb-package mss Pillow
"""

from __future__ import annotations

import argparse
import atexit
import io
import os
import signal
import struct
import subprocess
import sys
import time
from dataclasses import dataclass

import libusb_package
import usb.core
import usb.util

# --- Globaler Cleanup-Handler -----------------------------------------------
# Damit auch bei "Fenster schliessen (X)", Logoff, Shutdown oder externem
# Kill-Signal noch POWER_OFF + release_interface laufen, registrieren wir
# einen Signal-/Console-Ctrl-Handler. Andernfalls bleibt der AM7212P-Chip
# in einem haengenden Zustand und der Beamer muss via USB-Stecker
# physisch resettet werden.
_active_beamer: "Beamer | None" = None


def _emergency_cleanup(*_args, **_kwargs) -> None:
    global _active_beamer
    b = _active_beamer
    if b is None:
        return
    _active_beamer = None
    try:
        b.close()
    except Exception:
        pass


atexit.register(_emergency_cleanup)

# Signal-Handler fuer SIGINT (Strg+C) und SIGTERM. Auf Windows ist SIGTERM
# nicht ueblich, schadet aber nicht.
def _signal_handler(signum, frame):
    _emergency_cleanup()
    # mit dem normalen Default-Verhalten beenden (Exit-Code passend zum Signal)
    sys.exit(0)


signal.signal(signal.SIGINT, _signal_handler)
try:
    signal.signal(signal.SIGTERM, _signal_handler)
except (AttributeError, ValueError):
    pass

# Auf Windows: Console-Ctrl-Handler ueber ctypes -- erfasst auch
# CTRL_CLOSE_EVENT (X), CTRL_LOGOFF_EVENT, CTRL_SHUTDOWN_EVENT, die
# kein Python-Signal ausloesen.
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _HANDLER_ROUTINE = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)

    def _win_console_ctrl_handler(ctrl_type):
        # ctrl_type: 0=C, 1=BREAK, 2=CLOSE, 5=LOGOFF, 6=SHUTDOWN
        _emergency_cleanup()
        # True zurueckgeben = Event behandelt; Default-Handler wird nicht
        # mehr aufgerufen. Bei CLOSE/LOGOFF/SHUTDOWN gibt uns Windows nur
        # ~5 Sekunden, danach Hard-Kill -- POWER_OFF reicht aber locker.
        return False  # False = auch Default-Handler weiterlaufen lassen,
                      # damit der Prozess danach normal beendet wird

    _kept_handler_ref = _HANDLER_ROUTINE(_win_console_ctrl_handler)
    ctypes.windll.kernel32.SetConsoleCtrlHandler(_kept_handler_ref, True)

# --- AM7XXX-Protokoll-Konstanten (aus libam7xxx, GPL-2) ---------------------
VID = 0x1DE1
PID_STORAGE = 0x1101
PID_DISPLAY = 0xC101

CONFIG_DISPLAY = 2
CONFIG_STORAGE = 1
INTERFACE = 0
EP_OUT = 0x01
EP_IN = 0x81

HEADER_SIZE = 24
PKT_DEVINFO, PKT_IMAGE, PKT_POWER, PKT_ZOOM = 0x01, 0x02, 0x04, 0x05
DIR_OUT, DIR_IN = 0, 1
IMG_JPEG = 1
POWER_OFF, POWER_LOW, POWER_MIDDLE, POWER_HIGH, POWER_TURBO = 0, 1, 2, 3, 4
ZOOM_ORIG = 0
UNKNOWN2, UNKNOWN3 = 0x3E, 0x10
USB_TIMEOUT_MS = 5000

# Modeswitch CBW aus libam7xxx examples/am7xxx-modeswitch.c
MODESWITCH_CBW = (
    b"\x55\x53\x42\x43\x08\x70\x52\x89\x00\x00\x00\x00\x00\x00"
    b"\x0c\xff\x02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
)

ZADIG_INSTRUCTIONS = """
=========================================================================
EINMALIGES SETUP IN ZADIG (~30 Sekunden, dann nie wieder):
  1) Menue 'Options' -> Haken bei 'List All Devices'
  2) Im Dropdown den Eintrag waehlen wo unten 'USB ID' = '{vid}' '{pid}'
     steht (NICHT nach Namen suchen, sondern nach USB ID -- es gibt viele
     Eintraege).
  3) Rechts daneben mit Pfeilen 'WinUSB' einstellen.
  4) Knopf 'Install Driver' oder 'Replace Driver' druecken.

Ich warte hier und uebernehme dann automatisch.
=========================================================================
"""


@dataclass
class DeviceInfo:
    native_width: int
    native_height: int


def _pack_header(packet_type: int, header_data_len: int, payload: bytes) -> bytes:
    payload = payload + b"\x00" * (16 - len(payload))
    return struct.pack(
        "<I4B16s", packet_type, DIR_OUT, header_data_len, UNKNOWN2, UNKNOWN3, payload
    )


class Beamer:
    """Geoeffneter Acer C110 im Display-Modus."""

    def __init__(self, power: int = POWER_LOW) -> None:
        backend = libusb_package.get_libusb1_backend()
        dev = usb.core.find(idVendor=VID, idProduct=PID_DISPLAY, backend=backend)
        if dev is None:
            raise RuntimeError("Beamer ist nicht im Display-Modus (c101).")

        # Reset evtl. von vorigem hart-gekilltem Prozess uebriggebliebener
        # Stall/Hung-State. Danach neu finden, da Handle stale sein kann.
        try:
            dev.reset()
            time.sleep(0.5)
        except Exception:
            pass
        dev = usb.core.find(idVendor=VID, idProduct=PID_DISPLAY, backend=backend)
        if dev is None:
            raise RuntimeError("Beamer nach Reset nicht mehr sichtbar.")
        self._dev = dev

        try:
            dev.set_configuration(CONFIG_DISPLAY)
        except usb.core.USBError as e:
            # "Resource busy" bei bereits-konfiguriertem Geraet ignorieren
            if e.errno not in (16,):
                raise RuntimeError(
                    f"set_configuration fehlgeschlagen ({e}). Treiber falsch?"
                )
        usb.util.claim_interface(dev, INTERFACE)

        # Endpoints aus etwaigem STALL-Zustand befreien
        for ep in (EP_OUT, EP_IN):
            try:
                dev.clear_halt(ep)
            except Exception:
                pass

        self._info = self._fetch_info()
        # Reihenfolge laut libam7xxx-Doku: ZOOM zuerst (verlaesst Off-Zustand),
        # DANN Power -- sonst bleibt Display ggf. dunkel.
        self._set_zoom(ZOOM_ORIG)
        self._set_power(power)

        # Globalen Slot fuer Notfall-Cleanup setzen
        global _active_beamer
        _active_beamer = self

    @property
    def info(self) -> DeviceInfo:
        return self._info

    def _bulk_out(self, data: bytes) -> None:
        try:
            n = self._dev.write(EP_OUT, data, USB_TIMEOUT_MS)
        except usb.core.USBError as e:
            # Pipe error / STALL -> Endpoint clearen und einmal retry'en
            if getattr(e, "errno", None) == 32:
                try:
                    self._dev.clear_halt(EP_OUT)
                except Exception:
                    pass
                n = self._dev.write(EP_OUT, data, USB_TIMEOUT_MS)
            else:
                raise
        if n != len(data):
            raise RuntimeError(f"short write {n}/{len(data)}")

    def _bulk_in(self, length: int) -> bytes:
        return bytes(self._dev.read(EP_IN, length, USB_TIMEOUT_MS))

    def _send_header(self, ptype: int, hdlen: int, payload: bytes) -> None:
        self._bulk_out(_pack_header(ptype, hdlen, payload))

    def _recv_header(self) -> tuple[int, bytes]:
        buf = self._bulk_in(HEADER_SIZE)
        ptype, direction, _, _, _, payload = struct.unpack("<I4B16s", buf)
        if direction != DIR_IN:
            raise RuntimeError(f"expected IN, got direction={direction}")
        return ptype, payload

    def _fetch_info(self) -> DeviceInfo:
        self._send_header(PKT_DEVINFO, 0, b"")
        ptype, payload = self._recv_header()
        if ptype != PKT_DEVINFO:
            raise RuntimeError(f"unexpected packet {ptype}")
        w, h, _, _ = struct.unpack("<4I", payload)
        return DeviceInfo(int(w), int(h))

    def _set_power(self, mode: int) -> None:
        bits = {0: (0, 0, 0), 1: (0, 0, 1), 2: (0, 1, 0), 3: (0, 1, 1), 4: (1, 0, 0)}
        b2, b1, b0 = bits[mode]
        self._send_header(PKT_POWER, 12, struct.pack("<3I", b2, b1, b0))

    def _set_zoom(self, mode: int) -> None:
        bits = {0: (0, 0), 1: (0, 1), 2: (1, 0), 3: (1, 1)}
        b1, b0 = bits[mode]
        self._send_header(PKT_ZOOM, 8, struct.pack("<2I", b1, b0))

    def send_jpeg(self, w: int, h: int, jpeg: bytes) -> None:
        self._send_header(
            PKT_IMAGE, 16, struct.pack("<4I", IMG_JPEG, w, h, len(jpeg))
        )
        if jpeg:
            self._bulk_out(jpeg)

    def close(self) -> None:
        global _active_beamer
        if self._dev is None:
            if _active_beamer is self:
                _active_beamer = None
            return
        try:
            self._set_power(POWER_OFF)
        except Exception:
            pass
        for fn in (
            lambda: usb.util.release_interface(self._dev, INTERFACE),
            lambda: usb.util.dispose_resources(self._dev),
        ):
            try:
                fn()
            except Exception:
                pass
        self._dev = None
        if _active_beamer is self:
            _active_beamer = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# --- Lifecycle: Status-Check, Modeswitch, Treiber-Hinweis -------------------
def _find(pid: int):
    backend = libusb_package.get_libusb1_backend()
    return usb.core.find(idVendor=VID, idProduct=pid, backend=backend)


def send_modeswitch() -> bool:
    dev = _find(PID_STORAGE)
    if dev is None:
        return False
    try:
        dev.set_configuration(CONFIG_STORAGE)
    except Exception:
        pass
    try:
        usb.util.claim_interface(dev, INTERFACE)
    except Exception:
        pass
    try:
        dev.write(EP_OUT, MODESWITCH_CBW, USB_TIMEOUT_MS)
    except Exception:
        pass  # stall ist erwartet -- Geraet macht den Reset gerade
    for fn in (
        lambda: usb.util.release_interface(dev, INTERFACE),
        lambda: usb.util.dispose_resources(dev),
    ):
        try:
            fn()
        except Exception:
            pass
    return True


def get_pnp_state() -> dict[str, str]:
    """Map PID-hex -> driver provider name (lower) via WMI/PowerShell."""
    cmd = (
        "Get-CimInstance Win32_PnPEntity | "
        "Where-Object { $_.PNPDeviceID -match 'VID_1DE1' } | ForEach-Object { "
        "  $d = $_; "
        "  $pid_ = if ($d.PNPDeviceID -match 'PID_([0-9A-Fa-f]+)') "
        "          { $matches[1].ToUpper() } else { '?' }; "
        "  $signed = Get-CimInstance Win32_PnPSignedDriver -ErrorAction "
        "            SilentlyContinue | Where-Object { $_.DeviceID -eq "
        "            $d.PNPDeviceID } | Select-Object -First 1; "
        "  $drv = if ($signed) { $signed.DriverProviderName } else { '(none)' }; "
        "  Write-Output \"$pid_;$drv\" "
        "}"
    )
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True, text=True, timeout=15,
        )
    except Exception:
        return {}
    state = {}
    for line in out.stdout.splitlines():
        if ";" in line:
            k, v = line.strip().split(";", 1)
            state[k.strip().upper()] = v.strip()
    return state


def has_winusb(state: dict[str, str], pid_hex: str) -> bool:
    """True wenn pyusb das Geraet auf dieser PID oeffnen kann ODER der
    WMI-Provider WinUSB-aehnlich ist. Beide Checks, weil pyusb-Probe direkt
    nach Treiber-Wechsel manchmal noch failt, WMI aber den neuen Treiber
    schon kennt (oder umgekehrt)."""
    if pid_hex.upper() not in state:
        return False
    # 1) WMI-Provider-Check (string-based)
    provider = state.get(pid_hex.upper(), "").lower()
    if any(s in provider for s in ("libwdi", "winusb", "libusb", "akeo")):
        return True
    # 2) Direkter pyusb-Probe als Fallback (wenn Provider-String leer ist)
    pid = int(pid_hex, 16)
    backend = libusb_package.get_libusb1_backend()
    dev = usb.core.find(idVendor=VID, idProduct=pid, backend=backend)
    if dev is None:
        return False
    try:
        dev.get_active_configuration()
        return True
    except usb.core.USBError:
        return False
    finally:
        try:
            usb.util.dispose_resources(dev)
        except Exception:
            pass


def open_zadig(pid_hex: str, here: str) -> bool:
    z = os.path.join(here, "zadig.exe")
    if not os.path.exists(z):
        print(f"[FEHLER] zadig.exe nicht gefunden in {here}")
        return False
    print(ZADIG_INSTRUCTIONS.format(vid="1DE1", pid=pid_hex.upper()))
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-Command",
             f"Start-Process -FilePath '{z}' -Verb RunAs"]
        )
        return True
    except Exception as e:
        print(f"[FEHLER] Zadig-Start: {e}")
        return False


def wait_for_winusb(pid_hex: str, timeout: float = 300.0) -> bool:
    print(f"[Warte] auf WinUSB-Treiber fuer PID {pid_hex} (max {int(timeout)}s)...")
    start = time.monotonic()
    last_report = ""
    while time.monotonic() - start < timeout:
        state = get_pnp_state()
        report = " ".join(f"{k}={v}" for k, v in sorted(state.items()))
        if report != last_report:
            print(f"  [Status] {report or '(keine 1DE1-Geraete)'}")
            last_report = report
        if has_winusb(state, pid_hex):
            print(f"[OK] PID {pid_hex} hat jetzt WinUSB-Treiber.")
            return True
        time.sleep(2)
    print(f"[TIMEOUT] {int(timeout)}s vorbei.")
    return False


def ensure_display_mode_ready(here: str) -> bool:
    """Bringt den Beamer in den Zustand "c101 + WinUSB". Liefert True bei Erfolg."""
    state = get_pnp_state()
    print(f"USB-Status: {state or '(kein 1DE1-Geraet)'}")

    if "C101" in state and has_winusb(state, "C101"):
        return True  # alles bereit

    if "C101" in state and not has_winusb(state, "C101"):
        print("\nBeamer im Display-Modus, aber c101 hat keinen WinUSB-Treiber.")
        if not open_zadig("C101", here):
            return False
        if not wait_for_winusb("C101"):
            return False
        time.sleep(1)
        return True

    if "1101" in state:
        if not has_winusb(state, "1101"):
            print("\nBeamer im Storage-Modus, 1101 hat keinen WinUSB-Treiber.")
            if not open_zadig("1101", here):
                return False
            if not wait_for_winusb("1101"):
                return False
            time.sleep(1)

        print("\nSende Modeswitch 1101 -> C101...")
        if not send_modeswitch():
            print("[FEHLER] Modeswitch fehlgeschlagen.")
            return False
        time.sleep(5)
        state = get_pnp_state()
        print(f"USB-Status nach Modeswitch: {state}")
        if "C101" not in state:
            print("[FEHLER] C101 nicht aufgetaucht.")
            return False
        if not has_winusb(state, "C101"):
            print("\nC101 ist da, braucht aber EINMALIG Zadig fuer den Treiber.")
            if not open_zadig("C101", here):
                return False
            if not wait_for_winusb("C101"):
                return False
            time.sleep(1)
        return True

    print("[FEHLER] Kein Beamer angeschlossen (kein 1DE1-Geraet sichtbar).")
    print("        Beamer eingesteckt? Strom-LED an? Y-Kabel an 2 USB-Ports?")
    return False


# --- Modi --------------------------------------------------------------------
def make_test_image(w: int, h: int, frame: int) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        r = int(255 * y / max(1, h - 1))
        for x in range(w):
            g = int(255 * x / max(1, w - 1))
            b = (frame * 4) & 0xFF
            px[x, y] = (r, g, b)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", size=max(20, h // 12))
    except OSError:
        font = ImageFont.load_default()
    draw.multiline_text(
        (20, 20), f"Acer C110\nFrame {frame}\n{w}x{h}",
        fill=(255, 255, 255), font=font, stroke_width=2, stroke_fill=(0, 0, 0),
    )
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def run_test(power: int = POWER_LOW) -> int:
    with Beamer(power=power) as b:
        info = b.info
        print(f"Beamer offen: native {info.native_width}x{info.native_height}, power={power}")
        print("Sende Testbild (Strg+C beendet)...")
        frame = 0
        while True:
            jpeg = make_test_image(info.native_width, info.native_height, frame)
            b.send_jpeg(info.native_width, info.native_height, jpeg)
            frame += 1
            time.sleep(0.2)


def run_mirror(fps: float, quality: int, monitor_idx: int, power: int = POWER_LOW) -> int:
    import mss
    from PIL import Image

    with Beamer(power=power) as b:
        info = b.info
        with mss.mss() as sct:
            mon = sct.monitors[monitor_idx]
            tw, th = info.native_width, info.native_height
            print(f"Beamer offen: native {tw}x{th}")
            print(f"Capture monitor[{monitor_idx}]: {mon['width']}x{mon['height']}")
            print(f"Mirror @ {fps} fps, JPEG q={quality}. Strg+C beendet.")
            interval = 1.0 / max(0.1, fps)
            frames = 0
            t0 = time.monotonic()
            next_t = t0
            while True:
                raw = sct.grab(mon)
                img = Image.frombytes("RGB", raw.size, raw.rgb)
                if img.size != (tw, th):
                    img = img.resize((tw, th), Image.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=quality)
                b.send_jpeg(tw, th, buf.getvalue())
                frames += 1
                if frames % 30 == 0:
                    elapsed = time.monotonic() - t0
                    print(f"  [{frames} frames, {frames/elapsed:.1f} fps]", flush=True)
                next_t += interval
                d = next_t - time.monotonic()
                if d > 0:
                    time.sleep(d)
                else:
                    next_t = time.monotonic()


# --- Main --------------------------------------------------------------------
def main() -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    p = argparse.ArgumentParser(
        description="Acer C110 Pico-Beamer All-in-One",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("mode", nargs="?", default="mirror", choices=["mirror", "test", "info"])
    p.add_argument("--fps", type=float, default=10.0)
    p.add_argument("--quality", type=int, default=80)
    p.add_argument("--monitor", type=int, default=1)
    p.add_argument("--power", type=int, default=POWER_LOW, choices=[0,1,2,3,4],
                   help="0=off 1=low (default, single-USB-port-tauglich) "
                        "2=middle 3=high 4=turbo. Hoeher als 1 braucht "
                        "i.d.R. Y-Kabel an 2 USB-Ports, sonst Pipe-Error.")
    args = p.parse_args()

    print("=" * 60)
    print(" Acer C110 (QWV1101) Pico-Beamer Mirror")
    print("=" * 60)

    if not ensure_display_mode_ready(here):
        return 1

    if args.mode == "info":
        with Beamer(power=args.power) as b:
            print(f"Native: {b.info.native_width}x{b.info.native_height}")
        return 0
    if args.mode == "test":
        return run_test(power=args.power)
    return run_mirror(fps=args.fps, quality=args.quality,
                      monitor_idx=args.monitor, power=args.power)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nBeendet.")
        sys.exit(0)
