"""Compare two date predicates on identical, complete A1 evidence packages."""

import argparse
from hashlib import sha256
import json
from operator import ge, gt
from pathlib import Path
import sys


sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "P280-rag-replay"))
from run_lab import (  # noqa: E402
    A1,
    BOUNDARY_SCENARIOS,
    Scenario,
    assemble,
    evaluate,
    make_request,
    read_documents,
    retrieve,
    write_json,
)


def fingerprint(evidence):
    encoded = json.dumps(evidence, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return sha256(encoded).hexdigest()


def compare_predicates(scenario):
    query, docs = read_documents(scenario.event)
    request = make_request(scenario, query)
    by_id = {doc["id"]: doc for doc in docs}
    candidates = retrieve(query, docs, request)
    evidence, _ = assemble(candidates, by_id, None)
    if A1 not in evidence or len(evidence) != 7:
        raise RuntimeError(f"Incomplete evidence in {scenario.name}")
    checksum = fingerprint(evidence)
    begins = evidence[A1]["fields"]["starts"]
    expected = {"inclusive": scenario.event >= begins, "strict": scenario.event > begins}

    rows = []
    for name, comparator in (("inclusive", ge), ("strict", gt)):
        answer = evaluate(request, evidence, event_date_matches=comparator)
        if fingerprint(evidence) != checksum:
            raise RuntimeError("Rule comparison mutated its input evidence")
        if (
            answer["status"] != "answered"
            or answer["a1_applies"] != expected[name]
            or answer["parts"]["party"] != ("集团" if expected[name] else "客户")
            or answer["parts"]["amount_cny"] != 4800
            or answer["labor"]["party"] != "客户"
            or answer["labor"]["amount_cny"] != 1200
            or answer["executor"]["party"] != "集团授权维修点"
        ):
            raise RuntimeError(f"Unexpected output for {scenario.name}, {name}")
        rows.append({"predicate": name, "evidence_sha256": checksum, "answer": answer})

    return {
        "incident_date": scenario.event,
        "snapshot": request["cutoff"],
        "role": request["role"],
        "a1_effective_date": begins,
        "a1_available_date": by_id[A1]["available"],
        "candidate_ids": [doc["id"] for doc in candidates],
        "evidence_ids": list(evidence),
        "results": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/local_diagnostics"))
    args = parser.parse_args()
    dates = (*BOUNDARY_SCENARIOS, Scenario("event_0816", event="2026-08-16"))
    rows = [compare_predicates(scenario) for scenario in dates]
    diverging_dates = [
        row["incident_date"]
        for row in rows
        if row["results"][0]["answer"]["parts"]["party"]
        != row["results"][1]["answer"]["parts"]["party"]
    ]
    if diverging_dates != ["2026-08-15"]:
        raise RuntimeError(f"Unexpected date-only differences: {diverging_dates}")
    args.out.mkdir(parents=True, exist_ok=True)
    write_json(args.out / "summary.json", {
        "input": "L5 synthetic C-240 replay",
        "check_status": "passed",
        "predicates": {"inclusive": "event >= starts", "strict": "event > starts"},
        "diverging_dates": diverging_dates,
        "comparisons": rows,
    })
    print(f"已核对 {len(rows)} 个日期的成对比较，唯一分歧日为 {diverging_dates[0]}。")


if __name__ == "__main__":
    main()
