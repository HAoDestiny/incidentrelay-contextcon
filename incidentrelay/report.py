"""Create a standalone, offline-readable evidence dashboard from real benchmark JSON."""
import argparse
import html
import json
from pathlib import Path
from .fixtures import tickets, validation_tickets

def report(data=None):
    data=data or {}
    s=data.get("summary",{})
    base=s.get("full_context",{}); mem=s.get("meko",{})
    bt,mt=base.get("total_tokens"),mem.get("total_tokens")
    good=bool(data.get("complete"))
    reduction=f"{100*(bt-mt)/bt:.1f}%" if good and bt and mt is not None else "Pending"
    def safe(x):return html.escape(str(x))
    def val(d,key,format=str):
        x=d.get(key)
        return "—" if x is None else safe(format(x))
    phase_rows=[]
    for phase,pair in data.get("by_phase",{}).items():
        for mode in ("full_context","meko"):
            stats=pair.get(mode,{})
            if not stats: continue
            phase_rows.append(f"<tr><td>{safe(phase)}</td><td>{safe(mode)}</td><td>{val(stats,'correct')}/{val(stats,'tickets')}</td><td>{val(stats,'accuracy',lambda n:f'{n*100:.1f}%')}</td><td>{val(stats,'total_tokens',lambda n:f'{n:,}')}</td><td>{val(stats,'mean_ms')}</td></tr>")
    phase_html="".join(phase_rows) or '<tr><td colspan="6" class="empty">Awaiting measured results.</td></tr>'
    rows=[]
    for r in data.get("records",[]):
        rows.append(f'<tr data-mode="{safe(r["mode"])}"><td>{safe(r["ticket_id"])}</td><td>{safe(r["system"])}</td><td>{safe(r["mode"])}</td><td>{safe(r["agent"])}</td><td>{safe(r["decision"])}</td><td>{safe(", ".join(r.get("retrieved",[])) or "—")}</td><td>{safe(r.get("prompt_tokens") if r.get("prompt_tokens") is not None else "—")}</td><td>{safe(r["total_ms"])}</td><td><span class="badge {"ok" if r["correct"] else "bad"}">{"Correct" if r["correct"] else "Review"}</span></td><td>{safe(r["reason"])}</td></tr>')
    if not rows: rows.append('<tr><td colspan="10" class="empty">No real benchmark loaded. Run the Meko and local-model evaluation to populate this table.</td></tr>')
    suite=validation_tickets() if data.get("suite")=="validation" else tickets()
    repeats=sum(t["phase"]=="repeat" for t in suite)
    unknown=sum(t["phase"]=="negative" for t in suite)
    cases="".join(f"<li><b>{safe(t['id'])} · {safe(t['system'])}</b><span>{safe(t['text'])}</span></li>" for t in suite)
    return f"""<!DOCTYPE html><html lang=en><head><meta charset=UTF-8><meta name=viewport content="width=device-width,initial-scale=1"><title>IncidentRelay — Evidence dashboard</title><style>
:root{{color-scheme:dark;--bg:#10181d;--panel:#18252b;--border:#2b424a;--muted:#9ab2ba;--mint:#6ae2be;--text:#f2f8f8}}*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:14px system-ui,sans-serif}}main{{max-width:1240px;margin:auto;padding:32px 24px 60px}}header{{display:flex;align-items:center;gap:12px;margin-bottom:40px}}.logo{{background:var(--mint);color:#10282b;border-radius:12px;padding:10px;font-weight:900}}.tag{{color:var(--muted);font-size:12px;letter-spacing:.15em;text-transform:uppercase}}header .tag{{margin-left:auto}}h1{{font-size:clamp(34px,5vw,60px);line-height:1.05;letter-spacing:-.06em;margin:10px 0}}h2{{font-size:23px;margin:0 0 16px}}h3{{font-size:16px;margin:8px 0}}p{{line-height:1.65;color:var(--muted);max-width:800px}}.banner{{padding:13px 16px;margin:25px 0;border:1px solid var(--border);border-radius:12px;color:var(--mint);background:var(--panel)}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px}}.card,.panel{{background:var(--panel);border:1px solid var(--border);border-radius:16px;padding:20px}}.metric{{font-size:35px;font-weight:800;letter-spacing:-.04em;color:var(--mint)}}.card p{{margin:4px 0}}section{{margin-top:28px}}.flow{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}.stage{{border-top:2px solid var(--mint);background:var(--panel);padding:15px;border-radius:8px}}.stage p{{margin:4px 0;font-size:13px}}.table{{overflow:auto;border:1px solid var(--border);border-radius:12px}}table{{width:100%;border-collapse:collapse;background:var(--panel);font-size:13px}}td,th{{padding:12px;text-align:left;border-bottom:1px solid var(--border);vertical-align:top}}th{{color:var(--muted);white-space:nowrap}}.badge{{padding:3px 8px;border-radius:30px;font-size:12px;white-space:nowrap}}.ok{{background:#153d34;color:#82f3ce}}.bad{{background:#583b2d;color:#ffd19d}}.empty{{text-align:center;padding:40px;color:var(--muted)}}details{{margin-top:16px}}summary{{cursor:pointer;color:var(--mint)}}li{{padding:8px 0;color:var(--muted)}}li span{{display:block}}button{{border:1px solid var(--border);border-radius:7px;background:var(--panel);color:var(--text);padding:8px 12px;cursor:pointer}}button[aria-pressed=true]{{color:var(--mint);border-color:var(--mint)}}.controls{{display:flex;gap:8px;margin-bottom:10px}}footer{{margin-top:40px;color:var(--muted);border-top:1px solid var(--border);padding-top:16px}}@media(max-width:700px){{.flow{{grid-template-columns:1fr 1fr}}main{{padding:24px 14px}}header .tag{{display:none}}}}
</style></head><body><main><header><span class=logo>IR↺</span><b>IncidentRelay</b><span class=tag>ContextCon · shared memory</span></header><span class=tag>Incident response without repeat work</span><h1>Never solve the<br>same incident twice.</h1><p>Support and triage agents consult approved resolution evidence in Meko. Every recommendation is traceable, and production changes remain under human control.</p><div class=banner>{'✓ Complete measured benchmark' if good else 'Development build · live benchmark not yet verified'}</div>
<div class=grid>
<div class=card><span class=tag>Token reduction</span><div class=metric>{reduction}</div><p>Complete paired runs only</p></div>
<div class=card><span class=tag>Baseline accuracy</span><div class=metric>{val(base,'accuracy',lambda v:f'{v*100:.1f}%')}</div><p>{val(base,'tickets')} cases measured</p></div>
<div class=card><span class=tag>Meko accuracy</span><div class=metric>{val(mem,'accuracy',lambda v:f'{v*100:.1f}%')}</div><p>{val(mem,'tickets')} cases measured</p></div>
<div class=card><span class=tag>Fixture collection</span><div class=metric>{len(suite)}</div><p>12 incident families · {repeats} repeats · {unknown} uncertain</p></div></div>
<section class=panel><h2>How the handoff works</h2><div class=flow><div class=stage><span class=tag>01</span><h3>Verify & approve</h3><p>Only reviewed synthetic fixes enter the store.</p></div><div class=stage><span class=tag>02</span><h3>Remember</h3><p>Meko persists approved evidence from a different agent.</p></div><div class=stage><span class=tag>03</span><h3>Retrieve & decide</h3><p>New agents search relevant memories before proposing a fix.</p></div><div class=stage><span class=tag>04</span><h3>Guard & record</h3><p>Reject unsupported IDs. Escalate uncertainty. Record metrics.</p></div></div></section>
<section><h2>Performance by phase</h2><p>Initial cases are the cold-start learning stage. Repeats test reuse of approved context; negative cases test abstention under missing evidence.</p><div class=table><table><thead><tr><th>Phase</th><th>Mode</th><th>Correct/cases</th><th>Accuracy</th><th>Model tokens</th><th>Mean latency (ms)</th></tr></thead><tbody>{phase_html}</tbody></table></div></section>
<section><h2>Actual measured traces</h2><p>Model: {safe(data.get('model','not measured'))} · generated: {safe(data.get('generated_at','not measured'))}. Fixtures are synthetic. No real operations were executed.</p><div class=controls><button type=button data-filter=all aria-pressed=true>All</button><button type=button data-filter=full_context aria-pressed=false>Full context</button><button type=button data-filter=meko aria-pressed=false>Meko</button></div><div class=table><table><thead><tr><th>Ticket</th><th>Service</th><th>Mode</th><th>Agent</th><th>Decision</th><th>Memory IDs</th><th>Prompt tokens</th><th>Elapsed ms</th><th>Result</th><th>Explanation</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></section>
<section class=panel><h2>Test corpus & methodology</h2><p>Each mode sees the same synthetic issue. Full-context baseline supplies the approved reference set; shared-memory mode retrieves pertinent references via Meko and falls back to the reference set when no same-service evidence is retrieved. Both use the same configured model and prompts. Accuracy is exact expected fix ID or correct escalation; token counts come from model usage only. Neither evidence nor model text authorizes a live change.</p><details><summary>Explore {len(suite)} synthetic cases</summary><ol>{cases}</ol></details></section>
<footer>IncidentRelay · Original competition prototype · No real customer data · No operations executed · AI-assisted development disclosed</footer></main><script>
document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{{document.querySelectorAll('[data-filter]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));document.querySelectorAll('tr[data-mode]').forEach(r=>r.hidden=b.dataset.filter!=='all'&&r.dataset.mode!==b.dataset.filter);}});
</script></body></html>"""

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input",default="results/run.json")
    p.add_argument("--output",default="web/index.html")
    args=p.parse_args()
    source=Path(args.input)
    data=json.loads(source.read_text()) if source.exists() else None
    out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(report(data))
    print(out)
if __name__=="__main__": main()
