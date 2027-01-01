// PeekReplay: where his first bullet went at long range (idea 1797684756-3, review 1797684756: on spot 7, about
// 1400 u, the bursts missed (spray_miss twice, 26 damage once) and he never learned where the first bullet went;
// ports the strafe drill's first bullet at long range, idea 1797518682-4, which only names the hitgroup).
// His first shot of a rep, from FirstOffLong (1200 u; a rifle's from 400 u, PeekReplay.Early.cs; the self-test: from any distance) away: the bot's head
// and his eye are kept at the shot, and the bullet's first impact (bullet_impact, the same tick, spread and
// recoil in it) gives the line the bullet flew. Where that line passed the head, at the head's range: "first_off"
// [up, left] in units (+ up: over the head, + left: left of it), "first_dist" (eye to head; on every rep with a
// shot, near ones too) and "first_avg" [up, left, reps]: the spot's mean over this session and map so far.
// HUD budget: no new line. After a rep with no hit at all ("lost", "spray_miss", "timeout_missed"), the existing
// headline carries it: "LOST, first bullet 9 u HIGH, 4 u LEFT". It wins over idea 1797684198-3's height bias
// (PeekReplay.Bias.cs) when both apply: it is this rep's own bullet, in both directions, at the range where
// that bias (his crosshair at first sight, before he aimed) is a degree of 25 u; the bias stays in the rows.
// The one big word and number takes the bigger of the two errors, never the height alone (idea 1798832836-5: a
// bullet 0.2 u low and 12.8 u right of the head read "LOW 0"): "RIGHT 13"; both under half a unit: the spot's count.
using System.Numerics;
using System.Text.Json;
using CounterStrikeSharp.API.Core;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float EyeZ = 64f;            // eye over the feet, without a view offset (XhairReplay/Sight.cs HeadZ)
    const float FirstOffLong = 1200f;  // a first shot from this far or more is traced
    bool _firstImpactReg, _firstFired;
    (Vector3 Eye, Vector3 Head)? _firstPend;  // his first shot's eye and the bot's head, waiting for the impact
    double? _firstDist;
    double[]? _firstOff;
    (double Up, double Left, int N)? _firstAvg;
    Dictionary<string, (double Up, double Left, int N)>? _firstSum;
    string? _firstKey;

    /// <summary>Where a bullet that flew from eye through hit passed the head: (up, left) in units, at the head's range.</summary>
    public static (double Up, double Left)? Pass(Vector3 eye, Vector3 hit, Vector3 head)
    {
        var d = hit - eye;
        var to = head - eye;
        var flat = MathF.Sqrt(to.X * to.X + to.Y * to.Y);
        if (d.LengthSquared() < 1 || flat < 1) return null;
        var p = eye + Vector3.Normalize(d) * Vector3.Dot(to, Vector3.Normalize(d)) - head;
        return (p.Z, (-to.Y * p.X + to.X * p.Y) / flat);  // Source: left of (dx, dy) is (-dy, dx)
    }

    /// <summary>Each rep's start (ResetSight): the hook, and the spot sums of the session once per session and map.</summary>
    void FirstOffStart()
    {
        if (!_firstImpactReg) RegisterEventHandler<EventBulletImpact>(OnFirstImpact);
        _firstImpactReg = true;
        _firstFired = false;
        _firstPend = null;
        _firstDist = null;
        _firstOff = null;
        if (_d.Session is not { } s || _firstKey == s.Id + "|" + s.Map) return;
        _firstKey = s.Id + "|" + s.Map;
        _firstSum = new();
        foreach (var line in ReadRows())
            try
            {
                var r = JsonDocument.Parse(line).RootElement;
                if (Str(r, "session") == s.Id && Str(r, "map") == s.Map && Str(r, "result") is { } res && !NoTry(res) && Str(r, "first_target") != "other" && r.TryGetProperty("first_off", out var o) && o.ValueKind == JsonValueKind.Array && o.GetArrayLength() == 2)
                    FirstAdd(Str(r, "label") ?? "", o[0].GetDouble(), o[1].GetDouble());
            }
            catch (JsonException) { }  // a torn line
    }

    void FirstAdd(string label, double up, double left)
    {
        var (u, l, n) = _firstSum!.GetValueOrDefault(label);
        _firstSum![label] = (u + up, l + left, n + 1);
    }

    /// <summary>His shot (FirstShot, every shot): the first of the rep keeps its eye and the bot's head.</summary>
    void FirstOffShot(CCSPlayerController me)
    {
        KillerwardShot(me, CounterStrikeSharp.API.Server.CurrentTime);  // AtKiller.cs
        if (_firstFired || me.PlayerPawn.Value is not { AbsOrigin: { } o } mp || _d.Bot()?.PlayerPawn.Value is not { AbsOrigin: { } b } bp) return;
        _firstFired = true;
        var eye = new Vector3(o.X, o.Y, o.Z + (mp.ViewOffset?.Z is > 0 and var ez ? ez : EyeZ));
        var head = new Vector3(b.X, b.Y, b.Z + (bp.ViewOffset?.Z is > 0 and var hz ? hz : EyeZ));
        _firstDist = Vector3.Distance(eye, head);
        if (_firstDist >= FirstOffFrom()) _firstPend = (eye, head);
    }

    HookResult OnFirstImpact(EventBulletImpact e, GameEventInfo info)
    {
        if (_firstPend is not { } p || !_d.IsMe(e.Userid)) return HookResult.Continue;
        _firstPend = null;  // the first impact of the first bullet (one through the bot hits the wall too: the same line)
        if (Pass(p.Eye, new Vector3(e.X, e.Y, e.Z), p.Head) is not { } off) return HookResult.Continue;
        _firstOff = new[] { Math.Round(off.Up, 1), Math.Round(off.Left, 1) };
        return HookResult.Continue;
    }

    /// <summary>The rep's row fields (SightRow): this rep folded into its spot's mean.</summary>
    Dictionary<string, object?> FirstOffRow(string label, string result)
    {
        var mine = OnKiller ? null : _firstOff;  // a bullet at the other enemy: no first_off (AtKiller.cs)
        if (_firstSum != null && !NoTry(result) && mine is { } o) FirstAdd(label, o[0], o[1]);
        _firstAvg = _firstSum != null && _firstSum.TryGetValue(label, out var t) && mine != null ? (Math.Round(t.Up / t.N, 1), Math.Round(t.Left / t.N, 1), t.N) : null;
        return new()
        {
            ["first_dist"] = _firstDist is { } d ? Math.Round(d, 0) : null, ["first_off"] = mine,
            ["first_avg"] = _firstAvg is { } a ? new[] { a.Up, a.Left, a.N } : null,
        };
    }

    /// <summary>BigWord: the first bullet's bigger error as the one word and number (a tie: the height), null for
    /// another headline or an error that reads 0.</summary>
    string? FirstOffWord(string told)
    {
        if (!told.Contains("first bullet") || _firstOff is not { } o) return null;
        var side = Math.Abs(o[1]) > Math.Abs(o[0]);
        var size = $"{Math.Abs(side ? o[1] : o[0]):0}";
        return size == "0" ? null : $"{(side ? o[1] >= 0 ? "LEFT" : "RIGHT" : o[0] >= 0 ? "HIGH" : "LOW")} {size}";
    }

    /// <summary>The headline of a rep with no hit at all (Told), once the first bullet is traced.</summary>
    string? FirstOffTold(string result)
    {
        if (_myHits > 0 || OnKiller || _firstOff is not { } o) return null;
        var word = result switch { "lost" => "LOST", SprayMiss => "BURST MISSED", "timeout_missed" => "TIME", _ => null };
        return word == null ? null : $"{word}, first bullet {Math.Abs(o[0]):0} u {(o[0] >= 0 ? "HIGH" : "LOW")}, {Math.Abs(o[1]):0} u {(o[1] >= 0 ? "LEFT" : "RIGHT")}";
    }
}
