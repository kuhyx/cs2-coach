// StrafeFlow: sound cues as well as text (review 1797520644: reading the center text adds reaction
// time to stop_ms; the skill is a key motion, not reading speed).
//   - Each cue plays a short sound to him alone, the tick it comes: a countdown beep on A/D
//     (MoveSound), the match-accept beep on STOP (StopSound). Each stop row says "sounds": how many
//     of its two cues the engine played (a sound event guid, 2 = both).
//   - The HUD is drawn again on the cue's own tick: DrillCore redraws it only every 0.5 s, so the
//     text STOP came 0-0.5 s after the cue it is timed from (his slow stops were 363-798 ms).
//   - The last stop's ms in color (from his tap since review 1797522918, StrafeFlow.Keys.cs; a let-go
//     says LET GO), a sign hung ahead of his view where he was judged: green clean,
//     yellow up to LetGoMs, red past it (a let-go, about 0.24 s) or no stop at all.
//   - The end screen ("Session over") has his ms to stop per TrendEvery stops (the median of each),
//     a trend line, also in the end row as "trend_ms" (coach.strafeflow.trend_ms, the same blocks).
using System.Drawing;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;
using Vector3 = System.Numerics.Vector3;

namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    const string MoveSound = "UI.CounterBeep";
    const string StopSound = "UIPanorama.popup_accept_match_beep";
    const int LetGoMs = 240;      // slower than this: he let go of the key, no counter-strafe
    const int TrendEvery = 10;    // the end screen's trend: one median per this many stops
    const float SignDist = 100f;  // the colored ms this far ahead of his eye
    const float SignUp = 9f;      // and this far above his crosshair (about 5 degrees)
    const float SignH = 5f;       // this tall (about 3 degrees)

    int _sounds;  // the running stop's cues the engine played
    string _flashed = "";
    float _flashedUntil;

    /// <summary>A short sound to him alone; true when the engine played it.</summary>
    bool Sound(string name)
    {
        if (_d.Me() is not { IsValid: true } me || me.PlayerPawn.Value is not { IsValid: true } pawn) return false;
        var played = pawn.EmitSound(name, new RecipientFilter { me }) != 0;
        if (!played) _d.Trace($"sound {name}: not played");
        return played;
    }

    /// <summary>The cue: its sound, and its text now rather than at DrillCore's next redraw.</summary>
    void Cued(bool stop, float now)
    {
        _sounds = stop ? _sounds + (Sound(StopSound) ? 1 : 0) : Sound(MoveSound) ? 1 : 0;
        if (_d.Me() is not { IsValid: true } me) return;
        var body = HudBody();
        me.PrintToCenter(now < _flashedUntil ? _flashed + "\n" + body : body);
    }

    /// <summary>DrillCore's flash, kept here too so Cued draws it as DrillCore would.</summary>
    void Say(string text, float s, float now)
    {
        (_flashed, _flashedUntil) = (text, now + s);
        _d.Flash(text, s);
    }

    static Color Shade(string result, int? ms) =>
        result == "clean" ? Color.Lime : ms is null or > LetGoMs ? Color.Red : Color.Yellow;

    /// <summary>The judged stop's ms (or its result) in color, ahead of where he looks now.</summary>
    void Sign(string result, int? ms)
    {
        Marks.Clear();
        if (_d.Me() is not { IsValid: true } me || me.PlayerPawn.Value is not { AbsOrigin: { } o } pawn) return;
        var e = pawn.EyeAngles;
        float p = e.X * MathF.PI / 180, w = e.Y * MathF.PI / 180;
        var fwd = new Vector3(MathF.Cos(p) * MathF.Cos(w), MathF.Cos(p) * MathF.Sin(w), -MathF.Sin(p));
        var eye = new Vector3(o.X, o.Y, o.Z + (pawn.ViewOffset?.Z ?? 64f));
        var text = ms is { } m ? $"{m} ms" : result.Replace('_', ' ').ToUpperInvariant();
        Marks.Text(eye + fwd * SignDist + new Vector3(0, 0, SignUp), eye, text, Shade(result, ms), SignH);
    }

    /// <summary>The median ms to stop of each TrendEvery stops (null: none of them stopped).</summary>
    List<int?> Trend() => _n.Ms.Chunk(TrendEvery).Select(c => c.OfType<int>().Order().ToList())
        .Select(c => c.Count == 0 ? (int?)null : c.Count % 2 == 1 ? c[c.Count / 2] : (c[c.Count / 2 - 1] + c[c.Count / 2]) / 2)
        .ToList();

    string TrendLine()
    {
        var t = Trend();
        return t.Count == 0 ? "" : $"\nms to stop, per {TrendEvery}: " + string.Join(" > ", t.Select(m => m?.ToString() ?? "-"));
    }
}
