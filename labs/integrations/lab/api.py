import json
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID, uuid4

import httpx
import pika
from fastapi import Header, HTTPException, Query
from fastapi.responses import JSONResponse
from fastapi_offline import FastAPIOffline
from pydantic import BaseModel

from . import store
from .broker import JOBS, broker, publish
from .catalog import IntegrationError, SearchResult, search
from .crm import Opportunity, Scenario, opportunity
from .store import Job

INVOCATION = "http://quote:8080/2015-03-31/functions/function/invocations"


@asynccontextmanager
async def lifespan(_app):
    store.initialize()
    yield


app = FastAPIOffline(
    title="PhoenixClub integration lab",
    description=(
        "Queue a catalog sync, then search the last successful Lucene index and open its Blob images. "
        "Invoke the live test-catalog quote function or create a sample repair opportunity in local Odoo."
    ),
    lifespan=lifespan,
)


@app.get("/api/health", tags=["Lab"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/catalog/jobs", status_code=202, tags=["Catalog queue"])
def queue_job(
    idempotency_key: Annotated[UUID | None, Header(description="Reuse a UUID when retrying a request.")] = None,
) -> Job:
    """Publish a new background catalog rebuild and return its job ID."""
    job_id = str(idempotency_key or uuid4())
    with store.database() as connection:
        inserted = connection.execute("INSERT OR IGNORE INTO jobs (id, status) VALUES (?, 'queued')", (job_id,))
        job = store.get_job(connection, job_id)
        if not inserted.rowcount and job.status != "enqueue_failed":
            return job
        try:
            with broker() as (_, channel):
                publish(channel, JOBS, job_id, 1)
            status, error = "queued", None
        except (pika.exceptions.AMQPError, OSError):
            status, error = "enqueue_failed", "RabbitMQ did not confirm the job"
        connection.execute(
            "UPDATE jobs SET status = ?, error = ? WHERE id = ?", (status, error, job_id),
        )
        job = store.get_job(connection, job_id)
    if error:
        raise HTTPException(503, {"id": job_id, "error": error})
    return job


@app.get("/api/catalog/jobs/{job_id}", tags=["Catalog queue"])
def job_status(job_id: UUID) -> Job:
    """Read attempts, the indexing result, or a retryable or terminal failure."""
    with store.database() as connection:
        job = store.get_job(connection, str(job_id))
    if job is None:
        raise HTTPException(404, "Catalog job was not found")
    return job


@app.get("/api/search", tags=["Catalog search"])
def search_catalog(
    q: Annotated[str, Query(min_length=1, max_length=200)],
    category_id: Annotated[int | None, Query(ge=1, le=2147483647)] = None,
    in_stock: bool = False,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> SearchResult:
    """Search names, descriptions and specifications in the current Solr index."""
    try:
        return search(store.active_job(), q, category_id, in_stock, limit)
    except IntegrationError as error:
        raise HTTPException(503, str(error)) from error


class Quote(BaseModel):
    product_id: int
    quantity: int
    unit_price: str
    total: str
    currency: str


@app.get("/api/serverless/quote", tags=["Lambda quote"], response_model=Quote)
def lambda_quote(
    product_id: Annotated[int, Query(ge=1, le=2147483647)],
    quantity: Annotated[int, Query(ge=1, le=99)] = 1,
):
    """Invoke the AWS Lambda runtime with an API Gateway HTTP API event."""
    try:
        response = httpx.post(INVOCATION, timeout=10, trust_env=False, json={
            "version": "2.0",
            "routeKey": "GET /quote",
            "queryStringParameters": {"product_id": str(product_id), "quantity": str(quantity)},
        })
        response.raise_for_status()
        result = response.json()
        status = result["statusCode"]
        body = json.loads(result["body"])
        if status == 200:
            return Quote.model_validate(body)
        if status in (404, 409, 422, 503):
            return JSONResponse(body, status_code=status)
        raise ValueError("Unexpected Lambda status code")
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise HTTPException(503, "The local Lambda runtime could not return a quote") from error


@app.put("/api/crm/repair-opportunities/{scenario}", tags=["Odoo CRM"])
def create_sample_opportunity(scenario: Scenario) -> Opportunity:
    """Create or refresh a synthetic repair opportunity with a stable Odoo ID."""
    try:
        lead = opportunity(scenario, upsert=True)
    except IntegrationError as error:
        raise HTTPException(503, str(error)) from error
    if lead is None:
        raise HTTPException(503, "Odoo created no opportunity")
    return lead


@app.get("/api/crm/repair-opportunities/{scenario}", tags=["Odoo CRM"])
def get_sample_opportunity(scenario: Scenario) -> Opportunity:
    """Read the saved opportunity's current stage directly from Odoo."""
    try:
        lead = opportunity(scenario, upsert=False)
    except IntegrationError as error:
        raise HTTPException(503, str(error)) from error
    if lead is None:
        raise HTTPException(404, "Create the sample opportunity first")
    return lead
