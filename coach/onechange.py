"""One drill change a review, at most, and none by default: told to the session review, the round review and the weekly
plan (coach.sessionreview, roundreview, reviewplan), and cut to in code (one()).

kuhy, 2027-01-02: "claude analysis got a bit too creative with analyiing those drills... it should AT MOST fix ONE THING
based on analysis and it shoudl be very criticla of not coming up with stupid ideas that are just annoying". The day's
case: two enemies on a spot, and shooting the other one first was "WRONG", a loss.
"""
from __future__ import annotations

RULE = ("drill_changes, over anything said above (kuhy, 2027-01-02: \"AT MOST fix ONE THING ... very critical of not coming "
        "up with stupid ideas that are just annoying\"): AT MOST ONE, and an empty list is the normal answer. Only if "
        "several reps or rounds show the fault, it would help him win real matches and not annoy him. Never a new way to "
        "lose a rep or not count a win, a penalty for what is right in a real match (shooting the enemy in front of him), a "
        "weaker enemy, a tighter limit or more text on screen. Loosening a rule that annoys him beats adding one.")


def one(new: list[dict]) -> list[dict]:
    """The first of a review's new drill changes, if any."""
    return new[:1]
