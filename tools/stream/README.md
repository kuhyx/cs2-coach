# CS2 on the laptop, computed by the desktop

`cs2-stream` on the laptop starts it, `cs2-stream stop` cleans up by hand. It uses Steam Remote Play
between your own two PCs, over your VPN: no subscription.

1. `cs2-stream` calls `cs2-stream-host start` on the desktop over ssh. Steam starts there on an
   invisible 1280x1024 screen, so the desktop stays locked.
2. Steam opens on the laptop, on CS2's page. Click **STREAM** (or **CONNECT**). If the button says
   something else (**PAUSE** while CS2 downloads), pick "Stream from: archlinux" with the arrow next to it.
3. A minute after you close CS2, everything stops by itself. CS2 runs at 1280x1024 meanwhile; your own
   video settings on the desktop are put back then (the copy: `~/.cache/cs2-stream/cs2_video.txt`).

- It never starts inside the night curfew, and it ends when the curfew starts.
- If Steam already runs on the desktop's own screen, it does not start. Close that Steam first.
- While it runs, other downloads on the laptop get at most 150 kB/s (nft table `cs2_stream`).
- Measured on a phone hotspot, 2026-12-24: 21-24.5 fps at 1280x720.
- Steam was deleted from the laptop on 2026-12-25. Install it and log in again before the next stream.
- CS2 running on the laptop itself: no stable 30 fps, see `laptop-fps.md`.

Install: link `cs2-stream` into `~/.local/bin` on the laptop, and copy `cs2-stream-host` to
`~/.local/bin` on the desktop. Tests: `tests/test_stream.py`.
