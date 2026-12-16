import sys
import hashlib
from PySide6.QtCore import Qt, QRect, QTimer, QBuffer, QIODevice
from PySide6.QtWidgets import (QApplication, QPushButton, QSpinBox, QLabel,
    QHBoxLayout, QDialog, QVBoxLayout, QProgressBar, QMessageBox, QCheckBox, QSlider, QDialogButtonBox)
from PySide6.QtGui import QPainter, QColor, QPen
from studio import BatchStudio
from app import Selector

class AutoStudio(BatchStudio):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Book Capture Studio 0.4.1")
        self.region = None
        self.divider = 0.5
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
                owner.configure_divider(screen, self.snapshot)
            def keyPressEvent(self, event):
                if event.key() == Qt.Key.Key_Escape:
                    self.close()
                    owner.show()
        self.selector = RegionSelector(screen, lambda _: None)
        self.selector.show()
        self.selector.activateWindow()

    def configure_divider(self, screen, snapshot):
        if self.region is None or not self.split.isChecked():
            self.begin(screen)
            return
        r = self.region
        scale = snapshot.devicePixelRatio()
        crop = snapshot.copy(round(r.x()*scale), round(r.y()*scale),
                             round(r.width()*scale), round(r.height()*scale))
        dialog = QDialog(self)
        dialog.setWindowTitle("Ajustar divisor vertical")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Arraste a linha vermelha ou ajuste o controle abaixo."))
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(5, 95)
        slider.setValue(round(self.divider*100))
        class Preview(QLabel):
            def paintEvent(self, event):
                super().paintEvent(event)
                painter = QPainter(self)
                painter.setPen(QPen(QColor("#ef4444"), 2))
                x = round(self.width()*slider.value()/100)
                painter.drawLine(x, 0, x, self.height())
                painter.end()
            def mousePressEvent(self, event):
                self.adjust(event)
            def mouseMoveEvent(self, event):
                if event.buttons() & Qt.MouseButton.LeftButton:
                    self.adjust(event)
            def adjust(self, event):
                slider.setValue(round(event.position().x()*100/max(1,self.width())))
        preview = Preview()
        crop.setDevicePixelRatio(1)
        crop = crop.scaled(850, 500, Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
        preview.setPixmap(crop)
        preview.setFixedSize(crop.size())
        layout.addWidget(preview)
        layout.addWidget(slider)
        slider.valueChanged.connect(lambda _: preview.update())
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.divider = slider.value()/100
            QTimer.singleShot(400, lambda: self.begin(screen))
        else:
            self.show()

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
        self.hide_panel_for_capture = self.panel.frameGeometry().intersects(
            self.region.translated(screen.geometry().topLeft()))
        self.panel.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.capture_pending = False
        self.timer.start(self.interval.value()*1000)

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
            self.status.setText("Pausado")
        else:
            self.timer.start(self.interval.value()*1000)

    def tick(self):
        if self.capture_pending:
            return
        if self.hide_panel_for_capture:
            self.capture_pending = True
            self.panel.hide()
            QTimer.singleShot(250, self.capture_frame)
        else:
            self.capture_frame()

    def capture_frame(self):
        self.capture_pending = False
        if not self.timer.isActive():
            return
        r = self.region
        pix = self.screen.grabWindow(0, r.x(), r.y(), r.width(), r.height())
        if self.hide_panel_for_capture:
            self.panel.show()
        if pix.isNull():
            self.panel.close()
            return
        parts = [pix]
        if self.split.isChecked():
            mid = max(1, min(pix.width()-1, round(pix.width()*self.divider)))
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
