import ctypes
import sys

from ticketdesk.config import AppConfig
from ticketdesk.database import Database
from ticketdesk.services import TicketDeskService
from ticketdesk.ui import TicketDeskApp


def _enable_windows_dpi_awareness() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def main() -> None:
    _enable_windows_dpi_awareness()
    config = AppConfig()
    db = Database(config.db_path)
    db.init_schema()
    db.seed_demo_data()

    service = TicketDeskService(db=db, config=config)
    app = TicketDeskApp(service=service)
    app.mainloop()


if __name__ == "__main__":
    main()
