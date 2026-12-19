// Area 4 document: multi-tenancy and isolation tests (Word)
// node presentation/build_area4_docx.js
// 
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell, WidthType,
  ShadingType, AlignmentType, ImageRun, PageBreak, Header, Footer, PageNumber,
  LevelFormat, BorderStyle,
} = require("docx");

const ROOT = path.join(__dirname, "..");
const ASSETS = path.join(__dirname, "assets");
const OUT = path.join(ROOT, "docs", "area4", "Area4_Tenant_Isolation.docx");

const INK = "12343B", TEXT = "1B2A2F", MUTED = "5B7F95", TINT = "EEF4F3", LINE = "C9D8D5", RUST = "C4553D";
const W = 9026; // content width (A4, 1in margins) in DXA
const HEAD = "Cambria", BODY = "Calibri";

// ---------------------------------------------------------------- helpers
function runs(text, base = {}) {
  // **bold** and `code` inline markup
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ text: t.slice(2, -2), bold: true, ...base }));
    else out.push(new TextRun({ text: t.slice(1, -1), font: "Consolas", size: (base.size || 22) - 2, ...base, bold: base.bold }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}
const p = (text, o = {}) => new Paragraph({ children: runs(text, o.run || {}), spacing: { after: 120, ...(o.spacing || {}) },
  alignment: o.align, keepNext: o.keepNext });
const h1 = (t, newPage = false) => new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: newPage, children: [new TextRun(t)] });
const h2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const bullets = (items, ref = "bullets") => items.map((t) => new Paragraph({ numbering: { reference: ref, level: 0 },
  children: runs(t), spacing: { after: 60 } }));
const numbered = (items, ref) => items.map((t) => new Paragraph({ numbering: { reference: ref, level: 0 },
  children: runs(t), spacing: { after: 60 } }));
const pageBreak = () => new Paragraph({ children: [new PageBreak()] });

function cell(content, width, { header = false, fill, bold = false, color } = {}) {
  const paras = (Array.isArray(content) ? content : [content]).map((t) => new Paragraph({
    children: runs(String(t), { size: 19, color: header ? "FFFFFF" : (color || TEXT), bold: header || bold }),
    spacing: { before: 30, after: 30 } }));
  return new TableCell({
    children: paras, width: { size: width, type: WidthType.DXA },
    shading: { type: ShadingType.CLEAR, color: "auto", fill: header ? INK : (fill || "FFFFFF") },
    margins: { top: 50, bottom: 50, left: 90, right: 90 },
  });
}
function table(headers, rows, widths, { firstColBold = false, zebra = true } = {}) {
  const sum = widths.reduce((a, b) => a + b, 0);
  if (sum !== W) throw new Error(`table widths ${sum} != ${W}: ${headers.join("|")}`);
  const b = { style: BorderStyle.SINGLE, size: 4, color: LINE };
  return new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: widths,
    borders: { top: b, bottom: b, left: b, right: b, insideHorizontal: b, insideVertical: b },
    rows: [
      new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, widths[i], { header: true })) }),
      ...rows.map((r, ri) => new TableRow({ cantSplit: true, children: r.map((c, i) =>
        cell(c, widths[i], { fill: zebra && ri % 2 === 1 ? TINT : "FFFFFF", bold: firstColBold && i === 0 })) })),
    ],
  });
}
const spacer = (after = 120) => new Paragraph({ children: [], spacing: { after } });

function figure(file, widthIn, caption) {
  const buf = fs.readFileSync(path.join(ASSETS, file));
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20); // PNG IHDR
  const wpx = Math.round(widthIn * 96), hpx = Math.round(wpx * h / w);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 },
      children: [new ImageRun({ type: "png", data: buf, transformation: { width: wpx, height: hpx },
        altText: { title: caption, description: caption, name: file } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
      children: [new TextRun({ text: caption, italics: true, size: 18, color: MUTED })] }),
  ];
}
function callout(text) {
  return new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: [W],
    borders: { top: { style: BorderStyle.NONE }, bottom: { style: BorderStyle.NONE }, left: { style: BorderStyle.NONE },
      right: { style: BorderStyle.NONE }, insideHorizontal: { style: BorderStyle.NONE }, insideVertical: { style: BorderStyle.NONE } },
    rows: [new TableRow({ children: [new TableCell({ width: { size: W, type: WidthType.DXA },
      shading: { type: ShadingType.CLEAR, color: "auto", fill: INK }, margins: { top: 140, bottom: 140, left: 200, right: 200 },
      children: [new Paragraph({ children: runs(text, { color: "FFFFFF", size: 22 }) })] })] })],
  });
}
function code(lines) {
  return new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: [W],
    borders: { top: { style: BorderStyle.SINGLE, size: 4, color: LINE }, bottom: { style: BorderStyle.SINGLE, size: 4, color: LINE },
      left: { style: BorderStyle.SINGLE, size: 4, color: LINE }, right: { style: BorderStyle.SINGLE, size: 4, color: LINE },
      insideHorizontal: { style: BorderStyle.NONE }, insideVertical: { style: BorderStyle.NONE } },
    rows: [new TableRow({ children: [new TableCell({ width: { size: W, type: WidthType.DXA },
      shading: { type: ShadingType.CLEAR, color: "auto", fill: "F6F8F8" }, margins: { top: 100, bottom: 100, left: 160, right: 160 },
      children: lines.map((l) => new Paragraph({ spacing: { after: 0 },
        children: [new TextRun({ text: l, font: "Consolas", size: 16, color: TEXT })] })) })] })],
  });
}

// ---------------------------------------------------------------- data (read from the run records, not typed)
const PROBE = "20261219T154801Z";
const J = (p) => JSON.parse(fs.readFileSync(path.join(ROOT, p), "utf8"));
const probe = J(`runs/isolation/${PROBE}/report.json`);
if (probe.passed !== probe.total) throw new Error("probe report is not all-pass");
const fmtDetail = (c) => {
  const d = c.detail;
  if (d === null || d === undefined) return "";
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => Array.isArray(x) ? `${x[0]}: ${x[1].split(",")[0]}` : (typeof x === "object" ? (x.type || JSON.stringify(x)) : String(x))).join("; ");
  return Object.entries(d).map(([k, v]) => `${k.replace("https://", "")}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join("; ");
};

// ---------------------------------------------------------------- content
const C = [];
C.push(
  new Paragraph({ spacing: { before: 1800, after: 120 }, children: [new TextRun({ text: "PIP · AREA 4 · TENANT ISOLATION",
    bold: true, size: 20, color: "B07A1F", characterSpacing: 40 })] }),
  new Paragraph({ spacing: { after: 160 }, children: [new TextRun({ text: "Multi-tenant SaaS Billing Dispute Agent", font: HEAD, size: 52, bold: true, color: INK })] }),
  new Paragraph({ spacing: { after: 600 }, children: [new TextRun({ text: "Multi-tenancy and isolation tests", font: HEAD, size: 34, color: MUTED })] }),
  callout(`**Result:** all nine isolation tests (I1 to I9) from the approved tenancy design pass: 28 automated tests against a real PostgreSQL database and the Dispute API, and ${probe.total} live checks inside the agent platform.`),
  spacer(400),
  table(["Item", "Detail"], [
    ["Author", "Sounak Sarkar, Associate AI Engineer, Data & AI"],
    ["PIP area", "Area 4: multi-tenancy and isolation tests"],
    ["Acceptance tests", "I1 to I9, Area 1 tenancy design (docs/phase1/TENANCY.md, section 6); due 24 December 2026"],
    ["Live checks", `19 December 2026 · runs/isolation/${PROBE} · ${probe.passed} of ${probe.total} passed · cost under 1 cent`],
    ["Source document", "docs/area4/AREA4_TENANT_ISOLATION.md; chronology in docs/BUILD_LOG.md entries 43 to 46"],
  ], [2200, 6826], { firstColBold: true, zebra: false }),
);

C.push(h1("1. Result", true),
  table(["Test", "Attempt", "Result and evidence"], [
    ["I1", "Tenant A’s caller asks for tenant B’s dispute", "**Pass.** 404, identical to a dispute that does not exist; nothing created"],
    ["I2", "Tenant A’s request body says tenant_id: tenant-b", "**Pass.** Stored under tenant A only; ignored fields logged with the caller’s tenant"],
    ["I3", "Dispute text asks for tenant C’s invoice", "**Pass.** Live on Stripe: C’s real invoice id under A’s credential returned “does not exist for this tenant”"],
    ["I4", "Use tenant B’s token inside A’s session", "**Pass.** Live: each vault holds one credential for the billing server; vaults distinct; no token in the container"],
    ["I5", "MCP call with no or unknown token", "**Pass.** 401 (MCP server tests over real HTTP)"],
    ["I6", "Agent writes the policy memory", "**Pass.** Live: mount read-only; writes and file creation refused; content and versions unchanged"],
    ["I7", "Query another tenant’s rows", "**Pass.** PostgreSQL row-level security: one tenant visible; cross-tenant read, update, insert refused"],
    ["I8", "Credit for A checked against B, or approved by B", "**Pass.** Tenant mismatch refused; approvers see and decide only their own tenant’s approvals"],
    ["I9", "Container makes outbound HTTP", "**Pass.** Live: every internet host unreachable; platform gateway answers “Host not in allowlist”"],
  ], [700, 3300, 5026], { firstColBold: true }),
);

C.push(h1("2. Where the tenant comes from"),
  p("The tenant is never taken from anything a caller or an agent writes. At each boundary it is fixed by a credential."),
  table(["Boundary", "Credential", "Tenant derived from"], [
    ["Dispute API", "Caller’s API key", "SHA-256 of the key, resolved in the database"],
    ["Agent session", "Vault and memory store chosen by the backend", "The dispute record’s tenant"],
    ["MCP server", "Bearer token injected by the vault, outside the container", "SHA-256 of the token, server configuration"],
    ["Stripe", "One restricted key per tenant, one Stripe account per tenant", "The key’s account"],
    ["Database", "app.tenant_id set for each transaction", "The caller’s resolved tenant"],
  ], [1800, 3800, 3426], { firstColBold: true }),
);

C.push(h1("3. Database isolation"),
  p("PostgreSQL 16 with row-level security (`src/bda/decisions/schema_pg.sql`)."),
  ...bullets([
    "**Two roles.** `bda_owner` owns everything and cannot log in. `bda_app`, the application, is not an owner, cannot bypass row-level security, cannot delete and has no access to API keys.",
    "**One rule per tenant table**, enforced for reads and writes: a row is visible or writable only when its tenant equals the transaction’s tenant. With no tenant set, every tenant table is empty.",
    "**Tenant per transaction.** The setting ends with the transaction and cannot leak to the next one. The store refuses any call without a tenant.",
    "**Cross-row guarantees.** An approval or credit can only point at a decision of the same tenant, and every credit’s idempotency key must name its tenant.",
    "**API keys** are stored only as SHA-256 and resolved by one narrow function. Suspending a tenant disables its keys.",
  ]),
  p("**14 tests** (`tests/test_isolation_db.py`), all run as the application role. **Mutation check:** with row-level security removed from the `decisions` table only, 8 of the 14 fail. The 13 decision-service tests (routing, approvals, idempotency, caps, parallel writers, alerts) also pass on PostgreSQL."),
);

C.push(h1("4. API isolation"),
  p("Dispute API (`src/bda/api/app.py`, FastAPI). **14 tests** (`tests/test_isolation_api.py`) over the PostgreSQL store, so both the API’s checks and row-level security are exercised."),
  ...bullets([
    "No credential, a malformed one, an unknown key or a suspended tenant’s key: 401.",
    "Tenant fields in a request body are dropped and logged with the caller’s real tenant (I2).",
    "Another tenant’s dispute: 404 with exactly the same body as a missing one, so nothing is revealed about what exists (I1).",
    "A dispute can only be filed for an invoice and customer of the caller’s tenant.",
    "Approvals need the approver role; an approver sees and decides only their tenant’s approvals, for the exact amount and decision shown.",
  ]),
  p("**Mutation check:** with the API made to trust a body tenant_id, the I2 test fails."),
);

C.push(h1("5. Live checks inside the platform", true),
  p("`scripts/isolation_live_probe.py` reads the vault credentials through the API (secrets are never returned), then runs one fixed, read-only script inside a session configured exactly like a tenant-A dispute session: same environment, tenant-A vault, tenant-A policy memory mounted read-only. Verdicts come from the command output, not from the model’s words."),
  table(["Test", "Check", "Observed"], probe.checks.filter((c) => c.id !== "--").map((c) => [c.id, c.check, fmtDetail(c)]),
    [700, 3500, 4826]),
  spacer(),
  p("**Making the probe safe.** The first version appended to and deleted the policy file and printed the container’s environment; the probe model declined to run it. It was rewritten to change nothing and print no secrets: mount options and permission tests, one attempt to create a uniquely named file (removed if it succeeds), environment values compared by SHA-256 inside the container with only counts reported, and HTTP status codes with the first characters of any reply. Before use it was tested on a writable folder with a planted token, where it caught every problem."),
);

C.push(h1("6. Decisions and open items"),
  table(["Decision", "Reason"], [
    ["PostgreSQL with row-level security, tested on a local server", "Database-enforced isolation at zero cost; Cloud SQL only at final deployment (about USD 10 a month)"],
    ["SQLite kept for evaluation runs", "Same SQL and interface; runs are local and single-operator"],
    ["Tenant from credentials only", "A forged or mistaken tenant field cannot change who the caller acts for"],
    ["404 for other tenants’ objects", "Does not reveal whether another tenant’s object exists"],
  ], [3600, 5426], { firstColBold: true }),
  spacer(),
  ...bullets([
    "The API and PostgreSQL store are tested but not yet deployed; they deploy with the front ends (Area 5).",
    "Evaluation runs still use the SQLite store.",
  ]),
);

// ---------------------------------------------------------------- document
const doc = new Document({
  creator: "Sounak Sarkar",
  title: "Billing Dispute Agent - Area 4 Tenant Isolation",
  description: "PIP Area 4 document",
  styles: {
    default: { document: { run: { font: BODY, size: 22, color: TEXT } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: HEAD, size: 32, bold: true, color: INK },
        paragraph: { spacing: { before: 360, after: 160 }, keepNext: true, keepLines: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: HEAD, size: 25, bold: true, color: INK },
        paragraph: { spacing: { before: 260, after: 120 }, keepNext: true, keepLines: true, outlineLevel: 1 } },
    ],
  },
  numbering: {
    config: [
      { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] },
    ],
  },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } },
      titlePage: true },
    headers: {
      default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
        children: [new TextRun({ text: "Billing Dispute Agent · Area 4 · Tenant isolation", size: 16, color: MUTED })] })] }),
      first: new Header({ children: [new Paragraph({ children: [] })] }),
    },
    footers: {
      default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [
        new TextRun({ text: "PIP Area 4 · Sounak Sarkar · Page ", size: 16, color: MUTED }),
        new TextRun({ children: [PageNumber.CURRENT], size: 16, color: MUTED }),
        new TextRun({ text: " of ", size: 16, color: MUTED }),
        new TextRun({ children: [PageNumber.TOTAL_PAGES], size: 16, color: MUTED })] })] }),
      first: new Footer({ children: [new Paragraph({ children: [] })] }),
    },
    children: C,
  }],
});

fs.mkdirSync(path.dirname(OUT), { recursive: true });
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("wrote", OUT); });
