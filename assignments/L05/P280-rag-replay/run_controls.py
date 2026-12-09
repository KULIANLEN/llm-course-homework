"""Run candidate-budget and work-order-amount controls on the L5 replay."""

import argparse
from copy import deepcopy
from pathlib import Path

from run_lab import (
    DEFAULT_EVENT,
    MAIN_SCENARIOS,
    WORK_ORDER,
    assemble,
    count_terms,
    evaluate,
    make_request,
    read_documents,
    retrieve,
    write_json,
)


REQUIRED_EVIDENCE = {
    "C-240", "C-240-A1", "P-MX72-r3", "REG-C240", WORK_ORDER, "W-LW-v1", "W-LW-v2",
}
BUDGET_EXPECTATIONS = {
    4: (4, 4, "missing_required_evidence"),
    6: (6, 5, "missing_required_evidence"),
    7: (7, 6, "registry_unconfirmed"),
    8: (8, 7, "answered"),
    10: (8, 7, "answered"),
}


def trace(query, docs, request):
    candidates = retrieve(query, docs, request)
    evidence, dropped = assemble(candidates, {doc["id"]: doc for doc in docs}, None)
    return {
        "candidates": candidates,
        "evidence_ids": list(evidence),
        "dropped": dropped,
        "answer": evaluate(request, evidence),
    }


def run_budget_sweep(query, docs, request):
    rows = []
    for limit, expected in BUDGET_EXPECTATIONS.items():
        row = trace(query, docs, {**request, "limit": limit})
        evidence_ids = set(row["evidence_ids"])
        counts = len(row["candidates"]), len(evidence_ids)
        if (*counts, row["answer"]["status"]) != expected:
            raise RuntimeError(f"Unexpected candidate-budget result for k={limit}")
        row["limit"] = limit
        row["missing_required"] = sorted(REQUIRED_EVIDENCE - evidence_ids)
        rows.append(row)
    return rows


def run_amount_controls(query, docs, request):
    baseline = trace(query, docs, request)
    rows = [{"scenario": "baseline", "changed_field": None, **baseline}]
    for field, value in (("parts", 6500), ("labor", 1800)):
        changed_docs = deepcopy(docs)
        order = next(doc for doc in changed_docs if doc["id"] == WORK_ORDER)
        charges = order["fields"]["charges"]
        original_amount = charges[field]
        charges[field] = value
        original_text = f"{original_amount} 元"
        if order["text"].count(original_text) != 1:
            raise RuntimeError(f"Expected one occurrence of the original {field} amount")
        order["text"] = order["text"].replace(original_text, f"{value} 元")
        order["terms"] = dict(sorted(count_terms(order["text"]).items()))

        result = trace(query, changed_docs, request)
        expected_answer = deepcopy(baseline["answer"])
        expected_answer[field]["amount_cny"] = value
        if result["answer"] != expected_answer:
            raise RuntimeError(f"Changing {field} amount affected another answer field")
        if result["candidates"] != baseline["candidates"] or result["evidence_ids"] != baseline["evidence_ids"]:
            raise RuntimeError(f"Changing {field} amount affected retrieval or evidence")
        rows.append({
            "scenario": f"{field}_amount_only",
            "changed_field": field,
            "original_amount_cny": original_amount,
            "new_amount_cny": value,
            **result,
        })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/local_controls"))
    args = parser.parse_args()
    query, docs = read_documents(DEFAULT_EVENT)
    request = make_request(MAIN_SCENARIOS[0], query)
    budget = run_budget_sweep(query, docs, request)
    amounts = run_amount_controls(query, docs, request)
    args.out.mkdir(parents=True, exist_ok=True)
    write_json(args.out / "summary.json", {
        "input": "L5 synthetic C-240 replay",
        "check_status": "passed",
        "fixed_request": request,
        "required_evidence_ids": sorted(REQUIRED_EVIDENCE),
        "budget_sweep": budget,
        "amount_controls": amounts,
    })
    print(f"已验证 {len(budget)} 档候选上限与 {len(amounts)} 组金额对照。")


if __name__ == "__main__":
    main()
