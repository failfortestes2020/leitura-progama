import sys
from pathlib import Path
from PySide6.QtWidgets import (QApplication, QDialog, QVBoxLayout, QHBoxLayout,
    QPushButton, QPlainTextEdit, QLabel, QFileDialog, QMessageBox, QCheckBox)
from PySide6.QtGui import QTextDocument, QPageSize
from PySide6.QtPrintSupport import QPrinter
from quality_studio import QualityStudio

class TextStudio(QualityStudio):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Book Capture Studio 0.6")
        button = QPushButton("Modo texto")
        button.clicked.connect(self.open_text)
        self.layout().addWidget(button)
        self.text_window = TextWindow(self)

    def open_text(self):
        self.text_window.show()
        self.text_window.raise_()

class TextWindow(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Captura de texto")
        self.resize(850, 650)
        self.active = False
        self.last = None
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Importe textos autorizados ou capture textos copiados normalmente."))
        self.editor = QPlainTextEdit()
        self.count = QLabel()
        self.status = QLabel("Monitoramento pausado")
        self.dedup = QCheckBox("Ignorar repeticao consecutiva")
        self.dedup.setChecked(True)
        row = QHBoxLayout()
        for label, action in [("Iniciar", self.start), ("Pausar", self.pause),
                              ("Importar TXT", self.load), ("Exportar TXT", self.save),
                              ("Exportar PDF", self.pdf)]:
            button = QPushButton(label)
            button.clicked.connect(action)
            row.addWidget(button)
        layout.addLayout(row)
        layout.addWidget(self.status)
        layout.addWidget(self.dedup)
        layout.addWidget(self.editor)
        layout.addWidget(self.count)
        self.editor.textChanged.connect(self.refresh)
        QApplication.clipboard().dataChanged.connect(self.capture)
        self.refresh()

    def start(self):
        self.active = True
        self.last = QApplication.clipboard().text()
        self.status.setText("Monitoramento ativo: copie texto autorizado")

    def pause(self):
        self.active = False
        self.status.setText("Monitoramento pausado")

    def capture(self):
        if not self.active:
            return
        text = QApplication.clipboard().text()
        if not text.strip() or (self.dedup.isChecked() and text == self.last):
            return
        self.last = text
        self.editor.appendPlainText(text)

    def refresh(self):
        text = self.editor.toPlainText()
        self.count.setText(f"Palavras: {len(text.split())} | Caracteres: {len(text)}")

    def load(self):
        path, _ = QFileDialog.getOpenFileName(self, "Importar", "", "Texto (*.txt)")
        if path:
            try:
                self.editor.appendPlainText(Path(path).read_text(encoding="utf-8-sig"))
            except Exception as error:
                QMessageBox.warning(self, "Erro", str(error))

    def save(self):
        path, _ = QFileDialog.getSaveFileName(self, "Salvar", "livro.txt", "Texto (*.txt)")
        if path:
            try:
                Path(path).write_text(self.editor.toPlainText(), encoding="utf-8")
            except Exception as error:
                QMessageBox.warning(self, "Erro", str(error))

    def pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, "Salvar", "livro.pdf", "PDF (*.pdf)")
        if path:
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
            printer.setOutputFileName(path)
            printer.setPageSize(QPageSize(QPageSize.PageSizeId.A5))
            doc = QTextDocument()
            doc.setPlainText(self.editor.toPlainText())
            doc.print_(printer)

    def closeEvent(self, event):
        self.pause()
        super().closeEvent(event)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = TextStudio()
    window.show()
    sys.exit(app.exec())
