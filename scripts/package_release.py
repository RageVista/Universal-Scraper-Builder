"""Create a local, unsigned Windows release candidate from an existing build."""
import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from universal_scraper_builder.version import version_line, version_string

REQUIRED = {"UniversalScraperBuilder.exe", "QtWebEngineProcess.exe",
            "selenium-manager.exe", "qwindows.dll", "qtwebengine_resources.pak", "icudtl.dat"}

def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def bundle_files(bundle):
    files = []
    for path in sorted(bundle.rglob("*")):
        if path.is_symlink():
            raise ValueError("Symlink in bundle: " + str(path))
        if path.is_file():
            if path.suffix.lower() in {".sqlite3", ".log", ".db", ".sqlite"} or path.name.lower() == "preferences.json" or "workflow_templates" in path.parts:
                raise ValueError("Unexpected user data in bundle: " + str(path))
            files.append(path)
    if not (bundle / "UniversalScraperBuilder.exe").is_file():
        raise ValueError("Root executable missing")
    missing = REQUIRED - {p.name for p in files}
    if missing:
        raise ValueError("Missing components: " + ", ".join(sorted(missing)))
    return files

def create_package(bundle, output, source_revision):
    bundle, output = bundle.resolve(), output.resolve()
    if output == bundle or bundle in output.parents:
        raise ValueError("Output must be outside bundle")
    files = bundle_files(bundle)
    name = "UniversalScraperBuilder-" + version_string() + "-windows-x64"
    output.mkdir(parents=True, exist_ok=True)
    archive = output / (name + ".zip")
    checksum = output / (name + ".zip.sha256")
    if archive.exists() or checksum.exists():
        raise FileExistsError("Release files already exist; choose a new output directory")
    with tempfile.TemporaryDirectory(dir=output) as work:
        temp = Path(work) / archive.name
        entries = [{"path": p.relative_to(bundle).as_posix(), "bytes": p.stat().st_size,
                    "sha256": sha256(p)} for p in files]
        manifest = {"version": version_string(), "source_revision": source_revision,
                    "platform": "windows-x64", "signed": False, "files": entries}
        with ZipFile(temp, "w", compression=ZIP_DEFLATED, compresslevel=6) as z:
            for p in files:
                z.write(p, "UniversalScraperBuilder/" + p.relative_to(bundle).as_posix())
            z.write(ROOT / "docs/windows-user-guide.md", "UniversalScraperBuilder/USER-GUIDE.md")
            z.writestr("UniversalScraperBuilder/BUILD-MANIFEST.json", json.dumps(manifest, indent=2))
        with ZipFile(temp) as z:
            if z.testzip() is not None:
                raise ValueError("ZIP integrity check failed")
            for entry in entries:
                with z.open("UniversalScraperBuilder/" + entry["path"]) as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != entry["sha256"]:
                        raise ValueError("Bundle changed while packaging")
        digest = sha256(temp)
        # Exclusive output creation; never overwrite an earlier candidate.
        try:
            with archive.open("xb") as target, temp.open("rb") as source:
                import shutil
                shutil.copyfileobj(source, target)
        except FileExistsError:
            raise
        except Exception:
            archive.unlink(missing_ok=True)
            raise
        try:
            with checksum.open("x", encoding="ascii") as stream:
                stream.write(digest + "  " + archive.name + "\n")
        except Exception:
            archive.unlink(missing_ok=True)
            raise
    return archive, checksum

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=ROOT/"dist/UniversalScraperBuilder")
    parser.add_argument("--output", type=Path, default=ROOT/"release-output")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Run packaging on the Windows build machine")
    revision = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    if subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip():
        parser.error("Working tree must be clean")
    result = subprocess.run([str((args.bundle/"UniversalScraperBuilder.exe").resolve()),"--version"],
                            capture_output=True,text=True,timeout=30,check=True)
    if result.stdout.strip() != version_line():
        parser.error("Rebuild executable: version mismatch")
    archive, checksum = create_package(args.bundle,args.output,revision)
    print(archive)
    print(checksum)
    print("Local unsigned release candidate; validate extracted ZIP before publication.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
