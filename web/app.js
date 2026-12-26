(() => {
  "use strict";
  let token = "";
  let identity = null;
  let selectedCase = null;
  let availableUsers = [];
  let systemRoles = [];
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
  const hasPermission = (permission) => Boolean(identity && identity.permissions.includes(permission));
  const setView = (view) => {
    const mapping = {
      overview: ["overviewView","Simulation workspace"],
      comparison: ["comparisonView","Scenario comparison"],
      cases: ["casesView","Investigation cases"],
      users: ["usersView","User administration"]
    };
    Object.entries(mapping).forEach(([key, value]) => {
      byId(value[0]).hidden = key !== view;
      byId(value[0]).classList.toggle("active", key === view);
    });
    document.querySelectorAll("[data-view]").forEach((item) => item.classList.toggle("active", item.dataset.view === view));
    byId("pageTitle").textContent = mapping[view][1];
  };
  const connect = async (access) => {
    token = access;
    identity = await callApi("/api/auth/me");
    byId("userIdentity").textContent = identity.full_name + " · " + identity.roles.join(", ");
    byId("connectionText").textContent = "Signed in";
    byId("loginOverlay").hidden = true;
    if (identity.password_change_required || identity.must_change_password) {
      byId("passwordChangeOverlay").hidden = false;
      byId("currentPasswordInput").focus();
      return;
    }
    byId("changePasswordButton").hidden = false;
    const config = await callApi("/api/config");
    byId("sidebarVersion").textContent = "RISE " + config.app_version;
    byId("engineVersionTag").textContent = "ENGINE " + config.engine_version;
    byId("casesNav").hidden = !(hasPermission("cases:read:any") || hasPermission("cases:read:assigned"));
    byId("usersNav").hidden = !hasPermission("users:read");
    byId("simulationComparisonNav").hidden = !hasPermission("simulations:run");
    byId("overviewView").hidden = !hasPermission("simulations:run");
    if (hasPermission("simulations:run")) {
      byId("thresholdInput").value = config.default_disruption_threshold;
      byId("compareThreshold").value = config.default_disruption_threshold;
      catalogue = (await callApi("/api/scenarios")).items;
      ["scenarioSelect","baselineSelect","comparisonSelect"].forEach((id) => populate(id,catalogue));
      const healthy = catalogue.find((item) => item.event_count===0);
      const disrupted = catalogue.find((item) => item.event_count>0);
      if (healthy) byId("baselineSelect").value = healthy.id;
      if (disrupted) {
        byId("comparisonSelect").value = disrupted.id;
        byId("scenarioSelect").value = disrupted.id;
      }
      if (catalogue.length) await loadScenario(byId("scenarioSelect").value || catalogue[0].id);
    }
    if (hasPermission("cases:read:any") || hasPermission("cases:read:assigned")) {
      byId("caseCreatePanel").hidden = !hasPermission("cases:create");
      byId("caseInitialAssigneeField").hidden = !hasPermission("cases:assign");
      byId("caseReassignField").hidden = !hasPermission("cases:assign");
      if (hasPermission("cases:assign")) await loadEligibleAssignees();
      await refreshCases();
    }
    if (hasPermission("users:read")) {
      byId("userCreatePanel").hidden = !hasPermission("users:create");
      await loadRoleOptions();
      await refreshUsers();
    }
    setView(hasPermission("simulations:run") ? "overview" : "cases");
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
    feedback("loginFeedback","Verifying named-user credentials…","");
    try {
      const response = await fetch("/api/auth/token", {
        method: "POST",
        headers: {"Content-Type":"application/json"},
        cache: "no-store",
        body: JSON.stringify({username:byId("usernameInput").value,password:byId("passwordInput").value})
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Sign-in failed.");
      token = payload.access_token;
      byId("passwordInput").value = "";
      await connect(token);
    } catch (error) {
      token = "";
      identity = null;
      feedback("loginFeedback",error.message,"error");
    } finally { button.disabled = false; }
  });
  byId("passwordChangeForm").addEventListener("submit",async (event) => {
    event.preventDefault();
    const button = event.currentTarget.querySelector("button");
    button.disabled = true;
    try {
      await callApi("/api/auth/change-password", {
        method:"POST",
        body:JSON.stringify({
          current_password:byId("currentPasswordInput").value,
          new_password:byId("newPasswordInput").value
        })
      });
      token = "";
      identity = null;
      byId("passwordChangeForm").reset();
      byId("passwordChangeOverlay").hidden = true;
      byId("loginOverlay").hidden = false;
      byId("userIdentity").textContent = "Signed out";
      byId("changePasswordButton").hidden = true;
      feedback("loginFeedback","Password changed. Sign in again with your new password.","success");
    } catch(error) {
      feedback("passwordChangeFeedback",error.message,"error");
    } finally { button.disabled = false; }
  });
  byId("changePasswordButton").addEventListener("click",() => {
    byId("currentPasswordInput").value = "";
    byId("newPasswordInput").value = "";
    feedback("passwordChangeFeedback","","");
    byId("passwordChangeOverlay").hidden = false;
    byId("currentPasswordInput").focus();
  });
  byId("signOutButton").addEventListener("click",async () => {
    try { if (token) await callApi("/api/auth/logout",{method:"POST"}); } catch {}
    token = "";
    identity = null;
    selectedCase = null;
    byId("loginOverlay").hidden = false;
    byId("passwordChangeOverlay").hidden = true;
    byId("usernameInput").value = "";
    byId("passwordInput").value = "";
    byId("userIdentity").textContent = "Signed out";
    byId("changePasswordButton").hidden = true;
    byId("connectionText").textContent = "Disconnected";
    feedback("loginFeedback","Sign in with your named RISE account.","");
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
    const view = button.dataset.view;
    if (view === "users" && !hasPermission("users:read")) return;
    if (view === "cases" && !(hasPermission("cases:read:any") || hasPermission("cases:read:assigned"))) return;
    if ((view === "overview" || view === "comparison") && !hasPermission("simulations:run")) return;
    setView(view);
  }));
  byId("helpButton").addEventListener("click",()=>byId("limitationsDialog").showModal());
  byId("closeHelpButton").addEventListener("click",()=>byId("limitationsDialog").close());

  const addCell = (row, value) => {
    const cell = document.createElement("td");
    cell.textContent = value == null ? "" : String(value);
    row.append(cell);
    return cell;
  };
  const loadEligibleAssignees = async () => {
    const result = await callApi("/api/users?active=true&limit=100");
    availableUsers = result.items.filter((item) => item.roles.some((role) => role === "investigator" || role === "analyst"));
    ["caseInitialAssignee","caseReassignSelect"].forEach((id) => {
      const select = byId(id);
      const current = select.value;
      select.replaceChildren();
      const empty = document.createElement("option");
      empty.value = "";
      empty.textContent = "Unassigned";
      select.append(empty);
      availableUsers.forEach((item) => {
        const option = document.createElement("option");
        option.value = item.id;
        option.textContent = item.full_name + " · " + item.roles.join(", ");
        select.append(option);
      });
      select.value = current;
    });
  };
  const refreshCases = async () => {
    try {
      const params = new URLSearchParams();
      if (byId("caseSearchInput").value.trim()) params.set("q",byId("caseSearchInput").value.trim());
      if (byId("caseStatusFilter").value) params.set("status",byId("caseStatusFilter").value);
      const result = await callApi("/api/cases?"+params.toString());
      const table = byId("caseTable");
      table.replaceChildren();
      result.items.forEach((item) => {
        const row = document.createElement("tr");
        addCell(row,item.case_number+"\n"+item.title);
        addCell(row,item.status.replaceAll("_"," "));
        addCell(row,item.priority);
        addCell(row,item.assigned_to_name || "Unassigned");
        const action = document.createElement("td");
        const open = document.createElement("button");
        open.className = "button button-quiet";
        open.type = "button";
        open.textContent = "Open";
        open.addEventListener("click",() => openCase(item.id));
        action.append(open);
        row.append(action);
        table.append(row);
      });
      feedback("caseListFeedback",result.total+" case(s) visible to your account.","success");
    } catch(error) { feedback("caseListFeedback",error.message,"error"); }
  };
  const renderCaseNotes = (items) => {
    const list = byId("caseNotesList");
    list.replaceChildren();
    if (!items.length) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = "No journal notes have been added.";
      list.append(empty);
      return;
    }
    items.forEach((item) => {
      const note = document.createElement("article");
      note.className = "case-note";
      const meta = document.createElement("div");
      meta.className = "case-note-meta";
      meta.textContent = (item.author_name || "Former user") + " · " + new Date(item.created_at).toLocaleString();
      const body = document.createElement("p");
      body.textContent = item.body;
      note.append(meta,body);
      list.append(note);
    });
  };
  const openCase = async (id) => {
    try {
      const result = await callApi("/api/cases/"+encodeURIComponent(id));
      selectedCase = result.case;
      byId("caseDetailPanel").hidden = false;
      byId("caseDetailHeading").textContent = selectedCase.case_number+" · "+selectedCase.title;
      byId("caseDetailMeta").textContent = selectedCase.category+" · "+selectedCase.priority+" · "+selectedCase.classification;
      byId("caseVersionLabel").textContent = "VERSION "+selectedCase.version;
      byId("caseDetailSummary").textContent = selectedCase.summary;
      byId("caseDetailStatus").value = selectedCase.status;
      byId("caseReassignSelect").value = selectedCase.assigned_to_user_id || "";
      byId("saveCaseButton").hidden = !(hasPermission("cases:update:any") || hasPermission("cases:update:assigned"));
      byId("caseDetailStatus").disabled = byId("saveCaseButton").hidden;
      byId("caseReassignSelect").disabled = !hasPermission("cases:assign");
      byId("addCaseNoteButton").hidden = !(hasPermission("notes:create:any") || hasPermission("notes:create:assigned"));
      byId("caseNoteInput").hidden = byId("addCaseNoteButton").hidden;
      const notesAllowed = hasPermission("notes:read:any") || hasPermission("notes:read:assigned");
      const notes = notesAllowed ? await callApi("/api/cases/"+encodeURIComponent(id)+"/notes") : {items:[]};
      renderCaseNotes(notes.items);
      byId("caseDetailPanel").scrollIntoView({behavior:"smooth",block:"start"});
    } catch(error) { feedback("caseListFeedback",error.message,"error"); }
  };
  const refreshUsers = async () => {
    try {
      const result = await callApi("/api/users?limit=100");
      const table = byId("usersTable");
      table.replaceChildren();
      result.items.forEach((item) => {
        const row = document.createElement("tr");
        addCell(row,item.full_name+"\n"+item.username+"\n"+item.email);
        addCell(row,item.roles.join(", "));
        addCell(row,item.is_active?"Active":"Inactive");
        const action = document.createElement("td");
        if (hasPermission("users:update") && item.id !== identity.id) {
          const roleSelect = document.createElement("select");
          roleSelect.setAttribute("aria-label","Role for "+item.username);
          systemRoles.forEach((role) => {
            const option = document.createElement("option");
            option.value = role.slug;
            option.textContent = role.name;
            roleSelect.append(option);
          });
          roleSelect.value = item.roles[0] || "viewer";
          const saveRole = document.createElement("button");
          saveRole.className = "button button-quiet";
          saveRole.type = "button";
          saveRole.textContent = "Save role";
          saveRole.addEventListener("click",async () => {
            try {
              await callApi("/api/users/"+item.id+"/roles",{
                method:"PUT",body:JSON.stringify({role_slugs:[roleSelect.value]})
              });
              feedback("usersListFeedback","Role membership updated; the account must sign in again.","success");
              await refreshUsers();
            } catch(error) { feedback("usersListFeedback",error.message,"error"); }
          });
          action.append(roleSelect,saveRole);

          const reset = document.createElement("button");
          reset.className = "button button-quiet";
          reset.type = "button";
          reset.textContent = "Reset password";
          reset.addEventListener("click",async () => {
            try {
              const resetResult = await callApi("/api/users/"+item.id+"/reset-password",{method:"POST"});
              byId("temporaryPasswordPanel").hidden = false;
              byId("temporaryPasswordValue").textContent = resetResult.temporary_password;
              feedback("usersListFeedback","Temporary password generated for "+item.username+". Copy and share securely; it is shown once.","success");
            } catch(error) { feedback("usersListFeedback",error.message,"error"); }
          });
          action.append(reset);

          const toggle = document.createElement("button");
          toggle.className = "button button-quiet";
          toggle.type = "button";
          toggle.textContent = item.is_active?"Deactivate":"Reactivate";
          toggle.addEventListener("click",async () => {
            try {
              await callApi("/api/users/"+item.id+"/status",{method:"PATCH",body:JSON.stringify({is_active:!item.is_active})});
              await refreshUsers();
            } catch(error) { feedback("usersListFeedback",error.message,"error"); }
          });
          action.append(toggle);
        }
        row.append(action);
        table.append(row);
      });
      feedback("usersListFeedback",result.total+" named account(s).","success");
    } catch(error) { feedback("usersListFeedback",error.message,"error"); }
  };
  const loadRoleOptions = async () => {
    const result = await callApi("/api/roles");
    systemRoles = result.items;
    const select = byId("newRole");
    select.replaceChildren();
    systemRoles.forEach((role) => {
      const option = document.createElement("option");
      option.value = role.slug;
      option.textContent = role.name;
      select.append(option);
    });
    if (hasPermission("users:create")) select.value = "investigator";
  };
  byId("caseCreateForm").addEventListener("submit",async (event) => {
    event.preventDefault();
    const button = byId("createCaseButton");
    button.disabled = true;
    try {
      const payload = {
        title:byId("caseTitleInput").value,
        category:byId("caseCategoryInput").value,
        summary:byId("caseSummaryInput").value,
        priority:byId("casePriorityInput").value,
        classification:byId("caseClassificationInput").value,
        assigned_to_user_id:byId("caseInitialAssignee").value || null
      };
      const result = await callApi("/api/cases",{method:"POST",body:JSON.stringify(payload)});
      event.currentTarget.reset();
      feedback("caseCreateFeedback","Created "+result.case.case_number+".","success");
      await refreshCases();
      await openCase(result.case.id);
    } catch(error) { feedback("caseCreateFeedback",error.message,"error"); }
    finally { button.disabled=false; }
  });
  byId("refreshCasesButton").addEventListener("click",refreshCases);
  byId("caseSearchInput").addEventListener("keydown",(event)=>{if(event.key==="Enter")refreshCases();});
  byId("caseStatusFilter").addEventListener("change",refreshCases);
  byId("saveCaseButton").addEventListener("click",async () => {
    if (!selectedCase) return;
    try {
      const result = await callApi("/api/cases/"+selectedCase.id,{
        method:"PATCH",
        body:JSON.stringify({expected_version:selectedCase.version,status:byId("caseDetailStatus").value})
      });
      selectedCase = result.case;
      feedback("caseNoteFeedback","Case status saved. Version "+selectedCase.version+".","success");
      await refreshCases();
      await openCase(selectedCase.id);
    } catch(error) { feedback("caseNoteFeedback",error.message,"error"); }
  });
  byId("reloadCaseButton").addEventListener("click",()=>{if(selectedCase)openCase(selectedCase.id);});
  byId("caseReassignSelect").addEventListener("change",async () => {
    if (!selectedCase || !hasPermission("cases:assign")) return;
    try {
      const result = await callApi("/api/cases/"+selectedCase.id+"/assignment",{
        method:"POST",
        body:JSON.stringify({expected_version:selectedCase.version,assigned_to_user_id:byId("caseReassignSelect").value || null})
      });
      selectedCase = result.case;
      feedback("caseNoteFeedback","Case assignment saved.","success");
      await refreshCases();
      await openCase(selectedCase.id);
    } catch(error) { feedback("caseNoteFeedback",error.message,"error"); }
  });
  byId("addCaseNoteButton").addEventListener("click",async () => {
    if (!selectedCase) return;
    try {
      await callApi("/api/cases/"+selectedCase.id+"/notes",{method:"POST",body:JSON.stringify({body:byId("caseNoteInput").value})});
      byId("caseNoteInput").value = "";
      feedback("caseNoteFeedback","Note added to the append-only journal.","success");
      await openCase(selectedCase.id);
    } catch(error) { feedback("caseNoteFeedback",error.message,"error"); }
  });
  byId("userCreateForm").addEventListener("submit",async (event) => {
    event.preventDefault();
    try {
      const result = await callApi("/api/users",{method:"POST",body:JSON.stringify({
        username:byId("newUsername").value,
        full_name:byId("newFullName").value,
        email:byId("newEmail").value,
        role_slugs:[byId("newRole").value]
      })});
      byId("userCreateForm").reset();
      byId("newRole").value = "investigator";
      byId("temporaryPasswordPanel").hidden = false;
      byId("temporaryPasswordValue").textContent = result.temporary_password;
      feedback("userCreateFeedback","Account created. Copy the temporary password now; it will not be shown again.","success");
      await refreshUsers();
    } catch(error) { feedback("userCreateFeedback",error.message,"error"); }
  });
  byId("copyTemporaryPassword").addEventListener("click",async () => {
    try {
      await navigator.clipboard.writeText(byId("temporaryPasswordValue").textContent);
      feedback("userCreateFeedback","Temporary password copied.","success");
    } catch { feedback("userCreateFeedback","Clipboard access is unavailable. Select and copy the password manually.","error"); }
  });
  byId("refreshUsersButton").addEventListener("click",refreshUsers);
  fetch("/healthz",{cache:"no-store"}).catch(()=>{byId("connectionText").textContent="API unavailable";});
  byId("usernameInput").focus();
})();