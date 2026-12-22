// NadeDrill: a flash that blinds him is scored at any stage (review 1797769308: Jungle blinded him
// 4.8 s on 3 throws and was never tagged: coach.nadeselfflash tags learn throws only, and Jungle
// was never thrown at learn). A flashbang lineup with TagThrows or more landed throws over TagS of
// "self_blind_s" (SelfFlash.cs) on this map, any session and stage (results.jsonl; a self-test's
// staged rows and its own), is tagged: at its release the sentence is "TURN AWAY" (it replaces the
// HUD's text until the camera takes over) and the camera waits TurnS, not CamDelayS, while his
// eye yaw is read each tick: more than AwayDeg from the release yaw within TurnS is a turn.
// Without it a landing at blind or test does not complete the two in a row (the streak stays one
// short, as an edge land's, Clean.cs): the lineup passes only with the turn; a weak one heals only
// on turned centred landings (Weak.cs). The row: "turn_away" (tagged), "turned_deg" (the most his
// yaw moved in TurnS, null: untagged), "turned"; his console says "turned 152° in 0.4 s". The
// self-test's bot turns 180° TestTurnS after the release on every other throw of the staged copy
// (TurnTest) and holds its release yaw on the others. coach.nadeturn mirrors it.
using System.Text.Json;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace NadeDrill;

public sealed partial class Tally
{
    /// <summary>This throw's lineup is tagged self-flash and he has not turned away (yet).</summary>
    public bool NoTurn { get; set; }
    /// <summary>Record's streak: a tagged throw without the turn passes nothing at blind or test.</summary>
    int Turned(int k) => NoTurn && k >= InARow && Level is "blind" or "test" ? InARow - 1 : k;
}

public sealed partial class NadeDrill
{
    public const float TagS = 2f, TurnS = 0.4f, AwayDeg = 90f, TestTurnS = 0.1f;
    public const int TagThrows = 2;
    const string TurnTest = " (self flash) (learn)";   // coach.nadeselfflash.SELF: staged tagged
    Dictionary<string, int>? _blinded;   // label -> landed throws over TagS on this map (null: not read)
    float? _turnFrom;   // a tagged throw's release yaw (null: untagged)
    float _turnMax;
    bool _turnSaid;
    int _turnTests;     // the self-test's throws of TurnTest

    bool Tagged(Spot s) => s.Nade == "flashbang" && Blinded().GetValueOrDefault(s.Label) >= TagThrows;

    Dictionary<string, int> Blinded()
    {
        if (_blinded != null || _d.Session is not { } s) return _blinded ?? new();
        _blinded = new();
        var res = Path.Combine(_d.Dir, "results.jsonl");
        Count(s.Test ? s.TaughtFrom : res, s.Map, null);
        if (s.Test) Count(res, s.Map, s.Id);
        return _blinded;
    }

    void Count(string? f, string map, string? id)
    {
        if (f == null) return;
        try
        {
            foreach (var ln in File.ReadLines(f))
            {
                try
                {
                    using var doc = JsonDocument.Parse(ln);
                    var r = doc.RootElement;
                    if (r.ValueKind == JsonValueKind.Object && Str(r, "label") is { } l && (Str(r, "map") ?? map) == map
                        && (id == null || Str(r, "session") == id) && Str(r, "nade") == "flashbang" && Is(r, "landed")
                        && Num(r, "self_blind_s") > TagS) _blinded![l] = _blinded.GetValueOrDefault(l) + 1;
                }
                catch (JsonException) { }
            }
        }
        catch (IOException) { }
    }

    /// <summary>Thrown (Marks.cs): a tagged lineup's release, "TURN AWAY" and the yaw read from here.</summary>
    void TurnStart(Spot s, CCSPlayerPawn pawn)
    {
        var tagged = Tagged(s);
        (_tally!.NoTurn, _turnFrom, _turnMax, _turnSaid) = (tagged, tagged ? pawn.EyeAngles.Y : null, 0f, false);
        if (!tagged || _d.Me() is not { } me) return;
        _d.Flash("TURN AWAY", TurnS);
        ScreenText.Show(me, "TURN AWAY");
        if (_d.Session is { Test: true } && s.Label.EndsWith(TurnTest)) _turnTests++;
    }

    /// <summary>HudBody's: nothing but the flash while he should turn.</summary>
    bool TurnHud() => _turnFrom != null && _phase == Phase.Flying && Server.CurrentTime - _thrownAt < TurnS;

    /// <summary>CamFollow's, each flying tick: true while the camera waits for his turn (TurnS).</summary>
    bool TurnTick()
    {
        if (_turnFrom is not { } from || _d.Me()?.PlayerPawn.Value is not { } pawn) return false;
        var t = Server.CurrentTime - _thrownAt;
        if (t < TurnS)
        {
            if (_d.Session is { Test: true } && Current is { } s && s.Label.EndsWith(TurnTest))   // the bot turns away, or holds its aim
                pawn.EyeAngles.Y = _turnTests % 2 == 1 && t >= TestTurnS ? from + 180f : from;   // (its own yaw comes back ~100° off)
            _turnMax = MathF.Max(_turnMax, Gap(pawn.EyeAngles.Y, from));
            if (_turnMax > AwayDeg) _tally!.NoTurn = false;
            return true;
        }
        if (!_turnSaid) _d.Console($"turned {_turnMax:0}° in {TurnS:0.0} s{(_turnMax > AwayDeg ? "" : $": turn more than {AwayDeg:0}° away after the release")}");
        _turnSaid = true;
        return false;
    }

    static float Gap(float a, float b) => MathF.Abs(((a - b) % 360f + 540f) % 360f - 180f);

    /// <summary>The row's "turn_away", "turned_deg", "turned"; a landed blinding flash counts toward its tag.</summary>
    Dictionary<string, object?> Turned(Dictionary<string, object?> row)
    {
        var tagged = _turnFrom != null;
        row["turn_away"] = tagged;
        row["turned_deg"] = tagged ? Math.Round(_turnMax) : null;
        row["turned"] = tagged ? _turnMax > AwayDeg : null;
        if (_blinded != null && row["nade"] as string == "flashbang" && row["landed"] is true && row["self_blind_s"] is double b && b > TagS
            && row["label"] is string l) _blinded[l] = _blinded.GetValueOrDefault(l) + 1;
        (_tally!.NoTurn, _turnFrom) = (false, null);
        return row;
    }
}
