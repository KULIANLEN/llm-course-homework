"""Replay the L5 evidence diagnosis with a synthetic, offline corpus."""

import argparse
from collections import Counter
from dataclasses import dataclass
import json
from operator import ge
from pathlib import Path
import platform
import re


ROOT = Path(__file__).resolve().parent
A1 = "C-240-A1"
WORK_ORDER = "S-LW-819"
DEFAULT_EVENT = "2026-08-20"


@dataclass(frozen=True)
class Scenario:
    name: str
    cutoff: str = "2026-08-24"
    role: str = "reviewer"
    exclude_from_search: str | None = None
    drop_from_assembly: str | None = None
    event: str = DEFAULT_EVENT


MAIN_SCENARIOS = (
    Scenario("normal"),
    Scenario("drop_retrieval", exclude_from_search=A1),
    Scenario("drop_assembly", drop_from_assembly=A1),
    Scenario("historical", cutoff="2026-08-21"),
    Scenario("frontline", role="frontline"),
)
BOUNDARY_SCENARIOS = (
    Scenario("event_0814", event="2026-08-14"),
    Scenario("event_0815", event="2026-08-15"),
)


def count_terms(text):
    terms = Counter()
    for token in re.findall(r"[A-Z0-9]+(?:-[A-Z0-9]+)*|[\u4e00-\u9fff]+", text.upper()):
        if token.isascii():
            terms[token] += 1
        else:
            terms.update(token[i:i + 2] for i in range(len(token) - 1))
    return terms


def read_documents(event):
    fixture = json.loads((ROOT / "case.json").read_text(encoding="utf-8"))
    docs = fixture["documents"]
    if event != DEFAULT_EVENT:
        order = next(doc for doc in docs if doc["id"] == WORK_ORDER)
        order["fields"]["event"] = event
        order["available"] = event
        order["text"] = order["text"].replace("8 月 20 日", f"8 月 {int(event[-2:])} 日")
    for doc in docs:
        doc["terms"] = dict(sorted(count_terms(doc["text"]).items()))
    return fixture["query"], docs


def retrieve(query, docs, request):
    terms = count_terms(query)
    ranked = []
    for doc in docs:
        if (
            doc["region"] != request["region"]
            or request["role"] not in doc["roles"]
            or doc["available"] > request["cutoff"]
            or doc["kind"] not in ("formal", "reference")
            or doc["id"] == request["exclude_from_search"]
        ):
            continue
        score = sum(weight * doc["terms"].get(term, 0) for term, weight in terms.items())
        ranked.append((score, doc))
    ranked.sort(key=lambda entry: (-entry[0], entry[1]["point"]))
    return [
        {"rank": rank, "score": score, "id": doc["id"], "point": doc["point"]}
        for rank, (score, doc) in enumerate(ranked[:request["limit"]], start=1)
    ]


def assemble(candidates, by_id, injected_drop):
    evidence = {}
    dropped = {}
    for candidate in candidates:
        doc_id = candidate["id"]
        doc = by_id[doc_id]
        if doc["kind"] == "reference":
            dropped[doc_id] = "reference_only"
        elif doc_id == injected_drop:
            dropped[doc_id] = "injected_assembly_drop"
        else:
            evidence[doc_id] = {key: doc[key] for key in ("anchors", "text", "fields")}
    return evidence, dropped


def evaluate(request, evidence, *, event_date_matches=ge):
    if request["role"] == "frontline":
        return {"status": "refer_to_reviewer", "action": "转集团合同核验员"}

    contract_id = request["contract"]
    baseline_docs = (contract_id, "W-LW-v2", WORK_ORDER, "P-MX72-r3")
    missing = [doc_id for doc_id in baseline_docs if doc_id not in evidence]
    if missing:
        return {"status": "missing_required_evidence", "missing": missing}

    fields = {doc_id: doc["fields"] for doc_id, doc in evidence.items()}
    contract, transition = fields[contract_id], fields["W-LW-v2"]
    baseline_id = "W-LW-v2"
    if contract["signed"] < transition["signed_before"] and contract["effective"] <= transition["effective_through"]:
        baseline_id = transition["baseline"]

    registry = fields.get("REG-C240", {})
    if not registry.get("confirmed"):
        return {"status": "registry_unconfirmed", "baseline": baseline_id, "action": "费用待核验"}
    supplement_id = registry["required_supplement"]
    if supplement_id not in evidence:
        return {"status": "missing_required_evidence", "missing": [supplement_id], "action": "费用待核验"}
    baseline = fields.get(baseline_id, {})
    if not {"executor", "parts", "labor"}.issubset(baseline):
        return {"status": "missing_baseline_terms", "baseline": baseline_id}

    order, supplement = fields[WORK_ORDER], fields[supplement_id]
    if any(order[key] != request[key] for key in ("contract", "model", "fault", "event")):
        return {"status": "event_mismatch", "action": "核查请求与工单"}
    fault_class = fields["P-MX72-r3"]["fault_classes"][order["fault"]]
    applies = (
        order["contract"] == supplement["contract"]
        and order["model"] == supplement["model"]
        and fault_class == supplement["class"]
        and order["out_of_warranty"] == supplement["out_of_warranty"]
        and event_date_matches(order["event"], supplement["starts"])
    )

    baseline_refs = evidence[contract_id]["anchors"] + evidence["W-LW-v2"]["anchors"] + evidence[baseline_id]["anchors"]
    order_amount = evidence[WORK_ORDER]["anchors"][1]
    parts_refs = [
        evidence[WORK_ORDER]["anchors"][0],
        *evidence["P-MX72-r3"]["anchors"],
        *evidence[supplement_id]["anchors"],
        order_amount,
    ]
    if not applies:
        parts_refs += baseline_refs
    return {
        "status": "answered",
        "baseline": baseline_id,
        "fault_class": fault_class,
        "a1_applies": applies,
        "executor": {"party": baseline["executor"], "sources": baseline_refs},
        "parts": {
            "party": supplement["parts"] if applies else baseline["parts"],
            "amount_cny": order["charges"]["parts"],
            "sources": parts_refs,
        },
        "labor": {
            "party": baseline["labor"],
            "amount_cny": order["charges"]["labor"],
            "sources": [*baseline_refs, *evidence[supplement_id]["anchors"], order_amount],
        },
    }


def write_json(path, content):
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_request(scenario, query):
    return {
        "query": query,
        "contract": "C-240",
        "model": "MX-72",
        "fault": "F17",
        "region": "LW",
        "role": scenario.role,
        "event": scenario.event,
        "cutoff": scenario.cutoff,
        "limit": 8,
        "exclude_from_search": scenario.exclude_from_search,
    }


def run_one(scenario, out):
    query, docs = read_documents(scenario.event)
    request = make_request(scenario, query)
    candidates = retrieve(query, docs, request)
    evidence, dropped = assemble(
        candidates, {doc["id"]: doc for doc in docs}, scenario.drop_from_assembly
    )
    answer = evaluate(request, evidence)

    folder = out / scenario.name
    folder.mkdir(parents=True, exist_ok=True)
    write_json(folder / "02_index.json", {"points": docs})
    write_json(folder / "03_request.json", request)
    write_json(folder / "04_retrieval.json", {
        "filters": {key: request[key] for key in ("region", "role", "cutoff", "exclude_from_search")},
        "allowed_kinds": ["formal", "reference"],
        "query_terms": dict(sorted(count_terms(query).items())),
        "candidates": candidates,
    })
    write_json(folder / "05_assembly.json", {"evidence": evidence, "dropped": dropped})
    write_json(folder / "06_answer.json", answer)

    ids = [candidate["id"] for candidate in candidates]
    return {
        "name": scenario.name,
        "counts": [len(docs), len(candidates), len(evidence)],
        "a1_at_each_stage": [any(doc["id"] == A1 for doc in docs), A1 in ids, A1 in evidence],
        "candidate_ids": ids,
        "answer": answer,
    }


def verify(results):
    expected = {
        "normal": ([10, 8, 7], [True, True, True], "answered"),
        "drop_retrieval": ([10, 7, 6], [True, False, False], "missing_required_evidence"),
        "drop_assembly": ([10, 8, 6], [True, True, False], "missing_required_evidence"),
        "historical": ([10, 6, 5], [True, False, False], "registry_unconfirmed"),
        "frontline": ([10, 5, 4], [True, False, False], "refer_to_reviewer"),
    }
    for row in results:
        name, answer = row["name"], row["answer"]
        if name in expected:
            actual = (row["counts"], row["a1_at_each_stage"], answer["status"])
            if actual != expected[name]:
                raise RuntimeError(f"{name}: expected {expected[name]}, got {actual}")
            if name.startswith("drop_") and answer["missing"] != [A1]:
                raise RuntimeError(f"{name}: the missing evidence should be A1")
        if name in ("normal", "event_0814", "event_0815"):
            expected_parts = "客户" if name == "event_0814" else "集团"
            if (
                answer["status"] != "answered"
                or answer["executor"]["party"] != "集团授权维修点"
                or (answer["parts"]["party"], answer["parts"]["amount_cny"]) != (expected_parts, 4800)
                or (answer["labor"]["party"], answer["labor"]["amount_cny"]) != ("客户", 1200)
            ):
                raise RuntimeError(f"{name}: unexpected liability allocations")

    by_name = {row["name"]: row for row in results}
    if {"normal", "drop_assembly"}.issubset(by_name):
        if by_name["normal"]["candidate_ids"] != by_name["drop_assembly"]["candidate_ids"]:
            raise RuntimeError("Assembly interference changed the retrieval stage")
    if {"normal", "drop_retrieval"}.issubset(by_name):
        normal_without_a1 = [doc_id for doc_id in by_name["normal"]["candidate_ids"] if doc_id != A1]
        if normal_without_a1 != by_name["drop_retrieval"]["candidate_ids"]:
            raise RuntimeError("Retrieval interference altered other candidates")


def main():
    scenarios = MAIN_SCENARIOS + BOUNDARY_SCENARIOS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "runs" / "replay")
    parser.add_argument("--scenario", choices=[row.name for row in scenarios])
    parser.add_argument("--suite", choices=("replay", "boundary", "all"), default="replay")
    args = parser.parse_args()
    if args.scenario:
        selected = [row for row in scenarios if row.name == args.scenario]
    else:
        selected = {"replay": MAIN_SCENARIOS, "boundary": BOUNDARY_SCENARIOS, "all": scenarios}[args.suite]
    results = [run_one(row, args.out) for row in selected]
    verify(results)
    write_json(args.out / "summary.json", {
        "engine": "Python standard-library sparse-count replay with synthetic inputs",
        "python": platform.python_version(),
        "count_order": ["index", "retrieval", "evidence"],
        "check_status": "passed",
        "scenarios": results,
    })
    print(f"已通过 {len(results)} 组检查，摘要位于 {args.out / 'summary.json'}")


if __name__ == "__main__":
    main()
