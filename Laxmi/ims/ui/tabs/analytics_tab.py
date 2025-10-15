from PyQt5 import QtWidgets, QtCore, QtGui
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QListWidget, QHBoxLayout, QComboBox, QFileDialog, QMessageBox
from datetime import datetime, timedelta, timezone
from ims.services.analytics_service import AnalyticsService


class AnalyticsTab(QWidget):
    def __init__(self, bus):
        super().__init__()
        self.bus = bus
        self.svc = AnalyticsService()
        self._range_key = "All time"
        self._top_data = []  # list[(name, qty)] for chart
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        self.summary_label = QLabel("Summary: loading...")
        # Controls row
        controls = QHBoxLayout()
        self.range_combo = QComboBox()
        self.range_combo.addItems([
            "All time",
            "Today",
            "Last 7 days",
            "Last 30 days",
            "This Month",
        ])
        self.range_combo.currentTextChanged.connect(self._on_range_changed)

        export_btn = QPushButton("Export CSV")
        export_btn.clicked.connect(self._on_export_csv)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)

        controls.addWidget(QLabel("Range:"))
        controls.addWidget(self.range_combo)
        controls.addStretch(1)
        controls.addWidget(export_btn)
        controls.addWidget(refresh_btn)

        # Top list and chart
        self.top_list = QListWidget()
        self.chart = BarChartWidget()

        layout.addWidget(self.summary_label)
        layout.addLayout(controls)
        layout.addWidget(QLabel("Top Products"))
        layout.addWidget(self.top_list)
        layout.addWidget(self.chart, stretch=1)
        layout.addWidget(refresh_btn)
        self.setLayout(layout)

    def refresh(self):
        date_from, date_to = self._current_range()
        total, count = self.svc.sales_summary(date_from=date_from, date_to=date_to)
        self.summary_label.setText(f"Summary: {count} sales, total ${total:.2f}")
        self.top_list.clear()
        self._top_data = self.svc.top_products(date_from=date_from, date_to=date_to)
        for name, qty in self._top_data:
            self.top_list.addItem(f"{name} - {qty}")
        self.chart.set_data(self._top_data)

    def _on_range_changed(self, text: str):
        self._range_key = text
        self.refresh()

    def _current_range(self):
        # Returns (date_from, date_to) in UTC. SQLite stores naive; treating as local naive is fine for MVP.
        now = datetime.now()
        today_start = datetime(now.year, now.month, now.day)
        if self._range_key == "All time":
            return None, None
        if self._range_key == "Today":
            return today_start, None
        if self._range_key == "Last 7 days":
            return now - timedelta(days=7), None
        if self._range_key == "Last 30 days":
            return now - timedelta(days=30), None
        if self._range_key == "This Month":
            first = datetime(now.year, now.month, 1)
            return first, None
        return None, None

    def _on_export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Analytics", "analytics.csv", "CSV Files (*.csv)")
        if not path:
            return
        try:
            import csv
            date_from, date_to = self._current_range()
            total, count = self.svc.sales_summary(date_from=date_from, date_to=date_to)
            top = self._top_data or self.svc.top_products(date_from=date_from, date_to=date_to)
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["Sales Count", count])
                w.writerow(["Total Amount", f"{total:.2f}"])
                w.writerow([])
                w.writerow(["Top Products"])
                w.writerow(["Product", "Quantity"])
                for name, qty in top:
                    w.writerow([name, qty])
            QMessageBox.information(self, "Export", f"Exported to {path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", f"Failed to export CSV: {e}")


class BarChartWidget(QWidget):
    """Simple bar chart drawn with QPainter to avoid extra dependencies."""
    def __init__(self):
        super().__init__()
        self._data = []  # list[(name, qty)]
        self.setMinimumHeight(180)

    def set_data(self, data):
        self._data = data or []
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._data:
            return
        painter = QtGui.QPainter(self)
        rect = self.rect().adjusted(16, 16, -16, -32)
        max_qty = max(q for _, q in self._data) or 1
        bar_width = max(20, rect.width() // max(1, len(self._data)) - 10)
        x = rect.left()
        for name, qty in self._data:
            h = int((qty / max_qty) * (rect.height() - 20))
            bar_rect = QtCore.QRect(x, rect.bottom() - h, bar_width, h)
            painter.setBrush(QtGui.QColor('#2563eb'))
            painter.setPen(QtCore.Qt.NoPen)
            painter.drawRect(bar_rect)
            # Label
            painter.setPen(QtGui.QColor('#111827'))
            painter.drawText(x, rect.bottom() + 16, name[:12])
            painter.drawText(x, rect.bottom() - h - 6, str(qty))
            x += bar_width + 10
