"""スキル本体と補足を合成し、検証済みの配置を公開する。"""

import argparse
import fcntl
import hashlib
import os
import re
import shutil
import tempfile
from pathlib import Path


def files(root: Path) -> list[Path]:
    """通常ファイルを相対パス順に返す。"""
    result = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(
                f"スキル内の通常ファイルまたはディレクトリが必要です: {path}"
            )
        if path.is_file():
            result.append(path.relative_to(root))
    return result


def install_skill(source: Path, target: Path) -> None:
    if target.exists():
        raise ValueError(f"同名のスキルがあります: {target.name}")
    entries = files(source)
    if Path("SKILL.md") not in entries:
        raise ValueError(f"SKILL.md がありません: {source}")
    for entry in entries:
        destination = target / entry
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / entry, destination)


def install_supplements(overlay: Path, target: Path) -> None:
    for skill in sorted(overlay.iterdir()):
        if skill.is_symlink() or not skill.is_dir():
            raise ValueError(f"スキルのディレクトリが必要です: {skill}")
        destination = target / skill.name
        entries = files(skill)
        if Path("SKILL.md") in entries:
            install_skill(skill, destination)
            continue
        if not (destination / "SKILL.md").is_file():
            raise ValueError(f"補足に対応するスキルがありません: {skill.name}")
        for entry in entries:
            path = destination / entry
            if (
                len(entry.parts) != 2
                or entry.parent != Path("references")
                or not re.fullmatch(r"private-.+\.md", entry.name)
                or path.exists()
            ):
                raise ValueError(
                    f"補足の配置先が重複しているか、形式が異なります: {skill / entry}"
                )
            path.parent.mkdir(exist_ok=True)
            shutil.copy2(skill / entry, path)


def fingerprint(root: Path) -> str:
    digest = hashlib.sha256()
    for entry in files(root):
        path = root / entry
        digest.update(os.fsencode(entry) + b"\0")
        digest.update((path.stat().st_mode & 0o777).to_bytes(2, "big"))
        with path.open("rb") as source:
            digest.update(hashlib.file_digest(source, "sha256").digest())
    return digest.hexdigest()


def publish(output: Path, sources: list[Path], overlay: Path | None) -> None:
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (output / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(dir=output, prefix=".compose-") as work:
            staging = Path(work) / "skills"
            staging.mkdir()
            for root in sources:
                skills = sorted(root.glob("*/SKILL.md"))
                if not skills:
                    raise ValueError(f"スキルがありません: {root}")
                for skill in skills:
                    if skill.parent.is_symlink():
                        raise ValueError(
                            f"スキルのディレクトリがリンクです: {skill.parent}"
                        )
                    install_skill(skill.parent, staging / skill.parent.name)
            if overlay is not None:
                install_supplements(overlay, staging)

            digest = fingerprint(staging)
            release = output / digest
            if release.exists():
                if release.is_symlink() or fingerprint(release) != digest:
                    raise ValueError(f"生成済みのスキルに変更があります: {release}")
            else:
                staging.rename(release)
            current = output / "current"
            if current.is_symlink() and current.readlink() == Path(digest):
                return
            next_link = Path(work) / "current"
            next_link.symlink_to(digest, target_is_directory=True)
            next_link.replace(current)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--overlay", type=Path)
    parser.add_argument("sources", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        publish(args.output, args.sources, args.overlay)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
