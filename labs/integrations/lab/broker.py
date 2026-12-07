import os
from contextlib import contextmanager
from json import dumps

import pika

JOBS = "catalog.jobs"
RETRY = "catalog.retry"
FAILED = "catalog.failed"
MAX_ATTEMPTS = 3


@contextmanager
def broker():
    parameters = pika.URLParameters(os.environ["BROKER_URL"])
    parameters.heartbeat = 30
    parameters.socket_timeout = 5
    parameters.stack_timeout = 10
    parameters.blocked_connection_timeout = 5
    with pika.BlockingConnection(parameters) as connection:
        channel = connection.channel()
        channel.queue_declare(JOBS, durable=True, arguments={"x-single-active-consumer": True})
        channel.queue_declare(RETRY, durable=True, arguments={
            "x-message-ttl": 2000,
            "x-dead-letter-exchange": "",
            "x-dead-letter-routing-key": JOBS,
        })
        channel.queue_declare(FAILED, durable=True)
        channel.confirm_delivery()
        yield connection, channel


def publish(channel, queue: str, job_id: str, attempt: int, error: str | None = None):
    channel.basic_publish(
        exchange="",
        routing_key=queue,
        body=dumps({"job_id": job_id, "attempt": attempt, "error": error}),
        properties=pika.BasicProperties(
            delivery_mode=pika.DeliveryMode.Persistent,
            content_type="application/json",
            message_id=job_id,
        ),
        mandatory=True,
    )
