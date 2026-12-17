"""Build and verify a deterministic source release from committed Git objects."""
import argparse
import ast
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import zipfile

MANIFEST = "RELEASE-MANIFEST.json"
VERSION_RE = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
SHA_RE = re.compile(r"[0-9a-f]{40}")
MAX_BYTES = 64 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def valid_path(name):
    path = PurePosixPath(name)
    if (not name or name != path.as_posix() or path.is_absolute()
            or any(p in (".", "..", ".git", "__pycache__") for p in path.parts)
            or "\\" in name or ":" in name or any(ord(c) < 32 for c in name)):
        raise ValueError(f"Unsafe archive path: {name!r}")
    return name


def version_from(data):
    for node in ast.parse(data).body:
        if isinstance(node, ast.Assign) and any(
                isinstance(n, ast.Name) and n.id == "__version__" for n in node.targets):
            value = ast.literal_eval(node.value)
            if isinstance(value, str) and VERSION_RE.fullmatch(value):
                return value
    raise ValueError("Missing semantic version in robonav/__init__.py")


def committed_files(root):
    commit = git(root, "rev-parse", "HEAD").decode().strip()
    if not SHA_RE.fullmatch(commit):
        raise ValueError("Expected a full Git commit SHA")
    files = {}
    total = 0
    for row in git(root, "ls-tree", "-rz", "--full-tree", commit).split(b"\0"):
        if not row:
            continue
        header, raw_path = row.split(b"\t", 1)
        mode, kind, sha = header.decode("ascii").split()
        name = valid_path(raw_path.decode("utf-8"))
        if kind != "blob" or mode not in ("100644", "100755") or name == MANIFEST:
            raise ValueError(f"Unsupported committed entry: {name}")
        size = int(git(root, "cat-file", "-s", sha))
        total += size
        if total > MAX_BYTES:
            raise ValueError("Source archive exceeds size limit")
        data = git(root, "cat-file", "blob", sha)
        if len(data) != size:
            raise ValueError(f"Git object size mismatch: {name}")
        files[name] = (int(mode, 8), data)
    return commit, files


def zip_entry(name, mode):
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = mode << 16
    info.compress_type = zipfile.ZIP_STORED
    return info


def build(root, destination):
    commit, files = committed_files(root)
    version = version_from(files["robonav/__init__.py"][1])
    manifest = {
        "schema_version": 1, "project": "RoboNav-Sim", "version": version,
        "commit": commit,
        "files": [{"path": name, "mode": f"{mode:o}", "bytes": len(data),
                   "sha256": digest(data)}
                  for name, (mode, data) in sorted(files.items())],
    }
    payload = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    dest = Path(destination)
    dest.mkdir(parents=True, exist_ok=False)
    archive = dest / f"robonav-sim-v{version}.zip"
    with zipfile.ZipFile(archive, "w") as out:
        for name, (mode, data) in sorted(files.items()):
            out.writestr(zip_entry(name, mode), data)
        out.writestr(zip_entry(MANIFEST, 0o100644), payload)
    (dest / MANIFEST).write_bytes(payload)
    (dest / (archive.name + ".sha256")).write_text(
        f"{digest(archive.read_bytes())}  {archive.name}\n", encoding="ascii")
    return archive


def verify(archive, checksum=None, *, expected_commit=None, extract=None):
    archive = Path(archive)
    if archive.stat().st_size > MAX_BYTES + 2 * 1024 * 1024:
        raise ValueError("Archive too large")
    if checksum is not None:
        expected = Path(checksum).read_text(encoding="ascii").strip().split()
        if expected != [digest(archive.read_bytes()), archive.name]:
            raise ValueError("Archive checksum mismatch")
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        names = [valid_path(i.filename) for i in infos]
        if len(names) != len(set(names)) or MANIFEST not in names:
            raise ValueError("Duplicate entries or missing manifest")
        if sum(i.file_size for i in infos) > MAX_BYTES + 2 * 1024 * 1024:
            raise ValueError("Uncompressed archive too large")
        for info in infos:
            if not stat.S_ISREG(info.external_attr >> 16):
                raise ValueError(f"Non-regular ZIP entry: {info.filename}")
        manifest = json.loads(z.read(MANIFEST))
        if (manifest.get("schema_version") != 1 or manifest.get("project") != "RoboNav-Sim"
                or not VERSION_RE.fullmatch(manifest["version"])
                or not SHA_RE.fullmatch(manifest["commit"])):
            raise ValueError("Invalid release manifest")
        if expected_commit and manifest["commit"] != expected_commit:
            raise ValueError("Release commit mismatch")
        records = manifest["files"]
        paths = [valid_path(record["path"]) for record in records]
        if len(paths) != len(set(paths)) or set(paths) != set(names) - {MANIFEST}:
            raise ValueError("Manifest file set mismatch")
        for record in records:
            info = z.getinfo(record["path"])
            contents = z.read(info)
            if (record["mode"] not in ("100644", "100755")
                    or int(record["mode"], 8) != info.external_attr >> 16
                    or record["bytes"] != len(contents)
                    or record["sha256"] != digest(contents)):
                raise ValueError(f"File manifest mismatch: {record['path']}")
        if version_from(z.read("robonav/__init__.py")) != manifest["version"]:
            raise ValueError("Source version mismatch")
        # Reject path-prefix conflicts before ever writing an extracted file.
        if any(str(parent) in names for name in names
               for parent in PurePosixPath(name).parents if str(parent) != "."):
            raise ValueError("Archive path prefix conflict")
        if extract is not None:
            dest = Path(extract)
            dest.mkdir(parents=True, exist_ok=False)
            for info in infos:
                target = dest / info.filename
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(info))
                target.chmod((info.external_attr >> 16) & 0o777)
        return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--root", default=".")
    b.add_argument("--output", required=True)
    v = sub.add_parser("verify")
    v.add_argument("archive")
    v.add_argument("--checksum", required=True)
    v.add_argument("--expected-commit")
    v.add_argument("--extract")
    args = parser.parse_args()
    if args.command == "build":
        print(build(args.root, args.output))
    else:
        manifest = verify(args.archive, args.checksum,
                          expected_commit=args.expected_commit, extract=args.extract)
        print(f"Verified {manifest['version']} at {manifest['commit']}: {len(manifest['files'])} committed files")


if __name__ == "__main__":
    main()
