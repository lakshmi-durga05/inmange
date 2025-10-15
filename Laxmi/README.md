# Inventory Management System (PyQt + RabbitMQ + SQLite)

Desktop application for small businesses to manage inventory, sales, and analytics with real-time updates via RabbitMQ and secure auth using JWT + bcrypt.

## Features (MVP)
- Inventory CRUD and stock tracking
- Sales order creation and stock deduction
- Real-time events via RabbitMQ (topic exchange `ims.events`)
- Basic analytics queries
- Auth: hashed passwords, JWT, RBAC (Admin, Sales, Viewer)
- PyQt GUI: Login -> MainWindow with tabs (Inventory, Sales, Analytics)

## Tech
- PyQt5, SQLite (SQLAlchemy), RabbitMQ (pika), bcrypt, PyJWT, pandas, matplotlib

## Prerequisites
- Python 3.10+
- RabbitMQ running locally (default guest/guest)
- Erlang installed (already installed as per user)

## Setup
```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

## Configuration
- Defaults are in `ims/common/config.py`.
- Optionally create a `.env` in project root:
```
RABBITMQ_URL=amqp://guest:guest@localhost:5672/
DB_URL=sqlite:///inventory.db
JWT_SECRET=change_this_secret
```

## Run
```bash
python -m ims.app
```

First run auto-initializes DB and ensures an admin user exists:
- Username: admin
- Password: admin123 (please change in app)

## Notes
- If RabbitMQ is not running, the app will still launch; event publishing/consuming will be skipped with console warnings.
- Analytics charts are stubbed for MVP; queries work and can be extended.

## Project Structure
```
ims/
  app.py
  common/
    __init__.py
    config.py
    db.py
    mq.py
    security.py
  services/
    __init__.py
    auth_service.py
    inventory_service.py
    sales_service.py
    analytics_service.py
  ui/
    __init__.py
    login.py
    main_window.py
    tabs/
      __init__.py
      inventory_tab.py
      sales_tab.py
      analytics_tab.py
```
