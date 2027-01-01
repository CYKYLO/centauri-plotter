# /// script
# requires-python = ">=3.12"
# dependencies = []
#
# [tool.orcaslicer.plugin]
# name = "Centauri Plotter"
# description = "Draws text, images, photos and SVG with a pencil on an Elegoo Centauri Carbon running COSMOS (Klipper). Saves a G-code file, or sends it to the printer and starts it; the file first waits for your confirmation on the printer screen."
# author = "Automatic Centauri Plotter"
# version = "0.12.1"
# ///
# SPDX-License-Identifier: GPL-3.0-or-later
# This file is built by zdroj/sestavit.py. Edit the files in zdroj, not this one.
import http.client
import json
import os
import re
import time

import orca

BED_MM = 256.0
MIN_Z_MM = 1.0
# Holder v4 (pencil in front, inside the cover): the nozzle must stay away from the left and front stops, the cover has little room there.
LOW = {"X": 5.0, "Y": 5.0, "Z": MIN_Z_MM}
INSERT_Z = 90.0  # mm: the pencil is up to 80 mm long and slides into the groove from below
PLAIN = {"M400", "G90", "M84", "PAUSE_BASE", "M104 S0", "M140 S0", "M106 S0", "M220 S100", "M221 S100"}
CALM, NORMAL = "SET_VELOCITY_LIMIT ACCEL=1500 SQUARE_CORNER_VELOCITY=3", "RESET_VELOCITY_LIMIT"
MOVE = re.compile(r"G1((?: [XYZF]-?\d+(?:\.\d+)?)+)")
GUARD = re.compile(r"SET_GCODE_VARIABLE MACRO=([A-Z][A-Z_]{2,39}) VARIABLE=plotter VALUE=1")
SCREEN = re.compile(r'(?:SET_DISPLAY_TEXT|RESPOND TYPE=command) MSG="[^"\n]*"')


def check_gcode(text):
    """Independent check of a finished file. Returns None, or (line number, Czech reason, English reason)."""
    if not text.isascii():
        return 0, "soubor obsahuje znaky, které tiskárna nezná", "the file has characters the printer does not know"
    lines = text.splitlines()
    servo = "; mode: servo" in lines[:5]
    macros = [m[1] for m in map(GUARD.fullmatch, lines) if m]
    if servo and (len(macros) != 2 or macros[0] == macros[1]):
        return 0, "chybí pojistka povelů pro tužku", "the guard for the pencil commands is missing"
    up, down = macros if servo else (None, None)
    pos = {"X": None, "Y": None, "Z": None}
    guards = pauses = homed = drawn = 0
    inserted = False       # servo: the pencil stays in the holder, the question before homing is enough. No servo: it goes in after homing
    step = 0               # homing order: 1 = Y done, 2 = moved away from the front, 3 = X done, homed after Z
    pencil_up = False      # servo: known only after the first "up" command
    calm = False           # drawing with reduced acceleration
    # the lowest height is the drawing height; between lines the Z axis lifts, the servo moves only before and after drawing
    heights = [float(v) for line in lines for v in re.findall(r"^G1 Z(\d+(?:\.\d+)?)", line)]
    draw_z = min(heights, default=0.0)
    for number, raw in enumerate(lines, 1):
        code = raw.split(";", 1)[0].strip() if raw.lstrip().startswith(";") else raw.strip()
        if not code:
            continue
        if GUARD.fullmatch(code):
            guards += 1
        elif servo and code in (up, down):
            if guards < 2:
                return number, "povel pro tužku je před pojistkou", "a pencil command comes before the guard"
            if code == down and not homed:
                return number, "tužka by šla dolů před najetím domů", "the pencil would go down before homing"
            if code == down and not inserted:
                return number, "tužka by šla dolů dřív, než ji vložíš", "the pencil would go down before it is inserted"
            if code == down and not pencil_up:
                return number, "servo by šlo dolů dvakrát po sobě", "the servo would go down twice in a row"
            if code == down and (pos["Z"] is None or pos["Z"] <= draw_z):
                return number, "servo by spustilo tužku až na papíře", "the servo would lower the pencil right on the paper"
            pencil_up = code == up
        elif code in ("G28 Y", "G28 X", "G28 Z"):
            if not pauses or (servo and not pencil_up):
                return number, "najetí domů bez potvrzení a tužky nahoře", "homing without confirmation and the pencil up"
            if code != {0: "G28 Y", 2: "G28 X", 3: "G28 Z"}.get(step):
                return number, "najetí domů ve špatném pořadí (Y, odjet od předu, X, Z)", "homing in the wrong order (Y, away from the front, X, Z)"
            step += 1
            homed = step == 4
        elif code == "G28":
            return number, "najetí domů musí jít po osách (G28 Y, G1 Y60, G28 X, G28 Z)", "homing must go axis by axis (G28 Y, G1 Y60, G28 X, G28 Z)"
        elif code in PLAIN or SCREEN.fullmatch(code) or re.fullmatch(r"G4 P\d{1,5}", code):
            if code == "PAUSE_BASE" and homed:
                # the pencil goes in or out from below, hands are under the head: the pencil must be up and the head high
                if (servo and not pencil_up) or pos["Z"] is None or pos["Z"] < INSERT_Z:
                    return number, "zastavení na vložení nebo výměnu s tužkou dole nebo nízko", "a stop to insert or change the pencil with it down or too low"
            pauses += code == "PAUSE_BASE"
            inserted = inserted or (code == "PAUSE_BASE" and (servo or bool(homed)))
        elif code in (CALM, NORMAL):
            calm = code == CALM
        elif step == 1:
            if code != "G1 Y60 F6000":
                return number, "po najetí Y chybí odjetí od předního okraje (G1 Y60 F6000)", "after homing Y the move away from the front (G1 Y60 F6000) is missing"
            step = 2
        elif step in (2, 3) and MOVE.fullmatch(code):
            return number, "pohyb uprostřed najíždění domů", "a move in the middle of homing"
        elif match := MOVE.fullmatch(code):
            if not homed:
                return number, "pohyb před najetím domů", "a move before homing"
            words = {w[0]: float(w[1:]) for w in match[1].split()}
            if words.get("Z") == draw_z == pos["Z"]:
                return number, "mezi čarami chybí zvednutí tužky", "the pencil is not lifted between lines"
            for axis, low in LOW.items():
                if axis in words:
                    if not low <= words[axis] <= BED_MM:
                        return number, f"osa {axis} mimo rozsah", f"axis {axis} is out of range"
                    pos[axis] = words[axis]
            if "F" in words and not 60 <= words["F"] <= 18000:
                return number, "rychlost mimo rozsah", "the speed is out of range"
            if "X" in words or "Y" in words:
                if "Z" in words:
                    return number, "pohyb do strany zároveň s výškou", "a sideways move together with a height change"
                touching = pos["Z"] is None or pos["Z"] <= draw_z
                if touching and servo and pencil_up:
                    return number, "kreslení s tužkou nahoře", "drawing with the pencil up"
                if touching and not inserted:
                    return number, "kreslení dřív, než vložíš tužku", "drawing before the pencil is inserted"
                drawn += touching
        else:
            return number, f"neznámý příkaz {code[:30]}", f"unknown command {code[:30]}"
    if not drawn:
        return 0, "v souboru není žádná kresba", "the file draws nothing"
    if calm:
        return 0, "na konci by zůstalo snížené zrychlení", "the acceleration would stay reduced at the end"
    if servo and not pencil_up:
        return 0, "na konci by tužka zůstala dole", "the pencil would stay down at the end"
    return None

PAGE = r"""<!doctype html>
<html lang="cs">
<head>
<meta charset="utf-8">
<title>Plotter</title>
<style>
  /* ---- tokens: Paleta.svetla / Paleta.temna of the Cenovka glass system ---- */
  :root{
    --ink:#25201e;--muted:#423731;--line:rgb(74 49 33/.15);--rim:rgb(255 253 246/.51);--edge:rgb(255 254 247/.84);--shade:rgb(57 40 28/.19);
    --gloss:rgb(255 251 242/.45);--gloss2:rgb(255 251 242/.225);
    --frame:rgb(247 234 219/.23);--rail:rgb(241 222 206/.48);--card:rgb(250 242 232/.46);--raised:rgb(255 249 243/.81);--inner:rgb(255 250 245/.37);--surface:#f6ece2;
    --primary:#261e1b;--primary-ink:#fffaf5;--primary-hover:#403530;--pick:#fff9f3;--pick-ink:#241b17;
    --coral:#a43c27;--teal:#09644f;--ochre:#996300;--teal13:rgb(9 100 79/.13);
    --stin:35 21 14;--pozadi:#ab8e76;--thumb:rgb(74 49 33/.38);--track:rgb(74 49 33/.26);
    --chev:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%2325201e' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
    --tick:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath d='M2.4 6.3l2.4 2.4 4.8-5.2' fill='none' stroke='%23fffaf5' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
    --msg-err-bg:rgb(255 241 236/.92);--msg-done-bg:rgb(233 249 243/.92);
    --mute:var(--muted);--accent:var(--teal);
    color-scheme:light;
  }
  html[data-skin=dark]{
    --ink:#fff6e9;--muted:#e5d5c7;--line:rgb(243 221 198/.19);--rim:rgb(255 236 212/.31);--edge:rgb(255 242 225/.49);--shade:rgb(11 6 5/.30);
    --gloss:rgb(255 237 213/.13);--gloss2:rgb(255 237 213/.065);
    --frame:rgb(42 31 29/.52);--rail:rgb(45 32 30/.59);--card:rgb(47 36 34/.53);--raised:rgb(80 67 61/.82);--inner:rgb(78 61 56/.49);--surface:#3b302c;
    --primary:#f3ddca;--primary-ink:#231a16;--primary-hover:#fff0e0;--pick:#f9eee0;--pick-ink:#241b17;
    --coral:#ff9177;--teal:#75dac0;--ochre:#f1be58;--teal13:rgb(117 218 192/.13);
    --stin:10 4 3;--pozadi:#40322b;--thumb:rgb(243 221 198/.34);--track:rgb(243 221 198/.30);
    --chev:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%23fff6e9' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
    --tick:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath d='M2.4 6.3l2.4 2.4 4.8-5.2' fill='none' stroke='%23231a16' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
    --msg-err-bg:rgb(70 33 27/.88);--msg-done-bg:rgb(24 62 52/.88);
    color-scheme:dark;
  }
  @media (prefers-reduced-transparency:reduce){
    :root,html[data-skin=dark]{--frame:var(--surface);--rail:var(--surface);--card:var(--surface);--gloss:transparent;--gloss2:transparent;--raised:var(--surface);--msg-err-bg:var(--surface);--msg-done-bg:var(--surface)}
  }
  *{box-sizing:border-box}
  [hidden]{display:none!important}
  html,html body{margin:0;height:100%;overflow:hidden;background:var(--pozadi);color:var(--ink);font:13px/1.4 -apple-system,BlinkMacSystemFont,"SF Pro Text","Helvetica Neue",Arial,sans-serif;-webkit-font-smoothing:antialiased}
  html body{background:transparent}
  /* Pozadi: one static fixed layer (base colour, 3 radial gradients, 1 linear, dark overlay) */
  #bgfx{position:fixed;inset:0;z-index:-1;pointer-events:none;
    background:
      linear-gradient(to bottom right,rgb(73 48 37/.35) 0,transparent 43%,rgb(162 101 63/.24) 76%,transparent 100%),
      radial-gradient(circle 460px at 70% 12%,rgb(255 236 210/.40),transparent),
      radial-gradient(circle 640px at 85% 78%,rgb(150 85 50/.55),transparent),
      radial-gradient(circle 620px at 18% 20%,rgb(255 214 170/.55),transparent),
      var(--pozadi)}
  html[data-skin=dark] #bgfx{background:
      linear-gradient(rgb(0 0 0/.42),rgb(0 0 0/.42)),
      linear-gradient(to bottom right,rgb(73 48 37/.35) 0,transparent 43%,rgb(162 101 63/.24) 76%,transparent 100%),
      radial-gradient(circle 460px at 70% 12%,rgb(255 236 210/.40),transparent),
      radial-gradient(circle 640px at 85% 78%,rgb(150 85 50/.55),transparent),
      radial-gradient(circle 620px at 18% 20%,rgb(255 214 170/.55),transparent),
      var(--pozadi)}
  main{display:grid;grid-template-columns:340px minmax(0,1fr);grid-template-rows:minmax(0,1fr);gap:14px;height:100vh;padding:14px}
  /* glass = translucent fill + gloss gradient + 1px gradient edge (masked pseudo-element) */
  .card,.rail,.frame{position:relative;background:linear-gradient(to bottom right,var(--gloss) 0,transparent 30%,transparent 75%,var(--gloss2) 100%),var(--fill)}
  .card::before,.rail::before,.frame::before{content:"";position:absolute;inset:0;border-radius:inherit;padding:1px;pointer-events:none;
    background:linear-gradient(to bottom right,var(--edge),var(--rim),var(--shade));
    -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);
    -webkit-mask-composite:xor;mask-composite:exclude}
  .card{--fill:var(--card);border-radius:20px;padding:16px 18px}
  .rail{--fill:var(--rail);border-radius:22px;box-shadow:0 7px 10px rgb(var(--stin)/.17)}
  .frame{--fill:var(--frame);border-radius:34px;box-shadow:0 22px 36px rgb(var(--stin)/.22)}
  aside{display:flex;flex-direction:column;gap:14px;min-width:0;min-height:0}
  .list{flex:1;min-height:0;overflow-x:hidden;overflow-y:scroll;margin-right:-10px;padding-right:4px;display:flex;flex-direction:column;gap:14px}
  .list>section{flex:none}
  html ::-webkit-scrollbar{width:6px;height:6px}
  html ::-webkit-scrollbar-track{background:transparent}
  html ::-webkit-scrollbar-thumb{background:var(--thumb);border-radius:3px}
  .save{padding:14px 18px;flex:none}
  html h2{display:flex;align-items:center;gap:10px;margin:0 0 2px;font-size:14px;font-weight:700;letter-spacing:-.34px;color:var(--ink);line-height:26px}
  .ic{flex:none;display:grid;place-items:center;width:26px;height:26px;border-radius:9px;background:var(--teal13);color:var(--teal)}
  .ic svg{width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
  label{display:block;font-size:11px;font-weight:500;line-height:1.3;color:var(--muted);margin:10px 0 4px}
  html input[type=number],html input[type=text],html select,html textarea{display:block;width:100%;height:32px;font-family:inherit;font-size:13px;line-height:1.2;padding:0 10px;margin:0;border:1px solid var(--line);border-radius:10px;background-color:var(--inner);color:var(--ink);outline:0;appearance:none;-webkit-appearance:none}
  html input[type=number],html input[type=text]{background-color:var(--raised)}
  html textarea{height:auto;min-height:64px;padding:8px 10px;resize:vertical;line-height:1.4;background-color:var(--raised)}
  html select{padding-right:28px;background-color:var(--raised);background-image:var(--chev);background-repeat:no-repeat;background-position:right 11px center;background-size:10px 6px;cursor:pointer;text-overflow:ellipsis}
  html input[type=number]{-moz-appearance:textfield}
  html input[type=number]::-webkit-inner-spin-button,html input[type=number]::-webkit-outer-spin-button{-webkit-appearance:none;margin:0}
  html input:focus,html select:focus,html textarea:focus{border-color:var(--teal)}
  html :focus-visible{outline:2px solid var(--teal)!important;outline-offset:2px}
  html input[type=text]{font-variant-numeric:normal}
  .row{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 10px;align-items:end}
  .check{display:flex;align-items:center;gap:9px;color:var(--ink);font-size:13px;font-weight:400;margin:12px 0 0;cursor:pointer}
  html input[type=checkbox]{flex:none;appearance:none;-webkit-appearance:none;width:18px;height:18px;margin:0;padding:0;border:1px solid var(--line);border-radius:6px;background:var(--raised) center/12px 12px no-repeat;cursor:pointer;display:grid}
  html input[type=checkbox]:checked{background-color:var(--teal);background-image:var(--tick);border-color:var(--teal)}
  .tabs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:2px;padding:3px;margin:8px 0 0;border:1px solid var(--line);border-radius:999px;background:var(--inner)}
  html .tabs button{height:28px;min-width:0;padding:0 2px;margin:0;font:inherit;font-size:12px;font-weight:500;letter-spacing:-.1px;border:0;border-radius:999px;background:transparent;color:var(--ink);cursor:pointer;filter:none;white-space:nowrap;transition:transform .1s ease-out}
  html .tabs button:hover{background:var(--line);filter:none}
  html .tabs button[aria-selected=true]{background:var(--pick);color:var(--pick-ink);font-weight:700;box-shadow:0 0 0 1px var(--rim)}
  html input[type=range]{display:block;width:100%;height:20px;margin:2px 0 0;padding:0;border:0;background:transparent;appearance:none;-webkit-appearance:none;cursor:pointer}
  html input[type=range]::-webkit-slider-runnable-track{height:4px;border-radius:2px;background:var(--track)}
  html input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:16px;height:16px;margin-top:-6px;border-radius:50%;background:var(--teal);border:2px solid var(--pick);box-shadow:0 0 0 1px var(--line)}
  html input[type=file]{display:block;width:100%;height:auto;padding:0;margin:0;border:0;background:transparent;font-size:12px;color:var(--muted);border-radius:0}
  html input[type=file]::file-selector-button{height:30px;margin:0 10px 0 0;padding:0 14px;font:inherit;font-size:12px;font-weight:700;color:var(--ink);background:var(--raised);border:1px solid var(--rim);border-radius:999px;cursor:pointer}
  html input[type=file]::file-selector-button:hover{background:var(--surface)}
  html button{font:inherit;filter:none;margin:0;cursor:pointer;transition:transform .1s ease-out,background-color .1s ease-out}
  html button:hover{filter:none}
  html .primary,html .secondary{display:inline-flex;align-items:center;justify-content:center;height:38px;padding:0 16px;font-size:12px;font-weight:700;letter-spacing:.1px;border-radius:999px}
  html .primary{display:flex;width:100%;border:1px solid var(--primary);background:var(--primary);color:var(--primary-ink)}
  html .primary:hover:not(:disabled){background:var(--primary-hover);border-color:var(--primary-hover)}
  html .secondary{height:34px;border:1px solid var(--rim);background:var(--raised);color:var(--ink)}
  html .secondary:hover:not(:disabled){background:var(--surface)}
  html .primary:active:not(:disabled),html .secondary:active:not(:disabled){transform:scale(.97)}
  html .primary:disabled{background:var(--inner);border-color:var(--line);color:var(--muted);opacity:1;cursor:not-allowed}
  html .secondary:disabled{opacity:.7;cursor:not-allowed}
  .hint{overflow-wrap:anywhere;font-size:11px;line-height:1.45;color:var(--muted);margin:8px 0 0}
  html .toolsel.seg{display:grid;grid-auto-columns:1fr;margin-bottom:4px}
  html .toolsel.seg button{height:32px}
  .colrow{display:flex;align-items:center;gap:9px;margin-top:8px;font-size:13px;color:var(--ink)}
  .colrow span{flex:1;min-width:0;overflow-wrap:anywhere}
  .colrow input[type=color]{flex:none;width:34px;height:24px;padding:0;border:1px solid var(--line);border-radius:6px;background:none;cursor:pointer}
  .colrow button{flex:none;min-width:34px}
  .btns{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
  details{margin-top:12px}
  summary{cursor:pointer;font-size:12px;font-weight:600;color:var(--muted)}
  #head{display:block;width:100%;height:110px;margin-top:10px;border:1px solid var(--line);border-radius:14px;background:var(--inner)}
  #head text{font:11px -apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif;fill:var(--ink)}
  #head .m{fill:var(--muted)}
  .save .hint{margin-top:8px;max-height:48px;overflow-y:auto}
  .save .hint:empty{display:none}
  .save #send{width:100%;margin-top:8px}
  .save details{margin-top:8px}
  .save #addr{margin-top:8px}
  .stage{display:flex;flex-direction:column;gap:14px;min-width:0;min-height:0}
  .stats{display:flex;align-items:center;gap:22px;flex:none;height:56px;padding:0 18px;color:var(--muted);font-size:11px;white-space:nowrap}
  .stats span{font-size:11px;font-weight:500}
  .stats b{font-size:18px;font-weight:800;letter-spacing:-.6px;color:var(--ink);font-variant-numeric:tabular-nums}
  .stats select{width:auto;min-width:112px;height:30px;margin-left:auto;font-size:12px}
  .scene{flex:1;min-height:0;display:flex;flex-direction:column}
  .canvaswrap{position:relative;flex:1;min-height:0;padding:14px;overflow:hidden}
  canvas#bed{position:absolute;display:block;background:transparent;cursor:grab}
  canvas#bed.drag{cursor:grabbing}
  .legend{flex:none;display:flex;gap:6px 20px;padding:0 24px 12px;font-size:11px;font-weight:500;color:var(--ink);flex-wrap:wrap;justify-content:center}
  .legend>span{display:inline-flex;align-items:center;gap:7px}
  .legend i{position:relative;flex:none;width:30px;height:16px;border-radius:5px;background:#fffaf4;box-shadow:inset 0 0 0 1px rgb(74 49 33/.22)}
  .legend i::after{content:"";position:absolute;left:6px;right:6px;top:50%;margin-top:-1px;border-top:2px solid #25201e}
  .legend i.trv::after{border-top:2px dashed #996300}
  .legend i.pap::after{top:3px;bottom:3px;left:6px;right:6px;margin:0;border:1.5px solid #09644f;background:rgb(9 100 79/.07)}
  .legend i.out::after{top:3px;bottom:3px;left:6px;right:6px;margin:0;border:1px solid #a43c27;background:rgb(164 60 39/.18)}
  .msg{flex:none;min-height:38px;max-height:78px;overflow-y:auto;margin:0 14px 14px;padding:9px 16px;border-radius:20px;border:1px solid var(--line);background:var(--inner);color:var(--ink);overflow-wrap:anywhere;display:flex;align-items:center}
  .msg:empty{visibility:hidden}
  .msg.err{background:var(--msg-err-bg);border-color:var(--coral);color:var(--coral)}
  .msg.done{background:var(--msg-done-bg);border-color:var(--teal);color:var(--teal)}
  @media (prefers-reduced-motion:reduce){html button,html .tabs button{transition:none}html .primary:active:not(:disabled),html .secondary:active:not(:disabled){transform:none}}
  /* ---- simulace pohybu ---- */
  .seg{display:inline-grid;grid-auto-flow:column;gap:2px;padding:3px;border:1px solid var(--line);border-radius:999px;background:var(--inner)}
  html .seg button{height:26px;min-width:0;padding:0 12px;margin:0;font:inherit;font-size:12px;font-weight:500;border:0;border-radius:999px;background:transparent;color:var(--ink);cursor:pointer;white-space:nowrap}
  html .seg button:hover{background:var(--line)}
  html .seg button[aria-pressed=true]{background:var(--pick);color:var(--pick-ink);font-weight:700;box-shadow:0 0 0 1px var(--rim)}
  .stats #vwSeg{margin-left:auto}.stats #vwSeg+select{margin-left:12px}
  @media (max-width:1180px){.stats{gap:12px;padding:0 12px}.stats>span:nth-child(3)>span{display:none}html .stats #vwSeg button{padding:0 9px}.stats select{min-width:92px}}
  canvas#simc{position:absolute;display:block;background:transparent}
  .simbar{flex:none;padding:0 18px 4px;font-size:12px;color:var(--muted)}
  .simverd{margin:0 0 8px;padding:7px 12px;border-radius:14px;border:1px solid var(--line);background:var(--inner);color:var(--ink);font-weight:600;line-height:1.35;overflow-wrap:anywhere}
  .simverd.ok{border-color:var(--teal);color:var(--teal);background:var(--msg-done-bg)}
  .simverd.tight{border-color:var(--ochre);color:var(--ochre)}
  .simverd.hit{border-color:var(--coral);color:var(--coral);background:var(--msg-err-bg)}
  .simverd:before{font-weight:800;margin-right:6px}.simverd.ok:before{content:"✓"}.simverd.tight:before{content:"▲"}.simverd.hit:before{content:"✕"}
  .simctl{display:flex;align-items:center;gap:10px}
  .simctl .secondary{height:30px;padding:0 14px}
  #simPlay{min-width:104px}
  .simsl{position:relative;flex:1;min-width:80px}
  .simtk{position:relative;height:8px;margin:-2px 8px 0}
  .simtk i{position:absolute;left:calc(var(--p)*100%);top:0;width:3px;height:7px;margin-left:-1px;border-radius:1px;background:var(--teal)}
  .simtk i.tight{background:var(--ochre)}.simtk i.hit{background:var(--coral)}.simtk i.w{height:9px;width:4px}
  .siminf{display:flex;flex-wrap:wrap;gap:2px 16px;margin:4px 0 0;font-variant-numeric:tabular-nums}
  .siminf #simPh{font-weight:700;color:var(--ink)}.siminf #simTm{margin-left:auto}
  details#simDt{margin-top:6px}
  #simDt .row2{display:flex;align-items:center;gap:10px;margin:8px 0 4px}
  #simDt .row2 label{margin:0}
  html #simdoor{width:auto;min-width:140px;height:28px}
  .simcl{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
  html .chip{height:26px;padding:0 10px;font-size:11.5px;font-weight:600;border-radius:999px;border:1px solid var(--line);background:var(--raised);color:var(--ink)}
  html .chip:before{margin-right:5px}
  html .chip.ok:before{content:"●";color:var(--teal)}html .chip.tight:before{content:"▲";color:var(--ochre)}html .chip.hit{border-color:var(--coral);color:var(--coral)}html .chip.hit:before{content:"✕"}
  #simTb{width:100%;border-collapse:separate;border-spacing:6px 0;table-layout:fixed;font-size:11.5px}
  #simTb th{font-weight:700;text-align:left;color:var(--ink);padding:0 0 3px}
  #simTb td{padding:5px 8px;border:1px solid var(--line);border-radius:10px;background:var(--inner);color:var(--ink);vertical-align:top}
  #simTb td.on{box-shadow:0 0 0 1.5px var(--teal)}#simTb td.tight{color:var(--ochre)}#simTb td.hit{color:var(--coral);font-weight:700}
  .simnote{margin:6px 0 0}
</style>
<script>
/* theme: Orca stamps data-orca-theme="dark|light" on <html> and swaps it live (WebViewHostDialog.cpp host_theme_apply_js);
   fallbacks: luminance of --orca-bg, then prefers-color-scheme. Result goes to our own data-skin attribute. */
(()=>{const R=document.documentElement; let cur='';
const lum=v=>{ let m=v.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i), c;
  if(m){ const s=m[1].length===3?m[1].replace(/./g,'$&$&'):m[1]; c=[0,2,4].map(i=>parseInt(s.substr(i,2),16)); }
  else if((m=v.match(/^rgba?\(([^)]*)\)/i))) c=m[1].split(/[ ,\/]+/).slice(0,3).map(Number); else return null;
  if(c.some(isNaN)) return null;
  const f=x=>{ x/=255; return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4); }; return .2126*f(c[0])+.7152*f(c[1])+.0722*f(c[2]); };
const mq=window.matchMedia?matchMedia('(prefers-color-scheme: dark)'):null;
function set(){ const a=R.getAttribute('data-orca-theme'); let s;
  if(a==='dark'||a==='light') s=a;
  else { const l=lum(getComputedStyle(R).getPropertyValue('--orca-bg').trim()); s=l!==null?(l<.2?'dark':'light'):(mq&&mq.matches?'dark':'light'); }
  if(s!==cur){ cur=s; R.setAttribute('data-skin',s); window.dispatchEvent(new Event('skinchange')); } }
set(); new MutationObserver(set).observe(R,{attributes:true,attributeFilter:['data-orca-theme']});
new MutationObserver(set).observe(document.head,{childList:true,subtree:true,characterData:true});
if(mq&&mq.addEventListener) mq.addEventListener('change',set);
})();
</script>
</head>
<body>
<div id="bgfx" aria-hidden="true"></div>
<main>
<aside>
<div class="list">
  <section class="card">
    <h2><i class="ic"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M11 2.5l2.5 2.5-8 8-3.2.7.7-3.2z"/><path d="M9.5 4l2.5 2.5"/></svg></i><span>Co kreslit</span></h2>
    <div class="tabs" role="tablist">
      <button type="button" role="tab" data-src="text" aria-selected="true">Text</button>
      <button type="button" role="tab" data-src="image" aria-selected="false">Obrázek</button>
      <button type="button" role="tab" data-src="photo" aria-selected="false">Fotka</button>
      <button type="button" role="tab" data-src="svg" aria-selected="false">SVG</button>
      <button type="button" role="tab" data-src="test" aria-selected="false">Test</button>
    </div>
    <div class="pane" data-pane="text">
      <label for="txt">Text</label>
      <textarea id="txt">Ahoj</textarea>
      <div class="row">
        <div><label for="font">Písmo</label>
          <select id="font"><option>Arial</option><option>Helvetica Neue</option><option>Arial Black</option><option>Georgia</option><option>Courier New</option><option>Futura</option><option>Times New Roman</option><option>Comic Sans MS</option><option>Impact</option><option>Snell Roundhand</option></select></div>
        <div><label for="weight">Tloušťka písma</label>
          <select id="weight"><option value="400">Normální</option><option value="700" selected>Tučné</option></select></div>
      </div>
    </div>
    <div class="pane" data-pane="image" hidden>
      <label for="imgfile">Černobílá kresba nebo logo (PNG, JPG)</label>
      <input type="file" id="imgfile" accept="image/*">
      <label for="thr">Co se bere jako tmavé</label>
      <input type="range" id="thr" min="10" max="245" value="128">
      <label class="check"><input type="checkbox" id="inv"> <span>Prohodit světlé a tmavé</span></label>
    </div>
    <div class="pane" data-pane="photo" hidden>
      <label for="photofile">Fotka (JPG, PNG)</label>
      <input type="file" id="photofile" accept="image/*">
      <div class="row">
        <div><label for="pstyle">Styl</label>
          <select id="pstyle"><option value="hatch">Šrafování</option><option value="squiggle">Vlnovky</option></select></div>
        <div><label for="pspace">Rozestup čar (mm)</label><input type="number" id="pspace" value="1.2" min="0.4" max="5" step="0.1"></div>
      </div>
      <label for="ptones">Počet tónů (jen šrafování)</label><input type="number" id="ptones" value="4" min="1" max="5" step="1">
      <label for="pbright">Jas</label>
      <input type="range" id="pbright" min="-50" max="50" value="0">
      <label for="pcontrast">Kontrast</label>
      <input type="range" id="pcontrast" min="50" max="250" value="130">
      <div class="row">
        <div><label for="pct">Oříznout nahoře (%)</label><input type="number" id="pct" value="0" min="0" max="90"></div>
        <div><label for="pcb">Oříznout dole (%)</label><input type="number" id="pcb" value="0" min="0" max="90"></div>
        <div><label for="pcl">Oříznout vlevo (%)</label><input type="number" id="pcl" value="0" min="0" max="90"></div>
        <div><label for="pcr">Oříznout vpravo (%)</label><input type="number" id="pcr" value="0" min="0" max="90"></div>
      </div>
    </div>
    <div class="pane" data-pane="svg" hidden>
      <label for="svgfile">Soubor SVG</label>
      <input type="file" id="svgfile" accept=".svg,image/svg+xml">
    </div>
    <div class="pane" data-pane="test" hidden>
      <p class="hint">Čtverec 30 × 30 mm s křížkem. Nakresli ho jako první a zkontroluj přítlak a polohu.</p>
    </div>
  </section>

  <section class="card">
    <h2><i class="ic"><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="1.5" y="5" width="13" height="6" rx="1.2"/><path d="M4.5 5v2.5M7 5v3.5M9.5 5v2.5M12 5v3.5"/></svg></i><span>Velikost a styl</span></h2>
    <div class="row">
      <div><label for="w">Šířka kresby (mm)</label><input type="number" id="w" value="120" min="5" max="250"></div>
      <div><label for="pen">Šířka stopy tužky (mm)</label><input type="number" id="pen" value="0.7" min="0.1" max="3" step="0.05"></div>
    </div>
    <label class="check"><input type="checkbox" id="outline" checked> <span>Obrysy</span></label>
    <label class="check"><input type="checkbox" id="fill"> <span>Vyplnit plochy šrafováním</span></label>
    <div class="row">
      <div><label for="hang">Úhel šrafování (°)</label><input type="number" id="hang" value="45" min="0" max="179" step="5"></div>
      <div><label for="minlen">Vynechat čáry kratší než (mm)</label><input type="number" id="minlen" value="0.4" min="0" max="5" step="0.1"></div>
    </div>
  </section>

  <section class="card">
    <h2><i class="ic"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="5.5" cy="6" r="3.7"/><circle cx="10.5" cy="6" r="3.7"/><circle cx="8" cy="10.3" r="3.7"/></svg></i><span>Barvy</span></h2>
    <label class="check"><input type="checkbox" id="colors"> <span>Zastavit na výměnu barvy</span></label>
    <div id="colorbox" hidden>
      <p class="hint" id="nocolor" hidden>Fotka a test se kreslí jednou barvou.</p>
      <div id="maxbox"><label for="maxcol">Nejvíc barev</label><input type="number" id="maxcol" value="4" min="2" max="8" step="1"></div>
      <div id="colorlist"></div>
      <p class="hint">Kreslí se shora dolů. Mezi barvami hlava odjede doprostřed a počká, až vyměníš náplň. Všechny náplně nastav předem v měrce na stejnou výšku. Text se dělí po řádcích.</p>
    </div>
  </section>

  <section class="card">
    <h2><i class="ic"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 1.5h5.5l3 3v10H4z"/><path d="M9.5 1.5v3h3"/></svg></i><span>Umístění</span></h2>
    <p class="hint">Kresbu přetáhni myší v náhledu, nebo zadej čísla.</p>
    <div class="row">
      <div><label for="px">Kresba zleva (mm)</label><input type="number" id="px" value="50"></div>
      <div><label for="py">Kresba zepředu (mm)</label><input type="number" id="py" value="60"></div>
    </div>
    <label for="paper">Papír</label>
    <select id="paper"><option value="">Žádný</option><option value="148x210">A5 na výšku</option><option value="210x148" selected>A5 na šířku</option><option value="105x148">A6 na výšku</option><option value="148x105">A6 na šířku</option><option value="max">Co největší</option><option value="own">Vlastní rozměr</option></select>
    <p class="hint" id="papersize" hidden></p>
    <div id="ownbox" hidden>
      <div class="row">
        <div><label for="paperw">Šířka papíru (mm)</label><input type="number" id="paperw" value="210" min="20" max="256"></div>
        <div><label for="paperh">Výška papíru (mm)</label><input type="number" id="paperh" value="220" min="20" max="256"></div>
      </div>
      <p class="hint" id="paperhint"></p>
    </div>
    <div class="row">
      <div><label for="paperx">Papír zleva (mm)</label><input type="number" id="paperx" value="3"></div>
      <div><label for="papery">Papír zepředu (mm)</label><input type="number" id="papery" value="20"></div>
    </div>
    <div class="btns"><button class="secondary" id="center" type="button">Na střed papíru</button><button class="secondary" id="front" type="button">Papír dopředu</button></div>
  </section>

  <section class="card">
    <h2><i class="ic"><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="1.8" width="10" height="5" rx="1.6"/><path d="M8 6.8v6.2M6.5 13h3"/></svg></i><span>Držák tužky</span></h2>
    <input type="hidden" id="tool" value="napln">
    <div class="seg toolsel" id="toolsel" role="group"><button type="button" data-tool="napln" aria-pressed="true">Náplň, tužka</button><button type="button" data-tool="fix" aria-pressed="false">Fix</button></div>
    <p class="hint fixonly" hidden>Fix do průměru 8,6 mm se upíná rovnou do drážky, bez mezikusu. Silnější se nevejde. Nakresli Test a polohu oprav.</p>
    <p class="hint">Poloha hrotu, výška trysky a šířka stopy se pamatují pro každou volbu zvlášť.</p>
    <label for="mode">Jak se tužka zvedá</label>
    <select id="mode"><option value="servo" selected>Se servem</option><option value="z">Bez serva</option></select>
    <p class="hint servo">Servo tužku spustí před kreslením a zvedne po něm. Mezi čarami ji zvedá osa Z, jako při tisku.</p>
    <p class="hint zonly">Bez serva nastav hrot asi 4 mm pod trysku, když je jezdec dole na dorazu.</p>
    <p class="hint servo">Se servem nastav hrot asi 5 mm nad trysku, když je tužka nahoře.</p>
    <div class="servo">
      <div class="row">
        <div><label for="cup">Povel nahoru</label><input type="text" id="cup" value="TUZKA_NAHORU" spellcheck="false"></div>
        <div><label for="cdown">Povel dolů</label><input type="text" id="cdown" value="TUZKA_DOLU" spellcheck="false"></div>
        <div><label for="wup">Čekat po zvednutí (ms)</label><input type="number" id="wup" value="200" min="0" max="5000" step="50"></div>
        <div><label for="wdown">Čekat po spuštění (ms)</label><input type="number" id="wdown" value="400" min="0" max="5000" step="50"></div>
      </div>
      <p class="hint">Oba povely musí být nastavené v tiskárně. Když chybí, soubor se hned na začátku zastaví.</p>
    </div>
    <div class="row">
      <div><label for="zdraw">Výška trysky při kreslení (mm)</label><input type="number" id="zdraw" value="2" min="1" max="30" step="0.05"></div>
      <div><label for="zhop">Zvednutí mezi čarami (mm)</label><input type="number" id="zhop" value="5" min="0.5" max="20" step="0.1"></div>
    </div>
    <p class="hint">Tužka má jedno pevné místo vlevo vpředu v krytu (držák v4). Drží ji destička na dva šrouby.</p>
    <svg id="head" viewBox="0 0 294 110" role="img" aria-label="Pohled na hlavu shora"></svg>
    <p class="hint" id="reach"></p>
    <details>
      <summary>Upřesnit podle nakresleného testu</summary>
      <div class="row">
        <div><label for="corx">Čtverec vyšel víc vpravo o (mm)</label><input type="number" id="corx" value="0" step="0.1"></div>
        <div><label for="cory">Čtverec vyšel víc vzadu o (mm)</label><input type="number" id="cory" value="0" step="0.1"></div>
      </div>
      <p class="hint">Vlevo nebo vpředu zadej číslo s minusem.</p>
      <button class="secondary" id="corbtn" type="button" style="margin-top:12px">Opravit polohu</button>
      <div class="row">
        <div><label for="offx">Hrot od trysky do strany X (mm)</label><input type="number" id="offx" value="-22.4" step="0.1"></div>
        <div><label for="offy">Hrot od trysky dopředu Y (mm)</label><input type="number" id="offy" value="-32.8" step="0.1"></div>
      </div>
      <p class="hint">Tyhle dvě vzdálenosti jsou zatím odhad z modelu. Opraví se samy podle testu.</p>
    </details>
    <div class="row">
      <div><label for="vdraw">Rychlost kreslení (mm/s)</label><input type="number" id="vdraw" value="50" min="5" max="150" step="5"></div>
      <div><label for="vtravel">Rychlost přejezdu (mm/s)</label><input type="number" id="vtravel" value="150" min="20" max="300" step="10"></div>
    </div>
  </section>

</div>
  <section class="rail save">
    <button class="primary" id="export" type="button">Uložit soubor pro tiskárnu</button>
    <button class="secondary" id="send" type="button">Odeslat do tiskárny</button>
    <p class="hint servo">Po odeslání se tiskárna na displeji zeptá na papír. Kreslit začne, až to potvrdíš.</p>
    <p class="hint zonly">Po odeslání se tiskárna na displeji ozve. Hlava se nepohne, dokud to nepotvrdíš.</p>
    <p class="hint" id="where"></p>
    <details id="addrbox"><summary>Adresa tiskárny</summary>
      <input type="text" id="addr" aria-label="Adresa tiskárny" placeholder="192.168.1.50" spellcheck="false" autocomplete="off">
      <p class="hint">Najdeš ji na displeji tiskárny v nastavení sítě.</p>
    </details>
  </section>
</aside>

<div class="stage">
  <div class="stats rail">
    <span><b id="sLines">0</b> <span>čar</span></span>
    <span><b id="sSize">0 × 0</b> mm</span>
    <span><span>asi</span> <b id="sTime">0</b> min</span>
    <div class="seg" id="vwSeg" role="group"><button type="button" id="vwPrev" aria-pressed="true">Náhled</button><button type="button" id="vwSim" aria-pressed="false">Simulace</button></div>
    <select id="lang" aria-label="Jazyk / Language"><option value="cs">Čeština</option><option value="en">English</option></select>
  </div>
  <div class="scene frame">
  <div class="canvaswrap"><canvas id="bed" width="800" height="800"></canvas><canvas id="simc" hidden></canvas></div>
  <div class="simbar" id="simbar" hidden>
    <p class="simverd" id="simVerd" role="status"></p>
    <div class="simctl">
      <button class="secondary" id="simPlay" type="button"></button>
      <div class="simsl"><input type="range" id="simT" min="0" max="1000" value="0" step="1"><div class="simtk" id="simTk" aria-hidden="true"></div></div>
      <div class="seg" id="simSpd" role="group"><button type="button" data-v="1">1×</button><button type="button" data-v="5" aria-pressed="true">5×</button><button type="button" data-v="20">20×</button><button type="button" data-v="60">60×</button></div>
      <button class="secondary" id="simRst" type="button"></button>
    </div>
    <div class="siminf"><span id="simPh"></span><span id="simPos"></span><span id="simTm"></span></div>
    <details id="simDt"><summary>Odstupy podle modelu</summary>
      <div class="row2"><label for="simdoor" id="simdoorL">Dvířka</label><select id="simdoor"><option value="0">otevřená</option><option value="1">zavřená</option><option value="2">zavřená s rámem</option></select></div>
      <table id="simTb"></table>
      <div class="simcl" id="simCl"></div>
      <p class="hint" id="simMg"></p>
    </details>
    <p class="hint simnote">Rozměry jsou z modelu na internetu. Skutečná tiskárna se může lišit.</p>
  </div>
  <div class="legend">
    <span><i></i><span>kreslení</span></span>
    <span><i class="trv"></i><span>přejezd se zvednutou tužkou</span></span>
    <span><i class="pap"></i><span>papír</span></span>
    <span><i class="out"></i><span>sem tužka nedosáhne</span></span>
  </div>
  <div class="msg" id="msg" role="status"></div>
  </div>
</div>
</main>
<script>
(() => {
const BED = 256;
const $ = id => document.getElementById(id);
const PEN = [-22.4,-32.8]; // the one place of the tip from the nozzle (CAD model of holder v4b, pencil 8 mm thick; 7 mm: -32.3)
const HOLDER = 'v4';        // settings are saved under this name; the ones of other holders stay next to them untouched
let oldSettings = {};
// what sits in the groove: a refill in its insert (or a pencil), or a felt pen; each keeps its own tip place, height and line width
const TOOL_IDS=['offx','offy','zdraw','pen'];
const TOOLS={napln:{offx:PEN[0],offy:PEN[1],zdraw:2,pen:0.7}, fix:{offx:PEN[0],offy:-33.2,zdraw:2,pen:0.4}}; // felt pen 8.6 mm straight in the groove
let tools={};
const keepTool=()=>{ tools[$('tool').value]=Object.fromEntries(TOOL_IDS.map(id=>[id,$(id).value])); };
function useTool(t){
  keepTool(); $('tool').value=t;
  const v=tools[t]||TOOLS[t]; for(const id of TOOL_IDS) $(id).value=v[id];
}
const NOZZLE = {x0:5,y0:5}; // with the pencil in, the nozzle stays away from the left and front stops; kontrola.py checks the same
const SAVE_IDS = ['txt','font','weight','w','outline','fill','pen','hang','px','py','paper','paperx','papery','paperw','paperh','mode','cup','cdown','wup','wdown','zdraw','zhop','offx','offy','tool','simdoor','colors','maxcol','vdraw','vtravel','minlen','thr','inv','pstyle','pspace','ptones','pbright','pcontrast','pct','pcb','pcl','pcr','lang','addr'];
let srcType='text', imageEl=null, svgDoc=null, photoEl=null, names={};
let result={paths:[],w:0,h:0}, placed=[], problem=null, saving=false;
const num = id => parseFloat(String($(id).value).replace(',','.'));

/* ---------- languages: Czech is the source text ---------- */
const EN = {"Co kreslit": "What to draw", "Obrázek": "Image", "Fotka": "Photo", "Písmo": "Font", "Tloušťka písma": "Weight", "Normální": "Regular", "Tučné": "Bold", "Černobílá kresba nebo logo (PNG, JPG)": "Black and white drawing or logo (PNG, JPG)", "Co se bere jako tmavé": "What counts as dark", "Prohodit světlé a tmavé": "Swap light and dark", "Fotka (JPG, PNG)": "Photo (JPG, PNG)", "Styl": "Style", "Šrafování": "Hatching", "Vlnovky": "Waves", "Rozestup čar (mm)": "Line spacing (mm)", "Počet tónů (jen šrafování)": "Number of tones (hatching only)", "Jas": "Brightness", "Kontrast": "Contrast", "Oříznout nahoře (%)": "Crop top (%)", "Oříznout dole (%)": "Crop bottom (%)", "Oříznout vlevo (%)": "Crop left (%)", "Oříznout vpravo (%)": "Crop right (%)", "Soubor SVG": "SVG file", "Čtverec 30 × 30 mm s křížkem. Nakresli ho jako první a zkontroluj přítlak a polohu.": "A 30 × 30 mm square with a cross. Draw it first and check the pressure and position.", "Velikost a styl": "Size and style", "Šířka kresby (mm)": "Drawing width (mm)", "Šířka stopy tužky (mm)": "Pencil line width (mm)", "Obrysy": "Outlines", "Vyplnit plochy šrafováním": "Fill areas with hatching", "Úhel šrafování (°)": "Hatching angle (°)", "Vynechat čáry kratší než (mm)": "Skip lines shorter than (mm)", "Umístění": "Position", "Kresbu přetáhni myší v náhledu, nebo zadej čísla.": "Drag the drawing in the preview, or enter numbers.", "Kresba zleva (mm)": "Drawing from left (mm)", "Kresba zepředu (mm)": "Drawing from front (mm)", "Papír": "Paper", "Žádný": "None", "A5 na výšku": "A5 portrait", "A5 na šířku": "A5 landscape", "A6 na výšku": "A6 portrait", "A6 na šířku": "A6 landscape", "Papír zleva (mm)": "Paper from left (mm)", "Papír zepředu (mm)": "Paper from front (mm)", "Na střed papíru": "Center on paper", "Držák tužky": "Pencil holder", "Jak se tužka zvedá": "How the pencil lifts", "Se servem": "With a servo", "Bez serva": "Without a servo", "Povel nahoru": "Command for up", "Povel dolů": "Command for down", "Čekat po zvednutí (ms)": "Wait after lifting (ms)", "Čekat po spuštění (ms)": "Wait after lowering (ms)", "Oba povely musí být nastavené v tiskárně. Když chybí, soubor se hned na začátku zastaví.": "Both commands must be set up in the printer. If one is missing, the file stops at the very start.", "Výška trysky při kreslení (mm)": "Nozzle height while drawing (mm)", "Zvednutí mezi čarami (mm)": "Lift between lines (mm)", "Hrot od trysky do strany X (mm)": "Tip from nozzle, sideways X (mm)", "Hrot od trysky dopředu Y (mm)": "Tip from nozzle, forward Y (mm)", "Rychlost kreslení (mm/s)": "Drawing speed (mm/s)", "Rychlost přejezdu (mm/s)": "Travel speed (mm/s)", "Uložit soubor pro tiskárnu": "Save the printer file", "čar": "lines", "asi": "about", "kreslení": "drawing", "přejezd se zvednutou tužkou": "travel with the pencil up", "papír": "paper", "sem tužka nedosáhne": "out of the pencil's reach", "Zadej šířku kresby.": "Enter the drawing width.", "Napiš text.": "Type some text.", "Vyber soubor.": "Choose a file.", "Výška trysky při kreslení musí být 1 až 30 mm.": "The nozzle height while drawing must be 1 to 30 mm.", "Vzdálenost hrotu od trysky musí být nejvýš 80 mm.": "The tip can be at most 80 mm from the nozzle.", "Rychlost kreslení musí být 5 až 150 a přejezdu 20 až 300 mm/s.": "Drawing speed must be 5 to 150 and travel speed 20 to 300 mm/s.", "Zvednutí mezi čarami musí být 0,5 až 20 mm.": "The lift between lines must be 0.5 to 20 mm.", "Čekání musí být 0 až 5000 ms.": "The waits must be 0 to 5000 ms.", "Povely pro tužku smí mít jen velká písmena bez diakritiky a podtržítka a musí se lišit.": "The pencil commands may use only capital letters A to Z and underscores, and must differ.", "Není co kreslit.": "There is nothing to draw.", "Část kresby leží tam, kam tužka nedosáhne. Posuň ji nebo zmenši.": "Part of the drawing is out of the pencil's reach. Move it or make it smaller.", "Připraveno k uložení.": "Ready to save.", "Ukládám…": "Saving…", "Uloženo:": "Saved:", "Ukládá se do:": "Saves to:", "Soubor se nepodařilo otevřít. Fotky HEIC nejdřív ulož jako JPG.": "The file could not be opened. Save HEIC photos as JPG first.", "Kresba je příliš velká na zpracování. Zmenši šířku.": "The drawing is too large to process. Reduce the width.", "Ořez je příliš velký, z fotky nic nezbylo.": "The crop is too large, nothing is left of the photo.", "Soubor neobsahuje SVG.": "The file contains no SVG.", "V SVG jsem nenašel žádné čáry ani tvary.": "No lines or shapes were found in the SVG.", "V obrázku nic tmavého není. Zkus posunout práh.": "Nothing in the image counts as dark. Move the slider.", "Z fotky nevyšly žádné čáry. Sniž jas nebo zvyš kontrast.": "The photo gave no lines. Lower the brightness or raise the contrast.", "tryska": "nozzle", "tužka": "pencil", "vpředu": "front", "Tužka dosáhne: zleva {a} až {b} mm, zepředu {c} až {d} mm": "The pencil reaches: {a} to {b} mm from the left, {c} to {d} mm from the front", "Upřesnit podle nakresleného testu": "Fine-tune using the drawn test", "Čtverec vyšel víc vpravo o (mm)": "The square came out further right by (mm)", "Čtverec vyšel víc vzadu o (mm)": "The square came out further back by (mm)", "Vlevo nebo vpředu zadej číslo s minusem.": "For left or front, enter a negative number.", "Opravit polohu": "Correct the position", "Poloha tužky opravena.": "Pencil position corrected.", "Připraveno k uložení. Na část papíru tužka nedosáhne.": "Ready to save. The pencil cannot reach part of the paper.", "Co největší": "As large as possible", "Vlastní rozměr": "Custom size", "Šířka papíru (mm)": "Paper width (mm)", "Výška papíru (mm)": "Paper height (mm)", "Papír dopředu": "Paper to the front", "Celá A4 se nevejde. Zkrať ji na {n} mm.": "A full A4 sheet does not fit. Cut it to {n} mm.", "Rozměr papíru: {a} × {b} mm": "Paper size: {a} × {b} mm", "Rozměr papíru musí být 20 až 256 mm.": "The paper size must be 20 to 256 mm.", "Zadej polohu papíru.": "Enter the paper position.", "Papír přesahuje podložku.": "The paper goes past the bed.", "Na část papíru tužka nedosáhne.": "The pencil cannot reach part of the paper.", "Se servem nastav hrot asi 5 mm nad trysku, když je tužka nahoře.": "With a servo, set the tip about 5 mm above the nozzle while the pencil is up.", "Bez serva nastav hrot asi 4 mm pod trysku, když je jezdec dole na dorazu.": "Without a servo, set the tip about 4 mm below the nozzle while the slider rests on its bottom stop.", "Tyhle dvě vzdálenosti jsou zatím odhad z modelu. Opraví se samy podle testu.": "These two distances are an estimate from the model for now. The test correction updates them.", "Odeslat do tiskárny": "Send to the printer", "Adresa tiskárny": "Printer address", "Nejdřív zadej adresu tiskárny.": "Enter the printer address first.", "Odeslat jde jen z Orcy.": "Sending works only inside Orca.", "Odesílám do tiskárny…": "Sending to the printer…", "Barvy": "Colours", "Zastavit na výměnu barvy": "Stop to change the colour", "Fotka a test se kreslí jednou barvou.": "A photo and the test are drawn in one colour.", "Nejvíc barev": "Most colours", "Kreslí se shora dolů. Mezi barvami hlava odjede doprostřed a počká, až vyměníš náplň. Všechny náplně nastav předem v měrce na stejnou výšku. Text se dělí po řádcích.": "Drawn from top to bottom. Between colours the head goes to the middle and waits until you change the refill. Set all refills to the same height in the gauge first. Text is split by lines.", "Kreslit": "Draw", "Barva náplně": "Refill colour", "Řádek": "Line", "Kreslit dřív": "Draw earlier", "bílá": "white", "černá": "black", "šedá": "grey", "červená": "red", "růžová": "pink", "hnědá": "brown", "oranžová": "orange", "žlutá": "yellow", "zelená": "green", "tyrkysová": "turquoise", "modrá": "blue", "fialová": "purple", "Náplň, tužka": "Refill, pencil", "Fix": "Felt pen", "fix": "felt pen", "Fix do průměru 8,6 mm se upíná rovnou do drážky, bez mezikusu. Silnější se nevejde. Nakresli Test a polohu oprav.": "A felt pen up to 8.6 mm thick goes straight into the groove, without the adapter. A thicker one does not fit. Draw the Test and correct the position.", "Poloha hrotu, výška trysky a šířka stopy se pamatují pro každou volbu zvlášť.": "Tip position, nozzle height and line width are remembered for each choice separately.", "Servo tužku spustí před kreslením a zvedne po něm. Mezi čarami ji zvedá osa Z, jako při tisku.": "The servo lowers the pencil before drawing and lifts it afterwards. Between lines the Z axis lifts it, as in printing.", "Najdeš ji na displeji tiskárny v nastavení sítě.": "You find it on the printer screen in the network settings.", "Odesláno. Na displeji tiskárny potvrď, že můžeš kreslit.": "Sent. Confirm on the printer screen that it can draw.", "Soubor je v tiskárně, ale spuštění nepotvrdila. Podívej se na displej, soubor:": "The file is on the printer, but the start was not confirmed. Look at its screen, file:", "Po odeslání se tiskárna na displeji zeptá na papír. Kreslit začne, až to potvrdíš.": "After sending, the printer asks for the paper on its screen. It starts drawing when you confirm.", "Po odeslání se tiskárna na displeji ozve. Hlava se nepohne, dokud to nepotvrdíš.": "After sending, the printer asks on its screen. The head does not move until you confirm.", "Tužka má jedno pevné místo vlevo vpředu v krytu (držák v4). Drží ji destička na dva šrouby.": "The pencil has one fixed place, front left inside the cover (holder v4). A plate with two screws holds it.", "Náhled": "Preview", "Simulace": "Simulation", "Zobrazení": "View", "Přehrát": "Play", "Pozastavit": "Pause", "Znovu od začátku": "Restart", "Čas simulace": "Simulation time", "Rychlost": "Speed", "Dvířka": "Door", "otevřená": "open", "zavřená": "closed", "zavřená s rámem": "closed with frame", "Odstupy podle modelu": "Clearances from the model", "Počítám…": "Calculating…", "(podle modelu)": "(according to the model)", "z": "of", "Najíždí domů": "Homing", "Přejíždí": "Travelling", "Kreslí": "Drawing", "Odjíždí": "Leaving", "Zvedá tužku": "Lifting the pencil", "Spouští tužku": "Lowering the pencil", "Čeká": "Waiting", "Čeká na potvrzení": "Waiting for confirmation", "při najíždění domů": "while homing", "při přejezdu": "while travelling", "při kreslení": "while drawing", "při odjezdu": "while leaving", "při zvedání tužky": "while lifting the pencil", "při spouštění tužky": "while lowering the pencil", "při čekání": "while waiting", "při čekání na potvrzení": "while waiting for confirmation", "Narazí: {a} {b}, chybí {c} mm": "Collision: {a} {b}, {c} mm missing", "Těsné: {a} mm {b}, {c}": "Tight: {a} mm {b}, {c}", "Celý soubor projde bez nárazu, nejméně místa: {a} mm {b}": "The whole file runs without a collision, least room: {a} mm {b}", "{a}: narazí, chybí {b} mm": "{a}: collision, {b} mm missing", "{a} {b} mm, {c}": "{a} {b} mm, {c}", "volno": "clear", "těsně": "tight", "narazí, chybí {a} mm": "collision, {a} mm missing", "Těsně = méně než {a} mm (nejistota rozměrů).": "Tight = less than {a} mm (uncertainty of the dimensions).", "Tryska X {a} Y {b} · Tužka X {c} Y {d} mm": "Nozzle X {a} Y {b} · Pencil X {c} Y {d} mm", "Nejblíž: {a} {b} mm": "Nearest: {a} {b} mm", "stěrač": "wiper", "dvířka": "door", "rám dvířek": "door frame", "▼ vpředu": "▼ front", "Rozměry jsou z modelu na internetu. Skutečná tiskárna se může lišit.": "Dimensions come from a model found on the internet. The real printer may differ.", "vlevo": "left", "vpravo": "right", "vzadu": "rear", "u stěrače": "at the wiper", "u dvířek": "at the door", "u rámu dvířek": "at the door frame", "Vlevo": "Left", "Vpravo": "Right", "Vzadu": "Rear", "Vpředu": "Front", "Stěrač trysky": "Nozzle wiper", "Dvířka s rámem": "Door with frame", "levá stěna": "left wall", "pravá stěna": "right wall", "zadní stěna": "rear wall", "přední hrana": "front edge", "hlava": "head", "držák": "holder", "servo": "servo", "páčka serva": "servo lever", "horní lišta": "top strip", "žádná překážka": "no obstacle", "Nejblíž: {a} {b}": "Nearest: {a} {b}", "narazí": "collision", "stojka vlevo": "left upright", "závěs vlevo": "left hinge strip", "stojka vpravo": "right upright", "lišta vpravo": "right strip", "kryt hlavy": "head cover", "objímka s tužkou": "sleeve with the pencil", "dvířka s rámem": "door with frame", "Předběžné rozměry.": "Preliminary dimensions.", "Přední sloupek": "Front post", "u předního sloupku": "at the front post", "přední sloupek vlevo": "front post left", "přední sloupek vpravo": "front post right", "kryt a držák v4": "cover and holder v4", "stojka rámu vlevo": "frame upright left", "závěs rámu vlevo": "frame hinge strip left", "stojka rámu vpravo": "frame upright right", "lišta rámu vpravo": "frame strip right", "odpadní zásobník": "purge box", "Najíždění domů se počítá z polohy hlavy X {a} až {b} mm. Před spuštěním posuň hlavu zhruba doprostřed. Horní rám tiskárny simulace nehlídá.": "Homing is checked from head positions X {a} to {b} mm. Move the head roughly to the middle before you start. The upper frame of the printer is not checked.", "nejmenší místo": "least room"};
const lang = () => $('lang').value;
const tr = s => lang()==='en' && EN[s] ? EN[s] : s;
const textNodes=[];
function collectTexts(){
  const w=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for(let n;(n=w.nextNode());){ const p=n.parentElement.closest('script,style,textarea,#msg,#where,#lang,#font,#head,#reach,#papersize,#paperhint,#colorlist'); const t=n.nodeValue.trim(); if(!p && t && /\p{L}/u.test(t)) textNodes.push([n,t]); }
}
function applyLang(){ document.documentElement.lang=lang(); for(const [n,t] of textNodes) n.nodeValue=n.nodeValue.replace(n.nodeValue.trim(), tr(t)); }

/* ---------- settings ---------- */
// the page bridge of Orca offers only postMessage and onMessage; it may appear a moment after the page starts
let host = null;
const findHost = () => window.orca && typeof window.orca.postMessage==='function' && typeof window.orca.onMessage==='function' ? window.orca : null;
function load(all){
  const own=all&&all[HOLDER]; oldSettings=Object.assign({},all); delete oldSettings[HOLDER];
  const s=own||(all&&all.v3)||all; // first start with v4: address, language and the rest come from v3
  for(const id of SAVE_IDS){ if(!s || !(id in s)) continue; const el=$(id); if(el.type==='checkbox') el.checked=!!s[id]; else el.value=s[id]; }
  if(!TOOLS[$('tool').value]) $('tool').value='napln';
  tools=own&&own.tools?Object.assign({},own.tools):{};
  // settings from another holder: its tip position, heights and servo waits are wrong here, start from the defaults
  if(s && !own){ const v=TOOLS[$('tool').value]; for(const id of TOOL_IDS) $(id).value=v[id]; $('zhop').value=5; $('wup').value=200; $('wdown').value=400; if($('paper').value) paperFront(); }
  // the servo is on the head since 0.12.0: switch older settings to it once, later choices stay
  if(s && !(own&&own.servoSet)) $('mode').value='servo';
  if(s && ['text','test'].includes(s.srcType)) setTab(s.srcType);
}
let saveT=null;
function save(){
  clearTimeout(saveT);
  saveT=setTimeout(()=>{
    const s={srcType,servoSet:1}; for(const id of SAVE_IDS){ const el=$(id); s[id]=el.type==='checkbox'?el.checked:el.value; }
    keepTool(); s.tools=tools;
    const all=Object.assign({},oldSettings,{[HOLDER]:s});
    if(host) host.postMessage({command:'config',data:all});
    else try{ localStorage.setItem('plotter',JSON.stringify(all)); }catch(e){}
  },400);
}
function setTab(t){
  srcType=t;
  document.querySelectorAll('.tabs button').forEach(b=>b.setAttribute('aria-selected', b.dataset.src===t));
  document.querySelectorAll('.pane').forEach(p=>p.hidden = p.dataset.pane!==t);
}
function showMode(){
  const servo=$('mode').value==='servo';
  document.querySelectorAll('.servo').forEach(e=>e.hidden=!servo);
  const isFix=$('tool').value==='fix';
  document.querySelectorAll('.fixonly').forEach(e=>e.hidden=!isFix);
  document.querySelectorAll('#toolsel button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.tool===$('tool').value));
  document.querySelectorAll('.zonly').forEach(e=>e.hidden=servo);
  $('ownbox').hidden=$('paper').value!=='own'; renderColors();
}
/* Geometry, tracing and stroke ordering come from the Centauri plotter app, version 1. */
/* ---------- geometry helpers ---------- */
function rdp(pts, eps){
  if(pts.length<3) return pts;
  const keep = new Uint8Array(pts.length); keep[0]=keep[pts.length-1]=1;
  const stack=[[0,pts.length-1]];
  while(stack.length){
    const [a,b]=stack.pop(); const [ax,ay]=pts[a],[bx,by]=pts[b];
    const dx=bx-ax, dy=by-ay, L=Math.hypot(dx,dy);
    let md=-1, mi=-1;
    for(let i=a+1;i<b;i++){
      const d = L>1e-9 ? Math.abs(dy*(pts[i][0]-ax)-dx*(pts[i][1]-ay))/L : Math.hypot(pts[i][0]-ax,pts[i][1]-ay);
      if(d>md){md=d;mi=i;}
    }
    if(md>eps){ keep[mi]=1; stack.push([a,mi],[mi,b]); }
  }
  return pts.filter((_,i)=>keep[i]);
}
function pathLen(p){ let s=0; for(let i=1;i<p.length;i++) s+=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]); return s; }

/* marching squares on binary mask -> closed loops (pixel coords)
   grey(x,y): signed darkness, > 0 inside; places the line between two pixels exactly, not just in the middle */
function contours(mask, W, H, grey){
  // padded access
  const at=(x,y)=> (x<0||y<0||x>=W||y>=H)?0:mask[y*W+x];
  const adj = new Map();
  const K=2*H+8;                              // doubled coords (>= -2) -> non-negative integer key
  const key=(x2,y2)=>(x2+2)*K+(y2+2);
  const link=(a,b)=>{ (adj.get(a)||adj.set(a,[]).get(a)).push(b); (adj.get(b)||adj.set(b,[]).get(b)).push(a); };
  // cell (x,y) has corners pixel centers (x,y),(x+1,y),(x+1,y+1),(x,y+1); range -1..W-1
  for(let y=-1;y<H;y++){
    for(let x=-1;x<W;x++){
      const tl=at(x,y),tr=at(x+1,y),br=at(x+1,y+1),bl=at(x,y+1);
      const c=tl<<3|tr<<2|br<<1|bl; if(c===0||c===15) continue;
      // edge midpoints in doubled coords
      const T=key(2*x+1,2*y), R=key(2*x+2,2*y+1), B=key(2*x+1,2*y+2), L=key(2*x,2*y+1);
      switch(c){
        case 1: case 14: link(L,B); break;
        case 2: case 13: link(B,R); break;
        case 3: case 12: link(L,R); break;
        case 4: case 11: link(T,R); break;
        case 6: case 9: link(T,B); break;
        case 7: case 8: link(L,T); break;
        case 5: link(L,T); link(B,R); break;
        case 10: link(T,R); link(L,B); break;
      }
    }
  }
  const point=k=>{
    const x2=Math.floor(k/K)-2, y2=k%K-2;
    if(!grey) return [x2/2+0.5, y2/2+0.5];
    const across=x2&1, ax=across?(x2-1)/2:x2/2, ay=across?y2/2:(y2-1)/2;
    const a=grey(ax,ay), b=across?grey(ax+1,ay):grey(ax,ay+1), t=a===b?0.5:Math.min(1,Math.max(0,a/(a-b)));
    return across?[ax+t+0.5, ay+0.5]:[ax+0.5, ay+t+0.5];
  };
  const seen=new Set(), loops=[];
  for(const start of adj.keys()){
    if(seen.has(start)) continue;
    const loop=[]; let prev=null, cur=start;
    while(cur!==undefined && !seen.has(cur)){
      seen.add(cur);
      loop.push(point(cur));
      const n=adj.get(cur); const nx = n[0]!==prev? n[0] : n[1];
      prev=cur; cur=nx;
    }
    if(loop.length>2){ loop.push(loop[0]); loops.push(loop); }
  }
  return loops;
}

/* A traced curve has small teeth and the head rattles on them.
   Taubin smoothing (does not shrink the shape); no point moves more than shift pixels. */
function smoothLoop(loop, shift, passes){
  const n=loop.length-1; if(n<8) return loop;          // first point == last point
  let X=Float64Array.from({length:n},(_,i)=>loop[i][0]), Y=Float64Array.from({length:n},(_,i)=>loop[i][1]), U=new Float64Array(n), V=new Float64Array(n);
  for(let k=0;k<passes*2;k++){
    const w=k&1?-0.53:0.5;
    for(let i=0;i<n;i++){
      const a=i?i-1:n-1, b=i+1<n?i+1:0;
      const x=X[i]+w*((X[a]+X[b])/2-X[i])-loop[i][0], y=Y[i]+w*((Y[a]+Y[b])/2-Y[i])-loop[i][1];
      const d=Math.hypot(x,y), c=d>shift?shift/d:1;
      U[i]=loop[i][0]+x*c; V[i]=loop[i][1]+y*c;
    }
    [X,U]=[U,X]; [Y,V]=[V,Y];
  }
  const out=Array.from(X,(x,i)=>[x,Y[i]]); out.push(out[0]);
  return out;
}

/* hatch lines over mask at angle; returns segments in pixel coords */
function hatch(mask, W, H, spacingPx, angDeg){
  const a=angDeg*Math.PI/180, ca=Math.cos(a), sa=Math.sin(a);
  // direction d=(ca,sa), normal n=(-sa,ca)
  const corners=[[0,0],[W,0],[0,H],[W,H]];
  const ns=corners.map(([x,y])=>-sa*x+ca*y), ds=corners.map(([x,y])=>ca*x+sa*y);
  const nMin=Math.min(...ns), nMax=Math.max(...ns), dMin=Math.min(...ds), dMax=Math.max(...ds);
  const segs=[]; const step=0.5;
  for(let n=nMin+spacingPx/2; n<nMax; n+=spacingPx){
    let inRun=false, s0=null, last=null;
    for(let d=dMin; d<=dMax; d+=step){
      const x=ca*d - sa*n, y=sa*d + ca*n;
      const xi=x|0, yi=y|0;
      const v = (x>=0&&y>=0&&xi<W&&yi<H) ? mask[yi*W+xi] : 0;
      if(v && !inRun){ inRun=true; s0=[x,y]; }
      if(!v && inRun){ inRun=false; segs.push([s0,last]); }
      if(v) last=[x,y];
    }
    if(inRun) segs.push([s0,last]);
  }
  return segs;
}

/* ---------- sources -> mask / vectors ---------- */
const RES = 10; // px per mm for raster work
function maskFromCanvas(ctx, W, H, thr, inv, grey){
  const d=ctx.getImageData(0,0,W,H).data; const m=new Uint8Array(W*H);
  for(let i=0;i<W*H;i++){
    const a=d[i*4+3]/255; const g=(0.299*d[i*4]+0.587*d[i*4+1]+0.114*d[i*4+2])*a + 255*(1-a);
    let dark = g<thr; if(inv) dark=!dark; m[i]=dark?1:0; if(grey) grey[i]=inv?g-thr:thr-g;
  }
  return m;
}

function buildText(wmm){
  const text=$('txt').value.replace(/\s+$/,''); if(!text) return null;
  const lines=text.split('\n'); const font=`${$('weight').value} 200px "${$('font').value}"`;
  const c=document.createElement('canvas'), x=c.getContext('2d'); x.font=font;
  let maxW=0, asc=0, desc=0;
  for(const l of lines){ const m=x.measureText(l||' '); maxW=Math.max(maxW, m.actualBoundingBoxLeft+m.actualBoundingBoxRight); asc=Math.max(asc,m.actualBoundingBoxAscent); desc=Math.max(desc,m.actualBoundingBoxDescent); }
  const lh=200*1.15; const pad=20;
  const srcW=maxW+pad*2, srcH=asc+desc+lh*(lines.length-1)+pad*2;
  const scale = (wmm*RES)/maxW; const W=Math.round(srcW*scale), H=Math.round(srcH*scale);
  if(W*H>9e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
  c.width=W; c.height=H; x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.scale(scale,scale);
  x.font=font; x.fillStyle='#000'; x.textBaseline='alphabetic';
  lines.forEach((l,i)=>{ const m=x.measureText(l||' '); x.fillText(l, pad+m.actualBoundingBoxLeft, pad+asc+i*lh); });
  const whole=trimmedRaster(c, W, H, 128, false); if(whole.error||!colorsOn()) return whole;
  const layers=[];
  lines.forEach((l,i)=>{ if(!l.trim()) return;
    x.setTransform(1,0,0,1,0,0); x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.scale(scale,scale); x.fillStyle='#000';
    x.fillText(l, pad+x.measureText(l).actualBoundingBoxLeft, pad+asc+i*lh);
    const r=trimmedRaster(c, W, H, 128, false, whole.box); if(r.error) return;
    const n=layers.length; layers.push({key:'radek'+n,color:LINE_COLORS[n%LINE_COLORS.length],line:i+1,mask:r.mask,at:r.at}); });
  return {layers, W:whole.W, H:whole.H, w:whole.W/RES, h:whole.H/RES};
}
function buildImage(wmm){
  if(!imageEl) return null;
  const W=Math.round(wmm*RES), H=Math.round(W*imageEl.naturalHeight/imageEl.naturalWidth);
  if(W*H>9e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
  const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d');
  x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.drawImage(imageEl,0,0,W,H);
  return trimmedRaster(c, W, H, num('thr'), $('inv').checked);
}
function trimmedRaster(c, W, H, thr, inv, box){
  const grey=new Float32Array(W*H), m=maskFromCanvas(c.getContext('2d'), W, H, thr, inv, grey);
  let x0=W,y0=H,x1=-1,y1=-1;
  for(let y=0;y<H;y++) for(let x=0;x<W;x++) if(m[y*W+x]){ if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y; }
  if(x1<0) return {error:'V obrázku nic tmavého není. Zkus posunout práh.'};
  if(box) [x0,y0,x1,y1]=box;
  const tw=x1-x0+1, th=y1-y0+1, t=new Uint8Array(tw*th);
  for(let y=0;y<th;y++) t.set(m.subarray((y+y0)*W+x0,(y+y0)*W+x0+tw), y*tw);
  // the trimmed-off neighbours are still needed at the edges
  const at=(x,y)=>{ x+=x0; y+=y0; return x<0||y<0||x>=W||y>=H ? -128 : grey[y*W+x]; };
  return {mask:t, W:tw, H:th, at, box:[x0,y0,x1,y1]};
}
/* Grey edge averaged with its neighbours: a soft edge gives the exact place of the line. Thin lines keep their own value. */
const softEdge=at=>(x,y)=>{
  const own=at(x,y); let s=0;
  for(let i=-1;i<=1;i++) for(let j=-1;j<=1;j++) s+=at(x+i,y+j)*(2-Math.abs(i))*(2-Math.abs(j));
  s/=16; return (s>0)===(own>0) ? s : own;
};
function rasterToPaths(r){
  const paths=[]; const toMm=([x,y])=>[x/RES, (r.H-y)/RES];
  if($('outline').checked){
    for(const loop of contours(r.mask, r.W, r.H, r.at&&softEdge(r.at))) paths.push(rdp((r.at?smoothLoop(loop,0.3,40):smoothLoop(loop,0.7,20)).map(toMm), 0.01));
  }
  if($('fill').checked){
    const sp=Math.max(0.1,num('pen'))*RES;
    for(const [a,b] of hatch(r.mask, r.W, r.H, sp, -num('hang'))) paths.push([toMm(a),toMm(b)]);
  }
  return {paths, w:r.W/RES, h:r.H/RES};
}

/* SVG: sample geometry in root user space */
function parseSvg(text){
  // The file is untrusted: keep only plain shapes, no scripts, handlers, links or styles that load anything
  const parsed=new DOMParser().parseFromString(text,'image/svg+xml').documentElement;
  if(!parsed||parsed.localName!=='svg') return {error:'Soubor neobsahuje SVG.'};
  const KEEP=new Set(['svg','g','path','line','polyline','polygon','rect','circle','ellipse','defs','clipPath','mask','symbol','marker','pattern','use','style']);
  for(const el of [...parsed.querySelectorAll('*')]) if(!KEEP.has(el.localName)) el.remove();
  for(const el of [parsed,...parsed.querySelectorAll('*')]) for(const at of [...el.attributes])
    if(/^on/i.test(at.localName) || (at.localName==='href' && !at.value.startsWith('#')) || /url\(\s*['"]?(?!#)/i.test(at.value)) el.removeAttributeNode(at);
  for(const st of parsed.querySelectorAll('style')) if(/@import|url\(/i.test(st.textContent)) st.remove();
  const box=document.createElement('div');
  box.style.cssText='position:absolute;left:-10000px;top:0;width:1000px;height:1000px;opacity:0;pointer-events:none';
  const root=box.appendChild(document.importNode(parsed,true)); document.body.appendChild(box);
  if(!root.getScreenCTM()){ box.remove(); return {error:'Soubor neobsahuje SVG.'}; }
  let bb; try{ bb=root.getBBox(); }catch(e){ bb={width:100,height:100}; }
  const rootInv=root.getScreenCTM().inverse();
  const span=Math.max(bb.width,bb.height)||100; const step=span/800;
  const strokes=[], fills=[], colors=[];
  for(const el of root.querySelectorAll('path,line,polyline,polygon,rect,circle,ellipse')){
    if(el.closest('defs,clipPath,mask,symbol,marker,pattern')) continue;
    const cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden') continue;
    let L; try{ L=el.getTotalLength(); }catch(e){ continue; }
    if(!(L>0)) continue;
    const m=rootInv.multiply(el.getScreenCTM());
    const n=Math.min(20000, Math.ceil(L/step)+1);
    const pts=[]; let prevRaw=null; let cur=[];
    const st=L/(n-1);
    for(let i=0;i<n;i++){
      const p=el.getPointAtLength(Math.min(L,i*st));
      if(prevRaw && Math.hypot(p.x-prevRaw.x,p.y-prevRaw.y)>st*1.6){ if(cur.length>1) pts.push(cur); cur=[]; }
      prevRaw=p;
      cur.push([m.a*p.x+m.c*p.y+m.e, m.b*p.x+m.d*p.y+m.f]);
    }
    if(cur.length>1) pts.push(cur);
    strokes.push(...pts);
    const fillC=['line','polyline'].includes(el.localName)?null:cssColor(cs.fill,cs.fillOpacity), lineC=parseFloat(cs.strokeWidth)===0?null:cssColor(cs.stroke,cs.strokeOpacity);
    for(let i=0;i<pts.length;i++) colors.push(lineC||fillC);
    const hasFill = cs.fill!=='none' && cs.fillOpacity!=='0' && !['line','polyline'].includes(el.tagName.toLowerCase());
    if(hasFill) fills.push({polys:pts, rule:cs.fillRule==='evenodd'?'evenodd':'nonzero', color:fillC});
  }
  box.remove();
  if(!strokes.length) return {error:'V SVG jsem nenašel žádné čáry ani tvary.'};
  let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
  for(const p of strokes) for(const [x,y] of p){ if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y; }
  return {strokes, fills, colors, bbox:{x0,y0,x1,y1}};
}
function buildSvg(wmm){
  if(!svgDoc) return null; if(svgDoc.error) return svgDoc;
  const {x0,y0,x1,y1}=svgDoc.bbox; const bw=(x1-x0)||1, bh=(y1-y0)||1;
  const s=wmm/bw, hmm=bh*s; const tr=([x,y])=>[(x-x0)*s, (y1-y)*s];
  const paths=[];
  if($('outline').checked) for(const p of svgDoc.strokes) paths.push(rdp(p.map(tr),0.01));
  if($('fill').checked && svgDoc.fills.length){
    const W=Math.max(1,Math.round(wmm*RES)), H=Math.max(1,Math.round(hmm*RES));
    if(W*H>9e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
    const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d');
    x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.fillStyle='#000';
    for(const f of svgDoc.fills){
      const P=new Path2D();
      for(const poly of f.polys){ poly.forEach(([px,py],i)=>{ const X=(px-x0)*s*RES, Y=(py-y0)*s*RES; i?P.lineTo(X,Y):P.moveTo(X,Y); }); P.closePath(); }
      x.fill(P, f.rule);
    }
    const m=maskFromCanvas(x,W,H,128,false);
    // shrink fill by half a pen width so hatch ends sit inside the outline
    const sp=Math.max(0.1,num('pen'))*RES;
    for(const [a,b] of hatch(m,W,H,sp,-num('hang'))) paths.push([[a[0]/RES,(H-a[1])/RES],[b[0]/RES,(H-b[1])/RES]]);
  }
  return {paths, w:wmm, h:hmm};
}
/* ---------- photo ---------- */
const PRES=5; // px per mm for photo work
function boxBlur(a,W,H,r){
  if(r<1) return a;
  const t=new Float32Array(W*H), o=new Float32Array(W*H), n=2*r+1;
  for(let y=0;y<H;y++){ let acc=0; const row=y*W;
    for(let x=-r;x<=r;x++) acc+=a[row+Math.min(W-1,Math.max(0,x))];
    for(let x=0;x<W;x++){ t[row+x]=acc/n; acc+=a[row+Math.min(W-1,x+r+1)]-a[row+Math.max(0,x-r)]; } }
  for(let x=0;x<W;x++){ let acc=0;
    for(let y=-r;y<=r;y++) acc+=t[Math.min(H-1,Math.max(0,y))*W+x];
    for(let y=0;y<H;y++){ o[y*W+x]=acc/n; acc+=t[Math.min(H-1,y+r+1)*W+x]-t[Math.max(0,y-r)*W+x]; } }
  return o;
}
function photoDarkness(wmm, spacing){
  if(!photoEl) return null;
  const iw=photoEl.naturalWidth, ih=photoEl.naturalHeight;
  const cl=(num('pcl')||0)/100, cr=(num('pcr')||0)/100, ct=(num('pct')||0)/100, cb=(num('pcb')||0)/100;
  const sx=iw*cl, sy=ih*ct, sw=iw*(1-cl-cr), sh=ih*(1-ct-cb);
  if(sw<10||sh<10) return {error:'Ořez je příliš velký, z fotky nic nezbylo.'};
  const W=Math.max(2,Math.round(wmm*PRES)), H=Math.max(2,Math.round(W*sh/sw));
  if(W*H>6e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
  const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d');
  x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.drawImage(photoEl,sx,sy,sw,sh,0,0,W,H);
  const px=x.getImageData(0,0,W,H).data, d=new Float32Array(W*H);
  const k=(num('pcontrast')||100)/100, b=(num('pbright')||0)/100;
  for(let i=0;i<W*H;i++){
    let v=(0.299*px[i*4]+0.587*px[i*4+1]+0.114*px[i*4+2])/255;
    v=(v-0.5)*k+0.5+b; d[i]=1-Math.min(1,Math.max(0,v));
  }
  return {d:boxBlur(d,W,H,Math.max(1,Math.round(spacing*PRES/3))),W,H};
}
function buildPhoto(wmm){
  const sp=Math.max(0.3,num('pspace')||1.2);
  const g=photoDarkness(wmm,sp); if(!g||g.error) return g;
  const {d,W,H}=g, toMm=([x,y])=>[x/PRES,(H-y)/PRES], paths=[];
  if($('pstyle').value==='hatch'){
    const n=Math.min(5,Math.max(1,Math.round(num('ptones')||4))), angs=[45,-45,0,90,22.5];
    for(let k=1;k<=n;k++){
      const t=k/(n+1), m=new Uint8Array(W*H);
      for(let i=0;i<W*H;i++) m[i]=d[i]>t?1:0;
      for(const [a,b] of hatch(m,W,H,sp*PRES,-angs[k-1])) paths.push([toMm(a),toMm(b)]);
    }
  }else{
    const stepPx=0.15*PRES, rowPx=sp*PRES;
    for(let y0=rowPx/2; y0<H; y0+=rowPx){
      let cur=null, phase=0; const yi=Math.min(H-1,Math.round(y0));
      for(let x=0;x<=W-1;x+=stepPx){
        const dk=d[yi*W+Math.min(W-1,Math.round(x))];
        if(dk<0.06){ if(cur&&cur.length>1) paths.push(rdp(cur,0.03)); cur=null; continue; }
        const lambda=(3-2.3*dk)*PRES;            // wavelength: 3 mm light -> 0.7 mm dark
        phase+=2*Math.PI*stepPx/lambda;
        const amp=dk*rowPx*0.48;
        (cur||(cur=[])).push(toMm([x, y0+amp*Math.sin(phase)]));
      }
      if(cur&&cur.length>1) paths.push(rdp(cur,0.03));
    }
  }
  if(!paths.length) return {error:'Z fotky nevyšly žádné čáry. Sniž jas nebo zvyš kontrast.'};
  return {paths, w:W/PRES, h:H/PRES};
}

function buildTest(){
  const s=30; return {paths:[[[0,0],[s,0],[s,s],[0,s],[0,0]], [[s/2-5,s/2],[s/2+5,s/2]], [[s/2,s/2-5],[s/2,s/2+5]]], w:s, h:s};
}

/* ---------- ordering ---------- */
function order(paths){
  if(paths.length>400) return orderGrid(paths);
  const left=paths.slice(); const out=[]; let px=0, py=0;
  while(left.length){
    let bi=0, bd=Infinity, rev=false;
    for(let i=0;i<left.length;i++){
      const p=left[i], a=p[0], b=p[p.length-1];
      const da=(a[0]-px)**2+(a[1]-py)**2; if(da<bd){bd=da;bi=i;rev=false;}
      const db=(b[0]-px)**2+(b[1]-py)**2; if(db<bd){bd=db;bi=i;rev=true;}
    }
    let p=left.splice(bi,1)[0]; if(rev) p=p.slice().reverse();
    out.push(p); const e=p[p.length-1]; px=e[0]; py=e[1];
  }
  return out;
}

function orderGrid(paths){
  // greedy nearest-endpoint ordering using a spatial grid (fast for thousands of strokes)
  const C=4, n=paths.length, used=new Uint8Array(n), grid=new Map();
  const key=(gx,gy)=>gx*65536+gy;
  const add=(i,pt,end)=>{ const k=key(Math.floor(pt[0]/C),Math.floor(pt[1]/C)); (grid.get(k)||grid.set(k,[]).get(k)).push(i*2+end); };
  paths.forEach((p,i)=>{ add(i,p[0],0); add(i,p[p.length-1],1); });
  let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
  for(const p of paths) for(const q of [p[0],p[p.length-1]]){ if(q[0]<minX)minX=q[0]; if(q[0]>maxX)maxX=q[0]; if(q[1]<minY)minY=q[1]; if(q[1]>maxY)maxY=q[1]; }
  const maxR=Math.ceil(Math.max(maxX-minX,maxY-minY)/C)+2;
  const out=[]; let px=minX, py=minY;
  for(let done=0; done<n; done++){
    const gx=Math.floor(px/C), gy=Math.floor(py/C); let best=-1, bd=Infinity;
    for(let r=0;r<=maxR;r++){
      for(let dx=-r;dx<=r;dx++) for(let dy=-r;dy<=r;dy++){
        if(Math.max(Math.abs(dx),Math.abs(dy))!==r) continue;
        const cell=grid.get(key(gx+dx,gy+dy)); if(!cell) continue;
        for(const e of cell){ const i=e>>1; if(used[i]) continue;
          const p=paths[i], q=(e&1)?p[p.length-1]:p[0]; const dd=(q[0]-px)**2+(q[1]-py)**2;
          if(dd<bd){bd=dd;best=e;} }
      }
      if(best>=0 && Math.sqrt(bd)<=r*C) break;
    }
    const i=best>>1; used[i]=1; let p=paths[i]; if(best&1) p=p.slice().reverse();
    out.push(p); const e=p[p.length-1]; px=e[0]; py=e[1];
  }
  return out;
}


/* ---------- colours: one layer per pen, the file stops between them ---------- */
const INK='#25201e', MAXC=8;
const LINE_COLORS=['#1c1c1c','#1f4fbf','#c62828','#2e7d32','#7b3fa0','#d9730d','#00838f','#8d5524'];
let edits={}, ranks=null, editsFor='', placedLayer=[];
const colorsOn=()=>$('colors').checked && ['text','image','svg'].includes(srcType);
const hex=c=>'#'+c.map(v=>Math.max(0,Math.min(255,Math.round(v))).toString(16).padStart(2,'0')).join('');
const rgbOf=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const lumOf=h=>{ const [r,g,b]=rgbOf(h); return .299*r+.587*g+.114*b; };
// "rgb(r, g, b)" of a computed style -> [r,g,b]; null when nothing is painted; gradients and patterns count as black
function cssColor(s, opacity){
  if(!s || s==='none' || parseFloat(opacity)===0) return null;
  const m=/^rgba?\(([^)]+)\)/.exec(s); if(!m) return [0,0,0];
  const v=m[1].split(/[\s,\/]+/).filter(Boolean).map(parseFloat); return v.length>3&&v[3]===0?null:v.slice(0,3);
}
function colorName(h){
  const [r,g,b]=rgbOf(h).map(v=>v/255), mx=Math.max(r,g,b), mn=Math.min(r,g,b), l=(mx+mn)/2, d=mx-mn, s=d?d/(1-Math.abs(2*l-1)):0;
  if(l>.93) return 'bílá'; if(l<.12) return 'černá'; if(d<.1||s<.15) return l<.25?'černá':'šedá';
  let H=(mx===r?((g-b)/d+6)%6:mx===g?(b-r)/d+2:(r-g)/d+4)*60;
  if(H<15||H>=345) return l>.7?'růžová':l<.2?'hnědá':'červená';
  if(H<42) return l<.42?'hnědá':'oranžová'; if(H<70) return l<.3?'hnědá':'žlutá';
  if(H<165) return 'zelená'; if(H<195) return 'tyrkysová'; if(H<255) return 'modrá'; if(H<290) return 'fialová'; return 'růžová';
}
/* joins the nearest colours (Ward) until at most max are left and none is a mere speck; items {c:[r,g,b], n:weight, ids:[]} */
function mergeColors(items, max, speck){
  const a=items.map(o=>({c:o.c.slice(),n:o.n,ids:o.ids.slice()})), all=a.reduce((s,o)=>s+o.n,0);
  const dist=(p,q)=>(p.c[0]-q.c[0])**2+(p.c[1]-q.c[1])**2+(p.c[2]-q.c[2])**2;
  const join=(i,j)=>{ const p=a[i], q=a[j], n=p.n+q.n; p.c=p.c.map((v,k)=>(v*p.n+q.c[k]*q.n)/n); p.n=n; p.ids.push(...q.ids); a.splice(j,1); };
  while(a.length>1){
    const small=a.findIndex(o=>o.n<all*speck);
    let bi=-1,bj=-1,bd=Infinity;
    for(let i=0;i<a.length;i++) for(let j=i+1;j<a.length;j++){
      if(small>=0){ if(i!==small&&j!==small) continue; const d=dist(a[i],a[j]); if(d<bd){bd=d;bi=i;bj=j;} }
      else { const d=dist(a[i],a[j])*a[i].n*a[j].n/(a[i].n+a[j].n); if(d<bd){bd=d;bi=i;bj=j;} }
    }
    if(small<0 && a.length<=max) break;
    join(bi,bj);
  }
  return a;
}
const maxColors=()=>Math.min(MAXC,Math.max(2,Math.round(num('maxcol'))||4));
/* picture -> one mask per colour */
function buildImageColors(wmm){
  if(!imageEl) return null;
  const W=Math.round(wmm*RES), H=Math.round(W*imageEl.naturalHeight/imageEl.naturalWidth), N=W*H;
  if(N>9e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
  const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d');
  x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.drawImage(imageEl,0,0,W,H);
  const d=x.getImageData(0,0,W,H).data, thr=num('thr'), inv=$('inv').checked, ink=new Uint8Array(N);
  let x0=W,y0=H,x1=-1,y1=-1;
  for(let i=0;i<N;i++){
    const r=d[i*4],g=d[i*4+1],b=d[i*4+2],mx=Math.max(r,g,b),mn=Math.min(r,g,b);
    if(mx-mn>60 || (inv?mx>=thr:mn<thr)){ ink[i]=1; const px=i%W, py=(i-px)/W; if(px<x0)x0=px; if(px>x1)x1=px; if(py<y0)y0=py; if(py>y1)y1=py; }
  }
  if(x1<0) return {error:'V obrázku nic tmavého není. Zkus posunout práh.'};
  // the colour is read inside the shapes; blurred edges only take it over from there
  const near=(i,j)=>Math.abs(d[i*4]-d[j*4])<24&&Math.abs(d[i*4+1]-d[j*4+1])<24&&Math.abs(d[i*4+2]-d[j*4+2])<24;
  const inside=new Uint8Array(N); let nInk=0,nIn=0;
  for(let y=0;y<H;y++) for(let q=0;q<W;q++){ const i=y*W+q; if(!ink[i]) continue; nInk++;
    if(q&&y&&q<W-1&&y<H-1&&ink[i-1]&&ink[i+1]&&ink[i-W]&&ink[i+W]&&near(i,i-1)&&near(i,i+1)&&near(i,i-W)&&near(i,i+W)){ inside[i]=1; nIn++; } }
  const src=nIn>nInk*0.05?inside:ink, bins=new Map();
  for(let i=0;i<N;i++) if(src[i]){ const k=(d[i*4]>>4)<<8|(d[i*4+1]>>4)<<4|d[i*4+2]>>4; let o=bins.get(k); if(!o) bins.set(k,o=[0,0,0,0]); o[0]+=d[i*4]; o[1]+=d[i*4+1]; o[2]+=d[i*4+2]; o[3]++; }
  const B=[...bins.values()].map(o=>({c:[o[0]/o[3],o[1]/o[3],o[2]/o[3]],n:o[3]})).sort((a,b)=>b.n-a.n);
  const D=(p,q)=>(p[0]-q[0])**2+(p[1]-q[1])**2+(p[2]-q[2])**2;
  const nearest=(C,p)=>{ let bi=0,bd=Infinity; for(let i=0;i<C.length;i++){ const v=D(C[i],p); if(v<bd){bd=v;bi=i;} } return [bi,bd]; };
  let C=[]; for(const b of B) if(!C.length || C.length<24&&nearest(C,b.c)[1]>55*55) C.push(b.c);
  let cnt=[];
  for(let it=0;it<4;it++){ const S=C.map(()=>[0,0,0,0]); for(const b of B){ const s=S[nearest(C,b.c)[0]]; for(let k=0;k<3;k++) s[k]+=b.c[k]*b.n; s[3]+=b.n; } cnt=S.map(s=>s[3]); C=C.map((q,i)=>S[i][3]?[S[i][0]/S[i][3],S[i][1]/S[i][3],S[i][2]/S[i][3]]:q); }
  const G=mergeColors(C.map((q,i)=>({c:q,n:cnt[i],ids:[i]})).filter(o=>o.n), maxColors(), 0.003), pal=G.map(o=>o.c);
  const lab=new Uint8Array(N); let front=[];
  const groupOf=new Uint8Array(C.length); G.forEach((o,g)=>o.ids.forEach(i=>groupOf[i]=g+1));
  const pick=i=>groupOf[nearest(C,[d[i*4],d[i*4+1],d[i*4+2]])[0]]||nearest(pal,[d[i*4],d[i*4+1],d[i*4+2]])[0]+1;
  for(let i=0;i<N;i++) if(src[i]){ lab[i]=pick(i); front.push(i); }
  while(front.length){ const next=[]; for(const i of front){ const q=i%W;
    for(const j of [q?i-1:-1,q<W-1?i+1:-1,i-W,i+W]) if(j>=0&&j<N&&ink[j]&&!lab[j]){ lab[j]=lab[i]; next.push(j); } } front=next; }
  for(let i=0;i<N;i++) if(ink[i]&&!lab[i]) lab[i]=pick(i);
  const tw=x1-x0+1, th=y1-y0+1;
  const layers=pal.map((p,g)=>{ const m=new Uint8Array(tw*th); for(let y=0;y<th;y++) for(let q=0;q<tw;q++) if(lab[(y+y0)*W+q+x0]===g+1) m[y*tw+q]=1; return {key:hex(p),color:hex(p),mask:m}; });
  return {layers, W:tw, H:th, w:tw/RES, h:th/RES};
}
/* SVG -> one layer per painted colour */
function buildSvgColors(wmm){
  if(!svgDoc) return null; if(svgDoc.error) return svgDoc;
  const {x0,y0,x1,y1}=svgDoc.bbox, s=wmm/((x1-x0)||1), hmm=((y1-y0)||1)*s, by=new Map();
  const add=(c,n)=>{ const k=hex(c), o=by.get(k); if(o) o.n+=n; else by.set(k,{c,n,ids:[k]}); };
  svgDoc.strokes.forEach((p,i)=>{ const c=svgDoc.colors[i]; if(c) add(c,pathLen(p)); });
  if(!by.size) return {error:'V SVG jsem nenašel žádné čáry ani tvary.'};
  // white stands for the paper, so it is kept apart from the other colours
  const isWhite=o=>Math.min(...o.c)>235, all=[...by.values()], white=all.filter(isWhite);
  const G=mergeColors(all.filter(o=>!isWhite(o)),maxColors(),0); if(white.length) G.push(mergeColors(white,1,0)[0]);
  const group={}; G.forEach((o,g)=>o.ids.forEach(k=>group[k]=g));
  const layers=G.map(o=>({key:hex(o.c),color:hex(o.c),paths:[]}));
  if($('outline').checked) svgDoc.strokes.forEach((p,i)=>{ const c=svgDoc.colors[i]; if(c) layers[group[hex(c)]].paths.push(rdp(p.map(([x,y])=>[(x-x0)*s,(y1-y)*s]),0.01)); });
  if($('fill').checked && svgDoc.fills.length){
    const W=Math.max(1,Math.round(wmm*RES)), H=Math.max(1,Math.round(hmm*RES));
    if(W*H>9e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
    const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d');
    x.fillStyle='#fff'; x.fillRect(0,0,W,H);
    // every group has a code colour, a shape on top hides the ones below
    for(const f of svgDoc.fills){
      if(!f.color) continue;
      const v=((group[hex(f.color)]??0)+1)*20, P=new Path2D(); x.fillStyle=`rgb(${v},${255-v},${v})`;
      for(const poly of f.polys){ poly.forEach(([px,py],i)=>{ const X=(px-x0)*s*RES, Y=(py-y0)*s*RES; i?P.lineTo(X,Y):P.moveTo(X,Y); }); P.closePath(); }
      x.fill(P,f.rule);
    }
    const d=x.getImageData(0,0,W,H).data, code=i=>{ const r=d[i*4]; return r===d[i*4+2]&&d[i*4+1]===255-r&&r%20===0?r/20:0; };
    const masks=layers.map(()=>new Uint8Array(W*H));
    for(let i=0;i<W*H;i++){ const g=code(i); if(g>0&&g<=layers.length) masks[g-1][i]=1; }
    const sp=Math.max(0.1,num('pen'))*RES;
    layers.forEach((l,g)=>{ for(const [a,b] of hatch(masks[g],W,H,sp,-num('hang'))) l.paths.push([[a[0]/RES,(H-a[1])/RES],[b[0]/RES,(H-b[1])/RES]]); });
  }
  return {layers, w:wmm, h:hmm};
}
/* order, switched-off colours and own colours chosen in the list */
function arrangeLayers(layers){
  const now=srcType+'|'+layers.map(l=>l.key).sort().join();
  if(now!==editsFor){ editsFor=now; edits={}; ranks=null; }
  if(!ranks){ const a=layers.slice(); if(srcType!=='text') a.sort((p,q)=>lumOf(q.color)-lumOf(p.color)); ranks=a.map(l=>l.key); } // light first, dark ink does not get into a light pen
  for(const l of layers){ const e=edits[l.key]||{}; l.on=e.on??!(srcType!=='text'&&Math.min(...rgbOf(l.color))>235); l.color=e.color||l.color; }
  layers.sort((p,q)=>ranks.indexOf(p.key)-ranks.indexOf(q.key));
  const seen={}; for(const l of layers){ const n=colorName(l.color); seen[n]=(seen[n]||0)+1; l.name=n; l.no=seen[n]; }
  for(const l of layers) if(seen[l.name]<2) l.no=0;
}
const layerName=l=>tr(l.name)+(l.no?' '+l.no:'');
const ascii=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^\x20-\x7e]/g,'').replace(/["|:;]/g,'');
function renderColors(){
  const on=$('colors').checked, can=['text','image','svg'].includes(srcType), box=$('colorlist'); box.textContent='';
  $('colorbox').hidden=!on; $('maxbox').hidden=!(on&&['image','svg'].includes(srcType)); $('nocolor').hidden=!on||can;
  if(!on||!can) return;
  const L=(result.layers||[]).filter(l=>l.paths.length);
  L.forEach((l,i)=>{
    const row=document.createElement('div'); row.className='colrow';
    const chk=Object.assign(document.createElement('input'),{type:'checkbox',checked:l.on}); chk.setAttribute('aria-label',tr('Kreslit')+' '+layerName(l));
    const col=Object.assign(document.createElement('input'),{type:'color',value:l.color}); col.setAttribute('aria-label',tr('Barva náplně')+' '+(i+1));
    const nm=document.createElement('span'); nm.textContent=(srcType==='text'?tr('Řádek')+' '+l.line+': ':'')+layerName(l);
    const up=Object.assign(document.createElement('button'),{type:'button',className:'secondary',textContent:'↑',disabled:!i}); up.setAttribute('aria-label',tr('Kreslit dřív')+' '+layerName(l));
    chk.onchange=()=>{ edits[l.key]={...edits[l.key],on:chk.checked}; place(); };
    col.onchange=()=>{ edits[l.key]={...edits[l.key],color:col.value}; place(); };
    up.onclick=()=>{ const a=ranks.indexOf(l.key), b=ranks.indexOf(L[i-1].key); [ranks[a],ranks[b]]=[ranks[b],ranks[a]]; place(); };
    row.append(chk,col,nm,up); box.append(row);
  });
}
/* ---------- pipeline ---------- */
function msg(t, kind){ const m=$('msg'); m.textContent=t||''; m.className='msg'+(kind?' '+kind:''); }
function rebuild(){
  save();
  const w=num('w'); let r=null;
  const empty=(t,kind)=>{ result={layers:[],w:0,h:0}; place(); msg(t,kind); };
  if(!(w>0)) return empty(tr('Zadej šířku kresby.'),'err');
  const many=colorsOn();
  if(srcType==='text'){ r=buildText(w); if(r && !r.error && !many) r=rasterToPaths(r); }
  else if(many && srcType==='image') r=buildImageColors(w);
  else if(many && srcType==='svg') r=buildSvgColors(w);
  else if(srcType==='image'){ r=buildImage(w); if(r && !r.error) r=rasterToPaths(r); }
  else if(srcType==='svg') r=buildSvg(w);
  else if(srcType==='photo') r=buildPhoto(w);
  else r=buildTest();
  if(!r) return empty(tr(srcType==='text'?'Napiš text.':'Vyber soubor.'));
  if(r.error) return empty(tr(r.error),'err');
  const minL=num('minlen')||0;
  if(!many) r.layers=[{key:'1',color:INK,paths:r.paths}];
  for(const l of r.layers) l.paths=(l.paths||rasterToPaths({mask:l.mask,W:r.W,H:r.H,at:l.at}).paths).filter(p=>p.length>1 && pathLen(p)>=minL);
  for(const l of r.layers) l.own=l.color;
  // Browsers measure letters slightly differently, so set the exact width here
  if(srcType==='text' && r.w>0){ const k=w/r.w; for(const l of r.layers) l.paths=l.paths.map(p=>p.map(([x,y])=>[x*k,y*k])); r.w*=k; r.h*=k; }
  result=r; place();
}
function place(){
  const ox=num('px'), oy=num('py');
  placed=[]; placedLayer=[];
  const L=result.layers||[];
  if(colorsOn()&&L.length){ for(const l of L) l.color=l.own; arrangeLayers(L); } else for(const l of L) l.on=true;
  for(const l of L) if(l.on) for(const p of order(l.paths.map(p=>p.map(([x,y])=>[x+ox,y+oy])))){ placed.push(p); placedLayer.push(l); }
  renderColors();
  refresh();
}
function refresh(){ validate(); draw(); stats(); head(); paperInfo(); }
function penRange(){
  const ox=num('offx')||0, oy=num('offy')||0;
  return {x0:Math.max(0,NOZZLE.x0+ox), x1:Math.min(BED,BED+ox), y0:Math.max(0,NOZZLE.y0+oy), y1:Math.min(BED,BED+oy)};
}
const EDGE=0; // paper margin (mm) from the bed edge; 0 = the paper may fill the whole reach of the pencil
function safeArea(){
  const R=penRange();
  return {x0:Math.max(R.x0,EDGE), x1:Math.min(R.x1,BED-EDGE), y0:Math.max(R.y0,EDGE), y1:Math.min(R.y1,BED-EDGE)};
}
const dimOk=v=>isFinite(v)&&v>=20&&v<=BED;
// paper size [w,h] in mm, or null when there is no paper or the own size is not valid
function paperSize(){
  const v=$('paper').value;
  if(!v) return null;
  if(v==='max'){ const S=safeArea(), w=Math.floor(S.x1-S.x0+1e-9), h=Math.floor(S.y1-S.y0+1e-9); return w>0&&h>0?[w,h]:null; }
  if(v==='own'){ const w=num('paperw'), h=num('paperh'); return dimOk(w)&&dimOk(h)?[w,h]:null; }
  return v.split('x').map(Number);
}
// paper to the front edge of the safe area, centred in X; the drawing position is not touched
function paperFront(){
  const s=paperSize(); if(!s) return;
  const S=safeArea(), r1=v=>+v.toFixed(1);
  const lo=Math.ceil(S.x0*10-1e-6)/10, hi=Math.floor((S.x1-s[0])*10+1e-6)/10;
  let x=Math.round((S.x0+(S.x1-S.x0-s[0])/2)*10)/10;
  x=lo<=hi?Math.min(hi,Math.max(lo,x)):Math.max(0,Math.min(BED-s[0],x));
  $('paperx').value=r1(x); $('papery').value=r1(Math.ceil(S.y0*10-1e-6)/10);
}
function paperInfo(){
  const s=paperSize(), v=$('paper').value, S=safeArea();
  const el=$('papersize'); el.hidden=!s;
  if(s) el.textContent=tr('Rozměr papíru: {a} × {b} mm').replace('{a}',+s[0].toFixed(1)).replace('{b}',+s[1].toFixed(1));
  const n=Math.floor((S.y1-S.y0+1e-9)/5)*5;
  $('paperhint').textContent=n>=20?tr('Celá A4 se nevejde. Zkrať ji na {n} mm.').replace('{n}',n):'';
}
const buttons=()=>{ $('export').disabled=$('send').disabled=!!problem||saving; };
function validate(){
  problem=null;
  const R=penRange(), servo=$('mode').value==='servo';
  const okNum=(id,a,b)=>num(id)>=a && num(id)<=b;
  const out=placed.some(p=>p.some(([x,y])=>!(x>=R.x0&&x<=R.x1&&y>=R.y0&&y<=R.y1)));
  if(!okNum('zdraw',1,30)) problem='Výška trysky při kreslení musí být 1 až 30 mm.';
  else if(!okNum('offx',-80,80)||!okNum('offy',-80,80)) problem='Vzdálenost hrotu od trysky musí být nejvýš 80 mm.';
  else if(!okNum('vdraw',5,150)||!okNum('vtravel',20,300)) problem='Rychlost kreslení musí být 5 až 150 a přejezdu 20 až 300 mm/s.';
  else if(!okNum('zhop',0.5,20)) problem='Zvednutí mezi čarami musí být 0,5 až 20 mm.';
  else if(servo && (!okNum('wup',0,5000)||!okNum('wdown',0,5000))) problem='Čekání musí být 0 až 5000 ms.';
  else if(servo && (![$('cup').value,$('cdown').value].every(c=>/^[A-Z][A-Z_]{2,39}$/.test(c)) || $('cup').value===$('cdown').value)) problem='Povely pro tužku smí mít jen velká písmena bez diakritiky a podtržítka a musí se lišit.';
  else if(!placed.length) problem='Není co kreslit.';
  else if(out) problem='Část kresby leží tam, kam tužka nedosáhne. Posuň ji nebo zmenši.';
  buttons();
  const ps=paperSize(), ax=num('paperx'), ay=num('papery'), e=1e-6, notes=[];
  if($('paper').value && !ps) notes.push('Rozměr papíru musí být 20 až 256 mm.');
  else if(ps){
    const [pw,ph]=ps;
    if(!isFinite(ax)||!isFinite(ay)) notes.push('Zadej polohu papíru.');
    else{
      if(ax<R.x0-e||ax+pw>R.x1+e||ay<R.y0-e||ay+ph>R.y1+e) notes.push('Na část papíru tužka nedosáhne.');
      if(ax<-e||ay<-e||ax+pw>BED+e||ay+ph>BED+e) notes.push('Papír přesahuje podložku.');
    }
  }
  if(problem) msg(tr(problem), placed.length||result.w?'err':''); else msg([tr('Připraveno k uložení.'),...notes.map(tr)].join(' '));
}
/* top view of the head (front at the bottom) and the reach line */
function head(){
  const W=294, H=110, ox=num('offx')||0, oy=num('offy')||0;
  const s=Math.min(4, (W-110)/Math.max(Math.abs(ox),1), (H-62)/Math.max(Math.abs(oy),1));
  const nx=W/2-ox*s/2, ny=46+oy*s/2, pX=W/2+ox*s/2, pY=46-oy*s/2; // back is up, so a pencil in front (oy<0) is lower
  const dot=(x,y,c)=>`<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5" style="fill:${c}"/>`;
  const lab=(t,x,y,a)=>`<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="${a}">${tr(t)}</text>`;
  let a=[nx,ny,'tryska'], b=[pX,pY,$('tool').value==='fix'?'fix':'tužka'], out='';
  const side=Math.abs(a[1]-b[1])<16;
  const place1=(d,left,upper)=>side?lab(d[2],d[0]+(left?-9:9),d[1]+4,left?'end':'start'):lab(d[2],d[0],d[1]+(upper?-10:18),'middle');
  const aLeft=a[0]<=b[0], aUpper=a[1]<=b[1];
  out+=`<line x1="${nx.toFixed(1)}" y1="${ny.toFixed(1)}" x2="${pX.toFixed(1)}" y2="${pY.toFixed(1)}" style="stroke:var(--mute);stroke-dasharray:3 3"/>`;
  out+=dot(nx,ny,'var(--ink)')+dot(pX,pY,'var(--accent)');
  out+=place1(a,aLeft,aUpper)+place1(b,!aLeft,!aUpper);
  out+=`<text class="m" x="${W/2}" y="${H-3}" text-anchor="middle">▼ ${tr('vpředu')}</text>`;
  $('head').innerHTML=out;
  const R=penRange();
  const lo=v=>Math.ceil(v-1e-9), hi=v=>Math.floor(v+1e-9);
  $('reach').textContent=tr('Tužka dosáhne: zleva {a} až {b} mm, zepředu {c} až {d} mm').replace('{a}',lo(R.x0)).replace('{b}',hi(R.x1)).replace('{c}',lo(R.y0)).replace('{d}',hi(R.y1));
}

/* ---------- preview ---------- */
const cv=$('bed'), g=cv.getContext('2d');
let view={s:1,m:30,d:1};
function fitCanvas(){
  const wrap=cv.parentElement, size=Math.max(260, Math.min(wrap.clientWidth-28, wrap.clientHeight-28)), d=window.devicePixelRatio||1;
  cv.style.width=cv.style.height=size+'px'; cv.width=cv.height=Math.round(size*d);
  cv.style.left=Math.floor((wrap.clientWidth-size)/2)+'px'; cv.style.top=Math.floor((wrap.clientHeight-size)/2)+'px'; // whole pixels keep the lines crisp
  view={s:(size-56)/BED*d, m:28*d, d}; draw();
}
const X=x=>view.m+x*view.s, Y=y=>view.m+(BED-y)*view.s;
// the bed is a light sheet in both themes (pencil on paper is judged on light); only the axis numbers follow the theme
const C={bed:'#fffaf4',grid:'#e9dfd3',grid50:'#cdbdab',ink:'#25201e',travel:'#996300',paper:'#09644f',paperFill:'rgba(9,100,79,.07)',reach:'#a43c27',reachFill:'rgba(164,60,39,.18)',font:'-apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif'};
const axisInk=()=>getComputedStyle(document.documentElement).getPropertyValue('--ink').trim()||'#25201e';
function draw(){
  const d=view.d; g.setTransform(1,0,0,1,0,0); g.clearRect(0,0,cv.width,cv.height); g.setLineDash([]);
  g.fillStyle=C.bed; g.fillRect(X(0),Y(BED),BED*view.s,BED*view.s);
  for(let i=0;i<=BED;i+=10){
    g.strokeStyle=i%50===0?C.grid50:C.grid; g.lineWidth=d;
    g.beginPath(); g.moveTo(X(i),Y(0)); g.lineTo(X(i),Y(BED)); g.moveTo(X(0),Y(i)); g.lineTo(X(BED),Y(i)); g.stroke();
  }
  g.fillStyle=axisInk(); g.font=`${10*d}px ${C.font}`; g.textAlign='center';
  for(let i=0;i<=BED;i+=50) g.fillText(i, X(i), Y(0)+14*d);
  g.textAlign='right'; for(let i=50;i<=BED;i+=50) g.fillText(i, X(0)-5*d, Y(i)+4*d);
  g.strokeStyle=C.ink; g.lineWidth=1.5*d; g.strokeRect(X(0),Y(BED),BED*view.s,BED*view.s);
  const ps=paperSize();
  if(ps && isFinite(num('paperx')) && isFinite(num('papery'))){
    const [pw,ph]=ps; g.fillStyle=C.paperFill; g.fillRect(X(num('paperx')),Y(num('papery')+ph),pw*view.s,ph*view.s);
    g.strokeStyle=C.paper; g.lineWidth=1.5*d; g.strokeRect(X(num('paperx')),Y(num('papery')+ph),pw*view.s,ph*view.s);
    paperLabel(pw,ph);
  }
  g.lineJoin=g.lineCap='round';
  g.setLineDash([4*d,4*d]); g.strokeStyle=C.travel; g.lineWidth=d; g.beginPath();
  let prev=null;
  for(const p of placed){ if(prev){ g.moveTo(X(prev[0]),Y(prev[1])); g.lineTo(X(p[0][0]),Y(p[0][1])); } prev=p[p.length-1]; }
  g.stroke(); g.setLineDash([]);
  g.lineWidth=Math.max(d,(num('pen')||0.5)*view.s); g.beginPath();
  placed.forEach((p,n)=>{
    if(n && placedLayer[n]!==placedLayer[n-1]){ g.strokeStyle=placedLayer[n-1].color; g.stroke(); g.beginPath(); }
    g.moveTo(X(p[0][0]),Y(p[0][1])); for(let i=1;i<p.length;i++) g.lineTo(X(p[i][0]),Y(p[i][1])); });
  if(placed.length){ g.strokeStyle=placedLayer[placed.length-1].color; g.stroke(); }
  // red zones on top of the drawing: bed minus reachable rectangle, filled once so corners do not get darker
  const R=penRange(), rw=(R.x1-R.x0)*view.s, rh=(R.y1-R.y0)*view.s;
  if(R.x0>0||R.y0>0||R.x1<BED||R.y1<BED){
    g.beginPath(); g.rect(X(0),Y(BED),BED*view.s,BED*view.s); g.rect(X(R.x0),Y(R.y1),rw,rh);
    g.fillStyle=C.reachFill; g.fill('evenodd');
    g.strokeStyle=C.reach; g.lineWidth=d; g.strokeRect(X(R.x0),Y(R.y1),rw,rh);
  }
}
// size label inside the paper corner; skipped when the paper is too small or the drawing would be under it
function paperLabel(pw,ph){
  const d=view.d, t=`${+pw.toFixed(1)} × ${+ph.toFixed(1)} mm`, ax=num('paperx'), ay=num('papery');
  g.font=`${10*d}px ${C.font}`; g.textAlign='left'; g.textBaseline='alphabetic';
  const tw=g.measureText(t).width, bw=tw+8*d, bh=15*d;
  if(pw*view.s<bw+8*d || ph*view.s<bh*2.2) return;
  const hits=(x0,y0,x1,y1)=>{ // x0,y0 top-left, canvas px
    const inside=(x,y)=>x>=x0-3*d&&x<=x1+3*d&&y>=y0-3*d&&y<=y1+3*d;
    for(const p of placed) for(let i=0;i<p.length;i++){
      if(inside(X(p[i][0]),Y(p[i][1]))) return true;
      if(i){ const a=p[i-1], n=Math.ceil(Math.hypot(p[i][0]-a[0],p[i][1]-a[1])*view.s/(4*d));
        for(let k=1;k<n;k++) if(inside(X(a[0]+(p[i][0]-a[0])*k/n),Y(a[1]+(p[i][1]-a[1])*k/n))) return true; }
    }
    return false;
  };
  const left=X(ax)+4*d, top=Y(ay+ph)+4*d, bottom=Y(ay)-4*d-bh;
  for(const y of [top,bottom]){
    if(hits(left,y,left+bw,y+bh)) continue;
    g.fillStyle=C.paper; g.fillText(t,left+4*d,y+bh-4*d); return;
  }
}
let dragging=null;
cv.addEventListener('pointerdown',e=>{ if(!result.w) return; const k=view.d; dragging={x:e.clientX*k,y:e.clientY*k,px:num('px')||0,py:num('py')||0,ox:0,oy:0}; cv.setPointerCapture(e.pointerId); cv.classList.add('drag'); });
cv.addEventListener('pointermove',e=>{
  if(!dragging) return; const k=view.d;
  const nx=Math.round(dragging.px+(e.clientX*k-dragging.x)/view.s), ny=Math.round(dragging.py-(e.clientY*k-dragging.y)/view.s);
  const dx=nx-num('px'), dy=ny-num('py'); if(!dx&&!dy) return;
  $('px').value=nx; $('py').value=ny;
  placed=placed.map(p=>p.map(([x,y])=>[x+dx,y+dy])); refresh();
});
const endDrag=()=>{ if(dragging){ dragging=null; cv.classList.remove('drag'); save(); place(); } };
cv.addEventListener('pointerup',endDrag); cv.addEventListener('pointercancel',endDrag);

/* ---------- time and G-code ---------- */
const ACCEL=1500; // mm/s2 while drawing; the printer's own 20000 shakes the head. kontrola.py knows this exact command.
const SERVO_MOVE=0.5; // s: one TUZKA_* macro of tuzka.cfg, 82 degrees in 5 steps of 0.1 s
const usedLayers=()=>[...new Set(placedLayer)];
function seconds(){
  let drawL=0, travL=0, prev=null;
  for(const p of placed){ if(prev) travL+=Math.hypot(p[0][0]-prev[0],p[0][1]-prev[1]); drawL+=pathLen(p); prev=p[p.length-1]; }
  const lift=2*num('zhop')/12, layers=Math.max(1,usedLayers().length);
  const servoT=$('mode').value==='servo' ? 2*SERVO_MOVE+(num('wup')+num('wdown'))/1000 : 0; // once per pencil
  return drawL/num('vdraw')+travL/num('vtravel')+(lift+(num('vdraw')+num('vtravel'))/ACCEL)*placed.length+(60+servoT)*layers;
}
function stats(){
  $('sLines').textContent=placed.length;
  $('sSize').textContent=result.w?`${result.w.toFixed(0)} × ${result.h.toFixed(0)}`:'0 × 0';
  $('sTime').textContent=placed.length&&isFinite(seconds())?Math.ceil(seconds()/60):0;
}
const Z_INSERT=100; // mm: the pencil (up to 80 mm) slides into the groove from below, hands need room under it
const Z_START=20; // mm: servo, the pencil is already in; just clear of the bed before the first line
function gcode(){
  const f=v=>(+v.toFixed(3)).toString(), ox=num('offx'), oy=num('offy'), z=num('zdraw');
  const at=p=>`X${f(p[0]-ox)} Y${f(p[1]-oy)}`;
  const fixIn=$('tool').value==='fix', servo=$('mode').value==='servo', zUp=z+num('zhop');
  const up=$('cup').value, down=$('cdown').value, fD=Math.round(num('vdraw')*60), fT=Math.round(num('vtravel')*60);
  const P=m=>`RESPOND TYPE=command MSG="action:${m}"`;
  const ask=(title,text,button,cancel)=>[`SET_DISPLAY_TEXT MSG="${title}"`,P('prompt_begin '+title),P('prompt_text '+text),P(`prompt_footer_button ${button}|RESUME_BASE|primary`),...(cancel?[P(`prompt_footer_button ${cancel}|CANCEL_PRINT|error`)]:[]),P('prompt_show'),'PAUSE_BASE',P('prompt_end')];
  // The servo moves only before and after drawing (and around a colour change). Between lines the Z axis lifts, as in printing.
  const servoUp=servo?[up,`G4 P${Math.round(num('wup'))}`]:[], servoDown=servo?[down,`G4 P${Math.round(num('wdown'))}`]:[];
  const s=Math.round(seconds());
  const L=['; Plotter for Elegoo Centauri Carbon (Klipper / COSMOS)',`; mode: ${servo?'servo':'z'}`,`; strokes: ${placed.length}`,...(fixIn?['; tool: felt pen']:[]),
    `; estimated printing time (normal mode) = ${Math.floor(s/60)}m ${s%60}s`,'M400','M220 S100','M221 S100','M140 S0','M104 S0','M106 S0','G90'];
  if(servo) L.push('; stops here when the printer does not know the pencil commands',
      `SET_GCODE_VARIABLE MACRO=${up} VARIABLE=plotter VALUE=1`,`SET_GCODE_VARIABLE MACRO=${down} VARIABLE=plotter VALUE=1`,
      up,'G4 P2000');
  const pens=usedLayers(), total=pens.length, en=lang()==='en', pen=n=>ascii(layerName(pens[n]));
  const where=servo?['5 mm above the nozzle','5 mm nad tryskou']:['4 mm below the nozzle','4 mm pod tryskou'];
  const how=en?`Slide it into the groove from below, tip about ${where[0]}, and tighten the plate lightly.`:`Zasun do drazky zespodu, hrot asi ${where[1]}, desticku zlehka utahni.`;
  if(servo){
    // The servo holds the pencil above the nozzle, so it stays in the holder while homing. One question, before anything moves:
    // Send also starts the file, the head must wait until somebody at the printer has put the paper in.
    const colour=total>1?(en?`Colour 1 of ${total}: ${pen(0)}. `:`Barva 1 z ${total}: ${pen(0)}. `):'';
    L.push(...(en?ask('Is the paper in?',`${colour}Lay the paper on the bed. The ${fixIn?'felt pen':'pencil'} is in the holder, tip about ${where[0]}. The head must not stand at the far left or right. It will now home and draw.`,'Paper is in - draw','Cancel')
                 :ask('Je vlozeny papir?',`${colour}Poloz papir na podlozku. ${fixIn?'Fix':'Tuzka'} je v drzaku, hrot asi ${where[1]}. Hlava nesmi stat uplne vlevo ani vpravo. Ted najede domu a zacne kreslit.`,'Papir je vlozen - kreslit','Zrusit')));
  }else{
    // Without a servo the pencil hangs below the nozzle: it goes in only after homing, so nothing can touch the bed while Z is probed
    L.push(...(lang()==='en'?ask(fixIn?'Take the felt pen out':'Take the pencil out',`Loosen the 2 screws of the plate and take the ${fixIn?'felt pen':'pencil'} out. The bed must be clear. Move the head by hand roughly to the middle. The head will now home.`,fixIn?'Felt pen is out - continue':'Pencil is out - continue')
                         :ask(fixIn?'Vyndej fix':'Vyndej tuzku',`Povol 2 srouby desticky a vyndej ${fixIn?'fix':'tuzku'}. Podlozka musi byt volna. Hlavu posun rukou zhruba doprostred. Hlava ted najede domu.`,fixIn?'Fix je venku - pokracovat':'Tuzka je venku - pokracovat')));
  }
  // Homing order: the same as in the printer (domu.cfg). Y first, then away from the front, then X, then Z (goes to X128 Y128).
  // Each G28 lifts Z by 5 mm first (homing_override), so Z ends up 15 mm higher than the start before G28 Z probes the bed.
  L.push('; homing: Y first, then away from the front, then X and Z','G28 Y','G1 Y60 F6000','G28 X','G28 Z',`G1 Z${servo?Z_START:Z_INSERT} F1200`,'G1 X128 Y128 F6000','M400');
  if(!servo)
    L.push(...(en?ask(total>1?`Insert colour 1 of ${total}`:fixIn?'Insert the felt pen':'Insert the pencil',`${total>1?`Colour: ${pen(0)}. `:''}${how} Drawing starts after you press the button.`,fixIn?'Felt pen is in - draw':'Pencil is in - draw')
                 :ask(total>1?`Vloz barvu 1 z ${total}`:fixIn?'Vloz fix':'Vloz tuzku',`${total>1?`Barva: ${pen(0)}. `:''}${how} Kresleni zacne po stisku tlacitka.`,fixIn?'Fix je vlozen - kreslit':'Tuzka je vlozena - kreslit')));
  // Calm drawing. Reset below; Cancel resets it too (COSMOS PRINT_END).
  L.push(`SET_VELOCITY_LIMIT ACCEL=${ACCEL} SQUARE_CORNER_VELOCITY=3`,'SET_DISPLAY_TEXT MSG="Plotter"',';LAYER_COUNT:1',';LAYER:0');
  placed.forEach((p,n)=>{
    const swap=n>0 && placedLayer[n]!==placedLayer[n-1], first=!n||swap;
    if(swap){
      // servo up, lift the head, go to the middle and wait there for the next colour
      const k=pens.indexOf(placedLayer[n]);
      L.push(`; colour ${k+1} of ${total}`,...servoUp,'M400',`G1 Z${Z_INSERT} F1200`,'G1 X128 Y128 F6000','M400',
        ...(en?ask(`Change to colour ${k+1} of ${total}`,`Next colour: ${pen(k)}. Loosen the 2 screws of the plate and pull the old one out downwards. ${how}`,'Colour is changed - draw')
              :ask(`Vymen barvu ${k+1} z ${total}`,`Dalsi barva: ${pen(k)}. Povol 2 srouby desticky a vytahni pero dolu. ${how}`,'Barva je vymenena - kreslit')));
    }
    L.push(`G1 ${at(p[0])} F${fT}`);
    if(first) L.push(`G1 Z${f(zUp)} F600`,...servoDown);
    L.push(`G1 Z${f(z)} F720`);
    for(let i=1;i<p.length;i++) L.push(`G1 ${at(p[i])}${i===1?' F'+fD:''}`);
    L.push(`G1 Z${f(zUp)} F720`);
  });
  L.push(...servoUp);
  L.push('M400',`G1 Z${Z_INSERT} F1200`,'G1 X128 Y250 F6000','M104 S0','M140 S0','M106 S0','RESET_VELOCITY_LIMIT','M84',`SET_DISPLAY_TEXT MSG="${servo?(en?'Done':'Hotovo'):en?'Done. Take the '+(fixIn?'felt pen':'pencil')+' out':'Hotovo. Vyndej '+(fixIn?'fix':'tuzku')}"`,'');
  return L.join('\n');
}
function fileName(){
  const n=srcType==='text'?$('txt').value.trim().split('\n')[0]:srcType==='test'?'test':(names[srcType]||'kresba').replace(/\.[^.]+$/,'');
  return 'plotter_'+(n.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^A-Za-z0-9]+/g,'_').replace(/^_+|_+$/g,'').slice(0,30)||'kresba')+'.gcode';
}
$('export').onclick=()=>{
  validate(); if(problem) return;
  if(host){ saving=true; buttons(); msg(tr('Ukládám…')); host.postMessage({command:'save',name:fileName(),gcode:gcode(),lang:lang()}); return; }
  const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([gcode()],{type:'text/plain'})); a.download=fileName(); a.click();
};

const needAddress=()=>{ $('addrbox').open=true; $('addr').focus(); };
$('send').onclick=()=>{
  validate(); if(problem) return;
  if(!$('addr').value.trim()){ needAddress(); return msg(tr('Nejdřív zadej adresu tiskárny.'),'err'); }
  if(!host) return msg(tr('Odeslat jde jen z Orcy.'),'err');
  saving=true; buttons(); msg(tr('Odesílám do tiskárny…'));
  // the plugin works in Orca's main thread: let the message show first
  setTimeout(()=>host.postMessage({command:'send',name:fileName(),gcode:gcode(),lang:lang(),address:$('addr').value}),60);
};
$('addr').addEventListener('input',save);

/* ---------- events ---------- */
let tmr=null; const later=()=>{ clearTimeout(tmr); tmr=setTimeout(rebuild,180); };
function readFile(f, how){ return new Promise((ok,no)=>{ const r=new FileReader(); r.onload=()=>ok(r.result); r.onerror=no; r[how](f); }); }
async function openFile(kind, f){
  if(!f) return; names[kind]=f.name;
  try{
    if(kind==='svg') svgDoc=parseSvg(await readFile(f,'readAsText'));
    else { const im=new Image(); im.src=await readFile(f,'readAsDataURL'); await im.decode(); if(kind==='image') imageEl=im; else photoEl=im; }
    rebuild();
  }catch(e){ msg(tr('Soubor se nepodařilo otevřít. Fotky HEIC nejdřív ulož jako JPG.'),'err'); }
}
$('imgfile').onchange=e=>openFile('image',e.target.files[0]);
$('photofile').onchange=e=>openFile('photo',e.target.files[0]);
$('svgfile').onchange=e=>openFile('svg',e.target.files[0]);
document.querySelectorAll('.tabs button').forEach(b=>b.onclick=()=>{ setTab(b.dataset.src); rebuild(); });
['txt','font','weight','w','outline','fill','pen','hang','thr','inv','minlen','pstyle','pspace','ptones','pbright','pcontrast','pct','pcb','pcl','pcr'].forEach(id=>$(id).addEventListener('input',later));
['px','py'].forEach(id=>$(id).addEventListener('input',()=>{ save(); place(); }));
['colors','maxcol'].forEach(id=>$(id).addEventListener('input',later));
['mode','cup','cdown','wup','wdown','paper','paperx','papery','paperw','paperh','zdraw','zhop','offx','offy','vdraw','vtravel'].forEach(id=>$(id).addEventListener('input',()=>{
  if(id==='paper' && ['max','own'].includes($('paper').value) || (id==='offx'||id==='offy') && $('paper').value==='max') paperFront();
  save(); showMode(); refresh(); }));
document.querySelectorAll('#toolsel button').forEach(b=>b.onclick=()=>{
  if(b.dataset.tool===$('tool').value) return;
  useTool(b.dataset.tool); if($('paper').value==='max') paperFront(); save(); showMode(); rebuild();
});
$('front').onclick=()=>{ paperFront(); save(); refresh(); };
$('corbtn').onclick=()=>{
  const r=parseFloat(String($('corx').value).replace(',','.')), b=parseFloat(String($('cory').value).replace(',','.'));
  if(!isFinite(r)&&!isFinite(b)) return;
  const fix=(id,d)=>{ if(isFinite(d)) $(id).value=Math.round(((num(id)||0)+d)*100)/100; };
  fix('offx',r); fix('offy',b); if($('paper').value==='max') paperFront(); $('corx').value=$('cory').value=0; save(); showMode(); refresh();
  if(!problem) msg(tr('Poloha tužky opravena.'),'done');
};
$('center').onclick=()=>{
  const ps=paperSize(); if(!ps||!result.w) return; const [pw,ph]=ps, R=penRange();
  // centre on the whole paper; when that is out of reach, centre on the reachable part of the paper, then keep inside the reach
  const one=(p0,len,w,lo,hi)=>{
    let v=p0+(len-w)/2;
    if(v<lo||v+w>hi){ const a=Math.max(p0,lo), b=Math.min(p0+len,hi); if(b>a) v=a+(b-a-w)/2; }
    if(hi-lo<w) return Math.round(v);
    const a=Math.ceil(lo-1e-9), b=Math.floor(hi-w+1e-9);
    return a<=b?Math.min(b,Math.max(a,Math.round(v))):(lo+hi-w)/2;
  };
  $('px').value=one(num('paperx'),pw,result.w,R.x0,R.x1); $('py').value=one(num('papery'),ph,result.h,R.y0,R.y1); save(); place();
};
let folder='';
const showFolder=()=>{ $('where').textContent=folder?tr('Ukládá se do:')+' '+folder:''; };
$('lang').onchange=()=>{ applyLang(); showFolder(); save(); place(); };
window.addEventListener('resize',fitCanvas);
window.addEventListener('skinchange',draw);
// the preview must follow its box when the message bar or the legend change height
if(window.ResizeObserver){ let last=''; new ResizeObserver(()=>{ const w=cv.parentElement, k=w.clientWidth+'x'+w.clientHeight; if(k!==last){ last=k; fitCanvas(); } }).observe(cv.parentElement); }

let started=false;
function start(config){
  if(started) return; started=true;
  if(!config||!(config[HOLDER]||config).lang) $('lang').value=/^(cs|sk)/.test(navigator.language||'')?'cs':'en';
  load(config); collectTexts(); applyLang(); showMode(); showFolder(); fitCanvas(); rebuild();
}
function boot(n){
  host=findHost();
  if(!host){ if(n<40) return void setTimeout(()=>boot(n+1),50); let s=null; try{ s=JSON.parse(localStorage.getItem('plotter')); }catch(e){} return start(s); }
  host.onMessage(m=>{
    if(!m) return;
    if(m.type==='init'){ folder=m.folder||''; start(m.config); }
    if(m.type==='saved'){ saving=false; buttons(); msg(tr('Uloženo:')+' '+m.path,'done'); }
    if(m.type==='sent'){ saving=false; buttons(); if(m.started) msg(tr('Odesláno. Na displeji tiskárny potvrď, že můžeš kreslit.'),'done'); else msg(tr('Soubor je v tiskárně, ale spuštění nepotvrdila. Podívej se na displej, soubor:')+' '+m.name,'err'); }
    if(m.type==='error'){ saving=false; buttons(); msg(m.text,'err'); if(m.field==='address') needAddress(); }
  });
  host.postMessage({command:'ready'});
  setTimeout(()=>start(null),4000); // no answer from the plugin: start with the defaults, saving still works
}
/* ---------- simulace pohybu hlavy (okno_5) ---------- */
/* Cista cast (bez DOM): rozbor souboru, jizda domu, mezery mezi obrysy. Zkouší se v node: module.exports. */
const SIMX=(()=>{
/* ==== ROZMERY (z modelu na internetu). Souradnice mm: X doprava, Y dozadu, 0/0 = levy predni roh podlozky. ==== */
/*SIMD:BEGIN*/
/* Rozměry: sim/rozmery.json (CAD OpenCentauri, X=x_cad+309.36, Y=y_cad-30.10); přední sloupky = řez CAD ve výšce hlavy a držáku (z 289..372), jen přední lem Y<-40; rám dvířek z projektu rámu */
const SIMD={"unc":1,"room":{"x0":-67.5,"x1":328.5,"y0":-75,"y1":352.9,"nof":1},"head":[{"n":"hlava","p":[33.2,45.5,34.2,44.7,34.7,31.1,33.7,-34.8,25.6,-37.7,-18.7,-37.7,-26.5,-34.9,-27.0,-34.4,-27.2,-27.9,-27.7,0.1,-27.5,44.7,-26.5,45.5]}],"holders":{"v4":{"tip":[-22.4,-32.8],"parts":[{"n":"kryt a držák v4","p":[2.4,-42.1,25.3,-42.1,25.2,-41.8,26.2,-40.8,31.3,-40.8,34.8,-37.3,34.8,25.5,33.8,26.7,19.7,26.7,19.6,11.5,18.6,10.4,11.7,10.5,7.7,6.5,7.7,-6.2,7.2,-6.8,7.2,-8.3,6.2,-9.3,5.4,-8.5,-2.2,-8.5,-11.4,-8.5,-12.4,-7.5,-12.4,25.4,-12.7,25.8,-12.7,26.7,-26.8,26.7,-26.8,26.5,-27.8,25.5,-27.8,-21.7,-27.2,-22.6,-27.2,-30.9,-26.1,-30.9,-24.2,-28.9,-22.9,-28.9,-21.8,-30.0,-17.7,-35.7,-18.8,-36.8,-23.8,-36.8,-23.8,-39.6,-18.7,-39.6,-17.7,-40.8,-2.7,-40.8,-1.6,-41.9,2.2,-41.9]},{"n":"tužka","p":[-18.4,-32.9,-18.6,-31.5,-19.3,-30.2,-20.4,-29.3,-21.7,-28.9,-23.1,-28.9,-24.5,-29.3,-25.5,-30.2,-26.2,-31.5,-26.5,-32.9,-26.2,-34.2,-25.5,-35.5,-24.5,-36.4,-23.1,-36.9,-21.7,-36.9,-20.4,-36.4,-19.3,-35.5,-18.6,-34.2],"tool":1}]},"fix":{"tip":[-22.4,-33.2],"parts":[{"n":"kryt a držák v4","p":[2.4,-42.1,25.3,-42.1,25.2,-41.8,26.2,-40.8,31.3,-40.8,34.8,-37.3,34.8,25.5,33.8,26.7,19.7,26.7,19.6,11.5,18.6,10.4,11.7,10.5,7.7,6.5,7.7,-6.2,7.2,-6.8,7.2,-8.3,6.2,-9.3,5.4,-8.5,-2.2,-8.5,-11.4,-8.5,-12.4,-7.5,-12.4,25.4,-12.7,25.8,-12.7,26.7,-26.8,26.7,-26.8,26.5,-27.8,25.5,-27.8,-21.7,-27.2,-22.6,-27.2,-30.9,-26.1,-30.9,-24.2,-28.9,-22.9,-28.9,-21.8,-30.0,-17.7,-35.7,-18.8,-36.8,-23.8,-36.8,-23.8,-39.6,-18.7,-39.6,-17.7,-40.8,-2.7,-40.8,-1.6,-41.9,2.2,-41.9]},{"n":"fix","p":[-18.1,-33.2,-18.3,-31.7,-19.1,-30.4,-20.2,-29.4,-21.7,-28.9,-23.2,-28.9,-24.6,-29.4,-25.8,-30.4,-26.5,-31.7,-26.8,-33.2,-26.5,-34.7,-25.8,-36.0,-24.6,-37.0,-23.2,-37.5,-21.7,-37.5,-20.2,-37.0,-19.1,-36.0,-18.3,-34.7],"tool":1}]}},"post":[{"n":"přední sloupek vlevo","p":[-43.5,-40.0,-29.2,-40.1,-28.6,-50.2,-45.0,-50.4,-48.0,-49.6,-48.2,-49.1,-44.5,-50.1,-28.9,-49.8,-29.4,-48.8,-29.8,-40.4,-42.5,-40.4]},{"n":"přední sloupek vpravo","p":[304.2,-40.1,289.4,-40.8,289.8,-46.1,299.2,-46.1,299.8,-50.1,305.2,-50.1,309.0,-49.1,308.8,-49.6,305.8,-50.4,299.5,-50.4,298.8,-46.4,289.5,-46.4,289.1,-46.0,289.1,-40.5,290.5,-40.0]}],"draw":[{"n":"stěrač","p":[167.7,259.9,179.7,259.9,179.7,273.7,167.7,273.7]},{"n":"odpadní zásobník","p":[166,259.9,197.6,259.9,197.6,284.9,166,284.9]}],"blocks":[-29.5,290.5],"doors":{"open":[],"closed":[{"n":"dvířka","p":[-44.6,-53.1,312.4,-53.1,312.4,-47.1,-44.6,-47.1]}],"frame":[{"n":"dvířka s rámem","p":[-44.6,-71.1,312.4,-71.1,312.4,-65.1,-44.6,-65.1]},{"n":"stojka rámu vlevo","p":[-44.6,-51.1,-29.8,-51.1,-29.8,-64.1,-33.8,-68.1,-43.1,-68.1,-44.6,-66.6]},{"n":"závěs rámu vlevo","p":[-29.8,-51.1,-26.1,-51.1,-26.1,-55.4,-29.8,-55.4]},{"n":"stojka rámu vpravo","p":[312.4,-51.1,300.7,-51.1,300.7,-68.1,310.9,-68.1,312.4,-66.6]},{"n":"lišta rámu vpravo","p":[300.7,-51.1,299.1,-51.1,295.3,-47.3,289.8,-47.3,289.8,-63.1,300.7,-63.1]}]}};
/*SIMD:END*/
/* ==== stroj (cc/cfg/machine.cfg + shared-macros.cfg homing_override); zrychleni se nepocita ==== */
const MC={hv:80,retY:30,retX:20,xmin:-2,xmax:256,ymin:-2,ymax:265,maxV:500,zV:20,zlift:5,zhome:6,home:[128,128],ramp:.5,ask:2,sweepX:245,sweepX0:5};
const PH=['Najíždí domů','Přejíždí','Kreslí','Odjíždí','Zvedá tužku','Spouští tužku','Čeká','Čeká na potvrzení'];
/* ---- geometrie: mnohouhelniky jako ploche pole [x0,y0,x1,y1,...] ---- */
const ptSeg=(px,py,ax,ay,bx,by)=>{const dx=bx-ax,dy=by-ay,l=dx*dx+dy*dy;let t=l?((px-ax)*dx+(py-ay)*dy)/l:0;t=t<0?0:t>1?1:t;const x=ax+t*dx-px,y=ay+t*dy-py;return Math.sqrt(x*x+y*y)};
const inside=(P,x,y)=>{let c=false;const n=P.length>>1;for(let i=0,j=n-1;i<n;j=i++){const xi=P[2*i],yi=P[2*i+1],xj=P[2*j],yj=P[2*j+1];if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)c=!c}return c};
const bnd=(P,x,y)=>{let d=1e9;const n=P.length>>1;for(let i=0;i<n;i++){const j=(i+1)%n,q=ptSeg(x,y,P[2*i],P[2*i+1],P[2*j],P[2*j+1]);if(q<d)d=q}return d};
const ori=(ax,ay,bx,by,cx,cy)=>(bx-ax)*(cy-ay)-(by-ay)*(cx-ax);
/* mezera mezi dvema mnohouhelniky; zaporna = prekryv (priblizne: nejhlubsi vrchol uvnitr druheho) */
function gap(A,B){
 const na=A.length>>1,nb=B.length>>1;let d=1e9,cr=false;
 for(let i=0;i<na;i++){const i2=(i+1)%na,ax=A[2*i],ay=A[2*i+1],cx=A[2*i2],cy=A[2*i2+1];
  for(let j=0;j<nb;j++){const j2=(j+1)%nb,bx=B[2*j],by=B[2*j+1],ex=B[2*j2],ey=B[2*j2+1];
   let q=ptSeg(ax,ay,bx,by,ex,ey);if(q<d)d=q;q=ptSeg(bx,by,ax,ay,cx,cy);if(q<d)d=q;
   if(!cr&&ori(ax,ay,cx,cy,bx,by)*ori(ax,ay,cx,cy,ex,ey)<0&&ori(bx,by,ex,ey,ax,ay)*ori(bx,by,ex,ey,cx,cy)<0)cr=true}}
 const inA=inside(B,A[0],A[1]),inB=inside(A,B[0],B[1]);
 if(!cr&&!inA&&!inB)return d;
 return -(depth(A,B)||.001)}
/* hloubka pronikuti: nejmensi posun podel normaly nejake hrany (presne pro vypukle tvary, jinak priblizne) */
function depth(A,B){let best=1e9;
 for(const P of[A,B]){const n=P.length>>1;for(let i=0;i<n;i++){const j=(i+1)%n;let nx=P[2*j+1]-P[2*i+1],ny=P[2*i]-P[2*j],l=Math.hypot(nx,ny);if(!l)continue;nx/=l;ny/=l;
  let a0=1e9,a1=-1e9,b0=1e9,b1=-1e9;
  for(let k=0;k<A.length;k+=2){const v=A[k]*nx+A[k+1]*ny;if(v<a0)a0=v;if(v>a1)a1=v}
  for(let k=0;k<B.length;k+=2){const v=B[k]*nx+B[k+1]*ny;if(v<b0)b0=v;if(v>b1)b1=v}
  const o=Math.min(a1-b0,b1-a0);if(o<best)best=o}}
 return best<1e9?best:0}
const bbox=P=>{let a=1e9,b=1e9,c=-1e9,e=-1e9;for(let i=0;i<P.length;i+=2){if(P[i]<a)a=P[i];if(P[i]>c)c=P[i];if(P[i+1]<b)b=P[i+1];if(P[i+1]>e)e=P[i+1]}return[a,b,c,e]};
const rect=(a,b,c,d)=>new Float64Array([a,b,c,b,c,d,a,d]);
/* ---- prekazky ---- */
function obstacles(M){
 const r=M.room,B=300,part=(n,p)=>({n,p:p instanceof Float64Array?p:new Float64Array(p)}),
  W=[['L','Vlevo','vlevo',part('levá stěna',rect(r.x0-B,-B,r.x0,B))],['R','Vpravo','vpravo',part('pravá stěna',rect(r.x1,-B,r.x1+B,B))],
     ['B','Vzadu','vzadu',part('zadní stěna',rect(-B,r.y1,B,r.y1+B))],['F','Vpředu','vpředu',part('přední hrana',rect(-B,r.y0-B,B,r.y0))]].filter(w=>!(r.nof&&w[0]==='F'));
 const o=W.map(([id,label,where,p])=>({id,label,where,parts:[p]}));
 if(M.post&&M.post.length)o.push({id:'P',label:'Přední sloupek',where:'u předního sloupku',only:'kryt a držák v4',parts:M.post.map(w=>part(w.n,w.p))});
 const D=[['open','Dvířka','u dvířek'],['closed','Dvířka','u dvířek'],['frame','Dvířka s rámem','u rámu dvířek']];
 D.forEach(([k,label,where],i)=>o.push({id:'D'+i,door:i,label,where,parts:(M.doors[k]||[]).map(w=>part(w.n,w.p))}));
 o.forEach(x=>x.parts.forEach(q=>q.bb=bbox(q.p)));
 return o}
/* pohyblive obrysy relativne k tryske: hlava + drzak (posunuty o offx/offy) */
function movers(M,hk,off){
 const H=M.holders[hk]||M.holders.v4,m=[];
 for(const q of M.head)m.push({n:q.n,p:Float64Array.from(q.p)});
 for(const q of H.parts){const p=Float64Array.from(q.p);if(q.tool)for(let i=0;i<p.length;i+=2){p[i]+=off[0]-H.tip[0];p[i+1]+=off[1]-H.tip[1]}m.push({n:q.n,p,tool:q.tool})}
 let bb=[1e9,1e9,-1e9,-1e9];for(const q of m){const b=bbox(q.p);bb=[Math.min(bb[0],b[0]),Math.min(bb[1],b[1]),Math.max(bb[2],b[2]),Math.max(bb[3],b[3])]}
 return{parts:m,bb}}
/* ---- rozbor souboru ---- */
function* parseG(text,o){
 const A={t0:[],d:[],x0:[],y0:[],x1:[],y1:[],z0:[],z1:[],k:[],pen:[]},note={},unk={};
 let x=MC.home[0],y=MC.home[1],z=0,f=3000,t=0,pen=0,stage=0,last='',homeIdx=-1,ins=-1,n=0;
 const push=(k,nx,ny,nz,d,p)=>{A.t0.push(t);A.d.push(d);A.x0.push(x);A.y0.push(y);A.x1.push(nx);A.y1.push(ny);A.z0.push(z);A.z1.push(nz);A.k.push(k);A.pen.push(p);x=nx;y=ny;z=nz;t+=d;n++};
 const move=(nx,ny,nz,v,k)=>{const dx=nx-x,dy=ny-y,dz=nz-z,L=Math.hypot(dx,dy,dz);if(L<1e-9)return;v=Math.min(v,MC.maxV);let d=L/v;if(dz&&Math.abs(dz)/d>MC.zV)d=Math.abs(dz)/MC.zV;
  if(k===undefined)k=stage===0?0:((!o.servo||pen)&&Math.max(z,nz)<=o.zdraw+1e-6?2:1);push(k,nx,ny,nz,d,k===2?1:0)};
 const hom=(ax)=>{ // G28 jedne osy: najet, odjet, znovu pomalu (Klipper)
  const a=ax==='Y'?[1,MC.ymin,MC.retY]:[0,MC.xmax,-MC.retX];const P=(c)=>ax==='Y'?[x,c]:[c,y];
  let p=P(a[1]);move(p[0],p[1],z,MC.hv,0);if(ax==='Y'&&homeIdx<0)homeIdx=n-1;
  p=P(a[1]+a[2]);move(p[0],p[1],z,MC.hv,0);p=P(a[1]);move(p[0],p[1],z,MC.hv/2,0)};
 const g28=(par)=>{const all=!/[XYZ]/.test(par),has=c=>all||par.includes(c);
  move(x,y,z+MC.zlift,MC.zV,0);
  if(has('Y'))hom('Y');if(has('X'))hom('X');if(has('X')&&has('Y'))hom('Y');
  if(has('Z')){move(MC.home[0],MC.home[1],z,100,0);push(0,x,y,0,MC.zhome,0)}};
 const L=text.split('\n');
 for(let li=0;li<L.length;li++){if((li&4095)===4095)yield;let s=L[li];if(!s)continue;
  if(s.charCodeAt(0)===59){if(s.startsWith(';LAYER:0'))stage=1;continue}
  const c=s.indexOf(';');if(c>0)s=s.slice(0,c);s=s.trim();if(!s)continue;
  const w=s.split(' '),cmd=w[0];
  if(cmd==='G1'||cmd==='G0'){let nx=x,ny=y,nz=z;for(let i=1;i<w.length;i++){const v=parseFloat(w[i].slice(1));if(!isFinite(v))continue;const l=w[i][0];if(l==='X')nx=v;else if(l==='Y')ny=v;else if(l==='Z')nz=v;else if(l==='F')f=v}
   move(nx,ny,nz,f/60)}
  else if(cmd==='G4'){const p=parseFloat((w.find(q=>q[0]==='P')||'P0').slice(1))/1000||0;if(p>0)push(6,x,y,z,p,pen&&z<=o.zdraw+1e-6?1:0)}
  else if(cmd==='G28')g28(s.slice(3));
  else if(o.servo&&cmd===o.up&&cmd){pen=0;push(4,x,y,z,MC.ramp,0)}
  else if(o.servo&&cmd===o.down&&cmd){push(5,x,y,z,MC.ramp,0);pen=1}
  else if(cmd==='PAUSE_BASE'){note[n]=last;if(homeIdx>=0&&!stage&&ins<0)ins=n;push(7,x,y,z,MC.ask,pen)}
  else if(cmd==='RESPOND'){const m=/action:prompt_begin (.*?)"?$/.exec(s);if(m)last=m[1]}
  else if(/^(M400|M220|M221|M140|M104|M106|M84|M82|M83|G90|G21|SET_GCODE_VARIABLE|SET_DISPLAY_TEXT|SET_VELOCITY_LIMIT|RESET_VELOCITY_LIMIT)$/.test(cmd));
  else unk[cmd]=(unk[cmd]||0)+1;}
 let lastD=-1;for(let i=0;i<n;i++)if(A.k[i]===2)lastD=i;
 if(lastD>=0)for(let i=lastD+1;i<n;i++)if(A.k[i]===1)A.k[i]=3;
 const F=a=>Float64Array.from(a);
 return{n,t0:F(A.t0),d:F(A.d),x0:F(A.x0),y0:F(A.y0),x1:F(A.x1),y1:F(A.y1),z0:F(A.z0),z1:F(A.z1),k:Uint8Array.from(A.k),pen:Uint8Array.from(A.pen),note,total:t,unknown:unk,homeIdx,ins,lines:L.length}}
const runSync=g=>{let r;while(!(r=g.next()).done);return r.value};
const parse=(t,o)=>runSync(parseG(t,o));
const segAt=(S,t)=>{let a=0,b=S.n-1;while(a<b){const m=(a+b+1)>>1;if(S.t0[m]<=t)a=m;else b=m-1}return a};
function stateAt(S,t){if(!S.n)return{x:MC.home[0],y:MC.home[1],z:0,k:0,pen:0,i:0,f:0};t=Math.max(0,Math.min(S.total,t));const i=segAt(S,t),f=S.d[i]>0?Math.min(1,(t-S.t0[i])/S.d[i]):1;
 return{i,f,x:S.x0[i]+(S.x1[i]-S.x0[i])*f,y:S.y0[i]+(S.y1[i]-S.y0[i])*f,z:S.z0[i]+(S.z1[i]-S.z0[i])*f,k:S.k[i],pen:S.pen[i]}}
/* bez serva se tuzka nasazuje az pri potvrzeni po najeti domu, do te doby na hlave neni; se servem je v drzaku porad (-1) */
const insertAt=S=>S.ins;
/* ---- nejmensi mezera po cele draze (krok <= 1 mm, koncove body presne, hustou drahu retezime po 0,5 mm) ---- */
function* clearance(S,obs,mv,opt){
 opt=opt||{};const res=obs.map(o=>({o,gap:1e9,t:0,x:0,y:0,k:0,part:'',mover:''}));
 const tmp=mv.parts.map(q=>new Float64Array(q.p.length)),bw=mv.bb;let cnt=0,evals=0,lx=-1e9,ly=-1e9;
 const ins=insertAt(S);let now=0;
 const at=(px,py,t,k)=>{
  const x0=px+bw[0],y0=py+bw[1],x1=px+bw[2],y1=py+bw[3];let moved=false;evals++;
  for(const r of res){if(!r.o.parts.length)continue;
   for(const q of r.o.parts){const b=q.bb,gx=Math.max(0,b[0]-x1,x0-b[2]),gy=Math.max(0,b[1]-y1,y0-b[3]);const lb=Math.hypot(gx,gy);if(lb>0&&lb>=r.gap)continue;
    if(!moved){mv.parts.forEach((m,i)=>{const a=m.p,c=tmp[i];for(let j=0;j<a.length;j+=2){c[j]=a[j]+px;c[j+1]=a[j+1]+py}});moved=true}
    for(let i=0;i<tmp.length;i++){if(mv.parts[i].tool&&now<ins)continue;if(r.o.only&&mv.parts[i].n!==r.o.only)continue;const g=gap(tmp[i],q.p);if(g<r.gap){r.gap=g;r.t=t;r.x=px;r.y=py;r.k=k;r.part=q.n;r.mover=mv.parts[i].n}}}}
  lx=px;ly=py};
 if(S.n&&!opt.skipHome&&!opt.onlyHome)at(S.x0[0],S.y0[0],0,0);
 for(let i=0;i<S.n;i++){now=i;const k=S.k[i];if(k>3||(opt.skipHome&&k===0)||(opt.onlyHome&&k!==0))continue;
  const dx=S.x1[i]-S.x0[i],dy=S.y1[i]-S.y0[i],len=Math.hypot(dx,dy);if(len<1e-9)continue;
  const nx=S.k[i+1]!==k||i===S.n-1,steps=Math.max(1,Math.ceil(len));
  for(let j=1;j<=steps;j++){const f=j/steps,px=S.x0[i]+dx*f,py=S.y0[i]+dy*f;
   if(j===steps&&nx||Math.hypot(px-lx,py-ly)>=.5)at(px,py,S.t0[i]+S.d[i]*f,k);
   if((++cnt&2047)===0)yield}}
 if(opt.sweepHome&&!opt.skipHome&&S.homeIdx>=0){ // pred prvnim G28 Y neni znamo X: cela predni caru
  now=0;const hi=S.homeIdx,t=S.t0[hi]+S.d[hi];for(let x=MC.sweepX0;x<=MC.sweepX;x+=1){at(x,MC.ymin,t,0);if((++cnt&2047)===0)yield}}
 res.evals=evals;return res}
/* souhrn: nejmensi mezera pro kazdy stav dvirek (spolecne prekazky + skupina dvirek) */
function summary(res,sel,margin){
 const com=res.filter(r=>r.o.door===undefined),dr=res.filter(r=>r.o.door!==undefined);
 const pick=a=>a.reduce((m,r)=>r.gap<m.gap?r:m,{gap:1e9});
 const out=[0,1,2].map(i=>{const r=pick(com.concat(dr.filter(d=>d.o.door===i)));return{door:i,r,verdict:r.gap<0?'hit':r.gap<margin?'tight':'ok'}});
 return{out,list:com.concat(dr.filter(d=>d.o.door===sel)),worst:out[sel]}}
return{SIMD,MC,PH,parseG,gap,inside,rect,obstacles,movers,parse,segAt,stateAt,insertAt,clearance,summary,runSync,bbox}})();
if(typeof module!=='undefined')module.exports=SIMX;
/* ---------- obrazovka (potrebuje stranku: $, num, tr, lang, gcode, placed ...) ---------- */
(()=>{
if(typeof $==='undefined'||typeof gcode!=='function')return;
const {SIMD,MC,PH}=SIMX;let M=SIMD;
const T=s=>tr(s),F=(s,o)=>{s=T(s);for(const k in o)s=s.replace('{'+k+'}',o[k]);return s};
const nf=v=>{v=v<10?Math.floor(v*10+1e-9)/10:Math.floor(v+1e-9);const s=String(v);return lang()==='cs'?s.replace('.',','):s};
const clk=s=>{s=Math.round(s);return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')};
const DN=['otevřená','zavřená','zavřená s rámem'],PHW=['při najíždění domů','při přejezdu','při kreslení','při odjezdu','při zvedání tužky','při spouštění tužky','při čekání','při čekání na potvrzení'];
const PHK=[0,1,2,3,4,5,6,7];
let view='prev',S=null,res=null,sum=null,mv=null,cfg=null,obs=null,job=null,dirty=true,tmr=null,t=0,play=false,speed=5,raf=0,lastTs=0,busy=false,margin=3,sig='',ZOOM=null,dim=null;
const cv=$('simc'),g=cv.getContext('2d'),mk=()=>document.createElement('canvas'),LB=mk(),LF=mk(),LI=mk(),gb=LB.getContext('2d'),gf=LF.getContext('2d'),gi=LI.getContext('2d');
const V=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const sel=()=>+$('simdoor').value||0;
/* ---- vypocet ---- */
function runJob(gen,done){let dead=false;const step=()=>{if(dead)return;const t0=performance.now();let r;while(performance.now()-t0<8){r=gen.next();if(r.done){done(r.value);return}}setTimeout(step,0)};setTimeout(step,0);return()=>{dead=true}}
function compute(){
 if(job)job();dirty=false;busy=true;ui();
 const P={};let t0=performance.now(),text='';
 try{text=gcode()}catch(e){text=''}
 P.gcode=performance.now()-t0;const servo=$('mode').value==='servo';
 cfg={servo,up:$('cup').value,down:$('cdown').value,zdraw:num('zdraw')||3,off:[num('offx')||0,num('offy')||0],hk:$('tool').value==='fix'?'fix':'v4'};
 margin=Math.max(3,M.unc||0);let bytes=text.length,hash=2166136261;for(let i=0;i<text.length;i++)hash=Math.imul(hash^text.charCodeAt(i),16777619)>>>0;
 job=runJob((function*(){
  t0=performance.now();const S2=yield*SIMX.parseG(text,cfg);P.parse=performance.now()-t0;t0=performance.now();
  const o2=SIMX.obstacles(M),m2=SIMX.movers(M,cfg.hk,cfg.off);const R=yield*SIMX.clearance(S2,o2,m2,{sweepHome:true});P.clear=performance.now()-t0;
  return{S2,o2,m2,R,P}})(),
  r=>{job=null;busy=false;S=r.S2;obs=r.o2;mv=r.m2;res=r.R;sum=SIMX.summary(res,sel(),margin);t=Math.min(t,S.total);
   window.__sim={ip,placed:()=>placed,paperBox:()=>typeof paperSize==='function'?paperSize():null,LI,LF,view:()=>VW,X:SIMX,obs,mv,margin,S,res,sum,perf:r.P,bytes,hash,cfg,text,get busy(){return busy},get t(){return t},set t(v){seek(v)},setView,setDoor:i=>{$('simdoor').value=i;recalc()},zoom:z=>{ZOOM=z;fit();paint()},unknown:S.unknown,M};
   layers();ui();paint()})}
function sched(){if(view!=='sim'){dirty=true;return}clearTimeout(tmr);tmr=setTimeout(compute,250)}
/* ---- kresleni ---- */
function wbox(){const r=M.room;let a=r.x0-10,b=r.y0-10,c=r.x1+10,d=r.y1+10;
 for(const o of obs||[])if(o.door!==undefined||o.id==='P')for(const q of o.parts){a=Math.min(a,q.bb[0]-6);b=Math.min(b,q.bb[1]-6);c=Math.max(c,q.bb[2]+6);d=Math.max(d,q.bb[3]+6)}
 return[a,b,c,d]}
let VW={s:1,x:0,y:0,d:1,box:[0,0,1,1]};
function fit(){const w=cv.parentElement,d=window.devicePixelRatio||1,cw=Math.max(200,w.clientWidth-28),ch=Math.max(160,w.clientHeight-28);
 cv.style.width=cw+'px';cv.style.height=ch+'px';cv.style.left='14px';cv.style.top='14px';
 for(const c of[cv,LB,LF,LI]){c.width=Math.round(cw*d);c.height=Math.round(ch*d)}
 const b=ZOOM?[ZOOM[0]-ZOOM[2]/2,ZOOM[1]-ZOOM[2]*ch/cw/2,ZOOM[0]+ZOOM[2]/2,ZOOM[1]+ZOOM[2]*ch/cw/2]:wbox(),s=Math.min(cv.width/(b[2]-b[0]),cv.height/(b[3]-b[1]));
 VW={s,d,box:b,x:(cv.width-s*(b[2]-b[0]))/2,y:(cv.height-s*(b[3]-b[1]))/2};layers()}
const X_=x=>VW.x+(x-VW.box[0])*VW.s,Y_=y=>VW.y+(VW.box[3]-y)*VW.s;
function poly(c,P,dx,dy){c.beginPath();for(let i=0;i<P.length;i+=2)i?c.lineTo(X_(P[i]+dx),Y_(P[i+1]+dy)):c.moveTo(X_(P[0]+dx),Y_(P[1]+dy));c.closePath()}
const FONT='-apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif';
function pill(c,txt,x,y,col){const d=VW.d;c.font=`600 ${10.5*d}px ${FONT}`;const w=c.measureText(txt).width+8*d,h=15*d;c.fillStyle='rgba(255,250,244,.9)';c.beginPath();c.roundRect(x-w/2,y-h/2,w,h,4*d);c.fill();c.fillStyle=col||'#25201e';c.textAlign='center';c.textBaseline='middle';c.fillText(txt,x,y+.5*d)}
function layers(){
 if(!obs)return;const d=VW.d,W=LB.width,H=LB.height,ink=V('--ink')||'#25201e',mu=V('--muted')||'#423731',coral=V('--coral'),ochre=V('--ochre'),teal=V('--teal');
 gb.setTransform(1,0,0,1,0,0);gb.clearRect(0,0,W,H);gb.setLineDash([]);gb.lineJoin='round';
 const r=M.room;poly(gb,SIMX.rect(r.x0,r.y0,r.x1,r.y1),0,0);gb.fillStyle=V('--inner')||'rgba(255,250,245,.4)';gb.fill();gb.strokeStyle=mu;gb.lineWidth=2*d;gb.stroke();
 const ds=sel();
 for(const q of M.draw||[]){poly(gb,q.p,0,0);gb.fillStyle='rgba(153,99,0,.22)';gb.fill();gb.strokeStyle=ochre;gb.lineWidth=1.2*d;gb.stroke()}
 for(const o of obs){if(o.id==='P'||(o.door!==undefined&&o.door===ds))for(const q of o.parts){poly(gb,q.p,0,0);gb.fillStyle='rgba(164,60,39,.22)';gb.fill();gb.strokeStyle=coral;gb.lineWidth=1.5*d;gb.stroke()}}
 // bed
 gb.beginPath();gb.rect(X_(0),Y_(256),256*VW.s,256*VW.s);gb.fillStyle='#fffaf4';gb.fill();
 for(let i=0;i<=256;i+=10){gb.strokeStyle=i%50===0?'#cdbdab':'#e9dfd3';gb.lineWidth=d;gb.beginPath();gb.moveTo(X_(i),Y_(0));gb.lineTo(X_(i),Y_(256));gb.moveTo(X_(0),Y_(i));gb.lineTo(X_(256),Y_(i));gb.stroke()}
 gb.strokeStyle=ink;gb.lineWidth=1.5*d;gb.strokeRect(X_(0),Y_(256),256*VW.s,256*VW.s);
 gb.fillStyle=mu;gb.font=`${10*d}px ${FONT}`;gb.textAlign='center';gb.textBaseline='alphabetic';for(let i=0;i<=250;i+=50)gb.fillText(i,X_(i),Y_(0)+12*d);
 if(typeof paperSize==='function'){const ps=paperSize(),ax=num('paperx'),ay=num('papery');if(ps&&isFinite(ax)&&isFinite(ay)){gb.fillStyle='rgba(9,100,79,.08)';gb.fillRect(X_(ax),Y_(ay+ps[1]),ps[0]*VW.s,ps[1]*VW.s);gb.strokeStyle='#09644f';gb.lineWidth=1.5*d;gb.strokeRect(X_(ax),Y_(ay+ps[1]),ps[0]*VW.s,ps[1]*VW.s)}}
 // labels of the fixed parts (only where there is room)
 const lab=(txt,x,y,col)=>{if(VW.s>.55*d)pill(gb,T(txt),X_(x),Y_(y),col)};
 for(const q of M.draw||[])if(q.n==='stěrač')lab('stěrač',173.7,q.p[5]+7,'#996300');
 for(const o of obs){if(o.door===ds&&o.parts[0]){const b=o.parts[0].bb;lab(o.parts.length>1||ds===2?'rám dvířek':'dvířka',(b[0]+b[2])/2,b[1]-7,'#a43c27')}}
 if(VW.s>.7*d)lab('▼ vpředu',128,r.y0+8,'#423731');
 // faint path + (ink is reset)
 gf.setTransform(1,0,0,1,0,0);gf.clearRect(0,0,W,H);gf.lineJoin=gf.lineCap='round';gf.strokeStyle='rgba(37,32,30,.28)';gf.lineWidth=Math.max(d,(num('pen')||.5)*VW.s);gf.beginPath();
 if(S){const ox=cfg.off[0],oy=cfg.off[1];let px=1e9,py=1e9;for(let i=0;i<S.n;i++)if(S.k[i]===2){if(S.x0[i]!==px||S.y0[i]!==py)gf.moveTo(X_(S.x0[i]+ox),Y_(S.y0[i]+oy));gf.lineTo(X_(S.x1[i]+ox),Y_(S.y1[i]+oy));px=S.x1[i];py=S.y1[i]}}
 gf.stroke();inkIdx=0;gi.setTransform(1,0,0,1,0,0);gi.clearRect(0,0,W,H)}
let inkIdx=0;
function inkTo(i,f){ // drawn strokes: whole segments below i, plus the part of segment i
 if(i<inkIdx){inkIdx=0;gi.clearRect(0,0,LI.width,LI.height)}
 gi.lineJoin=gi.lineCap='round';gi.strokeStyle='#25201e';gi.lineWidth=Math.max(VW.d*1.3,(num('pen')||.5)*VW.s);gi.beginPath();let px=1e9,py=1e9,any=false;
 const ox=cfg.off[0],oy=cfg.off[1];for(let j=inkIdx;j<i;j++)if(S.k[j]===2){if(S.x0[j]!==px||S.y0[j]!==py)gi.moveTo(X_(S.x0[j]+ox),Y_(S.y0[j]+oy));gi.lineTo(X_(S.x1[j]+ox),Y_(S.y1[j]+oy));px=S.x1[j];py=S.y1[j];any=true}
 if(any)gi.stroke();inkIdx=i;
 }
function inkPart(i,f){const ox=cfg.off[0],oy=cfg.off[1];
 if(S.k[i]===2&&f>0){g.strokeStyle='#25201e';g.lineWidth=gi.lineWidth;g.lineCap='round';g.beginPath();const e=ip(i,f);g.moveTo(X_(S.x0[i]+ox),Y_(S.y0[i]+oy));g.lineTo(X_(e[0]),Y_(e[1]));g.stroke()}}
const ip=(i,f)=>[S.x0[i]+(S.x1[i]-S.x0[i])*f+cfg.off[0],S.y0[i]+(S.y1[i]-S.y0[i])*f+cfg.off[1]]; // pencil point on segment i
function paint(){
 if(view!=='sim')return;const W=cv.width,H=cv.height,d=VW.d;g.setTransform(1,0,0,1,0,0);g.clearRect(0,0,W,H);
 g.drawImage(LB,0,0);g.drawImage(LF,0,0);if(!S||!mv){return}
 const st=SIMX.stateAt(S,t);inkTo(st.i,st.f);g.drawImage(LI,0,0);inkPart(st.i,st.f);
 const ink=V('--ink')||'#25201e',teal=V('--teal'),ochre=V('--ochre'),coral=V('--coral'),ox=cfg.off[0],oy=cfg.off[1];
 // head (semi transparent), holder, servo
 const hasPen=st.i>=SIMX.insertAt(S);
 mv.parts.forEach((q,i)=>{if(q.tool&&!hasPen)return;const hd=i<M.head.length;poly(g,q.p,st.x,st.y);g.fillStyle=hd?'rgba(120,100,90,.16)':/servo|páčka/.test(q.n)?'rgba(9,100,79,.22)':'rgba(153,99,0,.24)';g.fill();g.strokeStyle=hd?mu_():/servo|páčka/.test(q.n)?teal:ochre;g.lineWidth=1.4*d;g.stroke()});
 // pose with the least room (also when it comes from the home check at an unknown start X): dashed outline of the holder
 const wr=sum&&sum.worst.r;if(wr&&wr.gap<1e8){mv.parts.forEach((q,i)=>{if(i>=M.head.length&&!(q.tool&&wr.k===0)){poly(g,q.p,wr.x,wr.y);g.setLineDash([5*d,4*d]);g.strokeStyle=coral;g.lineWidth=1.6*d;g.stroke();g.setLineDash([])}});
  if(VW.s>.4*d)pill(g,T('nejmenší místo'),X_(wr.x+M.holders.v4.parts[0].p[0]),Y_(wr.y-46),'#a43c27')}
 // nearest obstacle part (chosen state) highlighted when close
 const cur=nearest(st.x,st.y,hasPen);if(cur&&cur.g<margin*2){poly(g,cur.q.p,0,0);g.strokeStyle=coral;g.lineWidth=2.4*d;g.stroke()}
 const nx=X_(st.x),ny=Y_(st.y),px=X_(st.x+ox),py=Y_(st.y+oy);
 if(hasPen){g.setLineDash([3*d,3*d]);g.strokeStyle=mu_();g.lineWidth=d;g.beginPath();g.moveTo(nx,ny);g.lineTo(px,py);g.stroke();g.setLineDash([])}
 g.beginPath();g.arc(nx,ny,4*d,0,7);g.fillStyle=ink;g.fill();g.strokeStyle='#fffaf4';g.lineWidth=1.2*d;g.stroke();
 if(hasPen){g.beginPath();g.arc(px,py,5*d,0,7);if(st.pen){g.fillStyle=teal;g.fill();g.strokeStyle='#fffaf4';g.lineWidth=1.4*d;g.stroke()}else{g.fillStyle='rgba(255,250,244,.85)';g.fill();g.strokeStyle=teal;g.lineWidth=2*d;g.stroke()}}
 if(VW.s>.4*d){const gp=Math.hypot(px-nx,py-ny);pill(g,T('tryska'),nx+(gp>30*d?(px<nx?24:-24)*d:26*d),ny-(gp>30*d?0:13*d));if(hasPen)pill(g,T($('tool').value==='fix'?'fix':'tužka'),px+(gp>30*d?(px<nx?-24:24)*d:-26*d),py+(gp>30*d?0:13*d),'#09644f')}
 info(st,cur)}
const mu_=()=>V('--muted')||'#423731';
function nearest(x,y,hasPen){if(!obs||!mv)return null;const A=mv.parts.filter(q=>hasPen||!q.tool).map(q=>{const p=Float64Array.from(q.p);for(let i=0;i<p.length;i+=2){p[i]+=x;p[i+1]+=y}return p});let b=null;
 for(const o of obs){if(o.door!==undefined&&o.door!==sel())continue;for(const q of o.parts){const bb=q.bb;if(bb[0]>x+80||bb[2]<x-80||bb[1]>y+80||bb[3]<y-80)continue;for(const P of A){const gg=SIMX.gap(P,q.p);if(!b||gg<b.g)b={g:gg,q,o}}}}return b}
/* ---- ovladani a texty ---- */
function info(st,cur){const ph=T(PH[st.k]);let ph2=ph;if(st.k===7)ph2+=S.note[st.i]?': '+S.note[st.i]:'';
 $('simPh').textContent=ph2;$('simPos').textContent=F('Tryska X {a} Y {b} · Tužka X {c} Y {d} mm',{a:st.x.toFixed(1),b:st.y.toFixed(1),c:(st.x+cfg.off[0]).toFixed(1),d:(st.y+cfg.off[1]).toFixed(1)})+(cur?' · '+F('Nejblíž: {a} {b}',{a:T(cur.q.n),b:cur.g<0?T('narazí'):nf(cur.g)+' mm'}):'');
 $('simTm').textContent=clk(t)+' / '+clk(S.total);const s=$('simT');if(document.activeElement!==s||!s.matches(':active'))s.value=S.total?Math.round(t/S.total*1000):0;s.setAttribute('aria-valuetext',clk(t)+' '+T('z')+' '+clk(S.total)+', '+ph)}
function seek(v){t=Math.max(0,Math.min(S?S.total:0,v));paint()}
function stop(){play=false;cancelAnimationFrame(raf);ui()}
function tick(ts){if(!play)return;const dt=Math.min(.1,(ts-lastTs)/1000);lastTs=ts;t+=dt*speed;if(t>=S.total){t=S.total;play=false}paint();ui();if(play)raf=requestAnimationFrame(tick)}
function go(){if(!S)return;if(t>=S.total)t=0;play=true;lastTs=performance.now();raf=requestAnimationFrame(tick);ui()}
function ui(){const b=$('simPlay');b.textContent=play?T('Pozastavit'):T('Přehrát');b.disabled=!S;
 $('vwPrev').setAttribute('aria-pressed',view==='prev');$('vwSim').setAttribute('aria-pressed',view==='sim');$('vwSeg').setAttribute('aria-label',T('Zobrazení'));
 $('simT').setAttribute('aria-label',T('Čas simulace'));$('simSpd').setAttribute('aria-label',T('Rychlost'));$('simdoorL').textContent=T('Dvířka');
 [...$('simdoor').options].forEach((o,i)=>o.textContent=T(DN[i]));
 $('simSpd').querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',+x.dataset.v===speed));
 $('simRst').textContent=T('Znovu od začátku');$('simDt').firstElementChild.textContent=T('Odstupy podle modelu');
 if(busy||!sum){$('simVerd').textContent=T('Počítám…');$('simVerd').className='simverd';return}
 const w=sum.worst,r=w.r,wh=T(PHW[PHK[r.k]]);let txt,cl;
 if(w.verdict==='hit'){txt=F('Narazí: {a} {b}, chybí {c} mm',{a:T(r.part),b:wh,c:Math.ceil(-r.gap)});cl='hit'}
 else if(w.verdict==='tight'){txt=F('Těsné: {a} mm {b}, {c}',{a:nf(r.gap),b:T(r.o.where),c:wh});cl='tight'}
 else{txt=F('Celý soubor projde bez nárazu, nejméně místa: {a} mm {b}',{a:nf(r.gap),b:T(r.o.where)});cl='ok'}
 $('simVerd').textContent=txt+' '+T('(podle modelu)')+(M.prov?' '+T('Předběžné rozměry.'):'');$('simVerd').className='simverd '+cl;
 const CL=$('simCl');CL.textContent='';
 for(const r2 of sum.list){if(r2.gap>1e8)continue;const gg=r2.gap,k=gg<0?'hit':gg<margin?'tight':'ok',b=document.createElement('button');b.type='button';b.className='chip '+k;
  b.textContent=gg<0?F('{a}: narazí, chybí {b} mm',{a:T(r2.o.label),b:Math.ceil(-gg)}):F('{a} {b} mm, {c}',{a:T(r2.o.label),b:nf(gg),c:T(k==='ok'?'volno':'těsně')});
  b.title=T(r2.part)+' '+wh_(r2);b.onclick=()=>{stop();seek(r2.t)};CL.appendChild(b)}
 const tb=$('simTb');tb.textContent='';const hr=tb.insertRow(),rr=tb.insertRow();
 sum.out.forEach((o,i)=>{const h=document.createElement('th');h.scope='col';h.textContent=T(DN[i]);hr.appendChild(h);const c=rr.insertCell(),gg=o.r.gap;c.className=o.verdict+(i===sel()?' on':'');
  c.textContent=gg>1e8?T('žádná překážka'):gg<0?F('narazí, chybí {a} mm',{a:Math.ceil(-gg)}):F('{a} mm {b}, {c}',{a:nf(gg),b:T(o.r.o.where),c:T(o.verdict==='ok'?'volno':'těsně')})});
 const tk=$('simTk');tk.textContent='';if(S.total)for(const r2 of sum.list){if(r2.gap>1e8)continue;const m=document.createElement('i'),k=r2.gap<0?'hit':r2.gap<margin?'tight':'ok';m.className=k+(r2===r?' w':'');m.style.setProperty('--p',r2.t/S.total);tk.appendChild(m)}
 $('simMg').textContent=F('Těsně = méně než {a} mm (nejistota rozměrů).',{a:nf(margin)})+' '+F('Najíždění domů se počítá z polohy hlavy X {a} až {b} mm. Před spuštěním posuň hlavu zhruba doprostřed. Horní rám tiskárny simulace nehlídá.',{a:MC.sweepX0,b:MC.sweepX});ui2()}
const wh_=r=>T(PHW[PHK[r.k]]);
function ui2(){}
function recalc(){if(res){sum=SIMX.summary(res,sel(),margin);layers();ui();paint()}}
function setView(v){view=v;const sim=v==='sim';$('bed').hidden=sim;cv.hidden=!sim;document.querySelector('.legend').hidden=sim;$('simbar').hidden=!sim;
 if(sim){fit();if(dirty||!S)compute();else{ui();paint()}}else{stop();ui()}
 window.dispatchEvent(new Event('resize'))}
$('vwPrev').onclick=()=>setView('prev');$('vwSim').onclick=()=>setView('sim');
$('simPlay').onclick=()=>play?stop():go();
$('simRst').onclick=()=>{t=0;go()};
$('simT').oninput=e=>{stop();if(S)seek(e.target.value/1000*S.total)};
$('simSpd').onclick=e=>{const b=e.target.closest('button');if(b){speed=+b.dataset.v;ui()}};
$('simdoor').onchange=()=>{recalc();save()};
$('lang').addEventListener('change',()=>{ui();dirty=true;if(view==='sim')sched()});
window.addEventListener('skinchange',()=>{if(view==='sim'){layers();paint()}});
if(window.ResizeObserver)new ResizeObserver(()=>{if(view==='sim'){fit();paint()}}).observe(cv.parentElement);
$('simDt').open=innerHeight>=820&&innerWidth>=1000;
// the page refreshes after every change of the drawing, paper, holder or mode: recompute from the real file
{const r0=refresh;refresh=function(){r0.apply(this,arguments);sched()}}
ui();
})();

boot(0);
})();
</script>
</body>
</html>
"""


def output_folder():
    home = os.path.expanduser("~")
    downloads = os.path.join(home, "Downloads")
    return downloads if os.path.isdir(downloads) else home


def free_path(name):
    """A new file name every time, so nothing is ever overwritten."""
    name = re.sub(r"[^A-Za-z0-9_.]", "_", os.path.basename(str(name)))[:60]
    stem = name[:-6] if name.endswith(".gcode") else name
    stem = stem.strip("._") or "plotter"
    path, n = os.path.join(output_folder(), stem + ".gcode"), 2
    while os.path.exists(path):
        path, n = os.path.join(output_folder(), f"{stem}_{n}.gcode"), n + 1
    return path


ADDRESS = re.compile(r"(?:http://)?([A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?)(?::([0-9]{1,5}))?/?")


class SendError(Exception):
    """A reason the user can read: Czech, English, and the field to fix, if any."""

    def __init__(self, cs, en, field=None):
        super().__init__(en)
        self.cs, self.en, self.field = cs, en, field


def send_to_printer(address, name, text, start=False):
    """Upload one checked file to Moonraker and, only with start=True, start it. Returns (name on the printer, started).
    A started file asks on the printer screen before the head moves; check_gcode makes sure of that."""
    match = ADDRESS.fullmatch(address.strip())
    port = int(match[2] or 80) if match else 0
    if not 0 < port < 65536:
        raise SendError("zadej adresu tiskárny, například 192.168.1.50", "enter the printer address, for example 192.168.1.50", "address")
    stem = re.sub(r"[^A-Za-z0-9_]", "_", os.path.basename(name).removesuffix(".gcode"))[:40].strip("_") or "kresba"
    if not stem.startswith("plotter_"):  # the printer knows drawings by this name
        stem = "plotter_" + stem
    name = f"{stem}_{time.strftime('%m%d_%H%M%S')}.gcode"  # a new name, so nothing on the printer is overwritten
    connection = http.client.HTTPConnection(match[1], port, timeout=5)
    try:
        connection.connect()
        connection.sock.settimeout(20)

        def ask(method, path, body=None, headers=None):
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            data = response.read(4_000_000)
            if response.status in (401, 403):
                raise SendError("tiskárna odeslání nepovolila (chce přihlášení)", "the printer refused it (it wants a login)")
            if response.status not in (200, 201):
                raise SendError(f"tiskárna není připravená (odpověď {response.status})", f"the printer is not ready (answer {response.status})")
            return json.loads(data)

        needed = [m[1] for m in map(GUARD.fullmatch, text.splitlines()) if m]
        if needed:
            known = {str(o).lower() for o in ask("GET", "/printer/objects/list")["result"]["objects"]}
            missing = [m for m in needed if f"gcode_macro {m}".lower() not in known]
            if missing:
                raise SendError(f"tiskárna ještě nezná povely pro tužku ({', '.join(missing)})",
                                f"the printer does not know the pencil commands yet ({', '.join(missing)})")
        state = ask("GET", "/printer/objects/query?print_stats&mcu%20tuzka" + ("&configfile=settings" if needed else ""))["result"]["status"]
        if start and state["print_stats"]["state"] in ("printing", "paused"):
            raise SendError("tiskárna už něco dělá nebo čeká na potvrzení. Podívej se na její displej",
                            "the printer is busy or waits for a confirmation. Look at its screen")
        if needed and (state.get("mcu tuzka") or {}).get("non_critical_disconnected"):
            raise SendError("Arduino pro tužku není připojené k tiskárně", "the Arduino for the pencil is not connected to the printer")
        if needed:
            # An update of the printer may drop or replace domu.cfg and tuzka.cfg: look at what is really loaded now
            loaded = {k.lower(): str(v.get("gcode", "")) for k, v in state["configfile"]["settings"].items() if isinstance(v, dict)}
            if not ("Y60" in loaded.get("homing_override", "")
                    and all("_TUZKA_ZVEDNI" in loaded.get(k, "") for k in ("homing_override", "gcode_macro pause", "gcode_macro cancel_print"))):
                raise SendError("v tiskárně chybí nastavení pro držák (domu.cfg nebo tuzka.cfg), možná ho změnila aktualizace. Nekresli a nenajížděj domů",
                                "the settings for the holder (domu.cfg or tuzka.cfg) are missing on the printer, maybe after an update. Do not draw or home")
        edge = "----plotter" + os.urandom(12).hex()
        body = (f'--{edge}\r\nContent-Disposition: form-data; name="root"\r\n\r\ngcodes\r\n'
                f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
                f"Content-Type: application/octet-stream\r\n\r\n{text}\r\n--{edge}--\r\n").encode("ascii")
        # Moonraker wraps every answer in "result" except this one
        ask("POST", "/server/files/upload", body, {"Content-Type": f"multipart/form-data; boundary={edge}"})["item"]["path"]
        started = False
        if start:
            try:
                started = ask("POST", f"/printer/print/start?filename={name}")["result"] == "ok"
            except (SendError, OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
                pass  # the file is on the printer; the page says that the start was not confirmed
        return name, started
    except PermissionError:
        raise SendError("spojení nebylo povoleno. Odešli znovu a v okně Orcy zvol Ano",
                        "the connection was not allowed. Send again and choose Yes in Orca's question") from None
    except OSError:
        raise SendError("tiskárna neodpovídá. Zkontroluj adresu a jestli je zapnutá",
                        "the printer does not answer. Check the address and that it is switched on", "address") from None
    except (http.client.HTTPException, ValueError, KeyError, TypeError):
        raise SendError("na téhle adrese není tiskárna se systémem COSMOS (Klipper)", "there is no printer with COSMOS (Klipper) at this address", "address") from None
    finally:
        connection.close()


class Plotter(orca.pages.PagesPluginCapabilityBase):
    """A tab in Orca's top bar. Saving and sending run directly in on_message (Orca denies other threads); the network waits are short."""

    def get_name(self):
        return "Plotter"

    def get_icon(self):
        return "design_sketch"  # a pencil that ships with Orca

    def get_ui(self):
        return PAGE

    def reply(self, data):
        try:
            self.post_message(data)
        except Exception:
            pass

    def on_message(self, message):
        czech = True
        try:
            if isinstance(message, str):
                message = json.loads(message)
            message = message if isinstance(message, dict) else {}
            czech = message.get("lang") != "en"
            command = message.get("command")
            if command == "ready":
                try:
                    config = json.loads(self.get_config() or "{}")
                except ValueError:
                    config = {}
                self.reply({"type": "init", "config": config if isinstance(config, dict) else {}, "folder": output_folder()})
            elif command == "config":
                self.save_config(json.dumps(message.get("data") or {}))
            elif command == "save":
                self.reply(self.save(message))
            elif command == "send":
                self.reply(self.send(message))
        except Exception as error:
            self.reply({"type": "error", "text": f"Chyba pluginu: {error}" if czech else f"Plugin error: {error}"})

    def send(self, message):
        czech = message.get("lang") != "en"
        text = str(message.get("gcode") or "")
        try:
            fault = check_gcode(text)
            if fault:
                line, cs, en = fault
                raise SendError(f"{cs} (řádek {line})", f"{en} (line {line})")
            name, started = send_to_printer(str(message.get("address") or ""), str(message.get("name") or ""), text, start=True)
            return {"type": "sent", "name": name, "started": started}
        except SendError as error:
            return {"type": "error", "field": error.field,
                    "text": f"Soubor neodeslán: {error.cs}." if czech else f"File not sent: {error.en}."}

    def save(self, message):
        czech = message.get("lang") != "en"
        try:
            text = str(message.get("gcode") or "")
            fault = check_gcode(text)
            if fault:
                line, cs, en = fault
                return {"type": "error", "text": f"Soubor neuložen: {cs} (řádek {line})." if czech
                        else f"File not saved: {en} (line {line})."}
            path = free_path(message.get("name"))
            with open(path, "w", encoding="ascii", newline="\n") as f:
                f.write(text)
            return {"type": "saved", "path": path}
        except PermissionError:
            return {"type": "error", "text": "Soubor neuložen, zápis nebyl povolen. Ulož znovu a v okně Orcy zvol Ano." if czech
                    else "File not saved, writing was not allowed. Save again and choose Yes in Orca's question."}
        except Exception as error:
            return {"type": "error", "text": f"Soubor neuložen: {error}" if czech else f"File not saved: {error}"}


@orca.plugin
class PlotterPlugin(orca.base):
    def register_capabilities(self):
        # One question for the whole output folder; without it Orca asks again for every new file.
        orca.request_permissions(fs_readwrite=[os.path.join(output_folder(), "*")])
        orca.register_capability(Plotter)
