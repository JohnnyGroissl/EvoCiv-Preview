"""Record the actual embedded Python distributions, notice files, and Mach-O paths."""

import csv
import importlib.metadata
import json
from pathlib import Path
import sys

MACH_O = {
    b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf",
    b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca",
    b"\xca\xfe\xba\xbf", b"\xbf\xba\xfe\xca",
}


def is_mach_o(path):
    with path.open("rb") as stream:
        magic = stream.read(4)
        if magic == b"\xca\xfe\xba\xbe":
            # Java classes share the magic; a universal binary has few slices.
            return 0 < int.from_bytes(stream.read(4), "big") <= 16
        return magic in MACH_O


def is_notice(path):
    name = path.name.lower()
    return name.startswith(("license", "licence", "notice", "copying", "copyright")) and not name.endswith((".py", ".pyi"))


def remove_deleted_entry_points(site_packages):
    """Remove RECORD rows for staging-only script launchers removed from bin."""
    for record in sorted(site_packages.glob("*.dist-info/RECORD")):
        with record.open(newline="") as stream:
            entries = list(csv.reader(stream))
        retained = [row for row in entries if not (
            row[0].startswith("../../../bin/") and not (site_packages / row[0]).exists()
        )]
        if retained != entries:
            with record.open("w", newline="") as stream:
                csv.writer(stream).writerows(retained)


def main(app, inventory_path, native_path):
    resources = app / "Contents/Resources"
    python = resources / "python"
    site_packages = python / "lib/python3.11/site-packages"
    remove_deleted_entry_points(site_packages)
    packages = sorted(
        importlib.metadata.distributions(path=[str(site_packages)]),
        key=lambda dist: dist.metadata["Name"].lower(),
    )
    files = sorted(p for p in python.rglob("*") if not p.is_symlink() and p.is_file())
    native = [p.relative_to(app).as_posix() for p in files if is_mach_o(p)]
    inventory = {
        "python": sys.version.split()[0],
        "distributions": [
            {
                "name": dist.metadata["Name"],
                "version": dist.version,
                "license_expression": dist.metadata.get("License-Expression"),
                "license_classifiers": [
                    v for v in dist.metadata.get_all("Classifier", []) if v.startswith("License ::")
                ],
                "notice_files": [
                    str(dist.locate_file(p).resolve().relative_to(resources.resolve()))
                    for p in (dist.files or ()) if is_notice(p) and dist.locate_file(p).is_file()
                ],
            }
            for dist in packages
        ],
        "notice_files": [p.relative_to(resources).as_posix() for p in files if is_notice(p)],
        "embedded_mach_o": native,
    }
    inventory_path.write_text(json.dumps(inventory, indent=2) + "\n")
    native_path.write_text("".join(f"{path}\n" for path in native))


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[1:]))
