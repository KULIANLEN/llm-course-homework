"""Compare four translation protocols, then hold evidence fixed against a lookup."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
from time import perf_counter
from unicodedata import normalize

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lab_model import TextEngine, add_model_arguments, call_cost, save_json  # noqa: E402


def canonical(text):
    return normalize("NFKC", text).replace("−", "-").replace("–", "-").lower().strip()


def load_cases(path):
    fixtures = json.loads(path.read_text(encoding="utf-8"))
    for case in fixtures["cases"]:
        missing = failed_checks(case, case["reference"])
        if missing:
            raise ValueError(f"Reference for {case['id']} fails declared checks: {missing}")
    return fixtures


def failed_checks(case, text):
    return [name for name, pattern in case["checks"].items() if not re.search(pattern, canonical(text), re.I)]


def extract(output):
    pieces = re.split(r"译文\s*[：:]\s*", output.strip(), maxsplit=1)
    return pieces[-1].strip()


def glossary(case):
    return "，".join(f"{english}={chinese}" for english, chinese in case["terms"].items())


def base_prompt(case):
    return (
        "把下面的标准式英文条款翻译成简体中文。准确保留义务强度、否定、"
        "条件、数字、单位和界限。使用指定术语。\n"
        f"术语：{glossary(case)}\n原文：{case['source']}"
    )


def observe(case, text):
    failures = failed_checks(case, text)
    return {"translation": text, "passed": bool(text) and not failures, "failed_checks": failures}


def compare_protocols(engine, case, index):
    anchor = base_prompt(case)
    simple = anchor + "\n只输出译文。"
    direct = engine.call(simple, cap=62)
    split = engine.call(
        anchor + "\n先用一行简短分析列出关键约束，再另起一行以“译文：”开头给出完整译文。", cap=95
    )
    pool = [engine.call(simple, cap=62, seed=4100 + index * 3 + offset) for offset in range(3)]
    pool_records = [observe(case, extract(x["output"])) for x in pool]

    start = perf_counter()
    normalized = [re.sub(r"\s+", "", canonical(row["translation"])).strip("。.!！") for row in pool_records]
    sizes = Counter(normalized)
    votes = [sizes[key] for key in normalized]
    voted = max(range(len(votes)), key=votes.__getitem__)
    voting_s = round(perf_counter() - start, 6)
    options = "\n".join(f"{i}) {row['translation']}" for i, row in enumerate(pool_records, 1))
    verifier = engine.call(
        anchor + "\n下列是同一段原文的三份候选。优先保留术语、义务、否定、数值和条件。"
        "选最忠实的一份，只输出数字1、2或3。\n" + options,
        cap=10,
    )
    parsed = re.fullmatch(r"(?:候选\s*)?([123])[。.]?", verifier["output"].strip())
    chosen = int(parsed.group(1)) - 1 if parsed else voted

    covered = any(row["passed"] for row in pool_records)
    one_direct = observe(case, extract(direct["output"]))
    one_split = observe(case, extract(split["output"]))
    return {
        "case_id": case["id"],
        "split": case["split"],
        "source": case["source"],
        "reference": case["reference"],
        "raw_calls": {"direct": direct, "decompose": split, "candidate_pool": pool, "verifier": verifier},
        "pool": [{"id": i, **row} for i, row in enumerate(pool_records, 1)],
        "aggregation": {"group_votes": votes, "group_count": len(sizes), "latency_s": voting_s,
                        "tied_at_maximum": votes.count(max(votes)) > max(votes)},
        "outputs": {
            "direct": {"covered": one_direct["passed"], "result": one_direct, "cost": call_cost([direct])},
            "decompose": {"covered": one_split["passed"], "result": one_split, "cost": call_cost([split])},
            "vote": {"covered": covered, "selected_id": voted + 1, "result": pool_records[voted],
                     "cost": call_cost(pool), "aggregation_s": voting_s},
            "verify": {"covered": covered, "selected_id": chosen + 1, "fallback": not bool(parsed),
                       "result": pool_records[chosen], "cost": call_cost([*pool, verifier])},
        },
    }


def compare_information(engine, case):
    lookup = {case["annex"]: case["material"]}
    start = perf_counter()
    key = re.search(r"Annex\s+([A-Z])", case["source"])
    observed = lookup.get(key.group(1)) if key else None
    lookup_s = round(perf_counter() - start, 6)
    if observed != case["material"]:
        raise RuntimeError(f"Lookup did not reconstruct the allowed material for {case['id']}")

    rows = []
    for name, material in (("no_annex", "没有附件条款"), ("fixed_oracle", case["material"]), ("exact_lookup", observed)):
        call = engine.call(
            base_prompt(case) + "\n将附件中决定的数值展开到中文译文里。"
            "若没有附件，不要推测数值，保留附件引用并标记[缺附件]。\n"
            f"可用附件：{material}",
            cap=78,
        )
        judged = canonical(call["output"])
        rows.append({
            "condition": name,
            "material": material,
            "lookup_key": key.group(1) if name == "exact_lookup" else None,
            "lookup_s": lookup_s if name == "exact_lookup" else 0,
            "call": call,
            "supported_value": bool(re.search(case["value_pattern"], judged, re.I)) and bool(
                re.search(case["limit_pattern"], judged, re.I)
            ),
            "marked_missing": "缺附件" in judged or "缺少附件" in judged,
        })
    if rows[1]["call"]["prompt"] != rows[2]["call"]["prompt"]:
        raise RuntimeError("The fixed evidence and lookup conditions did not use identical prompts")
    return {"case_id": case["id"], "source": case["source"], "rows": rows}


def summarize(items):
    totals = {}
    for mode in ("direct", "decompose", "vote", "verify"):
        rows = [item["outputs"][mode] for item in items]
        totals[mode] = {
            "samples": len(rows),
            "covered": sum(row["covered"] for row in rows),
            "selected_correct": sum(row["result"]["passed"] for row in rows),
            "covered_but_rejected": sum(row["covered"] and not row["result"]["passed"] for row in rows),
            **{
                key: round(sum(row["cost"][key] for row in rows), 4)
                for key in ("calls", "input_tokens", "output_tokens", "latency_s")
            },
        }
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_model_arguments(parser)
    args = parser.parse_args()
    fixtures = load_cases(Path(__file__).with_name("fixtures.json"))
    engine = TextEngine(args)
    print("模型就绪", engine.metadata["startup_s"], flush=True)
    results = []
    for index, case in enumerate(fixtures["cases"]):
        record = compare_protocols(engine, case, index)
        save_json(args.out / "traces" / f"{case['id']}.json", record)
        results.append(record)
        print("已运行", case["id"], flush=True)
    information = []
    for case in fixtures["information_cases"]:
        record = compare_information(engine, case)
        save_json(args.out / "traces" / f"{case['id']}.json", record)
        information.append(record)
        print("已运行", case["id"], flush=True)
    test = [row for row in results if row["split"] == "test"]
    save_json(args.out / "summary.json", {
        "model": engine.metadata,
        "development": summarize([row for row in results if row["split"] == "development"]),
        "test": summarize(test),
        "test_votes": {
            "no_duplicate_buckets": sum(row["aggregation"]["group_count"] == 3 for row in test),
            "verifier_fallbacks": sum(row["outputs"]["verify"]["fallback"] for row in test),
        },
        "lookup_comparison": {
            name: {
                "supported_value": sum(
                    row["supported_value"] for item in information for row in item["rows"] if row["condition"] == name
                ),
                "marked_missing": sum(
                    row["marked_missing"] for item in information for row in item["rows"] if row["condition"] == name
                ),
            }
            for name in ("no_annex", "fixed_oracle", "exact_lookup")
        },
    })


if __name__ == "__main__":
    main()
