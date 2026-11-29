# Fixes in this revision
Packaging: requests added; collector bundled via import (no sys.executable relaunch); Termux bundle + installer fixed
(python-cryptography, no pip self-upgrade); build scripts location-independent; CI moved to repo root, matrix.sep removed;
duplicate collector/phone_run copies removed (secure_bahmni/ is self-contained); cryptography upper pin dropped.
Runner: uploads the DB the collector really wrote (--out/--db/--out=), refuses stale DB, checks key/URL before download,
streams upload, verifies receipt hash, cleans outbox, student-id validated.
Security: URL parsed (https or loopback), no redirects with token, envelope metadata authenticated on decrypt, server streams to
disk (256 MiB default, upload slots, socket timeout, constant-time token compare, fsync, 0600 files), keygen refuses overwrite
and confirms passphrase, admin download validates --id (path traversal), decrypted DB written 0600.
Small: query strings accepted, Python 3.8 compatible, README paths corrected, phone_run honours --out after "run fetch",
phone_run local server hides master.db/backups and rejects foreign Host headers, tests added (tests/).

Automatic client: no-argument guided mode (client_config.json), plain-language messages, pending uploads resent automatically.
Server location: signed server_location.json on GitHub (admin/sign_location.py), verified with the public key, cached, rollback-protected, falls back to last known / configured server.
Admin tools: admin/sign_location.py, admin/make_client_config.py. STUDENT_GUIDE.txt added.
