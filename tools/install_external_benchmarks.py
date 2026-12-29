#!/usr/bin/env python3
"""Install the PACE 2019 benchmark data for minimum vertex cover.

Normal student use requires no collection name::

    python tools/install_external_benchmarks.py

The assigned problem is read from project.json. Use --problem to override it.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT_PATH = ROOT / "project.json"


def download(url: str) -> bytes:
    print(f"Downloading {url}")
    req = urllib.request.Request(
        url, headers={"User-Agent": "Beyond-Brute-Force-Benchmark-Installer/1.0"}
    )
    with urllib.request.urlopen(req, timeout=90) as response:
        return response.read()


def assigned_problem() -> str | None:
    try:
        value = json.loads(PROJECT_PATH.read_text(encoding="utf-8")).get(
            "assigned_problem"
        )
    except (OSError, json.JSONDecodeError):
        return None
    return value.strip() if isinstance(value, str) and value.strip() else None


def _parse_pace_vc(raw: bytes, *, item_id: str) -> tuple[int, int | None, list[tuple[int, int]]]:
    """Parse one PACE 2019 Vertex Cover graph into zero-based edges."""
    text = raw.decode("utf-8-sig", errors="replace")
    n: int | None = None
    source_m: int | None = None
    edges: list[tuple[int, int]] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("c"):
            continue
        parts = line.split()
        if parts[0] == "p":
            if len(parts) < 4:
                raise ValueError(f"{item_id}: malformed PACE problem line {lineno}")
            n = int(parts[-2])
            source_m = int(parts[-1])
            continue
        if len(parts) < 2:
            raise ValueError(f"{item_id}: malformed PACE edge line {lineno}")
        u, v = int(parts[0]) - 1, int(parts[1]) - 1
        edges.append((u, v))
    if n is None:
        raise ValueError(f"{item_id}: PACE file has no problem line")
    return n, source_m, edges


def _pace_archive_member(archive: zipfile.ZipFile, idx: str) -> str:
    """Locate a PACE graph by its three-digit instance number."""
    token = idx.zfill(3)
    candidates: list[str] = []
    for name in archive.namelist():
        if name.endswith("/"):
            continue
        base = Path(name).name.lower()
        suffix = Path(base).suffix.lower()
        if suffix not in {".hgr", ".gr", ".txt"}:
            continue
        # Archives have appeared with names such as vc-exact_085.hgr and 085.hgr.
        # Require the instance number to be a complete numeric token so 085 cannot
        # accidentally match a larger number.
        positions = [i for i in range(len(base) - len(token) + 1) if base[i:i+3] == token]
        if any(
            (i == 0 or not base[i - 1].isdigit())
            and (i + 3 == len(base) or not base[i + 3].isdigit())
            for i in positions
        ):
            candidates.append(name)
    if len(candidates) != 1:
        raise ValueError(
            f"PACE instance {token}: expected exactly one archive member; "
            f"found {len(candidates)} ({candidates[:5]})"
        )
    return candidates[0]


def install_pace(*, force: bool = False) -> int:
    """Install the tracked 20-instance PACE 2019 MVC open challenge pack."""
    label = "PACE 2019 Minimum Vertex Cover"
    manifest_path = ROOT / "benchmarks/minimum_vertex_cover/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = manifest.get("suites", {}).get("challenge_open", [])
    if not rows:
        print(f"{label}: no challenge_open entries are configured")
        return 0

    targets = [manifest_path.parent / item["file"] for item in rows]
    if not force and all(
        _installed_course_graph_matches(path, n=int(item["n"]), m=int(item["m"]))
        for item, path in zip(rows, targets)
    ):
        print(f"{label}: {len(rows)}/{len(rows)} already installed")
        return len(rows)

    first_download = rows[0].get("download") or {}
    archive_url = first_download.get("url")
    expected_md5 = first_download.get("archive_md5")
    if not archive_url:
        raise ValueError("PACE challenge manifest has no download URL")

    payload = download(archive_url)
    if expected_md5:
        got = hashlib.md5(payload).hexdigest()
        if got.lower() != str(expected_md5).lower():
            raise RuntimeError(
                f"PACE archive MD5 mismatch: expected {expected_md5}, got {got}"
            )

    installed = 0
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        for item, dest in zip(rows, targets):
            if (
                not force
                and _installed_course_graph_matches(
                    dest, n=int(item["n"]), m=int(item["m"])
                )
            ):
                installed += 1
                continue

            spec = item.get("download") or {}
            idx = str(spec.get("member_id") or item["id"].rsplit("_", 1)[-1]).zfill(3)
            member = _pace_archive_member(archive, idx)
            source_n, source_m, source_edges = _parse_pace_vc(
                archive.read(member), item_id=item["id"]
            )
            expected_n = int(item["n"])
            expected_m = int(item["m"])
            if source_n != expected_n:
                raise RuntimeError(
                    f"{item['id']}: PACE vertex count {source_n} does not match "
                    f"manifest n={expected_n}"
                )
            if source_m is not None and source_m != expected_m:
                raise RuntimeError(
                    f"{item['id']}: PACE header edge count {source_m} does not match "
                    f"manifest source m={expected_m}"
                )
            n, edges = _normalize_undirected_edges(source_edges, expected_n=expected_n)
            if len(edges) != expected_m:
                raise RuntimeError(
                    f"{item['id']}: normalized edge count {len(edges)} does not match "
                    f"manifest m={expected_m}. The source may contain loops or duplicate "
                    "edges; update the tracked normalization metadata before distributing it."
                )
            _write_course_graph(dest, n, edges)
            installed += 1

    print(f"{label}: {installed}/{len(rows)} installed (1 source archive this run)")
    return installed


def _normalize_undirected_edges(
    raw_edges: list[tuple[int, int]], *, expected_n: int
) -> tuple[int, list[tuple[int, int]]]:
    """Normalize source labels to the course's 0..n-1 simple-graph format."""
    labels = {x for edge in raw_edges for x in edge}
    if len(labels) > expected_n:
        raise ValueError(
            f"source contains {len(labels)} distinct vertices but manifest expects {expected_n}"
        )

    # Preserve source labels when they already lie in the course range.  Otherwise
    # relabel observed vertices contiguously.  Any source-declared isolated vertices
    # remain as unused course vertex IDs at the end of the range.
    if all(0 <= x < expected_n for x in labels):
        remap = None
    else:
        remap = {label: i for i, label in enumerate(sorted(labels))}

    simple: set[tuple[int, int]] = set()
    for u, v in raw_edges:
        if remap is not None:
            u, v = remap[u], remap[v]
        if u == v:
            continue
        simple.add((u, v) if u < v else (v, u))
    return expected_n, sorted(simple)


def _write_course_graph(dest: Path, n: int, edges: list[tuple[int, int]]) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        f"{n} {len(edges)}\n" + "".join(f"{u} {v}\n" for u, v in edges),
        encoding="utf-8",
    )


def _installed_course_graph_matches(
    path: Path, *, n: int, m: int | None
) -> bool:
    """Check the header and edge-line count for an installed simple graph."""
    if not path.is_file():
        return False
    try:
        with path.open("r", encoding="utf-8") as infile:
            header = infile.readline().split()
            if len(header) != 2 or int(header[0]) != n:
                return False
            actual_m = int(header[1])
            if actual_m < 0 or actual_m > n * (n - 1) // 2:
                return False
            if m is not None and actual_m != m:
                return False
            edge_lines = sum(1 for line in infile if line.strip())
        return edge_lines == actual_m
    except (OSError, ValueError):
        return False


def install_for_problem(problem: str, *, force: bool = False) -> int:
    """Install all external packs currently configured for one project problem."""
    if problem != "minimum_vertex_cover":
        raise ValueError(f"external benchmarks are only configured for minimum_vertex_cover: {problem}")

    print(f"External benchmark setup: {problem}")
    return install_pace(force=force)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--problem",
        choices=("minimum_vertex_cover",),
        help="override project.json assigned_problem (instructor/debug use)",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="install all configured packs (PACE 2019 in this repository)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="redownload files even when they are already present",
    )
    args = parser.parse_args()

    if args.all and args.problem:
        parser.error("--all and --problem cannot be used together")

    if args.all:
        install_for_problem("minimum_vertex_cover", force=args.force)
        return 0

    problem = args.problem or assigned_problem()
    if not problem:
        parser.error(
            "no assigned problem; set assigned_problem in project.json after project "
            "assignments are posted, or pass --problem"
        )
    install_for_problem(problem, force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
