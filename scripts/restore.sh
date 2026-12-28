#!/usr/bin/env bash
# Restore a verified backup into a fresh target. Never overwrites a live database.
# Usage: scripts/restore.sh <backup-dir|encrypted.bin> [target-db.sqlite]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INPUT="${1:?usage: restore.sh <backup-dir|encrypted.bin> [target-db.sqlite]}"
TARGET_DB="${2:-$ROOT/var/restored.sqlite}"

[[ -e "$TARGET_DB" ]] && { echo "Target already exists: $TARGET_DB" >&2; exit 1; }

TMP_DECRYPT=""
cleanup() {
  if [[ -n "${TMP_DECRYPT:-}" && -d "$TMP_DECRYPT" ]]; then rm -rf -- "$TMP_DECRYPT"; fi
}
trap cleanup EXIT

resolve_src_from_plain_dir() {
  local src="$1"
  [[ -f "$src/SHA256SUMS" ]] || { echo "Missing SHA256SUMS" >&2; exit 1; }
  (cd "$src" && sha256sum -c SHA256SUMS) >&2 || { echo "Checksum verification failed" >&2; exit 1; }
  [[ -f "$src/integrity.txt" ]] || { echo "Missing integrity.txt" >&2; exit 1; }
  printf '%s\n' "$src"
}

resolve_src_from_encrypted() {
  local ciph="$1"
  local key_file="${MIZAN_BACKUP_KEY_FILE:-}"
  [[ -n "$key_file" && -r "$key_file" ]] || { echo "MIZAN_BACKUP_KEY_FILE is required and must be readable for encrypted restore" >&2; exit 1; }
  [[ -f "$ciph" ]] || { echo "Encrypted backup not found: $ciph" >&2; exit 1; }
  local mac="$ciph.mac"
  local meta="${ciph%.bin}.BACKUP_META"
  [[ -f "$mac" ]] || { echo "Missing MAC file for encrypted backup: $mac" >&2; exit 1; }
  [[ -f "$meta" ]] || { echo "Missing BACKUP_META for encrypted backup: $meta" >&2; exit 1; }

  local expected_mac actual_mac
  expected_mac="$(cat "$mac")"
  actual_mac="$(openssl dgst -sha256 -mac HMAC -macopt "hexkey:$(sha256sum "$key_file" | cut -d' ' -f1)" -binary "$ciph" | xxd -p -c 256)"
  if [[ "$actual_mac" != "$expected_mac" ]]; then
    echo "Encrypted backup HMAC verification failed" >&2
    exit 1
  fi

  local expected_sha actual_sha
  expected_sha="$(awk -F= '/^CIPHERTEXT_SHA256=/{print $2}' "$meta")"
  if [[ -n "$expected_sha" ]]; then
    actual_sha="$(sha256sum "$ciph" | cut -d' ' -f1)"
    if [[ "$actual_sha" != "$expected_sha" ]]; then
      echo "Encrypted backup ciphertext checksum mismatch" >&2
      exit 1
    fi
  fi

  TMP_DECRYPT="$(mktemp -d)"
  chmod 700 "$TMP_DECRYPT"
  local tar_out="$TMP_DECRYPT/plain.tar.gz"
  # Decrypt; wrong key/passphrase fails here.
  openssl enc -d -aes-256-cbc -pbkdf2 -in "$ciph" -out "$tar_out" -pass "file:$key_file" >&2

  # Extract into private temp dir.
  tar -C "$TMP_DECRYPT" -xzf "$tar_out"
  rm -f -- "$tar_out"

  local plain_name src
  plain_name="$(awk -F= '/^PLAINTEXT_DIR=/{print $2}' "$meta")"
  if [[ -n "$plain_name" && -d "$TMP_DECRYPT/$plain_name" ]]; then
    src="$TMP_DECRYPT/$plain_name"
  else
    # Fallback: single directory in archive.
    src="$(find "$TMP_DECRYPT" -mindepth 1 -maxdepth 1 -type d | head -n 1)"
  fi
  [[ -n "$src" && -d "$src" ]] || { echo "Decrypted backup did not contain a backup directory" >&2; exit 1; }
  resolve_src_from_plain_dir "$src"
}

SRC=""
if [[ -d "$INPUT" ]]; then
  SRC="$(resolve_src_from_plain_dir "$INPUT")"
elif [[ -f "$INPUT" ]]; then
  case "$INPUT" in
    *.bin) SRC="$(resolve_src_from_encrypted "$INPUT")" ;;
    *)
      echo "Unsupported backup input: $INPUT (expected directory or encrypted .bin)" >&2
      exit 1
      ;;
  esac
else
  echo "Backup input not found: $INPUT" >&2
  exit 1
fi

if [[ -f "$SRC/database.sqlite" ]]; then
  grep -q '^ok$' "$SRC/integrity.txt" || { echo "SQLite integrity check failed" >&2; exit 1; }
fi

mkdir -p "$(dirname "$TARGET_DB")"
if [[ -f "$SRC/database.sqlite" ]]; then
  sqlite3 "$TARGET_DB" ".restore '$SRC/database.sqlite'"
else
  echo "PostgreSQL restore must be run with pg_restore by the DSI against an empty database" >&2
  exit 2
fi
if [[ -d "$SRC/uploads" ]]; then
  RESTORE_UPLOADS="${MIZAN_UPLOAD_DIR:-$ROOT/var/restored-uploads}"
  mkdir -p "$RESTORE_UPLOADS"
  cp -a "$SRC/uploads/." "$RESTORE_UPLOADS/"
  echo "RESTORED_UPLOADS $RESTORE_UPLOADS"
fi
echo "RESTORE_OK $TARGET_DB"
