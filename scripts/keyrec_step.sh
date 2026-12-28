# shellcheck shell=bash
# run.sh's key recorder step (sourced by it, after stamps.sh): new recorder code runs at once. Before the
# coach's own restart: a new coach with an old recorder, one without coach.heartbeat, would call it down.
restart_keyrec() {
    fresh keyrec "$REPO"/coach/{inputrec,heartbeat,cs2procs,paths}.py "$REPO/systemd/cs2-coach-inputrec.service" && return
    later && return
    begin keyrec
    systemctl --user restart cs2-coach-inputrec.service
    done_ keyrec
    echo "restarted the key recorder"
}
