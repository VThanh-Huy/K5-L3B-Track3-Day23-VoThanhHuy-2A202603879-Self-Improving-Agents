from math import comb

from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def check_integrity(
    base: list[dict],
    cand: list[dict],
    lock: dict
) -> None:
    """Validate paired evaluation evidence."""

    try:
        tasks = lock["tasks"]
        expected_ids = set(tasks)

        if not expected_ids:
            raise EvidenceError("Tập tác vụ rỗng")

        positions = {
            task_id: i
            for i, task_id in enumerate(
                sorted(expected_ids)
            )
        }

        run_contexts = set()

        branches = [
            (base, "v0", lock["base_hash"]),
            (cand, "v1", lock["cand_hash"])
        ]

        for rows, version, config_hash in branches:

            seen = set()

            for row in rows:

                trace = TraceRow.from_dict(row)
                task_id = trace.task_id

                # Check task identity.
                if task_id in seen:
                    raise EvidenceError(
                        f"Tác vụ bị trùng: {task_id}"
                    )

                if task_id not in expected_ids:
                    raise EvidenceError(
                        f"Tác vụ không thuộc lock: {task_id}"
                    )

                seen.add(task_id)
                task = tasks[task_id]

                # Check split and version.
                if trace.split != "val":
                    raise EvidenceError(
                        "Trace không thuộc tập validation"
                    )

                if trace.version != version:
                    raise EvidenceError(
                        "Sai phiên bản Agent"
                    )

                # Check metadata and hashes.
                expected = {
                    "config_hash": config_hash,
                    "task_hash": task["sha256"],
                    "family": task["family"],
                    "protected": task["protected"],
                    "evaluator_hash": lock["evaluator_hash"],
                    "budget_hash": lock["budget_hash"],
                    "lock_hash": lock["lock_hash"]
                }

                for field, value in expected.items():
                    if getattr(trace, field) != value:
                        raise EvidenceError(
                            f"Sai {field}: {task_id}"
                        )

                # Check usage call IDs.
                call_ids = trace.usage.get("call_ids")

                if not isinstance(call_ids, list):
                    raise EvidenceError(
                        "call_ids không phải danh sách"
                    )

                if not 1 <= len(call_ids) <= 3:
                    raise EvidenceError(
                        "Số call_ids không hợp lệ"
                    )

                if len(set(call_ids)) != len(call_ids):
                    raise EvidenceError(
                        "call_ids bị trùng"
                    )

                # All rows must use the same context.
                run_contexts.add((
                    trace.mode,
                    trace.model,
                    trace.seed,
                    trace.run_id
                ))

                # Check alternating paired order.
                i = positions[task_id]

                expected_order = 2 * i

                if (
                    (i % 2 == 0 and version == "v1")
                    or
                    (i % 2 == 1 and version == "v0")
                ):
                    expected_order += 1

                if (
                    type(trace.pair_order) is not int
                    or trace.pair_order != expected_order
                ):
                    raise EvidenceError(
                        f"Sai pair_order: {task_id}"
                    )

            # Ensure no task is missing.
            if seen != expected_ids:
                raise EvidenceError(
                    f"Thiếu tác vụ trong nhánh {version}"
                )

        if len(run_contexts) != 1:
            raise EvidenceError(
                "Hai nhánh không cùng điều kiện chạy"
            )

    except EvidenceError:
        raise

    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError
    ) as exc:
        raise EvidenceError(
            f"Bằng chứng không hợp lệ: {exc}"
        ) from exc


def paired_table(
    base,
    cand,
    protected: set[str]
) -> dict:
    """Calculate paired outcomes."""

    base_map = {
        row["task_id"]: row for row in base
    }

    cand_map = {
        row["task_id"]: row for row in cand
    }

    stats = {
        "n11": 0,
        "b": 0,
        "c": 0,
        "n00": 0,
        "c_protected": 0,
        "flips": []
    }

    for task_id in sorted(base_map):

        row0 = base_map[task_id]
        row1 = cand_map[task_id]

        passed0 = row0["passed"]
        passed1 = row1["passed"]

        direction = None

        if passed0 and passed1:
            stats["n11"] += 1

        elif not passed0 and passed1:
            stats["b"] += 1
            direction = "b"

        elif passed0 and not passed1:
            stats["c"] += 1
            direction = "c"

            if task_id in protected:
                stats["c_protected"] += 1

        else:
            stats["n00"] += 1

        if direction is not None:
            stats["flips"].append({
                "task_id": task_id,
                "family": row0["family"],
                "direction": direction,
                "protected": task_id in protected
            })

    return stats


def mcnemar_exact(b: int, c: int) -> float:
    """Calculate two-sided exact McNemar p-value."""

    if (
        type(b) is not int
        or type(c) is not int
        or b < 0
        or c < 0
    ):
        raise ValueError(
            "b và c phải là số nguyên không âm"
        )

    n = b + c

    if n == 0:
        return 1.0

    numerator = sum(
        comb(n, i)
        for i in range(min(b, c) + 1)
    )

    p_value = 2 * numerator / (2 ** n)

    return min(1.0, p_value)


def decide(
    stats: dict,
    prereg: dict
) -> tuple[str, list[str]]:
    """Apply preregistered acceptance thresholds."""

    reasons = []

    gain = stats["b"] - stats["c"]

    if gain < prereg["min_net_gain"]:
        reasons.append(
            f"Cải thiện ròng {gain} nhỏ hơn "
            f"ngưỡng {prereg['min_net_gain']}"
        )

    if stats["c"] > prereg["max_broken"]:
        reasons.append(
            "Số tác vụ hồi quy vượt ngưỡng"
        )

    if (
        stats["c_protected"]
        > prereg["max_protected_broken"]
    ):
        reasons.append(
            "Số hồi quy protected vượt ngưỡng"
        )

    if stats["critical"] > prereg["max_critical"]:
        reasons.append(
            "Số lỗi nghiêm trọng vượt ngưỡng"
        )

    if (
        stats["token_increase_pct"]
        > prereg["max_token_increase_pct"]
    ):
        reasons.append(
            "Mức tăng token vượt ngưỡng"
        )

    if (
        prereg["require_significance"]
        and stats["p_value"] > prereg["alpha"]
    ):
        reasons.append(
            "Kiểm định chưa đạt ý nghĩa thống kê"
        )

    if reasons:
        return "REJECT", reasons

    return "ACCEPT", []
