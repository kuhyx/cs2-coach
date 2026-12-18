// StrafeDrill's spots seeded from his DM moving shots (coach.strafeseed, session review idea
// 1797584299-2): his place and view where he fired on the move in DM, and a killer with no
// place. At the spot's first rep the bot's place is traced along his view (Seed.cs) and kept
// for the session: the killer's place, facing him, and the spot's distance (so W reps, long
// and close pistol spots work as at any spot). A seed with no place is skipped for the session
// (an "event": "unseated" row). A seed starts at its weight (3) until he wins it clean (Tally).
// Every rep row has "seed": his place at a seed, else null.
using System.Numerics;
using CounterStrikeSharp.API.Core;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    /// <summary>Before the rep: a seed with no killer place gets one. True to go on; false when
    /// the spot was skipped (the next one starts) or the session ended.</summary>
    bool Seated(CCSPlayerController me, Spot s)
    {
        if (s.Seed == null || s.Killer.Pos != null) return true;
        Vector3? at = null;
        var why = "no place or view";
        if (s.Me.Pos is { Length: 3 } m && s.Me.Ang is { Length: 2 } a && me.PlayerPawn.Value is { } pawn)
        {
            try
            {
                at = Seat.Find(new Vector3(m[0], m[1], m[2]), a[0], a[1], pawn, out why);
            }
            catch (Exception e)
            {
                why = $"untraced ({e.GetType().Name})";
            }
            if (at is { } k)
            {
                var feet = new Vector3(m[0], m[1], m[2]);
                s.Killer.Pos = new[] { k.X, k.Y, k.Z };
                s.Killer.Ang = Seat.Facing(k, feet);
                s.Dist = MathF.Round(Vector3.Distance(feet, k));
                _d.Trace($"seed spot {_tally!.Current + 1}: {why}, the bot {s.Dist:0} u away");
                return true;
            }
        }
        return Unseated(s, why);
    }

    bool Unseated(Spot s, string why)
    {
        _d.Trace($"seed spot {_tally!.Current + 1}: no place for the bot ({why}), skipped");
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "unseated", ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["seed"] = s.Seed, ["why"] = why,
        });
        if (!_tally.Drop())
        {
            Finish("complete");  // no other spot left
            return false;
        }
        _d.Flash($"{s.Label}: no place for him along your view there, skipped", PauseS);
        _phase = Phase.Pause;
        Later(0.2f);
        return false;
    }
}
