// A tick at the moment he can shoot (review 1797862536: 12 of 13 shots came 185 ms or more after his tap; the LATE
// word, StrafeDrill.Late.cs, names a late click after the fact, the tick trains the timing itself). Once a counter tap
// is registered (Sample's _tapAt) and his speed first drops to the limit or below, at most CounterS after the tap, one
// short tick plays to him alone, once per tap, from the bot's show to his first shot. No HUD text. The tick plays
// while fewer than CueOff of his last CueReps judged reps (Tally, kept over a hot reload) were counter-strafes (under
// 60 %), then it is off so he doesn't depend on it, and back on if he falls under again; each switch is one line on
// his console. Each rep row has "cue" (the tick on this rep) and "cue_to_shot_ms" (the last tick to the first shot;
// null: no tick played before it).
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;

namespace StrafeDrill;

public sealed partial class Tally
{
    public const int CueReps = 10, CueOff = 6;  // the tick is off once CueOff of the last CueReps were counter-strafes

    List<bool> _last = new();  // the last CueReps judged reps: counter-strafed?

    /// <summary>Record, a judged rep: was it counter-strafed.</summary>
    void Cues(bool counter)
    {
        _last.Add(counter);
        if (_last.Count > CueReps) _last.RemoveAt(0);
    }

    /// <summary>The tick is on while under CueOff of his last CueReps judged reps were counter-strafes.</summary>
    public bool CueOn => _last.Count(c => c) < CueOff;

    public int CueCounters => _last.Count(c => c);
}

public sealed partial class StrafeDrill
{
    const string CueSound = "UIPanorama.generic_button_press";  // a short click from the game's ui soundevents

    bool? _cueOn;
    float? _cuedTap, _cueAt;  // the tap the tick played for; when it played
    double? _cueToShotMs;

    /// <summary>A rep starts: the tick on or off by his last CueReps reps (a switch: one console line).</summary>
    void ResetCue()
    {
        var on = _tally?.CueOn ?? true;
        if (_cueOn is { } was && was != on)
            _d.Console(on ? $"the tick is back: {_tally!.CueCounters} of your last {Tally.CueReps} were counter-strafes"
                : $"the tick is off: {_tally!.CueCounters} of your last {Tally.CueReps} were counter-strafes, shoot on your own timing");
        _cueOn = on;
        _cuedTap = _cueAt = null;
        _cueToShotMs = null;
    }

    /// <summary>Sample: his tap registered and his speed now at or under the limit, CounterS after the tap at most, before
    /// his first shot of the fight: the tick, to him alone, once for this tap.</summary>
    void Cue(CCSPlayerController me, float v, float limit, float now)
    {
        if (_cueOn != true || _phase is not (Phase.Live or Phase.Fight) || _speed != null || _tapAt is not { } t
            || _cuedTap == t || v > limit || now - t > CounterS) return;
        _cuedTap = t;
        _cueAt = null;  // not played: no tick of this tap to time (an earlier tap's would be, longer ago than this tap)
        if (PlayClick(me)) _cueAt = now;
        else _d.Trace($"cue {CueSound}: not played");
    }

    /// <summary>The click, to him alone; false: not played.</summary>
    static bool PlayClick(CCSPlayerController me) =>
        me.PlayerPawn.Value is { IsValid: true } pawn && pawn.EmitSound(CueSound, new RecipientFilter { me }) != 0;

    /// <summary>StopKind, the first shot: ms since the tick of his last tap (null: a later tap had none, e.g. still too fast).</summary>
    void CueShot(float now) => _cueToShotMs = _cueAt is { } c && _cuedTap == _tapAt ? Math.Round((now - c) * 1000) : null;

    IEnumerable<KeyValuePair<string, object?>> CueRow() => new Dictionary<string, object?> { ["cue"] = _cueOn == true, ["cue_to_shot_ms"] = _cueToShotMs };
}
