from PyQt6.QtWebEngineCore import QWebEnginePage


class WebPage(QWebEnginePage):

    def javaScriptConsoleMessage(
        self,
        level,
        message,
        lineNumber,
        sourceID
    ):
        print(f"JS [{lineNumber}] {message}")