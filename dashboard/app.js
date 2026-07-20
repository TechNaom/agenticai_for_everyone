const form = document.querySelector("#review-form");
const findingsEl = document.querySelector("#findings");
const warningsEl = document.querySelector("#warnings");
const metricResultsEl = document.querySelector("#metric-results");
const reportEl = document.querySelector("#report");
const promptTraceEl = document.querySelector("#prompt-trace");
const stepLogsEl = document.querySelector("#step-logs");
const traceStatusEl = document.querySelector("#trace-status");
const agentBoxes = Array.from(document.querySelectorAll(".agent-box"));
const STEP_DELAY_MS = 900;
const periodTypeEl = document.querySelector("#period-type");
const fiscalYearEl = document.querySelector("#fiscal-year");
const periodEl = document.querySelector("#period");

function parseCsv(value) {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function renderList(element, items, emptyText) {
  element.innerHTML = "";
  if (!items.length) {
    const item = document.createElement("li");
    item.textContent = emptyText;
    element.appendChild(item);
    return;
  }
  for (const text of items) {
    const item = document.createElement("li");
    item.textContent = text;
    element.appendChild(item);
  }
}

function renderMetrics(metricResults) {
  metricResultsEl.innerHTML = "";
  for (const result of metricResults) {
    const card = document.createElement("article");
    card.className = "metric-card";

    const title = document.createElement("h3");
    title.textContent = `${result.metric} (${result.unit})`;
    card.appendChild(title);

    const table = document.createElement("table");
    table.innerHTML = `
      <thead>
        <tr>
          <th>Rank</th>
          <th>Bank</th>
          <th>Value</th>
          <th>Delta</th>
        </tr>
      </thead>
      <tbody></tbody>
    `;
    const tbody = table.querySelector("tbody");
    for (const row of result.rows) {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td class="rank">#${row.rank}</td>
        <td>${row.ticker}</td>
        <td>${Number(row.value).toLocaleString()}</td>
        <td>${Number(row.delta_from_best).toLocaleString()}</td>
      `;
      tbody.appendChild(tr);
    }
    card.appendChild(table);
    metricResultsEl.appendChild(card);
  }
}

function renderPromptTrace(promptTrace) {
  promptTraceEl.innerHTML = "";
  if (!promptTrace.length) {
    const empty = document.createElement("p");
    empty.textContent = "Code path selected. No prompts were sent to agent LLM clients.";
    promptTraceEl.appendChild(empty);
    return;
  }

  for (const item of promptTrace) {
    const card = document.createElement("article");
    card.className = "prompt-card";
    card.innerHTML = `
      <h3>${item.agent}</h3>
      <div class="prompt-grid">
        <div>
          <strong>Prompt</strong>
          <pre>${item.prompt}</pre>
        </div>
        <div>
          <strong>Model response</strong>
          <pre>${item.response}</pre>
        </div>
      </div>
    `;
    promptTraceEl.appendChild(card);
  }
}

function renderStepLogs(stepLogs) {
  stepLogsEl.innerHTML = "";
  if (!stepLogs.length) {
    const empty = document.createElement("p");
    empty.textContent = "No step logs returned.";
    stepLogsEl.appendChild(empty);
    return;
  }

  for (const entry of stepLogs) {
    const item = document.createElement("article");
    item.className = "log-item";
    const time = new Date(entry.timestamp).toLocaleTimeString();
    item.innerHTML = `
      <div class="log-meta">
        <span>${time}</span>
        <strong>${entry.node}</strong>
        <em>${entry.event}</em>
      </div>
      <p>${entry.message}</p>
      <pre>${JSON.stringify(entry.details || {}, null, 2)}</pre>
    `;
    stepLogsEl.appendChild(item);
  }
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function resetTrace() {
  for (const box of agentBoxes) {
    box.classList.remove("active", "running", "done", "skipped");
  }
}

async function animateTrace(nodeTrace) {
  resetTrace();
  if (!nodeTrace.length) {
    traceStatusEl.textContent = "No graph trace returned";
    return;
  }

  const executed = new Set(nodeTrace);
  for (const box of agentBoxes) {
    if (!executed.has(box.dataset.node)) {
      box.classList.add("skipped");
    }
  }

  for (const node of nodeTrace) {
    const box = agentBoxes.find((item) => item.dataset.node === node);
    if (!box) {
      continue;
    }
    box.classList.remove("skipped");
    box.classList.add("running", "active");
    traceStatusEl.textContent = `Running: ${box.querySelector("h3").textContent}`;
    await sleep(STEP_DELAY_MS);
    box.classList.remove("running");
    box.classList.add("done");
  }

  traceStatusEl.textContent = `Completed: ${nodeTrace.join(" -> ")}`;
}

async function runPeerReview(event) {
  event.preventDefault();
  traceStatusEl.textContent = "Running LangGraph workflow";
  resetTrace();
  reportEl.textContent = "Running peer-review graph...";
  findingsEl.innerHTML = "";
  warningsEl.innerHTML = "";
  metricResultsEl.innerHTML = "";
  promptTraceEl.innerHTML = "";
  stepLogsEl.innerHTML = "";

  const payload = {
    query: "Compare selected peer banks",
    orchestration_mode: document.querySelector("#orchestration-mode").value,
    banks: parseCsv(document.querySelector("#banks").value),
    metrics: parseCsv(document.querySelector("#metrics").value),
    fiscal_year: Number(fiscalYearEl.value),
    period: periodEl.value.trim(),
    period_type: periodTypeEl.value,
  };

  const response = await fetch("/peer-review", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    reportEl.textContent = `Request failed: ${response.status}`;
    return;
  }

  const result = await response.json();
  await animateTrace(result.node_trace || []);
  renderList(findingsEl, result.findings || [], "No findings generated.");
  renderList(warningsEl, result.validation_warnings || [], "No validation warnings.");
  renderMetrics(result.metric_results || []);
  renderPromptTrace(result.prompt_trace || []);
  renderStepLogs(result.step_logs || []);
  reportEl.textContent = result.final_report || "No report returned.";
}

function syncPeriodDefaults() {
  if (periodTypeEl.value === "quarterly") {
    fiscalYearEl.value = "2026";
    periodEl.value = "Q1";
  }
  if (periodTypeEl.value === "half_yearly") {
    fiscalYearEl.value = "2026";
    periodEl.value = "H1";
  }
  if (periodTypeEl.value === "yearly") {
    fiscalYearEl.value = "2025";
    periodEl.value = "FY";
  }
}

periodTypeEl.addEventListener("change", syncPeriodDefaults);
form.addEventListener("submit", runPeerReview);

form.dispatchEvent(new Event("submit"));
