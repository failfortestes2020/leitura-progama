import sys
import hashlib
import re
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QPushButton, QFileDialog,
    QCheckBox, QProgressDialog, QMessageBox, QHBoxLayout, QLabel)
from app import Studio

class BatchStudio(Studio):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Book Capture Studio 0.2")
        self.setStyleSheet("""
            QWidget { background: #191c23; color: #e5e7eb; font-size: 14px; }
            QPushButton { background: #303747; border: 1px solid #495266;
                border-radius: 6px; padding: 10px; }
            QPushButton:hover { background: #42516a; }
            QListWidget { background: #222733; border: 1px solid #495266; }
        """)
        controls = QHBoxLayout()
        self.split = QCheckBox("Separar duas colunas")
        self.dedup = QCheckBox("Ignorar imagens idênticas")
        self.dedup.setChecked(True)
        button = QPushButton("Importar imagens em lote")
        button.clicked.connect(self.import_batch)
        controls.addWidget(button)
        controls.addWidget(self.split)
        controls.addWidget(self.dedup)
        self.layout().insertLayout(2, controls)
        self.count = QLabel("0 páginas")
        self.layout().addWidget(self.count)

    def refresh(self, index):
        super().refresh(index)
        self.count.setText(f"{len(self.pages)} páginas")

    def import_batch(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Selecionar imagens autorizadas",
            "", "Imagens (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not paths:
            return
        def natural(path):
            return [(0, int(x)) if x.isdigit() else (1, x.lower())
                    for x in re.split(r"(\d+)", Path(path).name)]
        paths.sort(key=natural)
        progress = QProgressDialog("Processando imagens...", "Cancelar", 0, len(paths), self)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        seen = set()
        errors = []
        from PySide6.QtCore import QBuffer, QIODevice
        def digest(pix):
            buf = QBuffer()
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            pix.save(buf, "PNG")
            return hashlib.sha256(bytes(buf.data())).digest()
        dedup = self.dedup.isChecked()
        split = self.split.isChecked()
        if dedup:
            seen = {digest(p) for p in self.pages}
        for i, path in enumerate(paths):
            progress.setValue(i)
            QApplication.processEvents()
            if progress.wasCanceled():
                break
            pix = QPixmap(path)
            if pix.isNull():
                errors.append(Path(path).name)
                continue
            parts = [pix]
            if split and pix.width() >= 2:
                mid = pix.width() // 2
                parts = [pix.copy(0, 0, mid, pix.height()),
                         pix.copy(mid, 0, pix.width()-mid, pix.height())]
            for part in parts:
                if dedup:
                    key = digest(part)
                    if key in seen:
                        continue
                    seen.add(key)
                self.pages.append(part)
        progress.close()
        self.refresh(len(self.pages)-1)
        if errors:
            QMessageBox.warning(self, "Importação", "Imagens não lidas: " + ", ".join(errors))

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = BatchStudio()
    window.show()
    sys.exit(app.exec())
