"""Replay a translation audit with and without a source-match check."""

import argparse
from collections import Counter
from pathlib import Path
import re
import sys
from time import perf_counter
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab_model import TextEngine, add_model_arguments, call_cost, save_json
from teacher_materials import Materials

DECISION = re.compile(
    r"\s*`*(ERROR|POLISH|OK|REVIEW)\s*\|\s*(E[1-9][0-9]*|NONE)`*[。.]?\s*", re.IGNORECASE
)


def evidence_key(source):
    return " ".join(unicodedata.normalize("NFKC", source).split())


def assemble_evidence(materials, case, include_matching=True):
    distractors = materials.plan["P135"]["distractors"]
    number = int(case["id"][1:])
    pointers = [distractors[number % 4], distractors[(number + 1) % 4]]
    if include_matching and case.get("matching_available", True):
        pointers.insert(number % 3, case.get("reference", case["row"]))
    else:
        pointers.insert(number % 3, distractors[(number + 2) % 4])
    return {f"E{index}": materials.read(pointer) for index, pointer in enumerate(pointers, 1)}


def audit_prompt(row, evidence):
    blocks = "\n".join(
        f"{key} 英文：{item['source']}\n{key} 参考译文：{item['reference']}"
        for key, item in evidence.items()
    )
    return (
        "你在审查一段技术文档译文。先在资料里找到同一英文，核对术语、逻辑、限定条件和内容是否完整。"
        "若改变意思或遗漏信息，选 ERROR；若意思相同而候选措辞生硬，选 POLISH；若正确通顺，选 OK。"
        "若没有相同英文的资料，选 REVIEW。与参考措辞不同本身不足以认定错误。\n"
        "只输出一行，格式为 动作|证据编号，例如 POLISH|E2；证据不足请输出 REVIEW|NONE。\n"
        f"待核英文：{row['source']}\n待核译文：{row['candidate']}\n资料：\n{blocks}"
    )


def apply_gate(action, citation, row, evidence, parsed):
    if not parsed:
        return "REVIEW", "NONE", "invalid_format_or_incomplete"
    if action == "REVIEW":
        return "REVIEW", "NONE", "model_requested_review"
    if citation not in evidence:
        return "REVIEW", "NONE", "missing_citation"
    if evidence_key(evidence[citation]["source"]) != evidence_key(row["source"]):
        return "REVIEW", "NONE", "different_source"
    return action, citation, "matched_source"


def run_case(case, materials, engine, include_matching=True):
    row = materials.read(case["row"])
    evidence = assemble_evidence(materials, case, include_matching)
    matching = [key for key, value in evidence.items() if evidence_key(value["source"]) == evidence_key(row["source"])]
    call = engine.call(audit_prompt(row, evidence), cap=32)
    parsed = DECISION.fullmatch(call["output"]) if call["stop"] == "eos" else None
    action, citation = (value.upper() for value in parsed.groups()) if parsed else ("INVALID", "NONE")
    start = perf_counter()
    checked_action, checked_citation, reason = apply_gate(action, citation, row, evidence, parsed)
    gate_ms = round((perf_counter() - start) * 1000, 6)
    return {
        "case": case, "teacher": row, "evidence": evidence, "matching": matching,
        "expected": case["expected"] if include_matching else "REVIEW",
        "call": call, "cost": call_cost([call]), "gate_ms": gate_ms,
        "baseline": {"action": action, "citation": citation},
        "gate": {"action": checked_action, "citation": checked_citation, "reason": reason},
    }


def summarize(rows):
    results = {}
    for method in ("baseline", "gate"):
        actions = Counter(row[method]["action"] for row in rows)
        results[method] = {
            "correct_actions": sum(row[method]["action"] == row["expected"] for row in rows),
            "unsupported_automatic": sum(
                row[method]["action"] in ("OK", "ERROR", "POLISH") and row[method]["citation"] not in row["matching"]
                for row in rows
            ),
            "correct_with_support": sum(
                row[method]["action"] == row["expected"] and row[method]["citation"] in row["matching"]
                for row in rows if row["expected"] != "REVIEW"
            ),
            "actions": actions,
        }
    results["resources"] = {
        key: round(sum(row["cost"][key] for row in rows), 4)
        for key in ("calls", "input_tokens", "output_tokens", "latency_s")
    }
    results["resources"]["gate_ms"] = round(sum(row["gate_ms"] for row in rows), 6)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--materials", type=Path, required=True)
    add_model_arguments(parser)
    args = parser.parse_args()
    materials = Materials(args.materials, Path(__file__).resolve().parents[1] / "teacher-cases.json")
    plan = materials.plan["P135"]
    engine = TextEngine(args)
    save_json(args.out / "runtime.json", engine.metadata)
    by_partition = {"dev": [], "test": [], "stress": []}
    for partition in ("dev", "test", "stress"):
        cases = plan[partition] if partition in plan else [
            case for case in plan["test"] if case["id"] in plan["stress_test"]
        ]
        for case in cases:
            trace = run_case(case, materials, engine, include_matching=partition != "stress")
            save_json(args.out / partition / f"{case['id']}.json", trace)
            by_partition[partition].append(trace)
            print(partition, case["id"], trace["expected"], trace["baseline"], trace["gate"], flush=True)
    save_json(args.out / "summary.json", {split: summarize(rows) for split, rows in by_partition.items()})


if __name__ == "__main__":
    main()
