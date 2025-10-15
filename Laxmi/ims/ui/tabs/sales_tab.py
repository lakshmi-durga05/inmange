from PyQt5 import QtWidgets
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QSpinBox, QTableWidget, QTableWidgetItem, QListWidget, QMessageBox
from PyQt5.QtCore import Qt
from ims.common.config import ROUTING_KEYS
from ims.services.inventory_service import InventoryService
from ims.services.sales_service import SalesService


class SalesTab(QWidget):
    def __init__(self, user, bus):
        super().__init__()
        self.user = user
        self.bus = bus
        self.inv = InventoryService()
        self.sales = SalesService()
        self._build_ui()
        self.refresh_products()

    def _build_ui(self):
        layout = QVBoxLayout()

        # Products table
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["ID", "Name", "SKU", "Price", "Stock"])
        self.table.horizontalHeader().setStretchLastSection(True)
        # Better selection UX
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table)

        # Add to cart controls
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Qty"))
        self.qty = QSpinBox(); self.qty.setRange(1, 1000)
        row1.addWidget(self.qty)
        add_btn = QPushButton("Add to Cart")
        add_btn.clicked.connect(self._on_add_to_cart)
        row1.addWidget(add_btn)
        row1.addStretch(1)
        layout.addLayout(row1)

        # Cart list and actions
        self.cart = QListWidget()
        layout.addWidget(QLabel("Cart"))
        layout.addWidget(self.cart)

        actions = QHBoxLayout()
        clear_btn = QPushButton("Clear Cart")
        clear_btn.clicked.connect(self._on_clear_cart)
        process_btn = QPushButton("Process Sale")
        process_btn.clicked.connect(self._on_process)
        actions.addWidget(clear_btn)
        actions.addStretch(1)
        actions.addWidget(process_btn)
        layout.addLayout(actions)

        self.setLayout(layout)

    def refresh_products(self):
        products = self.inv.list_products()
        self.table.setRowCount(0)
        for p in products:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(p.id)))
            self.table.setItem(row, 1, QTableWidgetItem(p.name))
            self.table.setItem(row, 2, QTableWidgetItem(p.sku))
            self.table.setItem(row, 3, QTableWidgetItem(f"{p.price:.2f}"))
            self.table.setItem(row, 4, QTableWidgetItem(str(p.stock)))
        # Auto-select first row if nothing selected and table has rows
        if self.table.rowCount() > 0 and self.table.currentRow() < 0:
            self.table.setCurrentCell(0, 0)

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

    def _on_add_to_cart(self):
        pid = self._current_product_id()
        if not pid:
            QMessageBox.information(self, "Select", "Select a product row")
            return
        qty = int(self.qty.value())
        # Add as "pid:qty" and store data
        item = QtWidgets.QListWidgetItem(f"Product {pid} x {qty}")
        item.setData(32, {"product_id": pid, "quantity": qty})
        self.cart.addItem(item)

    def _on_clear_cart(self):
        self.cart.clear()

    def _on_process(self):
        try:
            items = []
            for i in range(self.cart.count()):
                data = self.cart.item(i).data(32)
                if data:
                    items.append(data)
            # If cart is empty, use the selected product and current Qty as a convenience
            if not items:
                sel = self.table.currentRow()
                if sel >= 0:
                    pid = int(self.table.item(sel, 0).text())
                    qty = int(self.qty.value())
                    if qty > 0:
                        items.append({"product_id": pid, "quantity": qty})
                if not items:
                    QMessageBox.information(self, "Cart", "Cart is empty. Select a product and set Qty, or add to cart.")
                    return
            ok, msg, sale_id = self.sales.create_sale(self.user, items)
            if ok:
                QMessageBox.information(self, "Sale", f"Sale #{sale_id} completed")
                self.cart.clear()
                self.refresh_products()
                # Emit local bus events to refresh other tabs immediately
                try:
                    self.bus.event_received.emit(ROUTING_KEYS["inventory_updated"], {"source": "ui-fallback"})
                    self.bus.event_received.emit(ROUTING_KEYS["sales_completed"], {"source": "ui-fallback", "sale_id": sale_id})
                except Exception:
                    pass
            else:
                QMessageBox.critical(self, "Sale", msg)
        except Exception as e:
            # Prevent tab/window from closing on unexpected backend/mq errors
            QMessageBox.critical(self, "Sale Error", f"An error occurred while processing the sale: {e}")
