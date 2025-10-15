from ims.common.db import SessionLocal, Product, User
from ims.common.db import init_db
from ims.services.auth_service import AuthService
from ims.services.inventory_service import InventoryService
from ims.services.sales_service import SalesService
from ims.services.analytics_service import AnalyticsService


def main():
    init_db()
    s = SessionLocal()
    try:
        # Ensure admin exists and fetch
        auth = AuthService(s)
        auth.ensure_default_admin()
        user = s.query(User).filter_by(username="admin").first()

        inv = InventoryService(s)
        sales = SalesService(s)
        analytics = AnalyticsService(s)

        # Upsert a product TEST-001
        sku = "TEST-001"
        p = s.query(Product).filter_by(sku=sku).first()
        if p is None:
            ok, msg = inv.add_product(name="Test Product", sku=sku, price=100.0, stock=10)
            print(f"Add product: {ok}, {msg}")
            p = s.query(Product).filter_by(sku=sku).first()
        else:
            # Ensure stock is at least 10
            if p.stock < 10:
                inv.adjust_stock(p.id, 10 - p.stock)
        print(f"Product ID={p.id}, SKU={p.sku}, Price={p.price}, Stock={p.stock}")

        # Create a sale of quantity 2
        ok, msg, sale_id = sales.create_sale(user, items=[{"product_id": p.id, "quantity": 2}])
        print(f"Create sale: {ok}, {msg}, sale_id={sale_id}")

        # Reload product and print stock
        p2 = s.get(Product, p.id)
        print(f"Post-sale stock for {p2.sku}: {p2.stock}")

        # Analytics
        total, count = analytics.sales_summary()
        top = analytics.top_products()
        print(f"Analytics summary: sales_count={count}, total_amount={total}")
        print("Top products:")
        for name, qty in top:
            print(f" - {name}: {qty}")

    finally:
        s.close()


if __name__ == "__main__":
    main()
