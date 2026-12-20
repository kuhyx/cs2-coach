"""kuhy's one-sentence HUD rule, told to every model that proposes or builds drill changes (the session
review's, round review's and weekly plan's prompts: coach.sessionreview, roundreview, reviewplan; and the
board task's rules, coach.ideas.HUD). It replaces the 2026-12-18 budget of "one instruction line and one
result line": the crosshair-height prefire drill's HUD still held lines of text, the trade drill's one big
sentence (DrillCore BigHud + OneSentence, idea 1797711430-3) is the model for every drill.
"""
from __future__ import annotations

SENTENCE = ("The HUD (kuhy, 2026-12-20: \"there should be at most one sentence at all times in ALL DRILLS EVERYWHERE, "
            "and the font size should be MUCH BIGGER, see how trade your mate managed that\"): every drill shows at "
            "most ONE short sentence on screen at any moment, big (DrillCore BigHud + OneSentence, as TradeDrill); a "
            "result is one word + one number. Anything new he must see REPLACES that sentence, never adds a line, "
            "flash or menu; the detail goes to his console (Drill.Console), the rows and the review.")
