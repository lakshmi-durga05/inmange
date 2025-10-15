import json
import threading
import pika
from pika.adapters.blocking_connection import BlockingChannel
from pika.exceptions import AMQPConnectionError
from ims.common.config import RABBITMQ_URL, EXCHANGE_NAME, EXCHANGE_TYPE


class MQPublisher:
    def __init__(self):
        self.connection = None
        self.channel: BlockingChannel | None = None
        try:
            self.connection = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
            self.channel = self.connection.channel()
            self.channel.exchange_declare(exchange=EXCHANGE_NAME, exchange_type=EXCHANGE_TYPE, durable=True)
        except AMQPConnectionError:
            print("[MQPublisher] RabbitMQ not available. Publishing disabled.")

    def publish(self, routing_key: str, message: dict):
        if not self.channel:
            return
        try:
            body = json.dumps(message).encode()
            self.channel.basic_publish(exchange=EXCHANGE_NAME, routing_key=routing_key, body=body)
        except Exception as e:
            # Degrade gracefully: log and disable publisher to avoid crashing UI flows
            print(f"[MQPublisher] Publish failed ({routing_key}): {e}. Disabling publisher.")
            try:
                if self.connection:
                    self.connection.close()
            except Exception:
                pass
            self.channel = None
            self.connection = None

    def close(self):
        try:
            if self.connection:
                self.connection.close()
        except Exception:
            pass


class MQConsumer(threading.Thread):
    def __init__(self, queue_name: str, routing_keys: list[str], callback):
        super().__init__(daemon=True)
        self.queue_name = queue_name
        self.routing_keys = routing_keys
        self.callback = callback
        self._stop = threading.Event()
        self.connection = None
        self.channel: BlockingChannel | None = None

    def run(self):
        try:
            self.connection = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
            self.channel = self.connection.channel()
            self.channel.exchange_declare(exchange=EXCHANGE_NAME, exchange_type=EXCHANGE_TYPE, durable=True)
            q = self.channel.queue_declare(queue=self.queue_name, durable=True)
            for key in self.routing_keys:
                self.channel.queue_bind(exchange=EXCHANGE_NAME, queue=self.queue_name, routing_key=key)
            for method, properties, body in self.channel.consume(self.queue_name, inactivity_timeout=1):
                if self._stop.is_set():
                    break
                if body is None:
                    continue
                try:
                    msg = json.loads(body.decode())
                    self.callback(method.routing_key, msg)
                finally:
                    self.channel.basic_ack(method.delivery_tag)
        except AMQPConnectionError:
            print("[MQConsumer] RabbitMQ not available. Consuming disabled.")
        finally:
            if self.connection:
                self.connection.close()

    def stop(self):
        self._stop.set()
