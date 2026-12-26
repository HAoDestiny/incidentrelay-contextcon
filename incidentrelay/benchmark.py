"""Reproducible comparison; ground truth never sent to model."""
import argparse
import asyncio
import json
import os
from pathlib import Path
from datetime import datetime, timezone
from .fixtures import tickets, validation_tickets, FIXES, document
from .memory import connect_meko
from .model import configured_model
from .pipeline import route, seed_approved_synthetic_fixtures

def aggregate(rows):
    if not rows: return {}
    complete=all(isinstance(r.get("prompt_tokens"),int) and isinstance(r.get("completion_tokens"),int) for r in rows)
    return {"tickets":len(rows),"correct":sum(r["correct"] for r in rows),
            "accuracy":round(sum(r["correct"] for r in rows)/len(rows),4),
            "mean_ms":round(sum(r["total_ms"] for r in rows)/len(rows),1),
            "total_tokens":sum(r["prompt_tokens"]+r["completion_tokens"] for r in rows) if complete else None,
            "token_count_complete":complete}

async def run(args):
    model=configured_model()
    records=[]
    all_refs=[document(f) for f in FIXES]
    cases=validation_tickets() if args.suite=="validation" else tickets()
    async with connect_meko() as memory:
        if args.seed:
            await seed_approved_synthetic_fixtures(memory,FIXES)
        for t in cases[:args.limit]:
            # Alternate order to temper warm-model effects.
            variants=[("baseline",None),("meko",memory)]
            if int(t["id"][1:])%2==0: variants.reverse()
            for name, adapter in variants:
                row=await route(t,model, adapter, all_refs)
                records.append(row)
                print(f"{name:8} {t['id']} {row['decision']:9} verified={row['correct']}",flush=True)
            # The first occurrence simulates a human-approved fixture resolution.
            # A known reference is inserted after the ticket, not whatever the LLM proposed.
            # --seed is a distinct warm-datapack run for which initial values are not cold.
            if args.cold_start and t["phase"]=="initial":
                approved=next(f for f in FIXES if f.id==t["expected"])
                await memory.add(document(approved),"verified-runbook-agent")
            # Save progress after both runs; never silently manufacture missing values.
            output={"generated_at":datetime.now(timezone.utc).isoformat(),
                    "benchmark":"full approved history vs Meko top-3 memory retrieval",
                    "data":"synthetic fixtures", "model":model.name,"suite":args.suite,
                    "memory_run":"cold then operator-approved fixtures" if args.cold_start else "warm datapack",
                    "complete":len(records)==2*min(len(cases),args.limit),
                    "summary":{mode:aggregate([r for r in records if r["mode"]==mode]) for mode in ["full_context","meko"]},
                    "by_phase":{phase:{mode:aggregate([r for r in records if r["mode"]==mode and r["phase"]==phase]) for mode in ["full_context","meko"]} for phase in ["initial","repeat","negative"]},
                    "records":records}
            Path(args.output).parent.mkdir(parents=True,exist_ok=True)
            Path(args.output).write_text(json.dumps(output,indent=2))
        # Save observed decisions to Meko only after the paired experiment completes.
        # This prevents stored traces from becoming evidence for subsequent runs.
        byid={t["id"]:t for t in cases}
        recorded=0
        for row in records:
            if row["mode"]=="meko":
                await memory.record_turn(byid[row["ticket_id"]],row)
                recorded+=1
        output["meko_trace_turns"]=recorded
        Path(args.output).write_text(json.dumps(output,indent=2))
    print(json.dumps(output["summary"],indent=2))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seed",action="store_true",help="Write all 12 approved synthetic fixtures once into a NEW dedicated datapack.")
    mode.add_argument("--cold-start",action="store_true",help="Use a NEW empty dedicated datapack and learn the reviewed synthetic fix after each initial case.")
    mode.add_argument("--warm",action="store_true",help="Use an existing dedicated datapack already populated with these fixtures.")
    p.add_argument("--suite",choices=["pilot","validation"],default="validation")
    p.add_argument("--limit",type=int,default=44,choices=range(1,45))
    p.add_argument("--output",default="results/run.json")
    asyncio.run(run(p.parse_args()))
if __name__=="__main__": main()
