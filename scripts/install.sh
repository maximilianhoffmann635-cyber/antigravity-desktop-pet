#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN_DIR="${HOME}/.local/bin"
SHARE_DIR="${HOME}/.local/share/antigravity-desktop-pet"
APP_DIR="${HOME}/.local/share/applications"
ICON_DIR="${HOME}/.local/share/icons/hicolor/64x64/apps"
ICON_DIR_128="${HOME}/.local/share/icons/hicolor/128x128/apps"
AUTOSTART_DIR="${HOME}/.config/autostart"

python3 "${ROOT_DIR}/scripts/generate_icons.py"

mkdir -p "${BIN_DIR}" "${SHARE_DIR}" "${APP_DIR}" "${ICON_DIR}" "${ICON_DIR_128}" "${AUTOSTART_DIR}"

rm -rf "${SHARE_DIR}/antigravity_pet" "${SHARE_DIR}/assets"
cp -r "${ROOT_DIR}/antigravity_pet" "${SHARE_DIR}/"
cp -r "${ROOT_DIR}/assets" "${SHARE_DIR}/"

install -m 755 "${ROOT_DIR}/bin/antigravity-desktop-pet" "${BIN_DIR}/antigravity-desktop-pet"
install -m 644 "${ROOT_DIR}/assets/antigravity-pet-64.png" "${ICON_DIR}/antigravity-desktop-pet.png"
install -m 644 "${ROOT_DIR}/assets/antigravity-pet-128.png" "${ICON_DIR_128}/antigravity-desktop-pet.png"

DESKTOP_CONTENT="[Desktop Entry]
Type=Application
Name=Antigravity Desktop-Tier
GenericName=Antigravity Desktop Pet
Comment=Interaktives Antigravity-Maskottchen für deinen Desktop
Exec=${BIN_DIR}/antigravity-desktop-pet
Icon=${SHARE_DIR}/assets/antigravity-pet-128.png
Terminal=false
Categories=Utility;Amusement;
StartupNotify=false
X-GNOME-Autostart-enabled=true"

printf '%s\n' "${DESKTOP_CONTENT}" > "${APP_DIR}/antigravity-desktop-pet.desktop"
printf '%s\n' "${DESKTOP_CONTENT}" > "${AUTOSTART_DIR}/antigravity-desktop-pet.desktop"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APP_DIR}" 2>/dev/null || true
fi

echo "Antigravity Desktop-Tier installiert:"
echo "  Starter-Binärdatei: ${BIN_DIR}/antigravity-desktop-pet"
echo "  Programmdateien:    ${SHARE_DIR}"
echo "  Startmenü-Eintrag:  ${APP_DIR}/antigravity-desktop-pet.desktop"
echo "  Autostart-Eintrag:  ${AUTOSTART_DIR}/antigravity-desktop-pet.desktop"
