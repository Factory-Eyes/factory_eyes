"""Sending to Kafka, and the background forwarder that drains the outbox."""
import logging
import threading
from typing import Protocol

from .outbox import Outbox

logger = logging.getLogger("gateway.forwarder")

Message = tuple[str, str | None, bytes]  # (topic, key, value)


class Publisher(Protocol):
    def send_batch(self, messages: list[Message], timeout_s: float) -> list[bool]:
        """Send in order. Return, per message, True only if Kafka confirmed delivery."""
        ...


class KafkaPublisher:
    def __init__(self, bootstrap: str):
        # Imported here so the tests (which use a fake publisher) don't need a Kafka client.
        from confluent_kafka import Producer

        self._producer = Producer({
            "bootstrap.servers": bootstrap,
            "enable.idempotence": True,     # no duplicates from retries, keeps order per partition
            "acks": "all",
            "message.timeout.ms": 10000,    # give up after 10 s, so an outage is noticed quickly
            "linger.ms": 5,
        })

    def send_batch(self, messages: list[Message], timeout_s: float) -> list[bool]:
        results: list[bool | None] = [None] * len(messages)

        def on_delivery(index: int):
            def callback(err, _msg):
                results[index] = err is None
            return callback

        for i, (topic, key, value) in enumerate(messages):
            while True:
                try:
                    self._producer.produce(topic, key=key, value=value, on_delivery=on_delivery(i))
                    break
                except BufferError:          # local queue full: let it send, then retry
                    self._producer.poll(0.1)
        self._producer.flush(timeout_s)
        return [r is True for r in results]


class Forwarder:
    """Moves rows from the outbox to Kafka. Deletes a row only after delivery is confirmed."""

    def __init__(self, outbox: Outbox, publisher: Publisher, batch_size: int = 500):
        self.outbox = outbox
        self.publisher = publisher
        self.batch_size = batch_size
        self.kafka_ok = True
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def drain_once(self, timeout_s: float = 15.0) -> int:
        """Send one batch. Return how many were delivered."""
        rows = self.outbox.peek(self.batch_size)
        if not rows:
            return 0
        results = self.publisher.send_batch([(t, k, v) for _, t, k, v in rows], timeout_s)
        delivered = [row[0] for row, ok in zip(rows, results, strict=True) if ok]
        self.outbox.delete(delivered)
        self.kafka_ok = len(delivered) == len(rows)
        if not self.kafka_ok:
            logger.warning("Kafka delivery failed for %d of %d events; they stay buffered",
                           len(rows) - len(delivered), len(rows))
        return len(delivered)

    def _run(self) -> None:
        backoff = 0.5
        while not self._stop.is_set():
            try:
                sent = self.drain_once()
            except Exception:  # never let the thread die; the events are safe in the outbox
                logger.exception("forwarder error")
                self.kafka_ok = False
                sent = 0
            if not self.kafka_ok:
                self._stop.wait(backoff)
                backoff = min(backoff * 2, 10.0)
            else:
                backoff = 0.5
                if sent == 0:
                    self._stop.wait(0.2)

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="forwarder", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
