// PeekReplay: the phase timeline (idea 1797684198-4; review 1797684198: 293 key-log shots between reps
// against 198 in reps, every row "idle_fired" 0). Each tick Phases() (OnTick) names where the drill is
// and, when it changed, appends {"t", "session", "phase"} to phases.jsonl in the plugin's folder:
//   rep   a rep runs (Replay, Fight)      pause  the result on screen after a rep (Pause)
//   wait  the away wait (Wait)            dead   his pawn is down (after his death, before Place)
//   idle  before the first rep (Idle)     done   the session's end (Done)
//   none  no player on the server (a map change, loading)
// coach.idlephase gives each mouse1 press outside a rep the phase it fell in: "idle_by" in the session's
// evidence (pause, wait, dead, loading) and a flag when the pause or the wait took over 20 (the clip 0
// rule, DrillCore/Safety.cs, then did not hold). No HUD line, no flash: the coach's report only.
using System.Text.Json;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    string _loggedPhase = "";

    /// <summary>The phase now: a rep first, then his pawn down, else the drill's phase.</summary>
    string PhaseNow()
    {
        if (_phase is Phase.Replay or Phase.Fight) return "rep";
        return _d.Me() is not { } me ? "none" : !me.PawnIsAlive ? "dead" : _phase.ToString().ToLowerInvariant();
    }

    /// <summary>One line when the phase changed (about 4 a rep): where his presses fell.</summary>
    void Phases()
    {
        if (_progress == null || _d.Session is not { } s) return;
        var now = PhaseNow();
        if (now == _loggedPhase) return;
        _loggedPhase = now;
        try
        {
            File.AppendAllText(Path.Combine(_d.Dir, "phases.jsonl"),
                JsonSerializer.Serialize(new Dictionary<string, object?> { ["t"] = DrillKit.Now(), ["session"] = s.Id, ["phase"] = now }) + "\n");
        }
        catch (IOException) { }  // a missing line only costs the coach one press' phase
    }
}
