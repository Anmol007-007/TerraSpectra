"""Generate release artifact manifest and SHA-256 checksums for TerraSpectra v1.0.0."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from terraspectra import __version__


def compute_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def generate_checksums(out_dir: Path | None = None) -> Path:
    """Write SHA256SUMS.txt and release_manifest.json for core release files."""
    target_dir = out_dir or Path("reports/release")
    target_dir.mkdir(parents=True, exist_ok=True)

    candidates = [
        Path("pyproject.toml"),
        Path("CHANGELOG.md"),
        Path("README.md"),
        Path("docs/MODEL_CARD.md"),
        Path("docs/RELEASE_NOTES_v1.0.0.md"),
        Path("docker-compose.yml"),
    ]
    lines: list[str] = []
    manifest: dict[str, str] = {}
    for p in candidates:
        if p.exists():
            digest = compute_sha256(p)
            lines.append(f"{digest}  {p.as_posix()}")
            manifest[p.as_posix()] = digest

    sums_path = target_dir / "SHA256SUMS.txt"
    sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (target_dir / "release_manifest.json").write_text(
        json.dumps({"version": __version__, "files": manifest}, indent=2),
        encoding="utf-8",
    )
    return sums_path


if __name__ == "__main__":
    out = generate_checksums()
    print(f"Wrote checksums to {out}")
