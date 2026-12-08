"""k-anonymity rules for public display and dataset releases.

Rule (see docs/threat-model.md):

* A district is shown on its own only when it has at least ``k`` distinct
  approved contributors.
* Otherwise its recordings are shown aggregated at province level
  ("somewhere in province X"), but only if the *province* has at least ``k``
  distinct approved contributors in total.
* Otherwise they stay hidden.

Dataset releases use the same rule: below-threshold districts are released
with the district field generalised to the province; hidden ones are left out
until the threshold is reached.

Pure functions only, no Django, so the rule is easy to read and test.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass

DISTRICT = "district"
PROVINCE = "province"
HIDDEN = "hidden"

DEFAULT_K = 3


@dataclass(frozen=True)
class Placement:
    """One approved contributor's location of speech."""

    contributor: Hashable
    province: Hashable
    district: Hashable | None  # None if the contributor gave no district


@dataclass(frozen=True)
class Disclosure:
    """Where a contributor's recordings may be shown."""

    level: str  # DISTRICT, PROVINCE or HIDDEN
    province: Hashable | None
    district: Hashable | None


def _validate_k(k: int) -> None:
    if k < 1:
        raise ValueError("k must be >= 1")


def district_counts(placements: Iterable[Placement]) -> dict[Hashable, int]:
    """Distinct contributors per district (district=None is not counted)."""
    seen: dict[Hashable, set[Hashable]] = defaultdict(set)
    for p in placements:
        if p.district is not None:
            seen[p.district].add(p.contributor)
    return {d: len(c) for d, c in seen.items()}


def province_counts(placements: Iterable[Placement]) -> dict[Hashable, int]:
    """Distinct contributors per province, including those without district."""
    seen: dict[Hashable, set[Hashable]] = defaultdict(set)
    for p in placements:
        seen[p.province].add(p.contributor)
    return {pr: len(c) for pr, c in seen.items()}


def public_districts(placements: Iterable[Placement], k: int = DEFAULT_K) -> set[Hashable]:
    """Districts that meet the threshold and may be shown individually."""
    _validate_k(k)
    return {d for d, n in district_counts(placements).items() if n >= k}


def disclose(
    placement: Placement,
    district_count: Mapping[Hashable, int],
    province_count: Mapping[Hashable, int],
    k: int = DEFAULT_K,
) -> Disclosure:
    """Decide the finest level at which ``placement`` may be disclosed."""
    _validate_k(k)
    if placement.district is not None and district_count.get(placement.district, 0) >= k:
        return Disclosure(DISTRICT, placement.province, placement.district)
    if province_count.get(placement.province, 0) >= k:
        return Disclosure(PROVINCE, placement.province, None)
    return Disclosure(HIDDEN, None, None)


def disclose_all(placements: Iterable[Placement], k: int = DEFAULT_K) -> dict[Hashable, Disclosure]:
    """Disclosure for every contributor in ``placements``.

    If the same contributor appears more than once, the last placement wins
    (a contributor has exactly one location of speech).
    """
    _validate_k(k)
    items = list(placements)
    dc = district_counts(items)
    pc = province_counts(items)
    return {p.contributor: disclose(p, dc, pc, k) for p in items}
