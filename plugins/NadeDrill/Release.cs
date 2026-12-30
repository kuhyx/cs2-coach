// NadeDrill: how he let go of the nade (review 1797593309: misses with nothing in their why, the
// angles within 0.5°, on the ring, the jump there: spot 14 at 118 and 126 u, spot 39 at 153, spot
// 34 at 312; Why() never checked that the jump and the release came together, nor the button).
// Each tick while he may throw the plugin reads his buttons: the jump's press, the attack buttons
// of the last press (left, right or both) and the tick they went up (the release; the projectile
// appears a little after). The row's "jump_ms" is the release less the jump press (null: no jump
// in the second before), "click" the buttons, "vz" his speed up at the release. Spot.Why tells a
// jumpthrow released more than Release.LateMs off the jump, "released 60 ms after the jump (up
// 232 u/s, the lineup's 280)", and a button not the lineup's, "right click, the lineup: left click".
// His speed up is judged against his own landed throws (review 1797683317: Dust2's jumpthrows took
// 280 u/s as the lineup's, his landed ones were at 126 to 213, so the speed was on every miss and
// explained none): once 3 of a lineup's throws landed, the session's "vz_ok" [min, max] of them
// (coach.nadevz), widened by this session's landed throws once there are 3 (UpRange.cs); only a vz VzTol
// outside it is named, "up 260 u/s, your landed 126-211". Until
// then the speed is named only beside a release off the jump. Once his range is known the timing
// is named only with his speed outside it (review 1797862708: a 543 u miss blamed on 47 ms, 159 u/s,
// where the same lineup landed 2 u off at 47 ms, 161 u/s): a normal speed means the jump timing
// did not change the flight, so the miss is the aim's or the feet's; "jump_ms" is logged anyway.
// A spot coach.nadesuspect flags "target_suspect" (2+ throws with an empty why burst within 20 u
// of each other, off the ring: the book's target may be off) says so on the HUD and its throws do
// not count (the row's "suspect"), until one lands on the target
// (SuspectLift.cs) or tools/peekserver/nadecal.py stages it again.
using System.Text.Json.Serialization;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>The book's throw: "jumpthrow" or "throw"; null: his own (a habit).</summary>
    [JsonPropertyName("how")] public string? How { get; set; }
    /// <summary>The book's mouse button: left, right or both; null: not known.</summary>
    [JsonPropertyName("click")] public string? Click { get; set; }
    [JsonPropertyName("target_suspect")] public bool TargetSuspect { get; set; }
    /// <summary>[min, max] u/s up of his landed throws of it (coach.nadevz; UpRange.cs: this session's too); null: under 3 yet.</summary>
    [JsonPropertyName("vz_ok")] public float[]? VzOk { get; set; }

    public bool Jumps => How == "jumpthrow" || Vel is { Length: 3 } v && v[2] > 100f;

    /// <summary>The HUD's line for a suspect target.</summary>
    public string Suspect => TargetSuspect ? "\nTARGET SUSPECT: not counted" : "";
}

public static class Release
{
    public const float LateMs = 20f;   // more than a tick (15.6 ms) between the jump and the release
    public const float VzTol = 30f;    // u/s up outside his landed range at the release (about 2 ticks of the fall)

    public static string? Name(string? click) => click switch
    {
        "left" => "left click", "right" => "right click", "both" => "left+right click", _ => null,
    };

    public static string? Click(PlayerButtons b) => (b & PlayerButtons.Attack, b & PlayerButtons.Attack2) switch
    {
        (0, 0) => null, (_, 0) => "left", (0, _) => "right", _ => "both",
    };

    /// <summary>The why's parts on the jump and the button: "JUMPTHROW: you didn't jump (up 0 u/s)", "STAND-STILL lineup: you jumped (up 139 u/s)",
    /// "released 60 ms after the jump (up 232 u/s, the lineup's 280)", "up 260 u/s, your landed 126-211",
    /// "right click, the lineup: left click".</summary>
    public static List<string> Parts(Spot s, float vz, float? jumpMs, string? click)
    {
        var out_ = new List<string>();
        var lz = s.Vel is { Length: 3 } v ? v[2] : 0f;
        var ok = s.VzOk is { Length: 2 } r ? r : null;
        var inside = ok != null && vz >= ok[0] - VzTol && vz <= ok[1] + VzTol;
        var up = vz < 50f || inside ? null
            : ok != null ? $"up {vz:0} u/s, your landed {ok[0]:0}-{ok[1]:0}" : $"up {vz:0} u/s, the lineup's {lz:0}";
        if (s.Jumps)
        {
            if (jumpMs is { } ms && MathF.Abs(ms) > LateMs && (!inside || vz < 50f))   // his speed normal: the timing changed nothing
                out_.Add($"released {MathF.Abs(ms):0} ms {(ms > 0 ? "after" : "before")} the jump" + (up != null ? $" ({up})" : ""));
            else if (vz < 50f) out_.Add(TechHint.Jump(vz));   // TechSwitch.cs
            else if (ok != null && up != null) out_.Add(up);   // his range known: the speed alone is a reason
        }
        else if (vz > 100f) out_.Add(TechHint.Stand(vz));
        if (click != null && s.Click != null && click != s.Click) out_.Add($"{Name(click)}, the lineup: {Name(s.Click)}");
        return out_;
    }
}

public sealed partial class NadeDrill
{
    const float TestJumpMs = 60f;   // self-test: a jumpthrow lineup's throw "released" this long after the jump, right click
    const float TestVz = 200f;      // ... this fast up (coach.nadevz.TEST_VZ)
    PlayerButtons _keys, _click;    // his buttons last tick; the attack buttons of his last press
    float? _jumpAt, _letGo;         // his last jump press; the attack buttons going up
    float? _jumpMs;                 // this throw's release less the jump press
    string? _clickName;
    float _vz;

    /// <summary>A throw begins: no jump, no press yet.</summary>
    void KeysStart() { (_jumpAt, _letGo, _click, _jumpMs, _clickName, _vz) = (null, null, 0, null, null, 0f); TechStart(); }   // TechSwitch.cs

    /// <summary>Each tick while he may throw (never the self-test's bot): his jump and attack buttons.</summary>
    void Keys(float now)
    {
        if (_d.Test || _d.Me()?.PlayerPawn.Value is not { MovementServices: { } m }) return;
        var k = (PlayerButtons)m.Buttons.ButtonStates[0];
        if ((k & PlayerButtons.Jump) != 0 && (_keys & PlayerButtons.Jump) == 0) { _jumpAt = now; JumpZ(); }   // Held.cs
        const PlayerButtons attack = PlayerButtons.Attack | PlayerButtons.Attack2;
        var (held, was) = (k & attack, _keys & attack);
        if (held != 0) (_click, _letGo) = (was == 0 ? held : _click | held, null);
        else if (was != 0) _letGo = now;
        _keys = k;
    }

    /// <summary>At the projectile: the release (the buttons going up, else now) against the jump press,
    /// the buttons; the self-test fakes a late right-click jumpthrow, TestVz up, on a jumpthrow lineup.</summary>
    void ReleaseAt(Spot s, float vz)
    {
        var now = Server.CurrentTime;
        Keys(now);
        if (_d.Test && s.Jumps) (_jumpAt, _letGo, _click, vz) = (now - TestJumpMs / 1000f, now, PlayerButtons.Attack2, TestVz);
        var at = _letGo is { } g && now - g < 1f ? g : now;
        _jumpMs = _jumpAt is { } j && at - j < 1f ? (at - j) * 1000f : null;
        (_clickName, _vz) = (Release.Click(_click), vz);
        UpJudge(s);   // UpRange.cs
    }
}
