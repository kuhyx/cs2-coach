# shellcheck shell=bash
# run.sh's step stamps (sourced by it; STAMPS is set there): a step works only when a file it
# depends on changed since it last ran, or its own code did.

# code_of FUNCTION: a hash of a step's own code, kept as NAME.fn: an edit redoes that step only.
code_of() { declare -f "$1" | sha1sum | cut -d' ' -f1; }

# fresh NAME PATH...: step NAME ran since every file under PATH changed, with its code as now.
# Not what a build writes itself: each phone build rewrites GeneratedPluginRegistrant.java, so
# every run.sh built the phone app again (2026-12-28).
fresh() {
    local stamp="$STAMPS/$1" code
    shift
    [[ -f "$stamp" ]] || return 1
    code="$(code_of "${FUNCNAME[1]}")"
    if [[ ! -f "$stamp.fn" ]]; then
        printf '%s\n' "$code" >"$stamp.fn"
    elif [[ "$(<"$stamp.fn")" != "$code" ]]; then
        return 1
    fi
    [[ -z "$(find "$@" \( -name node_modules -o -name .venv -o -name __pycache__ \
        -o -name ephemeral -o -name coverage -o -name obj -o -name bin \
        -o -name 'GeneratedPluginRegistrant.*' \) -prune \
        -o -newer "$stamp" -print -quit 2>/dev/null)" ]]
}
# begin NAME ... done NAME: the stamp gets the step's start time, so a change made while it ran
# still counts as newer next time.
begin() { mkdir -p "$STAMPS" && touch "$STAMPS/$1.new" && code_of "${FUNCNAME[1]}" >"$STAMPS/$1.fn.new"; }
done_() { mv -f "$STAMPS/$1.new" "$STAMPS/$1" && mv -f "$STAMPS/$1.fn.new" "$STAMPS/$1.fn"; }
# later [sudo]: a step has work to do. In his quick run (scripts/background.sh) the background unit
# does it and the step returns; a step for sudo stays in the terminal if that asks for a password.
LATER=0
later() {
    ((${QUICK:-0})) || return 1
    if [[ "${1:-}" == sudo ]] && ! sudo -n true 2>/dev/null; then return 1; fi
    # shellcheck disable=SC2034  # read by scripts/background.sh
    LATER=1
    echo "changed: installing in the background"
}
