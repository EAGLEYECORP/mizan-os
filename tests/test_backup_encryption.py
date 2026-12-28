import os
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def run(cmd, *, env, cwd=ROOT, check=True):
    res = subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
    )
    if check and res.returncode != 0:
        raise AssertionError(
            f"command failed: {cmd}\nrc={res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )
    return res


def make_sqlite_db(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Use sqlite3 CLI to avoid depending on python sqlite module availability details.
    run(["sqlite3", str(path), "create table t(x text); insert into t values('hello');"], env=os.environ.copy())


def base_env(tmp_path: Path):
    env = os.environ.copy()
    env["MIZAN_DB_URL"] = f"sqlite+pysqlite:///{tmp_path/'mizan.db'}"
    env["MIZAN_UPLOAD_DIR"] = str(tmp_path / "uploads")
    env["MIZAN_AUDIT_ANCHOR"] = str(tmp_path / "audit-anchor.json")
    (tmp_path / "uploads").mkdir(parents=True, exist_ok=True)
    (tmp_path / "uploads" / "evidence.txt").write_text("evidence", encoding="utf-8")
    (tmp_path / "audit-anchor.json").write_text('{"anchor":"ok"}', encoding="utf-8")
    make_sqlite_db(tmp_path / "mizan.db")
    return env


def test_encrypted_backup_restore_roundtrip(tmp_path: Path):
    env = base_env(tmp_path)
    key = tmp_path / "backup.key"
    key.write_bytes(b"super-secret-key-material")
    env["MIZAN_BACKUP_ENCRYPTION"] = "required"
    env["MIZAN_BACKUP_KEY_FILE"] = str(key)

    backups = tmp_path / "backups"
    res = run(["bash", "scripts/backup.sh", str(backups)], env=env)
    out = res.stdout.strip()
    assert "BACKUP_ENCRYPTED" in out
    # plaintext dir should be removed
    assert not list(backups.glob("mizan-*/"))
    bins = list(backups.glob("mizan-*.bin"))
    macs = list(backups.glob("mizan-*.bin.mac"))
    metas = list(backups.glob("mizan-*.BACKUP_META"))
    assert len(bins) == 1
    assert len(macs) == 1
    assert len(metas) == 1
    meta_text = metas[0].read_text(encoding="utf-8")
    assert "PLAINTEXT_DIR=" in meta_text
    assert "CIPHERTEXT_SHA256=" in meta_text
    # key must not be written into backup artifacts
    for p in [bins[0], macs[0], metas[0]]:
        data = p.read_bytes()
        assert b"super-secret-key-material" not in data

    # restore with correct key
    target = tmp_path / "restored.sqlite"
    env_restore = env.copy()
    env_restore["MIZAN_UPLOAD_DIR"] = str(tmp_path / "restored-uploads")
    res2 = run(["bash", "scripts/restore.sh", str(bins[0]), str(target)], env=env_restore)
    assert "RESTORE_OK" in res2.stdout
    assert target.exists()
    # integrity check on restored db
    chk = run(["sqlite3", str(target), "PRAGMA integrity_check;"], env=env)
    assert chk.stdout.strip() == "ok"
    # data survived
    data = run(["sqlite3", str(target), "select x from t;"], env=env)
    assert data.stdout.strip() == "hello"
    assert (tmp_path / "restored-uploads" / "evidence.txt").read_text(encoding="utf-8") == "evidence"


def test_encrypted_restore_wrong_key_fails_no_db(tmp_path: Path):
    env = base_env(tmp_path)
    key = tmp_path / "backup.key"
    key.write_bytes(b"correct-key")
    env["MIZAN_BACKUP_ENCRYPTION"] = "required"
    env["MIZAN_BACKUP_KEY_FILE"] = str(key)
    backups = tmp_path / "backups"
    run(["bash", "scripts/backup.sh", str(backups)], env=env)
    ciph = next(backups.glob("mizan-*.bin"))

    wrong = tmp_path / "wrong.key"
    wrong.write_bytes(b"wrong-key")
    target = tmp_path / "should-not-exist.sqlite"
    env_restore = env.copy()
    env_restore["MIZAN_BACKUP_KEY_FILE"] = str(wrong)
    res = run(["bash", "scripts/restore.sh", str(ciph), str(target)], env=env_restore, check=False)
    assert res.returncode != 0
    assert not target.exists()
    # no secret leakage
    combined = (res.stdout + res.stderr)
    assert "correct-key" not in combined
    assert "wrong-key" not in combined


def test_required_encryption_missing_key_fails_closed(tmp_path: Path):
    env = base_env(tmp_path)
    env["MIZAN_BACKUP_ENCRYPTION"] = "required"
    env.pop("MIZAN_BACKUP_KEY_FILE", None)
    backups = tmp_path / "backups"
    res = run(["bash", "scripts/backup.sh", str(backups)], env=env, check=False)
    assert res.returncode != 0
    assert "MIZAN_BACKUP_KEY_FILE" in (res.stdout + res.stderr)
    # no partial backup left behind
    if backups.exists():
        assert not list(backups.glob("mizan-*"))


def test_default_plaintext_backup_restore_still_works(tmp_path: Path):
    env = base_env(tmp_path)
    # default/explicit off, no key
    env["MIZAN_BACKUP_ENCRYPTION"] = "off"
    env.pop("MIZAN_BACKUP_KEY_FILE", None)
    backups = tmp_path / "backups"
    res = run(["bash", "scripts/backup.sh", str(backups)], env=env)
    assert "BACKUP_OK" in res.stdout
    dirs = list(backups.glob("mizan-*"))
    assert len(dirs) == 1
    src = dirs[0]
    assert (src / "database.sqlite").exists()
    assert (src / "SHA256SUMS").exists()

    target = tmp_path / "restored.sqlite"
    env_restore = env.copy()
    env_restore["MIZAN_UPLOAD_DIR"] = str(tmp_path / "restored-uploads")
    res2 = run(["bash", "scripts/restore.sh", str(src), str(target)], env=env_restore)
    assert "RESTORE_OK" in res2.stdout
    chk = run(["sqlite3", str(target), "PRAGMA integrity_check;"], env=env)
    assert chk.stdout.strip() == "ok"
