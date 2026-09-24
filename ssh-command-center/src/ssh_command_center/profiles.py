from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CollectionProfile:
    id: str
    label: str
    commands: tuple[str, ...]
    description: str


PROFILES = (
    CollectionProfile(
        id="adhoc",
        label="Ad hoc commands",
        commands=(),
        description="User-defined commands with raw and machine-readable execution output.",
    ),
    CollectionProfile(
        id="cisco_roomos_fleet_snapshot",
        label="Cisco RoomOS — fleet snapshot",
        commands=(
            "xconfig",
            "xstatus",
            "xCommand Macros Runtime Status",
            "xCommand Macros Macro Get Content: False",
            "xCommand UserInterface Extensions List",
        ),
        description="Collects RoomOS configuration, status, macro state, and UI extension inventory.",
    ),
    CollectionProfile(
        id="poly_fleet_snapshot",
        label="Poly TelePresence — fleet snapshot",
        commands=("exportprofile",),
        description="Captures the current Poly configuration as a fleet snapshot.",
    ),
    CollectionProfile(
        id="cisco_ucs_cimc_fleet_snapshot",
        label="Cisco UCS CIMC — fleet snapshot",
        commands=(
            "show version",
            "show chassis detail",
            "show fault detail",
            "scope chassis",
            "show cpu detail",
            "show dimm detail",
            "show hdd detail",
            "show psu detail",
            "top",
            "scope cimc",
            "show firmware detail",
            "show network detail",
            "top",
            "scope sensor",
            "show temperature",
            "show fan",
            "show psu-redundancy",
            "top",
        ),
        description="Collects read-only UCS C-Series CIMC inventory, firmware, fault, and sensor data.",
    ),
    CollectionProfile(
        id="cisco_ios_identity",
        label="Cisco IOS — fleet snapshot",
        commands=("show version", "show inventory", "show ip interface brief"),
        description="Raw Cisco IOS identity and interface collection.",
    ),
    CollectionProfile(
        id="cisco_ios_backup",
        label="Cisco IOS — running-config capture",
        commands=("terminal length 0", "show running-config"),
        description="Captures the current running configuration without claiming a restore-ready backup.",
    ),
)

_BY_ID = {profile.id: profile for profile in PROFILES}
_BY_LABEL = {profile.label: profile for profile in PROFILES}


def profile_by_id(profile_id: str) -> CollectionProfile:
    return _BY_ID[profile_id]


def profile_by_label(label: str) -> CollectionProfile:
    return _BY_LABEL[label]


def profile_labels() -> tuple[str, ...]:
    return tuple(profile.label for profile in PROFILES)
