# Playtest scripts

Scripted checks that run without a display: host harnesses, the stub-engine logic suites,
headless dedicated-server scenarios and an offscreen GUI client. They were used for the
2026-11-28 integration pass. Paths default to the playtest install
(`/home/deck/Projects/stargatetc-playtest/stargatetc-linux-x86`); set `SGTC_INSTALL` to change it.

## Build

The game libraries must be 32-bit and match the engine (Xash3D FWGS 0.21):

    cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -D64BIT=OFF -B build -S .
    cmake --build build

A second tree with `-DSGTC_EXPORT_ALL_SYMBOLS=ON` is needed only for the stub-engine logic
suites (`botlogic`, `gatedial`, `botedict`, `botclass`, `botevent`, `bottac`), which look up
internal symbols in `hl.so`:

    gcc -m32 -O1 -o stub_engine tests/stub_engine.c -ldl
    ./stub_engine build-exports/dlls/hl.so botlogic      # 116 checks across the six suites

## Host harnesses (no engine)

    tests/playtest/host_harnesses.sh [install dir]

Fire-patch cap, gate timing, bot edict budget, bot persona, bot stamina, bot learning, HPB waypoint reader, director core, font fallback, the scheme fonts
at six VGUI tiers (the same run checks that an accented letter measures as its own cell, not the 1 px cell 0), third-person camera, l10n parser, the command menu data and the console
and HUD font lumps (`tests/qfont_wad_regression.py`).

## Private install copy

Several engines on one install fight over `config.cfg`, screenshots and the game libraries.
Make a hard-linked private copy per run (real copies of everything the engine writes):

    tests/playtest/private_copy.sh /home/deck/Projects/stargatetc-playtest-mine build

## Dedicated-server scenarios

    tests/playtest/run_dedicated.sh <install copy> <port> <scenario> <map> <timeout> <log>
    tests/playtest/check_dedicated.py wepfire|grenades|botkill|observers|clean <log>

| scenario | map | what it covers |
| --- | --- | --- |
| `wepfire_late` | `sg_nox` | `wepfireall`: every weapon class given to a bot and both attacks fired (31 given, 31 primary, 11 secondary). Runs after 45 s because the knife deploy pad is an absolute time of 40.07 s, and is called every 4 s from 45 s to 89 s: the shooter is the first live bot that is not an observer, or any live bot when all of them are (on sg2dm_radio the bots can sit in observer mode for the whole window). The repeat covers a start with no live bot yet: a call with no shooter does nothing, and the second call that finds one runs the retry pass. The probe fills an empty clip and lifts the shield, hurt-flash, gate-travel and observer states for the two attacks, then restores them, so the first bot's class and state cannot hide a weapon. |
| `grenadeall` | `sg_nox` | `grenadethrowall`: the six grenade classes pin on press and throw on release. |
| `botkill` | `sg_nox` | `botkill`: a lethal bullet from one bot to the next at 40 s and 90 s, respawn in between. |
| `mapsweep` | any of the 44 maps | four bots, 30 s, `info` at 12 s and 24 s; a load and clean-shutdown check per map (`check_dedicated.py clean`). |
| `flash` | `sg_nox` | `flashtest`: an `info_flash` spawned 300, 500 and 700 units above a bot must survive its own Spawn (it used to be removed when no floor was within 256 units, so that flashbang never flashed). |
| `mapchange` | `sg2dm_radio` | `srv mp_timelimit 1` at 12 s: intermission at 60 s, then the stock 120 s intermission cap, then the level change at about 180 s (the server kicks and re-adds the bots). Needs a 260 s timeout, so the log ends by the kill. `check_dedicated.py mapchange`. |
| `roundreset` | `sg_nox` | eight `srv mp_resetround 1` pulses 12 s apart: the round restart path under bots; entities stay flat. |
| `long` | `sg_pyramide` | 275 s soak with Zat duels and a C4 drop and detonation. |
| `boxreset` | `sg_nox` | `botkill` at 40 s, `srv mp_resetround 1` at 46 s, quit at 175 s: a weapon box that outlives a round restart. Needs the AddressSanitizer build above to show a failure (`check_dedicated.py boxreset`). |

| `netclient` | `sg_nox` | a real client over the network: `run_netclient.sh <server copy> <client copy> <port> <outdir>` starts the dedicated server with this cfg and an offscreen GUI client that runs `connect`, briefing, `autopick`, `give` and fires the P90 and the knife, chats and `kill`s itself (about 2.5 minutes). The two engines need separate private copies. The client starts once the server echoes NET_S2 at 45 s: the knife's deploy pad is an absolute game time of 40.07 s, so a client that stabs earlier gets no swing (a client that joined at 5 s saw 0 swings and one throw). `check_dedicated.py netclient <server log> <client log>`: the server saw it play on a team with a weapon, logged its chat and kill, the client drew the P90 and knife effects, both exited cleanly. An AddressSanitizer run (both engines, `SGTC_NET_QUIT=300`) passes too. A dedicated server ignores `+hostport` (the cvar is read-only): use `-port`. |

Run `wepfire_late` on `sg2dm_radio` (stock rules, mode 8) and check that log with `check_dedicated.py observers` as well: before the stock-rules respawn fix every bot sat in observer mode after its first death, with no loadout, and the check fails on such a log.

`check_dedicated.py quiet <log>` fails a dedicated log that has unknown-command, late-precache or fell-out-of-level warnings.

A cvar set in a scenario cfg is overwritten by `server.cfg` and `game.cfg`, which run after it (`mp_timelimit` ends as 10); change game cvars from a timed script with `srv <command>`.

`ALERT( at_console )` output does not reach the dedicated log. The harness lines come from
`test_out` in `dlls/sgtc_testcmd.cpp`, which writes to stdout.

## GUI client (offscreen)

    tests/playtest/gui_scenarios.py map|menus|chain|weapons <userconfig.cfg> [args]
    DEV=2 tests/playtest/run_gui.sh <install copy> <w> <h> <port> <timeout> <log>
    tests/playtest/gui_map_sweep.sh <install copy> <port> <outdir> <map> ...

The engine ignores `+exec` and `+map` in GUI mode, so a scenario goes in
`<install>/stargatetc/userconfig.cfg`, which `gui_scenarios.py` writes. Screenshots land in
`<install>/stargatetc/scrshots`.

- `menus`: briefing, team and class, MOTD, help, loadout and pack screens (`vguimenuyoyo <id>`).
  Run it at 640x480, 800x600, 1024x768, 1280x800 and 1920x1080.
- `chain`: opens menus 5, 11 and 10, then `autopick`. Before the menu chain fix this hung the
  client at 100% CPU. A healthy run ends with `EXIT=0` and both `STEP_` markers in the log.
- `weapons`: gives, selects and fires every weapon in a list with `sgtc_fxlog 1`, so the log
  shows one `SGTCFX` line per client effect.
- `flash`: `flashair` lifts the host into open air and spawns an `info_flash` at the eyes; take the two screenshots it
  writes and compare their luma (`ffmpeg -vf signalstats`): about 90 before and above 200 after on the fixed code, 76 after on
  the old one. `check_dedicated.py flashair` checks the log line.
- `stamina`: sets the host's stamina to 20 and samples it while standing still; `check_dedicated.py stamina`
  fails when it does not come back (the half-second think tail never ran before d9c3e12).
- `knife`: `sgtc_bot_team 2` puts both bots on the Goa'uld side so the host is a Torri (the couteau is the Torri melee; a Goa'uld host uses the coujaf), and `jk_botti botdontshoot 1` stops the bots from stunning it (a hit's hurt effect blocks the swing, and two of four presses were lost in one run). `check_dedicated.py knife` wants the host's couteau to count as useable (`useable 1` in the players line after `KNIFE_USEABLE`), then at least three swings (`events/couteau.sc`, logged by `sgtc_fxlog 1`) in each of three phases: four presses, then another weapon and back twice. The deploy after the first one used to leave the knife dead (0 swings), and the useable test read `m_rgAmmo[-1]` (see the AddressSanitizer section). Kicking the bots does not work in this scenario: `sgtc_bot_kick` queues `kick #id` at the end of the command buffer, behind the rest of the script, and the run quits first.
- `respawn`: `kill` on the host on `sg2dm_radio` and the forced respawn five seconds later; `check_dedicated.py respawn` fails when the host stays dead (it did on every stock-rules map until the respawn fix).
- `map`: used by `gui_map_sweep.sh` for the per-map client check.

Tips: `sgtc_timer_dump` prints the HUD clock mode (1 = player HUD, 2 = spectator clock only),
`sys_timescale 12` speeds up the round and pack timers, `classe 2` or `autopick` joins from the
console, and `sgtc_test_enable 1` turns on the developer JSON lines (`SGTC_PACKAUTO`,
`SGTC_BOT_LOADOUT`, `SGTC_SP_ENEMIES`).

Do not use `pkill -f xash3d`: it kills other sessions' engines. Stop a run by its pid or let
the timeout end it.

## AddressSanitizer and symbols

Crashes that depend on timing (a stale pointer left by a death or a round restart) are found with an
AddressSanitizer build of the server library, and the Release libraries are stripped, so build one
for the purpose (the build dir below is a scratch dir, not the shipped build):

    cmake -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo -D64BIT=OFF \
      -DCMAKE_C_FLAGS="-fsanitize=address -fno-omit-frame-pointer" \
      -DCMAKE_CXX_FLAGS="-fsanitize=address -fno-omit-frame-pointer" \
      -DCMAKE_SHARED_LINKER_FLAGS="-fsanitize=address" -B build-asan -S . && ninja -C build-asan server

Install its `dlls/hl.so` into a private copy (`rm -f` first, never write through a hard link) and start the
engine with the runtime preloaded and the library path set, or the launcher cannot find `libxash.so`:

    env LD_PRELOAD=/usr/lib32/libasan.so.8 LD_LIBRARY_PATH=<copy> \
        ASAN_OPTIONS=detect_leaks=0:handle_segv=0:fast_unwind_on_malloc=0:malloc_context_size=40 \
        ./xash3d -dedicated -game stargatetc +hostport 31000 +map sg_nox +exec boxreset.cfg

`fast_unwind_on_malloc=0` gives the full allocation and free stacks. `boxreset` kills a bot (a weapon
box), restarts the round, and runs past the box's 120 s think; the unfixed server reports a
heap-use-after-free in `CWeaponBox::Touch` at about 73 s. `check_dedicated.py boxreset <log>` checks
the log. For a crash backtrace with function names on a normal build, use RelWithDebInfo (or a Release
build with `-DCMAKE_STRIP=/bin/true -DCMAKE_SHARED_LINKER_FLAGS=-Wl,--export-dynamic`): the engine's
crash handler prints `name (file:line)` frames then.

The die-and-respawn stress that found these (host `notarget`, `kill`, `autopick`, 20 cycles, three
sessions side by side) crashed the Release server in about one run in three.

The same flags build the client (`ninja -C build-asan client`, then install `cl_dll/client.so` into the copy) for an
offscreen GUI run: `SDL_VIDEODRIVER=offscreen`, the same `LD_PRELOAD`, `LD_LIBRARY_PATH` and `ASAN_OPTIONS`, and add
`halt_on_error=0` with `-fsanitize-recover=address` to see every report instead of the first. That found a HUD sprite
index of -1 read before the arrays (the battery and flashlight icons that hud.txt does not list).

A 32-bit AddressSanitizer heap sits above 2 GB, so a pointer read as an int is negative there and positive on a Release
build. When a check passes on Release and fails under AddressSanitizer with no report, look for that: the couteau's
useable test indexed `m_rgAmmo[-1]`, which is the `m_pLastItem` pointer, and a negative value made the knife count as empty,
so the server switched the player to the best other weapon whenever the attack button was up. `check_dedicated.py knife`
reads the `useable` flag from the players line now, so a Release run catches it as well (it failed with the fix removed).

UndefinedBehaviorSanitizer finds what AddressSanitizer cannot: an index outside an array that sits inside an object
(`m_rgAmmo[-1]` is the `m_pLastItem` pointer in front of it, still inside the player), and a NaN converted to an int:

    UB="-fsanitize=bounds,null,return,unreachable,object-size,float-cast-overflow,bool,enum,nonnull-attribute,returns-nonnull-attribute,builtin -fno-sanitize=vptr -fno-omit-frame-pointer"
    cmake -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo -D64BIT=OFF -DCMAKE_C_FLAGS="$UB" -DCMAKE_CXX_FLAGS="$UB" \
      -DCMAKE_SHARED_LINKER_FLAGS="-fsanitize=undefined" -B build-ubsan -S . && ninja -C build-ubsan server client

No preload is needed (`libubsan.so.1` is a normal dependency of the two libraries). Run the usual scenarios with
`UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=0:symbolize=1` and count the `runtime error:` lines per `file:line`.
Leave `pointer-overflow` out: `STRING()` adds a 32-bit string offset to the engine's string base and wraps on purpose, which
floods every log. One run over the dedicated scenarios, the GUI scenarios, 16 maps and three single-player maps found
`PackDeadPlayerItems`, `ItemPostFrame` and `IsUseable` reading (and, in the first, writing) `m_rgAmmo[-1]`, and the slider's
0 / 0. The report left afterwards is a NaN to int in freevgui's `ScrollBar` (the MOTD window): a submodule, and harmless, since
the knob position is recomputed once the range is set. A second pass over the same sessions with `-fsanitize=integer-divide-by-zero,shift,signed-integer-overflow,alignment,vla-bound,bool,enum` (a separate build tree, same recipe) reported no divide by zero, shift or alignment problem, and one signed overflow: stock
`UTIL_SharedRandomFloat` adds the raw bit patterns of its two floats into an int seed, which wraps on purpose (the i386 code reads the
argument slots directly, so the aliasing cast does what it should). Left as it is.

## Sound tour

`scenarios/sound_tour.cfg` is for a person with speakers: it goes through the weapon sounds added in
the weapon effects pass, one STEP line per sound in the console (MP5, M16, P90, PSG1 and zatarc
clicks, the gas pin pull, the throw whoosh, the Goa'uld grenade charge, the USAS reload, the shield
cue, the Reetou shot, the coujaf swing). Copy it to `stargatetc/sound_tour.cfg` and run
`exec sound_tour` from the console in a single-player game; it takes about two minutes. On the
null-sink recording (`docs/weapon-effects-review.md`, "Sound, measured") every step's wav is in
the output, so a person only has to judge whether each one sounds right.

## Known gaps (not code defects)

- Missing art, so the engine logs `Could not load model` for `models/w_shield.mdl`, `v_shield.mdl`,
  `p_shield.mdl`, `bigshield.mdl`, `shgen.mdl`, `trapbox.mdl`, `stargatemp.mdl` and
  `sprites/zatwave.spr`; `weapons/nightstrike.wav`, `flashbang.wav` and `timer.wav` are absent too
  (the flashbang has a stand-in bang). docs/weapon-effects-review.md records the decision to wait for
  the asset set.
- The 640, 800 and 1152 VGUI sheets in the clean-room `valve/` set are uppercase-only and have the
  missing-glyph box in every accented cell, so `CSgtcFont` draws the plain letter there ("CREDITS", the
  accent is lost; `accent-glyph` in the scheme font host harness). The mod's own 1024, 1280 and 1600
  sheets are full CP1252 and draw accents. (A 640x480 screenshot taken at `-dev 2` looks as if the team
  menu title overlaps the team buttons: that is the engine's notify text drawn over the menu; add
  `con_notifytime 0` to the userconfig for a clean shot, where the layout is fine.)
- Offscreen runs print `SDL: [Error] No relative mode implementation available` once; that is the
  offscreen video driver, not the mod.
