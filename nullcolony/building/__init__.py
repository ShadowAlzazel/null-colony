"""Every building in the colony is one class: Building, with the traits it inherits.

A trait is a guideline: hotel (rooms, seats, chat), office (sealed, badges), exchange (an open board of
items), profile (who runs it and where their work is). A building follows the traits it inherits, and
says so when it checks in. A workshop, such as Fang and Fox, is Profile + Exchange. See docs/BUILDING.md.
"""

from nullcolony.building.base import Building
from nullcolony.building.profile import Profile

__all__ = ["Building", "Profile"]
