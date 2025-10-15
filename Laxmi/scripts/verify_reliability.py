import time
import uuid
from ims.common.db import SessionLocal, init_db, Product, User, EventOutbox
from ims.services.auth_service import AuthService
from ims.services.inventory_service import InventoryService
from ims.services.sales_service import SalesService
from ims.common.outbox import OutboxDispatcher


def main():
    init_db()
    s = SessionLocal()
    try:
        # Ensure admin
        auth = AuthService(s)
        auth.ensure_default_admin()
        user = s.query(User).filter_by(username="admin").first()

        # Ensure product
        sku = "VER-ITEM"
        inv = InventoryService(s)
        p = s.query(Product).filter_by(sku=sku).first()
        if p is None:
            inv.add_product("Verify Item", sku, 10.0, 5)
            p = s.query(Product).filter_by(sku=sku).first()
        print(f"Product: id={p.id}, sku={p.sku}, stock={p.stock}")

        # Idempotency test
        sales = SalesService(s)
        key = "idem-" + str(uuid.uuid4())
        ok1, msg1, sale_id1 = sales.create_sale(user, [{"product_id": p.id, "quantity": 1}], idempotency_key=key)
        ok2, msg2, sale_id2 = sales.create_sale(user, [{"product_id": p.id, "quantity": 1}], idempotency_key=key)
        print("First sale:", ok1, msg1, sale_id1)
        print("Second sale (same key):", ok2, msg2, sale_id2)
        assert sale_id1 == sale_id2, "Idempotency failed: sale IDs differ"

        # Outbox status BEFORE dispatch
        pending_before = s.query(EventOutbox).filter(EventOutbox.status != 'sent').count()
        sent_before = s.query(EventOutbox).filter(EventOutbox.status == 'sent').count()
        print(f"Outbox before dispatch - pending/failed: {pending_before}, sent: {sent_before}")
    finally:
        s.close()

    # Run dispatcher briefly to publish events (requires RabbitMQ running)
    disp = OutboxDispatcher(interval_seconds=0.5)
    disp.start()
    time.sleep(3)
    disp.stop()
    time.sleep(1)

    s2 = SessionLocal()
    try:
        pending_after = s2.query(EventOutbox).filter(EventOutbox.status != 'sent').count()
        sent_after = s2.query(EventOutbox).filter(EventOutbox.status == 'sent').count()
        print(f"Outbox after dispatch - pending/failed: {pending_after}, sent: {sent_after}")
    finally:
        s2.close()


if __name__ == "__main__":
    main()
