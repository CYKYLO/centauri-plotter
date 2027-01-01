"""Sestaví ../centauri_plotter_any.py z částí v této složce: python3 sestavit.py"""
import json
import re
from pathlib import Path

here = Path(__file__).resolve().parent
read = lambda name: (here / name).read_text(encoding="utf-8")


def vlozit(page, kotva, nove, pred=True):
    """Vloží text před (nebo za) kotvu. Kotva musí být ve stránce právě jednou, jinak sestavení spadne."""
    assert page.count(kotva) == 1, kotva
    return page.replace(kotva, nove + kotva if pred else kotva + nove)


def cast(html, jmeno):
    return re.search(r"<!--SIM:%s-->\n(.*?)<!--/SIM:%s-->" % (jmeno, jmeno), html, re.S).group(1)


def stranka():
    english = {**json.loads(read("anglictina.json")), **json.loads(read("sim_en.json"))}
    page = read("okno_1.html") + read("okno_2.js").replace("/*EN*/{}", json.dumps(english, ensure_ascii=False)) + read("okno_3.js") + read("barvy.js") + read("okno_4.js")
    # simulace pohybu: okno_5.js se vloží dovnitř uzávěru stránky těsně před boot(0); (vidí $, num, tr, lang, gcode, refresh)
    ui = read("sim_ui.html")
    page = vlozit(page, "</style>\n<script>\n/* theme:", cast(ui, "CSS"))
    page = vlozit(page, '<select id="lang"', cast(ui, "SWITCH").strip() + "\n    ")
    page = vlozit(page, '<canvas id="bed" width="800" height="800"></canvas>', cast(ui, "CANVAS").strip(), pred=False)
    page = vlozit(page, '  <div class="legend">', cast(ui, "BAR"))
    page = vlozit(page, "\nboot(0);", "\n" + read("okno_5.js"))
    assert '"""' not in page
    return page


if __name__ == "__main__":
    out = read("plugin.py").replace("#KONTROLA#", read("kontrola.py").strip()).replace("#STRANKA#", stranka())
    (here.parent / "centauri_plotter_any.py").write_text(out, encoding="utf-8")
    print("Hotovo: centauri_plotter_any.py", len(out) // 1024, "kB")
