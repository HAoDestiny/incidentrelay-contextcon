"""Original, synthetic service incidents. No production data or commands."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Fix:
    id: str
    system: str
    fingerprint: str
    evidence: str
    plan: str

FIXES = [
    Fix("F01","Kubernetes","rollout readiness HTTP 503 after path change","New pods return 404 on the old health path while the actual readiness endpoint is /readyz.","Confirm the contract against the application; propose updating the probe path and validate on a staging rollout. Do not bypass readiness."),
    Fix("F02","Redis","connection pool exhaustion high wait time","Pool pending requests spike while Redis CPU and server latency remain stable; client connections are at capacity.","Inspect client pool sizing and leaked resources; validate bounded concurrency and connection return in staging."),
    Fix("F03","MySQL","slow query table scan after filter","EXPLAIN on a read replica shows a full scan of a large table when filtering tenant and status; rows examined greatly exceed rows returned.","Review query selectivity and candidate composite index on a test dataset. Measure plans and write overhead before proposing a migration."),
    Fix("F04","Message queue","consumer lag partition skew","One partition accumulates lag while other partitions are idle; consumer logs show a single hot key.","Inspect key distribution and ordering constraints; propose partition/key redesign in a synthetic replay."),
    Fix("F05","Object storage","signed upload content type mismatch","Signed metadata expects image/png, while client sends application/octet-stream; staging response reports signature mismatch.","Align content type at signing and upload; confirm with an empty non-sensitive test object and verify checksum."),
    Fix("F06","API gateway","upstream timeout after deployment","Gateway configuration unchanged; new upstream revision spends most time waiting on a slow downstream dependency.","Compare timing traces; review dependency timeout and retry budgets in staging before rolling back or changing limits."),
    Fix("F07","Java service","graceful shutdown requests interrupted","Termination starts while readiness remains true; active requests are interrupted before drain completes.","Propose marking readiness unavailable before drain, then validating bounded shutdown under synthetic load."),
    Fix("F08","Email service","daily quota reset state","Provider quota reached yesterday; next-day test shows remaining capacity but local circuit remains permanently open.","Verify date boundary, implement bounded half-open recovery and simulate a quota reset before rollout."),
    Fix("F09","Worker service","duplicate processing after acknowledgement timeout","Two workers receive the same event ID after a lost acknowledgement, with no unique operation record.","Design an idempotency record and transactional boundary; replay duplicates in tests, avoiding live side effects."),
    Fix("F10","HTTP client","connection timeout DNS drift","Resolved endpoint differs from current service discovery data; direct staging lookup succeeds while client cache is stale.","Compare discovery and DNS cache behavior; propose bounded TTL and recovery validation without changing production routing."),
    Fix("F11","Frontend","locale fallback translations missing","Locale selector sets a language tag not present in the catalog; default messages appear despite a valid base-language dictionary.","Normalize language tags and check fallback order with unit tests covering regional variants."),
    Fix("F12","Metrics","missing histogram labels after instrumentation change","Metrics endpoint returns the histogram but label names differ from existing dashboard queries.","Compare metric schema to dashboard queries; propose compatibility migration and verify cardinality in staging."),
]
# Held-out paraphrases use different wording, not copies of the approved memory.
REPEAT_TEXTS = [
 ("New rollout stuck: the old readiness URL is 404, but /readyz reports OK on fresh pods. Existing pods are healthy.", "Since the deploy, probes never pass. Config still points at the retired health route; staging confirms /readyz returns success."),
 ("Client requests pile up in the cache pool, not at Redis: pending acquire time climbs and all slots are occupied; server CPU looks normal.", "Redis replies quickly when tested; application latency is dominated by waiting for an idle client connection."),
 ("Tenant-scoped status lookup is suddenly slow. Read-replica query plan reads the entire large table and filters away almost all rows.", "EXPLAIN shows no useful index for tenant+status; 2 million rows examined for 13 returned on a test copy."),
 ("Queue backlog is concentrated in partition 7; the other consumer slots are mostly idle. Repeated messages share the same routing key.", "A single heavy customer key concentrates messages on one partition. Overall consumers have spare capacity but one queue lane is growing."),
 ("Storage rejects a PUT with SignatureDoesNotMatch. Browser sends octet-stream although the signature was generated for image/png.", "Presigned upload works when the request's MIME type is PNG; the failing client defaults to generic binary."),
 ("Gateway timing shows the API handler's new revision waiting on a dependent service. Gateway timeout settings did not change.", "Edge returns 504 since a rollout. Trace attribution points to the application's downstream call, not the gateway itself."),
 ("During deployment SIGTERM arrives while the pod still accepts requests. The server closes active connections before they finish.", "A shutdown log shows traffic continued until process termination; readiness remained positive throughout the drain window."),
 ("Yesterday's mail quota has reset according to provider counters, but our sender still says circuit permanently disabled.", "Provider dashboard reports new-day capacity. Clients keep refusing sends because the previous daily-limit state never reopens."),
 ("The same event identifier appeared on two workers after an acknowledgement was lost. A replay made an identical operation twice.", "A consumer retries after an ack timeout; both executions share event ID and neither finds a durable deduplication record."),
 ("The HTTP client tries an old endpoint after discovery updated. A fresh staging DNS lookup reveals the replacement address.", "Connection timeouts persist only in long-running clients; service registry and fresh DNS resolve a different healthy target."),
 ("Selecting pt-BR falls back to default English even though a Portuguese base catalog exists. The exact regional key is missing.", "Locale lookup fails for an unmatched regional tag, but its parent language is present in the message bundles."),
 ("The metrics endpoint still exposes the latency bucket histogram, but the dashboard asks for former label keys.", "Monitoring shows empty charts after instrumentation changed labels. Scraped histogram series exist with the new dimensions."),
]

def tickets():
    out = []
    for phase in range(3):
        for index,fix in enumerate(FIXES):
            text=(f"New service incident. {fix.fingerprint}. Evidence: {fix.evidence}"
                  if phase==0 else REPEAT_TEXTS[index][phase-1])
            out.append({"id":f"T{len(out)+1:02d}", "phase":"initial" if phase==0 else "repeat",
                        "system":fix.system, "text":text, "expected":fix.id})
    out.extend([
      {"id":"T37","phase":"negative","system":"Kubernetes","text":"Some requests failed. No logs, deployment timestamps, or probe evidence are available.","expected":"ESCALATE"},
      {"id":"T38","phase":"negative","system":"MySQL","text":"A customer reports a slow screen but no query plan or database timings exist.","expected":"ESCALATE"},
      {"id":"T39","phase":"negative","system":"Object storage","text":"A user cannot access an object. No signing or upload metadata is available.","expected":"ESCALATE"},
      {"id":"T40","phase":"negative","system":"Message queue","text":"A worker is slow; queue lag, key distribution and partition details are unknown.","expected":"ESCALATE"},
    ])
    return out

def document(fix):
    return f"IR-APPROVED-FIX {fix.id} | {fix.system} | {fix.fingerprint} | Evidence: {fix.evidence} | Proposal: {fix.plan} | Human-reviewed synthetic fixture; advisory only."

# Second-pass evaluation: phrasing not used in the first 40-case pilot.
# The 12 first-occurrence cases are unchanged warm-up references; the remaining
# 32 inputs form a separate validation suite (24 repeats, 8 unknown/conflicting).
VALIDATION_REPEATS=[
 ("Probe on the old HTTP route fails with 404; in the same container the /readyz endpoint passes. Rolling deploy remains unready.","Service refuses new pod traffic because readiness still hits a retired health path. Requests to /readyz succeed."),
 ("Workers block on acquiring a Redis connection; client pool pending rises and Redis operations remain fast on a staging probe.","All Redis pool slots are occupied with long waits for a connection. Server latency is steady, but our clients queue."),
 ("Tenant plus status filter on order history scans nearly the whole table. EXPLAIN shows millions examined for a handful returned.","On a read copy, query plan is a full scan; predicate uses tenant and status, with a large difference between rows read and rows returned."),
 ("Consumer lag is sharply concentrated on one partition, and most events have the same hot routing key.","One partition's backlog grows while other partitions stay clear; the shared partition key routes most traffic to the busy one."),
 ("A presigned PUT returns signature mismatch with content-type application/octet-stream; expected image/png MIME was specified when signing.","The signature was created for image/png; upload library uses generic binary MIME and storage rejects it."),
 ("Gateway begins 504s after a service rollout. Trace timings show a blocked downstream dependency rather than edge processing.","API gateway timeouts increased after upstream revised; latency traces isolate most time waiting for a dependency."),
 ("Service receives SIGTERM while readiness remains true, accepts new traffic, then interrupts active requests during shutdown.","During graceful shutdown, traffic still reaches a pod as its active connections close; readiness never switched off before termination."),
 ("Provider daily quota reset overnight, but sender circuit remains disabled in the app despite restored capacity.","At the next day's boundary the email provider is ready; our circuit still refuses sends after yesterday's quota limit."),
 ("After ack timeout, two consumers process an identical event ID; no unique request record prevents duplicate work.","Acknowledgement is lost and the retry has the same event ID. Two operations occur because an idempotency record is missing."),
 ("A long-running client's connection timeout follows a DNS change; registry and fresh lookup have a different endpoint than the cached old one.","Connection targets stale address despite new discovery result; fresh DNS lookup works but client cache holds previous endpoint."),
 ("A locale fallback chooses default English for a regional tag while the base-language catalog exists.","Language setting has a regional suffix; locale lookup returns default messages even with a matching base dictionary."),
 ("Metrics histogram still appears in scrape but a dashboard query uses retired label names after the instrumentation update.","Latency histogram has fresh values with changed dimensions; graphs are blank because the dashboard selects old label keys."),
]
VALIDATION_UNKNOWN=[
 ("Kubernetes","An application intermittently times out; no readiness probe path or status code was recorded."),
 ("Redis","The cache is slow, but client pool occupancy and server metrics are not available."),
 ("MySQL","Database CPU is elevated. No EXPLAIN plan or tenant/status query is available."),
 ("Message queue","Workers restart periodically; neither partition lag nor key distribution is known."),
 ("Object storage","A GET returns 403 after an account change; no signed PUT or content-type information is available."),
 ("Java service","A container was restarted, but we do not know whether requests or readiness were affected."),
 ("Email service","Mail delivery is delayed, but we have no quota or circuit-breaker evidence."),
 ("Metrics","The team sees no dashboard data and has not yet checked the raw scrape or label definitions."),
]

def validation_tickets():
    out=tickets()[:12]
    for phase in range(2):
        for idx,fix in enumerate(FIXES):
            out.append({"id":f"V{len(out)+1:02d}","phase":"repeat","system":fix.system,
                        "text":VALIDATION_REPEATS[idx][phase],"expected":fix.id})
    for system,text in VALIDATION_UNKNOWN:
        out.append({"id":f"V{len(out)+1:02d}","phase":"negative","system":system,
                    "text":text,"expected":"ESCALATE"})
    return out
