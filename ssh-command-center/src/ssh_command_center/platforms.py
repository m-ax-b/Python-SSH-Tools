from __future__ import annotations


DEFAULT_DEVICE_TYPE = "generic_termserver"
_FALLBACK_TYPES = (
    DEFAULT_DEVICE_TYPE,
    "cisco_ios",
    "cisco_xe",
    "cisco_wlc",
    "linux",
)


def available_device_types() -> tuple[str, ...]:
    """Return installed Netmiko SSH types with the team default first."""
    try:
        from netmiko.ssh_dispatcher import platforms_base
    except (ImportError, AttributeError):
        return _FALLBACK_TYPES

    installed = {
        platform
        for platform in platforms_base
        if platform and not platform.endswith(("_telnet", "_serial"))
    }
    installed.discard(DEFAULT_DEVICE_TYPE)
    return (DEFAULT_DEVICE_TYPE, *sorted(installed))

