// NadeDrill: the bias line from the throw's own grenade type (review 1797771266: his molotov
// throws showed the flash line "Ramp Fash From T Ramp + 3 more: 8 misses LOW" for 8 throws, and
// his own molly misses, 2.3° low on Close & Fence and Goose, were never named). Each blind throw
// keeps its class (Blind.Cls, from the row's "nade": smoke, flash, molotov with incgrenade, he).
// Bias.Line runs over the throws of the spot's class alone; when that class has fewer than
// Bias.Min small misses it runs over the other classes' throws, and a line from them says so:
// "From your FLASHES: Ramp Flash From T Ramp + 3 more: 8 misses LOW (avg 2°): check the height
// anchor" (the classes its counted misses came from, the most first). It still replaces the
// technique line (the HUD budget: no new line). coach.nadebiasclass does the same.
namespace NadeDrill;

public static class BiasClass
{
    static readonly Dictionary<string, string> Plural = new()
    {
        ["smoke"] = "SMOKES", ["flash"] = "FLASHES", ["molotov"] = "MOLOTOVS", ["he"] = "HE GRENADES",
    };

    /// <summary>The class of a row's "nade": "smoke", "flash", "molotov" (an incgrenade too), "he"; else null.</summary>
    public static string? Of(string? nade) => nade switch
    {
        "smokegrenade" => "smoke",
        "flashbang" => "flash",
        "molotov" or "incgrenade" => "molotov",
        "hegrenade" => "he",
        _ => null,
    };

    /// <summary>Bias.Line over `throws` of class `cls`; with fewer than Bias.Min small misses of it,
    /// the other classes' line, "From your FLASHES: ..." before it; else null.</summary>
    public static string? Line(IReadOnlyList<Blind> throws, double now, string? cls)
    {
        var own = throws.Where(b => b.Cls == cls).ToList();
        if (own.Count(b => b.Small) >= Bias.Min) return Bias.Line(own, now);
        var other = throws.Where(b => b.Cls != cls).ToList();
        if (Bias.Line(other, now) is not { } line) return null;
        var from = other.Where(b => b.Small).TakeLast(Bias.Last).GroupBy(b => b.Cls)
            .OrderByDescending(g => g.Count()).Select(g => g.Key is { } k ? Plural[k] : "OTHER NADES");
        return $"From your {string.Join(" and ", from)}: {line}";
    }
}
