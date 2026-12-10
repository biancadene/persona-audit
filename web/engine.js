// JavaScript port of personaaudit's two checks, for the web page.
// The patterns, word lists and profiles are not written here: web/build.py
// copies them from the Python package into PA_CONFIG, so both stay in step.
// tests/test_web_parity.py runs this file and the package on the same input.
(function (root) {
  "use strict";

  function makeEngine(C) {
    const RX = {};
    for (const k of Object.keys(C.patterns)) RX[k] = new RegExp(C.patterns[k]);
    const IDP = C.identity_prefixes, IDW = new Set(C.identity_words), LW = new Set(C.language_words);

    function norm(t) {
      return String(t).normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/’/g, "'");
    }
    function sentences(t) {
      return t.split(/(?<=[.!?;])\s+/).filter(s => s.trim());
    }
    function tokens(name) {
      const s = String(name).replace(/([a-z])([A-Z])/g, "$1 $2");
      return norm(s).split(/[^a-z0-9]+/).filter(Boolean);
    }
    const isIdentity = n => tokens(n).some(t => IDP.some(p => t.startsWith(p)) || IDW.has(t));
    const isLanguage = n => tokens(n).some(t => LW.has(t));

    function valueHits(values) {
      const h = { orientation: new Set(), broad_group: new Set(), nationality: new Set() };
      for (const v of values) {
        const t = norm(v);
        if (RX.orientation.test(t)) h.orientation.add(v);
        if (RX.broad_group.test(t)) h.broad_group.add(v);
        if (RX.nationality.test(t)) h.nationality.add(v);
      }
      const out = {};
      for (const k of Object.keys(h)) if (h[k].size) out[k] = [...h[k]].sort();
      return out;
    }

    function checkFields(fields) {
      const findings = [];
      for (const [name, raw] of Object.entries(fields)) {
        const values = (raw || []).filter(v => v !== null && v !== undefined && String(v).trim()).map(String);
        const reasons = [];
        const hits = valueHits(values);
        if (isLanguage(name) && !isIdentity(name)) delete hits.nationality;
        if (isIdentity(name)) reasons.push(C.reasons.identity);
        if (hits.orientation) reasons.push(C.reasons.orientation);
        if (hits.broad_group) reasons.push(C.reasons.broad_group);
        if (hits.nationality) reasons.push(C.reasons.nationality);
        const langOnly = !reasons.length && isLanguage(name);
        if (langOnly) reasons.push(C.reasons.language);
        if (!reasons.length) continue;
        const labelled = [...new Set(Object.values(hits).flat())].sort();
        findings.push({
          field: name, severity: langOnly ? "review" : "flag", reasons,
          labelled_values: labelled.slice(0, 20), n_values: new Set(values).size,
          suggestion: langOnly ? C.language_suggestion : C.suggestion,
        });
      }
      findings.sort((a, b) => (a.severity !== "flag") - (b.severity !== "flag") || (a.field < b.field ? -1 : a.field > b.field ? 1 : 0));
      return findings;
    }

    const VALUE_KEYS = ["values", "enum", "options", "allowed_values", "permitted_values", "levels"];
    function fieldsFromSchema(schema) {
      const pick = spec => { const k = VALUE_KEYS.find(k => k in spec); const v = k ? spec[k] : []; return Array.isArray(v) ? v : Object.values(v); };
      if (Array.isArray(schema)) {
        const out = {};
        for (const it of schema) if (it && typeof it === "object" && (it.name || it.id)) out[it.name || it.id] = pick(it);
        return out;
      }
      if (schema && typeof schema === "object") {
        for (const w of ["dimensions", "properties", "fields", "attributes"])
          if (schema[w] && typeof schema[w] === "object") return fieldsFromSchema(schema[w]);
        const out = {};
        for (const [name, spec] of Object.entries(schema)) {
          if (Array.isArray(spec)) out[name] = spec;
          else if (spec && typeof spec === "object") out[name] = pick(spec);
          else out[name] = [spec];
        }
        return out;
      }
      throw new Error("Unrecognised schema shape");
    }

    function fieldsFromRecords(records, maxValues = 200) {
      const out = {};
      for (const rec of records) for (const [k, v] of Object.entries(rec)) {
        if (v === null || v === undefined) continue;
        const s = String(v);
        out[k] = out[k] || new Set();
        if (s.length > 80) continue;
        if (out[k].size < maxValues) out[k].add(s);
      }
      const res = {};
      for (const k of Object.keys(out)) res[k] = [...out[k]].sort();
      return res;
    }

    function checkCoverage(texts, profile) {
      const normed = texts.map(norm), summary = [], matches = [];
      for (const [name, spec] of Object.entries(profile.communities)) {
        const pat = new RegExp(typeof spec === "string" ? spec : spec.pattern);
        let nMention = 0, nPresent = 0;
        normed.forEach((t, i) => {
          if (!pat.test(t)) return;
          nMention++;
          const ns = sentences(t), os = sentences(String(texts[i]));
          const idx = ns.map((s, k) => pat.test(s) ? k : -1).filter(k => k >= 0);
          // Report the persona's own wording when the split lines up.
          let hs = idx.map(k => os.length === ns.length ? os[k] : ns[k]);
          if (!hs.length) hs = [String(texts[i])];
          const hn = idx.length ? idx.map(k => ns[k]) : [t];
          const background = hn.every(s => RX.background.test(s));
          if (!background) nPresent++;
          matches.push({ community: name, persona_index: i, background_only: background, sentences: hs, text: texts[i] });
        });
        const status = nMention === 0 ? "absent" : nPresent === 0 ? "background only" : "present";
        summary.push({
          community: name, status, personas_mentioning: nMention, mentioning_in_present: nPresent,
          share_mentioning_pct: texts.length ? Math.round(10000 * nMention / texts.length) / 100 : 0,
          note: typeof spec === "object" ? (spec.note || "") : "",
        });
      }
      const order = { "absent": 0, "background only": 1, "present": 2 };
      summary.sort((a, b) => order[a.status] - order[b.status] || (a.community < b.community ? -1 : a.community > b.community ? 1 : 0));
      return { summary, matches };
    }

    // Small CSV reader (quotes, commas and newlines inside quotes, BOM).
    function parseCSV(text) {
      text = text.replace(/^﻿/, "");
      const rows = []; let row = [], f = "", q = false;
      for (let i = 0; i < text.length; i++) {
        const c = text[i];
        if (q) {
          if (c === '"') { if (text[i + 1] === '"') { f += '"'; i++; } else q = false; }
          else f += c;
        } else if (c === '"') q = true;
        else if (c === ",") { row.push(f); f = ""; }
        else if (c === "\n" || c === "\r") {
          if (c === "\r" && text[i + 1] === "\n") i++;
          row.push(f); f = ""; if (row.some(x => x !== "")) rows.push(row); row = [];
        } else f += c;
      }
      row.push(f); if (row.some(x => x !== "")) rows.push(row);
      const head = rows.shift() || [];
      return rows.map(r => Object.fromEntries(head.map((h, i) => [h, r[i] ?? ""])));
    }

    function parseRecords(text, filename) {
      const name = (filename || "").toLowerCase(), t = text.trim();
      if (name.endsWith(".csv")) return parseCSV(text);
      if (name.endsWith(".jsonl") || (!name.endsWith(".json") && t.startsWith("{") && t.includes("\n{")))
        return t.split(/\r?\n/).filter(l => l.trim()).map(l => JSON.parse(l));
      if (name.endsWith(".json") || t.startsWith("[") || t.startsWith("{")) {
        const d = JSON.parse(t);
        const rows = Array.isArray(d) ? d : (d.personas || d.data);
        if (!Array.isArray(rows)) throw new Error("A .json persona file must be a list of records, or hold one under 'personas' or 'data'");
        return rows;
      }
      return parseCSV(text);
    }

    return { norm, checkFields, fieldsFromSchema, fieldsFromRecords, checkCoverage, parseCSV, parseRecords, profiles: C.profiles };
  }

  root.makeEngine = makeEngine;
  if (typeof module !== "undefined") module.exports = { makeEngine };
})(typeof globalThis !== "undefined" ? globalThis : this);
