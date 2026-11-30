"""Portable data-only draft packages. Never extract, execute, or register files."""
import hashlib
import io
import json
import stat
import zipfile
from pathlib import Path
from .integration_manifest import validate_manifest, loads_manifest, MAX_BYTES
from .integration_compatibility import assess_compatibility

PACKAGE_VERSION = 1
MAX_ARCHIVE_BYTES = 1048576
FILES = ("manifest.json", "package_info.json", "validation.json", "README.md")
ALL_FILES = frozenset((*FILES, "checksums.json"))
README = ("# Integration draft\n\nData-only generic catalogue configuration for local review. "
          "No executable code or extracted records. Offline validation is a producer claim, "
          "not proof of consumer compatibility, authorship or runtime safety. "
          "Do not execute or register without independent review.\n")

def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")

def _hash(value):
    return hashlib.sha256(value).hexdigest()

def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def _read_json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)

def build_package(manifest, report, *, provenance_matches=False):
    """Recompute assessment; no raw report or extracted data enters the archive."""
    data = validate_manifest(manifest)
    result = assess_compatibility(data, report, provenance_matches=provenance_matches)
    if not result["draft_ready"]:
        raise ValueError("Draft not ready; resolve errors and unchecked results before export.")
    # Fixed allowlist of aggregate evidence, not arbitrary diagnostics or scraped text.
    summary = {"draft_ready": True, "counts": result["counts"],
               "checks": [{"name": c["name"], "status": c["status"]} for c in result["checks"]]}
    files = {"manifest.json": _json(data),
             "package_info.json": _json({"package_version": PACKAGE_VERSION, "kind": "integration_draft",
                                        "target": data["target"], "schema_version": data["schema_version"]}),
             "validation.json": _json(summary), "README.md": README.encode("utf-8")}
    files["checksums.json"] = _json({name: _hash(raw) for name, raw in files.items()})
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
        for name in (*FILES, "checksums.json"):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, files[name])
    raw = stream.getvalue()
    inspect_package(raw)
    return raw

def inspect_package(raw):
    """Read bounded exact entries into memory. Integrity is not authenticity."""
    if not isinstance(raw, bytes) or len(raw) > MAX_ARCHIVE_BYTES:
        raise ValueError("Invalid package size")
    try:
        with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
            infos = archive.infolist()
            if len(infos) != len(ALL_FILES) or {i.filename for i in infos} != ALL_FILES:
                raise ValueError("Unexpected, missing or duplicate archive members")
            if sum(i.file_size for i in infos) > MAX_ARCHIVE_BYTES:
                raise ValueError("Uncompressed package too large")
            files = {}
            for i in infos:
                mode = (i.external_attr >> 16) & 0xffff
                limit = MAX_BYTES if i.filename == "manifest.json" else 16384
                if (i.file_size > limit or i.flag_bits & 1 or i.is_dir()
                    or stat.S_IFMT(mode) not in (0, stat.S_IFREG)
                    or i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                    raise ValueError("Unsupported archive member")
                with archive.open(i) as member:
                    content = member.read(limit + 1)
                if len(content) != i.file_size or len(content) > limit:
                    raise ValueError("Invalid member size")
                files[i.filename] = content
        hashes = _read_json(files["checksums.json"])
        if hashes != {name: _hash(files[name]) for name in FILES}:
            raise ValueError("Package checksum mismatch")
        data = loads_manifest(files["manifest.json"].decode("utf-8"))
        info = _read_json(files["package_info.json"])
        if (not isinstance(info, dict) or type(info.get("package_version")) is not int
            or type(info.get("schema_version")) is not int
            or info != {"package_version": PACKAGE_VERSION, "kind": "integration_draft",
                        "target": data["target"], "schema_version": data["schema_version"]}):
            raise ValueError("Unsupported package metadata")
        if files["README.md"] != README.encode("utf-8"):
            raise ValueError("Unexpected package documentation")
        summary = _read_json(files["validation.json"])
        if not isinstance(summary, dict) or set(summary) != {"draft_ready", "counts", "checks"} or summary["draft_ready"] is not True:
            raise ValueError("Invalid validation summary")
        checks = summary["checks"]
        expected_names = ("Manifest configuration", "CSS selector syntax", "Root field mapping",
                          "Stage mapping coverage", "Result provenance", "Mapped results and relationships",
                          "Required root values", "Stage result coverage", "Mapped URL syntax", "Mapped value coverage")
        if (not isinstance(checks, list) or len(checks) != len(expected_names)
            or any(not isinstance(c, dict) or set(c) != {"name", "status"}
                   or c["name"] != name or c["status"] not in ("passed", "warning")
                   or (c["status"] == "warning" and name not in ("Stage mapping coverage", "Mapped value coverage"))
                   for c, name in zip(checks, expected_names))):
            raise ValueError("Invalid validation checks")
        counts = {status: sum(c["status"] == status for c in checks)
                  for status in ("passed", "warning", "error", "not_checked")}
        if (not isinstance(summary["counts"], dict)
            or any(type(v) is not int for v in summary["counts"].values()) or summary["counts"] != counts):
            raise ValueError("Invalid validation counts")
        # Independently check static criteria; never trust packaged runtime claims.
        static = assess_compatibility(data)
        if static["counts"]["error"]:
            raise ValueError("Package configuration fails static compatibility")
        return {"manifest": data, "package_info": info, "producer_validation": summary,
                "files": list((*FILES, "checksums.json")), "integrity": "verified",
                "authenticity": "not_verified", "consumer_compatibility": "not_checked"}
    except (zipfile.BadZipFile, UnicodeError, RuntimeError, NotImplementedError, RecursionError,
            TypeError, OverflowError, OSError, EOFError) as exc:
        raise ValueError("Invalid integration package") from exc

def read_package(path):
    with Path(path).open("rb") as stream:
        return inspect_package(stream.read(MAX_ARCHIVE_BYTES + 1))
