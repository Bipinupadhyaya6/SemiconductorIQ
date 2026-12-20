"""Local server-rendered dashboard, with no external assets."""
from html import escape


def render(report):
    d, v = report["drift"], report["validation_metrics"]
    shifts = sorted((r for r in d["flagged"] if r["shift_flag"]),
                    key=lambda r: -abs(r["shift_iqr"]))
    missing = sorted((r for r in d["flagged"] if r["missing_flag"]),
                     key=lambda r: -abs(r["missing_change_pp"]))
    largest = max((abs(r["shift_iqr"]) for r in shifts), default=1)

    def bar(r):
        x = r["shift_iqr"]
        side = "neg" if x < 0 else "pos"
        return (f'<div class="bar"><code>{escape(r["sensor"])}</code>'
                f'<span class="axis"><i class="{side}" style="width:{48*abs(x)/largest:.2f}%"></i></span>'
                f'<b>{x:+.3f}</b></div>')

    def row(r):
        return (f'<tr><td><code>{escape(r["sensor"])}</code></td>'
                f'<td>{r["training_missing_pct"]:.2f}%</td><td>{r["current_missing_pct"]:.2f}%</td>'
                f'<td>{r["missing_change_pp"]:+.2f}</td></tr>')

    def model(name, title, caught):
        score = report["score_summary"][name]
        return (f'<div class="model"><h3>{title}</h3><strong>{v[caught]} of {v["failures"]} failures</strong>'
                f'<p>Selected in {v["reviewed_each"]} reviews</p>'
                f'<div class="stats"><span>Median<b>{score["median"]:.5f}</b></span>'
                f'<span>90th percentile<b>{score["p90"]:.5f}</b></span>'
                f'<span>Maximum<b>{score["maximum"]:.5f}</b></span></div></div>')

    return ("""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sensor drift | SemiconductorIQ</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f7f8;color:#152e40;font:15px/1.5 "Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}
.wrap{width:min(1120px,93%);margin:auto}header{background:#102937;color:white}
nav,nav div{display:flex;align-items:center;gap:18px;flex-wrap:wrap}nav{justify-content:space-between;padding:17px 0}
nav b{font-size:20px;letter-spacing:-.6px}nav b span{color:#74e2ce}a{color:#b8f2e6;text-decoration:none;font-size:14px}a:hover{text-decoration:underline}
main{padding:30px 0}h1{font-size:clamp(26px,4vw,36px);margin:4px 0;line-height:1.2;letter-spacing:-1px}h2{font-size:19px;margin:0 0 5px}h3{font-size:16px;margin:0 0 8px}
p{color:#4b6374;margin:4px 0}small{font-weight:700;letter-spacing:1.6px;color:#116e64}
.grid{display:grid;grid-template-columns:1.15fr 1fr;gap:18px;margin:18px 0}.tiles{grid-template-columns:repeat(3,1fr)}
article,section{background:white;border:1px solid #d8e2e7;border-radius:14px;padding:22px;min-width:0}
article b{font-size:30px;color:#086e66;display:block}article span{font-weight:600}
.bar{display:grid;grid-template-columns:98px 1fr 63px;align-items:center;height:42px;font-size:14px;gap:6px}
code{font-size:13px}.axis{height:100%;position:relative;background:linear-gradient(90deg,transparent calc(50% - .5px),#b5c8d2 calc(50% - .5px),#b5c8d2 calc(50% + .5px),transparent calc(50% + .5px))}
i{position:absolute;border-radius:2px;height:13px;top:14px}.neg{right:50%;background:#c1662e}.pos{left:50%;background:#09877c}
.bar b{text-align:right}figure{margin:14px 0 0}table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:14px}th,td{padding:9px 7px;text-align:right;border-bottom:1px solid #e4ebee}th{background:#f0f6f7;color:#345163}
td:first-child,th:first-child{text-align:left}summary{cursor:pointer;color:#096d63;font-weight:600;margin-top:12px}.scroll{overflow:auto;margin-top:12px}
.model{padding:16px 0 12px}.model+.model{border-top:1px solid #d8e2e7}.model strong{font-size:21px}.stats{display:flex;flex-wrap:wrap;gap:12px;justify-content:space-between;margin-top:12px}.stats span{color:#506976;font-size:13px}.stats b{display:block;color:#183749;font-size:15px}
aside{padding:14px 16px;border-left:3px solid #148477;background:#eef8f6;margin-top:16px}footer{color:#526979;font-size:14px;margin:18px 0}
@media(max-width:840px){.grid{grid-template-columns:1fr}.tiles{gap:8px}section,article{padding:15px}article b{font-size:24px}article{display:grid;grid-template-columns:65px 1fr;align-items:center}article p{grid-column:2}nav{gap:8px}}
</style></head><body>
<header><nav class="wrap"><b>Semiconductor<span>IQ</span></b><div><a href="/review">Case review</a><a href="/docs">API docs ↗</a></div></nav></header>
<main class="wrap"><small>SECOM &nbsp; / &nbsp; HISTORICAL VALIDATION</small>
<h1>Sensor drift and model scores</h1>""" + f"""
<p>Comparing {d['training_rows']:,} training records with {d['rows']} later validation records before filling missing values.</p>
<div class="grid tiles">
<article><b>{d['shift_count']}</b><span>Median shifts above 1 IQR</span><p>Across {d['measurable']} measurable sensors</p></article>
<article><b>{d['missing_count']}</b><span>Changes in missing readings</span><p>Over 10 percentage points across {d['sensors']} sensors</p></article>
<article><b>{d['distinct_flagged']}</b><span>Distinct sensors to inspect</span><p>Each sensor counts once across both checks</p></article></div>
<div class="grid"><div><section><h2>Largest median shifts</h2><p>Measured in training interquartile ranges (IQR). Left means lower and right means higher.</p>
<figure>{''.join(map(bar,shifts)) or 'No shifts above the threshold.'}</figure></section>
<section style="margin-top:18px"><h2>Changes in missing readings</h2>
<p>Missing readings increased for {d['missing_increased']} sensors and decreased for {d['missing_decreased']} beyond the threshold.</p>
<div class="scroll"><table><thead><tr><th>Sensor</th><th>Training</th><th>Validation</th><th>Δ (pp)</th></tr></thead><tbody>
{''.join(map(row,missing[:5]))}</tbody></table></div>"""
    + (f'<details><summary>Show {len(missing)-5} more sensors</summary><div class="scroll"><table><thead><tr><th>Sensor</th><th>Training</th><th>Validation</th><th>Δ (pp)</th></tr></thead><tbody>{"".join(map(row,missing[5:]))}</tbody></table></div></details>' if len(missing)>5 else '') + f"""
<p>Negative values mean fewer missing readings.</p></section></div>
<section><h2>Validation scores</h2><p>Compare each model with its own reference scale.</p>
{model('classifier','Classifier','classifier')}{model('isolation_forest','Isolation Forest','isolation')}
<aside><b>Review workload</b><p>Combining both lists took {v['unique_reviews']} reviews and found {v['failures']-v['missed_by_both']} failures. Both models missed {v['missed_by_both']}.</p></aside>
<p style="margin-top:18px">Review the largest changes with the data team. Check sampling, sensor availability and process history before attributing changes to equipment.</p></section></div>
<footer>These thresholds flag changes for investigation. A sensor shift alone cannot establish a physical defect or a decline in predictive accuracy.</footer></main></body></html>""")
