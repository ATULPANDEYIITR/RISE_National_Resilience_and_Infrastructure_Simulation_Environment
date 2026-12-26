(() => {
  "use strict";
  let token = "";
  let catalogue = [];
  let lastSimulation = null;
  let lastComparison = null;
  const byId = (id) => document.getElementById(id);
  const feedback = (id, message, state) => {
    const item = byId(id);
    item.textContent = message;
    item.className = state ? "feedback " + state : "feedback";
  };
  const callApi = async (path, options = {}) => {
    const headers = new Headers(options.headers || {});
    headers.set("Authorization", "Bearer " + token);
    if (options.body) headers.set("Content-Type", "application/json");
    const response = await fetch(path, { ...options, headers, cache: "no-store" });
    const type = response.headers.get("content-type") || "";
    const payload = type.includes("application/json") ? await response.json() : await response.text();
    if (!response.ok) throw new Error(payload.detail || "Request failed (" + response.status + ").");
    return payload;
  };
  const threshold = (id) => {
    const value = Number(byId(id).value);
    if (!Number.isFinite(value) || value <= 0 || value > 1) throw new Error("Threshold must be finite, greater than 0 and at most 1.");
    return value;
  };
  const scenarioJson = () => {
    try { return JSON.parse(byId("scenarioEditor").value); }
    catch (error) { throw new Error("Scenario JSON is invalid: " + error.message); }
  };
  const setBusy = (id, busy, text) => {
    const button = byId(id);
    button.disabled = busy;
    if (busy) { button.dataset.original = button.textContent; button.textContent = text; }
    else if (button.dataset.original) { button.textContent = button.dataset.original; delete button.dataset.original; }
  };
  const loadScenario = async (id) => {
    const result = await callApi("/api/scenarios/" + encodeURIComponent(id));
    byId("scenarioEditor").value = JSON.stringify(result.scenario, null, 2);
    updateMeta();
  };
  const populate = (id, items) => {
    const select = byId(id);
    select.replaceChildren();
    for (const item of items) {
      const option = document.createElement("option");
      option.value = item.id;
      option.textContent = item.name + " · " + item.node_count + " assets";
      select.append(option);
    }
  };
  const updateMeta = () => {
    try {
      const value = scenarioJson();
      byId("scenarioMeta").textContent = (value.name || "Untitled") + " · " +
        ((value.nodes || []).length) + " assets · " + ((value.events || []).length) +
        " events · " + (value.horizon_days || "?") + " days";
      byId("horizonValue").textContent = (value.horizon_days || "?") + " days";
      byId("jsonState").textContent = "EDITED / VALIDATE";
    } catch {
      byId("scenarioMeta").textContent = "Custom scenario JSON";
      byId("horizonValue").textContent = "Defined by scenario";
      byId("jsonState").textContent = "JSON NOT PARSED";
    }
  };
  const makeMetric = (label, value, detail, tone) => {
    const card = document.createElement("article");
    card.className = "metric-card";
    const heading = document.createElement("div");
    heading.className = "metric-label";
    heading.textContent = label;
    const score = document.createElement("div");
    score.className = "metric-value " + (tone || "");
    score.textContent = value;
    const note = document.createElement("div");
    note.className = "metric-detail";
    note.textContent = detail;
    card.append(heading, score, note);
    return card;
  };
  const svg = (name, attrs) => {
    const element = document.createElementNS("http://www.w3.org/2000/svg", name);
    Object.entries(attrs).forEach(([key, value]) => element.setAttribute(key, String(value)));
    return element;
  };
  const renderChart = (daily) => {
    const target = byId("resilienceChart");
    target.replaceChildren();
    const w = 900, h = 250, l = 42, r = 18, t = 16, b = 27;
    const cw = w - l - r, ch = h - t - b;
    [0,25,50,75,100].forEach((v) => {
      const y = t + ch * (1 - v / 100);
      target.append(svg("line", {x1:l,y1:y,x2:w-r,y2:y,stroke:"#29404f","stroke-dasharray":"3 6"}));
      const label = svg("text", {x:l-10,y:y+3,fill:"#7890a0","font-size":10,"text-anchor":"end"});
      label.textContent = String(v);
      target.append(label);
    });
    const points = daily.map((row, i) => [
      l + (daily.length < 2 ? 0 : i / (daily.length - 1) * cw),
      t + ch * (1 - row.resilience_pct / 100)
    ]);
    const line = points.map((p,i) => (i ? "L" : "M") + p[0].toFixed(2) + "," + p[1].toFixed(2)).join(" ");
    const area = line + " L" + points[points.length-1][0] + "," + (t+ch) + " L" + l + "," + (t+ch) + " Z";
    target.append(svg("path", {d:area,fill:"rgba(78,214,189,.10)"}));
    target.append(svg("path", {d:line,fill:"none",stroke:"#4ed6bd","stroke-width":3,"stroke-linecap":"round","stroke-linejoin":"round"}));
    [0,Math.floor((points.length-1)/2),points.length-1].forEach((i) => target.append(svg("circle", {cx:points[i][0],cy:points[i][1],r:4,fill:"#0d1922",stroke:"#78e7d3","stroke-width":2})));
    byId("chartEndDay").textContent = "DAY " + daily.length;
  };
  const renderSimulation = (report) => {
    lastSimulation = report;
    const summary = report.summary;
    byId("simulationResults").hidden = false;
    byId("reportCaption").textContent = report.scenario.name + " · " + report.scenario.node_count +
      " assets · " + report.scenario.horizon_days + " days · threshold " + report.parameters.disruption_threshold;
    byId("reportNotice").textContent = report.model_notice;
    byId("metricGrid").replaceChildren(
      makeMetric("Minimum resilience",summary.minimum_resilience_pct.toFixed(2)+"%","Worst service point · day "+summary.worst_day,"metric-warning"),
      makeMetric("Mean resilience",summary.mean_resilience_pct.toFixed(2)+"%","Criticality-weighted horizon average","metric-accent"),
      makeMetric("Final resilience",summary.final_resilience_pct.toFixed(2)+"%","Last simulated day","metric-accent"),
      makeMetric("Recovery",summary.days_to_95_pct_baseline_recovery===null?"N/A":summary.days_to_95_pct_baseline_recovery+" days",summary.recovery_status.replaceAll("_"," "),"")
    );
    renderChart(report.daily);
    const sectors = report.daily[report.daily.length-1].sector_service_pct;
    const sectorList = byId("sectorList");
    sectorList.replaceChildren();
    Object.entries(sectors).forEach(([name, value]) => {
      const row = document.createElement("div");
      const heading = document.createElement("div");
      heading.className = "sector-head";
      const label = document.createElement("span");
      label.textContent = name.replaceAll("_"," ");
      const score = document.createElement("span");
      score.textContent = value.toFixed(2) + "%";
      heading.append(label,score);
      const progress = document.createElement("progress");
      progress.max = 100;
      progress.value = Math.max(0,Math.min(100,value));
      progress.setAttribute("aria-label", name + " service");
      row.append(heading,progress);
      sectorList.append(row);
    });
    const nodeTable = byId("nodeTable");
    nodeTable.replaceChildren();
    report.node_summary.forEach((node) => {
      const row = document.createElement("tr");
      [node.name,node.sector,node.minimum_service_pct.toFixed(2)+"%",node.mean_service_pct.toFixed(2)+"%",node.disrupted_days].forEach((value) => {
        const cell = document.createElement("td");
        cell.textContent = String(value);
        row.append(cell);
      });
      nodeTable.append(row);
    });
    byId("simulationResults").scrollIntoView({behavior:"smooth",block:"start"});
  };
  const renderComparison = (report) => {
    lastComparison = report;
    byId("comparisonResults").hidden = false;
    byId("comparisonCaption").textContent = report.comparison.baseline.name + " vs " +
      report.comparison.scenario.name + " · " + report.comparison.horizon_days +
      " days · threshold " + report.parameters.disruption_threshold;
    const delta = report.delta;
    const signed = (n) => (n > 0 ? "+" : "") + n.toFixed(2);
    byId("comparisonMetricGrid").replaceChildren(
      makeMetric("Mean resilience change",signed(delta.mean_resilience_change_pct_points)+" pp","Scenario minus baseline",delta.mean_resilience_change_pct_points<0?"metric-warning":"metric-accent"),
      makeMetric("Minimum resilience change",signed(delta.minimum_resilience_change_pct_points)+" pp","Difference at worst point",""),
      makeMetric("Resilience deficit change",signed(delta.resilience_deficit_change_pct_days)+" pp-days","Positive means more cumulative loss",delta.resilience_deficit_change_pct_days>0?"metric-warning":"metric-accent"),
      makeMetric("Recovery time change",delta.days_to_recovery_change===null?"N/A":(delta.days_to_recovery_change>0?"+":"")+delta.days_to_recovery_change+" days","Only when both recoveries are measurable","")
    );
    const table = byId("deltaTable");
    table.replaceChildren();
    report.node_deltas.forEach((item) => {
      const row = document.createElement("tr");
      const values = [item.name,item.sector,item.baseline_minimum_service_pct.toFixed(2)+"%",
        item.scenario_minimum_service_pct.toFixed(2)+"%",signed(item.minimum_service_change_pct_points)+" pp",
        (item.disrupted_days_change>0?"+":"")+item.disrupted_days_change];
      values.forEach((value) => {
        const cell = document.createElement("td");
        cell.textContent = String(value);
        row.append(cell);
      });
      table.append(row);
    });
    byId("comparisonResults").scrollIntoView({behavior:"smooth",block:"start"});
  };
  const download = (name, content, type) => {
    const url = URL.createObjectURL(new Blob([content],{type}));
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.click();
    URL.revokeObjectURL(url);
  };
  const connect = async (access) => {
    token = access;
    const config = await callApi("/api/config");
    catalogue = (await callApi("/api/scenarios")).items;
    byId("sidebarVersion").textContent = "RISE " + config.app_version;
    byId("engineVersionTag").textContent = "ENGINE " + config.engine_version;
    byId("thresholdInput").value = config.default_disruption_threshold;
    byId("compareThreshold").value = config.default_disruption_threshold;
    ["scenarioSelect","baselineSelect","comparisonSelect"].forEach((id) => populate(id,catalogue));
    const healthy = catalogue.find((item) => item.event_count===0);
    const disrupted = catalogue.find((item) => item.event_count>0);
    if (healthy) byId("baselineSelect").value = healthy.id;
    if (disrupted) {
      byId("comparisonSelect").value = disrupted.id;
      byId("scenarioSelect").value = disrupted.id;
    }
    if (catalogue.length) await loadScenario(byId("scenarioSelect").value || catalogue[0].id);
    byId("connectionText").textContent = "API connected";
    byId("loginOverlay").hidden = true;
  };
  function populate(id, items) {
    const select = byId(id);
    select.replaceChildren();
    items.forEach((item) => {
      const option = document.createElement("option");
      option.value = item.id;
      option.textContent = item.name + " · " + item.node_count + " assets";
      select.append(option);
    });
  }
  byId("loginForm").addEventListener("submit",async (event) => {
    event.preventDefault();
    const button = event.currentTarget.querySelector("button");
    button.disabled = true;
    feedback("loginFeedback","Checking access…","");
    try { await connect(byId("tokenInput").value); }
    catch (error) { token=""; feedback("loginFeedback",error.message,"error"); }
    finally { button.disabled=false; }
  });
  byId("signOutButton").addEventListener("click",() => {
    token="";
    byId("loginOverlay").hidden=false;
    byId("tokenInput").value="";
    byId("connectionText").textContent="Disconnected";
    feedback("loginFeedback","Enter your operator token to reconnect.","");
  });
  byId("loadScenarioButton").addEventListener("click",async () => {
    try { await loadScenario(byId("scenarioSelect").value); feedback("simulationFeedback","Built-in scenario loaded.","success"); }
    catch (error) { feedback("simulationFeedback",error.message,"error"); }
  });
  byId("scenarioEditor").addEventListener("input",updateMeta);
  byId("validateButton").addEventListener("click",async () => {
    try {
      setBusy("validateButton",true,"Validating…");
      const result=await callApi("/api/scenarios/validate",{method:"POST",body:JSON.stringify({scenario:scenarioJson(),disruption_threshold:threshold("thresholdInput")})});
      byId("jsonState").textContent="VALID";
      feedback("simulationFeedback","Valid: "+result.scenario.node_count+" assets, "+result.scenario.dependency_count+" dependencies, "+result.scenario.event_count+" events.","success");
    } catch(error) { byId("jsonState").textContent="INVALID"; feedback("simulationFeedback",error.message,"error"); }
    finally { setBusy("validateButton",false); }
  });
  byId("simulateButton").addEventListener("click",async () => {
    try {
      setBusy("simulateButton",true,"Simulating…");
      feedback("simulationFeedback","Validating inputs and calculating daily service…","");
      const report=await callApi("/api/simulations",{method:"POST",body:JSON.stringify({scenario:scenarioJson(),disruption_threshold:threshold("thresholdInput")})});
      byId("jsonState").textContent="SIMULATED";
      feedback("simulationFeedback","Simulation completed successfully.","success");
      renderSimulation(report);
    } catch(error) { feedback("simulationFeedback",error.message,"error"); }
    finally { setBusy("simulateButton",false); }
  });
  byId("compareButton").addEventListener("click",async () => {
    try {
      setBusy("compareButton",true,"Comparing…");
      feedback("comparisonFeedback","Checking shared network and calculating both scenarios…","");
      const pairs=await Promise.all([
        callApi("/api/scenarios/"+encodeURIComponent(byId("baselineSelect").value)),
        callApi("/api/scenarios/"+encodeURIComponent(byId("comparisonSelect").value))
      ]);
      const report=await callApi("/api/comparisons",{method:"POST",body:JSON.stringify({
        baseline:pairs[0].scenario,scenario:pairs[1].scenario,disruption_threshold:threshold("compareThreshold")
      })});
      feedback("comparisonFeedback","Comparison completed successfully.","success");
      renderComparison(report);
    } catch(error) { feedback("comparisonFeedback",error.message,"error"); }
    finally { setBusy("compareButton",false); }
  });
  byId("exportJsonButton").addEventListener("click",() => { if(lastSimulation)download("rise-simulation-report.json",JSON.stringify(lastSimulation,null,2),"application/json"); });
  byId("exportCsvButton").addEventListener("click",() => {
    if(!lastSimulation)return;
    const sectors=Object.keys(lastSimulation.daily[0].sector_service_pct).sort();
    const header=["day","resilience_pct","average_service_pct","disrupted_nodes"].concat(sectors.map((s)=>"sector_"+s+"_service_pct"));
    const lines=[header.join(",")];
    lastSimulation.daily.forEach((day)=>lines.push([day.day,day.resilience_pct,day.average_service_pct,day.disrupted_nodes].concat(sectors.map((s)=>day.sector_service_pct[s])).join(",")));
    download("rise-daily-metrics.csv",lines.join("\r\n"),"text/csv;charset=utf-8");
  });
  byId("exportComparisonButton").addEventListener("click",() => { if(lastComparison)download("rise-comparison-report.json",JSON.stringify(lastComparison,null,2),"application/json"); });
  document.querySelectorAll("[data-view]").forEach((button) => button.addEventListener("click",() => {
    const view=button.dataset.view;
    document.querySelectorAll("[data-view]").forEach((item)=>item.classList.toggle("active",item===button));
    byId("overviewView").hidden=view!=="overview";
    byId("comparisonView").hidden=view!=="comparison";
    byId("overviewView").classList.toggle("active",view==="overview");
    byId("comparisonView").classList.toggle("active",view==="comparison");
    byId("pageTitle").textContent=view==="overview"?"Simulation workspace":"Scenario comparison";
  }));
  byId("helpButton").addEventListener("click",()=>byId("limitationsDialog").showModal());
  byId("closeHelpButton").addEventListener("click",()=>byId("limitationsDialog").close());
  fetch("/healthz",{cache:"no-store"}).catch(()=>{byId("connectionText").textContent="API unavailable";});
  byId("tokenInput").focus();
})();