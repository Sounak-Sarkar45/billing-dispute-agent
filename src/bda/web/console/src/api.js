// Same-origin calls with the session cookie. State-changing calls carry X-BDA-Console (the server's CSRF guard).
async function call(method, path, body) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-BDA-Console"] = "1";
  const r = await fetch(path, { method, headers, credentials: "same-origin",
    body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    const err = new Error(typeof data.detail === "string" ? data.detail : `Request failed (${r.status})`);
    err.status = r.status;
    throw err;
  }
  return data;
}

export const api = {
  session: () => call("GET", "/console/session"),
  login: (email, password) => call("POST", "/console/login", { email, password }),
  logout: () => call("POST", "/console/logout"),
  disputes: () => call("GET", "/v1/disputes?limit=100"),
  dispute: (id) => call("GET", `/v1/disputes/${encodeURIComponent(id)}`),
  customers: () => call("GET", "/v1/customers"),
  invoices: (c) => call("GET", `/v1/customers/${encodeURIComponent(c)}/invoices`),
  file: (body) => call("POST", "/v1/disputes", body),
  decide: (id, body) => call("POST", `/v1/approvals/${encodeURIComponent(id)}`, body),
};

export const money = (minor) =>
  minor === null || minor === undefined ? "—" :
  (minor / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

export const when = (iso) => {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
};
