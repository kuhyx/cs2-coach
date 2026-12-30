"""The strip over CS2 with his DM first shots (kuhy, 2026-12-21: "I do not see on screen moving first
shots N % line", "it should appear within 100 ms of me shooting"): one line at the lower middle of DP-1,
his main screen: one short sentence, the last first shot's speed and word and how many of his last 5
first shots were moving, "107 moving, 3/5" or "0 let go, 3/5" in red (moving, or a let-go stop the score
will not count), "0 counter, 1/5" in green (only the habit he trains) or "0 still, 1/5" in white, at 72 pt (idea 1797840757-2); the key, the stop and its ms
go to his console (this strip's stdout, data/dmstrip.log) and the rows. Shots come
from his keys and clicks as they happen (coach.inputlive, coach.dmlast.Live); `coach.practice --live`,
every 2 s on a thread, says only whether a DM session is on its map and gives the first line. Ends when
no DM session runs; why it ends goes to the console, and a strip gone during a DM is started again
(coach.dmwatch). The wrong gun outranks the shot line (idea 1797867452-0: 36 AK kills scored 0 while the
warning reached only the lock's strip): an off-list primary in his hands over 3 s (coach.dmoffgun, the
session's gun lock, also on its next maps) reads "BUY M4A1-S" in red until the gun in his hands changes;
the whole warning goes to his console.
From a death that makes 5 or more without a kill until his next first shot it reads "SLUMP 5"
(coach.dmslump, review 1798639088), under the wrong gun; the advice goes to his console.
When a spray's mouse1 comes up it reads "SPRAY 14" (its bullets) in red until his next first shot
(coach.dmspray, review 1798640852), under both.
A click on an empty magazine reads "EMPTY 0" until his next first shot (coach.dmempty), over SPRAY.
While Tab is down the strip is hidden, and a click on the scoreboard's cursor is no shot (coach.dmboard).
While CS2 is not the front window the strip is hidden and its clicks are no shots (coach.dmaway keeps the
stretch: no DM time, review 1798637763).
From a death until his next first shot it names his main fault, "Tap A↔D 9/20", in place of the shot line (coach.dmdeathcue).
A shot just before his death post that did not fire leaves the last 5 as the post arrives (coach.dmlate).
A moving first shot rings a short bell at the click (coach.dmrun, review 1798462069).
Run: python3 tools/dmstrip.py
"""
from __future__ import annotations

import fcntl
import json
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from coach import dmaway, dmdeathcue, dmempty, dmlast, dmlate, dmoffgun, dmqueue, dmrun, dmslump, dmspray, dmwatch  # noqa: E402
POLL_MS = 2000
FRONT_S = 0.5  # between looks at the window in front
POST_S = 0.05  # between looks for a new GSI post (they come 0.1 s apart at the closest)
FONT_PT = 72  # past BigHud's 64 (kuhy, 2026-12-20: "the font size should be MUCH BIGGER"); 22 pt was hard to read between fights
COLOURS = {"moving": "#ff4040", "let go": "#ff4040", "counter": "#40e060", "still": "#ffffff", "stopped": "#ffffff"}  # by say()'s word; anything else (waiting) amber
Y_FRAC = 0.74  # of DP-1's height: above CS2's "Invulnerability cancelled" memo (lower middle), kuhy 2026-12-21 (0.70, then "a little bit lower")


def sentence(live: dict | None) -> str | None:
    """The strip's one sentence for a running DM session ("counter, 2/5": the coach's rows have no speed),
    None when there is none (coach.dmlast)."""
    if not live or live.get("drill") != "dm":
        return None
    r = (live.get("evidence") or {}).get("rules") or {}
    return dmlast.say(r.get("last_shots"), r.get("rule")) or "Waiting for your first shots"


def alarm(live: dict | None, now: float) -> tuple[str | None, str | None]:
    """("BUY M4A1-S", the wrong gun in his hands) while coach.dmoffgun.warn() has one on the map, else (None, None)."""
    if not gate(live) or live.get("stage") == "score":
        return None, None
    r = live["evidence"].get("rules") or {}
    return (f"BUY {b.upper()}", r["in_hand"]["gun"]) if (b := dmoffgun.buy(r, now)) else (None, None)


def line(st: dict) -> str | None:
    """The one sentence now: the wrong gun while it is still in his hands (his last GSI post, read
    every 0.25 s, may change it before the next poll), else SLUMP (coach.dmslump), else EMPTY
    (coach.dmempty), else SPRAY (coach.dmspray), else after a death his main fault (coach.dmdeathcue, by dmslump),
    else the last shot, else the coach's line."""
    if st.get("warn") and st.get("gun") in (None, st.get("warn_gun")):
        return st["warn"]
    return dmslump.strip(st) or dmempty.strip(st) or dmspray.strip(st) or st.get("text") or st.get("seed")


def colour(text: str) -> str:
    """The text's colour: red when the last shot was moving or let go or the gun is wrong, green when he counter-strafed,
    white for any other stop; a spray is red."""
    if text.startswith(("BUY ", "SPRAY ")):
        return COLOURS["moving"]
    return COLOURS.get(text.split(",")[0].lstrip("0123456789 "), "#e0a030")  # the word, without the speed


def poll() -> dict | None:
    try:
        done = subprocess.run([str(ROOT / ".venv/bin/python"), "-m", "coach.practice", "--live"], cwd=ROOT,
                              capture_output=True, text=True, timeout=20, check=False)
        d = json.loads(done.stdout)
        return d if isinstance(d, dict) else None
    except (OSError, subprocess.TimeoutExpired) as e:
        dmwatch.say(f"Strip: the coach did not answer ({type(e).__name__})")
    except ValueError:
        dmwatch.say(f"Strip: the coach did not answer ({' '.join((done.stderr or '').strip().splitlines()[-1:])})")
    return None


def gate(live: dict | None) -> bool:
    """A DM session is on its map now: his clicks are shots (not the menu's)."""
    return bool(live and live.get("drill") == "dm" and (live.get("evidence") or {}).get("on_map"))


def follow(st: dict, stop: threading.Event) -> None:
    """The coach's word every 2 s (a thread: it never holds up the strip): is a DM session on, and the
    sentence for the shots it already has. Five misses in a row end the strip."""
    while not stop.is_set():
        live = poll()
        st["seed"] = sentence(live)
        dmdeathcue.note(st, live)
        dm = sentence(live) and live.get("stage") != "score"
        st["started"] = live.get("started") if dm else None
        st["on"] = gate(live)  # after "started": the first click of a new session finds it (dmwatch.fresh)
        warn, st["warn_gun"] = alarm(live, time.time())
        if warn and warn != st.get("warn"):  # his console: the whole warning, once as it comes on
            print(time.strftime("%H:%M:%S"), dmoffgun.warn(live["evidence"]["rules"], time.time()), flush=True)
        st["warn"] = warn
        st["rule"] = (((live or {}).get("evidence") or {}).get("rules") or {}).get("rule") or st.get("rule")
        st["misses"] = 0 if st["seed"] else st["misses"] + 1
        stop.wait(POLL_MS / 1000)


def look(st: dict) -> None:
    """One look at the window in front: the strip hides, a running session keeps the stretch."""
    st["away"] = not (there := dmaway.front())
    if started := st.get("started"):
        dmaway.note(started, there, time.time())


def looks(st: dict, stop: threading.Event) -> None:
    """look() every FRONT_S (a thread: xdotool never holds up the strip)."""
    while not stop.is_set():
        look(st)
        stop.wait(FRONT_S)


def heard(st: dict, live: dmlast.Live, watch: dmlate.Watch, ev: tuple[int, str, str]) -> None:
    """One key or button (the caller holds the lock on `live`): a first shot sets the text at once."""
    if st.get("away") and ev[1].startswith("b"):
        return  # a click outside CS2 is no shot
    dmwatch.fresh(st, live, watch)
    text = live.feed(*ev)
    st["tab"] = live.board.tab  # the scoreboard is open: the strip would cover its bottom rows
    if not st["on"]:
        live.shots.clear()  # the menu's clicks are no shots
    elif text:
        dmrun.click(live, st.get("started"))  # first: what follows writes to disk
        watch.shot(ev[0], now := time.time())
        st["text"], st["shot_at"] = text, now  # a first shot ends the SLUMP line
        dmwatch.shot(st.get("started"))
        print(time.strftime("%H:%M:%S"), dmlast.detail(live.last, live.rule), flush=True)  # his console: the key, the stop, its ms
    elif said := dmempty.heard(st, live, ev, time.time()):
        print(time.strftime("%H:%M:%S"), said, flush=True)
    if not (live.board.cursor and ev[1:] == ("b+", "1")):  # a scoreboard click starts no spray (coach.dmboard)
        dmspray.heard(st, ev, time.time())  # a release sets no first shot, so after them


def late(st: dict, live: dmlast.Live, watch: dmlate.Watch, path: Path | None = None) -> None:
    """Look at the newest GSI post (the caller holds the lock): his death takes a shot that did not fire
    back out of the last 5 (coach.dmlate), and may make a slump (coach.dmslump)."""
    dmwatch.fresh(st, live, watch)  # here too: a new session must not wait for a click to drop the old line
    had = len(live.shots)
    try:
        gone = watch.post(smp := json.loads((path or dmqueue.LAST).read_text()), live)
        advice = dmslump.see(st, smp)
        dmspray.see(st, smp)
        dmempty.see(live, smp)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return  # no post yet, or not one
    if advice:  # his console: once a run of deaths without a kill
        print(time.strftime("%H:%M:%S"), advice, flush=True)
    if gone:
        dmwatch.shot(st.get("started"), len(live.shots) - had)
    if gone and st.get("text"):
        st["text"] = dmlast.say(live.last, live.rule)  # None with no shot left: the coach's line
        print(time.strftime("%H:%M:%S"), "Died: that last click fired nothing, not counted", flush=True)


def posts(st: dict, live: dmlast.Live, watch: dmlate.Watch, lock: threading.Lock, stop: threading.Event) -> None:
    """late() every POST_S (a thread: the death comes while no key does)."""
    while not stop.is_set():
        with lock:
            late(st, live, watch)
        stop.wait(POST_S)


def listen(st: dict, live: dmlast.Live, watch: dmlate.Watch, lock: threading.Lock) -> None:  # pragma: no cover - his X server
    """His keys and clicks as they happen (coach.inputlive)."""
    from coach import inputlive
    read = 0.0
    for ev in inputlive.stream():
        with lock:
            if time.time() - read > 0.25:  # his gun and health, as the game last posted them
                read = time.time()
                gun, hp = dmqueue.gun_hp()
                st["gun"] = gun  # a changed gun ends the wrong-gun line at once
                live.context(gun, hp)
                live.rule = st.get("rule") or "tap"
            heard(st, live, watch, ev)


def window(root: tk.Tk) -> tuple[tk.Toplevel, tk.Label]:  # pragma: no cover - a display
    """The strip: no focus, no input (override-redirect), on top; the pointer and keys stay in the game."""
    win = tk.Toplevel(root)
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    win.configure(bg="#111111")
    label = tk.Label(win, text="", fg=colour(""), bg="#111111", font=("sans", FONT_PT, "bold"), padx=36, pady=4)
    label.pack()
    return win, label


def show(win: tk.Toplevel, label: tk.Label, text: str) -> None:  # pragma: no cover - a display
    """`text` in its colour, centred on DP-1 (3840x2160 at 0,0) with its bottom edge at Y_FRAC."""
    label.configure(text=text, fg=colour(text))
    win.update_idletasks()
    win.geometry(f"+{(3840 - win.winfo_reqwidth()) // 2}+{round(2160 * Y_FRAC) - win.winfo_reqheight()}")
    win.lift()


def hide(win: tk.Toplevel, away: bool, hidden: bool) -> bool:
    """Off the screen while `away` (CS2 is not the front window, or Tab is down), back after; returns
    whether it is hidden."""
    if away != hidden:
        if away:
            win.withdraw()
        else:
            win.deiconify()
            win.lift()
    return away


def main() -> None:  # pragma: no cover - his desktop
    """One short big line at the lower middle of his main screen (DP-1), over CS2. A shot shows within ~20 ms."""
    lock = dmwatch.LOCK.open("a")  # one strip at a time: practice.start and coach.dmwatch launch it
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        dmwatch.say("Strip ends: another strip holds the lock")
        return
    dmwatch.on_signals()
    st: dict = {"seed": None, "on": False, "misses": 0, "text": None}
    stop = threading.Event()
    threading.Thread(target=follow, args=(st, stop), daemon=True).start()
    # not `lock`: rebinding that name closed the lock file, and a second strip was drawn over this one
    live, watch, feeding = dmlast.Live(), dmlate.Watch(), threading.Lock()  # `live`: the events' thread and the posts' one
    threading.Thread(target=listen, args=(st, live, watch, feeding), daemon=True).start()
    threading.Thread(target=posts, args=(st, live, watch, feeding, stop), daemon=True).start()
    threading.Thread(target=looks, args=(st, stop), daemon=True).start()
    root = tk.Tk()
    root.withdraw()
    win, label = window(root)
    shown, hidden = [""], [False]

    def tick() -> None:
        if st["misses"] >= 5:  # no DM session for ~10 s: done
            dmwatch.say("Strip ends: no DM session in the last 5 polls of the coach")
            stop.set()
            root.destroy()
            return
        if (text := line(st)) and text != shown[0]:
            shown[0] = text
            show(win, label, text)
        hidden[0] = hide(win, st.get("away", False) or st.get("tab", False), hidden[0])
        root.after(10, tick)

    root.after(0, tick)
    root.mainloop()


if __name__ == "__main__":  # pragma: no cover
    main()
