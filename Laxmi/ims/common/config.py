import os
from dotenv import load_dotenv

load_dotenv()

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
DB_URL = os.getenv("DB_URL", "sqlite:///inventory.db")
JWT_SECRET = os.getenv("JWT_SECRET", "change_this_secret")
JWT_ALG = "HS256"

EXCHANGE_NAME = "ims.events"
EXCHANGE_TYPE = "topic"

# Streaming backend: 'rabbitmq', 'kafka', or 'both'
STREAM_BACKEND = os.getenv("STREAM_BACKEND", "rabbitmq").lower()
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
KAFKA_GROUP_ID = os.getenv("KAFKA_GROUP_ID", "ims-ui")

ROUTING_KEYS = {
    "sales_completed": "sales.completed",
    "inventory_updated": "inventory.updated",
}

  
  