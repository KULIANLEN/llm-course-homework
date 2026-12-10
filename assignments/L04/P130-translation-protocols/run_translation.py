"""Compare four invocation protocols and a terminology lookup on teacher data."""

import argparse
from pathlib import Path
import re
import sys
from time import perf_counter
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab_model import TextEngine, add_model_arguments, call_cost, save_json
from teacher_materials import Materials, source_key

SEEDS = (1301, 1302, 1303)
DIRECT = "把下面的标准文档英文片段翻译为简体中文。保留编号、标签、语法约束和技术术语。只给出译文。"


def normalize_answer(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    return re.sub(r"[\s`。；;，,：:]+$", "", re.sub(r"^[\s`]+|[\s`]+", "", value))


def last_translation(call):
    result = re.search(r"(?:最终)?译文\s*[：:]\s*(.+)", call["output"], re.DOTALL)
    return result.group(1).strip() if result else ""


def protocol_trace(case, row, engine):
    source = row["source"]
    single_prompt = f"{DIRECT}\n英文：{source}"
    a = engine.call(single_prompt, cap=112)
    b = engine.call(
        "翻译标准文档的英文片段。先用一行列出必须保留的术语、条件和编号，再用一行“译文：”给出完整简体中文译文。"
        f"\n英文：{source}", cap=176,
    )
    pool = [engine.call(single_prompt, cap=112, seed=seed) for seed in SEEDS]
    normalized = [normalize_answer(call["output"]) for call in pool]
    groups = {}
    for index, answer in enumerate(normalized):
        if answer:
            groups.setdefault(answer, []).append(index + 1)
    votes = list(groups.values())
    selected_c = max(votes, key=len)[0] if votes else None
    candidates = "\n".join(f"{idx}：{item['output']}" for idx, item in enumerate(pool, 1))
    judge = engine.call(
        "根据英文找出最准确的一份中文译文，优先检查技术术语、否定条件、标签和编号。"
        f"只回复候选编号 1、2 或 3。\n英文：{source}\n候选：\n{candidates}", cap=20,
    )
    match = re.fullmatch(r"(?:候选\s*)?([123])[.。]?", judge["output"].strip())
    proposed = int(match.group(1)) if match else None
    if proposed and normalized[proposed - 1] and pool[proposed - 1]["stop"] == "eos":
        selected_d, judge_status = proposed, "selected"
    else:
        selected_d, judge_status = selected_c, "fallback_to_c"

    return {
        "case": case,
        "teacher": row,
        "calls": {"A": a, "B": b, "pool": pool, "judge": judge},
        "answers": {"A": a["output"], "B": last_translation(b), "pool": [p["output"] for p in pool]},
        "finished": {"A": a["stop"] == "eos", "B": b["stop"] == "eos", "pool": [p["stop"] == "eos" for p in pool]},
        "groups": votes,
        "selection": {"C": selected_c, "D": selected_d, "judge_status": judge_status},
        "cost": {"A": call_cost([a]), "B": call_cost([b]), "C": call_cost(pool), "D": call_cost([*pool, judge])},
    }


def feedback_trace(case, row, engine, index, oracle):
    source = row["source"]
    start = perf_counter()
    retrieved = index.get(source_key(source))
    lookup_ms = round((perf_counter() - start) * 1000, 6)
    variants = {"no_note": None, "lookup": retrieved, "oracle": oracle}
    calls = {
        key: engine.call(f"{DIRECT}\n英文：{source}" + (f"\n术语提示：{note}" if note else ""), cap=112)
        for key, note in variants.items()
    }
    return {
        "case": case, "teacher": row, "lookup_hit": retrieved is not None,
        "lookup_ms": lookup_ms, "notes": variants, "calls": calls,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--materials", type=Path, required=True)
    add_model_arguments(parser)
    args = parser.parse_args()
    materials = Materials(args.materials, Path(__file__).resolve().parents[1] / "teacher-cases.json")
    plan = materials.plan["P130"]
    engine = TextEngine(args)
    save_json(args.out / "runtime.json", engine.metadata)
    for partition in ("dev", "test"):
        for case in plan[partition]:
            trace = protocol_trace(case, materials.read(case["row"]), engine)
            save_json(args.out / partition / f"{case['id']}.json", trace)
            print(partition, case["id"], trace["selection"], trace["cost"]["D"]["latency_s"], flush=True)

    cases = {case["id"]: case for case in plan["test"]}
    # Deliberately omit T06 from the local index to measure the effect of an acquisition miss.
    index = {
        source_key(materials.read(cases[item["id"]]["row"])["source"]): item["lookup"]
        for item in plan["feedback"] if item["id"] != "T06"
    }
    for item in plan["feedback"]:
        case = cases[item["id"]]
        trace = feedback_trace(case, materials.read(case["row"]), engine, index, item["lookup"])
        save_json(args.out / "feedback" / f"{case['id']}.json", trace)
        print("feedback", case["id"], trace["lookup_hit"], flush=True)


if __name__ == "__main__":
    main()
