from typing import List, Optional, Tuple
import json
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from ims.common.db import SessionLocal, Product, EventOutbox
from ims.common.config import ROUTING_KEYS, EXCHANGE_NAME


class InventoryService:
    def __init__(self, session: Optional[Session] = None, publisher: Optional[object] = None):
        self._external_session = session
        # Deprecated direct publisher usage; events are written to outbox instead.

    def _get_session(self) -> Session:
        return self._external_session or SessionLocal()

    def add_product(self, name: str, sku: str, price: float, stock: int = 0) -> Tuple[bool, str]:
        s = self._get_session()
        close = self._external_session is None
        try:
            p = Product(name=name, sku=sku, price=price, stock=stock)
            s.add(p)
            s.commit()
            evt = {"type": "inventory.updated", "sku": sku, "delta": stock, "source": "create"}
            s.add(EventOutbox(exchange=EXCHANGE_NAME, routing_key=ROUTING_KEYS["inventory_updated"], payload=json.dumps(evt)))
            s.commit()
            return True, "Product added"
        except IntegrityError:
            s.rollback()
            return False, "SKU already exists"
        finally:
            if close:
                s.close()

    def list_products(self) -> List[Product]:
        s = self._get_session()
        close = self._external_session is None
        try:
            return s.query(Product).order_by(Product.created_at.desc()).all()
        finally:
            if close:
                s.close()

    def update_product(self, product_id: int, name: Optional[str] = None, price: Optional[float] = None) -> Tuple[bool, str]:
        s = self._get_session()
        close = self._external_session is None
        try:
            p = s.get(Product, product_id)
            if not p:
                return False, "Not found"
            if name is not None:
                p.name = name
            if price is not None:
                p.price = price
            s.commit()
            return True, "Updated"
        finally:
            if close:
                s.close()

    def delete_product(self, product_id: int) -> Tuple[bool, str]:
        s = self._get_session()
        close = self._external_session is None
        try:
            p = s.get(Product, product_id)
            if not p:
                return False, "Not found"
            sku = p.sku
            s.delete(p)
            s.commit()
            evt = {"type": "inventory.updated", "sku": sku, "delta": 0, "source": "delete"}
            s.add(EventOutbox(exchange=EXCHANGE_NAME, routing_key=ROUTING_KEYS["inventory_updated"], payload=json.dumps(evt)))
            s.commit()
            return True, "Deleted"
        finally:
            if close:
                s.close()

    def adjust_stock(self, product_id: int, delta: int) -> Tuple[bool, str]:
        s = self._get_session()
        close = self._external_session is None
        try:
            p = s.get(Product, product_id)
            if not p:
                return False, "Not found"
            p.stock = max(0, p.stock + delta)
            s.commit()
            evt = {"type": "inventory.updated", "sku": p.sku, "delta": delta, "source": "adjust"}
            s.add(EventOutbox(exchange=EXCHANGE_NAME, routing_key=ROUTING_KEYS["inventory_updated"], payload=json.dumps(evt)))
            s.commit()
            return True, "Stock adjusted"
        finally:
            if close:
                s.close()
