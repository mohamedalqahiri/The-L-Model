#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Mohamed Al-Qahiri and contributors
# SPDX-License-Identifier: Apache-2.0
"""PQ-Bits Label 0.1: an offline, evidence-aware record demonstrator.

Python standard library only. No chemical prediction, automatic attribution,
financial allocation, identity authentication, or regulatory certification.
"""
import argparse
import copy
import hashlib
import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path

VERSION = "0.1"
KINDS = {"synthetic_training", "literature_extraction", "experimental_record"}
STATES = {"unknown", "declared", "reported", "computed", "measured"}
REVIEW_STATES = {"unreviewed", "reviewed", "disputed", "corrected"}
UNITS = {"g": 1.0, "kg": 1000.0}


def reject_constant(value):
    raise ValueError("Non-finite JSON number: " + value)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key: " + key)
        result[key] = value
    return result


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=unique_object, parse_constant=reject_constant)


def digest(record):
    payload = {k: v for k, v in record.items() if k != "integrity"}
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def seal(record):
    result = copy.deepcopy(record)
    result["integrity"] = {"algorithm": "sha256", "canonicalization": "pqlabel-json-v1",
                           "digest": digest(result)}
    return result


def write(record, path):
    path = Path(path)
    if path.exists():
        raise ValueError("Refusing to overwrite an existing record: " + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def balance(accounting):
    """For conserved, NONREACTING components only; unknown is never zero."""
    if accounting is None:
        return None
    components = sorted({c for side in ("inputs", "outputs")
                         for stream in accounting[side] for c in stream["components"]})
    rows = []
    tolerance = accounting["tolerance"]
    for component in components:
        sums = defaultdict(float)
        incomplete = False
        for side in ("inputs", "outputs"):
            for stream in accounting[side]:
                if component not in stream["components"]:
                    continue  # Explicit scope: absent component means declared absent.
                value = stream["components"][component]
                if value is None:
                    incomplete = True
                else:
                    category = "input" if side == "inputs" else stream["disposition"]
                    sums[category] += value
        residual = None if incomplete else sums["input"] - sums["usable_product"] - sums["accounted_unrecovered"]
        rows.append({"component": component, "unit": accounting["unit"],
                     "input": None if incomplete else sums["input"],
                     "usable_product": None if incomplete else sums["usable_product"],
                     "accounted_unrecovered": None if incomplete else sums["accounted_unrecovered"],
                     "unexplained_residual": residual,
                     "status": "unknown" if incomplete else
                         ("balanced" if abs(residual) <= tolerance else "unexplained_residual")})
    return rows


def check(record):
    """Validate this version's bounded format and semantics, not scientific truth."""
    need(isinstance(record, dict), "Record must be an object")
    required = {"schema_version", "identity", "provenance", "processing", "evidence", "review", "integrity"}
    need(set(record) == required, "Unexpected or missing top-level fields")
    need(record["schema_version"] == VERSION, "Unsupported schema version")
    identity = record["identity"]
    for key in ("record_id", "subject_id", "title", "issued_on"):
        need(isinstance(identity.get(key), str) and bool(identity[key].strip()), "Missing identity." + key)
    date.fromisoformat(identity["issued_on"])
    revision = identity.get("revision")
    need(type(revision) is int and revision >= 1, "Revision must be a positive integer")
    need(identity.get("record_kind") in KINDS, "Invalid record_kind")
    need((identity.get("supersedes") is None) == (revision == 1), "Revision needs a predecessor")
    if revision > 1:
        need(isinstance(identity["supersedes"], str) and identity["supersedes"] != identity["record_id"], "Invalid predecessor")
        need(isinstance(identity.get("predecessor_digest"), str) and len(identity["predecessor_digest"]) == 64,
             "Revision needs its predecessor's digest")
    evidence = record["evidence"]
    need(isinstance(evidence, list), "evidence must be a list")
    ids = [e.get("id") for e in evidence]
    need(all(isinstance(i, str) and i for i in ids) and len(set(ids)) == len(ids), "Evidence IDs must be unique")
    evidence_ids = set(ids)
    for evidence_item in evidence:
        need(all(isinstance(evidence_item.get(k), str) and evidence_item[k].strip()
                 for k in ("kind", "title", "locator")), "Evidence needs kind, title, locator")
    def refs(items):
        need(isinstance(items, list) and all(i in evidence_ids for i in items), "Unresolved evidence reference")
    processing = record["processing"]
    provenance = record["provenance"]
    claims = processing["conditions"] + processing["metrics"]
    claim_ids = [c.get("id") for c in claims]
    need(len(set(claim_ids)) == len(claim_ids), "Claim IDs must be unique")
    for claim in claims:
        need(isinstance(claim.get("id"), str) and claim["id"], "Claim needs id")
        need(claim.get("status") in STATES, "Invalid claim status")
        refs(claim.get("evidence_refs"))
        value = claim.get("value")
        if claim["status"] == "unknown":
            need(value is None and bool(claim.get("unknown_reason")), "Unknown needs null and an explanation")
        else:
            need(value is not None and bool(claim["evidence_refs"]), "Known claim needs a value and evidence")
            need(isinstance(claim.get("unit"), str) and claim["unit"], "Known claim needs explicit units")
        if isinstance(value, (int, float)):
            need(number(value), "Claim number must be finite, not boolean")
        if identity["record_kind"] == "synthetic_training":
            need(claim["status"] in {"unknown", "computed", "declared"}, "Synthetic data cannot claim physical measurement")
        if claim["status"] == "measured":
            need(identity["record_kind"] == "experimental_record", "Measured claim needs an experimental record")
    for relation in provenance["design_sources"]:
        need(relation.get("relation") in {"derivesFrom", "incorporates", "implements", "inspiredBy", "coDesignedBy"}, "Invalid design relation")
        need(bool(relation.get("source_id")), "Design relation needs a source")
        need(relation.get("status") in {"declared", "supported", "disputed", "unknown"}, "Invalid relation status")
        refs(relation.get("evidence_refs"))
        if relation["status"] == "supported":
            need(bool(relation["evidence_refs"]), "Supported design relation needs evidence")
    for estimate in provenance["attribution_estimates"]:
        need(estimate.get("dimension") in {"design_inheritance", "design_addition", "effort", "automated_role"}, "Separate the attribution dimensions")
        need(bool(estimate.get("denominator")) and bool(estimate.get("method")), "Estimate needs a denominator and method")
        need(type(estimate.get("overlap_possible")) is bool, "Declare whether sources may overlap")
        refs(estimate.get("evidence_refs"))
        value = estimate.get("fraction")
        need(value is None or (number(value) and 0 <= value <= 1), "Attribution fraction outside [0,1]")
        if value is None:
            need(bool(estimate.get("unknown_reason")), "Unknown estimate needs a reason")
        else:
            need(bool(estimate["evidence_refs"]) and bool(estimate.get("uncertainty")), "Estimate needs evidence and uncertainty")
    ac = processing["accounting"]
    if ac is not None:
        need(identity["record_kind"] == "synthetic_training" or bool(ac.get("scope_justification")), "Real bookkeeping needs a scope justification")
        need(ac.get("basis") == "nonreacting_component_mass", "This MVP cannot balance reacting components")
        need(ac.get("unit") in UNITS, "Supported accounting units are g and kg")
        need(number(ac.get("tolerance")) and ac["tolerance"] >= 0, "Invalid balance tolerance")
        need(bool(ac.get("component_scope")), "Define the component scope")
        stream_ids = []
        for side in ("inputs", "outputs"):
            need(isinstance(ac.get(side), list) and len(ac[side]) > 0, "Accounting needs input and output streams")
            for stream in ac[side]:
                need(isinstance(stream.get("stream_id"), str) and stream["stream_id"], "Missing stream_id")
                stream_ids.append(stream["stream_id"])
                need(isinstance(stream.get("components"), dict) and stream["components"], "Stream needs components")
                for value in stream["components"].values():
                    need(value is None or (number(value) and value >= 0), "Invalid component mass")
                if side == "outputs":
                    need(stream.get("disposition") in {"usable_product", "accounted_unrecovered"}, "Separate useful and unrecovered streams")
                need((stream.get("source_record") is None) == (stream.get("source_stream") is None), "Source record and stream go together")
        need(len(stream_ids) == len(set(stream_ids)), "Stream IDs must be unique within one record")
    review = record["review"]
    need(review.get("status") in REVIEW_STATES, "Invalid review status")
    need(isinstance(review.get("limitations"), list) and bool(review["limitations"]), "Record limitations explicitly")
    for entry in review["entries"]:
        need(entry.get("status") in REVIEW_STATES and bool(entry.get("reviewer")) and bool(entry.get("comment")), "Incomplete review entry")
        refs(entry.get("evidence_refs"))
    if review["status"] != "unreviewed":
        need(bool(review["entries"]) and review["entries"][-1]["status"] == review["status"],
             "Review status needs a matching recorded review entry")
    integrity = record["integrity"]
    need(integrity.get("algorithm") == "sha256" and integrity.get("canonicalization") == "pqlabel-json-v1", "Unsupported digest format")
    need(integrity.get("digest") == digest(record), "Content digest mismatch")
    return balance(ac)


def check_collection(records):
    """Check predecessor links and whole-stream transfers within supplied files."""
    summaries = [check(r) for r in records]
    registry = {r["identity"]["record_id"]: r for r in records}
    need(len(registry) == len(records), "Duplicate record IDs")
    version_keys = [(r["identity"]["subject_id"], r["identity"]["revision"]) for r in records]
    need(len(set(version_keys)) == len(version_keys), "Conflicting records for one subject and revision")
    edges = defaultdict(list)
    warnings = []
    for r in records:
        ident = r["identity"]
        rid = ident["record_id"]
        prev_id = ident["supersedes"]
        if prev_id:
            if prev_id not in registry:
                warnings.append(rid + ": predecessor not supplied; history not verified")
            else:
                prev = registry[prev_id]
                need(prev["identity"]["subject_id"] == ident["subject_id"] and prev["identity"]["revision"] + 1 == ident["revision"], "Invalid revision chain")
                need(digest(prev) == ident["predecessor_digest"], "Predecessor digest mismatch")
                edges[rid].append(prev_id)
        ac = r["processing"]["accounting"]
        for stream in ac["inputs"] if ac else []:
            parent_id = stream.get("source_record")
            if parent_id is None:
                continue
            need(parent_id != rid, "A batch cannot be its own material source")
            if parent_id not in registry:
                warnings.append(rid + ": source record not supplied; material link not verified")
                continue
            parent_ac = registry[parent_id]["processing"]["accounting"]
            need(parent_ac is not None, "Parent has no component accounting")
            candidates = [s for s in parent_ac["outputs"] if s["stream_id"] == stream["source_stream"]]
            need(len(candidates) == 1, "Referenced parent stream missing")
            parent = candidates[0]
            need(parent["disposition"] == "usable_product", "Transfer requires a usable parent stream in this MVP")
            need(set(parent["components"]) == set(stream["components"]), "Changed component scope in full-stream transfer")
            for c, value in stream["components"].items():
                other = parent["components"][c]
                if value is None or other is None:
                    warnings.append(rid + ": unknown mass; transfer quantity not verified")
                else:
                    need(abs(value * UNITS[ac["unit"]] - other * UNITS[parent_ac["unit"]]) <=
                         max(ac["tolerance"] * UNITS[ac["unit"]], parent_ac["tolerance"] * UNITS[parent_ac["unit"]]),
                         "Full-stream transfer mass mismatch")
            edges[rid].append(parent_id)
    active, done = set(), set()
    def visit(node):
        need(node not in active, "Cycle in supplied record history")
        if node in done:
            return
        active.add(node)
        for source in edges[node]:
            visit(source)
        active.remove(node)
        done.add(node)
    for node in registry:
        visit(node)
    return {"format_and_consistency": "passed", "physical_validation": "not_performed",
            "authorship_authentication": "not_performed", "warnings": sorted(set(warnings)),
            "balances": summaries}


def revise(record, note, reviewer, issued_on):
    check(record)
    need(bool(note.strip()) and bool(reviewer.strip()), "A revision needs a note and named reviewer")
    result = copy.deepcopy(record)
    ident = result["identity"]
    ident["supersedes"] = ident["record_id"]
    ident["predecessor_digest"] = digest(record)
    ident["revision"] += 1
    ident["record_id"] = ident["subject_id"] + ":record-v" + str(ident["revision"])
    ident["issued_on"] = issued_on
    result["review"]["status"] = "corrected"
    result["review"]["entries"].append({"reviewer": reviewer, "status": "corrected",
                                        "recorded_on": issued_on, "comment": note, "evidence_refs": []})
    return seal(result)


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def render(record):
    rows = check(record)
    i, p, v = record["identity"], record["processing"], record["provenance"]
    result = ["# " + i["title"], "", "**نموذج توثيق أولي — لا يمثل اعتمادًا علميًا أو صناعيًا.**", "",
              "- نوع السجل: `" + i["record_kind"] + "`", "- معرّف السجل: `" + i["record_id"] + "`",
              "- معرّف الموضوع/الدفعة: `" + i["subject_id"] + "`", "- نسخة السجل: " + str(i["revision"]),
              "- حالة المراجعة: `" + record["review"]["status"] + "`", "",
              "## أصل التصميم والمساهمة", ""]
    for relation in v["design_sources"]:
        result.append("- " + cell(relation["relation"]) + ": " + cell(relation["source_id"]) + " — " + cell(relation["status"]))
    for contributor in v["contributors"]:
        result.append("- " + cell(contributor["agent"]) + ": " + cell(contributor["role"]))
    result += ["", "حصص النَّسَب والجهد وأدوار الأدوات حقول مستقلة؛ لا يحولها البرنامج إلى عرفان أو استحقاق مالي.", "",
               "## معلومات المادة والمعالجة", "", "البروتوكول: " + cell(p["protocol_id"] or "غير محدد") + "", "",
               "| البيان | القيمة | الوحدة | صفة الدليل |", "|---|---|---|---|"]
    for c in p["conditions"] + p["metrics"]:
        value = "غير معلوم: " + c["unknown_reason"] if c["value"] is None else c["value"]
        result.append("| " + " | ".join(cell(x) for x in (c["name"], value, c["unit"] or "—", c["status"])) + " |")
    if rows is not None:
        result += ["", "## ميزان المكونات الحسابي", "", "القيم لكل مكون بالوحدة المعلنة؛ غير المسترد المعلوم منفصل عن فرق الميزان غير المفسر.", "",
                   "| المكون | الداخل | المنتج القابل للاستخدام | غير المسترد المعلوم | فرق غير مفسر | الحالة |", "|---|---|---|---|---|---|"]
        for row in rows:
            values = [row[k] for k in ("component", "input", "usable_product", "accounted_unrecovered", "unexplained_residual", "status")]
            result.append("| " + " | ".join("غير معلوم" if x is None else cell(round(x, 8) if isinstance(x, float) else x) for x in values) + " |")
        result.append("\nالوحدة: `" + p["accounting"]["unit"] + "`. جميع أرقام أمثلة التدريب افتراضية غير معايرة.")
    result += ["", "## الدورة التالية", "", p["next_cycle"]["notes"], "", "## المراجعات والقيود", ""]
    for e in record["review"]["entries"]:
        result.append("- " + cell(e["reviewer"]) + " — " + cell(e["status"]) + ": " + cell(e["comment"]))
    result += ["- " + x for x in record["review"]["limitations"]]
    result += ["", "## مصادر الأدلة", ""]
    result += ["- [" + e["title"] + "](" + e["locator"] + ") — `" + e["id"] + "`" for e in record["evidence"]]
    result += ["", "## بصمة المحتوى", "", "`" + record["integrity"]["digest"] + "`", "",
               "البصمة تساعد على مقارنة نسخ السجل. لا تثبت هوية الكاتب أو صحة القياسات؛ ويمكن لمن يغير السجل إعادة حسابها.", ""]
    return "\n".join(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    val = sub.add_parser("validate")
    val.add_argument("files", nargs="+")
    out = sub.add_parser("render")
    out.add_argument("file")
    out.add_argument("--out", required=True)
    rev = sub.add_parser("revise")
    rev.add_argument("file")
    rev.add_argument("--out", required=True)
    rev.add_argument("--note", required=True)
    rev.add_argument("--reviewer", required=True)
    rev.add_argument("--date", default=date.today().isoformat())
    args = parser.parse_args()
    try:
        if args.command == "validate":
            print(json.dumps(check_collection([load(p) for p in args.files]), ensure_ascii=False, indent=2, allow_nan=False))
        elif args.command == "render":
            path = Path(args.out)
            need(not path.exists(), "Output exists; choose another path")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(render(load(args.file)), encoding="utf-8")
        else:
            result = revise(load(args.file), args.note, args.reviewer, args.date)
            check(result)
            write(result, args.out)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(2, "Invalid record or operation: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
