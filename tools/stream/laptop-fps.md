# CS2 on the laptop itself: what we tried, 24-25 December 2026

**Result: no stable 30 fps.** kuhy ended the tests on 25 December; Steam and CS2 were deleted from the laptop.

Laptop: i7-6600U (2 cores, 15 W), Intel HD 520, 15 GB RAM. CS2 with everything on low and FSR at its strongest,
started with `gamemoderun mangohud`. fps from MangoHud's frame logs.

## Results

Deathmatch on de_dust2 with 10 bots, watching a bot in first person. The laptop also runs the bots and the server.
"Other CPU" is the share of the whole processor that other programs used.

| Test | Average fps | 1% low | Time below 30 fps | Other CPU |
|---|---|---|---|---|
| 1024x768, 186 s | 27.4 | 9.3 | 62% | not measured |
| 800x600, 186 s | 31.5 | 11.5 | 39% | not measured |
| 800x600, CPU in performance mode, 186 s (not fair: other programs were busy) | 27.0 | 6.1 | 62% | not measured |
| 800x600, 6 x 5 s | 25.5 | | 62% | 31-34% |
| the same, CS2 gets the CPU first (cgroup weight) | 25.1 | | 70% | 31-34% |
| the same, CPU first and performance mode | 26.9 | | 66% | 31-34% |
| 800x600 with one heavy job (ffmpeg) running, 4 x 10 s | 10.0 | 3.2 | 100% | 70% |
| 800x600 with that job paused, 4 x 10 s | 27.0 | 7.0 | 61% | 27% |
| **Replay of a real match (15 December), 800x600, 60 s** | **42.3** | **12.6** | **17%** | 29% |

The replay has 10 players but no bots and no server on the laptop, so it is the closest to online play. It is still only
an estimate: no network, no own input, and part of the 60 s is buy time.

## What we learned

- **The processor is the limit.** At 800x600 the graphics chip was only about half busy, so lower graphics will not help much.
- **Other programs decide the fps** (correlation -0.91 over 18 slices): about 29-33 fps at 22-23% other CPU, 20-25 at 40%,
  10 at 68%. With nothing else running the line points to about 39 fps in the bot deathmatch: calculated, not measured.
- CPU priority and performance mode made no real difference (under 13%, the smallest change the short test can tell apart).
- A power limit of 25 W was accepted, but the chip stayed at 15 W.
- Pausing the heavy jobs of Claude sessions while CS2 is open worked (10 to 27 fps). It was removed again on 25 December.
- Streaming from the desktop instead (`README.md`): 21-24.5 fps at 1280x720 on a phone hotspot.

## Not measured

- A real online match.
- 640x480 (cut off after 25 s), a lower render scale (CS2 did not confirm the change), and a run with nothing else open.

## For a next time

- CS2 needs about 70 GB. Steam's online start also fetches about 5.5 GB of subscribed workshop maps.
- `cs2-laptop-install` and `cs2-laptop-night` in `~/.local/bin` on the laptop install it again; the service is switched off.
- Short slices that switch the setting inside one running game (2.5 minutes) are fairer than 3-minute runs one after the other.
