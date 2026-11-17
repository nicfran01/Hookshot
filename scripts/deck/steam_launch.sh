#!/usr/bin/env bash
# (raiders, T15) Runs ON the Deck, not on the Mac: the target of a Steam "non-Steam game" shortcut for a named test run
# started from Gaming Mode (or Desktop Mode), where scripts/deck/run.sh cannot start the game for you.
#
#     <shortcut target>  /home/deck/raiders/src/scripts/deck/steam_launch.sh
#     <launch options>   <name> [--raw-deck-pad] [--env <file>] [--user-from <dir>] [NAME=VALUE ...]
#
# (T21) --env <file>: NAME=VALUE lines of a file on the Deck added to the switches, before the words (a line too long to type
# in Steam's launch options, such as a route's HOS_INPUT_SCRIPT; # lines and blank lines are skipped). --user-from <dir>: the
# game's --user folder is a fresh copy of <dir> in the run's folder, as run.sh's, so the run never writes the real save.
# A relative RX_VK_FRAME_LOG, from either, is a file in the run's folder.
#
# --raw-deck-pad: take the Deck's own controller (28de:1205) off SDL_GAMECONTROLLER_IGNORE_DEVICES, the list Steam sets
# for a game it starts. Steam lists it whether Steam Input is on or off for the shortcut (T15, runs gyro_b and gyro_c),
# so SDL only sees Steam's virtual pad, which has no gyroscope. With it off the list, SDL also opens the controller
# itself and its gyroscope, as in Desktop Mode; the virtual pad stays too (inferred: both then press the game's buttons).
#
# Like run.sh, it writes $DECK_ROOT/work/runs/<name>/: env.txt (the switches, read through HOS_ENV_FILE: motion logging
# and the handheld profile, then the NAME=VALUE words), hookshot_log.txt (what the game printed) and steam_env.txt (the
# variables Steam sets that decide which controllers SDL sees: whether Steam Input hides the Deck's own controller behind
# its virtual one). Windowed, with sound; no time limit (quit the game from Steam). scripts/deck/fetch.sh <name> on the
# Mac brings the folder back (game output: never committed).
set -euo pipefail
R=${DECK_ROOT:-$HOME/raiders}
name=${1:-}
[[ $name =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || { echo "steam_launch: a run name is letters, digits, . _ -" >&2; exit 2; }
shift
raw=0 envfile='' userfrom=''
while [ $# -gt 0 ]; do
    case $1 in
        --raw-deck-pad) raw=1 ;;
        --env) [ $# -ge 2 ] || { echo "steam_launch: --env takes a file" >&2; exit 2; }; envfile=$2; shift ;;   # (T21)
        --user-from) [ $# -ge 2 ] || { echo "steam_launch: --user-from takes a folder" >&2; exit 2; }; userfrom=$2; shift ;;
        *) break ;;
    esac
    shift
done
for kv in "$@"; do
    [[ $kv =~ ^[A-Za-z_][A-Za-z0-9_]*=.*$ ]] || { echo "steam_launch: not NAME=VALUE: $kv" >&2; exit 2; }
done
extra=()
if [ -n "$envfile" ]; then   # (T21)
    [ -f "$envfile" ] || { echo "steam_launch: --env: no file $envfile" >&2; exit 1; }
    while IFS= read -r line || [ -n "$line" ]; do
        case $line in ''|'#'*) continue ;; esac
        [[ $line =~ ^[A-Za-z_][A-Za-z0-9_]*=.*$ ]] || { echo "steam_launch: --env: not NAME=VALUE: $line" >&2; exit 2; }
        extra+=("$line")
    done < "$envfile"
fi
exe=$R/work/sa/build/hookshot
[ -x "$exe" ] || { echo "steam_launch: no standalone build at $exe (scripts/deck/build.sh)" >&2; exit 1; }
run=$R/work/runs/$name
case "$userfrom/" in "$run/"*) echo "steam_launch: --user-from cannot be inside the run's own folder (it is emptied first)" >&2; exit 1 ;; esac
rm -rf "$run" && mkdir -p "$run" "$HOME/.local/share/raiders-recomp"
user=$HOME/.local/share/raiders-recomp
if [ -n "$userfrom" ]; then   # (T21: the run's own copy of a user folder)
    [ -d "$userfrom" ] || { echo "steam_launch: --user-from: no folder $userfrom" >&2; exit 1; }
    user=$run/user && mkdir -p "$user" && cp -a "$userfrom/." "$user/"
fi
{
    echo "# scripts/deck/steam_launch.sh $name, $(date -Is)"
    echo "HOOKSHOT_NO_UPDATE_CHECK=1"
    echo "HOS_HANDHELD=1"
    echo "HOS_MOTION_DEBUG=1"
    for kv in ${extra[@]+"${extra[@]}"} "$@"; do
        case $kv in RX_VK_FRAME_LOG=?*) v=${kv#*=}; [[ $v == /* ]] || kv=RX_VK_FRAME_LOG=$run/$v ;; esac   # (T21)
        echo "$kv"
    done
} > "$run/env.txt"
# (the controller-related part of Steam's environment: names only where a value could be personal; none of these are)
# (T21) and its shader caches: the Vulkan layers it turns on (lower-case names, e.g. its Fossilize layer), Mesa's cache settings
# and Fossilize's, which say where the driver's cache of a shortcut's game goes
env | grep -E '^(SteamAppId|SteamGameId|SteamDeck|SteamOS|SDL_GAMECONTROLLER[A-Z_]*|SDL_JOYSTICK[A-Z_]*|SteamVirtualGamepadInfo|ENABLE_VK_LAYER_VALVE[A-Za-z0-9_]*|MESA_[A-Z_]*|RADV_[A-Z_]*|FOSSILIZE[A-Za-z0-9_]*|STEAM_FOSSILIZE[A-Za-z0-9_]*|XDG_CURRENT_DESKTOP|XDG_SESSION_DESKTOP)=' \
    | sort > "$run/steam_env.txt" || true
if [ "$raw" = 1 ] && [ -n "${SDL_GAMECONTROLLER_IGNORE_DEVICES:-}" ]; then
    kept=$(printf '%s' "$SDL_GAMECONTROLLER_IGNORE_DEVICES" | tr ',' '\n' | grep -vix '0x28de/0x1205' | paste -sd, - || true)
    export SDL_GAMECONTROLLER_IGNORE_DEVICES=$kept
    echo "# --raw-deck-pad: 28de:1205 taken off SDL_GAMECONTROLLER_IGNORE_DEVICES" >> "$run/env.txt"
fi
cd "$(dirname "$exe")"
HOS_ENV_FILE=$run/env.txt exec "$exe" "$R/work/sa/image/image.bin" --romfs "$R/dump/romfs" \
    --user "$user" > "$run/hookshot_log.txt" 2>&1 < /dev/null
