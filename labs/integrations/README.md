# PhoenixClub integration lab

This separate Compose project demonstrates B3, B4 and B8 and the local variants of B7 and C19. It uses the public, read-only catalog of the isolated PhoenixClub test shop. The API and worker receive no shop credentials.

| Task | Demo |
| --- | --- |
| B3 | Create a sample repair opportunity in Odoo CRM by XML-RPC. Read its current stage and open the record in Odoo. |
| B4 | Search the test catalog using Apache Solr and Lucene. Search all terms in names, descriptions and specifications, with a higher weight for names and filters for category and stock. |
| B8 | Submit a catalog rebuild to RabbitMQ. The worker pulls product pages, mirrors photos, indexes products and reports attempts and outcome. |
| B7 (local) | Invoke a function in AWS Lambda Runtime Interface Emulator to calculate a quote using the current price and stock from the test shop. It accepts an API Gateway HTTP API v2 event. |
| C19 (local) | Product photos in search results are served by Azurite using the Azure Blob Storage protocol. The URLs use content-addressed names and immutable cache headers. |

## Start

Run from the repository root in PowerShell. If the test shop is already running, start with the third command.

```powershell
.\backend\venv\Scripts\python.exe tests/backend/create_env.py
docker compose --env-file .envs/test.env -p phoenixclub-check up --build -d --wait
docker compose -f labs/integrations/compose.yaml up --build -d --wait
```

Open [the lab API in Swagger](http://localhost:18102/docs). The initial Odoo startup installs CRM and can take a few minutes. Check `docker compose -f labs/integrations/compose.yaml logs crm` if the CRM endpoint returns 503 during startup.

## Queue a sync and search

```powershell
$lab = 'http://localhost:18102/api'
$job = Invoke-RestMethod -Method Post -Uri "$lab/catalog/jobs"
Invoke-RestMethod -Uri "$lab/catalog/jobs/$($job.id)"
Invoke-RestMethod -Uri "$lab/search?q=PlayStation&in_stock=true"
```

Poll the job until it returns `succeeded` and substitute a term from your test catalog. The verification script below creates and removes its own temporary product and category. Each hit provides a direct Blob URL and the source product API URL. An optional `Idempotency-Key` UUID on the POST lets you retry the request and get the same job.

The worker publishes timed retries and failed jobs through RabbitMQ. The [local RabbitMQ console](http://localhost:18123) uses the lab login `lab` / `lab-rabbit-local`. Inspect `catalog.jobs`, `catalog.retry` and `catalog.failed` under **Queues and Streams**. A failed task keeps the previous complete search generation active. A successful rebuild makes the collected test-catalog snapshot visible at once, including edits and removals. The activation pointer and job history persist in SQLite. Photo writes are idempotent, and redundant staging generations are removed after successful syncs.

## Quote a product and open CRM

Use a product ID from the test catalog in place of `1`.

```powershell
Invoke-RestMethod -Uri "$lab/serverless/quote?product_id=1&quantity=2"

$lead = Invoke-RestMethod -Method Put -Uri "$lab/crm/repair-opportunities/controller-drift"
$lead
Invoke-RestMethod -Uri "$lab/crm/repair-opportunities/controller-drift"
```

Open the `url` in the CRM response and sign into [local Odoo](http://localhost:18120) with `admin` / `admin`. The supported example scenarios are `controller-drift` and `console-cleaning`. Move the opportunity to another stage in Odoo and run the GET again to see the change. Repeating the PUT reuses the existing Odoo record.

The quote endpoint returns 404 for missing products and 409 when requested stock is unavailable. To invoke the local runtime directly, send the same HTTP API v2 event as the lab gateway.

```powershell
$event = @{
    version = '2.0'
    routeKey = 'GET /quote'
    queryStringParameters = @{ product_id = '1'; quantity = '2' }
}
Invoke-RestMethod -Method Post -ContentType 'application/json' -Body ($event | ConvertTo-Json) -Uri 'http://localhost:18122/2015-03-31/functions/function/invocations'
```

## Verify

```powershell
.\backend\venv\Scripts\python.exe labs/integrations/tests/verify.py
```

The test uses isolated staff credentials only to create and delete temporary catalog fixtures. It checks publication and duplicate submission, Lucene indexing and filters, edited/deleted products, exact image bytes over Blob HTTP, the direct Lambda runtime response and the Odoo read/write round trip. The two CRM opportunities are stable, reusable synthetic examples.

To exercise retry and terminal failure with a completed generation already active, stop Azurite during the second verification run. The last sync stays searchable because Solr remains running.

```powershell
docker compose -f labs/integrations/compose.yaml stop azurite
try {
    .\backend\venv\Scripts\python.exe labs/integrations/tests/verify.py --expect-azurite-failure
} finally {
    docker compose -f labs/integrations/compose.yaml start azurite
}
```

The containers and data belong to this lab. Stop them with `docker compose -f labs/integrations/compose.yaml down`. The command retains the lab volumes.

## Scope

The worker and function use the test shop's Nginx frontend on the `phoenixclub-check_frontend` network. The catalog endpoint uses offset pagination, so run a new sync after concurrent edits settle. The lab checks totals and duplicate IDs during pagination, supports up to 5,000 test products and keeps uploaded copies by content hash. Solr keeps the two latest successful generations to protect in-progress reads. The quote reflects stock at the time of the public read. It does not reserve inventory.

The Blob and Lambda services are local emulators. A cloud deployment, hosted CDN, real CRM data and real account credentials are outside this demo. Service ports are bound to loopback and the local service credentials are intended for this demo.

Official references [Solr reference guide](https://solr.apache.org/guide/solr/9_9/index.html), [RabbitMQ queues](https://www.rabbitmq.com/docs/queues), [Azurite](https://learn.microsoft.com/en-us/azure/storage/common/storage-use-azurite), [AWS Lambda Python images](https://docs.aws.amazon.com/lambda/latest/dg/python-image.html) and [Odoo 18 external API](https://www.odoo.com/documentation/18.0/developer/reference/external_api.html).
