// XhairReplay: the height band a rep is judged by and whether he kept it (moved out of
// XhairReplay.Judge.cs as is, for the 15000-byte file limit).
namespace XhairReplay;

public sealed partial class XhairReplay
{
    /// <summary>Height within the tolerance and his view within SideTol of the head sideways, or
    /// not judged (never seen past the grace, or off).</summary>
    bool HeightKept(Session session) => _heightOff is not { } h
        || ((session.HeightTol <= 0 || (Band(session) is var (lo, hi) && h >= lo && h <= hi)) && Math.Abs(_sideOff ?? 0) <= Aim.SideTol);

    /// <summary>This rep's height band, at the distance it was judged at.</summary>
    (float Lo, float Hi) Band(Session session) => Aim.Band(session.HeightTol, _ground, Current?.Me.Weapon ?? "");
}
