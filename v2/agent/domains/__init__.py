from agent.domains import auto, electronics
from agent.domains.base import Dimension, DomainProfile, FieldSpec

PROFILES: dict[str, DomainProfile] = {
    electronics.PROFILE.key: electronics.PROFILE,
    auto.PROFILE.key: auto.PROFILE,
}


def get_profile(key: str | None) -> DomainProfile:
    return PROFILES.get((key or "").strip().lower(), electronics.PROFILE)


def profile_for_kind(kind: str) -> DomainProfile:
    for p in PROFILES.values():
        if kind in p.kinds:
            return p
    return electronics.PROFILE
