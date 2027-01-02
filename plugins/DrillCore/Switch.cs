// A feature of the drill he switched off from game chat (kuhy, 2027-01-02, after "the hint is useless, drop it
// completely" got "noted for review": "make it so you can switch any feature off" mid drill, "I want it built").
//
// coach.drillchat writes <drill folder>/switches.json, {"<name>": false} for each one that is off (coach.drillswitch
// has the names, a line on each, and the words he types); read again within a second of a change (PollChat), and at
// every session's start, so a switch holds until he turns it on again. A drill asks On("hints") where the feature
// acts. A name nobody knows is on. Each row says what was off ("switched_off"), for the review.
// Never a switch: an enemy's 100 HP, armor and helmet, his own 1 HP.
// A self-test plays with everything on; only a file that names "e2e" counts there (coach.chatprobe).
using System.Text.Json;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    HashSet<string> _off = new();
    DateTime _offAt;   // switches.json's own time when last read (none: the year 1601, as .NET says it)

    /// <summary>The feature is on: always, unless he switched it off in chat.</summary>
    public bool On(string name) => !_off.Contains(name);

    /// <summary>The names switches.json has off; `test`: none, unless the file names "e2e".</summary>
    public static HashSet<string> OffIn(string json, bool test)
    {
        try
        {
            var all = JsonSerializer.Deserialize<Dictionary<string, bool>>(json) ?? new();
            return test && !all.ContainsKey("e2e") ? new() : all.Where(x => !x.Value).Select(x => x.Key).ToHashSet();
        }
        catch (JsonException) { return new(); }
    }

    /// <summary>switches.json again if it changed since.</summary>
    void PollSwitches()
    {
        var f = Path.Combine(Dir, "switches.json");
        try
        {
            var at = File.GetLastWriteTimeUtc(f);
            if (at == _offAt) return;
            _off = File.Exists(f) ? OffIn(File.ReadAllText(f), Test) : new();
            _offAt = at;
            Trace($"switched off: {(_off.Count > 0 ? string.Join(", ", _off.Order()) : "nothing")}");
        }
        catch (IOException) { }   // being written: the next second
    }
}
