import sys
import os
import ctypes
import pyperclip
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QPushButton, QFrame, QGraphicsDropShadowEffect)
from PySide6.QtCore import Qt, QTimer, QPoint, QSize, QRect
from PySide6.QtGui import (QColor, QGuiApplication, QPainter, QPen, QCursor, 
                          QPixmap, QFont, QIcon, QAction, QPainterPath)

# Enable High DPI awareness on Windows
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1) # process per monitor dpi aware
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware() # backup for older windows
    except Exception:
        pass

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class PickerOverlay(QWidget):
    def __init__(self, parent_app):
        super().__init__()
        self.parent_app = parent_app
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | 
                           Qt.WindowType.WindowStaysOnTopHint | 
                           Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        # Ensure it can receive keyboard focus
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        
        # Cover all screens
        self.update_geometry()
        
    def update_geometry(self):
        total_rect = QRect()
        for screen in QApplication.screens():
            total_rect = total_rect.united(screen.geometry())
        self.setGeometry(total_rect)

    def paintEvent(self, event):
        # We need a very slight opacity so Windows doesn't make it click-through
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 1)) # Almost invisible but captures clicks

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.parent_app.stop_picking(confirmed=True)
        elif event.button() == Qt.MouseButton.RightButton:
            self.parent_app.stop_picking(confirmed=False)

    def mouseMoveEvent(self, event):
        self.parent_app.update_picker()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.parent_app.stop_picking(confirmed=False)
        elif event.key() == Qt.Key.Key_Space:
            self.parent_app.stop_picking(confirmed=True)
        super().keyPressEvent(event)

class MagnifierWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | 
                           Qt.WindowType.WindowStaysOnTopHint | 
                           Qt.WindowType.ToolTip |
                           Qt.WindowType.X11BypassWindowManagerHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        
        self.size_px = 180
        self.zoom_factor = 12
        self.resize(self.size_px + 20, self.size_px + 70)
        
        self.current_color = QColor(255, 255, 255)
        self.pixmap = None
        
    def update_screenshot(self, pos):
        screen = QGuiApplication.screenAt(pos)
        if not screen:
            screen = QGuiApplication.primaryScreen()
            
        # Capture a small area around the cursor
        grab_size = self.size_px // self.zoom_factor
        offset = grab_size // 2
        
        # lx, ly are logical coordinates
        lx, ly = pos.x(), pos.y()
        
        # Capture area in logical pixels - Qt handles the backing store scaling
        self.pixmap = screen.grabWindow(0, lx - offset, ly - offset, grab_size, grab_size)
        
        if self.pixmap and not self.pixmap.isNull():
            img = self.pixmap.toImage()
            # Pick center pixel - the image size in pixels might be larger due to DPR
            # but we want the logical center of what we grabbed
            cx, cy = img.width() // 2, img.height() // 2
            if not img.isNull() and 0 <= cx < img.width() and 0 <= cy < img.height():
                self.current_color = QColor(img.pixel(cx, cy))
        
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        center_x = self.width() // 2
        center_y = self.size_px // 2 + 10
        circle_rect = QRect(center_x - self.size_px // 2, 10, self.size_px, self.size_px)
        
        # Draw background shadow circle
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 100))
        painter.drawEllipse(circle_rect.adjusted(-2, -2, 2, 2))

        # Draw zoomed content
        if self.pixmap and not self.pixmap.isNull():
            painter.save()
            path = QPainterPath()
            path.addEllipse(circle_rect)
            painter.setClipPath(path)
            
            # Smooth scaling for better look
            painter.drawPixmap(circle_rect, self.pixmap)
            
            # Draw grid
            painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
            step = self.size_px / (self.size_px / self.zoom_factor)
            for i in range(int(self.size_px / step) + 1):
                x = circle_rect.left() + i * step
                y = circle_rect.top() + i * step
                painter.drawLine(x, circle_rect.top(), x, circle_rect.bottom())
                painter.drawLine(circle_rect.left(), y, circle_rect.right(), y)
            
            painter.restore()

        # Draw center pixel highlight
        painter.setPen(QPen(Qt.GlobalColor.white, 2))
        center_pixel_rect = QRect(circle_rect.center().x() - self.zoom_factor // 2,
                                  circle_rect.center().y() - self.zoom_factor // 2,
                                  self.zoom_factor, self.zoom_factor)
        painter.drawRect(center_pixel_rect)

        # Draw border
        painter.setPen(QPen(QColor(200, 200, 200), 3))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(circle_rect)

        # Draw color info box below
        info_rect = QRect(center_x - 60, self.size_px + 20, 120, 35)
        painter.setBrush(QColor(25, 25, 25, 230))
        painter.setPen(QPen(QColor(80, 80, 80), 1))
        painter.drawRoundedRect(info_rect, 8, 8)
        
        painter.setPen(Qt.GlobalColor.white)
        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        hex_text = self.current_color.name().upper()
        painter.drawText(info_rect, Qt.AlignmentFlag.AlignCenter, hex_text)

class ColorPickerApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("蓝羽颜色拾取器v1.0")
        self.setFixedSize(360, 280)
        self.setWindowFlags(Qt.WindowType.WindowStaysOnTopHint)
        
        # Set window icon
        icon_path = resource_path("icon.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        
        self.setStyleSheet("""
            QMainWindow { background-color: #0f0f0f; }
            QLabel { color: #ffffff; font-family: 'Segoe UI', sans-serif; }
            QPushButton {
                background-color: #252525;
                color: #ffffff;
                border: 1px solid #333;
                padding: 8px;
                border-radius: 4px;
                font-size: 12px;
            }
            QPushButton:hover { background-color: #333; }
            QPushButton#pickBtn { background-color: #0078d4; border: none; font-weight: bold; }
            QPushButton.copyBtn { background-color: transparent; border: 1px solid #444; padding: 4px; font-size: 10px; color: #aaa; }
            QPushButton.copyBtn:hover { border-color: #0078d4; color: #fff; }
            #previewCard { background-color: #1a1a1a; border-radius: 8px; border: 1px solid #2a2a2a; }
        """)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.layout = QVBoxLayout(self.central_widget)
        
        # Preview Section
        self.preview_card = QFrame()
        self.preview_card.setObjectName("previewCard")
        self.card_layout = QHBoxLayout(self.preview_card)
        self.color_preview = QFrame()
        self.color_preview.setFixedSize(60, 60)
        self.color_preview.setStyleSheet("background-color: #fff; border-radius: 30px;")
        self.card_layout.addWidget(self.color_preview)
        
        self.res_layout = QVBoxLayout()
        self.hex_label = QLabel("#FFFFFF")
        self.hex_label.setFont(QFont("Segoe UI Black", 18))
        self.res_layout.addWidget(self.hex_label)
        self.card_layout.addLayout(self.res_layout)
        self.layout.addWidget(self.preview_card)

        # Multi-Format Section
        self.formats_layout = QVBoxLayout()
        
        def create_format_row(label_text, obj_name):
            row = QHBoxLayout()
            label = QLabel(label_text)
            label.setFixedWidth(40)
            label.setStyleSheet("color: #888; font-weight: bold;")
            
            val = QLabel("-")
            val.setObjectName(obj_name)
            val.setStyleSheet("color: #eee; font-family: Consolas;")
            
            btn = QPushButton("复制")
            btn.setProperty("target", obj_name)
            btn.setFixedWidth(50)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("class", "copyBtn")
            btn.clicked.connect(self.copy_format_from_btn)
            
            row.addWidget(label)
            row.addWidget(val)
            row.addStretch()
            row.addWidget(btn)
            return row

        self.formats_layout.addLayout(create_format_row("HEX", "val_hex"))
        self.formats_layout.addLayout(create_format_row("RGB", "val_rgb"))
        self.formats_layout.addLayout(create_format_row("HSL", "val_hsl"))
        self.formats_layout.addLayout(create_format_row("易语言", "val_e"))
        self.layout.addLayout(self.formats_layout)

        # Main Action
        self.pick_btn = QPushButton("开始取色 (空格键)")
        self.pick_btn.setObjectName("pickBtn")
        self.pick_btn.setFixedHeight(40)
        self.pick_btn.clicked.connect(self.toggle_picking)
        self.layout.addWidget(self.pick_btn)

        self.magnifier = MagnifierWindow()
        self.overlay = PickerOverlay(self)
        self.is_picking = False
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_picker)
        self.timer.setInterval(10) # ~100fps for smoothness

    def toggle_picking(self):
        if not self.is_picking:
            self.start_picking()
        else:
            self.stop_picking()

    def start_picking(self):
        self.is_picking = True
        self.pick_btn.setText("正在取色 (点击或空格确认)")
        self.overlay.update_geometry()
        self.overlay.show()
        self.overlay.raise_()
        self.overlay.activateWindow()
        self.overlay.setFocus()
        self.magnifier.show()
        self.timer.start()
        self.hide() # Hide main window while picking

    def stop_picking(self, confirmed=False):
        self.is_picking = False
        self.pick_btn.setText("开始取色 (空格键)")
        self.overlay.hide()
        self.magnifier.hide()
        self.timer.stop()
        self.show()
        self.activateWindow()
        
        if confirmed:
            self.copy_hex()
        else:
            self.update_ui_with_color(self.magnifier.current_color)

    def update_picker(self):
        pos = QCursor.pos()
        # Offset magnifier and keep it on screen
        mx = pos.x() - self.magnifier.width() // 2
        my = pos.y() - self.magnifier.height() - 20
        
        # Simple boundary check
        screen_rect = QGuiApplication.primaryScreen().geometry()
        if my < 0: my = pos.y() + 20
        
        self.magnifier.move(mx, my)
        self.magnifier.update_screenshot(pos)
        self.update_ui_with_color(self.magnifier.current_color)

    def update_ui_with_color(self, color):
        hex_code = color.name().upper()
        rgb_code = f"{color.red()}, {color.green()}, {color.blue()}"
        hsl_code = f"{color.hue() if color.hue() >= 0 else 0}°, {int(color.saturationF()*100)}%, {int(color.lightnessF()*100)}%"
        # E-language color integer calculation (BGR order: B*65536 + G*256 + R)
        e_code = str(color.blue() * 65536 + color.green() * 256 + color.red())
        
        self.hex_label.setText(hex_code)
        self.findChild(QLabel, "val_hex").setText(hex_code)
        self.findChild(QLabel, "val_rgb").setText(rgb_code)
        self.findChild(QLabel, "val_hsl").setText(hsl_code)
        self.findChild(QLabel, "val_e").setText(e_code)
        self.color_preview.setStyleSheet(f"background-color: {hex_code}; border-radius: 30px; border: 2px solid #555;")

    def copy_format_from_btn(self):
        btn = self.sender()
        target_name = btn.property("target")
        text = self.findChild(QLabel, target_name).text()
        pyperclip.copy(text)
        
        original_text = btn.text()
        btn.setText("✓")
        QTimer.singleShot(1000, lambda: btn.setText(original_text))

    def copy_hex(self):
        pyperclip.copy(self.hex_label.text())
        self.pick_btn.setText("HEX 已复制!")
        QTimer.singleShot(1500, lambda: self.pick_btn.setText("开始取色 (空格键)"))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Space:
            self.toggle_picking()
        elif event.key() == Qt.Key.Key_Escape:
            if self.is_picking:
                self.stop_picking(confirmed=False)
        super().keyPressEvent(event)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("蓝羽颜色拾取器v1.0")
    
    # High DPI support for Qt
    app.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    
    window = ColorPickerApp()
    window.show()
    sys.exit(app.exec())
