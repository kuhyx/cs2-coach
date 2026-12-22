// XhairReplay: !skip (DrillCore Skip.cs) drops the spot he is on for the session (Tally.Remove: no rep, a test
// lap draws another one in its place) and goes on to the next.
namespace XhairReplay;

public sealed partial class XhairReplay
{
    void Regone() { foreach (var i in _d.Gone) _tally?.Remove(i); }  // skipped before a reload

    (int, string)? SkipAt() => _tally == null || _phase is Phase.Done or Phase.Idle ? null : (_tally.Current, Current?.Label ?? "");

    bool DropSpot(int i)
    {
        if (_tally == null || !_tally.Remove(i)) return false;
        Restart(skip: false);  // Remove moved on
        return true;
    }
}
