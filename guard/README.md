# The `cs2-guard` app locks the PC until today's CS2 practice is done

This folder is part of the `cs2-coach` repo.

From 09:00 the app locks the PC each day until today's CS2 minutes are in.
Only minutes that `cs2-coach` saw in the game count.
A day asks for 40 minutes from Tuesday to Thursday, 80 on Monday and Friday, and 130 on Saturday and Sunday.
The lock shows today's drills from the coach and a Premier match.
Press ▶ on one and CS2 opens on that drill, and the lock goes away.
The lock comes back when CS2 closes, when you leave the map, when you go idle, or when you alt-tab for too long.
Free days and sick days never lock.
In the queue of locks it comes last, after LeetCode (`DOCS-lock-order.md`).

- `CLAUDE.md` holds the rules and the laws that must stay true.
- You install the app as `kuhy` with `./run.sh` at the repo root, or with `guard/install.sh` alone.
- Each PC shares its CS2 minutes with the others: `python3 -m cs2_guard sync` runs after each session and every 5 minutes.
- `guard/install.sh --sync-only` installs that sharing without the lock, for a second PC.
- You never use `sudo` for it.
- The command `python3 -m cs2_guard status` shows the verdict and does not lock.
