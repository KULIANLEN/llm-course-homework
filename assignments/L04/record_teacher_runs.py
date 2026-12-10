"""Prepare the reproducible public summaries from complete local experiment logs."""

import argparse
import json
from pathlib import Path
from statistics import median

from teacher_materials import fingerprint


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_runs(folder, split):
    files = sorted((folder / split).glob("*.json"))
    if not files:
        raise ValueError(f"No {split} logs in {folder}")
    return [read(file) for file in files]


def expose_call(call):
    return {"prompt_sha256": fingerprint(call["prompt"]), **{k: v for k, v in call.items() if k != "prompt"}}


def translation_result(trace, grade):
    labels = {"A": trace["answers"]["A"], "B": trace["answers"]["B"]}
    labels.update({str(i): answer for i, answer in enumerate(trace["answers"]["pool"], 1)})
    finished = {"A": trace["finished"]["A"], "B": trace["finished"]["B"]}
    finished.update({str(i): done for i, done in enumerate(trace["finished"]["pool"], 1)})
    if not set(grade["pass"]) <= labels.keys():
        raise ValueError(f"Unknown answer in grades for {trace['case']['id']}")
    for label in grade["pass"]:
        if not labels[label] or not finished[label]:
            raise ValueError(f"Incomplete answer passed: {trace['case']['id']} {label}")
    if set(grade["fail"]) != labels.keys() - set(grade["pass"]):
        raise ValueError(f"Every rejected candidate needs a reason for {trace['case']['id']}")

    calls = trace["calls"]
    correct = {key: key in grade["pass"] for key in labels}
    for key in ("C", "D"):
        correct[key] = correct.get(str(trace["selection"][key]), False)
    return {
        "case": trace["case"],
        "source_sha256": fingerprint(trace["teacher"]["source"]),
        "calls": {
            "A": expose_call(calls["A"]), "B": expose_call(calls["B"]),
            "pool": [expose_call(item) for item in calls["pool"]], "judge": expose_call(calls["judge"]),
        },
        "parsed_answers": trace["answers"], "finished": trace["finished"], "groups": trace["groups"],
        "selection": trace["selection"], "cost": trace["cost"],
        "correct": correct, "covered": any(correct[key] for key in ("1", "2", "3")),
        "failed_requirements": grade["fail"],
    }


def translation_summary(rows):
    covered = sum(row["covered"] for row in rows)
    return {
        "tasks": len(rows), "shared_pool_coverage": covered,
        "protocols": {
            mode: {
                "correct": sum(row["correct"][mode] for row in rows),
                "correct_given_pool_covered": sum(row["correct"][mode] and row["covered"] for row in rows)
                if mode in ("C", "D") else None,
                "calls": sum(row["cost"][mode]["calls"] for row in rows),
                "input_tokens": sum(row["cost"][mode]["input_tokens"] for row in rows),
                "output_tokens": sum(row["cost"][mode]["output_tokens"] for row in rows),
                "model_s": round(sum(row["cost"][mode]["latency_s"] for row in rows), 4),
                "median_s_per_task": round(median(row["cost"][mode]["latency_s"] for row in rows), 4),
            }
            for mode in "ABCD"
        },
    }


def translation(folder, destination):
    grade = read(destination / "grading.json")
    summary = {"runtime": read(folder / "runtime.json")}
    for split in ("dev", "test"):
        public = [translation_result(trace, grade[split][trace["case"]["id"]]) for trace in load_runs(folder, split)]
        write(destination / f"{split}.json", public)
        summary[split] = translation_summary(public)

    public_feedback = []
    for trace in load_runs(folder, "feedback"):
        judgment = grade["feedback"][trace["case"]["id"]]
        accepted, rejected = set(judgment["pass"]), judgment["fail"].keys()
        if (accepted | rejected) != trace["calls"].keys() or accepted & rejected:
            raise ValueError(f"Each feedback variant needs exactly one judgment: {trace['case']['id']}")
        for key in accepted:
            call = trace["calls"][key]
            if not call["output"] or call["stop"] != "eos":
                raise ValueError(f"Incomplete feedback output passed: {trace['case']['id']} {key}")
        public_feedback.append({
            "case": trace["case"], "lookup_hit": trace["lookup_hit"], "lookup_ms": trace["lookup_ms"],
            "notes": trace["notes"], "calls": {k: expose_call(v) for k, v in trace["calls"].items()},
            "assessment": judgment,
        })
    write(destination / "feedback.json", public_feedback)
    summary["feedback"] = {
        key: sum(key in row["assessment"]["pass"] for row in public_feedback)
        for key in ("no_note", "lookup", "oracle")
    }
    write(destination / "summary.json", summary)


def assistant(folder, destination):
    requirements = ("baseline", "gate", "case", "expected", "matching", "gate_ms", "cost")
    for split in ("dev", "test", "stress"):
        public = []
        for trace in load_runs(folder, split):
            item = {key: trace[key] for key in requirements}
            item["source_sha256"] = fingerprint(trace["teacher"]["source"])
            item["evidence"] = {key: row["row"] for key, row in trace["evidence"].items()}
            item["call"] = expose_call(trace["call"])
            public.append(item)
        write(destination / f"{split}.json", public)
    write(destination / "summary.json", {"runtime": read(folder / "runtime.json"), **read(folder / "summary.json")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exercise", choices=["P130", "P135"])
    parser.add_argument("recording", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    action = translation if args.exercise == "P130" else assistant
    action(args.recording, args.destination)


if __name__ == "__main__":
    main()
