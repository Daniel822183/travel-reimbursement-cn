"""Package only the explicit public file list. No git history, private claims, or system metadata."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent.parent
NAME = "travel-reimbursement-cn"
SKILL = Path("skills") / NAME
FILES = (
    "SKILL.md", "agents/openai.yaml", "assets/example.json", "assets/reimbursement.html",
    "references/fields.md", "references/run.md", "scripts/claim.py", "scripts/documents.py",
    "scripts/form.py", "scripts/requirements.txt",
)
REPO = ("README.md", "LICENSE", ".gitignore", "docs/preview.png",
        "tests/test_claim.py", "tests/test_packet.py", "tests/test_page.js",
        "tools/package.py", "portable/通用提示词.txt")


def archive(target, files):
    with ZipFile(target, "w") as z:
        for src, dst in files:
            path = ROOT / src
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT) or not path.is_file():
                raise ValueError(f"Missing or unexpected file {src}")
            info = ZipInfo(dst, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, path.read_bytes())
    with ZipFile(target) as z:
        if z.testzip() is not None or len(z.infolist()) != len(files):
            raise ValueError("Failed archive verification")
    return sha256(target.read_bytes()).hexdigest() + "  " + target.name


def main():
    dest = ROOT / "dist"
    dest.mkdir(exist_ok=True)
    skill = [(SKILL / f, f) for f in FILES] + [(Path("LICENSE"), "LICENSE")]
    sources = [Path(f) for f in REPO] + [SKILL / f for f in FILES]
    package = dest / (NAME + ".zip")
    checksum = archive(package, skill)
    embedded = Path("portable") / package.name
    (ROOT / embedded).write_bytes(package.read_bytes())
    sources.append(embedded)
    manifest = [
        checksum,
        archive(dest / (NAME + "-source.zip"), [(s, NAME + "/" + s.as_posix()) for s in sources]),
    ]
    (dest / "SHA256SUMS").write_text("\n".join(manifest) + "\n", encoding="ascii")
    print("\n".join(manifest))


if __name__ == "__main__":
    main()
