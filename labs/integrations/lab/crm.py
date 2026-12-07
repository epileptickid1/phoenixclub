from typing import Literal, get_args
from xmlrpc.client import Error, ServerProxy, Transport

from pydantic import BaseModel

from .catalog import IntegrationError, upstream

Scenario = Literal["controller-drift", "console-cleaning"]
SCENARIOS = {
    "controller-drift": ("Controller drift", "Demo inquiry about diagnosing intermittent stick drift."),
    "console-cleaning": ("Console cleaning", "Demo inquiry about dust removal and thermal maintenance."),
}
ORIGIN = "http://crm:8069"
DATABASE = "integration_crm"
USERNAME = "admin"
PASSWORD = "admin"
MODULE = "phoenixclub_lab"


class Opportunity(BaseModel):
    id: int
    name: str
    stage: str
    url: str


class TimedTransport(Transport):
    def make_connection(self, host):
        connection = super().make_connection(host)
        connection.timeout = 7
        return connection


def opportunity(scenario: Scenario, *, upsert: bool) -> Opportunity | None:
    if scenario not in get_args(Scenario):
        raise ValueError("Unknown sample scenario")
    external_id = "repair_" + scenario.replace("-", "_")
    with upstream("Odoo CRM is unavailable or rejected the sample opportunity", (Error, OSError, ValueError)):
        with ServerProxy(f"{ORIGIN}/xmlrpc/2/common", transport=TimedTransport()) as common:
            uid = common.authenticate(DATABASE, USERNAME, PASSWORD, {})
        if not uid:
            raise ValueError("The local CRM credentials were rejected")
        with ServerProxy(f"{ORIGIN}/xmlrpc/2/object", transport=TimedTransport()) as models:
            if upsert:
                title, description = SCENARIOS[scenario]
                imported = models.execute_kw(DATABASE, uid, PASSWORD, "crm.lead", "load", [
                    ["id", "name", "type", "description"],
                    [[f"{MODULE}.{external_id}", f"PhoenixClub lab: {title}", "opportunity", description]],
                ])
                if not imported["ids"]:
                    raise ValueError("Odoo did not import the opportunity")
                lead_id = imported["ids"][0]
            else:
                records = models.execute_kw(DATABASE, uid, PASSWORD, "ir.model.data", "search_read", [[
                    ["module", "=", MODULE], ["name", "=", external_id], ["model", "=", "crm.lead"],
                ]], {"fields": ["res_id"], "limit": 1})
                if not records:
                    return None
                lead_id = records[0]["res_id"]

            rows = models.execute_kw(DATABASE, uid, PASSWORD, "crm.lead", "read", [[lead_id]], {
                "fields": ["name", "stage_id"],
            })
    if not rows:
        return None
    row = rows[0]
    return Opportunity(
        id=row["id"], name=row["name"], stage=row["stage_id"][1] if row["stage_id"] else "Unassigned",
        url=f'http://localhost:18120/odoo/crm/{row["id"]}',
    )
