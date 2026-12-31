"""The sound for critical incidents."""

from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import QApplication

try:
    from PyQt6.QtMultimedia import QMediaDevices, QSoundEffect
except ImportError:
    # Some Linux computers lack the libraries for sound
    QSoundEffect = None

SOUND = Path(__file__).resolve().parents[1] / "sounds" / "alarm.wav"


class Alarm:
    """Repeats until it is stopped."""

    def __init__(self):
        self.is_on = False
        self.effect = None

        if QSoundEffect:
            self.effect = QSoundEffect()
            self.effect.setSource(QUrl.fromLocalFile(str(SOUND)))

    def can_be_heard(self):
        """False when this computer has no speakers. Cannot tell if it is muted."""

        return bool(
            self.effect
            and self.effect.status() != QSoundEffect.Status.Error
            and QMediaDevices.audioOutputs()
        )

    def play(self, times):
        if self.can_be_heard():
            # Speakers may have been plugged in since the console started
            self.effect.setAudioDevice(QMediaDevices.defaultAudioOutput())
            self.effect.setLoopCount(times)
            self.effect.play()
        else:
            QApplication.beep()

    def start(self):
        if not self.is_on:
            self.is_on = True
            self.play(QSoundEffect.Loop.Infinite.value if QSoundEffect else 1)

    def stop(self):
        self.is_on = False

        if self.effect:
            self.effect.stop()

    def test(self):
        """Play it once, unless it is needed right now."""

        if not self.is_on:
            self.play(1)
