#!/usr/bin/env bash
# Prueft, ob der Acer C110 angeschlossen ist und in welchem USB-Modus.
# 1de1:1101 = Mass-Storage (vor Mode-Switch)
# 1de1:c101 = Display-Modus (bereit fuer am7xxx-play)

set -u

if ! command -v lsusb >/dev/null; then
    echo "FEHLER: lsusb nicht installiert. Auf Debian/Ubuntu:"
    echo "        sudo apt install usbutils"
    exit 1
fi

LINE=$(lsusb | grep -i '1de1:' || true)
if [[ -z "$LINE" ]]; then
    echo "Kein Acer-C110 (VID 1de1) am USB-Bus."
    echo "  - eingesteckt?"
    echo "  - Stromversorgung 5V/1.5A reicht aus? (Notfalls Y-Kabel verwenden.)"
    exit 1
fi

echo "$LINE"
case "$LINE" in
    *1de1:1101*) echo "-> Mass-Storage-Modus. udev-Regel + usb_modeswitch sollten gleich auf c101 wechseln.";;
    *1de1:c101*) echo "-> Display-Modus. Bereit fuer ./start_beamer.sh oder ./test_pattern.sh.";;
    *)           echo "-> Unbekannte PID, Setup pruefen.";;
esac

# Permissions pruefen -- am7xxx-play braucht Lesezugriff auf das raw USB-Geraet
DEV=$(lsusb | awk '/1de1:/{printf "/dev/bus/usb/%s/%s", $2, substr($4,1,3)}')
if [[ -n "$DEV" && -e "$DEV" ]]; then
    echo
    echo "USB-Knoten: $DEV"
    ls -l "$DEV"
    if [[ ! -r "$DEV" || ! -w "$DEV" ]]; then
        echo "WARNUNG: Kein r/w-Zugriff. udev-Regel installieren:"
        echo "         sudo cp $(dirname "$0")/99-am7xxx.rules /etc/udev/rules.d/"
        echo "         sudo udevadm control --reload && sudo udevadm trigger"
    fi
fi
