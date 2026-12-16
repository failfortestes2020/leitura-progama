import sys
import os
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import img2pdf
from PIL import Image, ImageEnhance
from PySide6.QtCore import Qt, QBuffer, QIODevice
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QDialog, QVBoxLayout, QHBoxLayout,
    QFormLayout, QComboBox, QSpinBox, QLabel, QDialogButtonBox,
    QFileDialog, QMessageBox, QProgressDialog)
from auto_studio import AutoStudio

def original(pix):
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not pix.save(buf, "PNG"):
        raise ValueError("Falha ao converter captura")
    with Image.open(BytesIO(bytes(buf.data()))) as im:
        return im.convert("RGB")

def process(im, scale, sharp, contrast):
    if scale > 1:
        im = im.resize((im.width*scale, im.height*scale), Image.Resampling.LANCZOS)
    if contrast:
        im = ImageEnhance.Contrast(im).enhance(1+contrast/100)
    if sharp:
        im = ImageEnhance.Sharpness(im).enhance(1+sharp/100)
    return im

class QualityStudio(AutoStudio):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Book Capture Studio 0.5")

    def export(self):
        if not self.pages:
            QMessageBox.information(self, "PDF", "Capture pelo menos uma página.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Qualidade e formato do PDF")
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        scale = QComboBox()
        scale.addItems(["1", "2", "3", "4"])
        fmt = QComboBox()
        fmt.addItems(["Original", "A4", "A5"])
        sharp, contrast, margin = QSpinBox(), QSpinBox(), QSpinBox()
        for control in (sharp, contrast):
            control.setRange(0, 100)
            control.setSuffix("%")
        margin.setRange(0, 25)
        margin.setValue(10)
        margin.setSuffix(" mm")
        for label, control in [("Ampliação Lanczos", scale), ("Nitidez", sharp),
                               ("Contraste", contrast), ("Formato", fmt), ("Margem", margin)]:
            form.addRow(label, control)
        layout.addLayout(form)
        layout.addWidget(QLabel("PNG sem perdas • sem OCR • proporções preservadas"))
        previews = QHBoxLayout()
        before, after = QLabel(), QLabel()
        for label, widget in [("Original", before), ("Tratado", after)]:
            column = QVBoxLayout()
            column.addWidget(QLabel(label))
            column.addWidget(widget)
            previews.addLayout(column)
        layout.addLayout(previews)
        source = original(self.pages[max(0, self.items.currentRow())])
        def show_image(widget, image):
            data = BytesIO()
            image.save(data, format="PNG")
            pix = QPixmap()
            pix.loadFromData(data.getvalue(), "PNG")
            widget.setPixmap(pix.scaled(340, 400, Qt.AspectRatioMode.KeepAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation))
        show_image(before, source)
        def refresh(*_):
            show_image(after, process(source, int(scale.currentText()), sharp.value(), contrast.value()))
        scale.currentTextChanged.connect(refresh)
        sharp.valueChanged.connect(refresh)
        contrast.valueChanged.connect(refresh)
        fmt.currentTextChanged.connect(lambda value: margin.setEnabled(value != "Original"))
        margin.setEnabled(False)
        refresh()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Salvar PDF", "livro.pdf", "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        factor = int(scale.currentText())
        paper = fmt.currentText()
        if paper == "Original":
            layout_fun = img2pdf.get_fixed_dpi_layout_fun((150*factor, 150*factor))
        else:
            mm = img2pdf.mm_to_pt
            w, h = (210, 297) if paper == "A4" else (148, 210)
            border = mm(margin.value())
            layout_fun = img2pdf.get_layout_fun(pagesize=(mm(w), mm(h)),
                border=(border, border), fit=img2pdf.FitMode.into)
        progress = QProgressDialog("Preparando páginas...", "Cancelar", 0, len(self.pages), self)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        try:
            with TemporaryDirectory(dir=str(Path(path).resolve().parent)) as temp:
                files = []
                for i, pix in enumerate(self.pages):
                    progress.setValue(i)
                    QApplication.processEvents()
                    if progress.wasCanceled():
                        return
                    im = process(original(pix), factor, sharp.value(), contrast.value())
                    filename = str(Path(temp) / f"{i:06}.png")
                    im.save(filename, dpi=(150*factor, 150*factor))
                    files.append(filename)
                progress.setLabelText("Montando PDF...")
                QApplication.processEvents()
                if progress.wasCanceled():
                    return
                output = str(Path(temp) / "output.pdf")
                with open(output, "wb") as stream:
                    img2pdf.convert(*files, layout_fun=layout_fun, outputstream=stream)
                os.replace(output, path)
            QMessageBox.information(self, "PDF", "PDF salvo com compressão sem perdas.")
        except Exception as error:
            QMessageBox.critical(self, "Erro", str(error))
        finally:
            progress.close()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = QualityStudio()
    window.show()
    sys.exit(app.exec())
