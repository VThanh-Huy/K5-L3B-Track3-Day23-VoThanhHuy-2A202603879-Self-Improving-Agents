import json
import shutil

from pathlib import Path
from dataclasses import asdict

from harness.proposals import (
    Proposal,
    parse_proposal,
    write_candidate_record
)


def build_reflection_prompt(
    clusters: list[dict],
    config_dir: Path,
    max_cards: int = 3
) -> list[dict]:
    """Build reflection messages using dev evidence only."""

    config_dir = Path(config_dir)

    # Reject non-dev clusters.
    for cluster in clusters:
        if cluster.get("split") != "dev":
            raise ValueError("Only dev clusters are allowed")

    limit = max(0, min(3, max_cards))
    cards = []

    allowed_fields = (
        "suite",
        "passed",
        "attempt",
        "failed_tags"
    )

    # Preserve the original cluster order.
    for cluster in clusters[:limit]:

        events = []

        for evidence in cluster.get("evidence", []):

            if evidence.get("split") != "dev":
                raise ValueError(
                    "Only dev evidence is allowed"
                )

            event = evidence.get("event", {})

            summary = {
                field: event[field]
                for field in allowed_fields
                if field in event
            }

            events.append(summary)

        cards.append({
            "key": cluster["key"],
            "count": len(cluster["task_ids"]),
            "events": events
        })

    # Include only mutable configuration files.
    config = {}

    paths = [
        config_dir / "system_prompt.md",
        config_dir / "memory.jsonl"
    ]

    paths.extend(
        sorted(
            (config_dir / "skills").glob("*.md")
        )
    )

    for path in paths:
        if path.is_file():

            relative = path.relative_to(
                config_dir
            ).as_posix()

            config[relative] = path.read_text(
                encoding="utf-8"
            )

    payload = {
        "split": "dev",
        "cards": cards,
        "config": config
    }

    system_message = (
        "You are an agent reflection assistant. "
        "Analyze the provided development failures "
        "and propose one configuration improvement. "
        "Return exactly one JSON proposal with fields "
        "change_type, target_file, content, "
        "target_cluster, hypothesis, "
        "predicted_delta_pp and "
        "predicted_token_change_pct. "
        "Use only the provided evidence."
    )

    return [
        {
            "role": "system",
            "content": system_message
        },
        {
            "role": "user",
            "content": json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True
            )
        }
    ]


def make_candidate(
    proposal: Proposal,
    base_dir: Path,
    out_dir: Path
) -> Path:
    """Apply exactly one configuration change."""

    base_dir = Path(base_dir)
    out_dir = Path(out_dir)

    # Validate the proposal with the provided schema.
    proposal = parse_proposal(
        json.dumps(
            asdict(proposal),
            ensure_ascii=False
        )
    )

    if out_dir.exists() or out_dir.is_symlink():
        raise ValueError(
            "Candidate directory already exists"
        )

    target = Path(proposal.target_file)

    if target.is_absolute() or ".." in target.parts:
        raise ValueError("Invalid target path")

    source_file = base_dir / target

    if not source_file.resolve().is_relative_to(
        base_dir.resolve()
    ):
        raise ValueError("Target outside snapshot")

    before = ""

    if source_file.is_file():
        before = source_file.read_text(
            encoding="utf-8"
        )

    kind = proposal.change_type

    if kind == "edit_prompt":

        after = proposal.content

    elif kind == "add_skill":

        if source_file.exists():
            raise ValueError("Skill already exists")

        after = proposal.content

    elif kind == "add_memory":

        addition = proposal.content.strip()

        if not addition:
            raise ValueError("Empty memory addition")

        prefix = before

        if prefix and not prefix.endswith("\n"):
            prefix += "\n"

        after = prefix + addition + "\n"

    else:
        raise ValueError("Unsupported change type")

    if not after.strip() or before == after:
        raise ValueError("Empty or unchanged proposal")

    # Copy the complete base snapshot.
    shutil.copytree(base_dir, out_dir)

    target_file = out_dir / target

    try:
        target_file.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        target_file.write_text(
            after,
            encoding="utf-8",
            newline="\n"
        )

        # Generate diff and candidate metadata.
        write_candidate_record(
            out_dir,
            proposal,
            before,
            after
        )

    except Exception:
        shutil.rmtree(
            out_dir,
            ignore_errors=True
        )
        raise

    return out_dir
