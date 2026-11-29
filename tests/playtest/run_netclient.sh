#!/bin/bash
# run_netclient.sh <server install copy> <client install copy> <port> <outdir>
#
# A dedicated server (scenarios/netclient.cfg, two bots, sg_nox) and an offscreen GUI client that
# connects to it over the loopback network: briefing, autopick, give and fire the P90 and the knife,
# chat, `kill`. This is the remote-client path the listen-server scenarios do not cover. Logs:
# <outdir>/server.log and <outdir>/client.log; check them with `check_dedicated.py netclient`.
#
# A dedicated server ignores +hostport (the cvar is read-only), so the port goes in -port. Two
# private copies are needed (see private_copy.sh): the engines write config.cfg and screenshots.
# The server quits itself SGTC_NET_QUIT seconds into the map (default 150; the Release client needs about
# 85 s after NET_S2). For an AddressSanitizer run export LD_PRELOAD=/usr/lib32/libasan.so.8, LD_LIBRARY_PATH
# and ASAN_OPTIONS for both engines first (README) and SGTC_NET_QUIT=300: the client is much slower then.
SD=$1; CD=$2; PORT=$3; OUT=$4
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT"
sed "s/__QUIT__/${SGTC_NET_QUIT:-150}/" "$HERE/scenarios/netclient.cfg" > "$SD/stargatetc/netclient.cfg"
rm -f "$SD/stargatetc/userconfig.cfg"
( cd "$SD" && timeout -k 5 -s KILL 400 ./xash3d -dedicated -game stargatetc -port "$PORT" +map sg_nox +exec netclient.cfg > "$OUT/server.log" 2>&1
  echo "EXIT=$?" >> "$OUT/server.log" ) &
# the client starts once the server echoes NET_S2 (the echo line, not the cvar listing that names it at start-up),
# at 45 s of game time: the knife's deploy pad is an absolute game time of 40.07 s, so a client that stabs before
# it gets no swing
for _ in $(seq 1 300); do grep -aq '"value":"NET_S2"' "$OUT/server.log" 2>/dev/null && break; sleep 1; done
python3 "$HERE/gui_scenarios.py" netclient "$CD/stargatetc/userconfig.cfg" "$PORT"
rm -f "$CD"/stargatetc/scrshots/*
"$HERE/run_gui.sh" "$CD" 800 600 $((PORT + 1)) 170 "$OUT/client.log"
wait
