import sys
import hashlib
from PySide6.QtCore import Qt, QRect, QTimer, QBuffer, QIODevice
from PySide6.QtWidgets import (QApplication, QPushButton, QSpinBox, QLabel,
    QHBoxLayout, QDialog, QVBoxLayout, QProgressBar, QMessageBox, QCheckBox)
from studio import BatchStudio
from app import Selector

class AutoStudio(BatchStudio):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Book Capture Studio 0.3")
        self.region = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.limit = QSpinBox()
        self.limit.setRange(1, 1000)
        self.limit.setValue(113)
        self.interval = QSpinBox()
        self.interval.setRange(1, 60)
        self.interval.setValue(3)
        self.authorized = QCheckBox("Tenho autorização para reproduzir este conteúdo")
        row = QHBoxLayout()
        for widget in [QLabel("Capturas"), self.limit, QLabel("Intervalo (s)"), self.interval]:
            row.addWidget(widget)
        start = QPushButton("Captura sequencial")
        start.clicked.connect(self.start)
        row.addWidget(start)
        self.layout().addLayout(row)
        self.layout().addWidget(self.authorized)

    def start(self):
        if not self.authorized.isChecked():
            QMessageBox.information(self, "Autorização", "Confirme a autorização antes de iniciar.")
            return
        self.hide()
        QTimer.singleShot(400, self.choose)

    def choose(self):
        screen = QApplication.primaryScreen()
        owner = self
        class RegionSelector(Selector):
            def mouseReleaseEvent(self, event):
                if self.origin is None:
                    return
                rect = self.band.geometry().intersected(self.rect())
                owner.region = QRect(rect) if rect.width() > 5 and rect.height() > 5 else None
                self.close()
                owner.begin(screen)
            def keyPressEvent(self, event):
                if event.key() == Qt.Key.Key_Escape:
                    self.close()
                    owner.show()
        self.selector = RegionSelector(screen, lambda _: None)
        self.selector.show()
        self.selector.activateWindow()

    def begin(self, screen):
        if self.region is None:
            self.show()
            return
        self.screen = screen
        self.attempts = 0
        self.maximum = self.limit.value()
        self.seen = set()
        self.panel = QDialog()
        self.panel.setWindowTitle("Captura sequencial")
        self.panel.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        layout = QVBoxLayout(self.panel)
        layout.addWidget(QLabel("Avance no documento autorizado entre capturas."))
        self.bar = QProgressBar()
        self.bar.setRange(0, self.maximum)
        layout.addWidget(self.bar)
        self.status = QLabel("Aguardando captura")
        layout.addWidget(self.status)
        pause = QPushButton("Pausar / retomar")
        pause.clicked.connect(self.toggle)
        stop = QPushButton("Finalizar")
        stop.clicked.connect(self.panel.close)
        layout.addWidget(pause)
        layout.addWidget(stop)
        self.panel.finished.connect(self.finish)
        self.panel.show()
        self.panel.move(screen.geometry().topLeft())
        if self.panel.geometry().intersects(self.region.translated(screen.geometry().topLeft())):
            self.panel.move(screen.geometry().bottomRight() - self.panel.rect().bottomRight())
        if self.panel.geometry().intersects(self.region.translated(screen.geometry().topLeft())):
            self.panel.close()
            QMessageBox.warning(self, "Região", "Deixe espaço fora da região para o painel de controle.")
            return
        self.timer.start(self.interval.value()*1000)

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
            self.status.setText("Pausado")
        else:
            self.timer.start(self.interval.value()*1000)

    def tick(self):
        r = self.region
        pix = self.screen.grabWindow(0, r.x(), r.y(), r.width(), r.height())
        if pix.isNull():
            self.panel.close()
            return
        parts = [pix]
        if self.split.isChecked():
            mid = pix.width()//2
            parts = [pix.copy(0,0,mid,pix.height()), pix.copy(mid,0,pix.width()-mid,pix.height())]
        for part in parts:
            buf = QBuffer()
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            part.save(buf, "PNG")
            key = hashlib.sha256(bytes(buf.data())).digest()
            if not self.dedup.isChecked() or key not in self.seen:
                self.pages.append(part)
                self.seen.add(key)
        self.attempts += 1
        self.bar.setValue(self.attempts)
        self.status.setText(f"{len(self.pages)} páginas armazenadas")
        if self.attempts >= self.maximum:
            self.panel.close()

    def finish(self, *_):
        self.timer.stop()
        self.show()
        self.refresh(len(self.pages)-1)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = AutoStudio()
    window.show()
    sys.exit(app.exec())
