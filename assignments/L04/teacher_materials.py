"""Read the three teacher files without copying them into the repository."""

from hashlib import sha256
import json
import unicodedata

SOURCES = {
    "C": ("correct_translations.json", "原文", "译文", None),
    "E": ("translation_errors.json", "原始英文句子", "正确翻译", "错误翻译"),
    "P": ("contextual_polish.json", "原始英文句子", "修订译文", "原译文"),
}


def source_key(source):
    return " ".join(unicodedata.normalize("NFKC", source).casefold().split())


def fingerprint(text):
    return sha256(text.encode("utf-8")).hexdigest()


class Materials:
    def __init__(self, folder, manifest_path):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.plan = manifest
        self.rows = {}
        for tag, (filename, _, _, _) in SOURCES.items():
            data = (folder / filename).read_bytes()
            if sha256(data).hexdigest() != manifest["sha256"][filename]:
                raise ValueError(f"Source file differs from the study manifest: {filename}")
            self.rows[tag] = json.loads(data)

        groups = {}
        for exercise in ("P130", "P135"):
            for partition in ("dev", "test"):
                for case in manifest[exercise][partition]:
                    key = source_key(self.read(case["row"])["source"])
                    if key in groups:
                        raise ValueError(f"Duplicate source: {groups[key]} and {case['id']}")
                    groups[key] = case["id"]
                    if "reference" in case and key != source_key(self.read(case["reference"])["source"]):
                        raise ValueError(f"Mismatched reference for {case['id']}")

    def read(self, pointer):
        tag, row_id = pointer.split(":")
        _, source, reference, candidate = SOURCES[tag]
        raw = self.rows[tag][int(row_id) - 1]
        return {
            "row": pointer,
            "source": raw[source].strip(),
            "reference": raw[reference].strip(),
            "candidate": raw[candidate].strip() if candidate else raw[reference].strip(),
            "annotation": raw.get("错误原因", raw.get("瑕疵说明")),
        }
