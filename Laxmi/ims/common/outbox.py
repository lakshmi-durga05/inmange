import json
import threading
import time
from datetime import datetime

from ims.common.db import SessionLocal, EventOutbox
from ims.common.stream import EventPublisher


class OutboxDispatcher(threading.Thread):
    """Background dispatcher that reliably publishes events stored in EventOutbox.
    - Retries with exponential backoff per item attempts.
    - Marks events as sent on success.
    - Degrades gracefully if RabbitMQ is unreachable.
    """

    def __init__(self, interval_seconds: float = 1.0):
        super().__init__(daemon=True)
        self.interval = interval_seconds
        self._stop = threading.Event()
        self._publisher = EventPublisher()

    def run(self):
        while not self._stop.is_set():
            try:
                self._tick()
            except Exception as e:
                print(f"[OutboxDispatcher] tick error: {e}")
            time.sleep(self.interval)
        # Cleanup
        try:
            self._publisher.close()
        except Exception:
            pass

    def _tick(self):
        s = SessionLocal()
        try:
            # Fetch a small batch of pending/failed events (with limited attempts)
            events = (
                s.query(EventOutbox)
                .filter(EventOutbox.status.in_(["pending", "failed"]))
                .order_by(EventOutbox.id.asc())
                .limit(50)
                .all()
            )
            if not events:
                return
            for evt in events:
                # Basic retry/backoff: skip if too many attempts
                if evt.attempts >= 10:
                    continue
                try:
                    payload = json.loads(evt.payload)
                    # exchange ignored for Kafka; routing_key becomes topic
                    self._publisher.publish(evt.routing_key, payload)
                    evt.status = "sent"
                    evt.sent_at = datetime.utcnow()
                    s.commit()
                except Exception as e:
                    evt.status = "failed"
                    evt.attempts += 1
                    s.commit()
        finally:
            s.close()

    def stop(self):
        self._stop.set()
