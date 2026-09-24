from ssh_command_center.platforms import DEFAULT_DEVICE_TYPE, available_device_types


def test_working_generic_terminal_is_always_the_default() -> None:
    choices = available_device_types()
    assert DEFAULT_DEVICE_TYPE == "generic_termserver"
    assert choices[0] == DEFAULT_DEVICE_TYPE
    assert len(choices) == len(set(choices))

