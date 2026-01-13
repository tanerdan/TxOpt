#!/usr/bin/env python
"""
PyQt5 Transformer 3D Viewer
OCC (OpenCascade) tabanli 3D goruntuleyici
Parametre ayarlama ve STEP export ozellikleri
"""

import sys
import os
import json
import tempfile

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QSlider, QSpinBox, QDoubleSpinBox, QPushButton,
    QGroupBox, QFormLayout, QFileDialog, QSplitter, QMessageBox,
    QScrollArea, QFrame
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont

# CadQuery ve OCC importlari
try:
    import cadquery as cq
    from OCC.Display.backend import load_backend
    load_backend("qt-pyqt5")
    from OCC.Display.qtDisplay import qtViewer3d
    HAS_OCC = True
except ImportError as e:
    print(f"OCC/CadQuery import hatasi: {e}")
    HAS_OCC = False

# Servis import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.cad_model import (
    create_transformer, export_step, get_default_params,
    create_core, create_lv_winding, create_hv_winding
)


class ParameterSlider(QWidget):
    """Parametre ayarlama widget'i - slider + spinbox"""
    valueChanged = pyqtSignal(str, float)

    def __init__(self, name: str, display_name: str, min_val: float, max_val: float,
                 default_val: float, step: float = 1.0, unit: str = "mm"):
        super().__init__()
        self.name = name
        self.step = step

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)

        # Label
        label = QLabel(f"{display_name}:")
        label.setMinimumWidth(100)
        layout.addWidget(label)

        # Slider
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setMinimum(int(min_val / step))
        self.slider.setMaximum(int(max_val / step))
        self.slider.setValue(int(default_val / step))
        self.slider.valueChanged.connect(self._on_slider_change)
        layout.addWidget(self.slider, stretch=1)

        # SpinBox
        if step >= 1:
            self.spinbox = QSpinBox()
            self.spinbox.setMinimum(int(min_val))
            self.spinbox.setMaximum(int(max_val))
            self.spinbox.setValue(int(default_val))
        else:
            self.spinbox = QDoubleSpinBox()
            self.spinbox.setMinimum(min_val)
            self.spinbox.setMaximum(max_val)
            self.spinbox.setValue(default_val)
            self.spinbox.setDecimals(2)
            self.spinbox.setSingleStep(step)

        self.spinbox.setMinimumWidth(70)
        self.spinbox.valueChanged.connect(self._on_spinbox_change)
        layout.addWidget(self.spinbox)

        # Unit label
        unit_label = QLabel(unit)
        unit_label.setMinimumWidth(30)
        layout.addWidget(unit_label)

        self._updating = False

    def _on_slider_change(self, value):
        if self._updating:
            return
        self._updating = True
        actual_value = value * self.step
        if isinstance(self.spinbox, QSpinBox):
            self.spinbox.setValue(int(actual_value))
        else:
            self.spinbox.setValue(actual_value)
        self._updating = False
        self.valueChanged.emit(self.name, actual_value)

    def _on_spinbox_change(self, value):
        if self._updating:
            return
        self._updating = True
        self.slider.setValue(int(value / self.step))
        self._updating = False
        self.valueChanged.emit(self.name, float(value))

    def value(self) -> float:
        return float(self.spinbox.value())

    def setValue(self, val: float):
        self._updating = True
        if isinstance(self.spinbox, QSpinBox):
            self.spinbox.setValue(int(val))
        else:
            self.spinbox.setValue(val)
        self.slider.setValue(int(val / self.step))
        self._updating = False


class TransformerViewer(QMainWindow):
    """Ana 3D Viewer penceresi"""

    def __init__(self, initial_params: dict = None):
        super().__init__()
        self.setWindowTitle("Transformator 3D Viewer")
        self.setMinimumSize(1200, 800)

        # Parametreler
        self.params = initial_params or get_default_params()
        self.sliders = {}

        # Ana widget
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        # Splitter
        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter)

        # Sol panel - Parametreler
        left_panel = self._create_parameter_panel()
        splitter.addWidget(left_panel)

        # Sag panel - 3D View
        if HAS_OCC:
            self.viewer = qtViewer3d(self)
            self.viewer.InitDriver()
            self.display = self.viewer._display
            splitter.addWidget(self.viewer)
        else:
            placeholder = QLabel("OCC/CadQuery yuklu degil.\n3D goruntuleme kullanilabilir degil.")
            placeholder.setAlignment(Qt.AlignCenter)
            placeholder.setStyleSheet("background-color: #333; color: white; font-size: 16px;")
            splitter.addWidget(placeholder)
            self.viewer = None
            self.display = None

        # Splitter oranlari
        splitter.setSizes([300, 900])

        # Ilk model goster
        if HAS_OCC:
            self._update_model()

    def _create_parameter_panel(self) -> QWidget:
        """Sol panel - parametre kontrolleri"""
        panel = QWidget()
        layout = QVBoxLayout(panel)

        # Scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)

        # Nuve parametreleri
        core_group = QGroupBox("Nuve Parametreleri")
        core_layout = QVBoxLayout(core_group)

        self._add_slider(core_layout, 'core_a', 'Kesit (a)', 50, 300, self.params.get('core_a', 100), 5)
        self._add_slider(core_layout, 'core_b', 'Derinlik (b)', 50, 300, self.params.get('core_b', 100), 5)
        self._add_slider(core_layout, 'core_height', 'Pencere Yuk.', 100, 800, self.params.get('core_height', 300), 10)
        self._add_slider(core_layout, 'core_width', 'Pencere Gen.', 50, 400, self.params.get('core_width', 150), 5)

        scroll_layout.addWidget(core_group)

        # AG Sargi parametreleri
        lv_group = QGroupBox("AG Sargi (LV)")
        lv_layout = QVBoxLayout(lv_group)

        self._add_slider(lv_layout, 'lv_inner_d', 'Ic Cap', 60, 400, self.params.get('lv_inner_d', 120), 5)
        self._add_slider(lv_layout, 'lv_outer_d', 'Dis Cap', 80, 500, self.params.get('lv_outer_d', 160), 5)
        self._add_slider(lv_layout, 'lv_height', 'Yukseklik', 100, 700, self.params.get('lv_height', 280), 10)

        scroll_layout.addWidget(lv_group)

        # YG Sargi parametreleri
        hv_group = QGroupBox("YG Sargi (HV)")
        hv_layout = QVBoxLayout(hv_group)

        self._add_slider(hv_layout, 'hv_inner_d', 'Ic Cap', 100, 500, self.params.get('hv_inner_d', 170), 5)
        self._add_slider(hv_layout, 'hv_outer_d', 'Dis Cap', 120, 600, self.params.get('hv_outer_d', 220), 5)
        self._add_slider(hv_layout, 'hv_height', 'Yukseklik', 100, 700, self.params.get('hv_height', 280), 10)

        scroll_layout.addWidget(hv_group)

        # Spacer
        scroll_layout.addStretch()

        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)

        # Butonlar
        btn_layout = QHBoxLayout()

        # Guncelle butonu
        update_btn = QPushButton("Modeli Guncelle")
        update_btn.clicked.connect(self._update_model)
        update_btn.setStyleSheet("background-color: #4CAF50; color: white; padding: 8px;")
        btn_layout.addWidget(update_btn)

        # STEP Export butonu
        export_btn = QPushButton("STEP Kaydet")
        export_btn.clicked.connect(self._export_step)
        export_btn.setStyleSheet("background-color: #2196F3; color: white; padding: 8px;")
        btn_layout.addWidget(export_btn)

        layout.addLayout(btn_layout)

        # Sifirla butonu
        reset_btn = QPushButton("Varsayilana Dondur")
        reset_btn.clicked.connect(self._reset_params)
        layout.addWidget(reset_btn)

        return panel

    def _add_slider(self, layout, name: str, display: str, min_v: float, max_v: float,
                    default: float, step: float = 1.0):
        """Slider ekle ve bagla"""
        slider = ParameterSlider(name, display, min_v, max_v, default, step)
        slider.valueChanged.connect(self._on_param_change)
        self.sliders[name] = slider
        layout.addWidget(slider)

    def _on_param_change(self, name: str, value: float):
        """Parametre degistiginde"""
        self.params[name] = value

    def _update_model(self):
        """3D modeli guncelle"""
        if not HAS_OCC or self.display is None:
            return

        try:
            # Onceki modeli temizle
            self.display.EraseAll()

            # Parametreleri slider'lardan al
            for name, slider in self.sliders.items():
                self.params[name] = slider.value()

            # Nuve
            core = create_core(self.params)
            self._display_shape(core, (0.5, 0.5, 0.5))  # Gri

            # AG sargilari
            for phase in [-1, 0, 1]:
                lv = create_lv_winding(self.params, phase)
                self._display_shape(lv, (0.8, 0.5, 0.2))  # Turuncu/bakir

            # YG sargilari
            for phase in [-1, 0, 1]:
                hv = create_hv_winding(self.params, phase)
                self._display_shape(hv, (0.8, 0.2, 0.2))  # Kirmizi

            # Gorunumu ayarla
            self.display.FitAll()
            self.display.View_Iso()

        except Exception as e:
            QMessageBox.warning(self, "Hata", f"Model olusturma hatasi:\n{str(e)}")

    def _display_shape(self, cq_obj, color):
        """CadQuery nesnesini goster"""
        from OCC.Core.Quantity import Quantity_Color, Quantity_TOC_RGB

        occ_color = Quantity_Color(color[0], color[1], color[2], Quantity_TOC_RGB)

        if hasattr(cq_obj, 'val'):
            shape = cq_obj.val()
        else:
            shape = cq_obj

        self.display.DisplayShape(shape, color=occ_color, update=True)

    def _export_step(self):
        """STEP dosyasi olarak kaydet"""
        filename, _ = QFileDialog.getSaveFileName(
            self, "STEP Dosyasi Kaydet", "transformer.step",
            "STEP Files (*.step *.stp);;All Files (*)"
        )

        if filename:
            try:
                # Parametreleri guncelle
                for name, slider in self.sliders.items():
                    self.params[name] = slider.value()

                export_step(self.params, filename, include_tank=False)
                QMessageBox.information(self, "Basarili", f"Model kaydedildi:\n{filename}")
            except Exception as e:
                QMessageBox.critical(self, "Hata", f"Export hatasi:\n{str(e)}")

    def _reset_params(self):
        """Parametreleri varsayilana dondur"""
        defaults = get_default_params()
        for name, slider in self.sliders.items():
            if name in defaults:
                slider.setValue(defaults[name])
                self.params[name] = defaults[name]

        if HAS_OCC:
            self._update_model()


def main(params_json: str = None):
    """
    Ana fonksiyon

    Args:
        params_json: JSON formatinda parametreler (komut satirindan)
    """
    app = QApplication(sys.argv)

    # Parametreleri parse et
    initial_params = None
    if params_json:
        try:
            initial_params = json.loads(params_json)
        except json.JSONDecodeError:
            print(f"JSON parse hatasi: {params_json}")

    # Pencereyi olustur ve goster
    viewer = TransformerViewer(initial_params)
    viewer.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    # Komut satiri argumanlari
    params_json = sys.argv[1] if len(sys.argv) > 1 else None
    main(params_json)
