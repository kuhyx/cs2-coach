// The tap-and-click reps are played with the session's "tap_gun" (idea 1798833806-4, coach.strafetapgun): the rifle
// that moves most in his Deathmatch maps, so the easy reps are done with the gun they are meant to carry over to. Only
// the gun and its speed limit change, and only on a tap rep (the opening and the blocks that come back): the spot, and
// what the mixed reps play at it, stay. The row's "weapon" and "limit" are the gun played. None in session.json: the
// spot's own gun.
using System.Text.Json.Serialization;
using DrillCore;

namespace StrafeDrill;

public sealed class TapGun
{
    [JsonPropertyName("weapon")] public string Weapon { get; set; } = "";
    [JsonPropertyName("limit")] public float Limit { get; set; }
}

public sealed partial class Session
{
    [JsonPropertyName("tap_gun")] public TapGun? TapGun { get; set; }
}

public sealed partial class Spot
{
    /// <summary>A copy of this spot with that gun in his hands.</summary>
    public Spot With(TapGun g)
    {
        var s = (Spot)MemberwiseClone();
        s.Me = new Side { Weapon = g.Weapon, Health = Me.Health, Armor = Me.Armor, Helmet = Me.Helmet, Pos = Me.Pos, Ang = Me.Ang };
        s.Limit = g.Limit;
        return s;
    }
}

public sealed partial class StrafeDrill
{
    (Spot From, TapGun Gun, Spot Armed)? _armed;

    /// <summary>The rep's spot; a tap rep's with the session's tap gun.</summary>
    Spot? Current
    {
        get
        {
            if (_d.Session is not { Spots.Count: > 0 } se || _tally == null) return null;
            var s = se.Spots[_tally.Current];
            if (!_tapRep || se.TapGun is not { } g) return s;
            if (_armed is not { } a || a.From != s || a.Gun != g) _armed = a = (s, g, s.With(g));
            return a.Armed;
        }
    }
}
