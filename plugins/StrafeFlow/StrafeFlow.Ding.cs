// StrafeFlow: a sound for each result at his own pace (review 1797861550: he stops about once a
// second, which leaves little time to read, and self pace played no sound: "sounds" was null on
// every row). On the tick a self-paced stop is judged he hears one short sound, to him alone
// (Cues.cs Sound): the arms race kill ding (CleanDing) for clean, the arms race level-down blip
// (MissDing) for anything else (late tap, slow, let-go, overshoot, late), so he hears a roll without
// looking away from the crosshair. Nothing new on the HUD. The self row's "sounds" is 1 when the
// engine played it (0 not), "sound" which one (coach.strafeflowding checks both in the self-test).
namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    const string CleanDing = "UI.ArmsRace.Kill1";             // sounds/ui/armsrace_kill_01, short and bright
    const string MissDing = "UI.ArmsRace.Weapon_LevelDown";   // sounds/ui/armsrace_level_down, short and low

    /// <summary>The judged self stop's sound, into its row: which one and whether the engine played it.</summary>
    void Ding(Dictionary<string, object?> row)
    {
        var name = row["clean"] is true ? CleanDing : MissDing;
        row["sound"] = name;
        row["sounds"] = Sound(name) ? 1 : 0;
    }
}
