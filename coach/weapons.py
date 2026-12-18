"""Gun names: the demo parser's display names ('AK-47') and CS2 classnames ('weapon_ak47')."""
from __future__ import annotations

import re

# Display names (demoparser's active_weapon_name) -> CS2 classnames.
WEAPONS = {
    "AK-47": "ak47", "M4A4": "m4a1", "M4A1-S": "m4a1_silencer", "AWP": "awp", "SSG 08": "ssg08",
    "SG 553": "sg556", "AUG": "aug", "FAMAS": "famas", "Galil AR": "galilar", "G3SG1": "g3sg1",
    "SCAR-20": "scar20", "MP9": "mp9", "MAC-10": "mac10", "MP7": "mp7", "MP5-SD": "mp5sd",
    "UMP-45": "ump45", "P90": "p90", "PP-Bizon": "bizon", "Nova": "nova", "XM1014": "xm1014",
    "MAG-7": "mag7", "Sawed-Off": "sawedoff", "M249": "m249", "Negev": "negev",
    "Glock-18": "glock", "USP-S": "usp_silencer", "P2000": "hkp2000", "P250": "p250",
    "Five-SeveN": "fiveseven", "Tec-9": "tec9", "CZ75-Auto": "cz75a", "Desert Eagle": "deagle",
    "R8 Revolver": "revolver", "Dual Berettas": "elite", "Zeus x27": "taser",
}
_BY_KEY = {re.sub(r"[^a-z0-9]", "", k.lower()): v for k, v in WEAPONS.items()}
_CLASSES = set(WEAPONS.values())


def classname(name: str | None) -> str | None:
    """'AK-47' / 'ak47' / 'weapon_ak47' -> 'weapon_ak47'; None for knives, nades and unknowns."""
    if not name:
        return None
    n = name.strip()
    if n.lower().startswith("weapon_"):
        n = n[7:]
    if n.lower() in _CLASSES:
        return "weapon_" + n.lower()
    hit = _BY_KEY.get(re.sub(r"[^a-z0-9]", "", n.lower()))
    return "weapon_" + hit if hit else None
