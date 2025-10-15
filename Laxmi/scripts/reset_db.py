import os
from urllib.parse import urlparse
from ims.common.config import DB_URL
from ims.common.db import init_db, engine
from ims.services.auth_service import AuthService
from ims.common.db import SessionLocal


def main():
    # Only auto-delete if SQLite file
    parsed = urlparse(DB_URL)
    if parsed.scheme == 'sqlite':
        # sqlite:///inventory.db -> path is '/inventory.db' or 'inventory.db'
        db_path = DB_URL.replace('sqlite:///', '')
        try:
            # Release file handles if any exist in this process
            engine.dispose()
        except Exception:
            pass
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
                print(f"Deleted SQLite DB file: {db_path}")
            except PermissionError:
                print(f"File is locked: {db_path}. Close the running app or any process using the DB, then re-run this script.")
                return
        else:
            print(f"SQLite DB file not found (nothing to delete): {db_path}")
        # Recreate schema and seed admin
        init_db()
        s = SessionLocal()
        try:
            AuthService(s).ensure_default_admin()
            print("Recreated schema and default admin (admin/admin123)")
        finally:
            s.close()
    else:
        print("Non-SQLite DB_URL detected. For safety, not dropping data automatically. Use your DB tooling to reset.")


if __name__ == "__main__":
    main()
