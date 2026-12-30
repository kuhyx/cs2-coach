// NadeDrill: cs2util's typos in lineup names, fixed (review 1797771266: his molotov HUD named the
// flash "Ramp Fash From T Ramp"). The book was fixed (coach.nadetypos, tools/lineups_import.py),
// and a lineup's label is built from its name, so his older rows carry the old label: where the
// plugin reads past sessions' rows by label (Bias.Row, Taught.Landed) it reads them through Fix,
// the same table as coach.nadetypos.TYPOS (tests/test_nadetypos.py pins it).
using System.Text.RegularExpressions;

namespace NadeDrill;

public static class Typos
{
    public static readonly Dictionary<string, string> Table = new()
    {
        ["Fash"] = "Flash", ["Smipers"] = "Snipers", ["Tt"] = "T", ["Molotoc"] = "Molotov", ["Molotove"] = "Molotov",
        ["Moloto"] = "Molotov", ["nomal"] = "normal", ["Ccutoff"] = "Cutoff", ["Rretake"] = "Retake", ["Somke"] = "Smoke",
        ["Boilier"] = "Boiler", ["Bnana"] = "Banana", ["Haff"] = "Half", ["Umderpass"] = "Underpass", ["UnderPass"] = "Underpass",
        ["Sapwn"] = "Spawn", ["Lvy"] = "Ivy", ["Conncetor"] = "Connector", ["Bomp"] = "Bomb", ["Troof"] = "T Roof",
    };

    /// <summary>A lineup whose label changed with its "how" (coach.nadetypos.RELABELLED).</summary>
    public static readonly Dictionary<string, string> Relabelled = new()
    {
        ["T CT Spawn Smoke From Tetris (jumpthrow)"] = "T CT Spawn Smoke From Tetris (stand still, left click)",
    };

    static readonly Regex Word = new($@"\b({string.Join('|', Table.Keys)})\b");

    /// <summary>`text` with every whole-word typo fixed: "T Ramp Fash From T Ramp (...)" -> "T Ramp Flash From T Ramp (...)".</summary>
    public static string? Fix(string? text) => text == null ? null : Word.Replace(Relabelled.GetValueOrDefault(text, text), m => Table[m.Groups[1].Value]);
}
