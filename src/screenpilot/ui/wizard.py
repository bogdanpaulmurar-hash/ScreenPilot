"""First-run wizard: welcome, language, shortcuts, how it works."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QVBoxLayout, QWizard, QWizardPage

from screenpilot.ui.controller import AppController
from screenpilot.ui.qt_helpers import Retranslator, app_icon
from screenpilot.ui.widgets import Card, HeroIcon, label

SHOWN_SHORTCUTS = ("capture.region", "capture.window", "capture.fullscreen", "capture.all_monitors", "capture.delayed", "capture.scrolling")


class FirstRunWizard(QWizard):
    def __init__(self, controller: AppController) -> None:
        super().__init__(None)
        self.controller = controller
        self.app = controller.app
        self.t = self.app.translator.t
        self.rt = rt = Retranslator(self.app.translator)
        self.destroyed.connect(lambda *_: rt.dispose())
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowIcon(app_icon())
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setMinimumSize(600, 500)
        rt.bind(self.setWindowTitle, "wizard.title")
        for button, key in (
            (QWizard.WizardButton.NextButton, "wizard.next"),
            (QWizard.WizardButton.BackButton, "wizard.back"),
            (QWizard.WizardButton.FinishButton, "wizard.finish"),
            (QWizard.WizardButton.CancelButton, "wizard.cancel"),
        ):
            rt.bind(lambda text, b=button: self.setButtonText(b, text), key)

        self.addPage(self._text_page("wizard.welcome.title", "wizard.welcome.body", "logo"))
        self.addPage(self._language_page())
        self.addPage(self._shortcuts_page())
        self.addPage(self._text_page("wizard.workflow.title", "wizard.workflow.body", "check", hotkey=True))
        self.finished.connect(self._done)

    def _region_hotkey(self) -> dict:
        return {"hotkey": str(self.app.hotkeys.binding("capture.region") or "—")}

    def _page(self, title_key: str, icon_name: str) -> tuple[QWizardPage, QVBoxLayout]:
        """An empty page: large icon, title, room for the content below."""
        page = QWizardPage()
        self.rt.bind(page.setAccessibleName, title_key)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 12)
        layout.setSpacing(14)
        layout.addWidget(HeroIcon(icon_name))
        title = label(role="display", wrap=True)
        self.rt.bind(title.setText, title_key)
        layout.addWidget(title)
        return page, layout

    def _body(self, key: str, hotkey: bool = False) -> QLabel:
        body = label(role="secondary", wrap=True)
        body.setTextFormat(Qt.TextFormat.PlainText)
        self.rt.bind(body.setText, key, params_fn=self._region_hotkey if hotkey else None)
        return body

    def _text_page(self, title_key: str, body_key: str, icon_name: str, hotkey: bool = False) -> QWizardPage:
        page, layout = self._page(title_key, icon_name)
        layout.addWidget(self._body(body_key, hotkey))
        layout.addStretch(1)
        return page

    def _language_page(self) -> QWizardPage:
        page, layout = self._page("wizard.language.title", "language")
        layout.addWidget(self._body("wizard.language.body"))
        combo = QComboBox()
        combo.setMaximumWidth(280)
        for code, name in self.app.translator.available_languages().items():
            combo.addItem(name, code)
        combo.setCurrentIndex(max(0, combo.findData(self.app.translator.language)))
        combo.currentIndexChanged.connect(lambda _i: self.app.settings.set("general.language", combo.currentData()))
        layout.addWidget(combo)
        layout.addStretch(1)
        self.language_combo = combo
        return page

    def _shortcuts_page(self) -> QWizardPage:
        page, layout = self._page("wizard.hotkeys.title", "keyboard")
        layout.addWidget(self._body("wizard.hotkeys.body"))
        card = Card(padding=14, spacing=8)
        for action in SHOWN_SHORTCUTS:
            row = QHBoxLayout()
            name = label()
            self.rt.bind(name.setText, f"action.{action}")
            row.addWidget(name, 1)
            row.addWidget(label(str(self.app.hotkeys.binding(action) or "—"), "kbd"))
            card.body.addLayout(row)
        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _done(self, _result: int) -> None:
        self.app.settings.set("general.first_run_completed", True)
        try:
            self.app.settings.save()
        except OSError:
            pass
        self.controller.show_hub()
