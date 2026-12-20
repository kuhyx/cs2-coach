// A rested spot that lost its recheck comes back first (idea 1797684198-2; review 1797684198: CTSpawn vs Bombsite A
// was rested, then lost 2 of 3 on its recheck, one earlier win was won_moving at 86 u/s). coach.peekpool puts such a
// spot first in the session with "back": why ("lost", "won on the move", "won body first", "won, not counted").
// HUD budget: no new line or flash. Until its first rep the spot's line says "came back from rest: recheck lost"
// in place of "last 3: - - -"; every row of the spot logs "back_from_rest" (the why, else null). Plain C#, as Model.cs.
namespace PeekReplay;

public sealed partial class Progress
{
    string?[] _back = Array.Empty<string?>();

    /// <summary>At the session's start (NewProgress): each spot's why, null for a spot that did not come back.</summary>
    public void BackInit(IReadOnlyList<Spot> spots) => _back = spots.Select(s => s.Back).ToArray();

    /// <summary>The spot's why (a row's "back_from_rest").</summary>
    public string? BackWhy(int i) => i < _back.Length ? _back[i] : null;

    /// <summary>The line's text for a spot that came back and has no rep yet; null otherwise.</summary>
    public string? BackText => Count > 0 && Tries[Current] == 0 && BackWhy(Current) is { } w ? $"came back from rest: recheck {w}" : null;
}
