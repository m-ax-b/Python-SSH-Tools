from ssh_command_center.ui import App


def test_main_window_builds() -> None:
    app = App()
    try:
        app.withdraw()
        app.update_idletasks()
        assert app.title() == "SSH Command Center"
        assert app.run_button.cget("state") == "normal"
        assert app.stop_button.cget("state") == "disabled"
        assert not hasattr(app, "json_output")
        assert not hasattr(app, "excel_output")
        assert not hasattr(app, "save_outputs")
    finally:
        app.destroy()
