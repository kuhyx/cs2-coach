// StrafeFlow: sound cues as well as text (review 1797520644: reading the center text adds reaction
// time to stop_ms; the skill is a key motion, not reading speed).
//   - Each cue plays a short sound to him alone, the tick it comes: a countdown beep on A/D
//     (MoveSound), the match-accept beep on STOP (StopSound). Each stop row says "sounds": how many
//     of its two cues the engine played (a sound event guid, 2 = both).
//   - The HUD is drawn on the cue's own tick (StrafeFlow.Big.cs Draw, each tick), not at DrillCore's
//     redraw every 0.5 s: the text STOP came 0-0.5 s after the cue (his slow stops were 363-798 ms).
//   - The last stop's result in color (Shade; from his tap since review 1797522918, StrafeFlow.Keys.cs):
//     green clean, yellow up to LetGoMs, red past it (a let-go, about 0.24 s) or no stop at all. It was
//     a sign hung ahead of his view; since review 1797861550 it is the one big sentence's color (Big.cs).
//   - The end ("Session over", on his console since review 1797861550) has his ms to stop per TrendEvery stops (the median of each),
//     a trend line, also in the end row as "trend_ms" (coach.strafeflow.trend_ms, the same blocks).
using System.Drawing;
using CounterStrikeSharp.API.Modules.Utils;

namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    const string MoveSound = "UI.CounterBeep";
    const string StopSound = "UIPanorama.popup_accept_match_beep";
    const int LetGoMs = 240;      // slower than this: he let go of the key, no counter-strafe
    const int TrendEvery = 10;    // the end screen's trend: one median per this many stops

    int _sounds;  // the running stop's cues the engine played

    /// <summary>A short sound to him alone; true when the engine played it.</summary>
    bool Sound(string name)
    {
        if (_d.Me() is not { IsValid: true } me || me.PlayerPawn.Value is not { IsValid: true } pawn) return false;
        var played = pawn.EmitSound(name, new RecipientFilter { me }) != 0;
        if (!played) _d.Trace($"sound {name}: not played");
        return played;
    }

    /// <summary>The cue's sound (its text: Draw, the same tick).</summary>
    void Cued(bool stop, float now) => _sounds = stop ? _sounds + (Sound(StopSound) ? 1 : 0) : Sound(MoveSound) ? 1 : 0;

    static Color Shade(string result, int? ms) =>
        result == "clean" ? Color.Lime : ms is null or > LetGoMs ? Color.Red : Color.Yellow;

    /// <summary>The median ms to stop of each TrendEvery stops (null: none of them stopped).</summary>
    List<int?> Trend() => Medians(_n.Ms);

    string TrendLine()
    {
        var t = Trend();
        return t.Count == 0 ? "" : $"\nms to stop, per {TrendEvery}: " + string.Join(" > ", t.Select(m => m?.ToString() ?? "-")) + GapLine();
    }
}
