from typing import List, Optional, Tuple
import json
import uuid
from sqlalchemy.orm import Session
from ims.common.db import SessionLocal, Product, Sale, SaleItem, User, EventOutbox
from ims.common.config import ROUTING_KEYS, EXCHANGE_NAME


class SalesService:
    def __init__(self, session: Optional[Session] = None, publisher: Optional[object] = None):
        self._external_session = session
        # Deprecated direct publisher usage; events are written to outbox instead.

    def _get_session(self) -> Session:
        return self._external_session or SessionLocal()

    def create_sale(self, user: User, items: List[dict], idempotency_key: Optional[str] = None) -> Tuple[bool, str, Optional[int]]:
        """
        items: [{"product_id": int, "quantity": int}]
        Deducts stock, persists sale+items, writes events to EventOutbox for reliable publishing.
        If idempotency_key is provided and already processed, returns the existing sale.
        """
        s = self._get_session()
        close = self._external_session is None
        try:
            # Idempotency check
            if idempotency_key:
                existing = s.query(Sale).filter(Sale.idempotency_key == idempotency_key).first()
                if existing:
                    return True, "Already processed", existing.id

            # Locking is minimal since SQLite; in production use transactions/row locks.
            sale = Sale(user_id=user.id, total_amount=0, idempotency_key=idempotency_key or str(uuid.uuid4()))
            s.add(sale)
            total = 0.0
            for it in items:
                p = s.get(Product, it["product_id"])  # type: ignore
                if not p:
                    s.rollback()
                    return False, f"Product {it['product_id']} not found", None
                qty = int(it["quantity"]) or 0
                if qty <= 0:
                    s.rollback()
                    return False, "Quantity must be > 0", None
                if p.stock < qty:
                    s.rollback()
                    return False, f"Insufficient stock for {p.sku}", None
                p.stock -= qty
                si = SaleItem(sale=sale, product_id=p.id, quantity=qty, unit_price=p.price)
                s.add(si)
                total += qty * p.price
            sale.total_amount = total
            s.commit()

            # Write events to outbox for reliable publication
            evt_sale = {
                "type": "sales.completed",
                "sale_id": sale.id,
                "user": user.username,
                "total": sale.total_amount,
            }
            s.add(EventOutbox(exchange=EXCHANGE_NAME, routing_key=ROUTING_KEYS["sales_completed"], payload=json.dumps(evt_sale)))
            for it in sale.items:
                evt_inv = {
                    "type": "inventory.updated",
                    "sku": it.product.sku,
                    "delta": -it.quantity,
                    "source": "sale",
                }
                s.add(EventOutbox(exchange=EXCHANGE_NAME, routing_key=ROUTING_KEYS["inventory_updated"], payload=json.dumps(evt_inv)))
            s.commit()
            return True, "Sale completed", sale.id
        finally:
            if close:
                s.close()
