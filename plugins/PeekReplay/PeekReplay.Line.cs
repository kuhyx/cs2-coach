// PeekReplay: two enemies in one line are no wrong target, idea 1798832836-1 (review 1798832836, Bombsite A vs
// Bombsite A, rep 3: his crosshair 0.4° off the killer when he fired at 1.33 s, and his shot at 1.51 s still ended the
// rep "wrong_target"). Builds on idea 1797709033580-0 (PeekReplay.Other.cs), which only asked which bot was nearer
// the crosshair, so with two men almost in line a fraction of a degree decided. His first shot is at the "other" one
// only if it is more than LineDeg off the killer and at least ClearDeg nearer the other; nearer the other but not by
// that much is "both": the rep goes on and his first hit on either bot decides (on the other one while the killer
// could see him: wrong_target). Every row: "first_off_killer_deg" and "first_off_other_deg" (both bots at his first
// shot, null without one). Self-test: a staged two-bot rep's first shot is told "both" ("test_line"), so its first
// hit runs LineHit; again each two-bot rep until a hit on the killer settled one (a rep can end without one).
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const double LineDeg = 2;        // this near the killer is never the wrong target
    const double ClearDeg = 1.5;     // the other one must be this much nearer than the killer
    double? _firstOffKiller, _firstOffOther;
    bool _testLine, _testLineRan;    // self-test: this rep's first shot was told "both"; a hit on the killer settled one

    /// <summary>ResetDuel (Place): no first shot yet.</summary>
    void PlaceLine()
    {
        _firstOffKiller = _firstOffOther = null;
        _testLine = false;
    }

    /// <summary>His first shot of a two-bot rep (WrongShot): "killer", "other" or "both".</summary>
    string LineTarget(CCSPlayerController me, CCSPlayerController other, CCSPlayerController killer)
    {
        _firstOffKiller = OffDeg(me, killer);
        _firstOffOther = OffDeg(me, other);
        if (_d.Test && !_testLineRan)
        {
            _testLine = true;
            return "both";
        }
        if (!(_firstOffOther < _firstOffKiller)) return "killer";
        return _firstOffKiller > LineDeg && Math.Round((_firstOffKiller - _firstOffOther)!.Value, 1) >= ClearDeg ? "other" : "both";
    }

    /// <summary>OnHurt: after "both", his first hit on a bot is his target. True: the other one, with the killer able to
    /// see him (wrong_target).</summary>
    bool LineHit(EventPlayerHurt e)
    {
        if (_firstTarget != "both" || !_d.IsMe(e.Attacker) || e.Userid == null) return false;
        var other = OtherBot() is { } o && e.Userid.Index == o.Index;
        if (!other && !_d.IsBot(e.Userid)) return false;
        _firstTarget = other ? "other" : "killer";
        _d.Trace($"first hit: {_firstTarget}");
        _testLineRan |= _testLine && !other;
        return other && _d.Me() is { } me && _d.Bot() is { } k && Game.Spotted(me, k);
    }

    /// <summary>The row's line fields (DuelRow).</summary>
    void LineRow(Dictionary<string, object?> row)
    {
        row["first_off_killer_deg"] = _firstOffKiller;
        row["first_off_other_deg"] = _firstOffOther;
        if (_d.Test) row["test_line"] = _testLine;
    }
}
