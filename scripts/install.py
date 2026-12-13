"""Link one checkout into compatible user skill directories on macOS or Linux."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
NAME = "football-highlights"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=["all", "codex", "claude", "opencode"], nargs="?", default="all")
    parser.add_argument("--remove", action="store_true", help="unlink only links pointing to this checkout")
    parser.add_argument("--dry-run", action="store_true", help="show the plan without changing files")
    args = parser.parse_args()
    if not (ROOT / "SKILL.md").is_file():
        sys.exit(f"Missing SKILL.md in {ROOT}")
    # OpenCode discovers .agents and .claude. Do not register a third copy.
    folders = {"codex": [".agents"], "opencode": [".agents"], "claude": [".claude"],
               "all": [".agents", ".claude"]}[args.client]
    links = [Path.home() / folder / "skills" / NAME for folder in folders]
    plan = []
    for dest in links:
        ours = dest.is_symlink() and dest.resolve(strict=False) == ROOT
        if args.remove:
            if ours:
                plan.append(dest)
            else:
                print(f"Unchanged: {dest}")
        elif ours or (dest.exists() and dest.samefile(ROOT)):
            print(f"Already installed: {dest}")
        elif dest.is_symlink() or dest.exists():
            sys.exit(f"Refusing to overwrite {dest}. Inspect the existing installation first.")
        else:
            plan.append(dest)
    for dest in plan:
        print(f"{'Unlink' if args.remove else 'Link'} {dest} -> {ROOT}")
        if args.dry_run:
            continue
        if args.remove:
            if dest.is_symlink() and dest.resolve(strict=False) == ROOT:
                dest.unlink()
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.symlink_to(ROOT, target_is_directory=True)


if __name__ == "__main__":
    main()
