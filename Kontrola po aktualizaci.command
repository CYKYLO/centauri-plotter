#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Read-only check of the printer and OrcaSlicer after an update. Run with your printer address: TISKARNA=<address> python3 "Kontrola po aktualizaci.command"
# Po aktualizaci tiskarny (COSMOS) nebo Orcy: dvakrat klikni. Jen cte, v tiskarne nic nemeni a hlavou nehybe.
# Kdyz je vse v poradku, ulozi zalohu printer.cfg do slozky "Tiskarna povely/zaloha z tiskarny".
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

ADRESA = os.environ.get("TISKARNA", "") or input("Adresa tiskárny (najdeš ji na displeji v nastavení sítě) / printer address: ").strip()
SLOZKA = os.path.dirname(os.path.abspath(__file__))
POVELY = os.path.join(SLOZKA, "Tiskarna povely")
ORCA = os.environ.get("ORCA_DATA", os.path.expanduser("~/Library/Application Support/OrcaSlicer/orca_plugins"))
COSMOS_VERZE = "d7c8da0df1"  # na teto verzi to bylo vyzkousene 31. 12. 2026
# Casti COSMOS, ktere nase povely prebijeji nebo pouzivaji. Kdyz se zmeni, je potreba se na ne podivat.
COSMOS_CASTI = {
    "homing_override": "6c8dad75c160f211",
    "gcode_macro _load_default_bed_mesh": "ec09a9aed142d159",
    "gcode_macro pause": "92cfff41b33c46ed",
    "gcode_macro resume": "60203269eddfbffd",
    "gcode_macro cancel_print": "508a37ead30e16ac",
}
chyby, pozor = [], []


def cti(cesta):
    with urllib.request.urlopen(f"http://{ADRESA}{cesta}", timeout=10) as odpoved:
        return odpoved.read()


def data(cesta):
    return json.loads(cti(cesta))["result"]


def radek(stav, text):
    print(f"  {stav:<6}{text}")


def over(podminka, dobre, spatne, kam=chyby):
    if podminka:
        radek("ok", dobre)
    else:
        radek("CHYBA" if kam is chyby else "POZOR", spatne)
        kam.append(spatne)
    return podminka


def casti(texty):
    """Otisky sekci z konfigurace COSMOS bez poznamek a mezer."""
    nalez = {}
    for text in texty:
        jmeno = None
        for r in text.splitlines():
            hlava = re.match(r"\[([^\]]+)\]", r)
            if hlava:
                jmeno = hlava[1].strip().lower()
                nalez.setdefault(jmeno, [])
            elif jmeno and r.strip() and not r.lstrip().startswith(("#", ";")):
                nalez[jmeno].append(" ".join(r.split()))
    return {k: hashlib.sha256("\n".join(v).encode()).hexdigest()[:16] for k, v in nalez.items()}


def cosmos_texty():
    soubory = sorted(f["path"] for f in data("/server/files/list?root=config") if re.fullmatch(r"klipper-readonly/[^/]+\.cfg", f["path"]))
    return [cti("/server/files/config/" + s).decode("utf-8", "replace") for s in soubory]


def tiskarna():
    print(f"\nTISKÁRNA ({ADRESA})")
    try:
        info = data("/printer/info")
    except urllib.error.HTTPError:
        info = {"state": "error", "state_message": "Klipper v tiskárně neběží", "app": "Cosmos"}
    except (OSError, ValueError, KeyError):
        return over(False, "", "tiskárna neodpovídá. Je zapnutá a na stejné síti? Nezměnila se jí adresa?")
    over("cosmos" in str(info.get("app", "")).lower(), "běží na ní COSMOS (Klipper)", "v tiskárně není COSMOS, bez něj kreslení nefunguje")
    if not over(info.get("state") == "ready", "je připravená", "není připravená: " + " ".join(str(info.get("state_message", "")).split())[:300]):
        return
    verze = str(info.get("software_version", ""))
    radek("ok" if COSMOS_VERZE in verze else "nové", f"verze COSMOS: {verze}" + ("" if COSMOS_VERZE in verze else f" (vyzkoušené to bylo na {COSMOS_VERZE})"))

    nastaveni = cti("/server/files/config/printer.cfg").decode("utf-8", "replace")
    vlozene = re.findall(r"^\[include ([^\]]+)\]", nastaveni, re.M)
    poradi = [vlozene.index(x) if x in vlozene else -1 for x in ("klipper-readonly/*.cfg", "domu.cfg", "tuzka.cfg")]
    over(-1 not in poradi and poradi == sorted(poradi), "printer.cfg načítá domu.cfg i tuzka.cfg", "printer.cfg nenačítá domu.cfg a tuzka.cfg ve správném pořadí")
    for soubor in ("domu.cfg", "tuzka.cfg"):
        try:
            v_tiskarne = cti("/server/files/config/" + soubor)
        except OSError:
            v_tiskarne = None
        with open(os.path.join(POVELY, soubor), "rb") as f:
            over(v_tiskarne == f.read(), f"{soubor} je stejný jako v počítači", f"{soubor} v tiskárně " + ("chybí" if v_tiskarne is None else "je jiný než v počítači"))

    stav = data("/printer/objects/query?configfile=settings&mcu%20tuzka")["status"]
    nacteno = {k.lower(): v for k, v in stav["configfile"]["settings"].items()}
    gcode = lambda k: str(nacteno.get(k, {}).get("gcode", ""))
    over("Y60" in gcode("homing_override") and "_TUZKA_ZVEDNI" in gcode("homing_override"), "najíždění domů je upravené pro držák", "najíždění domů není upravené pro držák, servo by narazilo do sloupku")
    over(all("_TUZKA_ZVEDNI" in gcode("gcode_macro " + k) for k in ("pause", "cancel_print")), "Pozastavit a Zrušit zvedají tužku", "Pozastavit nebo Zrušit nezvedá tužku")
    over(all("gcode_macro " + k in nacteno for k in ("tuzka_nahoru", "tuzka_dolu")) and "servo tuzka" in nacteno, "povely pro servo jsou načtené", "povely pro servo načtené nejsou")
    over(not nacteno.get("gcode_macro _cosmos_settings", {}).get("variable_nozzle_z_homing") in (True, "True", "true", 1, "1"),
         "výšku nehledá tryskou", "tiskárna hledá výšku tryskou (nozzle_z_homing), v držáku by překážela tužka a papír")
    over("stepper_z" in nacteno and nastaveni.count("position_endstop") >= 1, "výška Z je zkalibrovaná", "chybí kalibrace výšky Z, před kreslením ji zopakuj")
    over(not (stav.get("mcu tuzka") or {}).get("non_critical_disconnected", True), "Arduino je připojené", "Arduino není připojené, kreslit nejde a tužka může být dole. Zkontroluj USB kabel, před tiskem tužku vyndej", pozor)

    ted = casti(cosmos_texty())
    jine = [k for k, otisk in COSMOS_CASTI.items() if ted.get(k) != otisk]
    over(not jine, "COSMOS nezměnil najíždění domů, pauzu ani zrušení", "COSMOS změnil: " + ", ".join(jine), pozor)
    return nastaveni


def orca():
    print("\nORCASLICER")
    verze = lambda cesta: (re.search(r'^# version = "([^"]+)"', open(cesta, encoding="utf-8").read(3000), re.M) or [None, None])[1]
    nova = verze(os.path.join(SLOZKA, "Orca plugin", "centauri_plotter_any.py"))
    try:
        v_orce = verze(os.path.join(ORCA, "centauri_plotter_any", "centauri_plotter_any.py"))
    except OSError:
        v_orce = None
    if over(v_orce, f"plugin Plotter {v_orce} je nainstalovaný", "plugin Plotter v Orce chybí, nainstaluj ho podle návodu ve složce Orca plugin", pozor) and v_orce != nova:
        radek("nové", f"ve složce je verze {nova}, v Orce {v_orce}")
    print("        Že se záložka Plotter opravdu otevře, se podívej přímo v Orce.")


def main():
    print("KONTROLA PO AKTUALIZACI (jen čte, nic nemění)")
    nastaveni = None
    try:
        nastaveni = tiskarna()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as chyba:
        over(False, "", f"kontrola tiskárny se nedokončila ({type(chyba).__name__}: {chyba})")
    orca()
    print()
    if chyby:
        print("VÝSLEDEK: NĚCO CHYBÍ.\nS nasazeným krytem teď netiskni, nekresli ani nenajížděj domů. Nejdřív oprav řádky CHYBA podle návodu.")
    elif pozor:
        print("VÝSLEDEK: NASTAVENÍ TISKÁRNY SEDÍ, ale podívej se na řádky POZOR. Než budeš kreslit, vyřeš je podle návodu.")
    else:
        print("VÝSLEDEK: VŠECHNO SEDÍ.\nPrvní najetí domů po aktualizaci udělej u tiskárny: hlava má jet dopředu, 6 cm zpátky a teprve potom doprava.")
    if nastaveni and not chyby:
        kam = os.path.join(POVELY, "zaloha z tiskarny")
        os.makedirs(kam, exist_ok=True)
        with open(os.path.join(kam, "printer.cfg"), "w", encoding="utf-8") as f:
            f.write(nastaveni)
        print("Záloha nastavení tiskárny je uložená ve složce Tiskarna povely/zaloha z tiskarny.")
    return 1 if chyby else 2 if pozor else 0


if __name__ == "__main__":
    kod = main()
    if sys.stdin.isatty():
        input("\nStiskni Enter pro zavření okna. ")
    sys.exit(kod)
