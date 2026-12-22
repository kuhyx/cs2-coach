// How far behind his match throw he is at each spot (review 1797520807: worse than his match
// throw on 3 of 5 spots on first throws; the rotation should spend its time where he is
// losing; coach.utilgap). The gap is the spot's match number less what his last throw there
// did to the bots (Spot.Last from his past sessions, then each throw of this one, F8's not).
// Behind: his match throw was useful (match >= need) and his last throw did under 90 % of it.
// Each lap serves a spot that may be behind twice, the second visit at the end of the lap, and
// skips that visit when he has beaten the match by then; laps after the first sort by the gap.
namespace UtilityDrill;

public sealed partial class Tally
{
    public const float Level = 0.1f;   // under the match by more than this share of it: behind (coach.utilgap.LEVEL)
    readonly float[] _match, _need;
    float[] _last;   // -1: never thrown

    public float Gap(int i) => _match[i] - Math.Max(0f, _last[i]);

    public bool Behind(int i) => Short(i, _last[i]);

    /// <summary>The current spot behind the match once this throw is recorded (a row's "behind").</summary>
    public bool BehindAfter(float hit, bool shown) => Short(Current, shown ? _last[Current] : hit);

    bool Short(int i, float hit) => hit >= 0 && _match[i] > 0 && _match[i] >= _need[i] && hit < _match[i] * (1 - Level);

    /// <summary>A spot whose match throw was useful: it can fall behind, so it gets a second visit.</summary>
    bool Beatable(int i) => _match[i] > 0 && _match[i] >= _need[i];

    /// <summary>The first lap: the session's order (coach.utilgap sorted it by the gap).</summary>
    int[] Lap1() => Twice(Enumerable.Range(0, _spots));

    int[] Twice(IEnumerable<int> lap)
    {
        var a = lap.ToArray();
        return a.Concat(a.Where(Beatable).Select(i => i + _spots)).ToArray();
    }

    /// <summary>On to the lap's next visit, past a second one he no longer needs; false: the lap is over.</summary>
    bool Next()
    {
        while (++_at < _order.Length)
            if (!_gone.Contains(_order[_at] % _spots) && (_order[_at] < _spots || Behind(_order[_at] - _spots))) return true;
        return false;
    }
}
