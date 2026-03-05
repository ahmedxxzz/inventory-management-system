import customtkinter as ctk
from controller.main_controller import MainController
from logger import get_logger

logger = get_logger(__name__)


def main():
    logger.info("Application starting...")
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    root = ctk.CTk()
    root.title("Elbahgy لادارة المخازن")
    root._state_before_windows_set_titlebar_color = "zoomed"

    app = MainController(root)
    logger.info("Entering main event loop.")
    root.mainloop()
    logger.info("Application closed.")


if __name__ == "__main__":
    main()
