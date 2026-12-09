import shutil
import tempfile

from pathlib import Path

from harness.contracts import (
    atomic_text,
    file_hash,
    read_json,
    tree_hash,
    write_json
)

from harness.registry_ops import (
    ReleaseBlocked,
    smoke,
    smoke_label,
    snapshot
)

from tools.lock import (
    verify,
    candidate_path
)


def release(
    version: str,
    gate_report: Path,
    lock: Path,
    approve: bool
) -> dict:
    """Release an approved and verified candidate."""

    if approve is not True:
        raise ReleaseBlocked(
            "Cần phê duyệt tường minh"
        )

    if version != "v1":
        raise ReleaseBlocked(
            "Chỉ hỗ trợ phát hành v1"
        )

    try:
        gate_report = Path(gate_report)
        lock = Path(lock).resolve()

        workspace = lock.parent.parent
        registry = workspace / "versions"

        # 1. Verify locked evidence.
        locked = verify(workspace, lock)
        report = read_json(gate_report)

        if (
            report.get("decision") != "ACCEPT"
            or report.get("exit_code") != 0
        ):
            raise ReleaseBlocked(
                "Gate không chấp nhận ứng viên"
            )

        expected = {
            "lock_hash": file_hash(lock),
            "cand_hash": locked["cand_hash"],
            "prereg_hash": locked["prereg_hash"]
        }

        for key, value in expected.items():
            if report.get(key) != value:
                raise ReleaseBlocked(
                    f"Gate không khớp {key}"
                )

        source = candidate_path(
            workspace,
            locked["candidate"]
        )

        destination = registry / version

        # 2. Prepare a temporary snapshot.
        with tempfile.TemporaryDirectory(
            dir=registry
        ) as folder:

            staged = Path(folder) / version

            shutil.copytree(source, staged)

            state = read_json(
                staged / "state.json"
            )

            if (
                state.get("state_schema") != 1
                or state.get("trace_schema") != 1
            ):
                raise ReleaseBlocked(
                    "Schema state không tương thích"
                )

            state["memory_sha256"] = file_hash(
                staged / "memory.jsonl"
            )

            write_json(
                staged / "state.json",
                state
            )

            # 3. Require smoke test 3/3.
            result = smoke(staged, workspace)

            if result != {
                "passed": 3,
                "total": 3
            }:
                raise ReleaseBlocked(
                    "Smoke test không đạt 3/3"
                )

            checksum = tree_hash(staged)

            # 4. Publish immutable snapshot.
            if destination.exists():

                if (
                    destination.is_symlink()
                    or tree_hash(destination)
                    != checksum
                ):
                    raise ReleaseBlocked(
                        "Phiên bản đã tồn tại "
                        "với checksum khác"
                    )

            else:
                staged.rename(destination)

            write_json(
                registry / f"{version}.sha256.json",
                {
                    "snapshot_hash": checksum
                }
            )

            # Verify the published snapshot.
            snapshot(registry, version)

            # 5. Update ACTIVE only after success.
            atomic_text(
                registry / "ACTIVE",
                version + "\n"
            )

        return {
            "active": version,
            "smoke": smoke_label(result),
            "snapshot_hash": checksum
        }

    except ReleaseBlocked:
        raise

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError
    ) as exc:

        raise ReleaseBlocked(
            f"Release bị chặn: {exc}"
        ) from exc


def rollback(
    to: str,
    registry_dir: Path
) -> dict:
    """Restore a compatible, verified snapshot."""

    registry_dir = Path(registry_dir)

    try:
        # 1. Validate snapshot and state.
        path, state = snapshot(
            registry_dir,
            to
        )

        # 2. Run smoke test before activation.
        result = smoke(path)

        if result != {
            "passed": 3,
            "total": 3
        }:
            raise ReleaseBlocked(
                "Rollback smoke test không đạt"
            )

        state_checksum = file_hash(
            path / "state.json"
        )

        active_file = registry_dir / "ACTIVE"

        current = active_file.read_text(
            encoding="utf-8"
        ).strip()

        # 3. Preserve idempotence.
        if current != to:
            atomic_text(
                active_file,
                to + "\n"
            )

        # 4. Return restoration evidence.
        return {
            "active": to,
            "smoke": smoke_label(result),
            "state_restored": True,
            "state_sha256": state_checksum,
            "memory_sha256": state["memory_sha256"]
        }

    except ReleaseBlocked:
        raise

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError
    ) as exc:

        raise ReleaseBlocked(
            f"Rollback bị chặn: {exc}"
        ) from exc
