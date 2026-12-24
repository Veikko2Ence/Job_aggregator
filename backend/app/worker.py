"""Background tasks. Persistent schedule state lives in MySQL."""
import logging
from time import monotonic
from threading import Event, Thread

from app.services import cleanup, collection, notifications

log = logging.getLogger("jobagg.worker")


def periodically(task, interval):
    wait = Event()
    while True:
        started = monotonic()
        try:
            result = task()
            if result is not None and (result or task is cleanup.tick):
                log.info("%s: %s", task.__module__, result)
        except Exception:
            log.exception("Task failed: %s", task.__module__)
        # Include task duration in the poll period rather than drifting on every query.
        wait.wait(max(0, interval - (monotonic() - started)))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    # Slow remote APIs must not delay cleanup or notification delivery.
    for task, seconds in [(cleanup.tick, 60), (notifications.process_notifications, 30)]:
        Thread(target=periodically, args=(task, seconds), daemon=True).start()
    periodically(collection.tick, collection.POLL_SECONDS)
