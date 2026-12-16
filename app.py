import sys
from io import BytesIO
from PySide6.QtCore import Qt, QRect, QTimer, QBuffer, QIODevice
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QListWidget, QListWidgetItem, QFileDialog,
    QMessageBox, QRubberBand)
from PIL import Image

class Selector(QWidget):
    def __init__(self, screen, callback):
        super().__init__()
        self.callback = callback
        self.screen_ref = screen
        self.snapshot = screen.grabWindow(0)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setGeometry(screen.geometry())
        self.label = QLabel(self)
        self.label.setGeometry(self.rect())
        self.label.setPixmap(self.snapshot)
        self.label.setScaledContents(True)
        self.band = QRubberBand(QRubberBand.Shape.Rectangle, self)
        self.origin = None
        self.setCursor(Qt.CursorShape.CrossCursor)
    def mousePressEvent(self, event):
        self.origin = event.position().toPoint()
        self.band.setGeometry(QRect(self.origin, self.origin))
        self.band.show()
    def mouseMoveEvent(self, event):
        if self.origin is not None:
            self.band.setGeometry(QRect(self.origin, event.position().toPoint()).normalized())
    def mouseReleaseEvent(self, event):
        if self.origin is None:
            return
        rect = self.band.geometry().intersected(self.rect())
        scale = self.snapshot.devicePixelRatio()
        crop = self.snapshot.copy(QRect(round(rect.x()*scale), round(rect.y()*scale),
            round(rect.width()*scale), round(rect.height()*scale))) if rect.width()>5 and rect.height()>5 else None
        self.close()
        self.callback(crop)
    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            self.callback(None)

class Studio(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Book Capture Studio")
        self.resize(900, 600)
        self.pages = []
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Book Capture Studio | Captura manual"))
        layout.addWidget(QLabel("Use apenas conteúdo próprio, público ou autorizado."))
        body = QHBoxLayout()
        self.items = QListWidget()
        self.preview = QLabel("Nenhuma página capturada")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(420, 320)
        body.addWidget(self.items, 1)
        body.addWidget(self.preview, 3)
        layout.addLayout(body)
        buttons = QHBoxLayout()
        for label, action in [("Capturar região", self.capture), ("Excluir", self.remove),
                              ("Subir", lambda: self.move(-1)), ("Descer", lambda: self.move(1)),
                              ("Exportar PDF", self.export)]:
            button = QPushButton(label)
            button.clicked.connect(action)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.items.currentRowChanged.connect(self.show_page)
    def capture(self):
        self.hide()
        QTimer.singleShot(350, self.select)
    def select(self):
        self.selector = Selector(QApplication.primaryScreen(), self.receive)
        self.selector.show()
        self.selector.activateWindow()
    def receive(self, pixmap):
        self.show()
        if pixmap is not None and not pixmap.isNull():
            self.pages.append(pixmap)
            self.refresh(len(self.pages)-1)
    def refresh(self, index):
        self.items.clear()
        for i, page in enumerate(self.pages):
            self.items.addItem(QListWidgetItem(QIcon(page), f"Página {i+1}"))
        self.items.setCurrentRow(index)
        self.show_page(index)
    def show_page(self, index):
        if 0 <= index < len(self.pages):
            self.preview.setPixmap(self.pages[index].scaled(self.preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            self.preview.clear()
            self.preview.setText("Nenhuma página capturada")
    def remove(self):
        i = self.items.currentRow()
        if 0 <= i < len(self.pages):
            self.pages.pop(i)
            self.refresh(min(i, len(self.pages)-1))
    def move(self, delta):
        i = self.items.currentRow()
        j = i + delta
        if 0 <= i < len(self.pages) and 0 <= j < len(self.pages):
            self.pages[i], self.pages[j] = self.pages[j], self.pages[i]
            self.refresh(j)
    def export(self):
        if not self.pages:
            QMessageBox.information(self, "PDF", "Capture pelo menos uma página.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Salvar PDF", "livro.pdf", "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        try:
            images = []
            for page in self.pages:
                buffer = QBuffer()
                buffer.open(QIODevice.OpenModeFlag.WriteOnly)
                page.save(buffer, "PNG")
                with Image.open(BytesIO(bytes(buffer.data()))) as image:
                    images.append(image.convert("RGB"))
            images[0].save(path, save_all=True, append_images=images[1:], resolution=150)
            QMessageBox.information(self, "PDF", "Arquivo salvo.")
        except Exception as error:
            QMessageBox.critical(self, "Erro", str(error))

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Studio()
    window.show()
    sys.exit(app.exec())
