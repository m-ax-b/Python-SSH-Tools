def test_public_ui_entry_point_resolves_to_complete_app() -> None:
    from ssh_command_center.ui import App, main

    assert callable(main)
    for method in ("_start", "_stop", "_export", "_drain_events"):
        assert hasattr(App, method)

