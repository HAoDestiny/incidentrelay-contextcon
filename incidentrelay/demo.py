"""Run one previously learned synthetic ticket against the actual Meko datastore."""
import argparse
import asyncio
import json
from .fixtures import tickets, validation_tickets, FIXES, document
from .memory import connect_meko
from .model import configured_model
from .pipeline import route

async def run(ticket_id):
    selected=next((t for t in (validation_tickets() if ticket_id.startswith("V") else tickets()) if t["id"]==ticket_id),None)
    if not selected:
        raise ValueError("Unknown synthetic ticket ID")
    model=configured_model()
    async with connect_meko() as memory:
        print("INCIDENTRELAY / evidence-bound support triage")
        print(f"Ticket {selected['id']} · {selected['system']}\n{selected['text']}",flush=True)
        row=await route(selected,model,memory,[document(f) for f in FIXES])
        print(json.dumps({"agent":row["agent"],"retrieved_approved_ids":row["retrieved"],
               "fallback_runbook":row["fallback_runbook"],"decision":row["decision"],
               "approved_reference":row["approved_reference"],"action_state":row["action_state"],
               "token_usage":{"prompt":row["prompt_tokens"],"generated":row["completion_tokens"]},
               "latency_ms":row["total_ms"]},indent=2))
        print("Advice only. No production action executed.")
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticket",default="V17")
    asyncio.run(run(parser.parse_args().ticket))
if __name__=="__main__":main()
