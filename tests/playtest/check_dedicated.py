#!/usr/bin/env python3
"""Check the logs of the headless dedicated-server scenarios.

Usage:
    check_dedicated.py clean    <log> [<log> ...]   exit 0, clean shutdown, no crash markers
    check_dedicated.py wepfire  <log>               wepfireall sweep (scenarios/wepfire_late.cfg)
    check_dedicated.py grenades <log>               grenadethrowall (scenarios/grenadeall.cfg)
    check_dedicated.py botkill  <log>               botkill (scenarios/botkill.cfg)
    check_dedicated.py stamina  <log>               GUI log of gui_scenarios.py stamina: regen must run
    check_dedicated.py flash    <log>               flashtest (scenarios/flash.cfg): no info_flash removed at spawn
    check_dedicated.py flashair <log>               GUI log of gui_scenarios.py flash: the flash survives its spawn
    check_dedicated.py respawn  <log>               GUI log of gui_scenarios.py respawn: a dead host comes back as a player
    check_dedicated.py knife    <log>               GUI log of gui_scenarios.py knife: the couteau swings again after a re-deploy
    check_dedicated.py boxreset <log>               scenarios/boxreset.cfg on an AddressSanitizer build: no error across a box and a restart
    check_dedicated.py netclient <server log> <client log>   run_netclient.sh: a client on the network joins, fires, chats and dies
    check_dedicated.py observers <log>              wepfire_late log on a stock-rules map (sg2dm_radio): every bot is seen playing
    check_dedicated.py mapchange <log>              scenarios/mapchange.cfg: time limit, intermission, level change, no crash
    check_dedicated.py quiet    <log> [<log> ...]   dedicated logs: no unknown-command, late-precache or missing-cvar warnings
    check_dedicated.py sp       <log> [<expected replaced>]   run_sp.sh log: activates, no missing jaffa.mdl

Each check prints one PASS/FAIL line per rule and exits 1 when any rule fails. Colour codes in
the engine log are stripped first.
"""
import json
import re
import sys

CRASH = re.compile(r"Crash|signal [0-9]|Sys_Error|Host_Error|Segmentation|Assertion")


def read(path):
    return re.sub(r"\x1b\[[0-9;]*m", "", open(path, errors="replace").read())


def events(text, tag="SGTCEVENT"):
    # A GUI log can carry two copies of a line back to back ("...}SGTCTEST {..."), and a flat
    # greedy match would then read both as one object. raw_decode takes the first JSON value only.
    decoder = json.JSONDecoder()
    for m in re.finditer(re.escape(tag) + r" (?=\{)", text):
        try:
            obj, _ = decoder.raw_decode(text, m.end())
        except ValueError:
            continue
        yield obj


class Report:
    def __init__(self):
        self.failed = 0

    def rule(self, ok, text):
        print(("PASS " if ok else "FAIL ") + text)
        if not ok:
            self.failed += 1


def check_clean(rep, path, text):
    exits = re.findall(r"EXIT=(\d+)", text)
    rep.rule(bool(exits) and exits[-1] == "0", "%s: exit code %s" % (path, exits[-1] if exits else "missing"))
    rep.rule("Server shutdown" in text, "%s: clean shutdown" % path)
    rep.rule(not CRASH.search(text), "%s: no crash markers" % path)


def check_wepfire(rep, path, text):
    # The retry pass runs a class again when its first press did nothing (weapon_gacgoa on a stock-rules map once),
    # so a class can have two rows: count each class once, by its best row.
    best = {}
    for e in events(text):
        if e.get("event") == "wepfire_result":
            row = best.setdefault(e["class"], {"given": 0, "primary": 0, "secondary": 0})
            for key in row:
                row[key] = max(row[key], 1 if e.get(key) else 0)
    rows = list(best.values())
    given = sum(r["given"] for r in rows)
    primary = sum(r["primary"] for r in rows)
    secondary = sum(r["secondary"] for r in rows)
    rep.rule(len(rows) == 38, "wepfire: 38 weapon classes tried (%d)" % len(rows))
    rep.rule(given >= 31, "wepfire: at least 31 classes given (%d)" % given)
    rep.rule(primary >= 31, "wepfire: at least 31 primary attacks fired (%d)" % primary)
    rep.rule(secondary >= 11, "wepfire: at least 11 secondary attacks fired (%d)" % secondary)
    summary = [e for e in events(text, "SGTCTEST") if e.get("cmd") == "wepfireall" and "self_killed" in e]
    rep.rule(bool(summary) and summary[-1]["self_killed"] == 0, "wepfire: no self-kills")


def check_grenades(rep, path, text):
    thrown = {e["class"] for e in events(text) if e.get("event") == "grenade_result" and e.get("thrown") == 1}
    want = {"weapon_smokegrenade", "weapon_flashbang", "weapon_mustardgrenade",
            "weapon_narcogrenade", "weapon_nervegrenade", "weapon_gacgoa"}
    rep.rule(want <= thrown, "grenades: all six classes thrown (missing: %s)" % sorted(want - thrown))


def check_botkill(rep, path, text):
    kills = [e for e in events(text) if e.get("event") == "bot_kill"]
    rep.rule(len(kills) >= 2, "botkill: at least two kills (%d)" % len(kills))
    rep.rule(all(k.get("alive_after") == 0 for k in kills), "botkill: every victim died")


def check_stamina(rep, path, text):
    # The player lines carry "ammo":[1:2,...], which is not valid JSON, so read the fields by pattern.
    seen = [int(m.group(2)) for m in re.finditer(
        r'"cmd":"player","time":[0-9.]+,"index":(\d+),.*?"stamina":(-?\d+)', text) if m.group(1) == "1"]
    rep.rule(len(seen) >= 3, "stamina: three samples of the host (%d)" % len(seen))
    if len(seen) >= 3:
        rep.rule(seen[0] <= 30, "stamina: starts low (%d)" % seen[0])
        rep.rule(seen[-1] >= 90, "stamina: regenerates while standing still (%s)" % seen)


def check_sp(rep, path, text, expected=None):
    rep.rule('SGTC_SP_ENEMIES {"cmd":"activate"' in text, "sp: single-player enemy replacement activated")
    rep.rule("jaffa.mdl" not in text, "sp: no missing jaffa.mdl")
    if expected is not None:
        replaced = text.count('SGTC_SP_ENEMIES {"cmd":"replace"')
        rep.rule(replaced == expected, "sp: %d Jaffa replacements (want %d)" % (replaced, expected))


def check_flash(rep, path, text):
    rows = [e for e in events(text, "SGTCTEST") if e.get("cmd") == "flashtest" and "removed" in e]
    rep.rule(bool(rows), "flash: flashtest ran")
    if rows:
        rep.rule(rows[-1]["removed"] == 0, "flash: no info_flash removed at spawn (removed %d of 3)" % rows[-1]["removed"])


def check_flashair(rep, path, text):
    rows = [e for e in events(text, "SGTCTEST") if e.get("cmd") == "flashair"]
    rep.rule(bool(rows) and "error" not in rows[-1], "flashair: the host was lifted into open air and a flash spawned")
    if rows and "error" not in rows[-1]:
        rep.rule(rows[-1].get("killme") == 0, "flashair: the flash survived its spawn (killme %s)" % rows[-1].get("killme"))


def player_rows(text):
    """The `player` lines of the players test command, as dicts (the ammo list is not valid JSON)."""
    rows = []
    for m in re.finditer(r'"cmd":"player","time":([0-9.]+),"index":(\d+),"name":"([^"]*)".*?"fake":(\d)'
                         r'(?:,"observer":(\d))?(?:,"iuser1":(-?\d+),"deadflag":(-?\d+))?', text):
        rows.append({"time": float(m.group(1)), "index": int(m.group(2)), "name": m.group(3), "fake": int(m.group(4)),
                     "observer": int(m.group(5) or 0), "iuser1": int(m.group(6) or 0), "deadflag": int(m.group(7) or 0)})
    return rows


def check_respawn(rep, path, text):
    marks = {name: text.find("STEP_" + name) for name in ("alive", "dead", "respawned")}
    rep.rule(all(v >= 0 for v in marks.values()), "respawn: the three STEP markers are in the log")
    if not all(v >= 0 for v in marks.values()):
        return

    def host_after(name):
        rows = [r for r in player_rows(text[marks[name]:]) if r["index"] == 1 and not r["fake"]]
        return rows[0] if rows else None

    alive, dead, back = host_after("alive"), host_after("dead"), host_after("respawned")
    rep.rule(bool(alive) and alive["deadflag"] == 0 and alive["iuser1"] == 0, "respawn: the host starts as a player")
    rep.rule(bool(dead) and dead["deadflag"] != 0, "respawn: kill killed the host (deadflag %s)" % (dead or {}).get("deadflag"))
    rep.rule(bool(back) and back["deadflag"] == 0 and back["iuser1"] == 0,
             "respawn: the host is alive and not an observer after the forced respawn (deadflag %s, iuser1 %s)" %
             ((back or {}).get("deadflag"), (back or {}).get("iuser1")))


def check_knife(rep, path, text):
    found = {}
    for name, pattern in (("useable", r"KNIFE_USEABLE"), ("first", r"KNIFE_PHASE1"), ("switch", r"KNIFE_SWITCH(?!2)"),
                          ("switch2", r"KNIFE_SWITCH2"), ("end", r"KNIFE_END")):
        m = re.search(pattern, text)
        found[name] = m.start() if m else -1
    rep.rule(all(v >= 0 for v in found.values()), "knife: the four KNIFE markers are in the log")
    if not all(v >= 0 for v in found.values()):
        return
    # The couteau is the Torri melee: a host that autopick put on the Goa'uld side uses the coujaf and the
    # test says nothing about the knife (pev->team 2 is Torri).
    mark = text.find("KNIFE_TEAM")
    team = re.search(r'"team":(\d)', text[mark:mark + 3000]) if mark >= 0 else None
    rep.rule(bool(team) and team.group(1) == "2", "knife: the host is on the Torri team (team %s)" % (team.group(1) if team else None))
    # The host holds the knife as its only weapon, so its last-item pointer is empty. The knife has no ammo type
    # and the useable test used to index m_rgAmmo[-1], which is that pointer read as an int: an empty last item
    # (or a high heap address, as under AddressSanitizer) made the knife count as empty and ItemPostFrame then
    # switched to the best other weapon whenever the attack button was up.
    row = re.search(r'"index":1,.*?"active":"([^"]*)".*?"useable":(-?\d)', text[found["useable"]:found["useable"] + 3000])
    rep.rule(bool(row) and row.group(1) == "weapon_couteau", "knife: the host holds the couteau (%s)" % (row.group(1) if row else None))
    rep.rule(bool(row) and row.group(2) == "1", "knife: an idle couteau counts as useable (useable %s)" % (row.group(2) if row else None))
    spans = (("first deploy", found["first"], found["switch"]),
             ("after another weapon and back", found["switch"], found["switch2"]),
             ("after a second switch", found["switch2"], found["end"]))
    for what, a, b in spans:
        swings = text[a:b].count("SGTCFX events/couteau.sc")
        rep.rule(swings >= 3, "knife: %s, at least 3 of 4 presses swing (%d)" % (what, swings))


def check_netclient(rep, server_path, server_text, client_path, client_text):
    # Server log: the remote client (a `player` line that is not a bot) is a Torri or Goa'uld player, alive and not
    # an observer, with a weapon in hand at the last dump; it chatted and killed itself.
    rows = re.findall(r'"cmd":"player","time":([0-9.]+),"index":(\d+),"name":"([^"]*)".*?"team":(\d).*?"active":"([^"]*)".*?'
                      r'"fake":(\d),"observer":(\d),"iuser1":-?\d+,"deadflag":(-?\d+)', server_text)
    humans = [r for r in rows if r[5] == "0" and r[2]]
    rep.rule(bool(humans), "netclient: the server saw a remote client in its player dumps (%d rows)" % len(humans))
    # dumps come every 10 s while the server runs; the client is connected for part of them, and dead for a few
    # seconds after its `kill`, so ask for one dump in which it was playing
    playing = [r for r in humans if r[3] in ("1", "2") and r[6] == "0" and r[7] == "0" and r[4]]
    rep.rule(bool(playing), "netclient: the client was alive on a team, not an observer, holding a weapon in some dump (%d of %d)" % (len(playing), len(humans)))
    rep.rule("say \"hello from the network client\"" in server_text, "netclient: the server logged the client's chat line")
    rep.rule("committed suicide" in server_text, "netclient: the server logged the client's kill")
    rep.rule("AddressSanitizer" not in server_text and "AddressSanitizer" not in client_text, "netclient: no AddressSanitizer report on either side")
    # Client log: it connected, and its effects log shows the P90 and the knife swinging (three presses each).
    rep.rule("client connected at" in client_text, "netclient: the client connected to the server")
    for name, want in (("p90", 3), ("couteau", 2)):
        got = client_text.count("SGTCFX events/%s.sc" % name)
        rep.rule(got >= want, "netclient: the client drew %s effects for its presses (%d, want %d)" % (name, got, want))
    # A client that only connected prints no "Server shutdown" (that line is the server's), so its clean exit is
    # the engine's own CL_Shutdown after EXIT=0.
    exits = re.findall(r"EXIT=(\d+)", client_text)
    rep.rule(bool(exits) and exits[-1] == "0", "netclient: client exit code %s" % (exits[-1] if exits else "missing"))
    rep.rule("CL_Shutdown()" in client_text, "netclient: the client shut down cleanly")
    rep.rule(not CRASH.search(client_text), "netclient: no crash markers in the client log")


def check_boxreset(rep, path, text):
    rep.rule("AddressSanitizer" not in text, "boxreset: no AddressSanitizer report (a weapon box left holding freed items)")
    rep.rule('"event":"bot_kill"' in text, "boxreset: botkill made a victim (and so a weapon box)")
    times = [float(t) for t in re.findall(r'"cmd":"info","map":"[^"]*","time":([0-9.]+)', text)]
    rep.rule(bool(times) and max(times) >= 170.0, "boxreset: the run reached 170 s, past the box's 120 s think (%s)" % (max(times) if times else None))


def check_observers(rep, path, text):
    bots = {}
    for r in player_rows(text):
        if r["fake"] and r["time"] >= 40.0:
            bots.setdefault(r["name"], []).append(r["observer"])
    rep.rule(len(bots) >= 2, "observers: late samples of at least two bots (%d)" % len(bots))
    for name, seen in sorted(bots.items()):
        # A bot waiting out its death shows observer 1 for a couple of seconds; the bug showed it in every sample.
        rep.rule(0 in seen, "observers: %s is seen playing in at least one late sample (%s)" % (name, seen))


def check_mapchange(rep, path, text):
    maps = re.findall(r'Loading map "([^"]+)"', text)
    rep.rule(len(maps) >= 2, "mapchange: the server loaded a second map after the time limit (%s)" % maps)
    rep.rule(len(maps) < 2 or maps[0] != maps[1], "mapchange: the second map differs from the first")
    rep.rule(not CRASH.search(text), "mapchange: no crash markers across the change")
    rep.rule(text.count("Kick:") >= 1 and text.count('"event":"spawn"') >= 1, "mapchange: bots were reset and played on")


def check_quiet(rep, path, text):
    for needle, what in (("Unknown command", "unknown-command warnings"), ("late precache", "late precache warnings"),
                         ("fell out of level", "items that fell out of the level"),
                         ("Cvar_Set: variable", "sets of cvars the engine does not have")):
        rep.rule(needle not in text, "%s: no %s" % (path, what))


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    mode, paths = sys.argv[1], sys.argv[2:]
    rep = Report()
    if mode == "quiet":
        for path in paths:
            check_quiet(rep, path, read(path))
        return 1 if rep.failed else 0
    if mode == "sp":
        check_clean(rep, paths[0], read(paths[0]))
        check_sp(rep, paths[0], read(paths[0]), int(paths[1]) if len(paths) > 1 else None)
        return 1 if rep.failed else 0
    if mode == "netclient":
        check_clean(rep, paths[0], read(paths[0]))
        check_netclient(rep, paths[0], read(paths[0]), paths[1], read(paths[1]))
        return 1 if rep.failed else 0
    for path in paths:
        text = read(path)
        if mode == "clean":
            check_clean(rep, path, text)
            continue
        if mode != "mapchange":
            check_clean(rep, path, text)
        {"wepfire": check_wepfire, "grenades": check_grenades, "botkill": check_botkill,
         "stamina": check_stamina, "flash": check_flash,
         "flashair": check_flashair, "mapchange": check_mapchange, "respawn": check_respawn,
         "observers": check_observers, "knife": check_knife,
         "boxreset": check_boxreset}[mode](rep, path, text)
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())
