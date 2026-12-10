"""CPU text generation for the archived Qwen3-VL-4B FP8 checkpoint."""

from hashlib import file_digest
import json
from pathlib import Path
import platform
from time import perf_counter

import torch
from safetensors import safe_open
import transformers
from transformers import AutoTokenizer, Qwen3Config, Qwen3ForCausalLM
from transformers.modeling_utils import no_init_weights


def add_model_arguments(parser):
    parser.add_argument("--weights", type=Path, required=True, help="Comfy-Org Qwen3-VL-4B FP8 safetensors")
    parser.add_argument("--tokenizer", type=Path, required=True, help="Directory containing the Qwen tokenizer")
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--out", type=Path, required=True)


def checksum(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class TextEngine:
    def __init__(self, args):
        start = perf_counter()
        torch.set_num_threads(args.threads)
        torch.set_default_dtype(torch.bfloat16)
        self.tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
        specials = self.tokenizer.convert_tokens_to_ids(["<|im_start|>", "<|im_end|>", "<|endoftext|>"])
        if specials != [151644, 151645, 151643]:
            raise ValueError(f"Unexpected Qwen chat token IDs: {specials}")
        config = Qwen3Config(
            vocab_size=151936, hidden_size=2560, intermediate_size=9728,
            num_hidden_layers=36, num_attention_heads=32, num_key_value_heads=8,
            head_dim=128, rope_theta=5000000, max_position_embeddings=262144,
            rms_norm_eps=1e-6, tie_word_embeddings=True,
        )
        with no_init_weights():
            self.model = Qwen3ForCausalLM(config).eval()

        # Text-only positions use the same position along every original RoPE axis.
        # Read the language tensors and undo the checkpoint's per-matrix FP8 scales.
        keys = set(self.model.state_dict()) - {"lm_head.weight"}
        weights = {}
        with safe_open(args.weights, framework="pt", device="cpu") as checkpoint:
            for name in sorted(keys):
                weight = checkpoint.get_tensor(name)
                if weight.dtype == torch.float8_e4m3fn:
                    weight = (weight.float() * checkpoint.get_tensor(name + "_scale")).to(torch.bfloat16)
                weights[name] = weight
        weights["lm_head.weight"] = weights["model.embed_tokens.weight"]
        self.model.load_state_dict(weights, assign=True, strict=True)
        self.metadata = {
            "checkpoint": args.weights.name,
            "checkpoint_sha256": checksum(args.weights),
            "tokenizer_sha256": {
                name: checksum(args.tokenizer / name)
                for name in ("vocab.json", "merges.txt", "tokenizer_config.json", "tokenizer.json")
                if (args.tokenizer / name).is_file()
            },
            "decoder": "Qwen3-VL-4B text weights, FP8 scaled to BF16, no visual input",
            "python": platform.python_version(),
            "torch": str(torch.__version__),
            "transformers": transformers.__version__,
            "device": "cpu",
            "threads": args.threads,
            "startup_s": round(perf_counter() - start, 4),
        }

    def call(self, prompt, *, cap, seed=None):
        chat = f"<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
        encoded = self.tokenizer(chat, return_tensors="pt")
        settings = {"max_new_tokens": cap, "pad_token_id": 151643, "eos_token_id": [151643, 151645]}
        if seed is None:
            settings["do_sample"] = False
        else:
            torch.manual_seed(seed)
            settings.update(do_sample=True, temperature=0.75, top_p=0.92)
        start = perf_counter()
        with torch.inference_mode():
            generated = self.model.generate(**encoded, **settings)
        latency = perf_counter() - start
        used = encoded.input_ids.shape[-1]
        ids = generated[0][used:]
        return {
            "prompt": prompt,
            "output": self.tokenizer.decode(ids, skip_special_tokens=True).strip(),
            "input_tokens": int(used),
            "output_tokens": int(ids.numel()),
            "latency_s": round(latency, 4),
            "seed": seed,
            "max_new_tokens": cap,
            "stop": "eos" if int(ids[-1]) in settings["eos_token_id"] else "length",
        }


def call_cost(calls):
    return {
        "calls": len(calls),
        "input_tokens": sum(row["input_tokens"] for row in calls),
        "output_tokens": sum(row["output_tokens"] for row in calls),
        "latency_s": round(sum(row["latency_s"] for row in calls), 4),
    }
