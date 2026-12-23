// XhairReplay: the rep's clock starts with his gun out (session review idea 1797519772-3: on the
// CZ spots 4 and 7 react_s was 1.35-1.90 s against a trigger of about 0.005 s; the gap was the
// draw, not his reaction). A rep starts in Phase.Draw: placed at the spot with the match's gun
// given, frozen. Once the gun is out (in his hands, not the knife, able to fire, and no sooner
// than DrawMinS after the equip, as the `use` goes out 0.1 s in) he is put back on the match's
// start view (he may have looked around meanwhile), the bot back on his, he is unfrozen and the
// clock starts (_repStart, _gunAt). No gun by DrawCapS: the clock starts anyway, traced. The row
// says "draw_s", the seconds the draw took.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    const float DrawMinS = 0.25f;  // no gun counts as out sooner after the equip
    const float DrawCapS = 4f;     // no gun out by then: the clock starts anyway

    float _drawFrom;               // when the rep's draw began
    float? _gunAt, _drawS;         // when his gun could fire as the clock started; the draw's seconds

    /// <summary>The rep's draw: he stands frozen at the spot until his gun is out.</summary>
    void BeginDraw(CCSPlayerController me)
    {
        Game.Freeze(me, true);
        _drawFrom = Server.CurrentTime;
        _gunAt = _drawS = null;
        _phase = Phase.Draw;
    }

    /// <summary>A tick of the draw: once his gun is out (or DrawCapS passed), back on the match's
    /// start views, unfrozen, and the rep's clock starts.</summary>
    void Drawing(CCSPlayerController me, Spot s)
    {
        if (!me.PawnIsAlive)
        {
            Restart(skip: false);
            return;
        }
        var now = Server.CurrentTime;
        var waited = now - _drawFrom;
        var drawn = GunOut(me);
        if (waited < DrawMinS || (!drawn && waited < DrawCapS)) return;
        if (!drawn) _d.Trace($"no gun out after {DrawCapS}s: the clock starts anyway");
        if (PlaceWait(me, s, now)) return;  // a place rep: his crosshair in the band first (XhairReplay.Place.cs)
        ScopeIn(me, s);  // XhairReplay.Scope.cs: an AWP or Scout rep starts scoped
        Game.Freeze(me, false);
        if (!_place) Game.Place(me, s.Me);  // a place rep keeps the view he placed
        if (_d.Bot() is { } bot) Game.Place(bot, BotSide(s));
        _repStart = now;
        _gunAt = GunReady();
        _drawS = _place ? _placeFrom - _drawFrom : waited;
        _d.Trace($"gun out after {waited:0.00}s: the clock starts");
        _phase = Phase.Hold;
        Hint(s);  // a hinted rep's head-height line (XhairReplay.Hint.cs)
    }

    /// <summary>His gun is in his hands and can fire: not the knife, its next attack tick passed.
    /// (DesignerName can't tell the match's gun: an M4A1-S, USP-S or CZ may read m4a1, hkp2000 or p250.)</summary>
    static bool GunOut(CCSPlayerController me) =>
        me.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value is { } w
        && !w.DesignerName.Contains("knife") && w.NextPrimaryAttackTick <= Server.TickCount;

    /// <summary>Unfrozen if the draw is cut short (a restart or an unload).</summary>
    void Thaw()
    {
        if (_phase == Phase.Draw && _d.Me() is { } me) Game.Freeze(me, false);
        TestWalk();  // XhairReplay.Fight.cs
    }
}
