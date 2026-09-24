from .ui_workflows import ActionMixin
from .ui_layout import LayoutApp


class App(ActionMixin, LayoutApp):
    pass


def main() -> None:
    app = App()
    app.mainloop()

