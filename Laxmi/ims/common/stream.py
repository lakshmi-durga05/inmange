from __future__ import annotations
import json
import threading
from typing import Callable, List, Optional

from ims.common.config import STREAM_BACKEND, RABBITMQ_URL, EXCHANGE_NAME, EXCHANGE_TYPE, KAFKA_BOOTSTRAP, KAFKA_GROUP_ID

# RabbitMQ adapters (reuse existing)
try:
    import pika  # type: ignore
    from pika.adapters.blocking_connection import BlockingChannel
    from pika.exceptions import AMQPConnectionError
except Exception:  # pragma: no cover
    pika = None

# Kafka adapters
try:
    from kafka import KafkaProducer, KafkaConsumer  # type: ignore
except Exception:  # pragma: no cover
    KafkaProducer = None
    KafkaConsumer = None


class EventPublisher:
    def __init__(self):
        self.backend = STREAM_BACKEND
        # Flags to indicate which transports are active
        use_rabbit = self.backend in ("rabbitmq", "both")
        use_kafka = self.backend in ("kafka", "both")

        if use_rabbit:
            self._conn = None
            self._chan: Optional[BlockingChannel] = None
            if pika is not None:
                try:
                    self._conn = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
                    self._chan = self._conn.channel()
                    self._chan.exchange_declare(exchange=EXCHANGE_NAME, exchange_type=EXCHANGE_TYPE, durable=True)
                except Exception:
                    self._conn = None
                    self._chan = None
        else:
            self._conn = None
            self._chan = None

        if use_kafka:
            self._producer: Optional[KafkaProducer] = None
            if KafkaProducer is not None:
                try:
                    self._producer = KafkaProducer(bootstrap_servers=KAFKA_BOOTSTRAP, value_serializer=lambda v: json.dumps(v).encode())
                except Exception:
                    self._producer = None
        else:
            self._producer = None

    def publish(self, routing_key: str, message: dict):
        # Publish to RabbitMQ if available
        if self._chan:
            try:
                body = json.dumps(message).encode()
                self._chan.basic_publish(exchange=EXCHANGE_NAME, routing_key=routing_key, body=body)
            except Exception:
                pass
        # Publish to Kafka if available
        if self._producer:
            try:
                self._producer.send(routing_key, message)
                self._producer.flush(1)
            except Exception:
                pass

    def close(self):
        try:
            if self._conn:
                self._conn.close()
        except Exception:
            pass
        try:
            if self._producer:
                self._producer.flush()
                self._producer.close()
        except Exception:
            pass


class EventConsumer(threading.Thread):
    def __init__(self, routing_keys: List[str], callback: Callable[[str, dict], None], queue_name: str = "ims.ui"):
        super().__init__(daemon=True)
        self.backend = STREAM_BACKEND
        self.routing_keys = routing_keys
        self.callback = callback
        self.queue_name = queue_name
        self._stop = threading.Event()
        # RabbitMQ
        self._conn = None
        self._chan = None
        # Kafka
        self._kconsumer: Optional[KafkaConsumer] = None

    def run(self):
        if self.backend == "rabbitmq":
            if pika is None:
                return
            try:
                self._conn = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
                self._chan = self._conn.channel()
                self._chan.exchange_declare(exchange=EXCHANGE_NAME, exchange_type=EXCHANGE_TYPE, durable=True)
                self._chan.queue_declare(queue=self.queue_name, durable=True)
                for key in self.routing_keys:
                    self._chan.queue_bind(exchange=EXCHANGE_NAME, queue=self.queue_name, routing_key=key)
                for method, properties, body in self._chan.consume(self.queue_name, inactivity_timeout=1):
                    if self._stop.is_set():
                        break
                    if body is None:
                        continue
                    try:
                        msg = json.loads(body.decode())
                        self.callback(method.routing_key, msg)
                    except Exception:
                        pass
            except Exception:
                pass
        else:  # kafka
            if KafkaConsumer is None:
                return
            try:
                self._kconsumer = KafkaConsumer(*self.routing_keys, bootstrap_servers=KAFKA_BOOTSTRAP, group_id=KAFKA_GROUP_ID, value_deserializer=lambda b: json.loads(b.decode()), enable_auto_commit=True, auto_offset_reset="earliest")
                while not self._stop.is_set():
                    records = self._kconsumer.poll(timeout_ms=1000)
                    for tp, msgs in records.items():
                        for m in msgs:
                            try:
                                topic = m.topic
                                self.callback(topic, m.value)
                            except Exception:
                                pass
            except Exception:
                pass

    def stop(self):
        self._stop.set()
        try:
            if self.backend == "rabbitmq" and self._conn:
                self._conn.close()
            if self.backend == "kafka" and self._kconsumer:
                self._kconsumer.close()
        except Exception:
            pass
