// A session that goes on from today's dropped ones (idea 1797521996-5: two sessions dropped at
// 157 s and 77 s, their sprays thrown away): session.json's "carry" (coach.spraydrill.carry) has
// their whole sprays and where they stopped. A fresh session (nothing kept by a hot reload) takes
// up their tally and spot, the HUD says "last time: 1 scored spray, finish 19 more" until his
// first spray, and an "event": "carried" row hands their sprays back to the coach's score.
namespace SprayDrill;

public sealed partial class SprayDrill
{
    void Carry()
    {
        if (_tally == null || _d.Session?.Carry is not { Reps.Count: > 0 } c) return;
        _tally.Carry(c.Scores(), c.Spot, c.Here);
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "carried", ["from"] = c.From, ["sprays"] = _tally.Carried, ["spot"] = _tally.Current + 1, ["reps"] = c.Reps,
        });
        _d.Trace($"carried: {_tally.Carried} sprays from {string.Join(", ", c.From)}, spot {_tally.Current + 1}");
    }
}
