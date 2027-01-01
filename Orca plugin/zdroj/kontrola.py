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
