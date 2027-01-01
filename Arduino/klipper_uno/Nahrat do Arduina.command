#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# macOS: uploads the Klipper firmware to an Arduino Uno. Needs avrdude (brew install avrdude). Answer "ano" (yes) to confirm.
# Nahraje Klipper do Arduina Uno. Nic jineho nedela.
# Pro zkousku lze prepsat: AVRDUDE, HEX, NAHRAT_PORTY (seznam portu oddeleny mezerami).

DIR="$(cd "$(dirname "$0")" && pwd)"
PATH="$PATH:/usr/local/bin:/opt/homebrew/bin"
AVRDUDE="${AVRDUDE:-$(command -v avrdude)}"
HEX="${HEX:-$DIR/klipper_uno.hex}"

konec() {
  echo
  echo "$1"
  echo
  if [ -z "$NAHRAT_BEZ_CEKANI" ]; then
    read -r -p "Stiskni Enter pro zavreni okna. " _
  fi
  exit "${2:-1}"
}

[ -f "$HEX" ] || konec "Chybi soubor s firmwarem: $HEX" 1
[ -x "$AVRDUDE" ] || konec "Chybi program avrdude. Nainstaluj ho: brew install avrdude / avrdude is missing." 1

# 1) Najdi Arduino
if [ -n "${NAHRAT_PORTY+x}" ]; then
  PORTY=()
  for p in $NAHRAT_PORTY; do PORTY+=("$p"); done
else
  shopt -s nullglob
  PORTY=(/dev/cu.usbmodem* /dev/cu.usbserial* /dev/cu.wchusbserial*)
  shopt -u nullglob
fi

if [ "${#PORTY[@]}" -eq 0 ]; then
  konec "Nenasel jsem zadne Arduino. Zapoj ho kabelem do Macu, zavri Arduino IDE a zkus to znovu. Nic se nezmenilo." 1
fi
if [ "${#PORTY[@]}" -gt 1 ]; then
  echo "Nasel jsem vic zarizeni:"
  for p in "${PORTY[@]}"; do echo "  $p"; done
  konec "Odpoj vsechna ostatni zarizeni, nech jen Arduino, a zkus to znovu. Nic se nezmenilo." 1
fi
PORT="${PORTY[0]}"

# 2) Zeptej se
echo "Tohle prepise program v Arduinu firmwarem Klipper."
echo "Servo musi byt bez napajeni a Arduino IDE zavrene."
echo
read -r -p "Opravdu nahrat Klipper do Arduina na $PORT? / Upload Klipper? (ano/ne) " ODP
ODP="$(printf '%s' "$ODP" | tr '[:upper:]' '[:lower:]' | tr -d '[:space:]')"
if [ "$ODP" != "ano" ]; then
  konec "Nahravani zruseno. Nic se nezmenilo." 0
fi

# 3) Precti podpis cipu
TMP="$(mktemp -d "${TMPDIR:-/tmp}/nahrat.XXXXXX")" || konec "Nepodarilo se vytvorit docasnou slozku." 1
trap 'rm -rf "$TMP"' EXIT
( cd "$TMP" && "$AVRDUDE" -c arduino -p atmega328p -P "$PORT" -b 115200 -F -q -q -U signature:r:sig.txt:h ) >"$TMP/log1.txt" 2>&1
RC=$?
SIG="$(tr -d ' \r\n' < "$TMP/sig.txt" 2>/dev/null | tr '[:upper:]' '[:lower:]')"
if [ $RC -ne 0 ] || [ -z "$SIG" ]; then
  cat "$TMP/log1.txt"
  konec "Z Arduina se nepodarilo precist podpis cipu. Nic se nenahralo. Zkontroluj kabel a zavri Arduino IDE." 1
fi
# avrdude pise posledni bajt podle verze jako 0x0f nebo 0xf
SIG="${SIG%,}"
if [ "$SIG" != "0x1e,0x95,0x0f" ] && [ "$SIG" != "0x1e,0x95,0xf" ]; then
  konec "To neni cip ATmega328P (podpis: $SIG). Nic se nenahralo." 1
fi
echo "Cip ATmega328P poznan."

# 4) Nahraj a over (avrdude overuje samo)
echo "Nahravam..."
( cd "$(dirname "$HEX")" && "$AVRDUDE" -c arduino -p atmega328p -P "$PORT" -b 115200 -D -U "flash:w:$(basename "$HEX"):i" )
RC=$?
if [ $RC -eq 0 ]; then
  konec "Hotovo. Klipper je v Arduinu a nahrani se overilo." 0
else
  konec "Nahravani se nepovedlo (chyba $RC). Arduino muze byt prazdne nebo rozbite. Zkus to znovu, nebo nahraj zpet tuzka_servo.ino z Arduino IDE." 1
fi
