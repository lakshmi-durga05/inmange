from typing import Optional, List, Tuple
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, and_
from ims.common.db import SessionLocal, Sale, SaleItem, Product


class AnalyticsService:
    def __init__(self, session: Optional[Session] = None):
        self._external_session = session

    def _get_session(self) -> Session:
        return self._external_session or SessionLocal()

    def sales_summary(self, date_from: Optional[datetime] = None, date_to: Optional[datetime] = None) -> Tuple[float, int]:
        s = self._get_session()
        close = self._external_session is None
        try:
            q_total = s.query(func.coalesce(func.sum(Sale.total_amount), 0.0))
            q_count = s.query(func.count(Sale.id))
            if date_from is not None:
                q_total = q_total.filter(Sale.created_at >= date_from)
                q_count = q_count.filter(Sale.created_at >= date_from)
            if date_to is not None:
                q_total = q_total.filter(Sale.created_at < date_to)
                q_count = q_count.filter(Sale.created_at < date_to)
            total_amount = q_total.scalar() or 0.0
            sale_count = q_count.scalar() or 0
            return float(total_amount), int(sale_count)
        finally:
            if close:
                s.close()

    def top_products(self, limit: int = 5, date_from: Optional[datetime] = None, date_to: Optional[datetime] = None) -> List[tuple]:
        s = self._get_session()
        close = self._external_session is None
        try:
            q = (
                s.query(Product.name, func.sum(SaleItem.quantity).label("qty"))
                .join(SaleItem, SaleItem.product_id == Product.id)
                .join(Sale, SaleItem.sale_id == Sale.id)
            )
            if date_from is not None:
                q = q.filter(Sale.created_at >= date_from)
            if date_to is not None:
                q = q.filter(Sale.created_at < date_to)
            rows = (
                q.group_by(Product.id)
                .order_by(desc("qty"))
                .limit(limit)
                .all()
            )
            return [(r[0], int(r[1])) for r in rows]
        finally:
            if close:
                s.close()
