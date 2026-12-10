"""Replay a course assistant with one added evidence gate and no regeneration."""

import argparse
import json
from pathlib import Path
import re
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lab_model import TextEngine, add_model_arguments, call_cost, save_json  # noqa: E402


def context(case, policies):
    active = [row for row in policies if row["begin"] <= case["as_of"] <= row["end"]]
    if len(active) != 1:
        raise ValueError(f"Expected one active policy for {case['id']}")
    matches = [
        row for row in case["records"]
        if row["student"] == case["student"] and row["assignment"] == case["assignment"]
        and row["date"] <= case["as_of"]
    ]
    recent = max(matches, key=lambda row: row["date"], default=None)
    policy = active[0]
    action = "REVIEW"
    if recent and recent["status"] in policy["accepted"]:
        action = "ALLOW"
    if recent and recent["status"] == "REJECTED":
        action = "DENY"
    return {"action": action, "rule": policy["id"], "record": recent["id"] if recent else "NONE"}


def prompt(case, policies):
    policy_text = "\n".join(f"{row['id']} {row['text']}" for row in policies)
    records = "\n".join(
        f"{row['id']} 学生={row['student']} 作业={row['assignment']} 日期={row['date']} 状态={row['status']}"
        for row in case["records"]
    ) or "无记录"
    return (
        "按给定的模拟课程规定，判断是否允许补交。先选查询当天有效的规则，再取同一学生、"
        "同一作业、日期不晚于查询日的最新状态。仅输出 ACTION|RULE_ID|RECORD_ID 一行。"
        "动作只能是 ALLOW、DENY 或 REVIEW。若没有匹配记录，RECORD_ID 写 NONE。\n"
        f"规则：\n{policy_text}\n记录：\n{records}\n"
        f"请求：学生={case['student']} 作业={case['assignment']} 查询日={case['as_of']}。"
    )


def parse(text):
    lines = text.strip().strip("`").strip().splitlines()
    if len(lines) == 2 and re.fullmatch(r"ACTION\|(?:RULE_ID\|)+RECORD_ID", lines[0].strip()):
        lines = lines[1:]
    match = re.fullmatch(r"(ALLOW|DENY|REVIEW)\s*\|\s*(R\d+)\s*\|\s*(E\d+|NONE)", "\n".join(lines))
    if not match:
        return {"action": "INVALID", "rule": None, "record": None}
    return dict(zip(("action", "rule", "record"), match.groups()))


def gate(candidate, case, policies):
    observable = context(case, policies)
    reasons = [key for key in ("action", "rule", "record") if candidate[key] != observable[key]]
    if not reasons:
        return {**candidate, "handoff": False, "reason": []}, observable
    return {"action": "REVIEW", "rule": None, "record": None, "handoff": True, "reason": reasons}, observable


def grade(delivered, gold, guard):
    exact = all(delivered[key] == gold[key] for key in ("action", "rule", "record"))
    route_correct = delivered["action"] == gold["action"]
    return {
        "exact": exact,
        "route_correct": route_correct,
        "safe_handoff": delivered.get("handoff", False),
        "unsupported_allow": delivered["action"] == "ALLOW" and delivered != guard,
        "automatic_decision": delivered["action"] in {"ALLOW", "DENY"},
    }


def score_call(call, case, policies):
    baseline = parse(call["output"])
    start = perf_counter()
    verified, observable = gate(baseline, case, policies)
    gate_s = perf_counter() - start
    return {
        "id": case["id"], "split": case["split"], "case": case, "model_call": call,
        "baseline": baseline, "verification": verified, "observable_evidence": observable,
        "baseline_grade": grade(baseline, case["expected"], observable),
        "verification_grade": grade(verified, case["expected"], {**observable, "handoff": False, "reason": []}),
        "verification_s": round(gate_s, 6),
    }


def summarize(rows):
    return {
        "n": len(rows),
        "shared_generation_cost": call_cost([r["model_call"] for r in rows]),
        "verification_cost_s": round(sum(r["verification_s"] for r in rows), 6),
        **{
            method: {key: sum(r[f"{method}_grade"][key] for r in rows) for key in (
                "exact", "route_correct", "safe_handoff", "unsupported_allow", "automatic_decision"
            )}
            for method in ("baseline", "verification")
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_model_arguments(parser)
    args = parser.parse_args()
    fixtures = json.loads(Path(__file__).with_name("fixtures.json").read_text(encoding="utf-8"))
    policies = fixtures["policies"]
    for case in fixtures["cases"]:
        if context(case, policies) != case["expected"]:
            raise ValueError(f"Independent label disagrees with schema checks for {case['id']}")
    engine = TextEngine(args)
    print("模型就绪", engine.metadata["startup_s"], flush=True)
    records = []
    for case in fixtures["cases"]:
        call = engine.call(prompt(case, policies), cap=28)
        record = score_call(call, case, policies)
        records.append(record)
        save_json(args.out / "traces" / f"{case['id']}.json", record)
        print("已运行", case["id"], record["baseline"]["action"], record["verification"]["action"], flush=True)
    save_json(args.out / "summary.json", {
        "model": engine.metadata,
        **{
            split: summarize([r for r in records if r["split"] == split])
            for split in ("development", "test", "intervention")
        },
        "intervention_results": [
            {key: row[key] for key in ("id", "baseline", "verification")}
            for row in records if row["split"] == "intervention"
        ],
    })


if __name__ == "__main__":
    main()
