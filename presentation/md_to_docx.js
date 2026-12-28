// Markdown area document -> Word, in the same style as the Area 5 document.
// node presentation/md_to_docx.js docs/area6/AREA6_COST_SECURITY_ADK.md docs/area6/Area6_Cost_Security_ADK.docx "Area 6 · Cost, security and ADK"
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell, WidthType,
  ShadingType, AlignmentType, ImageRun, PageBreak, Header, Footer, PageNumber,
  LevelFormat, BorderStyle,
} = require("docx");
const [, , SRC, OUT, LABEL] = process.argv;
const INK = "12343B", TEXT = "1B2A2F", MUTED = "5B7F95", TINT = "EEF4F3", LINE = "C9D8D5", RUST = "C4553D";
const W = 9026; // content width (A4, 1in margins) in DXA
const HEAD = "Cambria", BODY = "Calibri";

// ---------------------------------------------------------------- helpers
function runs(text, base = {}) {
  // **bold** and `code` inline markup
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ text: t.slice(2, -2), bold: true, ...base }));
    else if (t.startsWith("*")) out.push(new TextRun({ text: t.slice(1, -1), italics: true, ...base }));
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


const h3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: runs(t) });
function widths(rows) {
  const n = rows[0].length, len = Array(n).fill(4);
  rows.forEach((r) => r.forEach((c, i) => { len[i] = Math.max(len[i], Math.min(60, c.length)); }));
  const tot = len.reduce((a, b) => a + b, 0);
  const w = len.map((l) => Math.max(900, Math.round(W * l / tot)));
  const diff = W - w.reduce((a, b) => a + b, 0);
  w[w.indexOf(Math.max(...w))] += diff;
  return w;
}
const lines = fs.readFileSync(SRC, "utf8").split("\n");
const C = [];
let i = 0, title = "", first = true;
const splitRow = (l) => l.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
while (i < lines.length) {
  const l = lines[i];
  if (l.startsWith("# ")) {
    title = l.slice(2).trim();
    C.push(new Paragraph({ spacing: { before: 1200, after: 120 }, children: [new TextRun({ text: "PIP · " + LABEL.toUpperCase(),
      bold: true, size: 20, color: "B07A1F" })] }),
      new Paragraph({ spacing: { after: 160 }, children: [new TextRun({ text: "Multi-tenant SaaS Billing Dispute Agent", font: HEAD, size: 48, bold: true, color: INK })] }),
      new Paragraph({ spacing: { after: 400 }, children: [new TextRun({ text: title.replace(/^Area \d+ — /, ""), font: HEAD, size: 32, color: MUTED })] }),
      new Paragraph({ spacing: { after: 400 }, children: [new TextRun({ text: "Sounak Sarkar, AI Engineer · " + new Date().toISOString().slice(0, 10), size: 20, color: MUTED })] }));
    i++; continue;
  }
  if (l.startsWith("## ")) { C.push(h1(l.slice(3).trim(), first)); first = false; i++; continue; }   // new page after the cover only
  if (l.startsWith("### ")) { C.push(h2(l.slice(4).trim())); i++; continue; }
  if (l.startsWith("#### ")) { C.push(h3(l.slice(5).trim())); i++; continue; }
  if (l.startsWith("```")) {
    const buf = []; i++;
    while (i < lines.length && !lines[i].startsWith("```")) buf.push(lines[i++]);
    i++; C.push(code(buf), spacer(120)); continue;
  }
  if (l.trim().startsWith("|")) {
    const rows = [];
    while (i < lines.length && lines[i].trim().startsWith("|")) {
      if (!/^\s*\|[\s:|-]+\|\s*$/.test(lines[i])) rows.push(splitRow(lines[i]));
      i++;
    }
    C.push(table(rows[0], rows.slice(1), widths(rows)), spacer(160)); continue;
  }
  if (/^\s*- /.test(l)) {
    const items = [];
    while (i < lines.length && /^\s*- /.test(lines[i])) {
      let t = lines[i].replace(/^\s*- /, ""); i++;
      while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !/^\s*- /.test(lines[i])) t += " " + lines[i++].trim();
      items.push(t);
    }
    C.push(...bullets(items), spacer(80)); continue;
  }
  if (l.trim() === "") { i++; continue; }
  let t = l.trim(); i++;
  while (i < lines.length && lines[i].trim() && !/^(#|\||- |```)/.test(lines[i].trim())) t += " " + lines[i++].trim();
  C.push(p(t));
}
// ---------------------------------------------------------------- document
const doc = new Document({
  creator: "Sounak Sarkar",
  title: "Billing Dispute Agent - " + title,
  description: "PIP " + LABEL,
  styles: {
    default: { document: { run: { font: BODY, size: 22, color: TEXT } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: HEAD, size: 32, bold: true, color: INK },
        paragraph: { spacing: { before: 360, after: 160 }, keepNext: true, keepLines: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: HEAD, size: 25, bold: true, color: INK },
        paragraph: { spacing: { before: 260, after: 120 }, keepNext: true, keepLines: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: HEAD, size: 22, bold: true, color: INK },
        paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, keepLines: true, outlineLevel: 2 } },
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
        children: [new TextRun({ text: "Billing Dispute Agent · " + LABEL, size: 16, color: MUTED })] })] }),
      first: new Header({ children: [new Paragraph({ children: [] })] }),
    },
    footers: {
      default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [
        new TextRun({ text: "PIP " + LABEL.split(" · ")[0] + " · Sounak Sarkar · Page ", size: 16, color: MUTED }),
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
