from PyQt5 import QtWidgets, QtCore
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit, QLabel, QSpinBox, QTableWidget, QTableWidgetItem, QMessageBox
from ims.common.config import ROUTING_KEYS
from ims.services.inventory_service import InventoryService

class InventoryTab(QWidget):
    def __init__(self, bus):
        super().__init__()
        self.bus = bus
        self.svc = InventoryService()
        self._build_ui()
        self.refresh()
        # safety: periodic refresh so UI stays in sync even if stream delivery is delayed
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(2000)  # 2s
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    def _build_ui(self):
        layout = QVBoxLayout()

        # Table
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["ID", "Name", "SKU", "Price", "Stock"])
        self.table.horizontalHeader().setStretchLastSection(True)
        # Better selection UX
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table)


        # Add product form
        form = QHBoxLayout()
        self.name = QLineEdit(); self.name.setPlaceholderText("Name")
        self.sku = QLineEdit(); self.sku.setPlaceholderText("SKU")
        self.price = QLineEdit(); self.price.setPlaceholderText("Price")
        self.stock = QSpinBox(); self.stock.setRange(0, 10_000)
        add_btn = QPushButton("Add Product")
        add_btn.clicked.connect(self._on_add)
        form.addWidget(QLabel("Name")); form.addWidget(self.name)
        form.addWidget(QLabel("SKU")); form.addWidget(self.sku)
        form.addWidget(QLabel("Price")); form.addWidget(self.price)
        form.addWidget(QLabel("Stock")); form.addWidget(self.stock)
        form.addWidget(add_btn)
        layout.addLayout(form)

        # Stock adjust + delete
        actions = QHBoxLayout()
        self.adjust_spin = QSpinBox(); self.adjust_spin.setRange(-10_000, 10_000)
        adjust_btn = QPushButton("Adjust Stock")
        adjust_btn.clicked.connect(self._on_adjust)
        del_btn = QPushButton("Delete Selected")
        del_btn.clicked.connect(self._on_delete)
        actions.addWidget(QLabel("Delta")); actions.addWidget(self.adjust_spin)
        actions.addWidget(adjust_btn)
        actions.addStretch(1)
        actions.addWidget(del_btn)
        layout.addLayout(actions)
        self.setLayout(layout)

    def _current_product_id(self):
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if not item:
            return None
        try:
            return int(item.text())
        except ValueError:
            return None

    def _on_add(self):
        name = self.name.text().strip()
        sku = self.sku.text().strip()
        try:
            price = float(self.price.text())
        except ValueError:
            QMessageBox.warning(self, "Input", "Price must be a number")
            return
        stock = int(self.stock.value())
        if not name or not sku:
            QMessageBox.warning(self, "Input", "Name and SKU are required")
            return
        ok, msg = self.svc.add_product(name, sku, price, stock)
        if not ok:
            QMessageBox.critical(self, "Add Product", msg)
        self.refresh()
        # Notify other tabs (e.g., Sales) immediately
        try:
            self.bus.event_received.emit(ROUTING_KEYS["inventory_updated"], {"source": "ui-inventory-add", "sku": sku})
        except Exception:
            pass
        self.name.clear(); self.sku.clear(); self.price.clear(); self.stock.setValue(0)

    def _on_adjust(self):
        pid = self._current_product_id()
        if not pid:
            QMessageBox.information(self, "Select", "Select a product row")
            return
        delta = int(self.adjust_spin.value())
        ok, msg = self.svc.adjust_stock(pid, delta)
        if not ok:
            QMessageBox.critical(self, "Adjust Stock", msg)
        self.refresh()
        # Notify other tabs (e.g., Sales)
        try:
            self.bus.event_received.emit(ROUTING_KEYS["inventory_updated"], {"source": "ui-inventory-adjust", "product_id": pid, "delta": delta})
        except Exception:
            pass

    def _on_delete(self):
        pid = self._current_product_id()
        if not pid:
            QMessageBox.information(self, "Select", "Select a product row")
            return
        ok, msg = self.svc.delete_product(pid)
        if not ok:
            QMessageBox.critical(self, "Delete", msg)
        self.refresh()
        # Notify other tabs (e.g., Sales)
        try:
            self.bus.event_received.emit(ROUTING_KEYS["inventory_updated"], {"source": "ui-inventory-delete", "product_id": pid})
        except Exception:
            pass

    def refresh(self):
        products = self.svc.list_products()
        # Preserve current selection index if possible
        prev_row = self.table.currentRow()
        self.table.setRowCount(0)
        for p in products:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(p.id)))
            self.table.setItem(row, 1, QTableWidgetItem(p.name))
            self.table.setItem(row, 2, QTableWidgetItem(p.sku))
            self.table.setItem(row, 3, QTableWidgetItem(f"{p.price:.2f}"))
            self.table.setItem(row, 4, QTableWidgetItem(str(p.stock)))
        # Restore previous selection if still valid, otherwise select first row
        if self.table.rowCount() > 0:
            if 0 <= prev_row < self.table.rowCount():
                self.table.setCurrentCell(prev_row, 0)
            else:
                self.table.setCurrentCell(0, 0)
        # Disable editing to avoid selection issues
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)