import json
from pathlib import Path
import subprocess
import zipfile

import pytest

from robonav import __version__
from robonav.__main__ import main
from scripts.release import build, verify, MANIFEST, zip_entry
from scripts.audit_documentation import audit


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.DEVNULL)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "robonav").mkdir()
    (root / "robonav/__init__.py").write_text('__version__ = "1.0.0"\n')
    (root / "README.md").write_text("Verified sample\n")
    git(root, "init")
    git(root, "add", ".")
    git(root, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "source")
    return root


def test_release_round_trip_and_reproducibility(repo, tmp_path):
    (repo / "untracked-secret.txt").write_text("not in commit")
    (repo / "README.md").write_text("uncommitted edit")
    a = build(repo, tmp_path / "one")
    b = build(repo, tmp_path / "two")
    assert a.read_bytes() == b.read_bytes()
    assert (a.parent / MANIFEST).read_bytes() == (b.parent / MANIFEST).read_bytes()
    out = tmp_path / "extract"
    manifest = verify(a, a.with_name(a.name + ".sha256"),
                      expected_commit=git(repo, "rev-parse", "HEAD").decode().strip(), extract=out)
    assert len(manifest["files"]) == 2
    assert (out / "README.md").read_text() == "Verified sample\n"
    assert not (out / "untracked-secret.txt").exists()


def rewrite_archive(source, destination, mutate):
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(destination, "w") as revised:
        for info in original.infolist():
            revised.writestr(info, mutate(info.filename, original.read(info)))
    return destination


def test_checksum_and_manifest_detect_changes(repo, tmp_path):
    good = build(repo, tmp_path / "one")
    bad = rewrite_archive(good, tmp_path / "bad.zip",
                          lambda name, data: b"altered" if name == "README.md" else data)
    with pytest.raises(ValueError, match="checksum"):
        verify(bad, good.with_name(good.name + ".sha256"))
    with pytest.raises(ValueError, match="File manifest mismatch"):
        verify(bad)
    with pytest.raises(ValueError, match="commit mismatch"):
        verify(good, expected_commit="0" * 40)


def test_manifest_missing_file_rejected(repo, tmp_path):
    good = build(repo, tmp_path / "one")

    def mutate(name, data):
        if name == MANIFEST:
            m = json.loads(data)
            m["files"].pop()
            return json.dumps(m).encode()
        return data

    bad = rewrite_archive(good, tmp_path / "bad.zip", mutate)
    with pytest.raises(ValueError, match="file set"):
        verify(bad)


def test_archive_traversal_rejected_before_extraction(repo, tmp_path):
    good = build(repo, tmp_path / "one")
    with zipfile.ZipFile(good, "a") as z:
        z.writestr(zip_entry("../escape", 0o100644), b"bad")
    dest = tmp_path / "unpack"
    with pytest.raises(ValueError, match="Unsafe archive path"):
        verify(good, extract=dest)
    assert not dest.exists()
    assert not (tmp_path / "escape").exists()


def test_committed_symlink_rejected(repo, tmp_path):
    (repo / "link").symlink_to("README.md")
    git(repo, "add", "link")
    git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "link")
    with pytest.raises(ValueError, match="Unsupported committed entry"):
        build(repo, tmp_path / "output")


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0
    assert capsys.readouterr().out.strip() == f"RoboNav-Sim {__version__}"


def test_documentation_audit(tmp_path):
    docs = tmp_path / "docs/media"
    docs.mkdir(parents=True)
    (tmp_path / "README.md").write_text("[example](docs/media/sample.json)\n")
    (docs / "sample.json").write_text('{"valid":true}')
    assert audit(tmp_path) == {"local_links": 1, "media": {"csv": 0, "json": 1, "mp4": 0, "png": 0}, "status": "passed"}
    (tmp_path / "README.md").write_text("[missing](docs/media/absent.json)\n")
    with pytest.raises(ValueError, match="Broken"):
        audit(tmp_path)
