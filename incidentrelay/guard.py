"""Advisory evidence checklist, independent of ticket labels.
These intentionally conservative checks reflect approved runbook conditions,
not model confidence. A failed check requests human review; it never runs commands.
"""
import re

# Each runbook requires three independent diagnostic signals. Synonyms are permitted.
REQUIRED={
 "F01":(r"readiness|probe",r"404|old (?:health )?(?:path|route)|retired",r"readyz"),
 "F02":(r"redis|cache",r"pool|connection|slot",r"pending|wait|capacity|occupied|exhaust"),
 "F03":(r"explain|query plan",r"full scan|entire|whole table|rows examined|reads.*table|no useful index",r"tenant.*status|status.*tenant"),
 "F04":(r"partition",r"lag|backlog|accumulat|growing",r"key|skew"),
 "F05":(r"signat|presign|signed",r"png|octet.stream",r"mime|content.type|binary|sends octet.stream"),
 "F06":(r"gateway|edge|504",r"downstream|dependency|dependent",r"trace|timing|await|waiting|latency"),
 "F07":(r"shutdown|sigterm|termination",r"readiness|traffic|accepts requests",r"drain|active (?:requests|connections)|interrupted"),
 "F08":(r"quota|daily.limit|capacity",r"reset|next.day|new.day|yesterday",r"circuit|disabled|refus|reopen"),
 "F09":(r"same event|same.*event id|share event id|duplicate|identical operation",r"acknowledg|ack timeout|ack lost",r"unique|dedup|idempot|twice"),
 "F10":(r"timeout|old endpoint|stale",r"dns|discovery|registry",r"cache|stale|old|different|replacement"),
 "F11":(r"locale|language|regional",r"fallback|fall(?:s|ing)? back|default|lookup fails|unmatched",r"catalog|dictionary|message bundle|base.language"),
 "F12":(r"metric|histogram",r"label|dimension",r"dashboard|chart|quer"),
}

def missing_signals(fix_id,text):
    # An explicit statement that diagnostic signals are unknown is not positive evidence.
    if re.search(r"\bneither\b.*\bnor\b.*\b(?:known|available|recorded)\b|\b(?:is|are|was|were) (?:not known|not available|not recorded)\b|\bdo not know whether\b",text,re.I):
        return [0]
    groups=REQUIRED.get(fix_id)
    if not groups:
        return [0]
    return [i+1 for i,pattern in enumerate(groups) if not re.search(pattern,text,re.I)]
