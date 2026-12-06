"""Keeps Patch's kit description, parts, features and guide in step. Run before every commit (CI runs it too).

    uv run python tools/check.py

Errors fail the check. Warnings are printed but pass. tests/test_tools.py breaks a copy of the kit in
every way listed in the README and makes sure each one is caught.

Adapted from Skywave's tools/check.py (https://github.com/opencrates/skywave). Patch has no app yet, so Skywave's
app-manifest, kiosk, levels, ideas and logbook rules aren't here; a built feature names its code with `path:`.
"""
from __future__ import annotations

import ast
import re
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
STATUS = ["planned", "built", "bench-tested", "family-tested"]
KINDS = ("firmware", "design", "lesson")
STALE_DAYS = 60
MISSIONS = 12
WHO = ("kid", "grown-up", "grown-up helps", "together")


def load(root: Path):
    kit = root / "kit"
    parts = yaml.safe_load((kit / "parts.yaml").read_text())
    features = yaml.safe_load((kit / "features.yaml").read_text())["features"]
    missions = [yaml.safe_load(p.read_text()) | {"_file": p.name} for p in sorted((kit / "missions").glob("*.yaml"))]
    return parts, features, missions


def _marks(decorators) -> list[str]:
    """Names of pytest marks that always apply: @pytest.mark.skip / @mark.skip -> "skip"; skipif(True) counts too."""
    out = []
    for d in decorators:
        node = d.func if isinstance(d, ast.Call) else d
        if not isinstance(node, ast.Attribute):
            continue
        base = node.value
        if (isinstance(base, ast.Attribute) and base.attr == "mark") or (isinstance(base, ast.Name) and base.id == "mark"):
            name = node.attr
            if name == "skipif" and isinstance(d, ast.Call) and d.args and isinstance(d.args[0], ast.Constant) and d.args[0].value:
                name = "skip"
            out.append(name)
    return out


def _always_skipped(fn) -> bool:
    """Unconditionally skipped: @pytest.mark.skip, or a body that starts by calling pytest.skip()."""
    if "skip" in _marks(fn.decorator_list):
        return True
    first = fn.body[0] if fn.body else None
    call = first.value if isinstance(first, ast.Expr) else None
    return isinstance(call, ast.Call) and ast.unparse(call.func) in ("pytest.skip", "skip")


def _file_skipped(tree) -> bool:
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "pytestmark" for t in node.targets):
            marks = node.value.elts if isinstance(node.value, (ast.List, ast.Tuple)) else [node.value]
            if "skip" in _marks(marks):
                return True
    return False


TEST_FN = (ast.FunctionDef, ast.AsyncFunctionDef)


def bench_tests(root: Path) -> set[str]:
    """Test names pytest really collects and runs: module-level test_ functions and methods of Test classes."""
    names = set()
    for f in (root / "bench").glob("test_*.py"):
        tree = ast.parse(f.read_text())
        if _file_skipped(tree):
            continue
        for node in tree.body:
            if isinstance(node, TEST_FN) and node.name.startswith("test_") and not _always_skipped(node):
                names.add(node.name)
            elif isinstance(node, ast.ClassDef) and node.name.startswith("Test") and "skip" not in _marks(node.decorator_list):
                if any(isinstance(n, TEST_FN) and n.name == "__init__" for n in node.body):
                    continue                            # pytest won't collect a test class with __init__
                names |= {n.name for n in node.body
                          if isinstance(n, TEST_FN) and n.name.startswith("test_") and not _always_skipped(n)}
    return names


def run(root: Path = ROOT, today: date | None = None) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    err, warn = errors.append, warnings.append
    parts_doc, features, missions = load(root)
    today = today or date.today()

    # parts: unique ids, real prices, fresh quotes, feature rows owned by the same mission
    part_mission: dict[str, int] = {}
    feature_rows: list[tuple[str, int]] = []
    for m in parts_doc["missions"]:
        for row in m["rows"]:
            if "feature" in row:
                feature_rows.append((row["feature"], m["mission"]))
                continue
            pid = row["id"]
            if pid in part_mission:
                err(f"parts.yaml: part id {pid} is used twice")
            if not pid.startswith(f"m{m['mission']:02d}-"):
                err(f"parts.yaml: {pid} is listed under mission {m['mission']}; ids start with their mission number")
            part_mission[pid] = m["mission"]
            bw = row.get("buy_with")
            if bw is not None and not (isinstance(bw, int) and 1 <= bw < m["mission"]):
                err(f"parts.yaml: {pid} is bought with box {bw!r}; that has to be an earlier box")
            if row.get("store") not in (parts_doc.get("stores") or {}):
                err(f"parts.yaml: {pid} comes from store {row.get('store')!r}, which the stores list doesn't have")
            if not isinstance(row.get("price"), (int, float)) or isinstance(row.get("price"), bool):
                err(f"parts.yaml: {pid} has no price")
            if row.get("price_status") not in ("ok", "test", "est"):
                err(f"parts.yaml: {pid} price_status should be ok, test or est")
            if row.get("kind") not in ("part", "optional", "shipping"):
                err(f"parts.yaml: {pid} kind should be part, optional or shipping")
            if row.get("price_status") in ("ok", "test"):
                q = row.get("quoted")
                if not q:
                    err(f"parts.yaml: {pid} is marked {row['price_status']} (price checked) but has no quoted date")
                elif (today - date.fromisoformat(str(q))).days > STALE_DAYS:
                    warn(f"parts.yaml: {pid} price was quoted {q}, more than {STALE_DAYS} days ago")
            if row.get("link") and not str(row["link"]).startswith("https://"):
                err(f"parts.yaml: {pid} link should start with https://")

    for key, st in (parts_doc.get("stores") or {}).items():
        days = st.get("days")
        if not (isinstance(days, list) and len(days) == 2 and all(isinstance(d, int) for d in days) and 0 <= days[0] <= days[1]):
            err(f"parts.yaml: store {key} needs days as [fewest, most]")

    # features: unique ids, known status and kind, built ones point at code that exists
    fmap = {}
    for f in features:
        if f["id"] in fmap:
            err(f"features.yaml: {f['id']} is listed twice")
        if f["status"] not in STATUS:
            err(f"features.yaml: {f['id']} has unknown status {f['status']}")
        if f.get("kind") not in KINDS:
            err(f"features.yaml: {f['id']} kind should be one of {', '.join(KINDS)}")
        if f["status"] != "planned":
            path = f.get("path")
            if not path:
                err(f"features.yaml: {f['id']} is marked {f['status']} but names no path to its code or design")
            elif not (root / path).exists():
                err(f"features.yaml: {f['id']} is marked {f['status']}, but its path {path} doesn't exist")
        fmap[f["id"]] = f
    for fid, n in feature_rows:
        if fid not in fmap:
            err(f"parts.yaml: row points at feature {fid}, which features.yaml doesn't have")
        elif fmap[fid]["mission"] != n:
            err(f"parts.yaml: mission {n} lists feature {fid}, which features.yaml puts in mission {fmap[fid]['mission']}")

    # the parts list names each mission the way its mission file does
    names = {m.get("mission"): m.get("name") for m in missions}
    for pm in parts_doc["missions"]:
        if pm.get("mission") in names and pm.get("name") != names[pm["mission"]]:
            err(f"parts.yaml: mission {pm['mission']} is called {pm.get('name')!r}, but its mission file calls it {names[pm['mission']]!r}")

    # every mission has exactly one mission file
    numbers = [m.get("mission") for m in missions]
    for n in range(1, MISSIONS + 1):
        if numbers.count(n) == 0:
            err(f"kit/missions: no file for mission {n}")
        elif numbers.count(n) > 1:
            err(f"kit/missions: mission {n} has {numbers.count(n)} files")
    for n in {f.get("mission") for f in features} | {m.get("mission") for m in parts_doc["missions"]} | set(numbers):
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= MISSIONS:
            err(f"mission {n!r} isn't a whole number from 1 to {MISSIONS}")

    # ranks: one rank per three missions, covering the whole year with no gaps or overlaps
    ranks_file = root / "kit" / "ranks.yaml"
    ranks = (yaml.safe_load(ranks_file.read_text()) or {}).get("ranks", []) if ranks_file.exists() else []
    covered = []
    for r in ranks:
        first, last = r.get("first"), r.get("last")
        if not (isinstance(first, int) and isinstance(last, int) and 1 <= first <= last <= MISSIONS):
            err(f"kit/ranks.yaml: {r.get('name')!r} needs first and last missions from 1 to {MISSIONS}")
            continue
        covered += range(first, last + 1)
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(r.get("color", ""))):
            err(f"kit/ranks.yaml: {r.get('name')!r} color should be a hex color like #1F6F8B")
    if ranks and sorted(covered) != list(range(1, MISSIONS + 1)):
        err(f"kit/ranks.yaml: the ranks should cover missions 1 to {MISSIONS} once each")

    # missions and guide steps
    tests = bench_tests(root)
    seen_steps = set()
    for m in missions:
        n, where = m["mission"], m["_file"]
        for fid in m.get("features", []):
            if fid not in fmap:
                err(f"{where}: lists feature {fid}, which features.yaml doesn't have")
            elif fmap[fid]["mission"] != n:
                err(f"{where}: lists {fid}, which features.yaml puts in mission {fmap[fid]['mission']}")
        mine = {fid for fid, f in fmap.items() if f["mission"] == n}
        for fid in mine - set(m.get("features", [])):
            err(f"{where}: features.yaml gives this mission {fid}, but the mission file doesn't list it")
        guide = m.get("guide") or {}
        if guide.get("status", "not-written") not in ("not-written", "draft", "ready"):
            err(f"{where}: guide status should be not-written, draft or ready")
        steps = guide.get("steps") or []
        if guide.get("status") in ("draft", "ready") and not steps:
            err(f"{where}: guide is marked {guide['status']} but has no steps")
        used = set()
        for st in steps:
            sid = st.get("id", "?")
            if sid in seen_steps:
                err(f"{where}: step id {sid} is used twice")
            seen_steps.add(sid)
            if not sid.startswith(f"m{n:02d}-s"):
                err(f"{where}: step id {sid} should start with m{n:02d}-s")
            for k in ("title", "who", "minutes", "text", "check"):
                if not st.get(k):
                    err(f"{where} {sid}: missing {k}")
            if st.get("who") and st["who"] not in WHO:
                err(f"{where} {sid}: who should be one of {', '.join(WHO)}")
            for pid in st.get("parts", []):
                if pid not in part_mission:
                    err(f"{where} {sid}: uses part {pid}, which parts.yaml doesn't have")
                elif part_mission[pid] > n:
                    err(f"{where} {sid}: uses {pid}, which doesn't arrive until mission {part_mission[pid]}")
                used.add(pid)
            for fid in st.get("features", []):
                if fid not in fmap:
                    err(f"{where} {sid}: mentions feature {fid}, which features.yaml doesn't have")
                elif fmap[fid]["status"] == "planned":
                    (err if guide.get("status") == "ready" else warn)(
                        f"{where} {sid}: the guide relies on {fid}, which is still planned")
            for t in st.get("bench", []):
                if t not in tests:
                    err(f"{where} {sid}: names bench test {t}, which pytest doesn't collect from bench/")
            if st.get("verify"):
                (err if guide.get("status") == "ready" else warn)(f"{where} {sid}: still to verify: {st['verify']}")
        if steps:
            box = {r["id"] for pm in parts_doc["missions"] if pm["mission"] == n for r in pm["rows"]
                   if "id" in r and r.get("kind") == "part"}
            for pid in sorted(box - used):
                err(f"{where}: part {pid} is in the box but no guide step uses it")

    # kit text is shown on the public pages: plain words only, never markup
    def strings(v):
        if isinstance(v, str):
            yield v
        elif isinstance(v, dict):
            for x in v.values():
                yield from strings(x)
        elif isinstance(v, list):
            for x in v:
                yield from strings(x)
    for m in missions:
        for text in strings({k: m.get(k) for k in ("name", "code", "page", "guide")}):
            if re.search(r"[<>`]|&\w+;|&#", text):
                err(f"{m['_file']}: page text has markup ({text[:40]!r}); the pages show kit text as written, so use plain words")

    counts = {"parts": len(part_mission), "features": len(fmap), "steps": len(seen_steps), "tests": len(tests),
              "built": sum(f["status"] != "planned" for f in fmap.values())}
    return errors, warnings, counts


def main() -> int:
    errors, warnings, c = run()
    for w in warnings:
        print("warning:", w)
    for e in errors:
        print("ERROR:", e)
    print(f"\n{len(errors)} errors, {len(warnings)} warnings. "
          f"{c['parts']} parts, {c['features']} features ({c['built']} built), {c['steps']} guide steps, "
          f"{c['tests']} bench tests.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
