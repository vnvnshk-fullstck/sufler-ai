import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QApplication

from app import icons
from app.controller import Controller


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SuflerAI.App")
        except Exception:
            pass
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("Sufler AI")
    app.setQuitOnLastWindowClosed(False)
    font = QFont()
    font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Inter", "Arial"])
    font.setPointSizeF(10)
    app.setFont(font)
    app.setWindowIcon(icons.QIcon(icons.asset_path("logo.png")))
    _ctl = Controller(app)  # noqa: F841 — держим ссылку
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
