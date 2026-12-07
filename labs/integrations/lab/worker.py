import json
import logging
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pika

from . import store
from .broker import FAILED, JOBS, MAX_ATTEMPTS, RETRY, broker, publish
from .catalog import IntegrationError, purge_stale, sync_catalog

LOG = logging.getLogger("catalog-worker")


def rebuild(job_id: str) -> str | None:
    try:
        products, images = sync_catalog(job_id)
    except IntegrationError as error:
        LOG.warning("Job %s failed: %s", job_id, error)
        return str(error)
    except Exception as error:
        LOG.error("Job %s failed unexpectedly (%s)", job_id, type(error).__name__)
        return "Unexpected catalog sync failure"

    keep = store.activate(job_id, products, images)
    LOG.info("Job %s indexed %s products and %s image references", job_id, products, images)
    try:
        purge_stale(keep)
    except IntegrationError as error:
        LOG.warning("Job %s completed. Stale index cleanup will run on the next sync: %s", job_id, error)
    return None


def consume():
    with broker() as (connection, channel), ThreadPoolExecutor(max_workers=1) as pool:
        pending = None

        def receive(ch, method, properties, body):
            nonlocal pending
            try:
                envelope = json.loads(body)
                job_id = str(UUID(envelope["job_id"]))
                attempt = envelope["attempt"]
                if properties.message_id != job_id or type(attempt) is not int or not 1 <= attempt <= MAX_ATTEMPTS:
                    raise ValueError("Invalid envelope")
            except (KeyError, ValueError, TypeError, AttributeError):
                LOG.warning("Discarding malformed message on %s", JOBS)
                ch.basic_ack(method.delivery_tag)
                return
            if not store.start_delivery(job_id, attempt):
                ch.basic_ack(method.delivery_tag)
                return
            pending = (method.delivery_tag, job_id, attempt, pool.submit(rebuild, job_id))

        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(JOBS, on_message_callback=receive)
        LOG.info("Listening for catalog jobs")
        while connection.is_open and channel.is_open:
            connection.process_data_events(time_limit=0.2)
            if pending is None or not pending[3].done():
                continue
            delivery_tag, job_id, attempt, result = pending
            error = result.result()
            if error and attempt < MAX_ATTEMPTS:
                publish(channel, RETRY, job_id, attempt + 1, error)
                store.finish_delivery(job_id, "retrying", error)
            elif error:
                publish(channel, FAILED, job_id, attempt, error)
                store.finish_delivery(job_id, "failed", error)
            channel.basic_ack(delivery_tag)
            pending = None


def main():
    logging.basicConfig(level=logging.INFO, format="%(name)s %(levelname)s %(message)s")
    logging.getLogger("pika").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("azure").setLevel(logging.WARNING)
    store.initialize()
    while True:
        try:
            consume()
        except (pika.exceptions.AMQPError, OSError, sqlite3.Error) as error:
            LOG.warning("Catalog worker reconnecting after %s", type(error).__name__)
        time.sleep(2)


if __name__ == "__main__":
    main()
