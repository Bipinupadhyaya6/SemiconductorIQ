import React, {useEffect, useState} from "react";
import {readReview} from "./client.mjs";
import "./team.css";

const h = React.createElement;
const box = (cls, ...args) => h("div", {className:cls}, ...args);
const link = (href, label) => h("a", {href}, label);
const stat = (label, value, note) => box("sq-stat", h("span",null,label), h("b",null,value), h("small",null,note));
const tabs = [["classifier","Classifier"], ["isolation_forest","Isolation Forest"]];

function Queue({queues, metrics}) {
  const [key,setKey] = useState("classifier");
  const active = key === "classifier";
  const caught = active ? metrics.classifier : metrics.isolation;
  const column = active ? "failure_score" : "anomaly_score";
  const rows = queues[key];
  const ceiling = Math.max(...rows.map(r=>r[column]), 1e-10);
  const headings = ["Rank","Record ID",active ? "Classifier score" : "Anomaly score","Missing sensors","Selected by"];
  return box("sq-panel",
    box("sq-line",h("h2",null,"Review queue"),
      box("sq-switch",...tabs.map(([id,title])=>h("button",{
        key:id,"aria-pressed":key===id,onClick:()=>setKey(id), type:"button"
      },title)))),
    h("p",null,"This list includes "+caught+" of "+metrics.failures+" known failures in "+rows.length+
      " reviews. Scores are specific to each model."),
    box("sq-scroll",h("table",null,
      h("thead",null,h("tr",null,...headings.map(s=>h("th",{key:s,scope:"col"},s)))),
      h("tbody",null,...rows.map(row=>h("tr",{key:row.record_id},
        h("td",null,row.rank),h("td",null,h("code",null,row.record_id)),
        h("td",null,box("sq-meter",h("span",null,row[column].toFixed(5)),
          h("i",null,h("b",{style:{width:(100*row[column]/ceiling)+"%"}})))),
        h("td",null,row.missing_sensors),h("td",null,row.in_both?h("strong",null,"Both models"):"This model only")
      )))
    ))
  );
}

function Summary({data}) {
  const {server,queues:q,metrics:m,drift:d,source}=data;
  return box("sq-data",
    box("sq-meta", h("b",null,server.shared ? "Shared backend · "+server.backend : "Demo backend only"),
        h("span",null,source),h("span",null,q.model_version)),
    box("sq-stats",
      stat("Records",q.records,"Historical validation"),
      stat("Reviews per model",q.reviews_per_model,q.shared_reviews+" records on both lists"),
      stat("Distinct reviews",q.unique_reviews,(q.unique_reviews-q.reviews_per_model)+" extra reviews to combine lists"),
      stat("Failures found",(m.failures-m.missed_by_both)+" / "+m.failures,m.missed_by_both+" missed by both models")),
    h(Queue,{queues:q,metrics:m}),
    box("sq-line sq-banner",h("div",null,h("h2",null,d.distinct_flagged+" sensors to inspect"),
      h("p",null,d.shift_count+" median shifts and "+d.missing_count+" changes in missing readings.")),
      link("/monitor","Inspect sensor drift →")),
    h("p",null,"Human review only. These saved results do not assign a production pass or fail label.")
  );
}

export default function TeamReview() {
  const [version,reload] = useState(0);
  const [state,setState] = useState({});
  useEffect(()=>{
    const controller = new AbortController();
    setState({});
    readReview(controller.signal).then(data=>{
      if (!controller.signal.aborted) setState({data});
    }).catch(error=>{
      if (!controller.signal.aborted) setState({error:error.message});
    });
    return ()=>controller.abort();
  },[version]);
  return h("div",{className:"sq"},
    h("header",null,box("sq-wrap sq-line",h("b",null,"Semiconductor",h("span",null,"IQ")),
       h("nav",null,link("/review","Case review"),link("/monitor","Monitoring"),link("/docs","API docs ↗")))),
    h("main",{className:"sq-wrap"},
      box("sq-line",h("div",null,h("small",null,"SECOM   /   TEAM REVIEW"),h("h1",null,"Quality review")),
        h("button",{type:"button",onClick:()=>reload(v=>v+1)},"Refresh results")),
      state.error ? h("p",{className:"sq-error",role:"alert"},state.error) :
      state.data ? h(Summary,{data:state.data}) :
      h("p",{role:"status"},"Loading the verified validation results…")
    )
  );
}
