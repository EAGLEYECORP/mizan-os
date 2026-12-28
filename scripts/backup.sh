#!/usr/bin/env bash
# Consistent offline backup of DB, uploads, audit anchor and migration metadata.
# Usage: MIZAN_DB_URL=sqlite+pysqlite:///var/mizan.db scripts/backup.sh backups/
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="${1:-$ROOT/backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$TARGET/mizan-$STAMP"

BACKUP_ENCRYPTION="${MIZAN_BACKUP_ENCRYPTION:-optional}"
BACKUP_KEY_FILE="${MIZAN_BACKUP_KEY_FILE:-}"

case "$BACKUP_ENCRYPTION" in
  off|optional|required) ;;
  *) echo "Invalid MIZAN_BACKUP_ENCRYPTION: $BACKUP_ENCRYPTION (expected off|optional|required)" >&2; exit 1 ;;
esac

encrypt_mode="off"
if [[ "$BACKUP_ENCRYPTION" == "required" ]]; then
  if [[ -z "$BACKUP_KEY_FILE" || ! -r "$BACKUP_KEY_FILE" ]]; then
    echo "MIZAN_BACKUP_ENCRYPTION=required but MIZAN_BACKUP_KEY_FILE is missing or unreadable" >&2
    exit 1
  fi
  encrypt_mode="on"
elif [[ "$BACKUP_ENCRYPTION" == "optional" ]]; then
  if [[ -n "$BACKUP_KEY_FILE" && -r "$BACKUP_KEY_FILE" ]]; then
    encrypt_mode="on"
  else
    encrypt_mode="off"
  fi
else
  encrypt_mode="off"
fi

cleanup_partial() {
  # On failure during required/active encryption setup, do not leave partial backup artifacts.
  if [[ "${_BACKUP_DONE:-}" != "1" ]]; then
    if [[ -n "${OUT:-}" && -d "${OUT:-}" ]]; then rm -rf -- "$OUT"; fi
    if [[ -n "${CIPH:-}" && -f "${CIPH:-}" ]]; then rm -f -- "$CIPH"; fi
    if [[ -n "${MAC:-}" && -f "${MAC:-}" ]]; then rm -f -- "$MAC"; fi
    if [[ -n "${META:-}" && -f "${META:-}" ]]; then rm -f -- "$META"; fi
    if [[ -n "${TMP_TAR:-}" && -f "${TMP_TAR:-}" ]]; then rm -f -- "$TMP_TAR"; fi
  fi
}
trap cleanup_partial EXIT

mkdir -p "$OUT"

DB_URL="${MIZAN_DB_URL:-sqlite+pysqlite:///$ROOT/var/mizan.db}"
UPLOAD_DIR="${MIZAN_UPLOAD_DIR:-$ROOT/var/uploads}"
ANCHOR="${MIZAN_AUDIT_ANCHOR:-$ROOT/var/audit-anchor.json}"

if [[ "$DB_URL" == sqlite* ]]; then
  DB_FILE="${DB_URL#*://}"
  # SQLAlchemy absolute SQLite URLs carry one extra slash (sqlite:////abs/path).
  if [[ "$DB_FILE" == //* ]]; then DB_FILE="/${DB_FILE#//}"; fi
  sqlite3 "$DB_FILE" ".backup '$OUT/database.sqlite'"
  sqlite3 "$DB_FILE" "PRAGMA integrity_check;" > "$OUT/integrity.txt"
else
  # PostgreSQL: pg_dump inside the composed network, no host network required.
  pg_dump "$DB_URL" --format=custom --file "$OUT/database.dump"
  echo "n/a - use pg_restore by the DSI" > "$OUT/integrity.txt"
fi

if [[ -d "$UPLOAD_DIR" ]]; then cp -a "$UPLOAD_DIR" "$OUT/uploads"; else mkdir -p "$OUT/uploads"; fi
if [[ -f "$ANCHOR" ]]; then cp "$ANCHOR" "$OUT/audit-anchor.json"; fi
cp -a "$ROOT/migrations" "$OUT/migrations"
(cd "$OUT" && find . -type f ! -name 'SHA256SUMS*' -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)

if [[ "$encrypt_mode" != "on" ]]; then
  _BACKUP_DONE=1
  trap - EXIT
  echo "BACKUP_OK $OUT"
  exit 0
fi

CIPH="$TARGET/mizan-$STAMP.bin"
MAC="$CIPH.mac"
META="$TARGET/mizan-$STAMP.BACKUP_META"
TMP_TAR="$TARGET/.mizan-$STAMP.plain.tar.gz"

# Package plaintext dir deterministically enough for transport; checksums inside provide integrity.
tar -C "$TARGET" -czf "$TMP_TAR" "mizan-$STAMP"

# Encrypt (AES-256-CBC with PBKDF2). Key material is read from key file; never printed.
openssl enc -aes-256-cbc -pbkdf2 -salt -in "$TMP_TAR" -out "$CIPH" -pass "file:$BACKUP_KEY_FILE"

# HMAC over ciphertext using deterministic key derived from key file.
KEY_HEX="$(sha256sum "$BACKUP_KEY_FILE" | cut -d' ' -f1)"
openssl dgst -sha256 -mac HMAC -macopt "hexkey:$KEY_HEX" -binary "$CIPH" | xxd -p -c 256 > "$MAC"
unset KEY_HEX

CIPH_SHA="$(sha256sum "$CIPH" | cut -d' ' -f1)"
{
  printf 'PLAINTEXT_DIR=%s\n' "mizan-$STAMP"
  printf 'CIPHERTEXT_SHA256=%s\n' "$CIPH_SHA"
  printf 'CIPHERTEXT_FILE=%s\n' "$(basename "$CIPH")"
  printf 'MAC_FILE=%s\n' "$(basename "$MAC")"
} > "$META"

# Verify MAC before removing plaintext.
VERIFY_MAC="$(openssl dgst -sha256 -mac HMAC -macopt "hexkey:$(sha256sum "$BACKUP_KEY_FILE" | cut -d' ' -f1)" -binary "$CIPH" | xxd -p -c 256)"
if [[ "$VERIFY_MAC" != "$(cat "$MAC")" ]]; then
  echo "Backup encryption MAC self-verification failed" >&2
  exit 1
fi
unset VERIFY_MAC

rm -f -- "$TMP_TAR"
rm -rf -- "$OUT"

_BACKUP_DONE=1
trap - EXIT
echo "BACKUP_ENCRYPTED $CIPH"
