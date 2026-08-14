type RunState =
  | "created"
  | "planning"
  | "awaiting_approval"
  | "executing"
  | "verifying"
  | "failed"
  | "cancelled"
  | "succeeded";

interface RunEvent {
  sequence: number;
  state: RunState;
  kind: string;
  payload: Record<string, unknown>;
}
interface RunResponse {
  run_id: string;
  state: RunState;
  connector_mode: "simulated" | "real";
  plan: { version: number; actions: Array<{ risk: string; requires_approval: boolean }> };
  verification: { passed: boolean; assertions: Array<{ name: string; passed: boolean }> } | null;
  events: RunEvent[];
  error: string | null;
}

const form = document.querySelector<HTMLFormElement>("#room-form");
const output = document.querySelector<HTMLElement>("#run-output");
if (!form || !output) throw new Error("required UI elements are missing");
const runOutput: HTMLElement = output;

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  runOutput.textContent = "Planning…";
  const data = new FormData(form);
  const response = await fetch("http://127.0.0.1:8765/runs/room-boundary", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      objective: String(data.get("objective")),
      width_mm: Number(data.get("width_mm")),
      depth_mm: Number(data.get("depth_mm")),
      origin: { x: Number(data.get("origin_x")), y: Number(data.get("origin_y")) },
      layer: String(data.get("layer")),
      expected_document_id: "fixture-room-001",
      expected_fingerprint: "sha256:empty",
    }),
  });
  const run = (await response.json()) as RunResponse | { error: string };
  if (!("run_id" in run)) {
    runOutput.textContent = `Request failed: ${run.error}`;
    return;
  }
  renderRun(run);
});

function renderRun(run: RunResponse): void {
  runOutput.innerHTML = `
    <p><strong>Run:</strong> ${run.run_id}</p>
    <p><strong>State:</strong> ${run.state}</p>
    <p><strong>Connector:</strong> ${run.connector_mode} (not real AutoCAD)</p>
    <p><strong>Plan:</strong> v${run.plan.version}; risk ${run.plan.actions[0]?.risk}</p>
    <p><strong>Verification:</strong> ${run.verification?.passed ? "passed" : "not passed"}</p>
    ${run.error ? `<p role="alert"><strong>Error:</strong> ${escapeHtml(run.error)}</p>` : ""}
    ${run.verification ? `<details><summary>Verification assertions</summary><ul>${run.verification.assertions.map((assertion) => `<li>${escapeHtml(assertion.name)}: ${assertion.passed ? "passed" : "failed"}</li>`).join("")}</ul></details>` : ""}
    ${recoveryGuidance(run)}
    ${run.state === "awaiting_approval" ? '<button id="approve-run" type="button">Approve this exact plan</button>' : ""}
    <details open><summary>Trace</summary><pre>${escapeHtml(JSON.stringify(run.events, null, 2))}</pre></details>`;
  document.querySelector<HTMLButtonElement>("#approve-run")?.addEventListener("click", async () => {
    runOutput.insertAdjacentHTML("afterbegin", "<p>Signing and applying this plan…</p>");
    const tokenResponse = await fetch(
      `http://127.0.0.1:8765/runs/${encodeURIComponent(run.run_id)}/approval-token`,
      { method: "POST" },
    );
    const issued = (await tokenResponse.json()) as { token?: string; error?: string };
    if (!issued.token) {
      runOutput.insertAdjacentHTML("afterbegin", `<p>Approval failed: ${escapeHtml(issued.error ?? "unknown error")}</p>`);
      return;
    }
    const approvalResponse = await fetch(
      `http://127.0.0.1:8765/runs/${encodeURIComponent(run.run_id)}/approve`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: issued.token }),
      },
    );
    const approved = (await approvalResponse.json()) as RunResponse | { error: string };
    if (!("run_id" in approved)) {
      runOutput.insertAdjacentHTML("afterbegin", `<p>Approval failed: ${escapeHtml(approved.error)}</p>`);
      return;
    }
    renderRun(approved);
  });
}

function recoveryGuidance(run: RunResponse): string {
  if (run.state === "awaiting_approval") {
    return "<p>Review the plan version, risk, active document, and requested layer before approving.</p>";
  }
  if (run.state === "failed") {
    return "<p><strong>Recovery:</strong> inspect the trace for rollback status, confirm the active document and fingerprint, then submit a fresh request. Do not reuse an old approval.</p>";
  }
  if (run.state === "cancelled") {
    return "<p>The run was cancelled before execution. Confirm document state before starting another run.</p>";
  }
  return "";
}

function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, (character) => {
    const entities: Record<string, string> = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#039;",
    };
    return entities[character] ?? character;
  });
}
