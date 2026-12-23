"""Connect Vilnius to one checkout of the public engine and check its source links."""

import argparse
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / ".tyaicoon"
LOCK = ROOT / "tyaicoon.lock"
URL = "https://github.com/shalenchanka/Tyaicoon.git"


def git(folder, *args):
    return subprocess.check_output(["git", "-C", folder, *args], text=True).strip()


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def shared_paths(rules, sources, development):
    # Keep the published engine pin independent of the additional modules in the paired viewer.
    start = next(i for i, line in enumerate(rules) if line.startswith("# Tyaicoon links ("))
    paths = rules[start + 1 : rules.index("# End Tyaicoon links")]
    if development and "game/src/contemporary.js" in sources:
        first = rules.index("# Development viewer links")
        paths += rules[first + 1 : rules.index("# End development viewer links")]
    require(paths and len(paths) == len(set(paths)), "Expected a unique list of local Tyaicoon links")
    shared = {path.removeprefix("/") for path in paths}
    for name in sources:
        if name != "game/src/city-settings.js":
            require(name in shared, f"Add /{name} to the Tyaicoon links in .gitignore")
    return shared


def materialize(source, development=False):
    rules = (ROOT / ".gitignore").read_text().splitlines()
    sources = git(source, "ls-files", "game/src").splitlines()
    shared = shared_paths(rules, sources, development)
    local = set((ROOT / "scripts/city-adapters.txt").read_text().splitlines())
    for name in git(source, "ls-files", "harness").splitlines():
        if (ROOT / name).exists() and name not in local:
            require(name in shared, f"Review the local override of {name} before updating Tyaicoon")
    pending = []
    for name in sorted(shared):
        require(
            name.startswith(("game/", "tests/", "harness/")) and ".." not in Path(name).parts,
            f"Invalid link path {name}",
        )
        target = "game/scripts/build-ad-creatives.mjs" if name == "game/scripts/render-posters.mjs" else name
        link = ROOT / name
        expected = source / target
        require(link.parent.resolve().is_relative_to(ROOT), f"Invalid parent for {name}")
        require(
            expected.is_file() and expected.resolve().is_relative_to(source),
            f"Missing or invalid Tyaicoon source {target}",
        )
        relative = os.path.relpath(CORE / target, link.parent)
        if os.path.lexists(link):
            require(
                link.is_symlink() and os.readlink(link) == relative,
                f"Refusing to overwrite {name}. See docs/SHARED-CORE.md.",
            )
        else:
            pending.append((link, relative))
    if not os.path.lexists(CORE):
        CORE.symlink_to(os.path.relpath(source, ROOT), target_is_directory=True)
    for link, relative in pending:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(relative)
    print(f"Verified {len(shared)} shared paths against {source}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--source", type=Path, help="Local Tyaicoon checkout to link on first setup")
    source.add_argument("--fetch", action="store_true", help="Fetch the pinned commit for a clean build")
    parser.add_argument(
        "--pin", action="store_true", help="Record a clean, published checkout as the new pin"
    )
    parser.add_argument(
        "--dev", action="store_true", help="Check links while testing uncommitted upstream edits"
    )
    args = parser.parse_args()
    require(not (args.dev and (args.fetch or args.pin)), "Use --dev only for a local development check")
    require(not (args.fetch and args.pin), "Fetch and pin are separate operations")
    revision = LOCK.read_text().strip()
    require(re.fullmatch(r"[a-f0-9]{40}", revision), "Invalid tyaicoon.lock")
    if args.fetch and not os.path.lexists(CORE):
        with TemporaryDirectory(dir=ROOT) as folder:
            checkout = Path(folder) / "core"
            git(ROOT, "init", "--quiet", str(checkout))
            git(checkout, "remote", "add", "origin", URL)
            git(checkout, "fetch", "--quiet", "--depth=1", "--no-tags", "origin", revision)
            git(checkout, "checkout", "--quiet", "--detach", revision)
            checkout.rename(CORE)
    if os.path.lexists(CORE):
        source = CORE.resolve()
        require(not args.source or source == args.source.resolve(), "Existing .tyaicoon points elsewhere")
    else:
        source = (args.source or ROOT.parent / "Tyaicoon").expanduser().resolve()
    require(
        (source / ".git").exists() and (source / "city").is_file(),
        "Provide --source /path/to/Tyaicoon or --fetch for an isolated build",
    )
    head = git(source, "rev-parse", "HEAD")
    if not args.dev:
        require(not git(source, "status", "--porcelain"), "Commit shared changes first or test with --dev")
        if args.pin:
            published = git(source, "ls-remote", URL, "refs/heads/main").split()[0]
            require(published == head, "Publish and verify Tyaicoon main before updating the city pin")
        else:
            require(
                head == revision, f"Tyaicoon is at {head}. The city pins {revision}. See docs/SHARED-CORE.md."
            )
    materialize(source, development=args.dev)
    if args.pin and head != revision:
        LOCK.write_text(head + "\n")
    print(f"Tyaicoon {head}" + (" (development)" if args.dev else ""))


if __name__ == "__main__":
    main()
