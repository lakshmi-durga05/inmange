from PyQt5 import QtWidgets, QtCore
from PyQt5.QtWidgets import QMainWindow, QMessageBox
from ims.common.stream import EventConsumer
from ims.common.config import ROUTING_KEYS
from ims.ui.tabs.inventory_tab import InventoryTab
from ims.ui.tabs.sales_tab import SalesTab
from ims.ui.tabs.analytics_tab import AnalyticsTab

class EventBus(QtCore.QObject):
    event_received = QtCore.pyqtSignal(str, object)


class MainWindow(QMainWindow):
    def __init__(self, user):
        super().__init__()
        self.setWindowTitle("Inventory Management System")
        self.user = user
        self.bus = EventBus()
        self.bus.event_received.connect(self._on_event)
        self._build_ui()
        self._start_consumer()

    def _build_ui(self):
        self.tabs = QtWidgets.QTabWidget()
        self.inventory_tab = InventoryTab(self.bus)
        self.sales_tab = SalesTab(self.user, self.bus)
        self.analytics_tab = AnalyticsTab(self.bus)

        self.tabs.addTab(self.inventory_tab, "Inventory")
        self.tabs.addTab(self.sales_tab, "Sales")
        self.tabs.addTab(self.analytics_tab, "Analytics")
        self.setCentralWidget(self.tabs)

        self.statusBar().showMessage(f"Logged in as {self.user.username} ({self.user.role})")

    def _start_consumer(self):
        try:
            self.consumer = EventConsumer(
                routing_keys=[ROUTING_KEYS["sales_completed"], ROUTING_KEYS["inventory_updated"]],
                callback=self._consume_callback,
                queue_name="ims.ui",
            )
            self.consumer.start()
        except Exception as e:
            QMessageBox.warning(self, "Stream", f"Event consumer not started: {e}")

    def _consume_callback(self, routing_key: str, message: dict):
        # Emitted from MQConsumer thread; Qt handles cross-thread signal delivery.
        self.bus.event_received.emit(routing_key, message)

    def _on_event(self, routing_key: str, message: object):
        # Refresh tabs based on event
        if routing_key == ROUTING_KEYS["inventory_updated"]:
            self.inventory_tab.refresh()
            self.sales_tab.refresh_products()
        elif routing_key == ROUTING_KEYS["sales_completed"]:
            self.analytics_tab.refresh()

    def closeEvent(self, event):
        try:
            if hasattr(self, "consumer") and self.consumer:
                self.consumer.stop()
        except Exception:
            pass
        return super().closeEvent(event)
