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

#KONTROLA#

PAGE = r"""#STRANKA#"""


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
