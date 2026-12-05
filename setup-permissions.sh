#!/usr/bin/env bash
set -euo pipefail

echo "Configuring immediate uaccess permissions for /dev/input and /dev/uinput on Fedora..."

# Remove legacy 99- rule if present (must be numbered before 73-seat-late.rules)
sudo rm -f /etc/udev/rules.d/99-keymacro-uinput.rules

sudo tee /etc/udev/rules.d/69-keymacro.rules >/dev/null <<'EOF'
KERNEL=="uinput", MODE="0660", GROUP="input", TAG+="uaccess"
SUBSYSTEM=="input", KERNEL=="event*", TAG+="uaccess"
EOF

echo "uinput" | sudo tee /etc/modules-load.d/uinput.conf >/dev/null
sudo modprobe uinput

sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=input --subsystem-match=misc

echo ""
echo "Done! Permissions are active immediately (no logout or 'sg' needed)."
echo "Run ./main.py directly or launch KeyMacro from the Fedora app menu."
