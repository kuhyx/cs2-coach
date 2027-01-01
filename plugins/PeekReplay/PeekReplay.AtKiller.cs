// PeekReplay: on a two-enemy rep the first shot at the killer is the timed one, idea 1798832836-6 (review 1798832836:
// all 6 reps on Palace and Connector vs Bombsite A logged trigger_s 0, his first shot having gone at the other man
// before the killer showed, Connector also early_s 0.42 to 0.96; the session's mean fell from about 0.60 s to 0.39 s
// and a slow win passed). Builds on ideas 1797710777-1 (Trigger.cs) and 1797710777-3 (Early.cs, FirstOff.cs). When
// first_target is "other": "trigger_s" runs from the killer's first sight to the first shot after it that is nearer
// the killer than the other man (a dead other man: any shot), null without one; the row says "trigger_on": "killer"
// and "killer_shot_gt", and that first shot has no "early_s" and no "first_off". Self-test: every two-bot rep times
// its trigger this way, with its first shot left out as if it had gone at the other man.
using CounterStrikeSharp.API.Core;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    float? _killerShotGt;   // his first shot after the sight that was nearer the killer

    /// <summary>The trigger is timed on the killer: first_target "other" (self-test: any two-bot rep).</summary>
    bool OnKiller => FirstAtOther || _d.Test && _otherPath != null;

    /// <summary>His shot (FirstOffShot, every shot).</summary>
    void KillerwardShot(CCSPlayerController me, float now)
    {
        if (_sightGt == null || _killerShotGt != null || _d.Test && _otherPath != null && _shots == 1 || _d.Bot() is not { } k) return;
        if (_otherPath != null && OtherBot() is { PawnIsAlive: true } o && !(OffDeg(me, k) < OffDeg(me, o))) return;
        _killerShotGt = now;
    }

    /// <summary>The shot trigger_s ends at.</summary>
    float? TriggerShotGt => OnKiller ? _killerShotGt : _shotGt;

    /// <summary>The row's fields (TriggerRow).</summary>
    void AtKillerRow(Dictionary<string, object?> row)
    {
        if (!OnKiller) return;
        row["trigger_on"] = "killer";
        row["killer_shot_gt"] = Gt(_killerShotGt);
    }
}
