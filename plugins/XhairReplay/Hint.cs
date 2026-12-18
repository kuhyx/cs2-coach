// Which reps show the head-height line (idea 1797519772-7; review 1797519772: spot 1 was high in
// 9 of 12 judged reps and spot 2 low in 5 of 5, and the HUD's "avg ... HIGH" text didn't fix it).
// A spot under 30 % won over its last 6 reps (Weak) shows a faint line where the bot's head is for
// the first 0.5 s of its next 3 reps (XhairReplay.Hint.cs draws it); once 2 of its last 3 are won
// (Fixed) the line is off at once. Still weak after the 3, it brings 3 more. The spot's history
// before the session counts too (Spot.Recent), so a spot weak from an earlier day is hinted from
// its first rep. A test lap shows no line (it tests him alone) and uses up none of the hinted reps;
// its results count toward Weak and Fixed like any. coach.xhairhint replays the rule on the rows.
namespace XhairReplay;

public sealed class Hints
{
    /// <summary>Weak: fewer than Below of the last Last reps won; Reps hinted reps then; off once
    /// OffWins of the last OffLast are won.</summary>
    public const int Last = 6, Reps = 3, OffLast = 3, OffWins = 2;
    public const float Below = 0.3f;

    List<int> _left;  // per spot: hinted reps still to come

    public Hints(IEnumerable<IReadOnlyList<bool>> recent) => _left = recent.Select(r => Weak(r) ? Reps : 0).ToList();

    public static bool Weak(IReadOnlyList<bool> r) => r.Count >= Last && r.TakeLast(Last).Count(w => w) < Below * Last;
    public static bool Fixed(IReadOnlyList<bool> r) => r.TakeLast(OffLast).Count(w => w) >= OffWins;

    public int Left(int i) => _left[i];

    /// <summary>The last rep played brought the spot its hinted reps.</summary>
    public bool NewOn { get; private set; }

    /// <summary>A rep at spot i is over (`recent`: its results with this one, oldest first).</summary>
    public void Played(int i, IReadOnlyList<bool> recent, bool hinted)
    {
        NewOn = false;
        if (hinted && _left[i] > 0) _left[i]--;
        if (Fixed(recent)) _left[i] = 0;
        else if (_left[i] == 0 && Weak(recent))
        {
            _left[i] = Reps;
            NewOn = true;
        }
    }

    /// <summary>Kept across a hot reload, with the tally.</summary>
    public List<int> Save() => _left.ToList();
    public void Load(List<int>? k)
    {
        if (k?.Count == _left.Count) _left = k;
    }
}
