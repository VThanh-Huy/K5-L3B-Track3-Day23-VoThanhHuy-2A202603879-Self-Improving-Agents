import json
from collections import defaultdict
from dataclasses import dataclass


class SplitError(ValueError):
    pass


@dataclass
class Cluster:
    key: str
    task_ids: list[str]
    evidence: list[dict]
    hypothesis: str = ""
    split: str = "dev"


def load_dev_trace(path: str) -> list[dict]:
    """Read JSONL trace and validate the dev split."""
    rows = []

    with open(path, "r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            line = line.strip()

            if not line:
                continue

            row = json.loads(line)

            if not isinstance(row, dict):
                raise ValueError(
                    f"Invalid JSON object at line {line_number}"
                )

            if row.get("split") != "dev":
                raise SplitError(
                    f"Invalid split at line {line_number}"
                )

            rows.append(row)

    return rows


def cluster_failures(
    rows: list[dict],
    min_size: int = 3
) -> list[Cluster]:
    """Group failed dev tasks by family and first tag."""

    if min_size < 1:
        raise ValueError("min_size must be at least 1")

    groups = defaultdict(
        lambda: {
            "task_ids": set(),
            "evidence": []
        }
    )

    for row in rows:
        if row.get("split") != "dev":
            raise SplitError("Only dev traces are allowed")

        if row["passed"]:
            continue

        tags = row.get("failed_tags", [])

        if not tags:
            continue

        key = f"{row['family']}:{tags[0]}"
        task_id = row["task_id"]

        group = groups[key]
        group["task_ids"].add(task_id)

        for event in row.get("events", []):
            if event.get("type") == "test_result":
                evidence = {
                    "task_id": task_id,
                    "split": "dev",
                    "event": event
                }

                if evidence not in group["evidence"]:
                    group["evidence"].append(evidence)

    clusters = []

    for key in sorted(groups):
        group = groups[key]

        if len(group["task_ids"]) < min_size:
            continue

        if len(group["evidence"]) < 2:
            continue

        evidence = sorted(
            group["evidence"],
            key=lambda item: (
                item["task_id"],
                json.dumps(
                    item["event"],
                    sort_keys=True
                )
            )
        )

        clusters.append(
            Cluster(
                key=key,
                task_ids=sorted(group["task_ids"]),
                evidence=evidence,
                hypothesis="",
                split="dev"
            )
        )

    return clusters
