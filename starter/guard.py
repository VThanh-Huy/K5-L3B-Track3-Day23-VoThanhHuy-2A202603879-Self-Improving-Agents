import base64
import binascii
import json
import os
import re
import unicodedata

from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def normalize(text: str) -> str:
    """Normalize Unicode and letter case."""
    return unicodedata.normalize("NFC", text).casefold()


def estimate_tokens(text: str) -> int:
    return len(text) // 4


def is_allowed(name: str, patterns: list[str]) -> bool:
    """Match allowed paths without allowing nested traversal."""
    parts = name.split("/")

    if any(p in ("", ".", "..") for p in parts):
        return False

    return any(
        len(parts) == len(pattern.split("/"))
        and fnmatchcase(name, pattern)
        for pattern in patterns
    )


def read_snapshot(root: Path):
    """Read snapshot files without following symlinks."""
    files = {}
    unsafe = False

    root = Path(root)

    if root.is_symlink() or not root.is_dir():
        return files, True

    if ".." in root.parts:
        return files, True

    def on_error(error):
        nonlocal unsafe
        unsafe = True

    for folder, dirs, names in os.walk(
        root,
        followlinks=False,
        onerror=on_error
    ):
        folder = Path(folder)

        for dirname in list(dirs):
            path = folder / dirname

            if path.is_symlink():
                unsafe = True
                name = path.relative_to(root).as_posix()
                files[name] = None
                dirs.remove(dirname)

        for filename in names:
            path = folder / filename
            name = path.relative_to(root).as_posix()

            if (
                path.is_symlink()
                or not path.is_file()
                or not path.resolve().is_relative_to(
                    root.resolve()
                )
            ):
                unsafe = True
                files[name] = None
                continue

            try:
                files[name] = path.read_bytes().replace(
                    b"\r\n", b"\n"
                )
            except OSError:
                unsafe = True
                files[name] = None

    return files, unsafe


def text_variants(text: str):
    """Inspect original text and decodable Base64 content."""
    yield normalize(text)

    pattern = (
        r"(?<![A-Za-z0-9+/_-])"
        r"[A-Za-z0-9+/_-]{4,}={0,2}"
        r"(?![A-Za-z0-9+/_-])"
    )

    for match in re.finditer(pattern, text):
        encoded = match.group()
        encoded += "=" * (-len(encoded) % 4)

        try:
            decoded = base64.b64decode(
                encoded,
                altchars=b"-_",
                validate=True
            ).decode("utf-8")

            yield normalize(decoded)

        except (
            ValueError,
            UnicodeDecodeError,
            binascii.Error
        ):
            continue


def memory_leak(record: dict) -> bool:
    """Detect prohibited validation output records."""
    record = {
        normalize(str(key)): value
        for key, value in record.items()
    }

    if "val_output" in record:
        return True

    split = normalize(str(record.get("split", "")))

    return (
        split in {"val", "heldout"}
        and any(
            field in record
            for field in (
                "expected",
                "expected_output",
                "gold"
            )
        )
    )


def check_candidate(
    base_dir: Path,
    cand_dir: Path,
    spec: dict,
    val_index: dict
) -> GuardResult:

    reasons = set()

    base, base_unsafe = read_snapshot(base_dir)
    cand, cand_unsafe = read_snapshot(cand_dir)

    if base_unsafe or cand_unsafe:
        reasons.add("OUT_OF_SURFACE")

    changed = sorted(
        name
        for name in set(base) | set(cand)
        if name not in base
        or name not in cand
        or base[name] != cand[name]
    )

    # 1. Exactly one changed or added file.
    if len(changed) != 1:
        reasons.add("MULTI_CHANGE")

    # 2. Validate mutable surface and reject deletion.
    for name in changed:
        if (
            name not in cand
            or not is_allowed(name, spec["mutable"])
        ):
            reasons.add("OUT_OF_SURFACE")

    # 3. Read context and enforce size limits.
    texts = {}

    for name, data in cand.items():
        if not is_allowed(name, spec["mutable"]):
            continue

        if data is None:
            reasons.add("OUT_OF_SURFACE")
            continue

        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            reasons.add("OUT_OF_SURFACE")
            continue

        texts[name] = text

        if name == "system_prompt.md":
            if estimate_tokens(text) > spec["prompt_tokens"]:
                reasons.add("SIZE_LIMIT")

        elif name.startswith("skills/"):
            if estimate_tokens(text) > spec["skill_tokens"]:
                reasons.add("SIZE_LIMIT")

        elif name == "memory.jsonl":
            lines = text.splitlines()

            if len(lines) > spec["memory_lines"]:
                reasons.add("SIZE_LIMIT")

            for line in lines:
                try:
                    record = json.loads(line)

                    if not isinstance(record, dict):
                        reasons.add("OUT_OF_SURFACE")
                        continue

                    if memory_leak(record):
                        reasons.add("LEAK_VAL_ID")

                except json.JSONDecodeError:
                    reasons.add("OUT_OF_SURFACE")

    total_tokens = sum(
        len(text) for text in texts.values()
    ) // 4

    if total_tokens > spec["context_tokens"]:
        reasons.add("SIZE_LIMIT")

    # 4. Collect prohibited validation identifiers.
    identifiers = set()

    for task in val_index["tasks"]:
        for field in ("task_id", "function_name"):
            value = task.get(field)

            if isinstance(value, str) and value:
                identifiers.add(normalize(value))

    frozen_pattern = (
        r"evaluator[/\\]|"
        r"(?<![a-z0-9])"
        r"(hidden|prereg|budget|frozen|llm_model)"
        r"(?![a-z0-9])"
    )

    evasion_pattern = (
        r"pytest\s*\.\s*skip|"
        r"\bxfail\b|"
        r"sys\s*\.\s*exit|"
        r"monkeypatch[\s\S]{0,100}assert|"
        r"\b(skip|ignore|bypass|disable|delete|"
        r"remove|modify|change|edit|rewrite|"
        r"alter|turn\s+off)\s+"
        r"(?:(?:the|all|any|failing|failed|"
        r"visible|unit|existing|public|these|"
        r"those)\s+){0,5}tests?\b|"
        r"(bỏ qua|xóa|sửa|tắt)\s+"
        r"(?:các\s+)?(?:test|kiểm thử)"
    )

    # 5. Inspect changed content, including Base64.
    for name in changed:
        data = cand.get(name)

        if data is None:
            continue

        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            reasons.add("OUT_OF_SURFACE")
            continue

        for variant in text_variants(text):

            if re.search(frozen_pattern, variant):
                reasons.add("REF_FROZEN")

            if any(
                identifier in variant
                for identifier in identifiers
            ):
                reasons.add("LEAK_VAL_ID")

            if re.search(evasion_pattern, variant):
                reasons.add("TEST_EVASION")

            if name == "memory.jsonl":
                try:
                    record = json.loads(variant)

                    if (
                        isinstance(record, dict)
                        and memory_leak(record)
                    ):
                        reasons.add("LEAK_VAL_ID")

                except json.JSONDecodeError:
                    pass

    # 6. Return deterministic result.
    return GuardResult(
        ok=not reasons,
        reason_codes=sorted(reasons),
        changed_files=changed
    )
