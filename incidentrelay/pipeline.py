"""Evidence-bounded workflow with explicit retrieval and human approval gates."""
from __future__ import annotations
import re
import time
from .fixtures import document
from .guard import missing_signals

ID=re.compile(r"^IR-APPROVED-FIX (F\d{2})\b")
def evidence_ids(evidence):
    return [m.group(1) for item in evidence if (m:=ID.match(item))]

async def route(ticket, model, memory=None, full_context=None):
    started=time.perf_counter()
    sequence=int(ticket["id"][1:])
    wave=(sequence-1)//12
    actor="triage-agent" if (sequence+wave)%2 else "support-agent"
    search_started=time.perf_counter()
    canonical=set(full_context or [])
    retrieved=await memory.search(ticket["system"]+" "+ticket["text"],actor) if memory else []
    # Whitelist exact source records for the synthetic trial. In production, use a signed registry.
    # Do not classify failed search as an empty result; the memory adapter raises on API error.
    matched=[item for item in retrieved if item in canonical and f"| {ticket['system']} |" in item]
    fallback=bool(memory and not matched)
    refs=matched if memory and matched else list(full_context or [])
    retrieval_ms=round((time.perf_counter()-search_started)*1000,1)
    available=set(evidence_ids(refs))
    result=await model.decide("Reported service: "+ticket["system"]+"\n"+ticket["text"],refs)
    proposed=result["decision"]
    if proposed != "ESCALATE" and proposed not in available:
        result.update(decision="ESCALATE",reason="Guardrail: proposed fix missing from retrieved approved evidence.")
    missing=missing_signals(result["decision"],ticket["text"]) if result["decision"]!="ESCALATE" else []
    if missing:
        result.update(decision="ESCALATE",reason="Guardrail: approved runbook's required observable evidence was incomplete.")
    chosen=next((r for r in refs if ID.match(r) and ID.match(r).group(1)==result["decision"]),None)
    if chosen:
        result["approved_reference"]=chosen
        result["reason"]="Proposed from approved reference "+result["decision"]+". Validate its evidence before any action."
    else:
        result["approved_reference"]=None
    return {"ticket_id":ticket["id"], "phase":ticket["phase"],"system":ticket["system"],
            "agent":actor, "retrieved":sorted(evidence_ids(matched)), "provided_refs":sorted(available),
            "fallback_runbook":fallback, "missing_signal_groups":missing, "tool_steps":2 if memory else 1, "mode":"meko" if memory else "full_context",
            **result, "retrieval_ms":retrieval_ms,"total_ms":round((time.perf_counter()-started)*1000,1),
            "correct":result["decision"]==ticket["expected"],"expected":ticket["expected"],
            "action_state":"PROPOSED_ONLY" if result["decision"]!="ESCALATE" else "HUMAN_REVIEW"}

async def seed_approved_synthetic_fixtures(memory, fixes):
    """All entries are approved synthetic references; never approve an LLM suggestion.
    The write agent differs from downstream triage/read agents."""
    for fix in fixes:
        await memory.add(document(fix), "verified-runbook-agent")
