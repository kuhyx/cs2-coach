// The wait's "Aim toward" (idea 1797865499-2, Model.Aim.cs): entering Wait (StartRep, after Hint), a rep whose spot
// started off target on its last 2 reps says "Aim toward Extended A" on the HUD where "Your mate is about to go down"
// was (Big.cs HudBody). Not on a hinted or P250 rep: their line stays. The detail (both angles) goes to his console;
// the row logs "aim" (the place it said, else null).
namespace TradeDrill;

public sealed partial class TradeDrill
{
    string? _aim;  // this rep's wait says "Aim toward <_aim>"

    void Aim()
    {
        _aim = _hint || _scaffold ? null : _progress?.AimPlace();
        if (_aim != null) _d.Console($"Aim toward {_aim}: its last 2 reps started {_progress!.LastOff(0):0}° and {_progress.LastOff(1):0}° off the killer's head");
    }
}
