#!/usr/bin/env python3
"""
bahmni_round_tool_v3z.py - Bahmni ward -> SQLite database -> round sheets, notes and a drug chart.

auto25 changes:
  ward button   Round list: a "Ward:" row (All wards + one button per ward, with the patient count) filters the list; wards that are only in
                earlier downloads are shown as dashed "data only" buttons that open their drug / disease data. Every patient page has a
                "Ward" button (sheet with all wards) and a "Lists" button.
  lists         Data tab: three scopes - one patient / one ward / every ward - each with the drug list (by class or A-Z) and the disease list.
                For a ward or every ward there is a date filter (Ethiopian or Gregorian picker, All / Today / 7 / 14 / 30 days / This month);
                drugs follow "on the chart in the dates" or "started in the dates", diseases follow the diagnosis date.
  fix           Ward drugs page: the Gregorian date boxes did nothing (id mismatch); fixed.

auto24 changes:
  dates       Labs, Vitals, Drugs and every other tab now follow the Dates button the moment they are opened (before, only the tab with the
              calendar widget did, so rows stayed Gregorian while the button said Ethiopian).
  overview    "Patient details" is now the first block (open).
  drug chart  "Last 7 days at a glance" -> "Drug chart by day": EVERY drug (active, on hold, stopped, finished), every day since the first
              record. Buttons: 7 / 14 / 30 days / All, Earlier / Latest / Later; the range label follows the Dates button.
  filters     Ward drugs: only the picker of the chosen calendar (Ethiopian day/month/year lists or Gregorian date box), quick ranges
              All / Today / 7 / 14 / 30 days / This month, correct local dates, the range shown in one calendar.
  images      fetch tries every Bahmni picture folder; build copies pictures from any folder they sit in and, if a file is really missing,
              says so (with what to run) instead of showing a dead link / 404.

v3z-save (this version) - fetch saves faster and safer, then builds by itself:
  faster      a patient's new pieces are looked up with ONE query, compressed in parallel (threads; 1 on low RAM / Termux) and inserted
              in one batch instead of one query + one compression per piece.
  safer       every piece is decompressed and compared before it is stored; each patient is committed with synchronous=FULL (survives a
              power cut); files are written to name.part and swapped in; a safety copy of master.db (backup/, newest 2) is made and a
              database check is run around the tidy step; a failing page build can no longer stop the safety steps (exit code 4,
              data stays saved - run  build  again). Order: download+save (step 1) -> views (step 2) -> backup -> tidy -> check.
              --no-backup skips the safety copy; it is deleted again after the check passes (--keep-backup keeps it).
  space       older run folders of the same day (2026-10-08, ...a, ...b) are KEPT (--prune-old-runs deletes them after a good build);
              new command  space  shows where the disk space goes,  space --clean  frees leftovers.

v3z (previous version) - works the same on Linux and on Android (Termux), and tunes itself to the device and the server:
  self-test   fetch first tests the DEVICE (CPU, free RAM, free disk, disk speed, compression speed, Termux or Linux) and the
              SERVER (response time, how many requests it answers at once without errors) and picks the settings itself.
              The result is shown and kept in <out>/tune_profile.json (reused for 12 hours; --retune tests again; --no-tune skips it).
              Override by hand: --workers N, --obs-workers N, --obs-page N  (or BAHMNI_WORKERS / BAHMNI_OBS_WORKERS).
  parallel    every request goes through ONE adaptive gate: it starts at the tested number of parallel requests, goes down at once
              when the server answers 5xx / times out / drops the connection, and creeps back up while all is well.
              Images and documents are downloaded in parallel too. The biggest request can overlap the others only if the
              server passed the overlap test.
  low RAM     every finished part (and every page of the big lists) is on disk before the next one starts; a patient is cleaned
              and saved one section at a time; smaller pages and fewer workers when little RAM is free.
  Termux      keeps the phone awake (termux-wake-lock, if installed), warns when the output folder is on shared storage (slow,
              unreliable for SQLite), uses lighter compression, and never needs a browser, numpy or any compiled package.
  new command  python bahmni_round_tool_v3z.py tune --base https://192.168.10.6 --ward "Medical Ward 9"   (test only, no download)

  python bahmni_round_tool_v3j.py fetch  --base https://192.168.10.6 --ward "Medical Ward 9" --list-only
  python bahmni_round_tool_v3j.py fetch  --base https://192.168.10.6 --ward "Medical Ward 9"
  python bahmni_round_tool_v3j.py build                      # remake the pages from the database (no server)
  python bahmni_round_tool_v3j.py sql "SELECT code, name, status FROM drugs WHERE snapshot_id=(SELECT snapshot_id FROM latest)"
  python bahmni_round_tool_v3j.py sql "SELECT * FROM labs WHERE abnormal=1" --csv abnormal_labs.csv
  python bahmni_round_tool_v3j.py case                      # CASE PACK: ward_data/case/<date>/CASES_ALL.md (+ one CASE_<patient>.md each) - upload to Claude
  python bahmni_round_tool_v3j.py export                    # CSV files for jamovi (also made by fetch/build): ward_data/data/snapshot_N_date/
  python bahmni_round_tool_v3j.py schema                     # list the tables and columns
  python bahmni_round_tool_v3j.py probe  --base https://192.168.10.6 --ward "Medical Ward 9"
  python bahmni_round_tool_v3j.py drugs                     # drug chart: printable HTML + CSV + Excel (add --pdf for the PDF)
  python bahmni_round_tool_v3j.py fetch ... --pdf           # the normal run + PDFs (without --pdf no PDF is made)
  python bahmni_round_tool_v3j.py pdf                       # PDFs to share with staff: ward round sheet + drug chart -> ward_data/pdf/<date>/
  python bahmni_round_tool_v3j.py pdf --calendar eth        # same, with Ethiopian dates
  python bahmni_round_tool_v3j.py demo                      # TEST AT HOME: needs bahmni_mock_server.py next to this file

Privacy: the local SQLite database and raw-response archive can contain identifiable patient health data
(names, identifiers, contact details, dates of birth, and clinical records). Restrict access and encrypt/back up securely.

v3m+ fixes (this file):
  birth date  Overview shows the plain date ('1961-03-10', + '(est.)' / time of birth when recorded) instead of the server's
              '1961-03-10T00:00:00.000+0300'. Under it, like Bahmni's patient panel: phone, payment method, the other person
              attributes (CBHI expiry / ID, disability ...), deposit amount, address. Payment + deposit need a fresh 'fetch'.
  vitals      Overview / list "Latest vitals" = the newest reading set only (BP as sys/dia); older values listed after "earlier:".
  list        every row of the patient list shows Room and Bed.
  dates       day bar has ONE drop-down (From / To lists of the days you have; default = the day you are on); a range opens html/RANGE.html
              (each patient once, room/bed of the newest day, one link per day). Made by build / fetch.
  files       images and documents are stored in files/<Name>_<PatientID>/ (build moves the old ID-only folders).
  lab order   labs (flowsheet, graphs, by-request, case pack) keep the SERVER's order of panels and tests, not A-Z.

v3k fixes (found by replaying a real Bahmni capture through fetch -> save):
  retry      orders and encounters are now retried per item (get_retry). Before, one transient 500 / timeout on any single
             encounter made the whole patient "NOT APPENDED", because those errors were caught before grab()'s retry loop.
  saving     patients.raw_json no longer carries a second, un-scrubbed copy of the server response ("_raw_complete").
             The archive lives only in raw_full_json + raw_records, and re-saves (build / drugs / export) never overwrite it.
             Database ~55% smaller, every build parses half the data. Older databases are slimmed when they are rebuilt.

  no loss    (1) every patient's complete server response is written to ward_data/raw_spool/snapshot_N/<uuid>.json.gz the moment it
                 arrives, before anything is checked or saved, so a crash / Ctrl+C / database error loses nothing already downloaded.
             (2) a patient with failed requests is now SAVED (failed requests listed in fetch_errors) instead of discarded;
                 the snapshot stays unfinished and --resume downloads only those patients again and replaces them.
             (3) paging no longer stops after a short page: a server that caps pages below 100 rows used to silently lose the rest.

v3j changes (on top of v3i):
  Drug list   NEW patient tab "Drug list" (right after "Drugs"): just the drugs, nothing else - By pharmacological class or A-Z.
              Active and ON HOLD drugs are listed (hold marked in amber); stopped / finished drugs are folded away under the list.
  Data        NEW tab "Data" at the top of ALL_PATIENTS.html (also MALE_ / FEMALE_PATIENTS.html): every drug and every disease of the
              ward you are looking at (drugs by class, A-Z, or by disease; click a drug or disease to see which patients, tap a patient
              to open the sheet). The "All wards" button switches the same tables to every ward downloaded so far.
              Ward buttons switch between wards. Classes come from drug_classes.csv, as in the Ward drugs page.

v3i changes (v3h + the best of v3d-2):
  wards       NEW view "wards" (on by default): wards/<date>/WARD_DRUGS.html + ward_drugs.csv. One tab per ward and one for the WHOLE HOSPITAL.
              Every prescribed drug, grouped by pharmacological class (or A-Z), with number of patients; click a drug for its patients.
              Filters: date from-to (Gregorian or Ethiopian), disease (with patient counts), drug state, search; "By disease" tab.
              Classes come from drug_classes.csv (written to the output folder on first run; edit it, delete it to reset).
  calendar    NEW "Calendar" tab: Ethiopian and Gregorian month grids (follow the "Dates" button or the two buttons on the tab). Cells are
              shaded by ward and show admission / transfer / doctor on the round; click a day to list that day's events with WHO and WHERE.
              Staff names open their provider record in Bahmni; "open >" jumps to the note / drug / timeline entry (flashes yellow).
              Events: admission, transfers, discharge, ward moves, MDT + nursing rounds, SBAR handovers, order sheets, progress notes,
              admission forms, drug hold / stop. Edit ROUND_KINDS to tell it which of YOUR forms are rounds.
  labs        graphs rewritten (from v3d-2): real date order, reference range shaded, one series per test, '<5' / '>200' handled; "Graphs (by date)" view.
  drugs       (from v3d-2) "Not current (no stop recorded)" with the reason; the newest doctor ORDER SHEET is read: "hold X" -> On hold,
              "stop X" -> Stopped, a drug on the sheet but not yet charted gets its own card.
  day         "day N" is refreshed in the browser from the computer's own date.
  kept from v3h  PDF export, retry fix, patient-ID handling, --resume, the run-folder naming (2026-10-08a, b, c ...).

v3 patient pages (open ALL_PATIENTS.html, click a patient):
  tabs        Overview | CC | HPI | History | Exam | Diagnosis | Assessment and plan | Drugs | Labs | Vitals | Orders | All notes | Images | Drug list | Timeline | Calendar | More
              CC / HPI / History / Exam / Plan: the LATEST entry first (green), every earlier one listed under it, newest to oldest
  text        new lines and indentation of notes are kept exactly (HTML, Markdown notes, database). "Aa Exact spacing" = fixed-width font
  labs        Trend (one column per request: sent time + resulted time side by side, H/L flags, ranges, sparkline) or By request
  top bar     Day / Night mode, Gregorian / Ethiopian dates; ‹ › = previous / next patient (follows your filters); Esc = back to list
  Drugs       each drug = one card: state (Active / On hold / Stopped / Finished), who ordered, who stopped or held it and when,
              last dose + who gave it; click a card for its history and every dose. Below: the dose log day by day.
  Timeline    admission, transfers, discharge, ward moves, drug changes and notes - each with WHERE and WHO, plus what else
              happened that day; filter buttons at the top.
              python bahmni_round_tool_v3j.py drugs-fields   shows how YOUR medication form's fields are understood (who gave it ...)
  drugs (v3c) built from the nurses' "Drug Chart" form (this hospital has no Bahmni drug orders): one card per chart line
              (name, dose, route, frequency), a 7-day grid of given / not given, a "look at these first" box (on hold, not given),
              and the doctor's ORDER SHEET text. States: On hold / Active / Not on the latest Drug Chart / Stopped - all read from the Drug Chart.
              The separate "Medication Administration" form is ignored (set USE_ADMIN_FORM = True to use it again).
  tuning      python bahmni_round_tool_v3j.py fields   shows which tab each of your form fields lands in (edit NOTE_TABS)

Finding your patient: every sheet shows ward / side / room / bed / sex / age. Add --chart-links and each
sheet gets an "Open chart in Bahmni" button that opens the real chart (name and all) while you are
logged in to Bahmni, so identities stay in the hospital system, not in these files.

Saving the same files again (--on-exists):
  folder     (default) the first save of a day goes to html/2026-10-08/ (and drugs/, data/); every later save of that day goes
             to a NEW folder with a, b, c ... added: html/2026-10-08a/, html/2026-10-08b/ ... Nothing is overwritten.
             (notes/*.md are living files: they are updated in place, the old copy goes to notes/history/)
  overwrite  replace the file; for notes the old copy goes to notes/history/ and your own
             text between the MY NOTES markers is carried over
  skip       leave existing files untouched (pages, notes and images are only created if missing)
  version    keep both: the new file gets a _YYYYmmdd_HHMMSS suffix
  The database is never overwritten: every fetch adds a new snapshot.

Calendars (Gregorian + Ethiopian) everywhere:
  HTML     a "Dates" button at the top of every page switches ALL dates between Gregorian and Ethiopian (remembered)
  SQL      every date column has an Ethiopian twin: date / date_et, start / start_et, time / time_et ...
           (numeric YYYY-MM-DD, sorts correctly, works in ANY SQLite tool). Inside the 'sql' command you can also use
           eth(date), eth_long(date) and greg('2019-01-28'):
             sql "SELECT date, date_et, test, result FROM labs WHERE date_et LIKE '2019-01-%'"      (Meskerem 2019)
             sql "SELECT * FROM drugs WHERE start BETWEEN greg('2019-01-01') AND greg('2019-01-30') || ' 23:59'"
  CSV/Excel  extra "(EC)" columns        Markdown notes  dates read "2026-10-08 (EC 2019-01-28)"
  cal      python bahmni_round_tool_v3j.py cal 2026-10-08 | cal --et 2019-01-28 | cal --month 2019-01
  Conversion is exact (checked against a reference library for every day 1800-2200); times are not converted.

PDF (v3e): 'pdf' makes  ROUND_SHEET.pdf  (one page-break per patient: overview, CC, HPI, history, exam, diagnosis, plan, drugs,
  timeline, labs, vitals, orders) and  DRUG_CHART.pdf  (A4 landscape). fetch / build / drugs make them only when you add --pdf. Names, phone numbers and
  birth dates are left OUT of the PDF (add --pdf-identity only if you really need them), and the 'Open in Bahmni' links are removed.
  --pdf-tabs cc,hpi,plan,drugs  picks the sections ('all' = every tab incl. images).  --calendar eth  prints Ethiopian dates.
  The PDF is printed by Chrome, Edge or Chromium (found automatically; or set PDF_BROWSER=/path/to/browser). If none is installed,
  pip install weasyprint  is used instead. Without either, open the .html page and use Print > Save as PDF.

Needs:  pip install requests      (optional: pip install openpyxl  for the Excel drug chart)   (sqlite3 is built into Python)

Everything lands in ward_data/ :
  master.db          SQLite database (one 'snapshot' per fetch). The whole de-identified record of every
                   patient is stored as JSON (so any new page can be made later) AND split into tables:
                   patients, diagnoses, drugs, administrations, labs, vitals, observations, orders,
                   events, visits, files   (view 'latest' = the newest snapshot id)
  html/<date>/     round sheets: ward -> Female/Male side -> room -> bed, with search + sex filters
  notes/           editable Markdown per patient (your text between the MY NOTES markers is kept)
  files/<Name>_<PatientID>/    images, PDFs, outside lab reports (stored under the patient's NAME; older ID-only folders are moved by build)
  pt_map.csv + html/<date>/PT_LINKS_PRIVATE.html   the ONLY way back to the real patient (keep private)

Patients are identified in SQL by patient ID; generated files use the patient name (with patient ID to keep filenames unique). Names, phone numbers, addresses, ID
numbers and birth dates are never saved. Free-text notes can still contain names: skim before sharing.
"""

import argparse
import threading
import gzip, csv, difflib, getpass, html, json, os, platform, re, shutil, socket, sqlite3, sys, time

from datetime import date, datetime, timedelta, timezone

from pathlib import Path

from urllib.parse import quote, urlparse, parse_qsl

import requests, urllib3

from requests.adapters import HTTPAdapter

from urllib3.util.retry import Retry

import functools
import atexit, gc, hashlib, random, subprocess, tempfile, statistics
from concurrent.futures import ThreadPoolExecutor as _TPE

# ---- login: used automatically; you are only asked again if the server refuses them ----
USERNAME = ""  # credentials are entered per run; never ship a shared Bahmni login in source code
PASSWORD = ""  # do not store patient-system passwords in this file


class DiskError(BaseException):
    """The disk is full or cannot be written. A BaseException on purpose (like KeyboardInterrupt): a broad `except Exception`
    that retries a download or tries the next request form must never swallow it - retrying cannot help, and re-downloading
    while nothing can be saved only wastes the server's time. The run stops at once and continues from disk next time."""


class QuickPool(_TPE):
    """ThreadPoolExecutor that does NOT wait for requests in flight when Ctrl+C arrives (they can take minutes on a slow server)."""
    def __exit__(self, et, ev, tb):
        if et is not None and issubclass(et, (KeyboardInterrupt, DiskError)):
            self.shutdown(wait=False, cancel_futures=True)
            return False
        return super().__exit__(et, ev, tb)


_DASH = "\u2013"   # kept outside f-string expressions (Python 3.11 compatible)

def hard_exit(code):
    """Leave now: worker threads blocked on the network would otherwise keep the program open until their timeout."""
    try:
        sys.stdout.flush()
        sys.stderr.flush()
        atexit._run_exitfuncs()
    finally:
        os._exit(code)

HOSPITAL_TZ = timezone(timedelta(hours=3))   # Ethiopia (EAT, UTC+3, no daylight saving). Change if the server is elsewhere.

AS_OF = None             # "YYYY-MM-DD": the day the data describes (the snapshot's download day); None = today


def now_local():
    """Hospital time now (NOT the computer's own time zone)."""
    return datetime.now(HOSPITAL_TZ).replace(tzinfo=None)


def today_local():
    return now_local().date()


def as_of_day():
    return AS_OF or today_local().isoformat()


def computer_today():
    """The computer's own current day (used for 'admitted day N', so the number is right whenever you open the page)."""
    return date.today()


def admit_day(admitted):
    """Days since admission, counted from THIS computer's current day (admission day = 0). '' if unknown."""
    try:
        return max(0, (computer_today() - datetime.strptime(str(admitted)[:10], "%Y-%m-%d").date()).days)
    except ValueError:
        return ""


CHART_LINKS = {}          # code -> link that opens the real chart in Bahmni (only with --chart-links)

NO_TEXT = False           # --no-text: leave long free-text columns out of the analysis CSVs

DATA_ENCODING = "utf-8-sig"

ON_EXISTS = "folder"      # what to do when files are saved again: folder (new folder ...a, ...b, ...c) | overwrite | skip | version

RUN_TAG = ""              # "" for the first save of a day, then "a", "b", "c" ... (set at the start of every build / export)

HIDE_IDENTITY = False     # True only while the PDF is made: leaves the name / phone / birth-date card out of the Overview

PDF_MODE = False          # True only while the PDF is made: render_patient gives labelled sections instead of tabs

PDF_CALENDAR = "greg"     # --calendar greg | eth : which dates are printed in the PDF

PDF_IDENTITY = False      # --pdf-identity: keep the identity card in the PDF (not recommended for sharing)

DRUG_RULES = None          # [(regex, class)] from drug_classes.csv; set by build_views (built-in table if still None)
PDF_TABS = {"ov", "cc", "hpi", "hx", "exam", "dx", "plan", "drugs", "timeline", "labs", "vitals", "orders"}   # None = every tab


def pick_run_tag(targets):
    """First suffix ("", a, b ... z, aa, ab ...) for which NONE of the target folders already holds files."""
    if ON_EXISTS != "folder":
        return ""
    def used(p):
        return p.is_dir() and any(p.iterdir())
    def suffixes():
        yield ""
        letters = "abcdefghijklmnopqrstuvwxyz"
        yield from letters
        for x in letters:
            for y in letters:
                yield x + y
    for suf in suffixes():
        if not any(used(p.with_name(p.name + suf)) for p in targets):
            return suf
    return ""


def tagged(path):
    """Folder name with the run's a / b / c added (2026-10-08 -> 2026-10-08b)."""
    path = Path(path)
    return path.with_name(path.name + RUN_TAG)


def resolve_path(path):
    """Where a file should be written under the --on-exists policy (None = skip, leave the old one)."""
    path = Path(path)
    if path.exists():
        if ON_EXISTS == "skip":
            return None
        if ON_EXISTS == "version":
            path = path.with_name(f"{path.stem}_{datetime.now():%Y%m%d_%H%M%S}{path.suffix}")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def save_file(path, content):
    """Single place that decides what happens when a file is saved more than once."""
    tgt = resolve_path(path)
    if tgt is None:
        return Path(path)
    tmp = tgt.with_name(tgt.name + ".part")          # written beside the target, then swapped in: a crash never leaves a half page
    try:
        if isinstance(content, bytes):
            tmp.write_bytes(content)
        else:
            tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, tgt)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    return tgt


# ------------------------------------------------ Gregorian <-> Ethiopian ----
ET_MONTHS = ["Meskerem", "Tikimt", "Hidar", "Tahsas", "Tir", "Yekatit", "Megabit", "Miazia", "Ginbot", "Sene",
             "Hamle", "Nehase", "Pagume"]

ET_EPOCH = 1723856          # Julian Day Number of 1 Meskerem of Ethiopian year 0 (year 1 starts 365 days later)

_DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")

_DATE_TEXT_RE = re.compile(r"(?<![\w/.%-])(\d{4})-(\d{2})-(\d{2})(?![\w/])")   # not inside file names / links


def _g2jdn(y, m, d):
    a = (14 - m) // 12
    yy, mm = y + 4800 - a, m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045


def _jdn2g(j):
    a = j + 32044
    b = (4 * a + 3) // 146097
    c = a - 146097 * b // 4
    d = (4 * c + 3) // 1461
    e = c - 1461 * d // 4
    m = (5 * e + 2) // 153
    return 100 * b + d - 4800 + m // 10, m + 3 - 12 * (m // 10), e - (153 * m + 2) // 5 + 1


def greg_to_eth(y, m, d):
    """(year, month, day) Gregorian -> Ethiopian. Reject impossible Gregorian dates."""
    # _g2jdn is an arithmetic converter and otherwise accepts values such as 30 February.
    # Validate first so invalid input cannot silently become a different valid date.
    date(int(y), int(m), int(d))
    y, m, d = int(y), int(m), int(d)
    j = _g2jdn(y, m, d) - ET_EPOCH
    r = j % 1461
    n = r % 365 + 365 * (r // 1460)
    return 4 * (j // 1461) + r // 365 - r // 1460, n // 30 + 1, n % 30 + 1


def eth_to_greg(y, m, d):
    """(year, month, day) Ethiopian -> Gregorian."""
    if not (1 <= m <= 13 and 1 <= d <= 30) or (m == 13 and d > (6 if y % 4 == 3 else 5)):
        raise ValueError(f"not a valid Ethiopian date: {y}-{m:02d}-{d:02d}")
    return _jdn2g(ET_EPOCH + 365 * y + y // 4 + 30 * (m - 1) + d - 1)


def _split_date(s):
    m = _DATE_RE.match(str(s or "").strip())
    return (int(m[1]), int(m[2]), int(m[3]), str(s).strip()[m.end():]) if m else None


@functools.lru_cache(maxsize=None)
def eth_iso(s):
    """'2026-10-08 09:19' -> '2019-01-28 09:19' (Ethiopian, numeric, sorts correctly). '' if not a date."""
    p = _split_date(s)
    if not p:
        return ""
    try:
        y, m, d = greg_to_eth(*p[:3])
    except Exception:
        return ""
    return f"{y:04d}-{m:02d}-{d:02d}{p[3]}"


@functools.lru_cache(maxsize=None)
def eth_long(s, short=False):
    """'2026-10-08' -> '28 Meskerem 2019' (short: '28 Mes')."""
    p = _split_date(s)
    if not p:
        return ""
    try:
        y, m, d = greg_to_eth(*p[:3])
    except ValueError:                      # 30 February etc.: shown as empty, never converted to a different, valid-looking date
        return ""
    return f"{d} {ET_MONTHS[m - 1][:3]}" if short else f"{d} {ET_MONTHS[m - 1]} {y}"


def greg_iso(s):
    """Ethiopian '2019-01-28' (optionally + time) -> Gregorian '2026-10-08'. '' if invalid."""
    p = _split_date(s)
    if not p:
        return ""
    try:
        y, m, d = eth_to_greg(*p[:3])
    except ValueError:
        return ""
    return f"{y:04d}-{m:02d}-{d:02d}{p[3]}"


def dual_text(text):
    """Plain-text/Markdown/CSV: '2026-10-08' -> '2026-10-08 (EC 2019-01-28)'."""
    return _DATE_TEXT_RE.sub(lambda m: f"{m[0]} (EC {eth_iso(m[0])})" if eth_iso(m[0]) else m[0], text)


@functools.lru_cache(maxsize=None)
def dsvg(s):
    """Short date for use INSIDE an svg <text> (a tspan the calendar button can switch)."""
    p = _split_date(s)
    if not p:
        return E(str(s)[5:10])
    g = f"{p[1]:02d}-{p[2]:02d}"
    return f"<tspan class=dt data-g='{g}' data-e='{E(eth_long(s, True))}'>{g}</tspan>"


def dspan(s, short=False):
    """HTML span that the page's calendar button can switch between Gregorian and Ethiopian."""
    p = _split_date(s)
    if not p:
        return E(str(s))
    g = f"{p[1]:02d}-{p[2]:02d}" if short else f"{p[0]:04d}-{p[1]:02d}-{p[2]:02d}"
    return f"<span class=dt data-g='{g}' data-e='{E(eth_long(s, short))}'>{g}</span>"


_TAG_SPLIT = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>|<[^>]+>)", re.S | re.I)
_DATE_QUICK = re.compile(r"\d{4}-\d{2}-\d{2}")


def _date_sub(m):
    return dspan(m[0]) if eth_iso(m[0]) else m[0]


IS_TERMUX = "com.termux" in os.environ.get("PREFIX", "") or bool(os.environ.get("TERMUX_VERSION"))
PHONE_MODE = os.environ.get("BAHMNI_PHONE", "1" if IS_TERMUX else "0") == "1" and os.environ.get("BAHMNI_COMBINED", "0") != "1"
LAZY_PANES = os.environ.get("BAHMNI_LAZY", "1") != "0"      # BAHMNI_LAZY=0 writes every tab into the page as before
_LZ_RX = re.compile(r"<!--LZ:(\w+)-->(.*?)<!--/LZ:\1-->", re.S)


_TAG_RX = re.compile(r"<(!--.*?--|/?([a-zA-Z][\w-]*)([^>]*?)(/?))>|<(script|style)\b.*?</\5>", re.S)
_VOID = {"br", "img", "input", "hr", "meta", "link", "col", "area", "base", "wbr", "source"}
LAZY_CHUNKED = {"notes", "timeline"}          # long lists of independent cards: built a slice at a time so the first cards show at once
LAZY_CHUNK_BYTES = 120_000


def _split_top(h, target=LAZY_CHUNK_BYTES):
    """Cut generated html into pieces at the boundaries between top-level elements (never inside one). [h] when anything looks odd."""
    depth, cuts, last = 0, [], 0
    for m in re.finditer(r"<(?:!--.*?--|(script|style)\b.*?</\1\s*>|(/?)([a-zA-Z][\w-]*)[^>]*?(/?)>)", h, re.S):
        if m[1] or h[m.start():m.start() + 4] == "<!--":
            continue
        name, closing, selfclose = (m[3] or "").lower(), m[2], m[4]
        if closing:
            depth -= 1
            if depth < 0:
                return [h]
            if depth == 0 and m.end() - last >= target:
                cuts.append(m.end())
                last = m.end()
        elif name not in _VOID and not selfclose:
            depth += 1
    if depth != 0 or not cuts:
        return [h]
    parts = [h[a:b] for a, b in zip([0] + cuts, cuts + [len(h)]) if h[a:b]]
    return parts if "".join(parts) == h else [h]


def lazify(html_text):
    """Tabs other than the overview become <script type=text/x-lz> text: the phone does not build thousands of elements
    for tabs nobody opens. The page script turns a tab into real elements the first time it is opened (or searched / printed);
    long lists are cut into pieces that are built one after the other."""
    def one(m):
        body = m[2]
        parts = _split_top(body) if m[1] in LAZY_CHUNKED and len(body) > 2 * LAZY_CHUNK_BYTES else [body]
        return "".join('<script type="text/x-lz">' + p.replace("</", "<\\/") + "</script>" for p in parts)
    return _LZ_RX.sub(one, html_text)


def dualize_html(html_text):
    """Wrap every YYYY-MM-DD in the visible text (never inside tags, scripts or styles) in a switchable span."""
    out, skip = [], False
    for seg in _TAG_SPLIT.split(html_text):
        if not seg:
            continue
        if seg[0] == "<" and (seg[-1] == ">"):
            out.append(seg)
            skip = seg[:14].lower().startswith("<span class=dt")      # its text is already switchable
        elif skip:
            out.append(seg)
            skip = False
        elif "-" in seg and _DATE_QUICK.search(seg):
            out.append(_DATE_RE.sub(_date_sub, seg))
        else:
            out.append(seg)
    return "".join(out)



FENCE_RE = re.compile(r"^(`{3,})text\n.*?^\1[ \t]*$", re.S | re.M)


def dual_md(text):
    """Add (EC ...) to the generated part of a Markdown note; your own notes AND exact-text blocks are never touched."""
    def part(t):
        out, last = [], 0
        for m in FENCE_RE.finditer(t):
            out += [dual_text(t[last:m.start()]), m[0]]
            last = m.end()
        return "".join(out) + dual_text(t[last:])
    if START in text and END in text:
        i, j = text.index(START), text.index(END) + len(END)
        return part(text[:i]) + text[i:j] + part(text[j:])
    return part(text)


def _sqlnull(f):
    return lambda x: f(x) if x not in (None, "") else ""


# every date column also gets a <name>_et twin (Ethiopian, numeric, sorts correctly), filled automatically
ET_COLUMNS = {"snapshots": ["fetched_at"], "patients": ["admitted"], "diagnoses": ["date"],
              "drugs": ["start", "stop", "planned_end", "ordered"], "administrations": ["date"], "labs": ["date"],
              "vitals": ["time"], "observations": ["enc_datetime"], "orders": ["date"], "events": ["date"],
              "visits": ["start", "end"], "files": ["date"], "timeline": ["dt"]}


def add_sql_calendar(conn):
    """SQL functions usable in the 'sql' command:  eth(date)  eth_long(date)  greg(ethiopian_date)"""
    conn.create_function("eth", 1, _sqlnull(eth_iso))
    conn.create_function("eth_long", 1, _sqlnull(eth_long))
    conn.create_function("greg", 1, _sqlnull(greg_iso))


def ensure_et_columns(conn):
    added = False
    for t, cols in ET_COLUMNS.items():
        have = {r[1] for r in conn.execute(f'PRAGMA table_info("{t}")')}
        for c in cols:
            if f"{c}_et" not in have:
                conn.execute(f'ALTER TABLE "{t}" ADD COLUMN "{c}_et" TEXT')
                added = True
    return added


def update_et(conn, sid=None, code=None):
    for t, cols in ET_COLUMNS.items():
        if t == "snapshots":
            continue
        where, args = ("WHERE snapshot_id=? AND code=?", (sid, code)) if sid is not None else ("", ())
        for c in cols:
            conn.execute(f'UPDATE "{t}" SET "{c}_et" = eth("{c}") {where}', args)


UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)

FILE_RE = re.compile(r"\.(jpe?g|png|gif|bmp|webp|tiff?|pdf|dcm|dicom|ima|xml|rtf|docx?|xlsx?|csv|txt|zip)$", re.I)

# Keys removed from everything saved (identifying information)
DROP = {
    "links",
    "resourceVersion",
    "patientId",
    "patientUuid",
    "patientProgramUuid"
}

CONCEPTS = ["Vitals", "Second Vitals", "History and Examination",
            "Consultation Note", "Nursing forms", "Summary", "Drug Chart",
            "Gynaecology", "Obstetrics", "Ot Observations Templates",
            "HEIGHT", "Weight", "BMI Data", "Systolic", "Diastolic",
            "Temperature", "Skin Smears", "Tuberculosis Followup Template"]

OBS_WORKERS = max(1, int(os.environ.get("BAHMNI_OBS_WORKERS", "1")))   # parallel pages of the big observation list (1 = safest; this server gives 500 under load)
WORKERS = max(1, int(os.environ.get("BAHMNI_WORKERS", "4")))   # parallel requests for one patient's encounters (1 = one at a time)
PAGE_TARGET_S = 12       # seconds one page of a big list should take (the page size follows this)
OBS_PAGE = 100            # rows per page of the big observation list (smaller on low-RAM devices / slow servers)
GZ_LEVEL = 3              # gzip level of the parts saved while downloading (1 = fastest, for slow phones)
LZMA_PRESET = 6           # compression of the database pieces (3 = lighter on RAM and CPU)
OVERLAP_HEAVY = False     # True only if the server passed the overlap test: the biggest request runs together with the others
FILE_WORKERS = 2          # parallel image / document downloads
LOW_MEM = False
VISITS = None  # no client-side visit/history quota; endpoints are asked for their complete history

SKIP_CLASSES = {"LabSet", "LabTest", "Test"}  # shown in the lab table instead

VITALS = [("Temp", r"^(body )?temp(erature)?\b"), ("Pulse", r"^(pulse|heart rate|pulse rate)\b(?! ox)"),
          ("RR", r"^(rr|resp(iratory|iration)?( rate)?)\b"), ("BP", r"^(bp|blood pressure)\b"),
          ("Sys", r"^systolic"), ("Dia", r"^diastolic"), ("SpO2", r"^(spo2|oxygen sat\w*)\b"),
          ("Wt", r"^weight\b"), ("GCS", r"^(gcs|glasgow)"), ("Pain", r"^pain[ _]?(score)?\b"),
          ("AVPU", r"^(consciousness|avpu|ews avpu|level of consciousness)$"), ("EWS", r"^total ews( score)?\b"), ("O2 flow", r"^oxygen flow")]
# fields that contain the word 'score' / 'total' but ARE shown as vitals (every other score field is a computed helper)
SCORE_OK_RX = re.compile(r"^(pain[ _]?score|total ews( score)?)\b", re.I)
# forms that are vital-sign charts: their computed score fields belong to the Vitals tab, not to the Plan / notes tabs
VITAL_FORM_RX = re.compile(r"early warning|\bews\b|vital|triage", re.I)

# The Early warning score chart stores, next to each reading, a computed SCORE field ("Pulse rate/ MIN Score",
# "SPO2 score", "Temperature score", "Systolic (mmHg) Score" ...). Those matched the same patterns and, written
# in the same minute, overwrote the real values (Temp 3, Pulse 0, RR 1 ...). Score / points fields are never vitals.
SCORE_RX = re.compile(r"\bscore\b|\bscores\b|\bpoints?\b|\bsc\b|\bews\b|total|trigger|action|respons", re.I)


def vital_label(name, v=None):
    n = str(name).strip().lower()
    if SCORE_RX.search(n) and not SCORE_OK_RX.search(n):
        return None
    for lab, rx in VITALS:
        if re.search(rx, n):
            return lab
    return None


VITAL_RANGE = {"Temp": (25, 45), "Pulse": (20, 300), "RR": (4, 90), "SpO2": (30, 100), "Sys": (30, 300), "Dia": (10, 200),
               "Wt": (0.3, 500), "GCS": (3, 15)}


def vital_class(lab, v):
    """'ok' = a normal reading; 'range' = a number outside the believable range (a typing slip such as Temp 3.7, or an EWS score
    saved under the vital's name); 'noise' = not a measurement at all (a yes/no flag, the AVPU sub-score).
    FIX: 'range' readings used to be thrown away: they were missing from the Vitals tab AND the database AND hidden from the notes
    tabs, so they existed nowhere. They are now kept, listed apart, and never drawn in a chart or used as the latest value."""
    if isinstance(v, bool) or str(v).strip().lower() in ("true", "false", "yes", "no", "none", "nan"):
        return "noise"                                  # a yes/no flag saved under the vital's name is not a number
    if lab == "AVPU" and re.fullmatch(r"\s*-?\d+(\.\d+)?\s*", str(v)):
        return "noise"                                  # 'consciousness 0' is the EWS SUB-SCORE (0 = Alert), not a reading
    r = VITAL_RANGE.get(lab)
    if not r:
        return "ok"
    try:
        x = float(str(v).strip().replace(",", "."))
    except ValueError:
        return "ok"
    return "ok" if r[0] <= x <= r[1] else "range"


def vital_ok(lab, v):
    return vital_class(lab, v) == "ok"


def is_vitals_field(path):
    """True for every field the Vitals tab already shows (readings, their computed scores): hidden from Plan / notes so a
    value is never displayed in two places in two different ways."""
    name = str(path[-1]).strip().lower()
    if vital_label(name):
        return True
    helper = re.search(r"\bscores?\b|\bpoints?\b|\bsc\b|\bews\b|total", name)      # computed helpers; 'action / responses' text stays visible
    return bool(helper) and bool(VITAL_FORM_RX.search(str(path[0])))


def vital_text(v, lab=""):
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    t = str(v)
    if lab == "Pain":                       # 'No Pain(0)' -> 0 , 'Moderate Pain(5)' -> 5
        m = re.search(r"\((\d+)\)\s*$", t)
        return m.group(1) if m else t
    if lab == "AVPU":
        return re.sub(r"\s*ews\s*$", "", t, flags=re.I)
    return t


def latest_vitals(vit):
    """{label: (time, text)}: the newest value of EACH parameter. The overview, the list and the Vitals tab all use this."""
    out = {}
    for t in sorted(vit):
        for lab, v in vit[t].items():
            out[lab] = (t, v)
    return out


CORE_VITALS = ("Temp", "Pulse", "RR", "BP", "SpO2")
EXTRA_VITALS = ("EWS", "GCS", "AVPU", "Pain", "O2 flow", "Wt")


def _bed_label(bed):
    b = str(bed if bed is not None else "").strip()
    return "" if not b else b if b.lower().startswith("bed") else "Bed " + b


def _vflag(k, v, adult=True):
    """'H' / 'L' / '' against adult reference ranges (none for children or for values that are not plain numbers)."""
    if not adult:
        return ""
    try:
        if k == "BP":
            sy, di = [float(x) for x in str(v).split("/")[:2]]
            return "H" if sy > 140 or di > 90 else "L" if sy < 90 or di < 60 else ""
        lo, hi = VITAL_REF.get(k, (None, None))[:2]
        x = float(str(v).split()[0])
        return "H" if hi is not None and x > hi else "L" if lo is not None and x < lo else ""
    except (ValueError, TypeError, IndexError):
        return ""


def latest_vitals_items(vit, adult=True):
    """{'newest': time, 'core': [(label, text, flag, time)], 'extra': [(label, text, time)]}: the newest value of EACH core vital
    (so a lone 'Pain' charted later does not push the real vitals into an 'earlier' list)."""
    lv = dict(latest_vitals(vit))
    if "BP" not in lv and "Sys" in lv and "Dia" in lv:
        lv["BP"] = (max(lv["Sys"][0], lv["Dia"][0]), f"{lv['Sys'][1]}/{lv['Dia'][1]}")
    core = [(k, str(lv[k][1]), _vflag(k, lv[k][1], adult), lv[k][0]) for k in CORE_VITALS if k in lv]
    extra = [(k, vital_text(lv[k][1], k), lv[k][0]) for k in EXTRA_VITALS if k in lv]
    newest = max([c[3] for c in core] or [e[2] for e in extra] or [""])
    return {"newest": newest, "core": core, "extra": extra}


def vit_chips_html(vi):
    if not vi or not (vi["core"] or vi["extra"]):
        return "<span class=k>no vitals recorded</span>"
    nd = vi["newest"][:10]
    unit = {"Temp": "\u00b0C", "Pulse": "/min", "RR": "/min", "SpO2": "%", "BP": ""}
    h = "".join(f"<span class='vc {f}'><small>{E(k)}</small><b>{E(v)}</b>"
                + (f"<i>{dspan(t[:10], True)}</i>" if t[:10] != nd else "") + "</span>" for k, v, f, t in vi["core"])
    h += "".join(f"<span class='vc x'><small>{E(k)}</small><b>{E(v)}</b>" + (f"<i>{dspan(t[:10], True)}</i>" if t[:10] != nd else "") + "</span>"
                 for k, v, t in vi["extra"])
    return h


def latest_vitals_text(vit):
    """The NEWEST reading set only (everything charted within 60 min of the newest time), BP as sys/dia.
    FIX: it used to join the newest value of EACH parameter, so a pulse from days ago sat next to today's BP and looked current.
    Older values are listed separately, after 'earlier:', each with its own date."""
    vi = latest_vitals_items(vit)
    if not (vi["core"] or vi["extra"]):
        return ""
    nd = vi["newest"][:10]
    parts = [f"{k} {v}" + (f" ({t[5:10]})" if t[:10] != nd else "") for k, v, _f, t in vi["core"]]
    text = " \u00b7 ".join(parts) + (f"  ({vi['newest'][5:]})" if parts else "")
    ex = [f"{k} {v}" + (f" ({t[5:10]})" if t[:10] != nd else "") for k, v, t in vi["extra"]]
    return text + ((" | " if parts else "") + " \u00b7 ".join(ex) if ex else "")
    lv = latest_vitals(vit)
    newest = max(t for t, _ in lv.values())
    t0 = _dtm(newest)

    def near(t):
        a_ = _dtm(t)
        return bool(a_ and t0 and abs((t0 - a_).total_seconds()) <= 3600)
    cur = {k: v for k, (t, v) in lv.items() if near(t)}
    bp = cur.get("BP") or (f"{cur['Sys']}/{cur['Dia']}" if "Sys" in cur and "Dia" in cur else "")
    parts = []
    for k, _ in VITALS:
        if k in ("Sys", "Dia"):
            if bp and "BP" not in cur and k == "Sys":
                parts.append(f"BP {bp}")
            elif not bp and k in cur:
                parts.append(f"{k} {cur[k]}")
        elif k in cur:
            parts.append(f"{k} {cur[k]}")
    text = " · ".join(parts) + f"  ({newest[5:]})"
    older = [f"{k} {lv[k][1]} ({lv[k][0][5:10]})" for k, _ in VITALS if k in lv and k not in cur]
    return text + (("  | earlier: " + ", ".join(older)) if older else "")


# ----------------------------------------------------------------- API ----
def backoff(attempt, base=1.5, cap=20.0):
    """Exponential back-off with 'equal jitter' (the AWS / Google SRE recipe): the wait doubles with every failed attempt up to a cap,
    and half of it is random, so parallel workers that failed together do not all come back at the same second and hit the server together."""
    d = min(cap, base * 2 ** (max(1, attempt) - 1))
    return d / 2 + random.uniform(0, d / 2)


def fmt_dur(sec):
    sec = int(max(0, sec))
    h, r = divmod(sec, 3600)
    m, sc = divmod(r, 60)
    return f"{h}:{m:02d}:{sc:02d}" if h else f"{m:02d}:{sc:02d}"


def fmt_size(n):
    for unit, k in (("GB", 2**30), ("MB", 2**20), ("KB", 2**10)):
        if n >= k:
            return f"{n / k:.1f} {unit}"
    return f"{int(n)} B"


def fmt_mb(mb):
    return "?" if mb is None else (f"{mb / 1024:.1f} GB" if mb >= 1024 else f"{mb} MB")


def _short_label(url, params):
    """'.../rest/v1/obs?...startIndex=1200' -> 'obs @1200' (ids removed, short enough for a phone screen)."""
    tail = url.split("/rest/v1/")[-1] if "/rest/v1/" in url else url.rsplit("/", 1)[-1]
    tail = tail.split("?")[0].replace("bahmnicore/", "", 1)
    tail = "/".join(seg for seg in tail.split("/") if not re.fullmatch(r"[0-9a-fA-F-]{30,40}", seg))[-26:] or "request"
    si = (params or {}).get("startIndex")
    return f"{tail} @{si}" if si not in (None, 0, "0") else tail


def ask(prompt=""):
    """input() that keeps the status line out of the prompt while the program waits for you."""
    STATUS.quiet = True
    try:
        return input(prompt)
    finally:
        STATUS.quiet = False
        STATUS.last_out = time.time()


class _Tee:
    """Passes everything through to the real output and only remembers WHEN and HOW the last thing ended
    (so the status line never lands in the middle of another line's text)."""
    def __init__(self, inner, status):
        self._inner, self._status, self.at_start = inner, status, True

    def write(self, text):
        if text:
            self._status.last_out = time.time()
            self.at_start = text.endswith("\n")
        return self._inner.write(text)

    def __getattr__(self, name):
        return getattr(self._inner, name)


class Status:
    """What the program is doing right now, in words a person can use: which requests are waiting and for how long, how many
    requests / MB / errors so far, free RAM, patient x of y. A status line is printed whenever nothing else has been printed
    for `every` seconds, so a long wait (a 50 s lab request) never looks like a freeze. It also keeps the totals for the
    per-patient and final summaries."""

    def __init__(self):
        self.lock = threading.Lock()
        self.t0 = time.time()
        self.requests = self.bytes = self.errors = 0
        self.inflight = {}
        self.phase = "starting"
        self.p_i = self.p_n = 0
        self.p_t0, self.p_req0, self.p_bytes0 = time.time(), 0, 0
        self.last_out = time.time()
        self.last_hb = 0.0
        self.last_rate = (time.time(), 0)
        self.every = 15
        self.gate = None
        self.timeout = None
        self._stop = threading.Event()
        self._tee = None
        self._prev = None
        self._thread = None
        self._tok = 0
        self.quiet = False                 # True while the program waits for the person to type: no status line in the prompt
        self.last_fail = 0.0               # when the last request failed (a pause after it is a retry back-off, not a freeze)

    def begin(self, label):
        with self.lock:
            self._tok += 1
            self.inflight[self._tok] = (label, time.time())
            return self._tok

    def end(self, tok, nbytes, ok):
        with self.lock:
            self.inflight.pop(tok, None)
            self.requests += 1
            self.bytes += nbytes
            if not ok:
                self.errors += 1
                self.last_fail = time.time()

    def patient(self, i, n):
        self.p_i, self.p_n = i, n
        self.p_t0, self.p_req0, self.p_bytes0 = time.time(), self.requests, self.bytes
        self.phase = "downloading"

    def patient_done(self):
        return time.time() - self.p_t0, self.requests - self.p_req0, self.bytes - self.p_bytes0

    def line(self, compact=False):
        now = time.time()
        with self.lock:
            items = sorted(self.inflight.values(), key=lambda x: x[1])
            reqs, errs, nbytes = self.requests, self.errors, self.bytes
        wait = ", ".join(f"{l} {int(now - t)}s" for l, t in items[:3]) + (f" +{len(items) - 3} more" if len(items) > 3 else "")
        if not items and self.last_fail and now - self.last_fail < 60:
            wait = f"pausing before trying again ({int(now - self.last_fail)}s since the last failed request)"
        g = self.gate
        par = f"{g.active}/{g.limit} req" if g else ""
        p = f"patient {self.p_i}/{self.p_n}" if self.p_n else ""
        if compact:
            parts = [fmt_dur(now - self.t0), p.replace("patient ", "p"), ("waiting: " + wait) if items else (wait or self.phase), par, fmt_size(nbytes), f"{reqs} req"]
        else:
            ram = mem_mb()[0]
            parts = [fmt_dur(now - self.t0), p, ("waiting: " + wait) if items else self.phase, par, fmt_size(nbytes),
                     f"RAM {fmt_mb(ram)}", f"{reqs} requests" + (f", {errs} failed" if errs else "")]
            if items and now - items[0][1] > 30 and self.timeout:
                parts.insert(3, f"slow server, not stuck (gives up after {int(self.timeout)} s)")
        return [x for x in parts if x]

    def heartbeat(self):
        cols = shutil.get_terminal_size((100, 24)).columns
        inline = self._tee is not None and not self._tee.at_start      # something is half-written: stay on its line
        parts = self.line(compact=inline or cols < 72)
        if inline:
            print(f" [{' | '.join(parts[:4])}] ", end="", flush=True)
            return
        prefix = ">> " if cols < 60 else "  >> "
        text = prefix + parts[0]
        for part in parts[1:]:                       # most useful first; whatever does not fit the screen is left out
            if len(text) + 3 + len(part) <= cols - 1:
                text += " | " + part
        print(text, flush=True)

    def _run(self):
        while not self._stop.wait(1.0):
            now = time.time()
            if not self.quiet and now - max(self.last_out, self.last_hb) >= self.every:
                self.last_hb = now
                try:
                    self.heartbeat()
                except Exception:
                    pass

    def start(self, api, every):
        self.gate, self.timeout = api.gate, api.timeout[1]
        self.every = every
        if self._thread is None and every and every > 0:
            self._prev = sys.stdout
            self._tee = _Tee(sys.stdout, self)
            sys.stdout = self._tee
            self._stop.clear()
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
            atexit.register(self.stop)

    def stop(self):
        self._stop.set()
        if self._tee is not None and sys.stdout is self._tee:
            sys.stdout = self._prev
        self._tee = None
        self._thread = None


STATUS = Status()


RETRY_AFTER_MAX = 60      # seconds: longest 'Retry-After' wait that is obeyed inside one request


class CappedRetry(Retry):
    def get_retry_after(self, response):
        v = super().get_retry_after(response)
        return None if v is None else min(v, RETRY_AFTER_MAX)


class AdaptiveGate:
    """Limits how many requests are in flight AT ONE TIME, across all threads. This is AIMD (additive increase, multiplicative
    decrease), the rule TCP uses to share a network without collapsing it.
    Goes DOWN (halved) as soon as the server answers 5xx, times out or drops the connection; goes UP by one after a run of
    good answers, never above the ceiling. Every time it has to go down at a level, that level stops being tried (ceiling - 1),
    so it does not bounce between 'fine' and 'overloaded' all day."""

    def __init__(self, start=2, ceiling=4):
        self.cv = threading.Condition()
        self.ceiling = max(1, int(ceiling))
        self.top = self.ceiling                # the tested maximum: the ceiling climbs back towards it after a long calm
        self.calm = 0
        self.limit = max(1, min(int(start), self.ceiling))
        self.active = 0
        self.good = 0
        self.last_bad = 0.0
        self.peak = 0
        self.downs = 0

    def set(self, start, ceiling):
        with self.cv:
            self.ceiling = self.top = max(1, int(ceiling))
            self.limit = max(1, min(int(start), self.ceiling))
            self.cv.notify_all()

    def __enter__(self):
        with self.cv:
            while self.active >= self.limit:
                self.cv.wait(timeout=5)
            self.active += 1
            self.peak = max(self.peak, self.active)
        return self

    def __exit__(self, *exc):
        with self.cv:
            self.active -= 1
            self.cv.notify_all()
        return False

    def ok(self):
        with self.cv:
            self.good += 1
            self.calm += 1
            if self.calm >= 150 and self.ceiling < self.top:      # 150 good answers in a row: the old ceiling may be tried again
                self.ceiling += 1
                self.calm = 0
            if self.good >= 12 and self.limit < self.ceiling:
                self.limit += 1
                self.good = 0
                self.cv.notify_all()
                if self.downs:
                    print(f"\n      (server answering well again: parallel requests -> {self.limit})", flush=True)

    def bad(self):
        with self.cv:
            self.good = 0
            self.calm = 0
            now = time.time()
            if now - self.last_bad < 8 or self.limit <= 1:     # one burst of errors counts once (the window does NOT slide:
                return                                         # errors that go on for longer than 8 s count again)
            self.last_bad = now
            old = self.limit
            self.limit = max(1, self.limit // 2)
            self.ceiling = max(self.limit, min(self.ceiling, old - 1))
            self.downs += 1
            print(f"\n      (server struggling: parallel requests {old} -> {self.limit})", flush=True)


class LoginError(Exception):
    """The server was reached but did not accept the username/password."""


class Bahmni:
    def __init__(self, base, verify, timeout):
        self.base = base.rstrip("/")
        self.timeout = (20, timeout)
        self.gate = AdaptiveGate(2, 4)                         # set properly by tune_apply()
        self.s = requests.Session()
        self.s.verify = verify
        self._cred = None                  # (user, password) of the last good login: used to log in again if the session expires
        self._gen = 0                      # counts logins, so several threads that hit a 401 together log in only once
        self._relock = threading.Lock()
        retry = CappedRetry(total=3, connect=3, read=0, status=3, backoff_factor=3,
                      status_forcelist=(408, 429, 502, 503, 504),
                      allowed_methods=("GET",), respect_retry_after_header=True)
        self.s.mount("https://", HTTPAdapter(max_retries=retry, pool_connections=4, pool_maxsize=16))
        self.s.mount("http://", HTTPAdapter(max_retries=retry, pool_connections=4, pool_maxsize=16))

    def raw(self, url, params=None):
        """One GET through the adaptive gate (all threads share it). Returns the response; the caller decides what a status means."""
        with self.gate:
            tok = STATUS.begin(_short_label(url, params))
            gen = self._gen
            try:
                r = self.s.get(url, params=params, timeout=self.timeout)
                if r.status_code == 401 and self._cred and not url.rstrip("/").endswith("/v1/session") and self._relogin(gen):
                    r = self.s.get(url, params=params, timeout=self.timeout)      # the same request again, with the new session
            except requests.RequestException:
                STATUS.end(tok, 0, False)
                self.gate.bad()
                raise
            STATUS.end(tok, len(r.content), r.status_code < 400)
            # 408/429 are transient too: do not reward the server with a higher
            # concurrency limit when it is timing out or rate-limiting us.
            if r.status_code in (408, 429) or r.status_code >= 500:
                self.gate.bad()
            else:
                self.gate.ok()
            return r

    def _relogin(self, seen_gen):
        """The server answered 401 in the middle of a download (session expired / server restarted): log in again with the same
        username and password and let the caller repeat the request. Only one thread logs in; the others reuse the new session."""
        with self._relock:
            if self._gen != seen_gen:
                return True                                  # another thread already logged in again
            print("\n  (session expired: logging in again ...)", flush=True)
            try:
                self.s.cookies.clear()
                r = self.s.get(f"{self.base}/openmrs/ws/rest/v1/session", params={"v": "custom:(uuid)"},
                               auth=self._cred, timeout=self.timeout)
                ok = r.status_code == 200 and bool(r.json().get("authenticated"))
            except Exception:
                ok = False
            if ok:
                self._gen += 1
                print("  (logged in again, continuing)", flush=True)
            else:
                print("  (could not log in again: the request will be retried by the normal retry rules)", flush=True)
            return ok

    def check_reachable(self):
        u = urlparse(self.base)
        port = u.port or (443 if u.scheme == "https" else 80)
        print(f"Checking connection to {u.hostname}:{port} ...", flush=True)
        try:
            socket.create_connection((u.hostname, port), timeout=10).close()
        except OSError as e:
            sys.exit(f"Cannot reach {u.hostname}:{port} ({e}).\n"
                     "Are you on the hospital Wi-Fi/VPN? Does the page open in your browser?")
        print("  server reachable", flush=True)

    def login(self, user, pw):
        print(f"Logging in as {user} (the server can take up to a minute) ...", flush=True)
        try:
            r = self.s.get(f"{self.base}/openmrs/ws/rest/v1/session",
                           params={"v": "custom:(uuid)"}, auth=(user, pw), timeout=self.timeout)
            if r.status_code in (401, 403):
                raise LoginError(f"server answered {r.status_code}")
            r.raise_for_status()
        except requests.exceptions.RequestException as e:
            sys.exit(f"Login request failed: {str(e)[:200]}\n"
                     "Tips: try again, raise --timeout 300, or try --base http://192.168.10.6")
        if not r.json().get("authenticated"):
            raise LoginError("server says: not authenticated")
        self._cred = (user, pw)
        self._gen += 1
        print(f"  logged in as {user}", flush=True)

    def get(self, path, **params):
        r = self.raw(f"{self.base}/openmrs/ws/rest/v1/{path}", params)
        r.raise_for_status()
        return r.json()

    def get_abs(self, url, **params):
        r = self.raw(url, params)
        r.raise_for_status()
        return r.json()

    def get_all(self, path, page=100, max_pages=100000, slim=None, workers=1, prior=None, sink=None, **params):
        """OpenMRS returns only 50 rows by default, so page through every result.
        Stops if the server ignores paging and repeats itself (no endless loop).
        slim:   function applied to each row as its page arrives.
        workers > 1: pages after the first are requested several at a time (answers are processed in order).
        prior:  rows (already slimmed) saved by an earlier, interrupted run: they are kept and the download continues after them.
        sink:   called with each page of new slimmed rows for immediate checkpointing. The returned list is ALSO collected
                for backward compatibility; sink alone does not make this method memory-bounded.
        A page answered with 500 is retried, then asked for in halves, so one bad row cannot stop the whole list."""
        out, seen = [], set()

        def key_of(r):
            return r.get("uuid") if isinstance(r, dict) and r.get("uuid") else json.dumps(r, sort_keys=True, default=str)

        if prior:
            out.extend(prior)
            seen.update(key_of(r) for r in prior)

        def take(res):
            keys = [key_of(r) for r in res]
            new = [r for r, k in zip(res, keys) if k not in seen]
            seen.update(keys)
            new = [slim(r) for r in new] if slim else new
            out.extend(new)
            if new and sink:
                sink(new)
            return bool(new)

        pg = [page]                                  # page size in use: shrinks when the server is struggling
        cap = [page]                                 # a size that failed is never tried again in this list: growth stops below it

        def fetch(st, lim=None):
            lim = lim or pg[0]
            err, srv, net = None, 0, 0
            while True:
                try:
                    return self.get(path, limit=lim, startIndex=st, **params).get("results", [])
                except requests.HTTPError as e:      # a 500 is often temporary on this server: try again before giving up
                    err = e
                    status = getattr(e.response, "status_code", 0)
                    if status < 500 and status not in (408, 429):
                        raise
                    srv += 1
                    if srv >= 3:
                        break
                    time.sleep(backoff(srv, 1.5, 8))
                except requests.RequestException as e:   # v3y: timeout / connection dropped by the server: this used to abandon the whole list
                    err = e
                    net += 1
                    if net >= 4:
                        raise
                    time.sleep(backoff(net, 5, 20))      # let the server finish what it was doing (jittered)
                    if net >= 2 and lim > 10:            # a smaller page is lighter for the server
                        cap[0] = min(cap[0], lim - 1)    # the size that just failed (and anything bigger) is not tried again
                        lim = max(10, lim // 2)
                        cap[0] = max(10, min(cap[0], lim))
                        pg[0] = min(pg[0], lim)
                        if threading.current_thread() is threading.main_thread():
                            print(f"(server slow: asking {lim} rows at a time)", end=" ", flush=True)
            if lim > 1:                              # still refused: ask for the two halves separately
                h = max(1, lim // 2)
                cap[0] = max(10, min(cap[0], h)) if h >= 10 else cap[0]
                return fetch(st, h) + fetch(st + h, lim - h)
            raise err

        shown = [len(out) // 500]

        def note():
            if threading.current_thread() is threading.main_thread() and len(out) // 500 > shown[0]:
                shown[0] = len(out) // 500
                print(f"      loaded {len(out)} from {path.split('/')[0]} ...", flush=True)

        try:
            first = len(out)
            res = fetch(first)
            if not res or not take(res):
                return out
            note()
            step, start, n = len(res), first + len(res), 1
            w = max(1, int(workers))
            if w == 1:
                ewma = None                           # smoothed seconds per row (EWMA, weight 0.3 on the newest page)
                while n < max_pages:
                    t0 = time.time()
                    cur = pg[0]
                    res = fetch(start)
                    if not res or not take(res):
                        break
                    start += len(res)
                    n += 1
                    note()
                    if len(res) >= cur and pg[0] == cur:     # a full page that needed no retries: learn from its speed
                        spr = (time.time() - t0) / len(res)
                        ewma = spr if ewma is None else 0.3 * spr + 0.7 * ewma
                        if ewma * cur > PAGE_TARGET_S * 1.3 and cur > 10:          # too slow per page: back off at once (multiplicative)
                            pg[0] = max(10, int(PAGE_TARGET_S / ewma) // 5 * 5 or 10)
                            if threading.current_thread() is threading.main_thread():
                                print(f"(pages of {pg[0]} rows, to keep each page near {PAGE_TARGET_S} s)", end=" ", flush=True)
                        elif ewma * (cur + 10) < PAGE_TARGET_S and cur < min(page, cap[0]):     # lots of room: grow slowly (additive)
                            pg[0] = min(page, cap[0], cur + 10)
                return out
            from concurrent.futures import ThreadPoolExecutor
            with QuickPool(max_workers=w) as pool:
                done = False
                while not done and n < max_pages:
                    lim = pg[0]
                    starts = [start + lim * k for k in range(w)]
                    for i_, res in enumerate(list(pool.map(lambda st: fetch(st, lim), starts))):          # processed strictly in page order
                        if not res or not take(res):
                            done = True
                            break
                        start = starts[i_] + len(res)
                        n += 1
                        note()
                        if len(res) < lim:        # short page (last page, or the server gave fewer rows): the later pages of this batch
                            break                 # would leave a gap, so ask again from here (rows already taken are never doubled)
            return out
        except Exception as e:
            e.loaded = len(out)
            raise


# ----------------------------------------------- observation list: small in memory ----
# obs?v=full repeats the SAME full person, concept (all names, descriptions, mappings), location and encounter inside every
# observation, plus URL 'links'. For 3000+ observations that is hundreds of MB and the computer kills the program.
# Each distinct sub-object is now kept ONCE in "_shared" and the observation keeps only a small reference
# (uuid, display, name ...). 'links' / 'resourceVersion' are dropped: they only repeat the uuid as a URL.
OBS_SHARED_KEYS = ("concept", "person", "location", "encounter", "order", "obsGroup", "creator", "changedBy", "voidedBy", "provider")


def _no_links(x):
    if isinstance(x, dict):
        return {k: _no_links(v) for k, v in x.items() if k not in ("links", "resourceVersion")}
    if isinstance(x, list):
        return [_no_links(i) for i in x]
    return x


def make_obs_slimmer(shared):
    def short(v):
        d = {"uuid": v.get("uuid"), "display": v.get("display")}
        for k in ("name", "conceptClass", "datatype", "set"):
            if k in v:
                x = v[k]
                d[k] = (x.get("display") or x.get("name")) if isinstance(x, dict) else x
        return d

    def slim(o):
        if isinstance(o, list):
            return [slim(i) for i in o]
        if not isinstance(o, dict):
            return o
        r = {}
        for k, v in o.items():
            if k in ("links", "resourceVersion"):
                continue
            if k in OBS_SHARED_KEYS and isinstance(v, dict) and v.get("uuid") and len(v) > 3:
                tbl = shared.setdefault(k, {})
                old = tbl.get(v["uuid"])
                if old is None:
                    tbl[v["uuid"]] = _no_links(v)
                    r[k] = short(v)
                elif old.get("display") == v.get("display"):
                    r[k] = short(v)
                else:
                    r[k] = _no_links(v)                # same uuid but different content: keep it inline, nothing is lost
            else:
                r[k] = slim(v)
        return r
    return slim


# ------------------------------------------------------- de-identifying ----
def scrub(x):
    if isinstance(x, dict):
        return {k: scrub(v) for k, v in x.items() if k not in DROP}
    if isinstance(x, list):
        return [scrub(i) for i in x]
    return x


def find_secrets(x, uuid, acc=None):
    """Patient IDs/UUIDs found anywhere in the raw data, so they can be blanked in text too."""
    acc = {uuid} if acc is None else acc
    if isinstance(x, dict):
        for k in ("patientId", "patientUuid"):
            if isinstance(x.get(k), str):
                acc.add(x[k])
        for v in x.values():
            find_secrets(v, uuid, acc)
    elif isinstance(x, list):
        for v in x:
            find_secrets(v, uuid, acc)
    return acc


def redact(data, secrets):
    s = json.dumps(data, default=str)
    for sec in secrets:
        if sec and len(sec) >= 5:
            s = s.replace(sec, "[removed]")
    return json.loads(s)


# ----------------------------------------------------------- collecting ----
def extract_patient_identity(patient_data):
    """Safely extract the patient identity fields requested for local records."""
    patient = patient_data.get("patient") if isinstance(patient_data, dict) else {}
    patient = patient if isinstance(patient, dict) else (patient_data if isinstance(patient_data, dict) else {})
    person = patient.get("person") or {}
    if not isinstance(person, dict):
        person = {}

    preferred_name = person.get("preferredName") or {}
    if not isinstance(preferred_name, dict):
        preferred_name = {}

    given_name = str(preferred_name.get("givenName") or "").strip()
    middle_name = str(preferred_name.get("middleName") or "").strip()
    family_name = str(preferred_name.get("familyName") or "").strip()
    display_name = str(preferred_name.get("display") or person.get("display") or patient.get("display") or "").strip()
    if not display_name:
        display_name = " ".join(x for x in (given_name, middle_name, family_name) if x) or "Unknown"

    patient_identifier = ""
    identifiers = patient.get("identifiers") or []
    if isinstance(identifiers, list):
        preferred = next((x for x in identifiers if isinstance(x, dict) and x.get("preferred") and x.get("identifier")), None)
        first = preferred or next((x for x in identifiers if isinstance(x, dict) and x.get("identifier")), None)
        if first:
            patient_identifier = str(first.get("identifier") or "").strip()

    phone = ""
    attributes = person.get("attributes") or []
    if isinstance(attributes, list):
        for attr in attributes:
            if not isinstance(attr, dict):
                continue
            at = attr.get("attributeType") or {}
            if not isinstance(at, dict):
                at = {}
            if str(at.get("display") or "").strip().lower() == "phone number":
                phone = str(attr.get("value") or "").strip()
                if phone:
                    break

    address = person.get("preferredAddress") or {}
    if not isinstance(address, dict):
        address = {}
    # every person attribute, in the server's own order (Bahmni's patient panel lists them under the birth date)
    attrs = []
    if isinstance(attributes, list):
        for attr in attributes:
            if not isinstance(attr, dict) or attr.get("voided"):
                continue
            at = attr.get("attributeType") or {}
            label = str((at.get("display") if isinstance(at, dict) else "") or "").strip()
            val = attr_value(attr.get("value"))
            if label and val:
                attrs.append([label, val])
    address_line = ", ".join(str(address.get(k)).strip() for k in ("address1", "address2", "cityVillage", "stateProvince", "country")
                             if address.get(k) not in (None, ""))

    return {
        "patient_id": patient_identifier, "name": display_name,
        "given_name": given_name, "middle_name": middle_name, "family_name": family_name,
        "phone": phone, "gender": person.get("gender") or "", "age": person.get("age"),
        "birthdate": clean_date(person.get("birthdate")),
        "birthdate_estimated": person.get("birthdateEstimated"), "birthtime": person.get("birthtime") or "",
        "address": address, "address_line": address_line, "attributes": attrs
    }

ALL_VISITS = 1000        # Bahmni's own dashboard always sends numberOfVisits (6, 5, 4 ...). "No quota" means: ask for far more visits than exist.


def history_params(**params):
    """Build history request parameters. FIX: the number of visits used to be left out when VISITS is None, which only returns
    everything if THIS server treats a missing value as 'all'. Bahmni's own pages always send it, so a big explicit number is the safe way."""
    params["numberOfVisits"] = VISITS if VISITS is not None else ALL_VISITS
    return params


def spool_raw(out, sid, uuid, data):
    """Write the complete server response to disk BEFORE anything is checked, converted or saved to the database,
    so a crash, a Ctrl+C, a database error or an incomplete patient can never lose what was already downloaded."""
    d = Path(out) / "raw_spool" / f"snapshot_{sid}"
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f"{uuid}.json.gz.part"
    final = d / f"{uuid}.json.gz"
    try:
        with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=GZ_LEVEL) as f:
            f.write(json.dumps(data.get("_raw_complete", data), default=str, separators=(",", ":")))
        # Flush file contents before publishing the completed recovery file.
        with open(tmp, "rb") as f:
            os.fsync(f.fileno())
        tmp.replace(final)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        # Continuing here could commit a patient whose only complete recovery copy was never written: fail closed.
        raise DiskError(f"cannot write the recovery copy of {uuid}: {e}") from e


def drop_spool(out, sid, uuid=None):
    """The crash-safety copy is only needed until the patient (or the whole snapshot) is safely in master.db."""
    try:
        d = Path(out) / "raw_spool" / f"snapshot_{sid}"
        if uuid is None:
            shutil.rmtree(d, ignore_errors=True)
        else:
            (d / f"{uuid}.json.gz").unlink(missing_ok=True)
            (d / f"{uuid}.json.gz.part").unlink(missing_ok=True)
            shutil.rmtree(d / f"{uuid}.ckpt", ignore_errors=True)       # the saved parts of the download
    except Exception:
        pass


OBS_LEAN_REP = ("custom:(uuid,display,obsDatetime,value,valueModifier,valueCodedName,comment,accessionNumber,"
                "formFieldPath,formFieldNamespace,status,interpretation,voided,"
                "concept:(uuid,display,name:(display),datatype:(display),conceptClass:(display),set),"
                "person:(uuid),location:(uuid,display),order:(uuid,display),obsGroup:(uuid),groupMembers:(uuid),"
                "encounter:(uuid,display,encounterDatetime,encounterType:(uuid,display),visit:(uuid)),"
                "auditInfo:(creator:(uuid,display),dateCreated,changedBy:(uuid,display),dateChanged))")
OBS_LEAN_INDEX = 3
_LEAN = {"base": None, "rep": None, "done": False}
# core of the lean form + optional pieces; each optional piece is tested alone with a 1-row request (the server answered 400
# to the whole list, so one of them is not accepted on this Bahmni)
_LEAN_CORE = "uuid,display,obsDatetime,value,concept:(uuid,display,name:(display)),person:(uuid),encounter:(uuid,display)"
_LEAN_OPTIONAL = ["valueModifier", "valueCodedName", "comment", "accessionNumber", "formFieldPath", "formFieldNamespace",
                  "status", "interpretation", "voided", "obsGroup:(uuid)", "groupMembers:(uuid)", "location:(uuid,display)",
                  "order:(uuid,display)", "creator:(uuid,display)", "dateCreated", "encounter:(uuid,display,encounterDatetime,encounterType:(uuid,display),visit:(uuid))",
                  "concept:(uuid,display,name:(display),datatype:(display),conceptClass:(display),set)",
                  "auditInfo:(creator:(uuid,display),dateCreated,changedBy:(uuid,display),dateChanged)"]


def find_lean_form(api, uuid):
    """Once per run: which small request form this server accepts. Tests 1-row requests only."""
    if _LEAN["done"]:
        return
    _LEAN["done"] = True
    nv = VISITS if VISITS is not None else 1000
    def ok(base, rep):
        try:
            r = api.get("obs", limit=1, startIndex=0, v="custom:(" + rep + ")", **base)
            return isinstance(r, dict) and "results" in r
        except Exception:
            return False
    for base in (dict(s="byPatientUuid", patient=uuid, numberOfVisits=nv), dict(patient=uuid)):
        if not ok(base, _LEAN_CORE):
            continue
        parts = _LEAN_CORE.split(",")            # (nested parts are kept whole below, see keyed)
        keyed = {"concept": "concept:(uuid,display,name:(display))", "encounter": "encounter:(uuid,display)"}
        core = ["uuid", "display", "obsDatetime", "value", keyed["concept"], "person:(uuid)", keyed["encounter"]]
        refused = []
        for opt in _LEAN_OPTIONAL:
            name = opt.split(":")[0]
            trial = [c for c in core if c.split(":")[0] != name] + [opt] if name in ("concept", "encounter") else core + [opt]
            if ok(base, ",".join(trial)):
                core = trial
            else:
                refused.append(name)
        _LEAN["base"], _LEAN["rep"] = base, "custom:(" + ",".join(core) + ")"
        print(f"(lean observation form accepted" + (f"; server refused: {', '.join(refused)}" if refused else "") + ")",
              end=" ", flush=True)
        return
    print("(no lean observation form is accepted by this server)", end=" ", flush=True)
_OBS_VARIANT = None
_OBS_BAD = set()          # observation request forms that failed in this run: asked last from now on
_DISP_OK = None           # the disposition request that worked: later patients ask only that one first
_DISP_BAD = set()
_ORDERTYPES = None        # the list of order types is the same for every patient: asked once per run
_ORDERTYPE_FAIL = {}      # order type -> number of patients it failed for (after 2, it is not asked again in this run)
_DEPOSIT_FAIL = [0]       # the deposit service: after 2 failures it is not asked again in this run
_HINTS_FILE = None


def hints_load(out):
    """What worked on this server in an earlier run (which observation form / disposition request answered): only the ORDER of
    the requests is remembered, so a request that used to fail is still tried if the others fail too."""
    global _HINTS_FILE, _OBS_VARIANT, _DISP_OK
    _HINTS_FILE = Path(out) / "server_hints.json"
    try:
        h = json.loads(_HINTS_FILE.read_text(encoding="utf-8"))
        if isinstance(h.get("obs_variant4"), int):
            _OBS_VARIANT = h["obs_variant4"]
        if isinstance(h.get("disp_ok"), list) and len(h["disp_ok"]) == 2:
            _DISP_OK = tuple(h["disp_ok"])
    except Exception:
        pass


def hints_save():
    if _HINTS_FILE is None:
        return
    try:
        _HINTS_FILE.write_text(json.dumps({"obs_variant4": _OBS_VARIANT, "disp_ok": list(_DISP_OK) if _DISP_OK else None}),
                               encoding="utf-8")
    except Exception:
        pass


def get_retry(fn, tries=4, label=""):
    """Run one request; retry transient failures (timeouts, 5xx, 408/429) with a short back-off.
    FIX: orders() and all_encounters() below catch errors per item, so grab()'s own retry loop never saw them:
    one transient 500 on any of a patient's ~50 encounters made the whole patient 'NOT APPENDED' with no retry."""
    for attempt in range(1, tries + 1):
        try:
            return fn()
        except Exception as e:
            code = getattr(getattr(e, "response", None), "status_code", None)
            permanent = code is not None and 400 <= code < 500 and code not in (408, 429)
            if attempt >= tries or permanent:
                raise
            time.sleep(backoff(attempt, 2, 8))



# ------------------------------------------- progress saved while a patient is downloading ----
class Ckpt:
    """Every finished part of one patient's download is written to disk at once (ward_data/raw_spool/snapshot_N/<uuid>.ckpt/).
    If the computer runs out of memory, the network drops or you press Ctrl+C, run the same command again the same day (it continues by itself; --resume is only needed for an earlier day):
    parts already on disk are read from there and only the missing rest is requested from Bahmni."""

    def __init__(self, out, sid, uuid):
        self.d = Path(out) / "raw_spool" / f"snapshot_{sid}" / f"{uuid}.ckpt"
        self.d.mkdir(parents=True, exist_ok=True)

    def has(self, name):
        return (self.d / f"{name}.json.gz").exists()

    def save(self, name, obj):
        tmp = self.d / f"{name}.json.gz.part"
        try:
            with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=GZ_LEVEL) as f:
                f.write(json.dumps(obj, default=str, separators=(",", ":")))
            with open(tmp, "rb") as f:
                os.fsync(f.fileno())
            tmp.replace(self.d / f"{name}.json.gz")
        except OSError as e:
            tmp.unlink(missing_ok=True)
            raise DiskError(f"cannot save part {name}: {e}") from e

    def load(self, name):
        try:
            with gzip.open(self.d / f"{name}.json.gz", "rt", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    def append(self, name, rows):
        try:
            with gzip.open(self.d / f"{name}.jsonl.gz", "at", encoding="utf-8", compresslevel=GZ_LEVEL) as f:
                for r in rows:
                    f.write(json.dumps(r, default=str, separators=(",", ":")) + "\n")
        except OSError as e:
            # A page must not be treated as checkpointed when its write failed.
            raise DiskError(f"cannot append to part {name}: {e}") from e

    def rows(self, name):
        """All complete lines saved so far (a line cut off by a crash is ignored)."""
        out = []
        try:
            with gzip.open(self.d / f"{name}.jsonl.gz", "rt", encoding="utf-8") as f:
                for line in f:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        break
        except (OSError, EOFError):
            pass
        return out

    def remove(self, *names):
        for n in names:
            for suffix in (".json.gz", ".jsonl.gz", ".json.gz.part"):
                (self.d / f"{n}{suffix}").unlink(missing_ok=True)

    def count(self):
        return len(list(self.d.glob("*.json.gz"))) + len(list(self.d.glob("*.jsonl.gz")))


def has_error(x):
    return (isinstance(x, dict) and "_error" in x) or (isinstance(x, list) and any(isinstance(i, dict) and "_error" in i for i in x))


def collect(api, uuid, ck=None):
    raw = {}

    lock = threading.Lock()

    def grab(key, fn, announce=True):
        memory_guard(api)                        # v3z: AVAILABLE RAM is re-checked before every part; the smallest settings if it runs out
        t0 = time.time()
        notes = []
        if announce:
            print(f"    {key:<13}...", end=" ", flush=True)
        status = ""
        if ck and ck.has(key):
            raw[key] = ck.load(key)
            if raw[key] is not None:
                with lock:
                    print(f"    {key:<13}... resumed from saved part" if not announce else "resumed from saved part", flush=True)
                return
        for attempt in (1, 2, 3, 4):
            try:
                raw[key] = fn()
                if ck and not has_error(raw[key]):
                    ck.save(key, raw[key])                  # saved the moment it is complete
                status = f"ok ({time.time()-t0:.1f}s)"
                break
            except Exception as e:
                code = getattr(getattr(e, "response", None), "status_code", None)
                permanent = code is not None and 400 <= code < 500 and code not in (408, 429)
                if attempt < 4 and not permanent:   # FIX: a 4xx (e.g. wrong URL) will never succeed; do not wait 18 s on it
                    notes.append(f"retry {attempt}")
                    time.sleep(backoff(attempt, 3, 20))
                    continue
                raw[key] = {"_error": str(e)[:200]}
                status = f"FAILED ({str(e)[:60]})"
                break
        line = (" ".join(notes) + " " if notes else "") + status
        with lock:
            print(line if announce else f"    {key:<13}... {line}", flush=True)

    grab("person", lambda: api.get(
        f"patient/{uuid}",
        v="full"          # everything the server holds about the patient (all names, addresses, identifiers, attributes)
    ))
    grab("visits", lambda: {"results": api.get_all("visit", patient=uuid, includeInactive="true",
         v="custom:(uuid,startDatetime,stopDatetime,visitType:(display),location:(display))")})
    active = next((v for v in (raw["visits"].get("results", []) if isinstance(raw["visits"], dict) else [])
                   if not v.get("stopDatetime")), None)
    if active:
        grab("bed", lambda: api.get("beds", patientUuid=uuid, s="bedDetailsFromVisit",
                                    v="full", visitUuid=active["uuid"]))
    jobs = []          # these requests do not depend on each other: run them together (BAHMNI_WORKERS=1 = one at a time)
    jobs.append(("diagnoses", lambda: api.get("bahmnicore/diagnosis/search", patientUuid=uuid)))
    jobs.append(("programs", lambda: api.get("bahmniprogramenrollment", patient=uuid, v="full")))
    def dispositions():
        # FIX: this endpoint answers 500 unless numberOfVisits is given (Bahmni's own page sends it), so always send one.
        # v3y: the request form that worked for an earlier patient is asked first, forms that failed are asked last, so the
        # server is not asked again for something it already refused.
        global _DISP_OK
        last = None
        combos = []
        for n in ([VISITS] if VISITS is not None else [1000, 100]):      # whole history first; the old number only if refused
            for path, extra in (("bahmnicore/disposition/patientWithLocale", {"locale": "en"}), ("bahmnicore/disposition/patient", {})):
                combos.append((n, path, extra))
        combos.sort(key=lambda c: (0 if _DISP_OK == (c[0], c[1]) else (2 if (c[0], c[1]) in _DISP_BAD else 1)))
        for n, path, extra in combos:
            try:
                res = api.get(path, patientUuid=uuid, numberOfVisits=n, **extra)
                if _DISP_OK != (n, path):
                    _DISP_OK = (n, path)
                    hints_save()
                return res
            except Exception as e:
                last = e
                _DISP_BAD.add((n, path))
        raise last
    jobs.append(("dispositions", dispositions))
    jobs.append(("conditions", lambda: requests_json(api, "emrapi/conditionhistory", patientUuid=uuid)))
    jobs.append(("drugs", lambda: api.get("bahmnicore/drugOrders/prescribedAndActive",
         **history_params(getEffectiveOrdersOnly="false", getOtherActive="true",
                          patientUuid=uuid, preferredLocale="en"))))
    jobs.append(("labs", lambda: api.get("bahmnicore/labOrderResults", **history_params(patientUuid=uuid))))

    def orders():
        global _ORDERTYPES
        res = {}
        if _ORDERTYPES is None:                              # v3y: the same list for every patient -> asked once per run
            _ORDERTYPES = list(api.get_all("ordertype"))
        for t in _ORDERTYPES:
            if _ORDERTYPE_FAIL.get(t["display"], 0) >= 2:    # refused for two earlier patients: not asked again (it stays listed as an error)
                res[t["display"]] = {"_error": "not requested: this order type failed for 2 earlier patients"}
                continue
            try:
                res[t["display"]] = get_retry(lambda t=t: api.get("bahmnicore/orders", **history_params(
                    includeObs="true", orderTypeUuid=t["uuid"], patientUuid=uuid)))
            except Exception as e:
                _ORDERTYPE_FAIL[t["display"]] = _ORDERTYPE_FAIL.get(t["display"], 0) + 1
                res[t["display"]] = {"_error": str(e)[:100]}
        return res
    jobs.append(("orders", orders))
    jobs.append(("observations", lambda: api.get("bahmnicore/observations", **history_params(concept=CONCEPTS,
                                                                  patientUuid=uuid))))
    # Full patient observation history, including form fields/concepts not in CONCEPTS.
    # OpenMRS REST pagination is used here rather than a small "numberOfVisits" limit.
    def all_obs():
        # The obs search with s=byPatientUuid&v=full answers 500 on the very first page on this server.
        # Try other forms of the same request; the first that works is remembered for the next patient.
        global _OBS_VARIANT
        # Bahmni's own patient dashboard calls exactly: obs?s=byPatientUuid&patient=..&numberOfVisits=30&v=visitFormDetails
        # (HTTP 200, pages with startIndex). This handler 500s without numberOfVisits, like the disposition endpoint.
        find_lean_form(api, uuid)
        variants = obs_variants(uuid)   # probe on this server: B, D and A work; the original (no numberOfVisits, v=full) gives 500
        start = _OBS_VARIANT if _OBS_VARIANT is not None else OBS_LEAN_INDEX
        if start == OBS_LEAN_INDEX and not _LEAN["rep"]:
            _OBS_BAD.add(OBS_LEAN_INDEX)
            start = 0
        if start == OBS_LEAN_INDEX and OBS_LEAN_INDEX not in _OBS_BAD:
            try:                      # one-row test of the lean form; if the server refuses it, the older forms are used
                api.get("obs", limit=1, startIndex=0, **{k: v for k, v in variants[OBS_LEAN_INDEX].items() if k != "page"})
            except Exception as e_:
                _OBS_BAD.add(OBS_LEAN_INDEX)
                start = 0
                print(f"(lean observation form refused: {str(e_)[:50]}; using the older form)", end=" ", flush=True)
        saved_variant = ck.load("all_obs_variant") if ck else None
        if _LEAN["rep"] and isinstance(saved_variant, int) and saved_variant != OBS_LEAN_INDEX and ck:
            ck.remove("all_obs", "all_obs_shared", "all_obs_variant")      # auto8: heavy rows on disk are dropped; the lean form is fast
            saved_variant = None
            print("(old heavy observation rows dropped; starting again with the lean form)", end=" ", flush=True)
        if isinstance(saved_variant, int) and 0 <= saved_variant < len(variants):
            start = saved_variant                              # an interrupted download continues with the same request form
        order = variants[start:] + variants[:start]
        order.sort(key=lambda kw: 1 if variants.index(kw) in _OBS_BAD else 0)      # v3y: a form that failed in this run is asked last
        if isinstance(saved_variant, int) and 0 <= saved_variant < len(variants):
            order.sort(key=lambda kw: 0 if variants.index(kw) == saved_variant else 1)      # the form with rows already on disk continues first
        last = None
        queue, resumes = list(order), {}
        while queue:
            kw = queue.pop(0)
            i = variants.index(kw)
            before = [0]
            try:
                shared, prior = {}, []
                if ck:
                    if ck.load("all_obs_variant") == variants.index(kw):
                        prior, shared = ck.rows("all_obs"), (ck.load("all_obs_shared") or {})
                        if prior and not ck.has("all_obs_shared"):      # references without their shared part: cannot be trusted
                            prior = []
                    if not prior:
                        ck.remove("all_obs", "all_obs_shared")
                    ck.save("all_obs_variant", variants.index(kw))
                    if prior:
                        before[0] = len(prior)
                        print(f"(continuing after {len(prior)} saved observations)", end=" ", flush=True)
                sizes = [sum(len(v) for v in shared.values())]

                def sink(rows):                                # every page is on disk before the next one is requested
                    if ck:
                        if sum(len(v) for v in shared.values()) != sizes[0] or not ck.has("all_obs_shared"):
                            sizes[0] = sum(len(v) for v in shared.values())
                            ck.save("all_obs_shared", shared)
                        ck.append("all_obs", rows)
                res = api.get_all("obs", slim=make_obs_slimmer(shared), workers=OBS_WORKERS, prior=prior, sink=sink, **kw)
                if _OBS_VARIANT != variants.index(kw):
                    _OBS_VARIANT = variants.index(kw)
                    hints_save()
                _OBS_BAD.discard(variants.index(kw))
                if ck:
                    ck.remove("all_obs", "all_obs_shared", "all_obs_variant")      # replaced by the finished section
                return {"results": res, "_shared": shared}
            except Exception as e:
                last = e
                _OBS_BAD.add(variants.index(kw))
                code = getattr(getattr(e, "response", None), "status_code", None)
                print(f"(obs form {i+1} failed: {code or str(e)[:40]}" + (f", after {e.loaded} rows" if getattr(e, "loaded", None) is not None else "") + ")", end=" ", flush=True)
                grew = getattr(e, "loaded", 0) > before[0]
                if grew and resumes.get(i, 0) < 4:      # v3y: it got further than last time -> same form again, continuing after the rows already saved
                    resumes[i] = resumes.get(i, 0) + 1
                    _OBS_BAD.discard(i)
                    queue.insert(0, kw)
                    time.sleep(8)
                    continue
                if ck and queue:
                    ck.remove("all_obs", "all_obs_shared", "all_obs_variant")      # rows of a failed form are not mixed with the next form
        raise last
    overlap = OVERLAP_HEAVY and WORKERS > 1
    if WORKERS > 1:
        from concurrent.futures import ThreadPoolExecutor
        with QuickPool(max_workers=min(WORKERS, 3) + (1 if overlap else 0)) as pool:
            futs = []
            if overlap:                           # v3z: only after the server passed the overlap test
                futs.append(pool.submit(grab, "all_observations", all_obs, False))
            for j in sorted([j for j in jobs if j[0] != "labs"], key=lambda j: {"orders": 1, "observations": 2}.get(j[0], 3)):
                futs.append(pool.submit(grab, j[0], j[1], False))
            for f_ in futs:
                f_.result()
        for k in [j[0] for j in jobs] + ["all_observations"]:           # keep the stored order the same as always
            if k in raw:
                raw[k] = raw.pop(k)
    else:
        for k_, f_ in jobs:
            grab(k_, f_)
    if not overlap:
        grab("all_observations", all_obs)            # the biggest request runs alone unless the server passed the overlap test
    lab_pool = lab_fut = None
    if WORKERS > 1:                                  # auto15: the labs request (server-side slow) waits in the background while the encounters download
        lab_job = next((j for j in jobs if j[0] == "labs"), None)
        if lab_job:
            lab_pool = QuickPool(max_workers=1)
            lab_fut = lab_pool.submit(grab, "labs", lab_job[1], False)

    def all_encounters():
        from concurrent.futures import ThreadPoolExecutor
        encs = api.get_all("encounter", patient=uuid,
                           v="custom:(uuid,encounterDatetime,encounterType:(display))")
        # FIX: the patient's whole observation list (downloaded just before) names the encounter every observation belongs to.
        # Any encounter it mentions that the encounter listing did not return used to be missing from every page; now it is fetched too.
        known = {e.get("uuid") for e in encs if isinstance(e, dict)}
        ao = raw.get("all_observations")
        only_in_obs = set()
        for r_ in (ao.get("results", []) if isinstance(ao, dict) else []):
            if isinstance(r_, dict):
                u_ = r_.get("encounterUuid") or (r_.get("encounter") or {}).get("uuid")
                if u_ and u_ not in known:
                    only_in_obs.add(u_)
        if only_in_obs:
            print(f"(+{len(only_in_obs)} encounter(s) found only through the observation list)", end=" ", flush=True)
            encs = list(encs) + [{"uuid": u_, "encounterDatetime": None} for u_ in sorted(only_in_obs)]

        def one(e):
            try:
                return get_retry(lambda: api.get(f"bahmnicore/bahmniencounter/{e['uuid']}", includeAll="true"))
            except Exception as ex:
                return {"_error": str(ex)[:120], "encounterDateTime": e.get("encounterDatetime")}
        have = {r["u"]: r["r"] for r in ck.rows("encounters")} if ck else {}
        todo = [e for e in encs if e["uuid"] not in have]
        if have:
            print(f"(continuing: {len(have)} of {len(encs)} encounters already saved)", end=" ", flush=True)
        n_before = len(have)
        with QuickPool(max_workers=WORKERS) as pool:      # results come back in the original order
            for n, (e, r) in enumerate(zip(todo, pool.map(one, todo)), 1):
                print(f"\r    encounters   ... {n_before + n}/{len(encs)}", end=" ", flush=True)
                have[e["uuid"]] = r
                if ck and not has_error(r):
                    ck.append("encounters", [{"u": e["uuid"], "r": r}])       # on disk at once
        res = [have[e["uuid"]] for e in encs]
        if ck and not has_error(res):
            ck.remove("encounters")                                 # replaced by the finished section
        return res
    grab("encounters", all_encounters)
    if lab_fut is not None:
        lab_fut.result()
        lab_pool.shutdown(wait=True)
        for k in [j[0] for j in jobs] + ["all_observations", "encounters"]:      # same stored order as always
            if k in raw:
                raw[k] = raw.pop(k)
    identity = extract_patient_identity(raw.get("person") or {})
    try:     # Bahmni's patient panel shows 'Deposit Amount' (plain number). Not a failure of the patient if it is unavailable.
        if identity.get("patient_id") and _DEPOSIT_FAIL[0] < 2:
            rr = api.raw(f"{api.base}/openmrs/ws/rest/v1/bahmnicore/depositStatusService",
                         {"patientId": identity["patient_id"]})
            rr.raise_for_status()
            identity["deposit"] = float(str(rr.text).strip().strip('"'))
    except Exception:
        identity["deposit"] = None
        _DEPOSIT_FAIL[0] += 1
    secrets = find_secrets(raw, uuid)
    cleaned = {}
    for k_ in list(raw):                 # v3z: one section at a time -> the temporary copies are only as big as the biggest section
        cleaned[k_] = redact(scrub(raw[k_]), secrets)
        if LOW_MEM:
            gc.collect()
    # Patient identifiers are intentionally retained as the local record key;
    # do not let generic secret redaction erase the separately extracted ID.
    cleaned["_patient_identity"] = identity
    # Keep the complete server response separately for the requested full-data archive.
    # This may contain direct identifiers and must be protected as sensitive health data.
    cleaned["_raw_complete"] = raw
    return cleaned


def obs_variants(uuid):
    """The request forms of the full observation list (also used by the server test)."""
    nv = VISITS if VISITS is not None else 1000
    # Bahmni's own patient dashboard calls exactly: obs?s=byPatientUuid&patient=..&numberOfVisits=30&v=visitFormDetails
    return [
        dict(page=OBS_PAGE, s="byPatientUuid", patient=uuid, numberOfVisits=nv, v="full"),
        dict(page=OBS_PAGE, patient=uuid, v="full"),
        dict(page=OBS_PAGE, s="byPatientUuid", patient=uuid, numberOfVisits=nv, v="visitFormDetails"),
        # v3z-auto6: LEAN form (index 3, asked first). Same observations, same fields, but the server sends each nested object
        # (person, encounter, location, concept ...) as a small reference instead of the full copy repeated in every row.
        # v=full was ~280 KB per observation (1.4 GB for one patient); this is a few hundred bytes per observation.
        dict(page=max(OBS_PAGE, 100), **(_LEAN["base"] or dict(s="byPatientUuid", patient=uuid, numberOfVisits=nv)),
             v=_LEAN["rep"] or OBS_LEAN_REP),
    ]


def requests_json(api, path, **params):  # emrapi lives outside /v1/
    return api.get_abs(f"{api.base}/openmrs/ws/rest/{path}", **params)


# ------------------------------------------------------ images / files ----
_TS_RE = re.compile(r"(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d)(?::\d\d(?:\.\d+)?)?\s*(Z|[+-]\d\d:?\d\d)?")


def ts(x):
    """Cached front door of _ts (the profile showed 3.7 million calls, each running strptime and a locale lookup)."""
    try:
        return _ts_cached(x)
    except TypeError:                       # unhashable input
        return _ts(x)


@functools.lru_cache(maxsize=1000000)
def _ts_cached(x):
    return _ts(x)


def _ts(x):
    """-> 'YYYY-MM-DD HH:MM' in HOSPITAL time. Epoch milliseconds and any time with a UTC offset are converted to
    hospital time (the old version used the computer's own time zone, which moved times across midnight)."""
    if x in (None, ""):
        return ""
    if isinstance(x, (int, float)) and not isinstance(x, bool) and x > 1e10:
        return datetime.fromtimestamp(x / 1000, HOSPITAL_TZ).strftime("%Y-%m-%d %H:%M")
    if isinstance(x, str):
        m = _TS_RE.match(x.strip())
        if m:
            if m[3]:
                z = m[3]
                off = timedelta(0) if z == "Z" else (1 if z[0] == "+" else -1) * timedelta(
                    hours=int(z[1:3]), minutes=int(z[-2:]))
                t = datetime(int(m[1][:4]), int(m[1][5:7]), int(m[1][8:10]), int(m[2][:2]), int(m[2][3:5]), tzinfo=timezone(off))
                return t.astimezone(HOSPITAL_TZ).strftime("%Y-%m-%d %H:%M")
            return f"{m[1]} {m[2]}"
    return str(x)


def clean_date(x):
    """'1961-03-10T00:00:00.000+0300' / epoch ms / '1961-03-10' -> '1961-03-10' (hospital time, no clock part). '' if no date.
    FIX: the birth date used to be shown exactly as the server sends it ('1961-03-10T00:00:00.000+0300')."""
    if x in (None, ""):
        return ""
    m = _DATE_RE.match(ts(x).strip())
    return m.group(0) if m else ""


ATTR_LABELS = {"CBHIExpiryDate": "CBHI expiry", "CBHIID": "CBHI ID", "Disablity Status": "Disability status",
               "Disability Status": "Disability status"}      # how Bahmni's own attribute names are shown
PAY_ATTRS = ("PaymentMethod", "CreditInformation")            # shown together as 'Payment method', like Bahmni's patient panel


def attr_value(v):
    if isinstance(v, dict):
        v = v.get("display") or v.get("name") or ""
    v = str(v if v is not None else "").strip()
    return clean_date(v) if re.match(r"\d{4}-\d{2}-\d{2}T", v) else v      # date attributes: no clock part


def find_files(d):
    out = {}
    labs = d.get("labs")
    for r in (labs.get("results", []) if isinstance(labs, dict) else []):
        if r.get("uploadedFileName"):
            out[r["uploadedFileName"]] = dict(kind="lab", rel=r["uploadedFileName"],
                                              label=r.get("testName") or "lab report",
                                              date=ts(r.get("resultDateTime"))[:10])

    def walk(o, label=""):
        if isinstance(o, dict):
            c = o.get("concept") if isinstance(o.get("concept"), dict) else {}
            concept_name = c.get("name") or label
            concept_class = str(c.get("conceptClass") or "").strip().lower()
            lab = concept_name or ("Radiology" if concept_class == "radiology" else label)
            cands = [o.get("value")]
            if isinstance(o.get("complexData"), dict):
                cands += [o["complexData"].get(k) for k in ("data", "value", "path")]
            # Known complex-observation values plus file-like metadata fields. Only paths
            # with recognizable file extensions are treated as downloadable files.
            for key in ("value", "data", "path", "uri", "url", "file", "fileName",
                        "filePath", "filename", "contentUri", "attachment", "imagePath"):
                v = o.get(key)
                if isinstance(v, str):
                    cands.append(v)
            for v in cands:
                if isinstance(v, str):
                    candidate = v.strip()
                    # Keep only relative server paths or same-server paths; do not follow
                    # arbitrary external URLs found in clinical text.
                    parsed = urlparse(candidate)
                    rel = parsed.path if parsed.scheme in ("http", "https") else candidate
                    if FILE_RE.search(rel):
                        # fetch_files always downloads this relative path from the configured
                        # Bahmni base URL, never from an arbitrary host embedded in a record.
                        out[rel] = dict(kind="obs", rel=rel,
                                        label=lab, date=ts(o.get("observationDateTime"))[:10])
            for v in o.values():
                walk(v, lab)
        elif isinstance(o, list):
            for v in o:
                walk(v, label)
    walk(d.get("encounters"))
    walk(d.get("orders"))
    walk(d.get("all_observations"))
    walk(d.get("observations"))
    return list(out.values())


_MAGIC = ((b"\xff\xd8\xff", ".jpg"), (b"\x89PNG\r\n\x1a\n", ".png"), (b"GIF8", ".gif"), (b"%PDF", ".pdf"), (b"BM", ".bmp"),
          (b"II*\x00", ".tif"), (b"MM\x00*", ".tif"), (b"DICM", ".dcm"))
_CTYPE = {"image/jpeg": ".jpg", "image/jpg": ".jpg", "image/png": ".png", "image/gif": ".gif", "image/webp": ".webp",
          "image/bmp": ".bmp", "image/tiff": ".tif", "image/svg+xml": ".svg", "application/pdf": ".pdf"}
FILE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".jfif", ".svg", ".avif", ".pdf", ".dcm",
             ".doc", ".docx", ".xls", ".xlsx", ".txt", ".csv"}


def sniff_ext(content, ctype=""):
    """The real file type from the bytes (then the server's Content-Type): files without / with a wrong extension still open."""
    head = content[:16]
    if head[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"
    for sig, ext in _MAGIC:
        if head.startswith(sig):
            return ext
    return _CTYPE.get(str(ctype).split(";")[0].strip().lower(), "")


def saved_name(w, patient_id, patient_name, content, ctype):
    """date_patient_label_file.ext : only the middle is shortened, the extension is always kept (it used to be cut off)."""
    base = os.path.basename(w["rel"])
    stem, ext = os.path.splitext(base)
    real = sniff_ext(content, ctype)
    if real and ext.lower() not in FILE_EXTS | {".jpeg"}:
        ext = real
    elif real in (".jpg", ".png", ".gif", ".webp", ".pdf") and ext.lower() != real and not (real == ".jpg" and ext.lower() in (".jpeg", ".jfif")):
        ext = real                                   # extension says one thing, the bytes another: trust the bytes
    clean = lambda x: re.sub(r"[^\w.\-]+", "_", str(x)).strip("_")
    head = f"{clean(w['date'])}_{clean(patient_id)}_{clean(patient_name)}_{clean(w['label'])}_{clean(stem)}"
    return head[:150 - len(ext)] + ext


def _file_urls(base, rel, bases):
    """Every address a saved picture / document can have on the Bahmni server, most likely first (no duplicates).
    The stored path may or may not already start with the folder name (document_images/, uploaded_results/ ...)."""
    rel = rel.lstrip("/")
    known = ("document_images", "uploaded_results", "patient_images")
    urls = []
    for k in known:
        if rel.startswith(k + "/"):
            urls.append(f"{base}/{quote(rel)}")
            rel = rel[len(k) + 1:]
            break
    elif_openmrs = rel.startswith("openmrs/")
    if elif_openmrs:
        urls.append(f"{base}/{quote(rel)}")
    for b in list(bases) + [k for k in known if k not in bases]:
        urls.append(f"{base}/{b}/{quote(rel)}")
    return list(dict.fromkeys(urls))


def fetch_files(api, wanted, folder, meta=None):
    from concurrent.futures import ThreadPoolExecutor
    meta = meta or {}
    patient_name = safe(meta.get("name") or "Unknown")
    patient_id = safe(meta.get("patient_id") or "NoID")
    idx_path = Path(folder).parent.parent / "file_cache_index.json"
    try:
        idx = json.loads(idx_path.read_text(encoding="utf-8"))
    except Exception:
        idx = {}
    lock = threading.Lock()
    dirty = [False]
    claimed = {}                         # name -> source: two DIFFERENT files may never be written to the same name by two threads at once

    def one(w):
        rel = w["rel"].lstrip("/")
        bases = ["uploaded_results", "document_images"] if w["kind"] == "lab" else ["document_images", "uploaded_results"]
        got = None
        ik = f"{Path(folder).name}|{rel}"
        hit = idx.get(ik)
        if hit and (Path(folder) / hit["name"]).exists() and (Path(folder) / hit["name"]).stat().st_size == hit["size"] > 0:
            return {**w, "file": hit["name"]}        # already on disk from an earlier run -> not requested again
        for url in _file_urls(api.base, rel, bases):
            try:
                r = api.raw(url)
                if r.status_code == 200 and r.content and "text/html" not in r.headers.get("Content-Type", ""):
                    name = saved_name(w, patient_id, patient_name, r.content, r.headers.get("Content-Type", ""))
                    old = Path(folder) / name
                    with lock:
                        same = old.exists() and old.stat().st_size == len(r.content)
                        clash = name in claimed and claimed[name] != rel and not same
                        claimed.setdefault(name, rel)
                    if same:
                        got = name                   # identical file already saved: nothing is written twice
                    elif clash:                      # another file of this patient is being written under this very name
                        got = save_file(old.with_name(f"{old.stem}_{hashlib.md5(rel.encode()).hexdigest()[:6]}{old.suffix}"), r.content).name
                    else:
                        got = save_file(old, r.content).name
                    with lock:
                        idx[ik] = {"name": got, "size": len(r.content)}
                        dirty[0] = True
                    r = None
                    break
            except requests.RequestException:
                pass
        return {**w, "file": got}

    uniq = list({w["rel"].lstrip("/"): w for w in reversed(wanted)}.values())[::-1]     # each distinct file once
    n = max(1, min(FILE_WORKERS, len(uniq)))
    if n == 1:
        got_by = {w["rel"].lstrip("/"): one(w) for w in uniq}
    else:
        with QuickPool(max_workers=n) as pool:
            got_by = dict(zip([w["rel"].lstrip("/") for w in uniq], pool.map(one, uniq)))
    saved = [{**w, "file": got_by[w["rel"].lstrip("/")]["file"]} for w in wanted]       # same order as 'wanted'
    if dirty[0]:
        try:
            idx_path.write_text(json.dumps(idx), encoding="utf-8")
        except Exception:
            pass
    return saved


# --------------------------------------------------------------- HTML ----
E = html.escape

def _safe_cache(maxsize):
    """lru_cache that quietly calls the function again when an argument cannot be hashed (a list / dict)."""
    def deco(fn):
        c = functools.lru_cache(maxsize=maxsize)(fn)

        @functools.wraps(fn)
        def w(*a):
            try:
                return c(*a)
            except TypeError:
                return fn(*a)
        w.cache_clear = c.cache_clear
        return w
    return deco


_MEMO = {}


def memo_d(fn):
    """Per-patient cache: the same patient is asked the same question many times while one page is built (every tab,
    the list, the overview ...). Keyed by the patient's data object; cleared after each patient (see build_views)."""
    @functools.wraps(fn)
    def wrap(d, *a):
        k = (fn.__name__, id(d), a)
        hit = _MEMO.get(k)
        if hit is not None and hit[0] is d:
            return hit[1]
        r = fn(d, *a)
        _MEMO[k] = (d, r)
        return r
    return wrap


def val(v):
    if isinstance(v, dict):
        return v.get("shortName") or v.get("name") or v.get("display") or json.dumps(v)
    return v


def _flat(o, path=(), root_cls=None):
    """Yields ((time, path, value, class, abnormal), uuid-of-that-observation)."""
    if o.get("voided"):      # includeAll=true also returns deleted/corrected entries (old BP values etc.): never show them
        return
    c = o.get("concept") or {}
    name = c.get("shortName") or c.get("name") or o.get("conceptNameToDisplay") or "?"
    root_cls = root_cls or c.get("conceptClass")
    here = path + (name,)
    members = o.get("groupMembers") or []
    if members:
        for m in members:
            yield from _flat(m, here, root_cls)
    elif o.get("value") not in (None, ""):
        v = val(o["value"])
        if isinstance(v, float) and v.is_integer():
            v = int(v)                                   # 71.0 is shown as 71 on every tab
        if isinstance(v, str):
            v = v.replace("\r\n", "\n").replace("\r", "\n")   # nothing else is changed: spaces/indents stay
        yield ((ts(o.get("observationDateTime") or o.get("encounterDateTime")), here, v,
                root_cls, bool(o.get("abnormal") or o.get("isAbnormal"))), str(o.get("uuid") or ""))


_FLATC = {}
_FLATC_N = [0]


def _flat_cached(o):
    """Every top-level observation is flattened by many tabs; do it once. Bounded: dropped when it holds ~400k rows."""
    hit = _FLATC.get(id(o))
    if hit is not None and hit[0] is o:
        return hit[1]
    r = list(_flat(o))
    if _FLATC_N[0] > 400000:
        _FLATC.clear()
        _FLATC_N[0] = 0
    _FLATC[id(o)] = (o, r)
    _FLATC_N[0] += len(r) + 1
    return r


def flat_obs(o, path=(), root_cls=None):
    if not path and root_cls is None:
        for t, _u in _flat_cached(o):
            yield t
        return
    for t, _u in _flat(o, path, root_cls):
        yield t


def flat_obs_all(obs_list):
    """Every observation of these top-level observations, in order.
    FIX: identical-looking rows were merged (dict.fromkeys), so two real entries with the same time, field and value (a repeated
    row in a form, the same fluid charted twice) became one. Now an entry is skipped only when it is the SAME server observation
    (same uuid). Without a uuid the old rule (same time, field and value = one) is kept, because nothing else can tell them apart."""
    seen = set()
    for o in obs_list:
        for t, u in _flat_cached(o):
            key = ("u", u) if u else ("t", t)
            if key in seen:
                continue
            seen.add(key)
            yield t


def encounters_of(d):
    return [e for e in (d.get("encounters") if isinstance(d.get("encounters"), list) else []) if "observations" in e]


@memo_d
def all_diagnoses(d):
    """Diagnoses from the diagnosis search AND from every encounter, de-duplicated."""
    seen = {}

    def add(x):
        if not isinstance(x, dict) or x.get("voided"):       # a deleted diagnosis is never shown (same rule as deleted observations)
            return
        name = val(x.get("codedAnswer")) or x.get("freeTextAnswer") or "?"
        dt = ts(x.get("diagnosisDateTime"))[:10]
        # FIX: the key was only (name, day), so PRESUMED -> CONFIRMED (or PRIMARY -> SECONDARY) on one day kept only the first
        seen.setdefault((str(name), dt, str(x.get("order") or ""), str(x.get("certainty") or ""), str(val(x.get("diagnosisStatusConcept")) or "")),
                        [dt, name, x.get("order"), x.get("certainty"), val(x.get("diagnosisStatusConcept")) or "", x.get("comments") or ""])
    for x in (d.get("diagnoses") if isinstance(d.get("diagnoses"), list) else []):
        add(x)
    for e in encounters_of(d):
        for x in e.get("bahmniDiagnoses") or []:
            add(x)
    return sorted(seen.values(), key=lambda r: str(r[0]), reverse=True)


HIST_RX = re.compile(r"history|allerg|social|surgical|family|past medical|comorbid", re.I)


@memo_d
def dx_who(d):
    """{(name, day, order, certainty): who recorded it} - Bahmni returns the doctor with each diagnosis."""
    out = {}
    items = list(d.get("diagnoses") if isinstance(d.get("diagnoses"), list) else [])
    for e in encounters_of(d):
        items += e.get("bahmniDiagnoses") or []
    for x in items:
        if not isinstance(x, dict) or x.get("voided"):
            continue
        name = val(x.get("codedAnswer")) or x.get("freeTextAnswer") or "?"
        p = (x.get("providers") or [{}])[0]
        who = x.get("creatorName") or (p.get("name") if isinstance(p, dict) else "") or ""
        out.setdefault((str(name), ts(x.get("diagnosisDateTime"))[:10], str(x.get("order") or ""), str(x.get("certainty") or "")), who)
    return out


def dx_html(d):
    """Diagnoses as cards: the date is written once; the comment keeps its own lines; Bahmni's '~Main' marker is not a comment."""
    rows, who = all_diagnoses(d), dx_who(d)
    if not rows:
        return "<p class=none>None recorded</p>"
    out, cur = [], None
    for dt, name, order, cert, status, comment in rows:
        if dt != cur:
            out.append(f"<div class=dxday>{E(str(dt) or 'Date unknown')}</div>")
            cur = dt
        order, cert, status = (str(x) if x not in (None, "None") else "" for x in (order, cert, status))
        c = str(comment or "").replace("\r\n", "\n").replace("\r", "\n")
        lines = [ln for ln in c.split("\n") if ln.strip() != "~Main"]
        c = "\n".join(lines).strip()
        main = order.upper() == "PRIMARY" or "~Main" in str(comment or "")
        badges = "".join(f"<span class='dxb {cls}'>{E(t)}</span>" for t, cls in (
            (order.title() if order else "", "o-" + order.upper()), (cert.title() if cert else "", "c-" + cert.upper()),
            (status, "st")) if t)
        by = who.get((str(name), str(dt), order, cert), "")
        out.append(f"<div class='dxc{' main' if main else ''}'><div class=dxh><b>{E(str(name))}</b>{badges}</div>"
                   + (f"<div class=dxby>recorded by {E(by)}</div>" if by else "")
                   + (f"<div class=dxn><span class=fk>Comment</span><div class=txt>{E(c)}</div></div>" if c else "") + "</div>")
    return "<div class=dxlist>" + "".join(out) + "</div>"


def history_rows(d):
    """Latest recorded value of every history-type field, across all visits."""
    best = {}
    for e in encounters_of(d):
        for o in e.get("observations") or []:
            for dt, path, v, cls, ab in flat_obs(o):
                if cls in SKIP_CLASSES or not any(HIST_RX.search(x) for x in path):
                    continue
                if path not in best or dt > best[path][0]:
                    best[path] = (dt, v)
    forms = {}
    for path, (dt, v) in sorted(best.items()):
        forms.setdefault(path[0], []).append((" › ".join(path[1:]), v, dt[:10]))
    return forms


def check_summary(d):
    encs = d.get("encounters") if isinstance(d.get("encounters"), list) else []
    obs = sum(len(list(flat_obs(o))) for e in encs for o in (e.get("observations") or []))
    counts = {"Diagnoses": len(all_diagnoses(d)), "Drugs": len(all_drugs(d)),
              "Lab results": len((d.get("labs") or {}).get("results", [])) if isinstance(d.get("labs"), dict) else 0,
              "Visits": len((d.get("visits") or {}).get("results", [])) if isinstance(d.get("visits"), dict) else 0,
              "Encounters": sum(1 for e in encs if "observations" in e),
              "Encounters failed": sum(1 for e in encs if "_error" in e),
              "Observations": obs}
    errors = [f"{k}: {v['_error']}" for k, v in d.items() if isinstance(v, dict) and "_error" in v]
    return counts, errors


def table(headers, rows, cls=""):
    if not rows:
        return "<p class=none>None recorded</p>"
    h = "".join(f"<th>{E(str(x))}</th>" for x in headers)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<div class='scroll tscroll'><table class='{cls}'><tr>{h}</tr>{b}</table></div>"


def day_table(headers, items, cls=""):
    """items = [(day 'YYYY-MM-DD', [cells])] in the order to show. The day is written ONCE as a band; the rows under it
    show only the time and the values."""
    if not items:
        return "<p class=none>None recorded</p>"
    h = "".join(f"<th>{E(str(x))}</th>" for x in headers)
    b, cur = "", None
    for day, cells in items:
        if day != cur:
            try:
                wd = datetime.strptime(day, "%Y-%m-%d").strftime("%a")
            except ValueError:
                wd = ""
            b += f"<tr class=dayrow><td colspan={len(headers)}>{E(day or 'Date unknown')}{(' · ' + wd) if wd else ''}</td></tr>"
            cur = day
        b += "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    return f"<div class='scroll tscroll'><table class='{cls}'><tr>{h}</tr>{b}</table></div>"


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def section(title, body, open_=True, anchor=None, at="", sub=""):
    a = (f" id='{anchor}'" if anchor else "") + (f" data-at='{E(at, quote=True)}'" if at else "")
    return (f"<details{a} {'open' if open_ else ''}><summary>{E(title)}"
            + (f"<small class=ssub>{E(sub)}</small>" if sub else "") + f"</summary>{body}</details>")


def natkey(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(s))]


def safe(x):
    return re.sub(r"[^\w.\- ]+", "_", str(x)).strip() or "x"


def file_dirname(meta, code=""):
    """Folder of a patient's saved images / documents:  files/<Name>_<PatientID>/  (the patient ID keeps two people with the
    same name apart). Without a name it stays files/<PatientID>/. Older ID-only folders are moved here by every build."""
    meta = meta or {}
    name = re.sub(r"\s+", "_", safe(meta.get("name") or ""))[:40].strip("_.")
    pid = safe(meta.get("patient_id") or code or "NoID")
    return f"{name}_{pid}" if name and name.lower() not in ("unknown", "x") and name != pid else pid


def bed_info(d):
    br = (d.get("bed") or {}).get("results", []) if isinstance(d.get("bed"), dict) else []
    if not br:
        return "No room", "?"
    b = br[0]
    return ((b.get("physicalLocation") or {}).get("name") or "No room"), str(b.get("bedNumber") or "?")


def bed_section(d):
    br = (d.get("bed") or {}).get("results", []) if isinstance(d.get("bed"), dict) else []
    if br:
        return ((br[0].get("physicalLocation") or {}).get("parentLocation") or {}).get("name") or ""
    return ""


@memo_d
def vitals_readings(d):
    """EVERY vital reading as {dt, lab, text, ok}. Encounters first; the patient's separate observation list adds a reading only
    where no encounter holds that vital at that minute. Only exact repeats (same minute, vital and value) are merged.
    FIX: two different values of one vital in the same minute used to overwrite each other (last one won)."""
    out, seen, have = [], set(), set()

    def add(dt, lab, v, fill_only):
        k = vital_class(lab, v)
        if k == "noise":
            return
        text = vital_text(v, lab)
        if (dt, lab, text) in seen or (fill_only and (dt, lab) in have):
            return
        seen.add((dt, lab, text))
        out.append({"dt": dt, "lab": lab, "text": text, "ok": k == "ok"})

    for e in encounters_of(d):
        for o in e.get("observations") or []:
            for dt, path, v, cls, ab in flat_obs(o):
                if cls in SKIP_CLASSES:
                    continue
                lab = vital_label(path[-1])
                if lab:
                    add(dt, lab, v, False)
    have = {(r["dt"], r["lab"]) for r in out}
    extra = d.get("observations")
    for o in (extra if isinstance(extra, list) else []):
        if not isinstance(o, dict):
            continue
        try:
            for dt, path, v, cls, ab in flat_obs(o):
                if cls in SKIP_CLASSES:
                    continue
                lab = vital_label(path[-1])
                if lab and dt:
                    add(dt, lab, v, True)
        except Exception:
            continue
    return out


def vitals_by_time(d):
    """{time: {vital: text}} of the believable readings. Two different values of one vital in the same minute are BOTH shown
    ('72 / 74'); charts and the latest value use the first number."""
    vit = {}
    for r in vitals_readings(d):
        if r["ok"]:
            cell = vit.setdefault(r["dt"], {})
            cell[r["lab"]] = f"{cell[r['lab']]} / {r['text']}" if r["lab"] in cell else r["text"]
    return vit


def vitals_flagged(d):
    """[(time, vital, value as entered)] of readings outside the believable range, newest first."""
    return sorted(((r["dt"], r["lab"], r["text"]) for r in vitals_readings(d) if not r["ok"]), reverse=True)


def all_dispositions(d):
    out, seen = [], set()
    items = d.get("dispositions") if isinstance(d.get("dispositions"), list) else []
    items = list(items) + [e["disposition"] for e in encounters_of(d) if isinstance(e.get("disposition"), dict)]
    for x in items:
        if not isinstance(x, dict):
            continue
        name = x.get("conceptName") or x.get("code") or "?"
        dt = ts(x.get("dispositionDateTime"))
        if (name, dt) in seen:
            continue
        seen.add((name, dt))
        extra = "; ".join(str(val(o.get("value"))) for o in (x.get("additionalObs") or []) if isinstance(o, dict))
        out.append([dt, name, extra])
    return sorted(out, reverse=True)


@memo_d
def glance_data(d):
    """The few facts you look for first: diagnoses, active drugs, abnormal labs, allergy/history."""
    dx = []
    for dt, name, order, cert, status, comment in all_diagnoses(d):
        tag = " ".join(x for x in (str(order or ""), str(cert or ""), str(status or "")) if x and x != "None")
        dx.append((str(name), tag))
    dx.sort(key=lambda x: ("PRIMARY" not in x[1].upper(), "RULED" in x[1].upper()))
    drugs = [f"{r[1]} {r[2]} {r[3]} {r[4]}".replace("  ", " ").strip() + (" — ON HOLD" if r[9] == "ON HOLD" else " — not started" if r[9] == "SCHEDULED" else "")
             for r in all_drugs(d) if r[0] == "ACTIVE"]
    lrows = lab_list(d)                    # same flags (H / L / A) as the Labs tab
    last = max([(r["got"] or r["sent"])[:10] for r in lrows] or [""])
    arows = [r for r in lrows if r["flag"] and (r["got"] or r["sent"])[:10] == last]
    abn = [f"{r['test']}: {r['q']}{r['res']} {r['unit']}".strip() for r in arows]
    abn_f = [r["flag"] for r in arows]
    allergy = [f"{k or f}: {v}" for f, items in history_rows(d).items() for k, v, _ in items
               if re.search("allerg", f + " " + k, re.I)]
    return {"dx": dx, "drugs": drugs, "abn": abn, "abn_f": abn_f, "abn_date": last, "allergy": allergy}


def glance_html(g):
    def col(title, items, empty):
        li = "".join(f"<li>{x}</li>" for x in items) or f"<li class=none>{empty}</li>"
        return f"<div class=gl><h5>{title}</h5><ul>{li}</ul></div>"
    return ("<div class=glance>"
            + col("Diagnoses", [(f"<b>{E(n)}</b>" if "PRIMARY" in t.upper() else E(n)) + (f" <small class=k>{E(t)}</small>" if t else "")
                                for n, t in g["dx"]], "none recorded")
            + col("Active drugs", [E(x) for x in g["drugs"]], "none active")
            + col(f"Abnormal labs ({E(g['abn_date'])})" if g["abn_date"] else "Abnormal labs", [f"<span class='gab {f_}'>{E(x)}</span>{FLAG_CHIP.get(f_, '')}" for x, f_ in zip(g["abn"], g["abn_f"])], "none abnormal")
            + col("Allergy / key history", [E(x) for x in g["allergy"]], "none recorded") + "</div>")


def search_text(d, extra):
    """Every word a person might search for (diagnoses, drugs, labs, notes, dates in BOTH calendars)."""
    parts = [str(x) for x in extra]
    for r in all_diagnoses(d):
        parts += [str(x) for x in r if x]
    for x in drug_orders(d):
        parts += [str(x[k]) for k in ("name", "form", "strength", "route", "frequency", "instructions", "reason",
                                      "prescriber", "start", "stop", "state", "stopped_by", "hold_note") if x[k]]
    for f, items in history_rows(d).items():
        parts += [f] + [f"{k} {v}" for k, v, _ in items]
    for r in (d.get("labs") or {}).get("results", []) if isinstance(d.get("labs"), dict) else []:
        parts += [str(r.get(k) or "") for k in ("testName", "panelName", "result", "notes")] + [ts(r.get("resultDateTime"))]
    for e in encounters_of(d):
        parts += [ts(e.get("encounterDateTime")), str(e.get("encounterType") or "")]
        for o in e.get("observations") or []:
            for dt, path, v, cls, ab in flat_obs(o):
                parts += [" ".join(path), str(v), dt]
    for tname, lst in (d.get("orders") or {}).items() if isinstance(d.get("orders"), dict) else []:
        for o in (lst if isinstance(lst, list) else []):
            if isinstance(o, dict):
                parts += [tname, str((o.get("concept") or {}).get("name") or o.get("display") or "")]
    for r in all_dispositions(d):
        parts += [str(x) for x in r]
    text = " ".join(parts).lower()
    for dt in set(_DATE_RE.findall(text)):                 # a date typed in either calendar finds the patient
        iso = "-".join(dt)
        parts += [eth_iso(iso), eth_long(iso).lower(), iso]
    return " ".join(sorted(set(" ".join(parts).lower().split())))


def patient_meta(label, d, ward, place=None):
    person = ((d.get("person") or {}).get("person")) or {}
    identity = d.get("_patient_identity") or {}
    if not isinstance(identity, dict):
        identity = {}
    room, bed = bed_info(d)
    section = bed_section(d)
    if place:  # the ward's own bed layout (same as the system's ward view) wins
        room, bed = place[0], place[1]
        section = place[2] if len(place) > 2 else section
    if section == (ward or ""):
        section = ""
    dx = all_diagnoses(d)
    primary = next((r[1] for r in dx if str(r[2]).upper() == "PRIMARY"), dx[0][1] if dx else "")
    visits = (d.get("visits") or {}).get("results", []) if isinstance(d.get("visits"), dict) else []
    active = next((v for v in visits if not v.get("stopDatetime")), None)
    admitted, day = "", ""
    if active:
        admitted = ts(active["startDatetime"])[:10]
        day = admit_day(admitted)
    res = (d.get("labs") or {}).get("results", []) if isinstance(d.get("labs"), dict) else []
    last = max([ts(r.get("resultDateTime") or r.get("accessionDateTime"))[:10] for r in res] or [""])
    abn = 0
    encs = sorted((ts(e.get("encounterDateTime")) for e in encounters_of(d)), reverse=True)
    vit = vitals_by_time(d)
    latest_v = latest_vitals_text(vit)
    _age0 = (identity.get("age") if identity.get("age") is not None else person.get("age"))
    try:
        _adult = _age0 is None or int(re.match(r"\s*(\d+)", str(_age0))[1]) >= 16
    except (TypeError, ValueError):
        _adult = True
    vit_items = latest_vitals_items(vit, _adult)
    g = glance_data(d)
    abn = len(g["abn"])
    sexw = {"M": "male", "F": "female"}.get(str(person.get("gender") or "?")[:1].upper(), "")
    search = search_text(d, [ward or "", section, room, f"bed {bed}", sexw, label, admitted,
                             identity.get("patient_id", ""), identity.get("name", ""),
                             identity.get("given_name", ""), identity.get("middle_name", ""),
                             identity.get("family_name", ""), identity.get("phone", "")])
    return {"label": label, "patient_id": identity.get("patient_id") or "",
            "name": identity.get("name") or "Unknown",
            "given_name": identity.get("given_name") or "", "middle_name": identity.get("middle_name") or "",
            "family_name": identity.get("family_name") or "", "phone": identity.get("phone") or "",
            "birthdate": clean_date(identity.get("birthdate") or person.get("birthdate")),
            "birthdate_estimated": identity.get("birthdate_estimated") if identity.get("birthdate_estimated") is not None else person.get("birthdateEstimated"),
            "birthtime": identity.get("birthtime") or person.get("birthtime") or "",
            "address": identity.get("address") or {}, "address_line": identity.get("address_line") or "",
            "attributes": identity.get("attributes") or [], "deposit": identity.get("deposit"),
            "sex": str(person.get("gender") or identity.get("gender") or "?")[:1].upper(), "age": identity.get("age") if identity.get("age") is not None else person.get("age", "?"),
            "dx_n": max(len(g["dx"]) - 1, 0), "search": search, "vit_items": vit_items, "allergy": g["allergy"], "dx_all": g["dx"],
            "ward": ward or "Ward", "section": section, "room": room, "bed": bed, "primary": primary, "admitted": admitted,
            "day": day, "drugs": sum(1 for r in all_drugs(d) if r[0] == "ACTIVE"), "abn": abn,
            "last_lab": last, "last_note": encs[0] if encs else "", "vitals": latest_v}


# ------------------------------------------- note topics: CC, HPI, history, exam, plan ----
# Which form field belongs to which tab. The FIRST rule that matches a field name wins (the form's own name is
# ignored). Run  python bahmni_round_tool_v3j.py fields  to see how YOUR hospital's fields are sorted, then edit here.
NOTE_TABS = [
    ("hpi", "HPI", r"\bhpi\b|\bhopi\b|history of (the )?(present|presenting)|(present|presenting) (illness|history)"),
    ("cc", "CC", r"chief complaint|presenting complaint|^cc$|\bc\.c\b|^complaints?\b|reason for (visit|admission)"),
    ("hx", "History", r"history|allerg|social|surgical|family|past medical|\bpmh\b|\bpsh\b|comorbid|medication|obstetric|"
                      r"menstrual|immuni[sz]|transfus|habit|smok|alcohol"),
    ("exam", "Exam", r"exam|physical|general appearance|\bros\b|review of system|heent|\bcvs\b|cardio|chest|lung|resp|abdom|"
                     r"\bcns\b|neuro|msk|skin|systemic|inspection|palpation|auscultation|percussion|\bgcs\b|conscious"),
    ("plan", "Plan", r"\bplan\b|assessment|impression|management|advice|follow.?up|treatment|progress|\bsoap\b|discharge|disposition|"
                     r"recommend|counsel|referral|therapy"),
]

TOPIC_TITLES = {"cc": "Chief complaint (CC)", "hpi": "History of present illness (HPI)", "hx": "History (past / drug / family / social)",
                "exam": "Examination / review of systems", "plan": "Assessment and plan"}

TOPIC_ORDER = ("cc", "hpi", "hx", "exam", "plan")


PLAN_LEAF = re.compile(r"\bplan\b|assessment|impression|advice|follow.?up|discharge|\bsoap\b|management|disposition|recommend|counsel|referral", re.I)


def topic_of(path):
    """Tab key for one observation path (form, section, ..., field).
    A field that is itself a plan / assessment / advice / follow-up / discharge item (or sits under a heading with the word
    'plan') goes to Plan first, so 'Examination > Treatment plan' is not lost in Exam. Otherwise outer names are tried first."""
    names = [str(x).strip() for x in (path[1:] or path)]
    if PLAN_LEAF.search(names[-1]) or any(re.search(r"\bplan\b", n, re.I) for n in names):
        return "plan"
    for n in [str(x).strip().lower() for x in (path[1:] or path)]:
        for key, _, rx in NOTE_TABS:
            if re.search(rx, n):
                return key
    return "other"


_DUR_UNITS = [(r"min(ute)?s?|mins?", 1), (r"h(ou)?rs?|hours?|h", 60), (r"days?|d", 1440), (r"weeks?|wks?|w", 10080),
              (r"months?|mos?", 43200), (r"years?|yrs?|y", 525600)]
_DUR_VAL = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*(" + "|".join(u for u, _ in _DUR_UNITS) + r")\.?\s*$", re.I)


def _unit_minutes(u):
    for rx, m in _DUR_UNITS:
        if re.fullmatch(rx, str(u).strip().lower()):
            return m
    return None


def duration_text(n, unit):
    """60 min or less -> minutes; over 60 min -> hours; over 72 h -> days; over 1 month -> months; over 1 year -> years."""
    m = _unit_minutes(unit)
    try:
        mins = float(str(n).replace(",", ".")) * m
    except (TypeError, ValueError):
        return None
    if not m:
        return None
    if mins <= 60:
        x, u = mins, "minute"
    elif mins <= 72 * 60:
        x, u = mins / 60, "hour"
    elif mins <= 43200 * 1.0 + 1:          # up to 30 days (one month)
        x, u = mins / 1440, "day"
    elif mins <= 525600:
        x, u = mins / 43200, "month"
    else:
        x, u = mins / 525600, "year"
    x = round(x, 1)
    t = str(int(x)) if x == int(x) else str(x)
    return f"{t} {u}{'' if x == 1 else 's'}"


def fix_durations(items):
    """items = [(label, value, abnormal)]. A duration written as 'number + separate unit field' or as '90 minutes' is
    re-expressed in the most readable unit (see duration_text). The separate unit field is merged into the number."""
    out, drop = list(items), set()
    for i, (lab, v, ab) in enumerate(items):
        parent, _, leaf = lab.rpartition(" › ")
        if re.search(r"duration|how long|since", leaf, re.I) and not re.search(r"unit", leaf, re.I) \
                and re.fullmatch(r"\s*\d+(?:[.,]\d+)?\s*", str(v)):
            for j, (lab2, v2, _) in enumerate(items):
                if j == i or j in drop or lab2.rpartition(" › ")[0] != parent:
                    continue
                if (re.search(r"unit", lab2, re.I) or _DUR_VAL.match("1 " + str(v2))) and _unit_minutes(v2):
                    t = duration_text(v, v2)
                    if t:
                        out[i], drop = (lab, t, ab), drop | {j}
                    break
        elif isinstance(v, str) and _DUR_VAL.match(v):
            m = _DUR_VAL.match(v)
            t = duration_text(m[1], m[2])
            if t:
                out[i] = (lab, t, ab)
    return [x for k, x in enumerate(out) if k not in drop]


@memo_d
def note_entries(d):
    """{topic: [entry, ...]} - every topic newest encounter first. entry = {dt, etype, loc, items=[(label, text, abnormal)]}"""
    out = {k: [] for k in TOPIC_ORDER + ("other",)}
    for e in sorted(encounters_of(d), key=lambda e: str(e.get("encounterDateTime") or ""), reverse=True):
        got = {}
        for o in e.get("observations") or []:
            for dt, path, v, cls, ab in flat_obs_all([o]):
                if cls in SKIP_CLASSES or ADMIN_RX.search(path[0]) or is_vitals_field(path):
                    continue
                got.setdefault(topic_of(path), []).append((" › ".join(path[1:]), v, ab))
        for key, items in got.items():
            items = fix_durations(items)
            out[key].append({"dt": ts(e.get("encounterDateTime")), "etype": str(e.get("encounterType") or ""),
                             "loc": str(e.get("locationName") or ""), "items": items})
    return out


# the Plan tab is split into sub-sections (first match wins, innermost field name first)
PLAN_GROUPS = [
    ("dc", "Discharge plan", r"discharge|disposition|expected"),
    ("fu", "Follow-up and advice", r"follow.?up|advice|counsel|educat|appointment|referral|recommend|instruction|review"),
    ("as", "Assessment", r"assessment|impression|diagnos|summary|progress|\bsoap\b"),
    ("rx", "Treatment and care plan", r"\bplan\b|management|treatment|therapy|intervention|medication|prescri|order|investigation|"
                                      r"nursing|midwifery|care|nutrition|monitor"),
]


def plan_group(label):
    for n in reversed([x.strip().lower() for x in str(label).split("›")]):
        for key, _, rx in PLAN_GROUPS:
            if re.search(rx, n):
                return key
    return "ot"


def plan_sections(items):
    """[(key, title, [items])] in a fixed order: assessment, treatment, follow-up, discharge, other."""
    by = {}
    for it in items:
        by.setdefault(plan_group(it[0]), []).append(it)
    order = [("as", "Assessment"), ("rx", "Treatment and care plan"), ("fu", "Follow-up and advice"),
             ("dc", "Discharge plan"), ("ot", "Other plan notes")]
    return [(k, t_, by[k]) for k, t_ in order if k in by]


def plan_body(en):
    """One encounter's plan, split into labelled sub-sections."""
    return "".join(f"<div class='pgrp pg-{k}'><h4>{E(t_)}</h4>"
                   + "".join(f"<div class=fld>{('<span class=fk>' + E(l) + '</span>') if l else ''}"
                             f"{txt_html(v, ab)}</div>" for l, v, ab in its)
                   + "</div>" for k, t_, its in plan_sections(en["items"]))


def plan_html(ents, d):
    """Plan tab: diagnoses (assessment) -> latest plan by sub-section -> what is running now -> earlier plans."""
    g = glance_data(d)
    dx = "".join(f"<li>{'<b>' + E(n) + '</b>' if 'PRIMARY' in t_.upper() else E(n)}{(' <small class=k>' + E(t_) + '</small>') if t_ else ''}</li>"
                 for n, t_ in g["dx"])
    h = f"<h3>{E(TOPIC_TITLES['plan'])}</h3>"
    h += f"<div class='ent pgrp pg-dx'><h4>Diagnoses</h4>{('<ul>' + dx + '</ul>') if dx else '<p class=none>None recorded</p>'}</div>"
    if not ents:
        return h + "<p class=none>No assessment / plan recorded</p>"
    h += (f"<div class='ent latest'><div class=eh><span class=tag>Latest plan</span>{entry_head(ents[0])}</div>"
          f"{plan_body(ents[0])}</div>")
    if g["drugs"]:
        h += ("<div class='ent pgrp pg-run'><h4>Running now (Drug Chart)</h4><ul>"
              + "".join(f"<li>{E(x)}</li>" for x in g["drugs"]) + "</ul></div>")
    if len(ents) > 1:
        h += f"<div class=earlier>Earlier plans ({len(ents) - 1})</div>"
        for en in ents[1:]:
            first = re.sub(r"\s+", " ", _uuid_plain(str(en["items"][0][1]))).strip()
            h += (f"<details class=old><summary>{entry_head(en)} <small class=k>{E(first[:90])}{'…' if len(first) > 90 else ''}</small></summary>"
                  f"<div class=ent>{plan_body(en)}</div></details>")
    return h


def drugchart_value_html(v):
    """The nurses' Drug Chart is stored as JSON text. Show it as a table (drug, dose, route, frequency, times given) instead."""
    if not isinstance(v, str) or not v.lstrip().startswith("[") or '"medication"' not in v:
        return ""
    try:
        meds = json.loads(v)
        assert isinstance(meds, list)
    except Exception:
        return ""
    rows = []
    for m in meds:
        if not isinstance(m, dict) or not m.get("medication"):
            continue
        L = _chart_line(m["medication"])
        slots = ""
        for t in m.get("time") or []:
            if not isinstance(t, dict):
                continue
            g = str(t.get("given") or "").strip().upper()
            hh = E(_hhmm(t.get("toBeGiven")))
            why = str(t.get("reason") or "").strip()
            c, ch = ("G", "\u2713") if g == "YES" else ("N", "\u2717") if g == "NO" else ("", "\u00b7")
            slots += f"<span class='mk {c}' title='{E(why, quote=True)}'>{hh}{ch}</span>"
        st = str(m.get("status") or "").strip()
        extra = " \u00b7 ".join(x for x in (STATUS_LABEL.get(st.lower(), st), str(m.get("note") or m.get("reason") or "").strip()) if x)
        prn = ' <span class="pill PRN">PRN</span>' if L['prn'] else ''
        dose_s = E((L['dose'] + ' ' + L['units']).strip()) or _DASH
        route_s = E(L['route']) or _DASH
        freq_s = E(L['freq']) or _DASH
        slots_s = slots or '<span class=nr>' + _DASH + '</span>'
        rows.append(f"<tr><td data-l=Drug><b>{E(L['name'])}</b>{prn}</td>"
                    f"<td data-l=Dose>{dose_s}</td><td data-l=Route>{route_s}</td>"
                    f"<td data-l=Frequency>{freq_s}</td><td class=sl data-l=Times>{slots_s}</td>"
                    f"<td class=ex data-l=Note>{E(extra)}</td></tr>")
    if not rows:
        return ""
    return ("<div class='scroll dcw'><table class=dctab><tr><th>Drug</th><th>Dose</th><th>Route</th><th>Frequency</th><th>Times</th>"
            "<th>Status / note</th></tr>" + "".join(rows) + "</table></div>"
            "<p class=legend><span class='mk G'>06:00\u2713</span> given \u00b7 <span class='mk N'>14:00\u2717</span> not given \u00b7 "
            "<span class=mk>18:00\u00b7</span> not marked yet</p>")


_UUID_TOK = re.compile(r"\b([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})_([^\s,;]+)")
_UUID_LABEL = {}


def _set_uuid_labels(d):
    """uuid -> readable name, from this patient's own drug orders and other orders."""
    _UUID_LABEL.clear()
    try:
        for x in drug_orders(d):
            if x.get("uuid"):
                _UUID_LABEL[str(x["uuid"]).lower()] = " ".join(str(x[k]) for k in ("name", "dose", "dose_units", "route", "frequency") if x.get(k) not in (None, "")).strip()
        for lst in ((d.get("orders") or {}).values() if isinstance(d.get("orders"), dict) else []):
            for o in (lst if isinstance(lst, list) else lst.get("results", []) if isinstance(lst, dict) else []):
                if isinstance(o, dict) and o.get("uuid"):
                    _UUID_LABEL.setdefault(str(o["uuid"]).lower(), str((o.get("concept") or {}).get("name") or o.get("display") or ""))
    except Exception:
        pass


def _uuid_name(u):
    return _UUID_LABEL.get(u.lower()) or f"item \u2026{u[-6:]}"


def _uuid_plain(v):
    """Text form for one-line previews: 'Ceftriaxone 1 g (Tizita), ...'."""
    if not isinstance(v, str) or "_" not in v:
        return v
    return _UUID_TOK.sub(lambda m: f"{_uuid_name(m[1])} ({m[2]})", v)


def uuid_tokens_html(v):
    if not isinstance(v, str) or "_" not in v or not _UUID_TOK.search(v):
        return ""
    if _UUID_TOK.sub("", v).strip(" ,;\n\t"):          # mixed with other text: keep the text, only replace the ids
        return f"<div class=txt>{E(_uuid_plain(v))}</div>"
    return "<ul class=utok>" + "".join(f"<li><b>{E(_uuid_name(u))}</b> <span class=by>\u00b7 {E(w)}</span></li>" for u, w in _UUID_TOK.findall(v)) + "</ul>"


def txt_html(v, ab=False):
    return drugchart_value_html(v) or uuid_tokens_html(v) or f"<div class='txt{' ab' if ab else ''}'>{E(str(v))}</div>"


def _short_val(v):
    t = str(v if v is not None else "")
    return 0 < len(t) <= 14 and "\n" not in t and not t.lstrip().startswith("[")


def entry_body(en):
    """One encounter's text for a topic. Text is kept EXACTLY as typed (new lines and indentation) by the .txt style."""
    return "".join(f"<div class='fld{' sh' if _short_val(v) else ''}'>{('<span class=fk>' + E(k) + '</span>') if k else ''}{txt_html(v, ab)}</div>"
                   for k, v, ab in en["items"])


def entry_head(en):
    return f"<b>{E(en['dt'])}</b> <small class=k>{E(en['etype'])}{(' · ' + E(en['loc'])) if en['loc'] else ''}</small>"


def topic_html(ents, what):
    """Latest entry first (highlighted), then every earlier one listed below it, newest to oldest."""
    if not ents:
        return f"<p class=none>No {E(what)} recorded</p>"
    h = f"<div class='ent latest'><div class=eh><span class=tag>Latest</span>{entry_head(ents[0])}</div>{entry_body(ents[0])}</div>"
    if len(ents) > 1:
        h += f"<div class=earlier>Earlier ({len(ents) - 1})</div>"
        for en in ents[1:]:
            first = re.sub(r"\s+", " ", _uuid_plain(str(en["items"][0][1]))).strip()
            h += (f"<details class=old><summary>{entry_head(en)} <small class=k>{E(first[:90])}{'…' if len(first) > 90 else ''}</small></summary>"
                  f"<div class=ent>{entry_body(en)}</div></details>")
    return h


# ------------------------------------------------------------ laboratory ----
def _num(x):
    m = re.match(r"^\s*[<>≤≥]?\s*(-?\d+(?:\.\d+)?)", str(x if x is not None else ""))
    return float(m[1]) if m else None


@functools.lru_cache(maxsize=200000)
def _dtm(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def tat(a, b):
    """Turn-around time between two 'YYYY-MM-DD HH:MM' strings."""
    x, y = _dtm(a), _dtm(b)
    if not x or not y or y < x:
        return ""
    m = int((y - x).total_seconds() // 60)
    return f"{m // 1440}d {m % 1440 // 60}h" if m >= 1440 else f"{m // 60}h {m % 60:02d}m" if m >= 60 else f"{m}m"



def _numq(x):
    """'7.4' -> (7.4, '')   '<0.5' -> (0.5, '<')   '1,200' -> (1200, '')   '120/80', '1:64', '5-10', 'Positive' -> (None, '')"""
    m = re.match(r"^\s*([<>≤≥]=?)?\s*(-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?)\s*(.*)$", str(x if x is not None else ""))
    if not m:
        return None, ""
    if re.match(r"[/:\-–]\s*\d", m[3]):
        return None, ""                       # a ratio, titre, range or BP - not one number
    return float(m[2].replace(",", "")), (m[1] or "")


_LAB_SHOWN = {"result", "minNormal", "maxNormal", "abnormal", "resultDateTime", "accessionDateTime", "preferredPanelName",
              "panelName", "preferredTestName", "testName", "testUnitOfMeasurement", "notes", "referredOut"}


def _lab_extra(r):
    """Every other filled-in field of a lab result (who ordered / resulted it, comments, report file ...), as 'name: value'.
    Technical ids are left out; nothing the server sent is dropped otherwise."""
    out = []
    for k, v in r.items():
        if k in _LAB_SHOWN or v in (None, "", [], {}) or v is False or re.search(r"uuid|(^|[a-z])Id$|^id$|^links?$", k, re.I):
            continue
        if isinstance(v, dict):
            v = v.get("display") or v.get("name") or v.get("value") or ""
        elif isinstance(v, list):
            v = ", ".join(str(x.get("display") or x.get("name") or x) if isinstance(x, dict) else str(x) for x in v)
        if v in (None, ""):
            continue
        label = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(k)).replace("_", " ").strip().lower()
        out.append(f"{label}: {'yes' if v is True else v}")
    return "; ".join(out)


def _bahmni_test_rank(d):
    """Position of every test in Bahmni's own tabular lab view (labOrderResults.tabularResult.orders), when the server sent it."""
    labs = d.get("labs") if isinstance(d.get("labs"), dict) else {}
    tab = labs.get("tabularResult") if isinstance(labs.get("tabularResult"), dict) else {}
    rk = {}
    for i, o in enumerate(tab.get("orders") or []):
        if isinstance(o, dict):
            for k in ("testName", "testOrderLabel", "preferredTestName", "name", "label"):
                n = str(o.get(k) or "").strip().lower()
                if n:
                    rk.setdefault(n, i)
    return rk


@memo_d
def lab_list(d):
    res = (d.get("labs") or {}).get("results", []) if isinstance(d.get("labs"), dict) else []
    rk = _bahmni_test_rank(d)
    out = []
    for i_, r in enumerate(res):        # i_ = position in the server's own list = the order Bahmni shows (panels, then tests)
        got, sent = ts(r.get("resultDateTime")), ts(r.get("accessionDateTime"))
        s = "" if r.get("result") is None else str(r.get("result"))
        lo, hi = _num(r.get("minNormal")), _num(r.get("maxNormal"))
        v, q = _numq(r.get("result"))
        flag = ""
        if v is not None:
            if q in (">", "≥", ">="):                       # '>200' is at least 200
                flag = "H" if hi is not None and v >= hi else ""
            elif q in ("<", "≤", "<="):                     # '<0.5' is at most 0.5
                flag = "L" if lo is not None and v <= lo else ""
            else:
                flag = "H" if hi is not None and v > hi else "L" if lo is not None and v < lo else ""
        if not flag and r.get("abnormal"):
            flag = "A"
        rng = f"{r.get('minNormal')}–{r.get('maxNormal')}" if lo is not None and hi is not None else \
            f"≤ {r.get('maxNormal')}" if hi is not None else f"≥ {r.get('minNormal')}" if lo is not None else ""
        out.append({"sent": (sent or got)[:16], "got": got[:16], "panel": str(r.get("preferredPanelName") or r.get("panelName") or "Other tests"),
                    "test": str(r.get("preferredTestName") or r.get("testName") or "?").strip(), "res": s, "num": v, "q": q, "flag": flag,
                    "unit": str(r.get("testUnitOfMeasurement") or ""), "rng": rng, "lo": lo, "hi": hi, "notes": str(r.get("notes") or ""),
                    "ext": bool(r.get("referredOut")), "ord": i_, "extra": _lab_extra(r),
                    "trk": min([rk[n] for n in (str(r.get("preferredTestName") or "").strip().lower(), str(r.get("testName") or "").strip().lower())
                                if n in rk], default=None)})
    return out


def lab_order(rows):
    """Panel and test order exactly as the server lists them (first appearance), NOT alphabetical.
    -> ({panel: rank}, {(test, unit): rank})"""
    prank, trank = {}, {}
    for r in sorted(rows, key=lambda r: (r["trk"] if r.get("trk") is not None else 10 ** 6, r["ord"])):   # Bahmni's own order first
        prank.setdefault(r["panel"], len(prank))
        trank.setdefault((r["test"], r["unit"]), len(trank))
    return prank, trank


def bp_series(vit):
    """[(time, systolic, diastolic)] from Sys / Dia readings (or a 'BP 120/80' reading), every time point, oldest first."""
    out = []
    for dt in sorted(vit):
        m, sy, di = vit[dt], None, None
        mm = re.match(r"\s*(\d{2,3})\s*[/\\-]\s*(\d{2,3})", str(m.get("BP", "")))
        if mm:
            sy, di = float(mm[1]), float(mm[2])
        if m.get("Sys") is not None and _num(m.get("Sys")) is not None:
            sy = _num(m["Sys"])
        if m.get("Dia") is not None and _num(m.get("Dia")) is not None:
            di = _num(m["Dia"])
        if sy is not None or di is not None:
            out.append((dt, sy, di))
    return out


def bp_chart(vit):
    """ONE graph with both lines (systolic and diastolic), time-scaled, every reading, drawn in with a short animation."""
    pts = bp_series(vit)
    if not pts:
        return ""
    W, H, L, R, T, B = 640, 240, 42, 16, 16, 36
    vals = [v for _, a, b in pts for v in (a, b) if v is not None]
    lo, hi = int((min(vals) - 6) // 10 * 10), int(-(-(max(vals) + 6) // 10) * 10)
    lo, hi = min(lo, 50), max(hi, 130)
    ts_ = [_dtm(dt) for dt, _, _ in pts]
    ok = all(ts_)
    t0, t1 = (ts_[0], ts_[-1]) if ok else (None, None)
    span = ((t1 - t0).total_seconds() if ok else 0) or 1
    n = len(pts)

    def X(i):
        if n == 1:
            return (L + W - R) / 2
        return L + ((ts_[i] - t0).total_seconds() / span if ok else i / (n - 1)) * (W - L - R)

    def Y(v):
        return T + (hi - v) / (hi - lo) * (H - T - B)
    step = 10 if hi - lo <= 80 else 20 if hi - lo <= 160 else 40
    g = ""
    for v in range(lo, hi + 1, step):
        g += f"<line class=gr x1={L} x2={W - R} y1={Y(v):.1f} y2={Y(v):.1f} /><text class=ax x={L - 6} y={Y(v):.1f} dy=4 text-anchor=end>{v}</text>"
    idx = sorted({0, n - 1} | {round(k * (n - 1) / 4) for k in range(5)}) if n > 1 else [0]
    for i in idx:
        g += f"<text class=ax x={X(i):.1f} y={H - 12} text-anchor=middle>{dsvg(pts[i][0][:10])}</text>"
    line = {}
    for key, k in (("bps", 1), ("bpd", 2)):
        xy = [(X(i), Y(p[k])) for i, p in enumerate(pts) if p[k] is not None]
        if len(xy) > 1:
            g += f"<polyline class='ln {key}' pathLength=1 points='{' '.join(f'{x:.1f},{y:.1f}' for x, y in xy)}' />"
        for i, p in enumerate(pts):
            if p[k] is not None:
                _s = "–" if p[1] is None else (int(p[1]) if p[1] == int(p[1]) else p[1])
                _d = "–" if p[2] is None else (int(p[2]) if p[2] == int(p[2]) else p[2])
                g += (f"<circle class='dot {key}' cx={X(i):.1f} cy={Y(p[k]):.1f} r=3.6 data-i={i} "
                      f"data-d='{E(p[0], quote=True)}' data-v='{_s}/{_d} mmHg'></circle>")
    sy, di = pts[-1][1], pts[-1][2]
    latest = f"{int(sy) if sy is not None else '–'}/{int(di) if di is not None else '–'}"
    return ("<div class=bpbox><div class=bph role=button tabindex=0 data-vit='Sys,Dia,BP' title='Tap: big graph with every blood-pressure reading'><b>Blood pressure</b> <span class='lg bps'>● Systolic</span> <span class='lg bpd'>● Diastolic</span>"
            f"<span class=k>latest <b>{latest}</b> mmHg · {E(pts[-1][0])} · {n} reading{'s' if n != 1 else ''}</span></div>"
            f"<svg class='bpchart ix' tabindex=0 viewBox='0 0 {W} {H}' role=img aria-label='Blood pressure over time'>{g}</svg></div>")


VITAL_REF = {"Temp": (36.1, 37.5, "\u00b0C", "Temperature"), "Pulse": (60, 100, "bpm", "Pulse"), "RR": (12, 20, "/min", "Respiratory rate"),
             "SpO2": (95, 100, "%", "Oxygen saturation (SpO\u2082)"), "Sys": (90, 140, "mmHg", "Systolic blood pressure"),
             "Dia": (60, 90, "mmHg", "Diastolic blood pressure"), "Wt": (None, None, "kg", "Weight"), "GCS": (None, None, "", "Glasgow Coma Scale")}


def _vmin(dt):
    t = _dtm(dt)
    return t.toordinal() * 1440 + t.hour * 60 + t.minute if t else 0


def vit_source(key, name, unit, ref_txt, pts, lo=None, hi=None):
    """Hidden data holder for the big graph. pts = [(time, value, value2 or None, text)]; the page script draws it large when a box is tapped."""
    c = ""
    for dt, v, v2, txt, flag in pts:
        c += (f"<circle data-d='{E(dt, quote=True)}' data-v='{E(txt, quote=True)}' data-n='{v}'" + (f" data-n2='{v2}'" if v2 is not None else "")
              + f" data-m='{_vmin(dt)}' data-f='{flag}' cx=0 cy=0 r=0></circle>")
    return (f"<svg class='ix vsrc' hidden data-kind=vital data-key='{E(key, quote=True)}' data-name='{E(name, quote=True)}' data-unit='{E(unit, quote=True)}' "
            f"data-ref='{E(ref_txt, quote=True)}' data-lo='{'' if lo is None else lo}' data-hi='{'' if hi is None else hi}' viewBox='0 0 1 1'>{c}</svg>")


def _age_num(meta):
    try:
        m = re.match(r"\s*(\d+)", str((meta or {}).get("age") or ""))
        return int(m[1]) if m else None
    except Exception:
        return None


def vitals_sources(vit, cols, age):
    adult = age is None or age >= 16
    src = ""
    for c_ in cols:
        if c_ in ("BP",):
            continue
        lo, hi, unit, full = VITAL_REF.get(c_, (None, None, "", c_))
        if not adult:
            lo = hi = None
        pts = []
        for dt in sorted(vit):
            if c_ in vit[dt] and _num(vit[dt][c_]) is not None:
                v = _num(vit[dt][c_])
                flag = "H" if hi is not None and v > hi else "L" if lo is not None and v < lo else ""
                pts.append((dt, v, None, f"{vit[dt][c_]} {unit}".strip(), flag))
        if pts:
            ref = (f"{lo:g} \u2013 {hi:g} {unit} (adult)" if lo is not None and hi is not None else "")
            src += vit_source(c_, full, unit, ref, pts, lo, hi)
    bp = bp_series(vit)
    if bp:
        pts = []
        for dt, sy, di in bp:
            flag = ("H" if (sy is not None and sy > 140) or (di is not None and di > 90) else
                    "L" if (sy is not None and sy < 90) or (di is not None and di < 60) else "") if adult else ""
            pts.append((dt, sy if sy is not None else di, di if sy is not None else None,
                        f"{int(sy) if sy is not None else _DASH}/{int(di) if di is not None else _DASH} mmHg", flag))
        src += vit_source("Sys,Dia,BP", "Blood pressure (systolic / diastolic)", "mmHg", "90\u2013140 / 60\u201390 mmHg (adult)" if adult else "", pts)
    return src


def spark(vals):
    v = [x for x in vals if x is not None]
    if len(v) < 2:
        return ""
    lo, hi = min(v), max(v)
    span = (hi - lo) or 1
    pts = [(2 + i * 60 / (len(v) - 1), 16 - (x - lo) / span * 14) for i, x in enumerate(v)]
    return (f"<svg class=spark viewBox='0 0 64 18' width=64 height=18><polyline points='{' '.join(f'{x:.1f},{y:.1f}' for x, y in pts)}' "
            f"fill=none stroke=currentColor stroke-width=1.6 stroke-linejoin=round stroke-linecap=round />"
            f"<circle cx='{pts[-1][0]:.1f}' cy='{pts[-1][1]:.1f}' r=2.4 fill=currentColor /></svg>")



def _g(v):
    return f"{v:.3g}" if abs(v) < 1000 else f"{v:.0f}"


def lab_plot(rows, mini=False, w=None, h=None):
    """Time-scaled chart of ONE test (oldest left, newest right), reference range shaded, H / L points coloured.
    Points are placed by when the sample was sent, not at equal spacing, and the scale always includes the reference range."""
    pts = [(_dtm(r["sent"]), r) for r in rows if r["num"] is not None and _dtm(r["sent"])]
    pts.sort(key=lambda x: (x[0], x[1]["got"]))
    if len(pts) < 2:
        return ""
    w, h = w or (80 if mini else 320), h or (22 if mini else 110)
    lo = next((r["lo"] for _, r in reversed(pts) if r["lo"] is not None), None)
    hi = next((r["hi"] for _, r in reversed(pts) if r["hi"] is not None), None)
    vals = [r["num"] for _, r in pts]
    ys = vals + [x for x in (lo, hi) if x is not None]
    ymin, ymax = min(ys), max(ys)
    pad = (ymax - ymin) * .12 or abs(ymax) * .1 or 1
    ymin, ymax = ymin - pad, ymax + pad
    L, R, T, B = (3, 3, 3, 3) if mini else (46, 14, 12, 24)
    t0, t1 = pts[0][0], pts[-1][0]
    span = (t1 - t0).total_seconds() or 1
    X = lambda t: L + (t - t0).total_seconds() / span * (w - L - R)
    Y = lambda v: T + (ymax - v) / (ymax - ymin) * (h - T - B)
    g = ""
    if hi is not None and lo is not None:
        g += f"<rect class=band x={L} y={Y(hi):.1f} width={w - L - R} height={max(Y(lo) - Y(hi), 1):.1f} />"
    elif hi is not None:
        g += f"<rect class=band x={L} y={Y(hi):.1f} width={w - L - R} height={max(h - B - Y(hi), 1):.1f} />"
    elif lo is not None:
        g += f"<rect class=band x={L} y={T} width={w - L - R} height={max(Y(lo) - T, 1):.1f} />"
    poly_pts = ' '.join(f'{X(t):.1f},{Y(r["num"]):.1f}' for t, r in pts)
    g += f"<polyline class=ln points='{poly_pts}' />"
    for t, r in pts:
        val_ = f"{r['q']}{r['res']} {r['unit']}".strip()
        g += (f"<circle class='lp {r['flag']}{' qual' if r['q'] else ''}' cx={X(t):.1f} cy={Y(r['num']):.1f} r={2.2 if mini else 3.4} "
              f"data-d='Sent {E(r['sent'], quote=True)}' data-g='{E(r['got'] or '', quote=True)}' data-v='{E(val_, quote=True)}' data-f='{E(r['flag'] or '', quote=True)}' "
              f"data-w='{E(r['notes'] or '', quote=True)}' data-n='{r['num']}' data-m='{t.toordinal() * 1440 + t.hour * 60 + t.minute}'></circle>")
    if not mini:
        g += (f"<text class=ax x=2 y={Y(ymax - pad):.0f} dy=4>{_g(ymax - pad)}</text><text class=ax x=2 y={Y(ymin + pad):.0f} dy=4>{_g(ymin + pad)}</text>"
              f"<text class=ax x={L} y={h - 6}>{dsvg(pts[0][1]['sent'][:10])}</text>"
              f"<text class=ax x={w - R} y={h - 6} text-anchor=end>{dsvg(pts[-1][1]['sent'][:10])}</text>")
    ref_ = f"{_g(lo)} – {_g(hi)}" if lo is not None and hi is not None else (f"up to {_g(hi)}" if hi is not None else (f"from {_g(lo)}" if lo is not None else ""))
    nm_ = pts[-1][1]
    return (f"<svg class='ix {'spark2' if mini else 'lplot'}'{'' if mini else ' tabindex=0'} viewBox='0 0 {w} {h}' width={w} height={h} role=img "
            f"aria-label='{E(nm_['test'], quote=True)} over time' data-name='{E(nm_['test'], quote=True)}' data-unit='{E(nm_['unit'] or '', quote=True)}' "
            f"data-ref='{E(ref_, quote=True)}' data-lo='{'' if lo is None else lo}' data-hi='{'' if hi is None else hi}'>{g}</svg>")


def lab_spark(pts, lo=None, hi=None):
    """Lab trend line. pts = [(resulted 'YYYY-MM-DD HH:MM', number, text, flag)].
    - points are placed by their real time (not evenly), oldest left -> newest right
    - the normal range is drawn as a shaded band, so a line inside the band is normal and one outside it is not
    - hover a point to see its date and value; the newest point is red/blue when high/low"""
    pts = sorted((p for p in pts if p[1] is not None and _dtm(p[0])), key=lambda p: p[0])
    if len(pts) < 2:
        return ""
    W, H, PX, PY = 84, 26, 4, 4
    vals = [p[1] for p in pts] + [v for v in (lo, hi) if v is not None]
    vmin, vmax = min(vals), max(vals)
    span = (vmax - vmin) or 1
    t0, t1 = _dtm(pts[0][0]), _dtm(pts[-1][0])
    tspan = (t1 - t0).total_seconds() or 1
    X = lambda t: PX + (_dtm(t) - t0).total_seconds() / tspan * (W - 2 * PX)
    Y = lambda v: H - PY - (v - vmin) / span * (H - 2 * PY)
    band = ""
    if lo is not None and hi is not None:
        band = f"<rect class=band x=0 y='{Y(hi):.1f}' width={W} height='{max(Y(lo) - Y(hi), 1):.1f}' />"
    elif hi is not None:
        band = f"<rect class=band x=0 y=0 width={W} height='{Y(hi):.1f}' />"
    elif lo is not None:
        band = f"<rect class=band x=0 y='{Y(lo):.1f}' width={W} height='{H - Y(lo):.1f}' />"
    xy = [(X(t), Y(v)) for t, v, _, _ in pts]
    dots = "".join(f"<circle class='pt{(' ' + f) if f in 'HL' and f else ''}' cx='{x:.1f}' cy='{y:.1f}' r={3 if i == len(pts) - 1 else 2}>"
                   f"<title>{E(t)}: {E(txt)}</title></circle>" for i, ((x, y), (t, v, txt, f)) in enumerate(zip(xy, pts)))
    return (f"<svg class='spark lab' viewBox='0 0 {W} {H}' width={W} height={H}>{band}"
            f"<polyline points='{' '.join(f'{x:.1f},{y:.1f}' for x, y in xy)}' fill=none stroke=currentColor stroke-width=1.4 "
            f"stroke-linejoin=round stroke-linecap=round />{dots}</svg>")


FLAG_CHIP = {"H": "<i class='fl H' title='above range'>H</i>", "L": "<i class='fl L' title='below range'>L</i>",
             "A": "<i class='fl A' title='flagged abnormal'>!</i>"}



def _lab_groups(rows):
    """One series per (test, unit) - the same test ordered alone or inside a panel is ONE series (newest panel name wins)."""
    g = {}
    for r in rows:
        g.setdefault((r["test"], r["unit"]), []).append(r)
    for k in g:
        g[k].sort(key=lambda r: (r["sent"], r["got"]))
    return g


def labs_trend(rows):
    """Flowsheet: tests down the side, one column per lab request (newest left). Each column head shows SENT -> RESULTED side by side
    with the turn-around time. The test name, unit and reference range share one sticky cell so a phone has room for results.
    The little graph runs OLDEST -> NEWEST (left to right), by real time. Every request stays visible."""
    cols = sorted({r["sent"] for r in rows}, reverse=True)
    got = {c: max((r["got"] for r in rows if r["sent"] == c and r["got"]), default="") for c in cols}

    def _res(c):
        g_ = got[c]
        if not g_:
            return "<i class=pend>pending</i>"
        return E(g_[11:16]) if g_[:10] == c[:10] else f"{E(g_[11:16])}<i class=nd>{dspan(g_[:10], True)}</i>"

    dayrow = "".join(f"<th class=ld colspan={sum(1 for c in cols if c[:10] == dy)}>{E(dy)}</th>"
                     for dy in dict.fromkeys(c[:10] for c in cols))
    head = "".join(
        f"<th class='lc{' new' if i == 0 else ''}'><div class=lhd><div class=lt><span>Sent</span><b>{E(c[11:16] or c)}</b></div><i class=lar>\u2192</i>"
        f"<div class=lt><span>Resulted</span><b>{_res(c)}</b></div></div>"
        + (f"<div class=tat title='turn-around time: sent to resulted'>TAT {tat(c, got[c])}</div>" if tat(c, got[c]) else "") + "</th>" for i, c in enumerate(cols))
    groups = _lab_groups(rows)
    panel_of = {k: v[-1]["panel"] for k, v in groups.items()}
    prank, trank = lab_order(rows)
    body = ""
    for panel in sorted(set(panel_of.values()), key=lambda p: prank.get(p, 1e9)):
        body += f"<tr class=ph><td colspan={len(cols) + 2}><span class=phl>{E(panel)}</span></td></tr>"
        for key in sorted((k for k in groups if panel_of[k] == panel), key=lambda k: trank.get(k, 1e9)):
            tr = groups[key]
            by = {}
            for r in tr:
                by.setdefault(r["sent"], []).append(r)          # two results of one test in one request are BOTH kept
            unit = key[1]
            rng = next((r["rng"] for r in reversed(tr) if r["rng"]), "")
            cells = ""
            for i, c in enumerate(cols):
                rs = by.get(c)
                nw = " new" if i == 0 else ""
                if not rs:
                    cells += f"<td class='lv{nw}'></td>"
                    continue
                inner = "<br>".join(
                    f"<b>{E(r['q'] + r['res']) or '<i class=pend>pending</i>'}</b>{FLAG_CHIP.get(r['flag'], '')}{' <i class=ext>outside</i>' if r['ext'] else ''}"
                    for r in rs)
                note = " | ".join(r["notes"] for r in rs if r["notes"])
                cells += (f"<td class='lv {rs[-1]['flag']}{nw}'" + (f" title='{E(note, quote=True)}'" if note else "")
                          + f">{inner}" + (f"<small class=ln>{E(note)}</small>" if note else "") + "</td>")
            meta_ = (f"<span class=tu>{E(unit)}</span>" if unit else "") + (f"<span class=tr>ref {E(rng)}</span>" if rng else "")
            body += (f"<tr><td class=t0><div class=tn>{E(key[0])}</div>" + (f"<div class=tm>{meta_}</div>" if meta_ else "") + "</td>"
                     f"<td class=sp title='oldest \u2192 newest, by date; shaded = reference range'>{lab_plot(tr, mini=True)}</td>{cells}</tr>")
    return (f"<div class='lab-wrap'><div class=scroll><table class=labx>"
            f"<tr><th rowspan=2 class=t0>Test</th><th rowspan=2 class=sp>Trend<small>old \u2192 new</small></th>{dayrow}</tr>"
            f"<tr class=h2>{head}</tr>{body}</table></div></div>")



def labs_charts(rows):
    groups = _lab_groups(rows)
    panel_of = {k: v[-1]["panel"] for k, v in groups.items()}
    prank, trank = lab_order(rows)
    h = ""
    for panel in sorted(set(panel_of.values()), key=lambda p: prank.get(p, 1e9)):
        cards = ""
        for key in sorted((k for k in groups if panel_of[k] == panel), key=lambda k: trank.get(k, 1e9)):
            tr = groups[key]
            svg = lab_plot(tr)
            if not svg:
                continue
            last = [r for r in tr if r["num"] is not None][-1]
            rng = next((r["rng"] for r in reversed(tr) if r["rng"]), "")
            cards += (f"<div class=lcard><button class=gx type=button title='Open large graph' aria-label='Open large graph for {E(key[0], quote=True)}'>\u2922</button><b>{E(key[0])}</b> <small class=k>{E(key[1])}</small>"
                      f"<div class=lv2>{E(last['q'] + last['res'])}{FLAG_CHIP.get(last['flag'], '')} <small class=k>{E(last['sent'])}</small></div>"
                      f"{svg}<div><small class=k>{len([r for r in tr if r['num'] is not None])} results" + (f" · reference {E(rng)}" if rng else "") + "</small></div></div>")
        if cards:
            h += f"<h4>{E(panel)}</h4><div class=lcards>{cards}</div>"
    return h or "<p class=none>No test has two or more numeric results yet, so there is nothing to draw.</p>"


def labs_requests(rows):
    """One card per lab request: SENT -> RESULTED side by side with turn-around time, then every test with flag and range."""
    groups = {}
    for r in rows:
        groups.setdefault((r["sent"], r["panel"]), []).append(r)
    h = ""
    order_ = sorted(groups, key=lambda k: min((r["trk"] if r.get("trk") is not None else 10 ** 6, r["ord"]) for r in groups[k]))      # panels in Bahmni's order ...
    order_.sort(key=lambda k: k[0], reverse=True)                              # ... requests newest first (stable)
    for sent, panel in order_:
        rs = groups[(sent, panel)]
        got = max((r["got"] for r in rs if r["got"]), default="")
        nab = sum(1 for r in rs if r["flag"])
        trs = [[E(r["test"]), f"<span class='{'ab' if r['flag'] else ''}'>{E(r['q'] + r['res']) or '<i class=pend>pending</i>'}</span>",
                FLAG_CHIP.get(r["flag"], ""), E(r["rng"]), E(r["unit"]), E(r["notes"]) + (" <i class=ext>outside</i>" if r["ext"] else ""),
                E(r["extra"])]
               for r in sorted(rs, key=lambda r: (r["trk"] if r.get("trk") is not None else 10 ** 6, r["ord"]))]
        more = any(r["extra"] for r in rs)
        if not more:
            trs = [x[:-1] for x in trs]
        h += (f"<div class=lreq><div class=lh2><b>{E(panel)}</b><span class=flow><span>Sent <b>{E(sent)}</b></span>"
              f"<span class=arrow>→</span><span>Resulted <b>{E(got) or 'pending'}</b></span>"
              + (f"<span class=k>turn-around {tat(sent, got)}</span>" if tat(sent, got) else "") + "</span>"
              + (f"<span class=ab>{nab} abnormal</span>" if nab else "") + "</div>"
              + table(["Test", "Result", "Flag", "Reference", "Unit", "Notes"] + (["Other details"] if more else []), trs, "lab2") + "</div>")
    return h


def render_labs(d):
    rows = lab_list(d)
    if not rows:
        return "<p class=none>None recorded</p>"
    return ("<div class=seg role=group aria-label='Lab view'><button class=on data-s=trend title='Every test across every request'>Trend</button>"
            "<button data-s=chart title='One graph per numeric test'>Graphs</button>"
            "<button data-s=req title='Each request with sent and resulted time'>By request</button></div>"
            f"<div class=sub data-s=trend>{labs_trend(rows)}</div><div class=sub data-s=chart hidden>{labs_charts(rows)}</div>"
            f"<div class=sub data-s=req hidden>{labs_requests(rows)}</div>")


# ------------------------------------------------------------- the patient page ----
IMG_EXT = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".jfif", ".svg", ".avif")
DOC_EXT = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".txt", ".csv", ".dcm")


def is_image_name(name):
    return str(name).lower().endswith(IMG_EXT)


def file_figure(p, f):
    """Picture shown in the page. Files with no / unknown extension are tried as pictures too (the browser recognises the
    bytes); if it is not a picture the 'open' link appears instead. PDFs and documents get an open link."""
    cap = f"<figcaption>{E(f['date'])} · {E(f['label'])}</figcaption>"
    link = f"<a class=miss href='{p}' target=_blank>📄 open {E(f['file'])}</a>"
    if str(f["file"]).lower().endswith(DOC_EXT):
        return f"<figure>{link}{cap}</figure>"
    fallback = link.replace("'", "&#39;")
    return (f"<figure><a href='{p}' target=_blank><img src='{p}' alt='{E(f['label'])}' loading=lazy "
            f"onerror=\"this.onerror=null;this.parentNode.outerHTML='{fallback}'\"></a>{cap}</figure>")


def render_patient(label, d, files, fprefix="files/", meta=None):
    _set_uuid_labels(d)
    meta = meta or patient_meta(label, d, "")
    sexname = {"M": "Male", "F": "Female"}.get(meta["sex"], meta["sex"])
    chart = (f"<a class=chart href='{E(CHART_LINKS[label])}' target=_blank>Open chart in Bahmni ↗</a>"
             if label in CHART_LINKS else "")
    head = (f"<h2 id='{label}'>{E(shown_name(meta))} <small class=k>#{E(str(meta.get('patient_id') or label))}</small> <span class='badge {meta['sex']}'>{sexname}</span>{chart}"
            f"<span class=pn data-ward='{E(meta['ward'], quote=True)}'><a class=back href='#'>☰ List</a><a class=wsw href='#' title='Change ward'>🏥 Ward</a>"
            + ("" if PHONE_MODE else "<a class=plst href='#' title='Drug list and disease list: this patient, this ward, every ward'>💊 Lists</a>")
            + f"<a class=prev href='#' title='Previous patient'>‹</a>"
            f"<a class=next href='#' title='Next patient'>›</a></span>"
            f"<small>{E(meta['ward'])} · {E((meta['section'] + ' · ') if meta['section'] else '')}{E(meta['room'])} · {E(_bed_label(meta['bed']))}"
            f" · {meta['age']}y" + (f" · admitted {meta['admitted']} (day <b class=hd data-from='{meta['admitted']}'>{meta['day']}</b>)" if meta["admitted"] else "") + "</small></h2>")
    attrs = meta.get("attributes") or []
    amap = {k: v for k, v in attrs}
    bd = str(meta.get("birthdate") or "")
    if bd:     # same as Bahmni: date, (est.) when only estimated, time of birth when recorded
        bd += " (est.)" if meta.get("birthdate_estimated") else ""
        bt = re.search(r"T?(\d\d:\d\d)", str(meta.get("birthtime") or ""))
        bd += f" · born {bt[1]}" if bt else ""
    dep = meta.get("deposit")
    # rows in the order of Bahmni's patient panel: birth date, then phone, payment, the other attributes, deposit, address
    rows_ = [("Patient ID", meta.get("patient_id", "")), ("Name", meta.get("name", "")),
             ("Given name", meta.get("given_name", "")), ("Middle name", meta.get("middle_name", "")),
             ("Family name", meta.get("family_name", "")), ("Birth date", bd),
             ("Phone number", meta.get("phone", "") or amap.get("Phone Number", "")),
             ("Payment method", " · ".join(x for x in (amap.get(PAY_ATTRS[0]), amap.get(PAY_ATTRS[1])) if x))]
    rows_ += [(ATTR_LABELS.get(k, k), v) for k, v in attrs if k not in PAY_ATTRS and k != "Phone Number"]
    rows_ += [("Deposit amount", f"{dep:,.2f} ETB" if isinstance(dep, (int, float)) else ""),
              ("Address", meta.get("address_line", ""))]
    idrows = [(k, str(v)) for k, v in rows_ if str(v).strip() not in ("", "None")]
    identity_card = ("<details class=idc open><summary>Patient details <small class=k>" + E(" \u00b7 ".join(v for k, v in idrows[:2])) + "</small></summary><div class=idg>"
                     + "".join(f"<div><span>{E(k)}</span><b>{E(v)}</b></div>" for k, v in idrows) + "</div></details>")
    gl_ = glance_data(d)
    vi_ = meta.get("vit_items")
    status = ("<div class=ovst>" + f"<span class=chip>Day <b class=hd data-from='{meta['admitted']}'>{meta['day']}</b></span>"
              f"<span class=chip>Drugs now <b>{meta['drugs']}</b></span>"
              + (f"<span class='chip ab'>Abnormal labs <b>{meta['abn']}</b>" + (f" <small>{dspan(meta['last_lab'][:10], True)}{E(meta['last_lab'][10:])}</small>" if meta["last_lab"] else "") + "</span>"
                 if meta["abn"] else "<span class=chip>Abnormal labs <b>0</b></span>")
              + (f"<span class='chip al'>Allergy: {E('; '.join(gl_['allergy'])[:80])}</span>" if gl_["allergy"] else "") + "</div>")
    vitblock = ("<div class=pb><div class=pb-h><b>Latest vitals</b>" + (f"<small class=k>{dspan(vi_['newest'][:10], True)}{E(vi_['newest'][10:])}</small>" if vi_ and vi_["newest"] else "")
                + "<button class=go data-go='vitals'>open ›</button></div><div class=pc-vit>"
                + (vit_chips_html(vi_) if vi_ else E(meta["vitals"]) or "<span class=k>no vitals recorded</span>") + "</div></div>")
    card = status + vitblock + (f"<div class=ovnote><span>Last note</span><b>{E(str(meta['last_note']))}</b></div>" if meta.get("last_note") else "")
    ents = note_entries(d)
    panes = {}

    def latest_block(key):
        if not ents[key]:
            return ""
        return (f"<div class=pb><div class=pb-h><b>{E(TOPIC_TITLES[key])}</b><small class=k>{E(ents[key][0]['dt'])}</small>"
                f"<button class=go data-go='{key}'>open ›</button></div><div class=clamp>{entry_body(ents[key][0])}</div></div>")

    panes["ov"] = ("" if HIDE_IDENTITY else identity_card) + card + glance_html(gl_) + latest_block("cc") + latest_block("hpi") + latest_block("plan")
    for key in TOPIC_ORDER:
        if key == "plan":
            continue
        panes[key] = f"<h3>{E(TOPIC_TITLES[key])}</h3>" + topic_html(ents[key], TOPIC_TITLES[key])
    panes["plan"] = plan_html(ents["plan"], d)

    dx = all_diagnoses(d)
    panes["dx"] = "<h3>Diagnoses (newest first)</h3>" + dx_html(d)
    panes["drugs"] = "<h3>Drugs: what is running, what was stopped or held, who gave what and when</h3>" + drug_section_html(d)
    dl_rows = patient_drug_rows(d)
    panes["dlist"] = "<h3>Drug list (active and on hold)</h3>" + drug_list_html(d, dl_rows)
    cev = course_events(d)
    panes["timeline"] = "<h3>Timeline: admission, transfers, ward moves, drug changes, notes (newest first)</h3>" + timeline_html(d)
    cal_ev = calendar_events(d)
    panes["calendar"] = "<h3>Calendar: admission, transfers, rounds and who did them (Ethiopian and Gregorian). Click a day.</h3>" + calendar_html(d, label)
    labs = lab_list(d)
    panes["labs"] = "<h3>Laboratory results</h3>" + render_labs(d)

    vit = vitals_by_time(d)
    cols = [l for l, _ in VITALS if any(l in v for v in vit.values())]
    tiles = ""
    bpc = bp_chart(vit)
    for c_ in cols:          # same series / latest value as the overview line (latest_vitals)
        if bpc and c_ in ("Sys", "Dia", "BP"):       # these three are drawn together in the one blood-pressure box below
            continue
        ser = [(dt, vit[dt][c_]) for dt in sorted(vit) if c_ in vit[dt]]
        tiles += (f"<div class=tile role=button tabindex=0 data-vit='{E(c_, quote=True)}' title='Tap: big graph with every {E(c_)} reading'><span>{E(c_)}</span><b>{E(ser[-1][1])}</b>{spark([_num(v) for _, v in ser])}"
                  f"<small>{E(ser[-1][0])}</small></div>")
    vrows = [(dt[:10], [E(dt[11:16] or dt)] + [E(vit[dt].get(c_, "")) for c_ in cols]) for dt in sorted(vit, reverse=True)]
    vflag = vitals_flagged(d)
    vflag_html = ""
    if vflag:
        vflag_html = (f"<h4 class=sh>Readings outside the expected range <em>{len(vflag)}</em></h4>"
                      "<p class=legend>Kept exactly as entered (typing slips or computed scores). Not drawn in the charts and not used as the latest value.</p>"
                      + day_table(["Time", "Vital", "Value as entered"], [(dt[:10], [E(dt[11:16] or dt), E(lab), E(text)]) for dt, lab, text in vflag], "vflagtab"))
    panes["vitals"] = ("<h3>Vitals</h3>" + (f"<div class=tiles>{tiles}</div>" + bpc + "<div class=vbar hidden></div><div class=vsrcs hidden>" + vitals_sources(vit, cols, _age_num(meta)) + "</div>" + day_table(["Time"] + cols, vrows, "vtab") if cols
                                           else ("" if vflag else "<p class=none>None recorded</p>")) + vflag_html)

    orows = []
    for tname, lst in (d.get("orders") or {}).items() if isinstance(d.get("orders"), dict) else []:
        for o in (lst if isinstance(lst, list) else lst.get("results", []) if isinstance(lst, dict) else []):
            if isinstance(o, dict):
                nm = (o.get("concept") or {}).get("name") or o.get("conceptName") or o.get("display") or "?"
                orows.append((ts(o.get("dateCreated") or o.get("orderDate") or o.get("effectiveStartDate")),
                              tname, str(nm), str(o.get("action") or ""),
                              str(o.get("commentToFulfiller") or o.get("instructions") or "")))
    panes["orders"] = "<h3>Orders (investigations, radiology, procedures)</h3>" + orders_html(orows)

    nh, shown = "", 0
    for e in sorted(encounters_of(d), key=lambda e: str(e.get("encounterDateTime") or ""), reverse=True):
        rows = [r for r in flat_obs_all(e.get("observations") or []) if r[3] not in SKIP_CLASSES]
        if not rows:
            continue
        forms = {}
        for dt, path, v, _, ab in rows:
            forms.setdefault(path[0], []).append((" › ".join(path[1:]), v, ab))
        body = "".join(f"<div class=form data-form='{E(f, quote=True)}'><b>{E(f)}</b>" + entry_body({"items": items}) + "</div>" for f, items in forms.items())
        nh += section(f"{ts(e.get('encounterDateTime'))} · {e.get('encounterType', '')} · {e.get('locationName') or ''}", body, open_=shown < 2, at=ts(e.get("encounterDateTime")),
                      sub=" · ".join(list(forms)[:6]) + (" …" if len(forms) > 6 else ""))
        shown += 1
    panes["notes"] = "<h3>Every note and form (newest first)</h3>" + (nh or "<p class=none>None recorded</p>")

    fh = ""
    for f in files:
        if f.get("file") and _IMG_HAVE is not None and f"{file_dirname(meta, label)}/{f['file']}" not in _IMG_HAVE:
            fh += (f"<p class=none>\u26a0 {E(f['date'])} \u00b7 {E(f['label'])}: the file <b>{E(f['file'])}</b> is not in this html folder, so it cannot be shown. "
                   f"Run <b>fetch</b> again (or <b>build</b> if it is already downloaded); meanwhile open it in Bahmni.</p>")
        elif f.get("file"):
            p = f"{fprefix}{quote(file_dirname(meta, label))}/{quote(f['file'])}"
            fh += file_figure(p, f)
        else:
            fh += f"<p class=none>Could not download: {E(f['date'])} · {E(f['label'])} (open it in Bahmni)</p>"
    panes["files"] = "<h3>Images and documents</h3>" + (fh or "<p class=none>No images or documents found</p>")

    course = table(["Date", "Event", "Details"], [[E(str(c_)) for c_ in r] for r in all_dispositions(d)])
    prog = d.get("programs", {}).get("results", []) if isinstance(d.get("programs"), dict) else []
    if prog:
        course += "<h4>Programs</h4>" + table(["Program", "Enrolled", "Outcome"],
            [[E(str((p.get("program") or {}).get("name") or p.get("display") or "?")), E(ts(p.get("dateEnrolled"))),
              E(str(val(p.get("outcome")) or ""))] for p in prog])
    vr = [[E(ts(v.get("startDatetime"))), E(ts(v.get("stopDatetime")) or "ACTIVE"),
           E(str((v.get("visitType") or {}).get("display") or "")), E(str((v.get("location") or {}).get("display") or ""))]
          for v in (d.get("visits") or {}).get("results", []) if isinstance(d.get("visits"), dict)]
    counts, errs = check_summary(d)
    panes["more"] = ("<h3>Admission / transfer / discharge and programs</h3>" + course + "<h4>Visits</h4>"
                     + table(["Start", "End", "Type", "Location"], vr) + "<h4>Data check (what was downloaded)</h4>"
                     + table(["Item", "Count"], [[E(k), v] for k, v in counts.items()])
                     + ("".join(f"<p class=ab>{E(x)}</p>" for x in errs) or "<p class=none>No download errors</p>"))

    nenc = sum(1 for e in encounters_of(d) if any(r[3] not in SKIP_CLASSES for o in e.get("observations") or [] for r in flat_obs(o)))
    tabs = [("ov", "Overview", 0), ("cc", "CC", len(ents["cc"])), ("hpi", "HPI", len(ents["hpi"])), ("hx", "History", len(ents["hx"])),
            ("exam", "Exam", len(ents["exam"])), ("dx", "Diagnosis", len(dx)), ("plan", "Assessment and plan", len(ents["plan"])),
            ("drugs", "Drugs", meta["drugs"]), ("labs", "Labs", len({r["sent"] for r in labs})), ("vitals", "Vitals", len(vit)),
            ("orders", "Orders", len(orows)), ("notes", "All notes", nenc), ("files", "Images", len(files)),
            ("dlist", "Drug list", sum(1 for r in dl_rows if r["state"] in CURRENT_STATES)), ("timeline", "Timeline", sum(1 for e in cev if e["cat"] == "major")), ("calendar", "Calendar", len({e["dt"][:10] for e in cal_ev})),
            ("more", "More", 0)]
    bar = ("<div class=tabbar><div class=tabs role=tablist>" + "".join(
        f"<button class='tab{'' if n or k in ('ov', 'more') else ' zero'}' data-t='{k}' role=tab>{E(t)}{(' <em>' + str(n) + '</em>') if n else ''}</button>"
        for k, t, n in tabs) + "</div><input class=pf placeholder='Find in this patient…' oninput='pf(this)'></div>")
    if PDF_MODE:      # paper: no tab bar, so every section gets its own heading; empty sections are left out
        keep = [(k, t) for k, t, n in tabs if (PDF_TABS is None or k in PDF_TABS) and (n or k in ("ov", "more"))]
        return (f"<div class=pv data-code='{label}'>{head}"
                + "".join(f"<h3 class=ptab>{E(t)}</h3><div class=pane data-p='{k}'>{panes[k]}</div>" for k, t in keep) + "</div>")
    return (f"<div class=pv data-code='{label}'>{head}{bar}<div class=panes>"
            + "".join((f"<div class=pane data-p='{k}' hidden><!--LZ:{k}-->{panes[k]}<!--/LZ:{k}--></div>" if LAZY_PANES and k != "ov"
                       else f"<div class=pane data-p='{k}' hidden>{panes[k]}</div>") for k, _, _ in tabs) + "</div></div>")


def orders_html(rows):
    """rows = [(datetime, type, order, action, comment)]. The date and the type are written ONCE as bands; the rows under
    them show only the time. A column that says the same on every row (e.g. NEW) is written once in the band instead."""
    if not rows:
        return "<p class=none>None recorded</p>"
    acts = {str(r[3]) for r in rows if str(r[3])}
    one_act = next(iter(acts)) if len(acts) == 1 else ""
    show_act = len(acts) > 1
    show_com = any(str(r[4]).strip() for r in rows)
    ncol = 2 + show_act + show_com
    days = {}
    for r in rows:
        days.setdefault(str(r[0])[:10], []).append(r)
    b = ""
    for day in sorted(days, reverse=True):
        try:
            wd = datetime.strptime(day, "%Y-%m-%d").strftime(" \u00b7 %a")
        except ValueError:
            wd = ""
        b += f"<tr class=dayrow><td colspan={ncol}>{E(day or 'Date unknown')}{wd} <em>{len(days[day])}</em></td></tr>"
        types = {}
        for r in days[day]:
            types.setdefault(str(r[1]), []).append(r)
        for tname in sorted(types):
            b += (f"<tr class=typerow><td colspan={ncol}>{E(tname)} <em>{len(types[tname])}"
                  + (f" \u00b7 {E(one_act)}" if one_act else "") + "</em></td></tr>")
            for r in sorted(types[tname], key=lambda r: str(r[0]), reverse=True):
                b += (f"<tr><td class=tm>{E(str(r[0])[11:16])}</td><td>{E(str(r[2]))}</td>"
                      + (f"<td>{E(str(r[3]))}</td>" if show_act else "") + (f"<td>{E(str(r[4]))}</td>" if show_com else "") + "</tr>")
    return ("<div class='scroll tscroll'><table class=otab><tr><th>Time</th><th>Order</th>" + ("<th>Action</th>" if show_act else "")
            + ("<th>Comment</th>" if show_com else "") + "</tr>" + b + "</table></div>")


def shown_name(m):
    """What the lists and headings show for a patient: the name (the patient ID only when there is no name)."""
    n = str(m.get("name") or "").strip()
    return n if n and n.lower() != "unknown" else str(m.get("label") or m.get("patient_id") or "?")


def attrs(m):
    q = f"{m['search']} {m.get('name') or ''} {m.get('patient_id') or ''}".lower()
    return (f"data-sex='{m['sex']}' data-ward='{E(m['ward'], quote=True)}' data-side='{E(m['section'], quote=True)}' data-room='{E(m['section'] + '|' + m['room'], quote=True)}' "
            f"data-drugs='{m['drugs']}' data-abn='{m['abn']}' data-q='{E(q, quote=True)}'")


def dx_chips(m, shown=4):
    dx = m.get("dx_all") or []
    if not dx:
        return "<span class=k>no diagnosis recorded</span>"
    out = []
    for i, (n, t) in enumerate(dx):
        pri = "PRIMARY" in str(t).upper()
        out.append(f"<span class='dxc{' pri' if pri else ''}'{' hidden' if i >= shown else ''} title='{E(str(t), quote=True)}'>{E(n)}</span>")
    if len(dx) > shown:
        out.append(f"<button type=button class=dxm data-more='+{len(dx) - shown} more'>+{len(dx) - shown} more</button>")
    return "".join(out)


LIST_FILTER_JS = r"""
var F={sex:'',side:'',ward:''},R='',DX='',_lw=null,$=function(i){return document.getElementById(i)};
function setF(b){F[b.dataset.k]=b.dataset.v;if(b.dataset.k=='sex')F.side='';if(b.dataset.k=='side')F.sex='';if(b.dataset.k=='ward'){F.side='';R='';var rs=$('roomsel');if(rs)rs.value=''}ap()}
function setR(s){R=s.value;ap()}
function setDX(s){DX=s.value;ap()}
function cur(){return {ward:F.ward,sex:F.sex,side:F.side,room:R,dx:DX,dr:$('fdrugs').checked,ab:$('fabn').checked,q:$('q').value}}
function clr(){F={sex:'',side:'',ward:''};R='';DX='';$('q').value='';$('roomsel').value='';$('dxsel').value='';$('fdrugs').checked=false;$('fabn').checked=false;ap()}
function restore(){try{var s=JSON.parse(localStorage.getItem('rs_flt')||'null');if(!s)return;
  F.ward=s.ward||'';F.sex=s.sex||'';F.side=s.side||'';R=s.room||'';DX=s.dx||'';$('fdrugs').checked=!!s.dr;$('fabn').checked=!!s.ab;$('q').value=s.q||'';
  $('roomsel').value=R;if($('roomsel').value!==R)R='';$('dxsel').value=DX;if($('dxsel').value!==DX)DX='';
  if(F.ward&&![].some.call(document.querySelectorAll('.fb[data-k=ward]'),function(b){return b.dataset.v==F.ward}))F.ward='';
  if(F.side&&![].some.call(document.querySelectorAll('.fb[data-k=side]'),function(b){return b.dataset.v==F.side}))F.side=''}catch(e){}}
function ap(){var q=$('q').value.toLowerCase().split(/\s+/).filter(Boolean),dr=$('fdrugs').checked,ab=$('fabn').checked,n=0,t=0,L=[];
 document.querySelectorAll('.pc[data-sex]').forEach(function(e){var d=e.dataset,ok=(!F.ward||d.ward==F.ward)&&(!F.sex||d.sex==F.sex)&&(!F.side||d.side==F.side)&&(!R||d.room==R)&&(!dr||+d.drugs>0)&&(!ab||+d.abn>0)&&(!DX||(d.dx||'').split('|').indexOf(DX)>=0);
  if(ok){var s=(d.q||'')+' '+(d.dx||'');for(var i=0;i<q.length;i++){if(s.indexOf(q[i])<0){ok=false;break}}}
  e.style.display=ok?'':'none';t++;if(ok){n++;L.push([e.querySelector('.pc-name').textContent,d.f||''])}});
 document.querySelectorAll('.rm').forEach(function(r){r.style.display=r.querySelector('.pc[data-sex]:not([style*="none"])')?'':'none'});
 var anyR=false,anyW=false;
 [].slice.call(document.querySelectorAll('#lt-pts h3.ward,#lt-pts h3.sec,#lt-pts .rm')).reverse().forEach(function(x){
  if(x.classList.contains('rm')){if(x.style.display!='none'){anyR=true;anyW=true}}
  else if(x.classList.contains('sec')){x.style.display=anyR?'':'none';anyR=false}
  else{x.style.display=anyW?'':'none';anyW=false;anyR=false}});
 document.querySelectorAll('.fb').forEach(function(b){b.classList.toggle('on',F[b.dataset.k]==b.dataset.v&&(b.dataset.k=='ward'||b.dataset.v!==''||!F.side))});
 var any=F.ward||F.sex||F.side||R||DX||dr||ab||q.length;
 if(F.ward!==_lw){_lw=F.ward;if(F.ward&&window.ldWard)ldWard(F.ward)}
 $('cnt').textContent=n+' of '+t+' patients shown'+(any?' \u00b7 filtered':'');
 try{localStorage.setItem('rs_flt',JSON.stringify(cur()));localStorage.setItem('rs_ord',JSON.stringify({day:DAYF,list:L,filtered:!!any}))}catch(e){}}
document.addEventListener('click',function(e){var m=e.target.closest('.dxm');if(m){var c=m.closest('.pc'),open=m.dataset.open!='1';
  c.querySelectorAll('.dxc[hidden],.dxc.x').forEach(function(x){x.hidden=!open;x.classList.add('x')});m.dataset.open=open?'1':'';m.textContent=open?'show less':m.dataset.more;e.stopPropagation()}},true);
document.addEventListener('click',function(e){var r=e.target.closest('.pc[data-sex]');if(!r||e.target.closest('a,button,input,select'))return;
  var a=r.querySelector('a.pc-name');if(a&&a.getAttribute('href').charAt(0)!='#')location.href=a.getAttribute('href')});
window.addEventListener('load',function(){restore();ap();
  try{var g=JSON.parse(localStorage.getItem('rs_go')||'null');if(g){localStorage.removeItem('rs_go');if(Date.now()-g.t<60000&&g.day==DAYF&&window.ldGo)ldGo(g)}}catch(e){}});
if(innerWidth<761){var fl=document.querySelector('.ctl');if(fl)fl.classList.add('fold')}
"""


def patient_card(m, href=None):
    bed = _bed_label(m["bed"])
    age = f"{m['age']}y" if str(m.get("age") if m.get("age") is not None else "").strip() not in ("", "?") else ""
    ab = f"<span class='chip ab'>Abnormal labs <b>{m['abn']}</b></span>" if m["abn"] else "<span class=chip>Abnormal labs <b>0</b></span>"
    vi = m.get("vit_items")
    href = href or "#" + m["label"]
    dxk = "|".join(str(n).strip().lower() for n, _t in (m.get("dx_all") or []))
    return (f"<div class=pc {attrs(m)} data-dx='{E(dxk, quote=True)}' data-f='{E(m.get('rel', ''), quote=True)}'><div class=pc-top><a class=pc-name href='{E(href, quote=True)}'>{E(shown_name(m))}</a>"
            f"<span class=pc-sx><span class='badge {m['sex']}'>{m['sex']}</span> {E(age)}</span></div>"
            f"<div class=pc-sub>{E(bed) or _DASH} \u00b7 <span class=k>#{E(str(m.get('patient_id') or ''))}</span></div>"
            f"<div class=pc-dx>{dx_chips(m)}</div>"
            f"<div class=pc-chips><span class=chip>Day <b class=hd data-from='{m['admitted']}'>{m['day']}</b></span>"
            f"<span class=chip>Drugs <b>{m['drugs']}</b></span>{ab}"
            + (f"<span class='chip al'>Allergy: {E('; '.join(m['allergy'])[:60])}</span>" if m.get("allergy") else "") + "</div>"
            f"<div class=pc-vit>{vit_chips_html(vi) if vi else E(m['vitals'])}</div></div>")


def dx_options(metas):
    cnt, name = {}, {}
    for m in metas:
        for n, _t in set((str(n).strip(), t) for n, t in (m.get("dx_all") or [])):
            k = n.lower()
            cnt[k] = cnt.get(k, 0) + 1
            name.setdefault(k, n)
    return "".join(f"<option value='{E(k, quote=True)}'>{E(name[k])} ({c})</option>" for k, c in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0])))


def render_index(metas, wdata=None, files=False, day=""):
    """Ward -> side -> room -> bed list with search and one-tap filters, like the Bahmni ward view."""
    n = {s: sum(1 for m in metas if m["sex"] == s) for s in "MF"}
    sides = sorted({m["section"] for m in metas if m["section"]}, key=natkey)
    rooms = sorted({(m["section"], m["room"]) for m in metas}, key=lambda p: (natkey(p[0]), natkey(p[1])))
    btn = lambda label, k, v: f"<button class=fb data-k='{k}' data-v='{E(v, quote=True)}' onclick=\"setF(this)\">{E(label)}</button>"
    on_page = {}
    for m in metas:
        on_page[m["ward"]] = on_page.get(m["ward"], 0) + 1
    other = {}
    for p_ in (wdata or {}).get("pts", []):
        if p_["w"] not in on_page:
            other[p_["w"]] = other.get(p_["w"], 0) + 1
    ward_row = ("<div class=row id=wardrow><b>Ward:</b> " + btn("All wards", "ward", "")
                + "".join(btn(f"{w} ({on_page[w]})", "ward", w) for w in sorted(on_page, key=natkey))
                + "".join(f"<button type=button class=wo data-w='{E(w, quote=True)}' onclick=\"ldGo({{ward:this.dataset.w}})\" "
                          f"title='Not on this page (earlier download): opens its drug and disease data'>\U0001F4CA {E(w)} ({n})</button>"
                          for w, n in sorted(other.items(), key=lambda kv: natkey(kv[0]))) + "</div>")
    h = [f"<h1>Round list</h1><p><b>{len(metas)}</b> patients · <span class='badge M'>Male {n['M']}</span> "
         f"<span class='badge F'>Female {n['F']}</span> <span id=cnt class=k></span></p>",
         "<div class=ctl><input id=q placeholder='Search anything: diagnosis, drug, lab, note, bed, date (either calendar)...' oninput='ap()'>"
         "<button type=button class=flb onclick=\"this.parentNode.classList.toggle('fold')\">Filters \u25be</button>" + ward_row + "<div class=row><b>Show:</b> " + btn("Everyone", "sex", "") + btn("Male", "sex", "M") + btn("Female", "sex", "F")
         + "".join(btn(sd, "side", sd) for sd in sides) + "</div>"
         "<div class=row><select id=roomsel onchange='setR(this)'><option value=''>All rooms</option>"
         + "".join(f"<option value='{E(sc + '|' + rm, quote=True)}'>{E((sc + ' / ' if sc else '') + rm)}</option>" for sc, rm in rooms)
         + "</select> <select id=dxsel onchange='setDX(this)'><option value=''>All diseases</option>" + dx_options(metas) + "</select> "
         "<label><input type=checkbox id=fdrugs onchange='ap()'> Has active drugs</label> "
         "<label><input type=checkbox id=fabn onchange='ap()'> Has abnormal labs</label> "
         "<button onclick='clr()'>Clear all</button></div></div>"]
    h.insert(1, ltabs_html(wdata) + "<div id=lt-pts>")
    for ward in sorted({m["ward"] for m in metas}, key=natkey):
        wm = [m for m in metas if m["ward"] == ward]
        h.append(f"<h3 class=ward>{E(ward)} <small>({len(wm)})</small></h3>")
        last_sec = None
        for section, room in sorted({(m["section"], m["room"]) for m in wm}, key=lambda p: (natkey(p[0]), natkey(p[1]))):
            if section and section != last_sec:
                sc = "F" if "female" in section.lower() else "M" if "male" in section.lower() else ""
                h.append(f"<h3 class='sec {sc}'>{E(section)}</h3>")
                last_sec = section
            rm = sorted((m for m in wm if m["room"] == room and m["section"] == section), key=lambda m: natkey(m["bed"]))
            cards = "".join(patient_card(m, quote(m["rel"]) if files and m.get("rel") else None) for m in rm)
            h.append(f"<div class=rm><h4>{E(room) or _DASH}</h4><div class=plist>{cards}</div></div>")
    h.append("</div>" + list_data_pane(wdata, metas))
    h.append("<script>var DAYF=" + json.dumps(day) + ";" + LIST_FILTER_JS + "</script>")
    return "\n".join(h)


LIGHT = ("--bg:#f2f5f9;--card:#fff;--ink:#1c2430;--mut:#5b6b7b;--line:#d9e0e7;--acc:#14365d;--acc2:#2f6fd6;--soft:#eaf0f7;"
         "--ab:#c0262d;--ok:#2e9d5b;--chip:#e8f5ee;--chipb:#b7dcc7;--warnbg:#fff4d6;--warnb:#f0d58a;--hi:#c0262d;--lo:#1f63c9;"
         "--flt:#fff;--shadow:0 1px 3px rgba(20,54,93,.09)")

DARK = ("--bg:#0e141c;--card:#162130;--ink:#e5ecf4;--mut:#94a5b8;--line:#28394d;--acc:#1b4b80;--acc2:#6aa5ff;--soft:#1c2b3e;"
        "--ab:#ff7b84;--ok:#4ccf84;--chip:#15382a;--chipb:#24694b;--warnbg:#3a3114;--warnb:#6b5a1f;--hi:#ff7b84;--lo:#6aa5ff;"
        "--flt:#10141a;--shadow:0 1px 3px rgba(0,0,0,.45)")

CSS = (":root{" + LIGHT + "}html[data-theme=dark]{" + DARK + "}@media print{html[data-theme=dark]{" + LIGHT + "}}" + """
*{box-sizing:border-box}html{scroll-behavior:smooth;color-scheme:light}html[data-theme=dark]{color-scheme:dark}
body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;margin:0 auto;padding:0 12px 40px;max-width:1200px;color:var(--ink);background:var(--bg);transition:background .25s,color .25s}
.topbar{position:sticky;top:0;z-index:30;display:flex;gap:6px;align-items:center;overflow-x:auto;margin:0 -12px 8px;padding:7px 12px;background:var(--bg);border-bottom:1px solid var(--line)}
.topbar .sp{flex:1}.topbar button{white-space:nowrap}.brand{font-size:.95em;color:var(--acc2);white-space:nowrap}
button{font:inherit;font-size:.85em;padding:5px 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink);cursor:pointer;transition:background .15s,border-color .15s,transform .1s,box-shadow .2s}
button:hover{border-color:var(--acc2)}button:active{transform:scale(.97)}
h1{font-size:1.4em;margin:10px 0}h3{margin:6px 0 10px;color:var(--ink)}
h2{margin:6px 0;font-size:1.25em;background:linear-gradient(135deg,var(--acc),#2a6fb5);color:#fff;padding:10px 12px;border-radius:10px}
h2 small{font-weight:400;font-size:.7em;display:block;opacity:.92;margin-top:3px}
h3.sec{margin:10px 0 2px;padding:4px 10px;border-radius:6px;background:var(--soft);border-left:5px solid #778}h3.sec.F{border-color:#d6479a}h3.sec.M{border-color:#2f6fd6}
h3.ward{background:var(--soft);padding:6px 10px;border-radius:6px;color:var(--acc2)}
h4{margin:12px 0 5px;color:var(--acc2)}
details{background:var(--card);border:1px solid var(--line);border-radius:10px;margin:7px 0;padding:6px 12px;box-shadow:var(--shadow)}
summary{cursor:pointer;font-weight:600;padding:3px 0}.scroll{overflow-x:auto;border-radius:8px}
table{border-collapse:collapse;width:100%;font-size:.88em}th,td{border-bottom:1px solid var(--line);padding:5px 8px;text-align:left;vertical-align:top;white-space:pre-wrap}
th{background:var(--soft);position:sticky;top:0;white-space:normal}.ab{color:var(--ab);font-weight:700}.none{color:var(--mut);margin:4px 0}.k{color:var(--mut)}
.form{margin:6px 0}.form>b{color:var(--acc2)}
figure{display:inline-block;margin:6px;max-width:260px}figure img{max-width:100%;border:1px solid var(--line);border-radius:6px}
.badge{display:inline-block;padding:1px 8px;border-radius:10px;font-size:.75em;font-weight:700;color:#fff;background:#778;vertical-align:middle}
.badge.M{background:#2f6fd6}.badge.F{background:#d6479a}
.chart{font-size:.6em;margin-left:12px;color:#fff;background:rgba(255,255,255,.2);padding:2px 9px;border-radius:10px;text-decoration:none;vertical-align:middle}
.pn{float:right;display:flex;gap:6px}.pn a{color:#fff;background:rgba(255,255,255,.2);padding:2px 11px;border-radius:12px;text-decoration:none;font-size:.7em;transition:background .15s}
.pn a:hover{background:rgba(255,255,255,.35)}.pn a.dis{opacity:.35;pointer-events:none}.pn a{display:none}.pt-sec .pn a{display:inline-block}
section.pt-sec{display:none}section.pt-sec.cur{display:block;animation:pin .25s ease both}
.card{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:8px;margin:6px 0}
.card div{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:7px 10px;box-shadow:var(--shadow)}
.card span{display:block;font-size:.72em;color:var(--mut)}.card b{font-size:.92em;font-weight:600}
.glance{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:8px;margin:8px 0}
.gl{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--acc2);border-radius:10px;padding:7px 11px;box-shadow:var(--shadow)}
.gl h5{margin:0 0 3px;color:var(--acc2);font-size:.85em;text-transform:uppercase;letter-spacing:.03em}.gl ul{margin:0;padding-left:16px;font-size:.9em}
.tabbar{position:sticky;top:46px;z-index:20;background:var(--bg);padding:6px 0;display:flex;gap:8px;align-items:center;border-bottom:1px solid var(--line)}
.tabs{display:flex;gap:5px;overflow-x:auto;flex:1;scrollbar-width:thin;padding:2px 2px 4px}
.tab{white-space:nowrap;border-radius:18px;padding:6px 14px}.tab.zero{opacity:.6}
.tab em{font-style:normal;font-size:.75em;background:var(--soft);border-radius:9px;padding:0 6px;margin-left:4px;color:var(--mut)}
.tab.on{background:var(--acc);border-color:var(--acc);color:#fff;opacity:1;box-shadow:0 2px 8px rgba(20,54,93,.35)}.tab.on em{background:rgba(255,255,255,.22);color:#fff}
.tab.hit{border-color:var(--ok);box-shadow:0 0 0 2px rgba(46,157,91,.3)}.tab.miss{opacity:.3}
input.pf{padding:6px 12px;border:1px solid var(--line);border-radius:16px;min-width:150px;max-width:230px;background:var(--card);color:var(--ink);font:inherit;font-size:.85em}
.pane{padding:10px 0}.pane[hidden]{display:none}.pane.in{animation:pin .25s ease both}
@keyframes pin{from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:none}}
.ent{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin:8px 0;box-shadow:var(--shadow)}
.ent.latest{border-left:5px solid var(--ok)}.eh{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;margin-bottom:6px}
.tag{font-size:.68em;font-weight:700;letter-spacing:.05em;text-transform:uppercase;padding:1px 9px;border-radius:9px;background:var(--ok);color:#06240f}
.earlier{margin:16px 0 2px;color:var(--mut);font-size:.8em;font-weight:700;text-transform:uppercase;letter-spacing:.06em}
details.old>summary{font-weight:400}details.old>summary small{margin-left:6px}details.old .ent{border:0;box-shadow:none;padding:4px 0;margin:2px 0}
.pgrp{margin:10px 0 4px}.pgrp h4{margin:0 0 4px;font-size:.78em;text-transform:uppercase;letter-spacing:.06em;color:var(--acc2);border-bottom:1px solid var(--line);padding-bottom:2px}
.pgrp ul{margin:4px 0;padding-left:20px}.pg-dc h4{color:#c0392b}.pg-fu h4{color:#d98a00}.pg-as h4{color:#2f6fd6}.pg-run h4{color:#8e5bd6}
.fld{margin:7px 0}.fk{display:block;font-size:.72em;text-transform:uppercase;letter-spacing:.04em;color:var(--mut)}
.txt{white-space:pre-wrap;word-break:break-word;tab-size:4;line-height:1.5}.txt.ab{color:var(--ab);font-weight:600}
html.mono .txt,html.mono .pane td{font-family:ui-monospace,SFMono-Regular,Consolas,Menlo,monospace;font-size:.88em}
.pb{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 12px;margin:8px 0;box-shadow:var(--shadow)}
.pb-h{display:flex;gap:10px;align-items:baseline}.pb-h .go{margin-left:auto}
.clamp{max-height:9.5em;overflow:hidden;-webkit-mask-image:linear-gradient(#000 70%,transparent);mask-image:linear-gradient(#000 70%,transparent)}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:10px;overflow:hidden;margin:2px 0 10px}
.seg button{border:0;border-radius:0}.seg button.on{background:var(--acc);color:#fff}
/* lab view: wrap instead of cutting words */
table.lab td,table.lab th{white-space:normal;overflow-wrap:anywhere;word-break:normal}
table.lab td:first-child,table.lab th:first-child{min-width:150px;max-width:260px}
table.lab .lt{white-space:nowrap}table.lab td.lv{min-width:130px;max-width:none;overflow-wrap:anywhere}
td.lv small.ln{display:block;font-size:.78em;font-weight:400;color:var(--mut);margin-top:2px;text-align:center}
table.lab2 td,.lcard b,.lreq td{white-space:normal;overflow-wrap:anywhere}
.lplot{overflow:visible}.lcard{min-width:0}
/* one blood-pressure box */
.bpbox{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin:8px 0 14px;box-shadow:var(--shadow)}
.bph{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:baseline;margin-bottom:4px}.bph .k{margin-left:auto}
.bph .lg{font-weight:700;font-size:.85em}.lg.bps{color:#d1453b}.lg.bpd{color:#2f6fd6}
.bpchart{width:100%;height:auto;display:block;overflow:visible}
.bpchart .gr{stroke:var(--line);stroke-width:1}.bpchart .ax{fill:var(--mut);font-size:11px}
.bpchart .ln{fill:none;stroke-width:2.4;stroke-linejoin:round;stroke-linecap:round;stroke-dasharray:1;stroke-dashoffset:1;animation:draw 1.1s ease-out .1s forwards}
.bpchart .bps{stroke:#d1453b}.bpchart .bpd{stroke:#2f6fd6}.bpchart circle.bps{fill:#d1453b;stroke:var(--card);stroke-width:1.2}.bpchart circle.bpd{fill:#2f6fd6;stroke:var(--card);stroke-width:1.2}
.bpchart .dot{opacity:0;transform-box:fill-box;transform-origin:center;animation:dotin .35s ease 1s forwards}
.bpchart .dot:hover{r:5.5}
/* motion: tab content, lab views, charts, tiles, the pinned header */
@keyframes draw{to{stroke-dashoffset:0}}
@keyframes dotin{from{opacity:0;transform:scale(.3)}to{opacity:1;transform:scale(1)}}
@keyframes fh{from{opacity:0;transform:translateY(-8px)}to{opacity:1;transform:none}}
@keyframes rowin{from{opacity:0;transform:translateY(5px)}to{opacity:1;transform:none}}
.sub:not([hidden]){animation:pin .28s ease both}
table.lab tr,.dosetab tr,tr.dayrow{animation:rowin .32s ease both}
.tile,.lcard,.lreq,.bpbox,.dg{transition:transform .18s ease,box-shadow .18s ease}
.tile:hover,.lcard:hover{transform:translateY(-2px);box-shadow:0 5px 14px rgba(0,0,0,.14)}
#fhdr.show{animation:fh .2s ease both}
.seg button{transition:background .2s ease,color .2s ease}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}.bpchart .ln{stroke-dashoffset:0}.bpchart .dot{opacity:1}}
.tscroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
.tscroll table{display:table;overflow:visible;width:100%}
.tscroll td:first-child{position:sticky;left:0;background:var(--card);z-index:2;box-shadow:1px 0 0 var(--line)}
#fhdr{position:fixed;z-index:15;overflow:hidden;display:none;pointer-events:none;box-shadow:0 3px 6px rgba(0,0,0,.14);background:var(--card)}
#fhdr table{border-collapse:collapse;table-layout:fixed;margin:0;max-width:none;font-size:inherit}
#fhdr th{background:var(--soft);position:static}
.gab{font-weight:700}.gab.H{color:var(--hi)}.gab.L{color:var(--lo)}.gab.A{color:#c77700}
tr.dayrow td{background:var(--soft);font-weight:700;color:var(--acc2);border-top:2px solid var(--line)}
.tscroll tr.dayrow td:first-child{background:var(--soft)}
table.lab th.ld{text-align:center;background:var(--soft);border-left:1px solid var(--line);font-size:.95em}
table.lab{font-size:.84em}table.lab td:first-child,table.lab th:first-child{position:sticky;left:0;background:var(--card);z-index:1;min-width:150px;border-right:1px solid var(--line)}
table.lab th:first-child{background:var(--soft);z-index:2}
table.lab tr.ph td{position:static;min-width:0;background:var(--soft);border-right:0;font-weight:700;color:var(--acc2)}
.lt{font-size:.8em;line-height:1.35;font-weight:400;color:var(--ink)}.lt span{display:block;font-size:.8em;text-transform:uppercase;letter-spacing:.04em;color:var(--mut)}
.lhd{display:flex;gap:12px}.lt{white-space:nowrap}.lt+.lt{padding-left:12px;border-left:1px dashed var(--line)}th.lc{min-width:200px}.tat{font-size:.74em;color:var(--mut);margin-top:3px}
td.lv{text-align:center;min-width:200px}td.lv b{font-size:1.03em}td.lv.H b{color:var(--hi)}td.lv.L b{color:var(--lo)}td.lv.A b{color:#c77700}
td.lv.H{background:rgba(192,38,45,.09)}td.lv.L{background:rgba(31,99,201,.09)}td.lv.A{background:rgba(199,119,0,.1)}td.lr{color:var(--mut);white-space:nowrap}
.fl{font-style:normal;font-size:.68em;font-weight:800;border-radius:6px;padding:0 5px;margin-left:5px;color:var(--flt);vertical-align:middle}
.fl.H{background:var(--hi)}.fl.L{background:var(--lo)}.fl.A{background:#e0902b}
.lab-wrap.collapsed .old{display:none}.lab-wrap>button{margin-bottom:8px}.spark{color:var(--acc2);vertical-align:middle}td.sp{min-width:72px}
.pend{color:var(--mut)}.ext{font-size:.7em;color:var(--mut);border:1px solid var(--line);border-radius:6px;padding:0 5px;font-style:normal}
.lreq{margin:12px 0;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 12px;box-shadow:var(--shadow)}
.lh2{display:flex;flex-wrap:wrap;gap:6px 16px;align-items:center;margin-bottom:6px}.lh2>b{color:var(--acc2)}
.flow{display:inline-flex;flex-wrap:wrap;gap:4px 10px;align-items:center;background:var(--soft);border-radius:10px;padding:3px 12px;font-size:.85em}.flow .arrow{color:var(--mut)}
table.lab2{table-layout:fixed}table.lab2 td:nth-child(2){font-weight:700}table.lab2 th:nth-child(1){width:27%}table.lab2 th:nth-child(2){width:14%}table.lab2 th:nth-child(3){width:8%}table.lab2 th:nth-child(4){width:15%}table.lab2 th:nth-child(5){width:13%}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin:6px 0 12px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 10px;box-shadow:var(--shadow)}
.tile span{display:block;font-size:.72em;color:var(--mut);text-transform:uppercase}.tile b{font-size:1.3em;margin-right:6px}.tile small{display:block;color:var(--mut);font-size:.72em}
section{margin-bottom:26px}
.ctl{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px;margin:8px 0}
.ctl>input{width:100%;padding:10px;font-size:1.05em;border:2px solid var(--acc2);border-radius:8px;background:var(--bg);color:var(--ink)}
.row{margin-top:8px;display:flex;flex-wrap:wrap;gap:6px;align-items:center}.fb.on{background:var(--acc);color:#fff;border-color:var(--acc)}
select{padding:6px;border-radius:6px;background:var(--card);color:var(--ink);border:1px solid var(--line)}
tr[data-sex]{cursor:pointer;transition:background .15s}tr[data-sex]:hover{background:var(--soft)}a{color:var(--acc2)}.dt{white-space:nowrap}
.drug{border:1px solid var(--line);border-left:5px solid var(--ok);border-radius:10px;padding:8px 11px;margin:7px 0;background:var(--card);box-shadow:var(--shadow)}
.drug.STOPPED{border-left-color:#8793a0;opacity:.8}.drug .dn{font-weight:700;font-size:1.02em}.drug .dn small{font-weight:400;color:var(--mut)}
.drug .dl{margin:3px 0;font-size:.95em;white-space:pre-wrap}.drug .dm{font-size:.82em;color:var(--mut);margin-top:1px;white-space:pre-wrap}
.pill{display:inline-block;padding:0 8px;border-radius:9px;font-size:.7em;font-weight:700;color:#fff;background:#2e9d5b;margin-left:7px;vertical-align:middle}
.pill.STOPPED{background:#8793a0}.pill.PRN{background:#c77700}
.chips{margin-top:5px;font-size:.85em}.chips span{display:inline-block;background:var(--chip);border:1px solid var(--chipb);border-radius:10px;padding:1px 9px;margin:2px 4px 0 0;font-size:.85em}
.warn{background:var(--warnbg);border:1px solid var(--warnb);padding:8px;border-radius:8px;font-size:.85em}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
@media print{.topbar,.tabbar,.pn,.seg,.lab-wrap>button{display:none!important}.pane[hidden]{display:block!important}.lab-wrap.collapsed .old{display:table-cell!important}.sub[hidden]{display:block!important}body{background:#fff}}""")

THEME_INIT = ("<script>(function(){try{var h=document.documentElement,t=localStorage.getItem('theme')||(window.matchMedia&&"
              "matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');h.dataset.theme=t;"
              "if(localStorage.getItem('mono')=='1')h.classList.add('mono')}catch(e){}})()</script>")

CAL_BAR = ("<div class=topbar><b class=brand>🏥 Round sheet</b><span class=sp></span>"
           "<button id=calbtn onclick='togCal()'>📅 Dates: Ethiopian (EC)</button>"
           "<button id=thbtn onclick='togTheme()'>🌙 Night mode</button>"
           "<button id=fnbtn onclick='togFont()' title='Show notes in a fixed-width font so indentation lines up exactly'>Aa Exact spacing</button>"
           "<button onclick=\"document.querySelectorAll('details').forEach(function(x){x.open=true})\">Expand all</button>"
           "<button onclick=\"document.querySelectorAll('details').forEach(function(x){x.open=false})\">Collapse all</button></div>"
           "<script>var CAL=(function(){try{return localStorage.getItem('cal2')||'E'}catch(e){return 'E'}})();"
           "var ETM=['Meskerem','Tikimt','Hidar','Tahsas','Tir','Yekatit','Megabit','Miazia','Ginbot','Sene','Hamle','Nehase','Pagume'];"
           "function g2e(y,m,d){var j=Math.floor(Date.UTC(y,m-1,d)/864e5)+2440588-1723856,r=j%1461,n=r%365+365*Math.floor(r/1460);"
           "return [4*Math.floor(j/1461)+Math.floor(r/365)-Math.floor(r/1460),Math.floor(n/30)+1,n%30+1]}"
           "function ecs(s,short){if(CAL!='E'||s==null)return s;return String(s).replace(/(\\d{4})-(\\d\\d)-(\\d\\d)/g,function(a,y,m,d){var e=g2e(+y,+m,+d);"
           "return short?e[2]+' '+ETM[e[1]-1].slice(0,3):e[2]+' '+ETM[e[1]-1]+' '+e[0]})}"
           "var CALHOOKS=[];"
           "function paintCal(r){r=(r&&r.querySelectorAll)?r:document;r.querySelectorAll('.dt').forEach(function(e){e.textContent=(CAL=='E'?e.dataset.e:e.dataset.g)});"
           "document.querySelectorAll('.calwrap').forEach(function(e){e.hidden=(e.dataset.cal!=CAL)});"
           "document.querySelectorAll('.calsw button').forEach(function(b){b.classList.toggle('on',b.dataset.c==CAL)});"
           "r.querySelectorAll('[data-eg]').forEach(function(e){var g=e.dataset.eg;e.textContent=CAL=='E'?ecs(g):g});"
           "CALHOOKS.forEach(function(f){try{f()}catch(x){}});"
           "var b=document.getElementById('calbtn');if(b)b.textContent=CAL=='E'?'📅 Dates: Ethiopian (EC)':'📅 Dates: Gregorian'}"
           "function setCal(c){CAL=c;try{localStorage.setItem('cal2',c)}catch(e){};paintCal()}"
           "function paintDays(){var n=new Date(),t=Date.UTC(n.getFullYear(),n.getMonth(),n.getDate());"
           "var iso=n.getFullYear()+'-'+('0'+(n.getMonth()+1)).slice(-2)+'-'+('0'+n.getDate()).slice(-2);"
           "document.querySelectorAll('.hd').forEach(function(e){var p=(e.dataset.from||'').split('-');if(p.length<3)return;"
           "var k=Math.round((t-Date.UTC(+p[0],p[1]-1,+p[2]))/864e5);if(k>=0)e.textContent=k});"
           "document.querySelectorAll('.cd[data-d]').forEach(function(e){e.classList.toggle('today',e.dataset.d==iso)})}"
           "function togCal(){CAL=CAL=='E'?'G':'E';try{localStorage.setItem('cal2',CAL)}catch(e){};paintCal()}"
           "function lblUI(){var H=document.documentElement,t=document.getElementById('thbtn'),f=document.getElementById('fnbtn');"
           "if(t)t.textContent=H.dataset.theme=='dark'?'☀️ Day mode':'🌙 Night mode';"
           "if(f)f.textContent=H.classList.contains('mono')?'Aa Normal font':'Aa Exact spacing'}"
           "function togTheme(){var H=document.documentElement;H.dataset.theme=H.dataset.theme=='dark'?'light':'dark';"
           "try{localStorage.setItem('theme',H.dataset.theme)}catch(e){};lblUI()}"
           "function togFont(){var H=document.documentElement;H.classList.toggle('mono');"
           "try{localStorage.setItem('mono',H.classList.contains('mono')?'1':'0')}catch(e){};lblUI()}"
           "window.addEventListener('load',function(){paintCal();lblUI();paintDays()})</script>")

APP_JS = "<script>" + r"""(function(){
var D=document;
function st(k,v){try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v)}catch(e){}return null}
function hold(el,fn){   // run fn, then put el back where it was on screen (instant, never animated)
  var t0=el.getBoundingClientRect().top;fn();var d=el.getBoundingClientRect().top-t0;
  if(Math.abs(d)>1){var h=D.documentElement;h.style.scrollBehavior='auto';window.scrollBy(0,d);h.style.scrollBehavior=''}
}
function lzs(p){return p?[].filter.call(p.children,function(x){return x.tagName==='SCRIPT'&&x.type==='text/x-lz'}):[]}
function lzput(s){var h=s.textContent.replace(/<\\\//g,'</');s.insertAdjacentHTML('beforebegin',h);s.remove()}
function realize(p,all){        // lazy tab: inert text -> real elements (first piece at once, the rest a slice at a time unless all=true)
  var ss=lzs(p);if(!ss.length)return false;
  if(p._txt==null)p._txt=ss.map(function(x){return x.textContent}).join(' ').replace(/<[^>]*>/g,' ');
  lzput(ss.shift());
  function paint(){if(window.paintCal)window.paintCal(p)}
  paint();
  function done(){paint()}
  if(all||!ss.length){ss.forEach(lzput);done();return true}
  (function step(){var s=ss.shift();if(!s)return done();if(s.parentNode){lzput(s);paint()}ss.length?setTimeout(step,0):done()})();return true}
function ptext(p){if(p._txt!=null)return p._txt;var ss=lzs(p);if(ss.length){p._txt=ss.map(function(x){return x.textContent}).join(' ').replace(/<[^>]*>/g,' ');return p._txt}return p.textContent}
window.addEventListener('beforeprint',function(){[].forEach.call(D.querySelectorAll('.pane'),function(p){realize(p,true)})});
function openTab(pv,key,keep){
  var btn=pv.querySelector('.tab[data-t="'+key+'"]');
  if(!btn){btn=pv.querySelector('.tab');key=btn.dataset.t}
  var bar=keep&&pv.querySelector('.tabbar'),panes=keep&&pv.querySelector('.panes'),bb=0,stuck=false;
  if(bar&&panes){                      // the user is switching tabs: keep the tab bar exactly where it is on screen
    bb=bar.getBoundingClientRect().bottom;stuck=panes.getBoundingClientRect().top<bb;
    panes.style.minHeight=Math.max(0,innerHeight-bb)+'px'}   // the page stays tall enough, so a short tab never drags the view up
  var tl=[].slice.call(pv.querySelectorAll('.tab')),pi=tl.indexOf(pv.querySelector('.tab.on')),ni=tl.indexOf(btn);
  if(pi>-1&&ni>-1&&pi!==ni)pv.dataset.dir=ni>pi?'r':'l';
  tl.forEach(function(b){var on=b===btn;b.classList.toggle('on',on);b.setAttribute('aria-selected',on)});
  pv.querySelectorAll('.pane').forEach(function(p){var on=p.dataset.p==key;
    if(on&&p.hidden){realize(p);p.hidden=false;p.classList.remove('in');void p.offsetWidth;p.classList.add('in')}else if(!on){p.hidden=true}});
  pv.dataset.cur=key;st('tab',key);
  if(bar&&panes&&stuck){               // you were scrolled into the old tab: the new tab starts right under the bar (the bar does not move)
    var d=panes.getBoundingClientRect().top-bb;
    if(Math.abs(d)>1){var h=D.documentElement;h.style.scrollBehavior='auto';window.scrollBy(0,d);h.style.scrollBehavior=''}}
  var tb=btn.parentNode,br=btn.getBoundingClientRect(),tr=tb.getBoundingClientRect();   // centre the tab inside the bar: sideways only, the page never moves
  if(tb.scrollBy)tb.scrollBy({left:br.left+br.width/2-(tr.left+tr.width/2),behavior:'smooth'});
}
function mgApply(w){var n=+w.dataset.n,win=w.dataset.win=='all'?n:+w.dataset.win,off=+w.dataset.off||0;
  off=Math.max(0,Math.min(off,Math.max(0,n-win)));w.dataset.off=off;
  var hi=n-off,lo=Math.max(0,hi-win);
  [].forEach.call(w.querySelectorAll('[data-i]'),function(c){var i=+c.dataset.i;c.classList.toggle('off',i<lo||i>=hi)});
  [].forEach.call(w.querySelectorAll('[data-mw]'),function(b){b.classList.toggle('on',b.dataset.mw==w.dataset.win)});
  var a=w.querySelector('th[data-i="'+lo+'"]'),z=w.querySelector('th[data-i="'+(hi-1)+'"]'),l=w.querySelector('.mgl');
  if(l&&a&&z){var da=a.dataset.day,dz=z.dataset.day,f=window.ecs||function(x){return x};l.textContent=f(da)+(da==dz?'':' \u2192 '+f(dz))+'  \u00b7  '+(hi-lo)+' day'+((hi-lo)==1?'':'s')}
  var eb=w.querySelector('[data-mm="1"]'),lb=w.querySelector('[data-mm="-1"]');if(eb)eb.disabled=lo<=0;if(lb)lb.disabled=off<=0}
if(window.CALHOOKS)CALHOOKS.push(function(){[].forEach.call(D.querySelectorAll('.mgw'),mgApply)});
function vitClear(pane){
  var t=pane.querySelector('table.vtab'),f=pane.querySelector('table.vflagtab'),b=pane.querySelector('.vbar');
  [t,f].forEach(function(x){if(!x)return;[].forEach.call(x.querySelectorAll('[hidden]'),function(n){n.hidden=false})});
  if(b){b.hidden=true;b.textContent=''}
  [].forEach.call(pane.querySelectorAll('[data-vit].on,.bpbox.on'),function(n){n.classList.remove('on')});pane._vit=null}
function vitFilter(el){
  var pane=el.closest('.pane'),key=el.dataset.vit,t=pane.querySelector('table.vtab');if(!t)return;
  if(pane._vit===key){vitClear(pane);return}
  vitClear(pane);pane._vit=key;
  var names=key.split(','),hd=[].map.call(t.rows[0].cells,function(c){return c.textContent.trim()}),keep=[0],i;
  for(i=1;i<hd.length;i++)if(names.indexOf(hd[i])>-1)keep.push(i);
  var n=0,rows=[].slice.call(t.rows,1),dayrow=null,dayhas=false;
  function endDay(){if(dayrow)dayrow.hidden=!dayhas}
  t.rows[0]&&[].forEach.call(t.rows[0].cells,function(c,j){c.hidden=keep.indexOf(j)<0});
  rows.forEach(function(r){
    if(r.classList.contains('dayrow')){endDay();dayrow=r;dayhas=false;return}
    var vis=keep.some(function(j){return j>0&&r.cells[j]&&r.cells[j].textContent.trim()!==''});
    r.hidden=!vis;if(vis){n++;dayhas=true}
    [].forEach.call(r.cells,function(c,j){c.hidden=keep.indexOf(j)<0})});
  endDay();
  var f=pane.querySelector('table.vflagtab');
  if(f)[].slice.call(f.rows,1).forEach(function(r){if(r.classList.contains('dayrow'))return;r.hidden=names.indexOf((r.cells[1]||{}).textContent.trim())<0});
  var b=pane.querySelector('.vbar');
  if(b){b.hidden=false;b.textContent='';var sp=D.createElement('span'),bt=D.createElement('button');
    sp.innerHTML='Showing only <b></b>: '+n+' reading'+(n==1?'':'s');sp.querySelector('b').textContent=el.dataset.vit.replace(/,/g,' / ');
    bt.type='button';bt.textContent='Show all vitals';bt.onclick=function(){vitClear(pane)};b.appendChild(sp);b.appendChild(bt)}
  el.classList.add('on');var bx=el.closest('.bpbox');if(bx)bx.classList.add('on');
  t.scrollIntoView({block:'nearest',behavior:'smooth'})}
window.pf=function(inp){
  var pv=inp.closest('.pv'),q=inp.value.toLowerCase().split(/\s+/).filter(Boolean),first=null;
  pv.querySelectorAll('.tab').forEach(function(b){
    var p=pv.querySelector('.pane[data-p="'+b.dataset.t+'"]'),t=ptext(p).toLowerCase(),
        ok=q.every(function(w){return t.indexOf(w)>-1}),real=b.dataset.t!='ov'&&b.dataset.t!='more';
    b.classList.toggle('hit',q.length>0&&ok&&real);b.classList.toggle('miss',q.length>0&&!ok);
    if(q.length&&ok&&real&&!first)first=b.dataset.t});
  var cur=pv.querySelector('.tab[data-t="'+pv.dataset.cur+'"]');
  if(first&&cur&&cur.classList.contains('miss'))openTab(pv,first,true);
};
function jump(j){
  var pv=j.closest('.pv');openTab(pv,j.dataset.jump);
  var pane=pv.querySelector('.pane[data-p="'+j.dataset.jump+'"]');realize(pane,true);var at=j.dataset.at||'',find=(j.dataset.find||'').toLowerCase(),tg=null,els;
  if(j.dataset.jump=='drugs'&&find){
    els=[].slice.call(pane.querySelectorAll('.dg[data-drug]')).filter(function(x){return x.dataset.drug==find});
    tg=els.filter(function(x){return(x.dataset.ats||'').split('|').indexOf(at)>-1})[0]||els[0]}
  if(!tg&&at){
    els=[].slice.call(pane.querySelectorAll('[data-at]')).filter(function(x){return x.dataset.at==at});
    tg=els.filter(function(x){return x.classList.contains('major')})[0]||els[0];
    if(tg&&find){var f=[].slice.call(tg.querySelectorAll('[data-form]')).filter(function(x){return x.dataset.form.toLowerCase()==find})[0];if(f)tg=f}}
  if(!tg){tg=pane;}
  for(var p=tg.parentElement;p&&p!==pane;p=p.parentElement){if(p.tagName=='DETAILS')p.open=true}
  if(tg.tagName=='DETAILS')tg.open=true;
  if(tg.style&&tg.style.display=='none'){var all=pane.querySelector('.tlf button[data-f="all"]');if(all)all.click()}
  var sub=tg.closest&&tg.closest('.sub[hidden]');
  window.scrollTo({top:Math.max(0,tg.getBoundingClientRect().top+window.scrollY-120),behavior:'smooth'});
  tg.classList.remove('flash');void tg.offsetWidth;tg.classList.add('flash');setTimeout(function(){tg.classList.remove('flash')},3500);
}
D.addEventListener('keydown',function(e){if((e.key=='Enter'||e.key==' ')&&e.target.matches&&e.target.matches('[role=button]')){e.preventDefault();e.target.click()}});
D.addEventListener('click',function(e){
  var vt=e.target.closest('[data-vit]');if(vt){var vp=vt.closest('.pane'),src=vp&&[].filter.call(vp.querySelectorAll('svg.vsrc'),function(x){return x.getAttribute('data-key')===vt.dataset.vit})[0];
    if(src&&window.openBig){window.openBig(src);return}vitFilter(vt);return}
  var mb=e.target.closest('.mgw [data-mw],.mgw [data-mm]');if(mb){var mw=mb.closest('.mgw');
    if(mb.dataset.mw){mw.dataset.win=mb.dataset.mw;mw.dataset.off=0}
    else{var stp=mw.dataset.win=='all'?0:+mw.dataset.win,mm=+mb.dataset.mm;mw.dataset.off=mm==0?0:(+mw.dataset.off||0)+mm*stp}
    mgApply(mw);return}
  var t=e.target.closest('.tab');if(t){openTab(t.closest('.pv'),t.dataset.t,true);return}
  var g=e.target.closest('[data-go]');if(g){var pv=g.closest('.pv');openTab(pv,g.dataset.go);
    window.scrollTo({top:Math.max(0,pv.getBoundingClientRect().top+window.scrollY-10),behavior:'smooth'});return}
  var mo=e.target.closest('.cmore');if(mo){var td=mo.closest('td');var op=td.classList.toggle('open');
    mo.textContent=op?'show less':'+'+mo.dataset.n+' more';return}
  var j=e.target.closest('[data-jump]');if(j){jump(j);return}
  var s=e.target.closest('.seg button');if(s){var pane=s.closest('.pane');
    var bl=[].slice.call(s.parentNode.querySelectorAll('button')),oi=bl.findIndex(function(b){return b.classList.contains('on')}),dir=bl.indexOf(s)>oi?'r':'l';
    bl.forEach(function(b){b.classList.toggle('on',b===s);b.setAttribute('aria-pressed',b===s)});
    hold(s.parentNode,function(){pane.querySelectorAll('.sub').forEach(function(x){var show=x.dataset.s==s.dataset.s;if(show&&x.hidden)x.dataset.dir=dir;x.hidden=!show})});return}
  var o=e.target.closest('[data-old]');if(o){var c=o.closest('.lab-wrap').classList.toggle('collapsed');
    o.textContent=c?o.dataset.more:o.dataset.less;return}
  var r=e.target.closest('.pc[data-sex]');if(r&&!e.target.closest('a,button,input,select')){
    var a=r.querySelector('a[href^="#"]');if(a)location.hash=a.getAttribute('href')}
});
function codes(){return [].filter.call(D.querySelectorAll('.pc[data-sex]'),function(r){return r.style.display!='none'})
  .map(function(r){return r.querySelector('a.pc-name').getAttribute('href').slice(1)})}
function route(){
  var secs=D.querySelectorAll('section.pt-sec');if(!secs.length)return;
  var h=decodeURIComponent(location.hash.slice(1)),cur=null;
  secs.forEach(function(s){var on=s.dataset.code==h;s.classList.toggle('cur',on);if(on)cur=s});
  var lv=D.getElementById('listview');if(lv)lv.style.display=cur?'none':'';
  if(!cur)return;
  var list=codes();if(list.indexOf(h)<0)list=[].map.call(secs,function(s){return s.dataset.code});
  var i=list.indexOf(h),pr=cur.querySelector('.pn .prev'),nx=cur.querySelector('.pn .next');
  if(pr){pr.href=i>0?'#'+list[i-1]:'#';pr.classList.toggle('dis',i<=0)}
  if(nx){nx.href=i<list.length-1?'#'+list[i+1]:'#';nx.classList.toggle('dis',i>=list.length-1)}
  openTab(cur.querySelector('.pv'),st('tab')||'ov');window.scrollTo(0,0);
}
window.addEventListener('hashchange',route);
window.addEventListener('keydown',function(e){
  if(e.key=='Escape'&&location.hash&&!/INPUT|SELECT|TEXTAREA/.test(D.activeElement.tagName))location.hash=''});
window.addEventListener('load',function(){
  D.querySelectorAll('.pv').forEach(function(pv){if(!pv.closest('.pt-sec'))openTab(pv,st('tab')||'ov')});route()});
})();
/* auto9: no floating header copy any more; headers are sticky inside the table's own scroll box (FIX_JS / FIX_CSS) */""" + "</script>"


GRAPH_JS = "<script>" + r"""(function(){
var D=document,tip=D.createElement('div'),gz=null,cur=null,pinned=false,down=null;
tip.id='gtip';tip.hidden=true;D.body.appendChild(tip);
function el(t,c,x){var e=D.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function pts(s){var a=[].slice.call(s.querySelectorAll('circle[data-d]')).sort(function(p,q){return +p.getAttribute('cx')-+q.getAttribute('cx')}),o=[],last=null;
  a.forEach(function(c){var i=c.getAttribute('data-i');if(i!==null&&last===i)return;last=i;o.push(c)});return o}
function nearest(s,x){var b=null,bd=1e9;[].forEach.call(s.querySelectorAll('circle[data-d]'),function(c){var r=c.getBoundingClientRect(),d=Math.abs(r.left+r.width/2-x);if(d<bd){bd=d;b=c}});return b}
function clear(s){if(!s)return;[].forEach.call(s.querySelectorAll('circle.hot'),function(c){c.classList.remove('hot')});var g=s.querySelector('.gd');if(g)g.remove()}
function place(c){var r=c.getBoundingClientRect(),tw=tip.offsetWidth,th=tip.offsetHeight,x=r.left+r.width/2-tw/2,y=r.top-th-12;
  x=Math.max(8,Math.min(innerWidth-tw-8,x));if(y<8)y=r.bottom+12;tip.style.left=x+'px';tip.style.top=y+'px'}
function hide(force){if(pinned&&!force)return;tip.hidden=true;clear(cur);cur=null;pinned=false}
function show(s,c,pin){
  if(!c)return;
  if(s._c===c&&!tip.hidden&&cur===s){if(pin&&!pinned){pinned=true;tip.className='pin'}return}
  if(cur&&cur!==s)clear(cur);
  cur=s;clear(s);s._c=c;
  var i=c.getAttribute('data-i');
  [].forEach.call(s.querySelectorAll('circle[data-d]'),function(k){if(k===c||(i!==null&&k.getAttribute('data-i')===i))k.classList.add('hot')});
  var vb=s.viewBox.baseVal,g=D.createElementNS('http://www.w3.org/2000/svg','line'),cx=c.getAttribute('cx');
  g.setAttribute('class','gd');g.setAttribute('x1',cx);g.setAttribute('x2',cx);g.setAttribute('y1',vb.y);g.setAttribute('y2',vb.y+vb.height);
  s.insertBefore(g,s.firstChild);
  tip.textContent='';
  var v=el('div','gv');v.appendChild(el('b',null,c.getAttribute('data-v')));
  var f=c.getAttribute('data-f');if(f)v.appendChild(el('i','fl '+f,f==='A'?'!':f));
  tip.appendChild(v);tip.appendChild(el('div','gt2',ecs(c.getAttribute('data-d'))));
  var rs=c.getAttribute('data-g');if(rs)tip.appendChild(el('div','gt2','Resulted '+ecs(rs)));
  var rf=s.getAttribute('data-ref');if(rf)tip.appendChild(el('div','gt2','Reference '+rf));
  var n=c.getAttribute('data-w');if(n)tip.appendChild(el('div','gt3',n));
  if(pin&&!s.closest('#gz')&&s.getAttribute('data-name')){var bt=el('button','gopen','Open large graph');bt.type='button';
    bt.addEventListener('click',function(){hide(true);openBig(s)});tip.appendChild(bt)}
  pinned=!!pin;tip.className=pin?'pin':'';tip.hidden=false;place(c)
}
function fmt(v){return Math.abs(v)>=100?String(Math.round(v)):String(Math.round(v*100)/100)}
function buildBig(P,s,name){
  var NS='http://www.w3.org/2000/svg',W=640,H=300,L=54,R=18,T=18,B=38,lo=parseFloat(s.getAttribute('data-lo')),hi=parseFloat(s.getAttribute('data-hi'));
  var vals=P.map(function(p){return p.n});P.forEach(function(p){if(!isNaN(p.n2))vals.push(p.n2)});if(!isNaN(lo))vals.push(lo);if(!isNaN(hi))vals.push(hi);
  var mn=Math.min.apply(null,vals),mx=Math.max.apply(null,vals),pad=(mx-mn)*.12||Math.abs(mx)*.1||1;mn-=pad;mx+=pad;
  var t0=P[0].m,t1=P[P.length-1].m,sp=(t1-t0)||1;
  function X(m){return P.length>1?L+(m-t0)/sp*(W-L-R):(L+W-R)/2}function Y(v){return T+(mx-v)/(mx-mn)*(H-T-B)}
  var svg=D.createElementNS(NS,'svg');svg.setAttribute('viewBox','0 0 '+W+' '+H);svg.setAttribute('class','lplot ix big');svg.setAttribute('tabindex','0');
  svg.setAttribute('role','img');svg.setAttribute('aria-label',name+' over time');svg.setAttribute('data-ref',s.getAttribute('data-ref')||'');
  function add(tag,at,tx){var e=D.createElementNS(NS,tag);for(var k in at)e.setAttribute(k,at[k]);if(tx!=null)e.textContent=tx;svg.appendChild(e);return e}
  if(!isNaN(hi)||!isNaN(lo)){var yt=!isNaN(hi)?Y(hi):T,yb=!isNaN(lo)?Y(lo):H-B;add('rect',{'class':'band',x:L,y:yt,width:W-L-R,height:Math.max(yb-yt,1)})}
  var raw=(mx-mn)/4,mag=Math.pow(10,Math.floor(Math.log(raw)/Math.LN10)),rr=raw/mag,stp=(rr<1.5?1:rr<3?2:rr<7?5:10)*mag;   // round tick values (1, 2, 5, 10 ...)
  for(var v=Math.ceil(mn/stp)*stp;v<=mx+stp*1e-6;v+=stp){var y=Y(v);add('line',{'class':'gr',x1:L,x2:W-R,y1:y,y2:y});add('text',{'class':'ax big',x:L-8,y:y,dy:4,'text-anchor':'end'},fmt(Math.round(v/stp)*stp))}
  var TWO=P.some(function(p){return !isNaN(p.n2)});
  add('polyline',{'class':TWO?'ln sys':'ln',points:P.map(function(p){return X(p.m).toFixed(1)+','+Y(p.n).toFixed(1)}).join(' ')});
  var P2=P.filter(function(p){return !isNaN(p.n2)});
  if(P2.length>1)add('polyline',{'class':'ln ln2',points:P2.map(function(p){return X(p.m).toFixed(1)+','+Y(p.n2).toFixed(1)}).join(' ')});
  var step=Math.max(1,Math.ceil((P.length-1)/4)),shown={};
  for(var j=0;j<P.length;j+=step)shown[j]=1;shown[P.length-1]=1;
  Object.keys(shown).forEach(function(j){j=+j;var d=(P[j].d||'').replace('Sent ','');add('text',{'class':'ax big',x:X(P[j].m),y:H-14,'text-anchor':j===0?'start':(j===P.length-1?'end':'middle')},CAL=='E'?ecs(d.slice(0,10),true):d.slice(5,10))});
  P.forEach(function(p,i){add('circle',{'class':'lp '+(TWO?'sys ':'')+p.f+(p.q?' qual':''),cx:X(p.m).toFixed(1),cy:Y(p.n).toFixed(1),r:4.8,'data-i':i,'data-d':p.d,'data-g':p.g,'data-v':p.v,'data-f':p.f,'data-w':p.w});
    if(!isNaN(p.n2))add('circle',{'class':'lp d2 '+p.f,cx:X(p.m).toFixed(1),cy:Y(p.n2).toFixed(1),r:4.4,'data-i':i,'data-d':p.d,'data-g':p.g,'data-v':p.v,'data-f':p.f,'data-w':p.w})});
  return svg}
window.openBig=function(s){openBig(s)};
function closeBig(){if(!gz)return;var r=gz._ret;gz.remove();gz=null;D.documentElement.classList.remove('gzopen');hide(true);if(r&&r.focus)try{r.focus()}catch(e){}}
function openBig(s){
  hide(true);if(gz)closeBig();
  var name=s.getAttribute('data-name'),unit=s.getAttribute('data-unit')||'',ref=s.getAttribute('data-ref')||'';
  var P=[].slice.call(s.querySelectorAll('circle[data-d]')).sort(function(a,b){return +a.getAttribute('data-m')-+b.getAttribute('data-m')}).map(function(c){
    return {d:c.getAttribute('data-d'),g:c.getAttribute('data-g')||'',v:c.getAttribute('data-v'),f:c.getAttribute('data-f')||'',w:c.getAttribute('data-w')||'',n:+c.getAttribute('data-n'),n2:c.hasAttribute('data-n2')?+c.getAttribute('data-n2'):NaN,m:+c.getAttribute('data-m'),q:c.classList.contains('qual')}});
  var VIT=s.getAttribute('data-kind')==='vital';
  if(!P.length)return;
  gz=el('div');gz.id='gz';gz.setAttribute('role','dialog');gz.setAttribute('aria-label',name);gz._ret=D.activeElement;
  var card=el('div','gz-card'),h=el('div','gz-h');h.appendChild(el('b',null,name));if(unit)h.appendChild(el('span','k',unit));if(ref)h.appendChild(el('span','k','reference '+ref));
  var x=el('button','gz-x','\u2715');x.type='button';x.setAttribute('aria-label','Close');x.addEventListener('click',closeBig);h.appendChild(x);card.appendChild(h);
  if(VIT){var nn=P.map(function(p){return p.n}),mnI=nn.indexOf(Math.min.apply(null,nn)),mxI=nn.indexOf(Math.max.apply(null,nn)),
      avg=nn.reduce(function(a,b){return a+b},0)/nn.length,two=!isNaN(P[0].n2)||P.some(function(p){return !isNaN(p.n2)}),last=P[P.length-1];
    var st=el('div','gz-stat');[['Latest',last.v],[two?'Lowest systolic':'Lowest',P[mnI].v+' · '+(CAL=='E'?ecs(P[mnI].d.slice(0,10),true):P[mnI].d.slice(5,10))],[two?'Highest systolic':'Highest',P[mxI].v+' · '+(CAL=='E'?ecs(P[mxI].d.slice(0,10),true):P[mxI].d.slice(5,10))],
      ['Average',two?(Math.round(avg)+'/'+Math.round(P.reduce(function(a,p){return a+(isNaN(p.n2)?0:p.n2)},0)/Math.max(1,P.filter(function(p){return !isNaN(p.n2)}).length))+' mmHg'):(Math.round(avg*10)/10+(unit?' '+unit:''))],['Readings',String(P.length)+' · '+ecs(P[0].d.slice(0,10))+' \u2192 '+ecs(last.d.slice(0,10))]].forEach(function(x){
      var b=el('div','gz-chip');b.appendChild(el('small',null,x[0]));b.appendChild(el('b',null,x[1]));st.appendChild(b)});card.appendChild(st);
    if(two){var lg=el('p','k gz-hint','Red line: systolic \u00b7 blue line: diastolic');card.appendChild(lg)}}
  var box=el('div','gz-svg');box.appendChild(buildBig(P,s,name));card.appendChild(box);
  card.appendChild(el('p','k gz-hint','Move over the graph (or drag a finger across it) to read each '+(VIT?'reading':'result')+'. Arrow keys step through the points.'));
  var tb=el('table','gz-t'),hr=el('tr');(VIT?['Time','Reading']:['Sent','Resulted','Result','Note']).forEach(function(t){hr.appendChild(el('th',null,t))});tb.appendChild(hr);
  P.slice().reverse().forEach(function(p){var r=el('tr');r.appendChild(el('td',null,ecs(p.d.replace('Sent ',''))));if(!VIT)r.appendChild(el('td',null,p.g||'pending'));
    var c=el('td','rv');c.appendChild(el('b',null,p.v));if(p.f)c.appendChild(el('i','fl '+p.f,p.f==='A'?'!':p.f));r.appendChild(c);if(!VIT)r.appendChild(el('td','k',p.w));tb.appendChild(r)});
  var wr=el('div','gz-tw');wr.appendChild(tb);card.appendChild(wr);gz.appendChild(card);
  gz.addEventListener('pointerdown',function(e){if(e.target===gz)closeBig()});
  D.body.appendChild(gz);D.documentElement.classList.add('gzopen');x.focus()}
D.addEventListener('pointermove',function(e){
  var s=e.target.closest&&e.target.closest('svg.ix');
  if(e.pointerType==='touch'){if(down&&s)show(s,nearest(s,e.clientX),true);return}
  if(s){if(!pinned)show(s,nearest(s,e.clientX),false)}else if(!pinned&&!(e.target.closest&&e.target.closest('#gtip')))hide()
},{passive:true});
D.addEventListener('pointerdown',function(e){
  var s=e.target.closest&&e.target.closest('svg.ix');
  if(!s){if(!(e.target.closest&&e.target.closest('#gtip')))hide(true);return}
  if(e.pointerType==='touch'){down=s;show(s,nearest(s,e.clientX),true)}
},{passive:true});
D.addEventListener('pointerup',function(){down=null});D.addEventListener('pointercancel',function(){down=null});
D.addEventListener('click',function(e){
  var g=e.target.closest&&e.target.closest('.gx');
  if(g){var s0=g.closest('.lcard').querySelector('svg.ix');if(s0)openBig(s0);return}
  var s=e.target.closest&&e.target.closest('svg.ix');
  if(s&&(e.pointerType||'mouse')!=='touch'&&!s.closest('#gz')&&s.getAttribute('data-name'))openBig(s)
});
D.addEventListener('keydown',function(e){
  var s=e.target.closest&&e.target.closest('svg.ix');
  if(e.key==='Escape'){if(gz){closeBig();e.stopPropagation()}else if(!tip.hidden){hide(true);e.stopPropagation()}return}   // closes the graph only: it must not also trigger the page's 'Esc = back to the list'
  if(!s)return;
  if(e.key==='Enter'&&s.getAttribute('data-name')&&!s.closest('#gz')){e.preventDefault();openBig(s);return}
  if(['ArrowLeft','ArrowRight','Home','End'].indexOf(e.key)<0)return;
  e.preventDefault();var p=pts(s),i=p.indexOf(s._c);if(!p.length)return;
  i=e.key==='Home'?0:e.key==='End'?p.length-1:Math.max(0,Math.min(p.length-1,(i<0?p.length-1:i)+(e.key==='ArrowRight'?1:-1)));
  show(s,p[i],true)
});
addEventListener('scroll',function(){if(!tip.hidden)hide(true)},{passive:true});
})();""" + "</script>"


def page(title, body, dual=True):
    return (f"<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1,viewport-fit=cover'>"
            f"<meta name=color-scheme content='light dark'><title>{E(title)}</title>{THEME_INIT}<style>{CSS}</style></head>"
            f"<body><a id=top></a>{CAL_BAR}{dualize_html(body) if dual else body}{APP_JS}{CAL_JS}{GRAPH_JS}{FIX_JS}{WARDSW_JS}</body></html>")


# ------------------------------------------------------------- finding ----
def pick_ward(api, name):
    locs = api.get("location", operator="ALL", s="byTags", tags="Login Location", v="default")["results"]
    hits = [l for l in locs if name and name.lower() in l["name"].lower()]
    if len(hits) == 1:
        return hits[0]
    pool = hits or locs
    if name and not hits:
        print(f'No ward matches "{name}". All wards:')
    for i, l in enumerate(pool, 1):
        print(f"  {i}. {l['name']}")
    return pool[int(ask("Pick ward number: ")) - 1]


def walk_patients(x):
    if isinstance(x, dict):
        pt = x.get("patient")
        if isinstance(pt, dict) and pt.get("uuid"):
            yield pt["uuid"]
        for pt in x.get("patients") or []:
            if isinstance(pt, dict) and pt.get("uuid"):
                yield pt["uuid"]
        for v in x.values():
            yield from walk_patients(v)
    elif isinstance(x, list):
        for i in x:
            yield from walk_patients(i)


def ids_from_rows(rows):
    ids = [r.get("uuid") or r.get("patientUuid") for r in rows if isinstance(r, dict)]
    return list(dict.fromkeys(i for i in ids if i))


def shape(x, depth=0):
    """Structure only (keys and types, never values) for debugging."""
    if isinstance(x, dict):
        return {k: (shape(v, depth + 1) if depth < 2 else type(v).__name__) for k, v in list(x.items())[:15]}
    if isinstance(x, list):
        return [shape(x[0], depth + 1)] if x else []
    return type(x).__name__


def admission_wards(api):
    return api.get_all("location", operator="ALL", s="byTags", tags="Admission Location", v="default")


def choose_wards(api, hint, admission, ward_uuid, take_all, auto=False):
    """Pick one OR MORE wards: male and female sides are often separate admission wards."""
    if ward_uuid:
        return [{"uuid": ward_uuid, "name": admission or hint or "Ward"}]
    print("Looking up wards ...", flush=True)
    adm = admission_wards(api)
    if not adm:
        print("No 'Admission Location' wards found; listing login locations instead.")
        adm = api.get_all("location", operator="ALL", s="byTags", tags="Login Location", v="default")
    if not adm:
        sys.exit("No wards found on this server. Use --patients patients.txt instead.")
    if take_all:
        return adm
    names = [x.strip().lower() for x in (admission or hint or "").split(",") if x.strip()]
    matched = [i for i, l in enumerate(adm) if any(n in l["name"].lower() or l["name"].lower() in n for n in names)]
    print("Admission wards on this server:")
    for i, l in enumerate(adm, 1):
        print(f"  {i}. {l['name']}{'   <- matched' if i - 1 in matched else ''}")
    ans = "" if auto else ask("Wards to include - numbers like 1,3 | all | Enter = matched: ").strip().lower()
    if ans == "all":
        idx = list(range(len(adm)))
    elif ans:
        idx = [int(x) - 1 for x in re.split(r"[,\s]+", ans) if x.isdigit() and 0 < int(x) <= len(adm)]
    else:
        idx = matched
    if not idx:
        sys.exit("No ward selected.")
    return [adm[i] for i in idx]


def walk_beds(resp):
    """(patient uuid, bed number) from the bedLayouts of one admissionLocation response."""
    for bl in (resp.get("bedLayouts") or []) if isinstance(resp, dict) else []:
        for pu in dict.fromkeys(walk_patients(bl)):
            yield pu, str(bl.get("bedNumber") or "?")


def ward_tree(api, loc_uuid, name, debug=False, depth=0, out=None, ancestors=(), initial=None):
    """A ward's beds are often in CHILD locations (e.g. Ward -> Female Ward -> Room 1): walk the tree.
    out[patient_uuid] = (room name, bed number, section); deeper locations override their parent.
    'section' is the level between the ward and the room (e.g. 'Female Ward')."""
    out = {} if out is None else out
    trail = tuple(ancestors) + (name,)
    try:
        resp = initial if initial is not None else get_retry(lambda: api.get(f"admissionLocation/{loc_uuid}", v="full"))
    except Exception as e:
        print(f"  {name}: failed ({str(e)[:70]})")
        return out
    if debug and depth <= 1 and resp.get("bedLayouts"):
        print(f"  [{name}] bedLayouts[0] structure: {json.dumps(shape(resp['bedLayouts'][0]))[:500]}")
    section = " / ".join(trail[1:-1])
    here = list(walk_beds(resp))
    for pu, bed in here:
        out[pu] = (name, bed, section)
    if not here:  # older layouts: patients elsewhere in the response
        for pu in walk_patients({k: v for k, v in resp.items() if k != "ward"}):
            out.setdefault(pu, (name, "?", section))
    if depth < 4:
        for ch in (resp.get("ward") or {}).get("childLocations") or []:
            ward_tree(api, ch["uuid"], ch.get("display") or ch.get("name") or name, debug, depth + 1, out, trail)
    return out


def find_ward_patients(api, ward, list_query=None, debug=False, place=None):
    """Patients in ONE admission ward. Never falls back to the hospital-wide list."""
    ward_uuid = ward["uuid"]
    if list_query:
        try:
            ids = ids_from_rows(api.get("bahmnicore/sql", **dict(parse_qsl(list_query))))
            print(f"{len(ids)} patients via your --list-query")
            return ids
        except Exception as e:
            print(f"--list-query failed ({str(e)[:80]})")
    try:
        top = get_retry(lambda: api.get(f"admissionLocation/{ward_uuid}", v="full"))      # one hiccup must not look like an empty ward
        found = ward_tree(api, ward_uuid, ward["name"], debug, initial=top)
        print(f"  {ward['name']}: ward reports {top.get('occupiedBeds','?')} of {top.get('totalBeds','?')} beds "
              f"occupied; found {len(found)} patients in its rooms")
        if found:
            if place is not None:
                place.update(found)
            return list(found)
    except Exception as e:
        print(f"  admissionLocation: failed ({str(e)[:70]})")
    try:
        resp = api.get("beds", locationUuid=ward_uuid, v="full")
        ids = list(dict.fromkeys(walk_patients(resp)))
        if ids:
            return ids
    except Exception:
        pass
    try:
        return ids_from_rows(api.get("bahmnicore/sql", q="emrapi.sqlSearch.activePatientsByLocation",
                                     location_uuid=ward_uuid, loginLocationUuid=ward_uuid, v="full"))
    except Exception:
        if debug:
            print("  (activePatientsByLocation is not available on this server)")
    return []


def find_patients_in_wards(api, wards, list_query=None, debug=False, place_of=None):
    ward_of = {}
    for w in wards:
        ids = find_ward_patients(api, w, list_query if len(wards) == 1 else None, debug, place_of)
        print(f"  {w['name']}: {len(ids)} patients")
        for u in ids:
            ward_of.setdefault(u, w["name"])
    return ward_of


def load_map(path):
    m = {}
    if path.exists():
        with open(path, newline="") as f:
            for row in csv.reader(f):
                if len(row) == 2:
                    m[row[1]] = row[0]
    return m


# ---------------------------------------------------------------- main ----
def set_rel(hdir, metas):
    for m in metas:
        m["rel"] = os.path.relpath(patient_folder(hdir, m) / (html_stem(m) + ".html"), hdir).replace(os.sep, "/")


def build_pages(out, metas, bodies, base, uuid_of, wdata=None):
    """Combined pages: everyone / male only / female only, plus a PRIVATE link page."""
    note = "<p class=warn>De-identified round sheet. Keep this folder on an encrypted disk and do not share it.</p>"
    for fname, sex in (("ALL_PATIENTS.html", None), ("MALE_PATIENTS.html", "M"), ("FEMALE_PATIENTS.html", "F")):
        ms = [m for m in metas if sex is None or m["sex"] == sex]
        if not ms:
            continue
        if PHONE_MODE:          # old links keep working: they land on the phone list
            frag = "#M" if sex == "M" else "#F" if sex == "F" else ""
            save_file(out / fname, "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
                      f"<meta http-equiv=refresh content='0;url=PHONE.html{frag}'>"
                      "<p><a href='PHONE.html'>Open the patient list</a></p>")
            continue
        ordered = sorted(ms, key=lambda m: (natkey(m["ward"]), natkey(m["section"]), natkey(m["room"]), natkey(m["bed"])))
        set_rel(out, ordered)
        body = dualize_html(DAYBAR_MARK + "<div id=listview>" + render_index(ordered, wdata, day=Path(out).name) + note + "</div>") + "\n".join(
            f"<section class=pt-sec data-code='{m['label']}' {attrs(m)}>{bodies[m['label']]}</section>" for m in ordered) + "<script>window.WARDS=" + _WARDS_JSON + "</script>"
        save_file(out / fname, page("Round sheet", body, dual=False))      # bodies were already date-switched when they were made
    rows = "".join(
        f"<tr><td>{m['label']}</td><td>{E(m['ward'])} / {E((m['section'] + ' / ') if m['section'] else '')}{E(m['room'])} / Bed {E(m['bed'])}</td><td>{m['sex']} {m['age']}y</td>"
        f"<td><a href='{E(base)}/bahmni/clinical/index.html#/default/patient/{uuid_of[m['label']]}/dashboard'>open in Bahmni</a></td></tr>"
        for m in sorted(metas, key=lambda m: (natkey(m["ward"]), natkey(m["section"]), natkey(m["room"]), natkey(m["bed"]))))
    save_file(out / "PT_LINKS_PRIVATE.html", page("Private links", (
        "<p class=warn><b>PRIVATE.</b> These links re-identify the patients (you must be logged in to Bahmni to open "
        "them). Keep this file local and never share or upload it.</p>"
        f"<table><tr><th>Code</th><th>Ward / room / bed</th><th>Sex/Age</th><th>Real chart</th></tr>{rows}</table>")))



PHONE_CSS = ("*{box-sizing:border-box}body{margin:0;font:16px/1.4 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#f1f4f9;color:#18202b}"
             "header{position:sticky;top:0;z-index:3;background:#f1f4f9;padding:10px 12px 8px;border-bottom:1px solid #d8dfea}"
             "h1{font-size:1.15rem;margin:0 0 8px}h1 small{font-weight:400;color:#6a7686;font-size:.8em}h1 button{float:right;border:1px solid #c6cfdd;background:#fff;color:inherit;border-radius:14px;padding:3px 11px;font-size:.8rem}"
             "#q{width:100%;height:42px;border:1px solid #c6cfdd;border-radius:21px;padding:0 16px;font-size:1rem;background:#fff;color:inherit}"
             "#chips{display:flex;gap:6px;overflow-x:auto;padding:8px 0 0;scrollbar-width:none}#chips::-webkit-scrollbar{display:none}"
             "#chips button{flex:none;border:1px solid #c6cfdd;background:#fff;color:inherit;border-radius:16px;padding:6px 12px;font-size:.88rem}"
             "#chips button.on{background:#17375e;color:#fff;border-color:#17375e}"
             "main{padding:6px 12px 40px}h2{font-size:.78rem;letter-spacing:.06em;text-transform:uppercase;color:#6a7686;margin:16px 2px 6px}"
             "a.card{display:flex;align-items:center;gap:10px;background:#fff;border:1px solid #d8dfea;border-left:5px solid #2e9d5b;border-radius:12px;padding:11px 12px;margin:0 0 8px;color:inherit;text-decoration:none}"
             "a.card.F{border-left-color:#c9569b}a.card.M{border-left-color:#2f6fd6}a.card:active{background:#e8eef8}"
             "a.card b{display:block;overflow-wrap:anywhere}a.card span{display:block;color:#6a7686;font-size:.88rem}"
             "a.card em{margin-left:auto;font-style:normal;color:#6a7686;font-size:.85rem;white-space:nowrap;text-align:right}"
             "a.card .dx{margin-top:3px;color:inherit}a.card .ch{display:flex;flex-wrap:wrap;gap:5px;margin-top:6px}"
             "a.card .ch i{font-style:normal;font-size:.8rem;border:1px solid #c6cfdd;border-radius:10px;padding:1px 8px;color:#4a5767}a.card .ch i.ab{color:#c0262d;border-color:#c0262d}"
             "#none{display:none;padding:24px;text-align:center;color:#6a7686}footer{padding:0 14px 30px;color:#6a7686;font-size:.88rem}footer a{color:#2f6fd6}"
             "@media(prefers-color-scheme:dark){body{background:#10151c;color:#e6ebf2}header{background:#10151c;border-color:#2a3442}"
             "#q,#chips button,a.card{background:#18202b;border-color:#2a3442}#chips button.on{background:#3b6fb5;border-color:#3b6fb5}a.card:active{background:#223044}"
             "h1 small,h2,a.card span,a.card em,#none,footer{color:#93a1b3}}")
PHONE_JS = ("(function(){var q=document.getElementById('q'),cards=[].slice.call(document.querySelectorAll('a.card')),heads=[].slice.call(document.querySelectorAll('h2')),"
            "chips=[].slice.call(document.querySelectorAll('#chips button')),f='all';"
            "function go(){var w=q.value.toLowerCase().split(/\\s+/).filter(Boolean),n=0;"
            "cards.forEach(function(c){var ok=(f=='all'||c.dataset.sex==f||c.dataset.ward==f)&&w.every(function(x){return c.dataset.s.indexOf(x)>-1});c.hidden=!ok;if(ok)n++});"
            "heads.forEach(function(h){var e=h.nextElementSibling,any=false;while(e&&e.tagName=='A'){if(!e.hidden)any=true;e=e.nextElementSibling}h.hidden=!any});"
            "document.getElementById('none').style.display=n?'none':'block'}"
            "chips.forEach(function(b){b.onclick=function(){f=b.dataset.f;chips.forEach(function(x){x.classList.toggle('on',x===b)});go();try{history.replaceState(null,'','#'+(f=='all'?'':f))}catch(e){}}});"
            "q.oninput=go;var h=decodeURIComponent(location.hash.slice(1));"
            "if(h){var b=chips.filter(function(x){return x.dataset.f==h})[0];if(b)b.click()}go()})();")


PHONE_CAL_JS = ("var CAL=(function(){try{return localStorage.getItem('cal2')||'E'}catch(e){return 'E'}})();var CALHOOKS=[];"
                "function paintCal(r){r=(r&&r.querySelectorAll)?r:document;r.querySelectorAll('.dt').forEach(function(e){e.textContent=(CAL=='E'?e.dataset.e:e.dataset.g)});"
                "var b=document.getElementById('calbtn');if(b)b.textContent=CAL=='E'?'EC':'GC'}"
                "function togCal(){CAL=CAL=='E'?'G':'E';try{localStorage.setItem('cal2',CAL)}catch(e){};paintCal()}paintCal();")


def write_phone_index(hdir, metas, stamp="", days_link=""):
    """PHONE.html: the same list as ALL_PATIENTS.html (same filters, search, diseases, day bar), but every card opens that patient's own page."""
    ordered = sorted(metas, key=lambda m: (natkey(m["ward"]), natkey(m["section"]), natkey(m["room"]), natkey(m["bed"])))
    set_rel(hdir, ordered)
    foot = f"<p class=k><a href='{E(days_link)}'>All days overview</a></p>" if days_link else ""
    body = dualize_html(DAYBAR_MARK + "<div id=listview>" + render_index(ordered, None, files=True, day=hdir.name) + foot + "</div>")
    return save_file(hdir / "PHONE.html", page("Round list", body))


def write_ward_lists(hdir, metas):
    """One list page per ward (WARD_<ward>.html) plus FILES_LIST.html: every patient file, named Name_Room_Number_ID."""
    by_ward = {}
    for m in metas:
        by_ward.setdefault(m["ward"], []).append(m)
    made = []

    def row(m):
        href = quote(os.path.relpath(patient_folder(hdir, m) / (html_stem(m) + ".html"), hdir).replace(os.sep, "/"))
        return (f"<tr><td><a href='{href}'>{E(html_stem(m))}</a></td><td>{E(m['name'])}</td>"
                f"<td>{E((m['section'] + ' / ') if m['section'] else '')}{E(m['room'])}</td><td>{E(m['bed'])}</td>"
                f"<td>{E(str(m.get('patient_id') or ''))}</td><td>{E(m.get('uid') or '')}</td><td>{m['sex']} {m['age']}y</td></tr>")

    head = "<tr><th>File</th><th>Name</th><th>Room</th><th>Bed</th><th>Patient no.</th><th>ID</th><th>Sex/Age</th></tr>"
    for ward, ms in by_ward.items():
        ms = sorted(ms, key=lambda m: (natkey(m["section"]), natkey(m["room"]), natkey(m["bed"])))
        slug = re.sub(r"\s+", "_", safe(ward))
        name = "WARD_" + slug + ".html"
        save_file(hdir / name, page(ward, DAYBAR_MARK + f"<h2>{E(ward)} — {len(ms)} patients</h2><p><a href='ALL_PATIENTS.html'>All patients</a> · "
                                         f"<a href='FILES_LIST.html'>All files</a></p><table>{head}{''.join(row(m) for m in ms)}</table>"))
        made.append(name)
    allrows = "".join(row(m) for m in sorted(metas, key=lambda m: (natkey(m["ward"]), natkey(m["section"]), natkey(m["room"]), natkey(m["bed"]))))
    links = " · ".join(f"<a href='{quote(n)}'>{E(n[5:-5].replace('_', ' '))}</a>" for n in made)
    save_file(hdir / "FILES_LIST.html", page("Files", DAYBAR_MARK + f"<h2>Patient files</h2><p>{links}</p><table>{head}{allrows}</table>"))
    return made


# ------------------------------------------------- drugs and administration ----
# ====================================================================================
#  DRUGS: orders, doses, who did what and when  (v3b)
# ====================================================================================
ADMIN_RX = re.compile(r"administ|\bmar\b", re.I)
# Your hospital charts drugs on the nurses' "Drug Chart" form (no Bahmni drug orders exist). That form IS the drug view.
# The separate "Medication Administration" form is NOT used unless you set this to True.
USE_ADMIN_FORM = False

CHART_RX = re.compile(r"^\s*drug chart\s*$", re.I)

ORDERSHEET_RX = re.compile(r"order\s*sheet", re.I)

DRUG_FIELD_RX = re.compile(r"^(drug|medicine|medication)( name)?$", re.I)

# --- how the tool reads the fields of YOUR "Medication Administration" form (matched on each field's own name).
#     Run  python bahmni_round_tool_v3j.py drugs-fields  to see what your form really contains, then edit these.
F_TIME = re.compile(r"\btime\b|\bwhen\b|date ?time", re.I)

F_BY = re.compile(r"\bby\b|nurse|staff|signed|initial|performed|witness|checked|verified", re.I)

F_ROUTE = re.compile(r"\broute\b", re.I)

F_NOTE = re.compile(r"reason|comment|note|remark", re.I)

F_DOSE = re.compile(r"\b(dose|dosage|amount|quantity)\b", re.I)

F_STATUS = re.compile(r"status|outcome|\bgiven\b|administered|\btaken\b|response|\baction\b", re.I)

V_HELD = re.compile(r"\b(held|withheld|on hold|hold)\b", re.I)

V_NOT = re.compile(r"\b(not given|not administered|refus\w*|missed|omitted|vomit\w*|unavailable|not available|declined|not done)\b|^\s*(no|false|nil)\s*$", re.I)
# Bahmni has no real "hold" on an order. The tool calls an order ON HOLD when its own text says so (HOLD_TEXT)
# or when its newest recorded dose was marked held. Edit HOLD_TEXT to match the words your doctors use.
HOLD_TEXT = re.compile(r"\b(on hold|put on hold|held|withheld|suspended|hold (the )?(drug|medication|order))\b", re.I)

STATE_ORDER = ["ON HOLD", "ACTIVE", "SCHEDULED", "OFF CHART", "STOPPED", "COMPLETED"]

STATE_LABEL = {"ON HOLD": "On hold", "ACTIVE": "Active (taking now)", "SCHEDULED": "Not started yet",
               "STOPPED": "Stopped / disconnected", "COMPLETED": "Course finished",
               "OFF CHART": "Not current (no stop recorded)"}


def _past(x):
    if x in (None, ""):
        return False
    try:
        if isinstance(x, (int, float)) and not isinstance(x, bool) and x <= 1e10:
            x = x * 1000
        t = ts(x)
        fmt = "%Y-%m-%d %H:%M" if len(t) >= 16 else "%Y-%m-%d"
        return datetime.strptime(t[:16] if len(t) >= 16 else t[:10], fmt) < now_local()
    except Exception:
        return False


def _instr(o):
    """Bahmni stores administration instructions as JSON text: {instructions, additionalInstructions}."""
    x = (o.get("dosingInstructions") or {}).get("administrationInstructions") or ""
    if isinstance(x, str) and x.strip().startswith("{"):
        try:
            j = json.loads(x)
            return str(j.get("instructions") or ""), str(j.get("additionalInstructions") or "")
        except Exception:
            pass
    return str(x), ""


def _people(x):
    """Names of the staff attached to any Bahmni object (providers list, provider, creator ...)."""
    names = []
    if isinstance(x, dict):
        for p in x.get("providers") or []:
            n = p.get("name") or p.get("display") if isinstance(p, dict) else p
            if n:
                names.append(str(n))
        p = x.get("provider")
        n = (p.get("name") or p.get("display")) if isinstance(p, dict) else p
        if n:
            names.append(str(n))
        for k in ("creatorName", "providerName", "creator"):
            v = x.get(k)
            v = (v.get("display") or v.get("name")) if isinstance(v, dict) else v
            if v:
                names.append(str(v))
    return list(dict.fromkeys(n.strip() for n in names if n and n.strip()))


def _obs_people(o, depth=0):
    p = _people(o)
    if p or depth > 3:
        return p
    for m in o.get("groupMembers") or []:
        p = _obs_people(m, depth + 1)
        if p:
            return p
    return []


@_safe_cache(200000)
def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


@_safe_cache(400000)
def _name_match(a, b):
    a, b = _norm(a), _norm(b)
    return bool(a and b and (a == b or a in b or b in a))


def _orders_raw(d):
    """Every drug order the system has, with ALL fields, ordering doctor, and who stopped it."""
    items = []
    dr = d.get("drugs") if isinstance(d.get("drugs"), dict) else {}
    for v in dr.values():
        if isinstance(v, list):
            items += v
    for e in encounters_of(d):
        items += e.get("drugOrders") or []
    rows, seen = [], set()
    for it in items:
        if not isinstance(it, dict):
            continue
        o = it.get("drugOrder", it)
        di = o.get("dosingInstructions") or {}
        drug = o.get("drug") or {}
        name = drug.get("name") or o.get("drugNonCoded") or (o.get("concept") or {}).get("name") or "?"
        start = ts(o.get("effectiveStartDate") or o.get("scheduledDate") or o.get("dateActivated"))
        uuid = str(o.get("uuid") or "")
        key = uuid or o.get("orderNumber") or (name, start, str(di.get("dose")), str(di.get("route")), str(di.get("frequency")))   # FIX: name+start alone merged two different orders
        if key in seen:
            continue
        seen.add(key)
        stopped_at = o.get("dateStopped")
        action = str(o.get("action") or "").upper()
        discontinued = bool(stopped_at) or action == "DISCONTINUE"
        end_raw = o.get("effectiveStopDate") or o.get("autoExpireDate")
        expired = (not discontinued) and _past(end_raw)
        ins, extra = _instr(o)
        reason = o.get("orderReasonText") or val(o.get("orderReasonConcept")) or ""
        po = o.get("previousOrder")
        prev = o.get("previousOrderUuid") or (po.get("uuid") if isinstance(po, dict) else po) or ""
        who = _people(it) or _people(o)
        rows.append({
            "name": name, "form": drug.get("form") or "", "strength": drug.get("strength") or "",
            "dose": di.get("dose") if di.get("dose") is not None else "", "dose_units": di.get("doseUnits") or "",
            "route": di.get("route") or "", "frequency": di.get("frequency") or "",
            "as_needed": bool(di.get("asNeeded")),
            "duration": o.get("duration") if o.get("duration") is not None else "",
            "duration_units": o.get("durationUnits") or "",
            "quantity": di.get("quantity") if di.get("quantity") is not None else "",
            "quantity_units": di.get("quantityUnits") or "",
            "start": start, "stop": ts(stopped_at or end_raw if (discontinued or expired) else stopped_at),
            "planned_end": ts(o.get("autoExpireDate")), "ordered": ts(o.get("dateActivated")),
            "action": action, "instructions": ins or str(o.get("instructions") or ""), "additional_instructions": extra,
            "reason": str(reason), "comment": str(o.get("commentToFulfiller") or ""),
            "prescriber": who[0] if who else "", "order_number": str(o.get("orderNumber") or ""),
            "uuid": uuid, "previous_uuid": str(prev or ""), "discontinued": discontinued, "expired": expired,
            "stopped_by": "", "stop_note": "", "extra_hist": []})
    # a DISCONTINUE order is the act of stopping: fold it into the order it stops (who stopped it, when, why)
    by_uuid = {r["uuid"]: r for r in rows if r["uuid"]}
    keep = []
    for r in rows:
        p = by_uuid.get(r["previous_uuid"])
        if r["action"] == "DISCONTINUE" and p is not None and p is not r:
            p.update(discontinued=True, expired=False, stopped_by=r["prescriber"],
                     stop=r["ordered"] or r["start"] or p["stop"],
                     stop_note=" · ".join(x for x in (r["reason"], r["comment"], r["instructions"]) if x))
            continue
        if r["action"] == "REVISE" and p is not None and p is not r:       # new version replaces the old one
            p["extra_hist"].append((r["ordered"] or r["start"], "Replaced by a revised order", r["prescriber"], _dose_line(r)))
            if not p["stopped_by"]:
                p["stopped_by"] = r["prescriber"]
                p["stop_note"] = p["stop_note"] or "revised (new order made)"
            r["extra_hist"].append((r["ordered"] or r["start"], "Revised from an earlier order", r["prescriber"], _dose_line(p)))
        keep.append(r)
    return keep


def _admin_events_raw(d):
    """Every recorded administration: one event per 'Medication Administration' form, split into drug / time / dose /
    route / outcome (given, held, not given) / who gave it / notes."""
    events = []
    for e in sorted(encounters_of(d), key=lambda e: str(e.get("encounterDateTime") or "")):
        e_people = _people(e)
        for o in e.get("observations") or []:
            rows = [r for r in flat_obs(o) if ADMIN_RX.search(r[1][0])]
            if not rows:
                continue
            fields = {}
            for dt, path, v, cls, ab in rows:
                k = " › ".join(path[1:]) or path[0]
                fields[k] = f"{fields[k]}; {v}" if k in fields else str(v)
            when = rows[0][0] or ts(e.get("encounterDateTime"))
            tkey = next((k for k in fields if re.search(r"\btime\b", k, re.I)), None)
            drug = next((fields[k] for k in fields if DRUG_FIELD_RX.search(k.split(" › ")[-1].strip())), "")
            dose, route, by, status, note = [], "", [], [], []
            for k, v in fields.items():
                leaf = k.split(" › ")[-1].strip()
                if k == tkey or DRUG_FIELD_RX.search(leaf):
                    continue
                if F_TIME.search(leaf):
                    continue
                if F_BY.search(leaf):
                    by.append(v)
                elif F_ROUTE.search(leaf):
                    route = v
                elif F_NOTE.search(leaf):
                    note.append(v if len(fields) < 3 else f"{leaf}: {v}")
                elif F_DOSE.search(leaf) and re.search(r"\d", v):
                    dose.append(v)
                elif F_STATUS.search(leaf):
                    status.append(v)
                elif F_DOSE.search(leaf):
                    dose.append(v)
                else:
                    note.append(f"{leaf}: {v}")
            if any(V_HELD.search(v) for v in status):
                outcome = "HELD"
            elif any(V_NOT.search(v) for v in status):
                outcome = "NOT GIVEN"
            elif status:
                outcome = "GIVEN"
            else:
                allv = " ; ".join(fields.values())
                outcome = ("HELD" if re.search(r"\b(held|withheld|on hold)\b", allv, re.I) else
                           "NOT GIVEN" if re.search(r"\b(not given|refused|missed|omitted)\b", allv, re.I) else "GIVEN")
            if by:
                giver, src = "; ".join(dict.fromkeys(by)), "form"
            else:
                p = _obs_people(o)
                giver, src = ("; ".join(p), "recorded by") if p else ("; ".join(e_people), "recorded by") if e_people else ("", "")
            events.append({"date": when[:10], "time": fields[tkey] if tkey else when[11:16], "drug": drug,
                           "fields": fields, "recorded": ts(e.get("encounterDateTime")),
                           "dose": " ".join(dose), "route": route, "outcome": outcome, "by": giver, "by_src": src,
                           "note": "; ".join(note), "enc_type": str(e.get("encounterType") or ""),
                           "location": str(e.get("locationName") or ""), "order_key": ""})
    return sorted(events, key=lambda x: (x["date"], x["time"]), reverse=True)



# ---------------------------------------------------------- the Drug Chart form ----
ROUTES = {"po": "PO", "p.o": "PO", "oral": "PO", "iv": "IV", "i.v": "IV", "im": "IM", "i.m": "IM", "sc": "SC", "s/c": "SC",
          "s.c": "SC", "subcut": "SC", "sl": "SL", "ng": "NG", "ngt": "NG", "pr": "PR", "pv": "PV", "inh": "INH", "top": "TOP"}

UNITS = {"mg": "mg", "g": "g", "mcg": "mcg", "ug": "mcg", "ml": "ml", "iu": "IU", "units": "units", "unit": "units", "u": "units"}

STATUS_LABEL = {"hold": "Put on hold", "unhold": "Hold lifted", "con": "Continued", "continue": "Continued",
                "discontinue": "Stopped (discontinued)", "escalate": "Escalated", "de-escalate": "De-escalated"}


@_safe_cache(50000)
def _hhmm(x):
    """'6:00:00 PM' -> '18:00'"""
    m = re.match(r"^\s*(\d{1,2}):(\d{2})(?::\d{2})?\s*([AaPp][Mm])?", str(x or ""))
    if not m:
        return str(x or "").strip()
    h, ap = int(m[1]), (m[3] or "").lower()
    h = h + 12 if ap == "pm" and h < 12 else 0 if ap == "am" and h == 12 else h
    return f"{h:02d}:{m[2]}"


def _chart_line(med):
    return dict(_chart_line_parsed(str(med or "")))


@functools.lru_cache(maxsize=100000)
def _chart_line_parsed(med):
    """'*Lasix, 100mg, iv, tid' -> name / dose / units / route / frequency (+ a key that is the same for the same line)."""
    parts = [x.strip() for x in str(med or "").split(",")]
    name = re.sub(r"^[*\s]+", "", parts[0]).strip() or "?"
    if (name.isupper() and len(name) > 4) or name.islower():
        name = name.capitalize()
    dose_raw = parts[1] if len(parts) > 1 else ""
    route_raw = parts[2] if len(parts) > 2 else ""
    freq = ", ".join(parts[3:]).upper() if len(parts) > 3 else ""
    route = ROUTES.get(route_raw.lower().replace(" ", ""), route_raw.upper())
    m = re.match(r"^([\d.,/\- ]*\d)\s*([A-Za-zµ%][A-Za-z%/µ. ]*)?$", dose_raw)
    dose, units = (m[1].strip(), (m[2] or "").strip()) if m else (dose_raw, "")
    units = UNITS.get(units.lower(), units)
    warns = []
    if not freq or freq.lower() in ROUTES or freq in ROUTES.values():
        warns.append("frequency is missing or looks wrong in this Drug Chart line: " + str(med))
    if dose and not units and not re.search(r"\b(prn|sos)\b", str(med), re.I):
        warns.append("no dose unit written (mg / ml / units ...) in: " + str(med))
    warn = " · ".join(warns)
    return {"name": name, "dose": dose, "units": units, "route": route, "freq": freq,
            "prn": bool(re.search(r"\b(prn|sos|as needed)\b", str(med), re.I)), "raw": str(med), "warn": warn,
            "key": "|".join(_norm(x) for x in (name, dose + units, route, freq))}


@memo_d
def chart_saves(d):
    """Every saved 'Drug Chart' entry (one per nursing save), oldest first."""
    saves, seen, bad = [], set(), []

    def take(o, e):
        c = o.get("concept") or {}
        nm = c.get("shortName") or c.get("name") or o.get("conceptNameToDisplay") or ""
        nm = nm.get("display") if isinstance(nm, dict) else nm
        if CHART_RX.match(str(nm)) and not o.get("voided"):
            v = o.get("value")
            key = o.get("uuid") or (o.get("observationDateTime"), str(v))       # FIX: was the first 60 characters, which two different saves share
            if key in seen:
                return
            seen.add(key)
            try:
                meds = json.loads(v) if isinstance(v, str) else v
                assert isinstance(meds, list)
            except Exception:
                bad.append(str(v)[:60])
                return
            people = _obs_people(o) or (_people(e) if e else [])
            saves.append({"when": ts(o.get("observationDateTime") or (e or {}).get("encounterDateTime")),
                          "by": "; ".join(people), "loc": str((e or {}).get("locationName") or ""), "meds": meds})
        for m in o.get("groupMembers") or []:
            take(m, e)

    for e in encounters_of(d):
        for o in e.get("observations") or []:
            take(o, e)
    if not saves and isinstance(d.get("observations"), list):
        for o in d["observations"]:
            if isinstance(o, dict):
                take(o, None)
    return sorted(saves, key=lambda x: x["when"])


def chart_info(d):
    sv = chart_saves(d)
    return {"saves": len(sv), "first": sv[0]["when"], "last": sv[-1]["when"], "by": sv[-1]["by"]} if sv else None


EARLY_GRACE_MIN = 60          # a dose ticked up to this many minutes before its due time is normal practice, not a flag


def _early_minutes(day, slot, when):
    """How many minutes before its due time the chart's saved time is (0 when not early or when it cannot be told)."""
    try:
        due = datetime.strptime(f"{day} {slot}", "%Y-%m-%d %H:%M")
        saved = datetime.strptime(str(when)[:16].replace("T", " "), "%Y-%m-%d %H:%M")
    except ValueError:
        return 0
    if saved.hour < 4 and due.hour >= 18:        # saved just after midnight for last evening's dose: the date is not reliable
        return 0
    return max(0, round((due - saved).total_seconds() / 60))


def chart_model(d):
    """(lines, dose events, status changes, newest chart date). A line is one 'drug, dose, route, frequency' text."""
    saves = chart_saves(d)
    lines, doses, status = {}, {}, []
    for i, sv in enumerate(saves):
        for m in sv["meds"]:
            if not isinstance(m, dict) or not m.get("medication"):
                continue
            L = _chart_line(m["medication"])
            cur = lines.setdefault(L["key"], L)
            cur.setdefault("first_when", sv["when"])
            cur.setdefault("first_by", sv["by"])
            cur["last_when"], cur["last_by"], cur["last_idx"] = sv["when"], sv["by"], i
            for t in m.get("time") or []:
                given = str(t.get("given") or "").strip().upper()
                if given not in ("YES", "NO"):
                    continue                                   # nothing marked yet
                slot, note = _hhmm(t.get("toBeGiven")), str(t.get("reason") or "").strip()
                day = sv["when"][:10]
                dose = f"{L['dose']} {L['units']}".strip()
                early_min = (_early_minutes(day, slot, sv["when"])
                             if given == "YES" and re.match(r"^\d\d:\d\d$", slot or "") is not None else 0)
                early = early_min > EARLY_GRACE_MIN
                if early:
                    note = (note + " · " if note else "") + (f"ticked GIVEN {early_min} min before its due time {slot} (chart saved {sv['when'][11:16]}; "
                            f"the form may have been edited later) - confirm")
                doses[(L["key"], day, slot)] = {                # a later save of the same slot replaces the earlier one
                    "date": day, "time": slot, "drug": L["name"], "line": L["key"],
                    "fields": {"Medication": L["raw"], "Time": str(t.get("toBeGiven") or ""), "Given": given,
                               **({"Reason": note} if note else {})},
                    "recorded": sv["when"], "dose": dose, "route": L["route"],
                    "outcome": "GIVEN" if given == "YES" else "NOT GIVEN", "by": sv["by"],
                    "by_src": "recorded by" if sv["by"] else "", "note": note, "enc_type": "Drug Chart",
                    "location": sv["loc"], "order_key": "", "early": early}
            st = str(m.get("status") or "").strip().lower()
            if st:
                note = str(m.get("note") or m.get("reason") or "").strip()
                if not (status and status[-1]["key"] == L["key"] and status[-1]["status"] == st):
                    status.append({"key": L["key"], "when": sv["when"], "status": st, "note": note, "by": sv["by"]})
    for L in lines.values():                       # is the drug still on the NEWEST save of the form?
        L["in_latest"] = L["last_idx"] == len(saves) - 1
    events = sorted(doses.values(), key=lambda x: (x["date"], x["time"]), reverse=True)
    return lines, events, status, (saves[-1]["when"][:10] if saves else "")



CHART_WINDOW_H = 30      # a chart line seen within this many hours of the NEWEST Drug Chart save counts as "charted recently"


DRUG_ALIAS = {"lasix": "furosemide", "furesimide": "furosemide", "frusemide": "furosemide", "furosemid": "furosemide",
              "asa": "aspirin", "amilodipin": "amlodipine", "clopidegrol": "clopidogrel"}


_DOSE_IN_TEXT = re.compile(r"\d\s*(mg|mcg|ug|g|ml|iu|units?|u)\b|\d+/\d+", re.I)


_ROUTE_RX = re.compile(r"\b(po|iv|im|sc|s/c|sl|ng|ngt|pr|inh)\b", re.I)


_FREQ_RX = re.compile(r"\b(od|qd|daily|bid|bd|tid|tds|qid|qds|prn|sos|stat|nocte|q\d+h?)\b", re.I)


@_safe_cache(None)
def _drug_word(s):
    m = re.search(r"[a-z][a-z\-]+", str(s or "").lower())
    w = m[0] if m else ""
    return DRUG_ALIAS.get(w, w)


@_safe_cache(400000)
def _same_drug(a, b):
    a, b = _drug_word(a), _drug_word(b)
    return bool(a and b and (a == b or (min(len(a), len(b)) >= 6 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.84)))


def _sheet_actions(d):
    """What the doctors' NEWEST order sheet says about each drug: continue / hold / stop."""
    sheets = order_sheets(d)
    if not sheets:
        return None
    when, who, tags, body = sheets[0]
    items = []
    for frag in re.split(r"[*\n;]+", body):
        frag = frag.strip(" +,.")
        if not frag or not _DOSE_IN_TEXT.search(frag):
            continue
        m = re.match(r"^(hold|withhold|on hold|stop|d/c|dc|discontinued?)\b[\s:\-]*", frag, re.I)
        verb, rest = "continue", frag
        if m:
            verb = "hold" if re.match(r"hold|withhold|on hold", m[1], re.I) else "stop"
            rest = frag[m.end():]
        items.append({"word": _drug_word(rest), "verb": verb, "text": frag, "rest": rest})
    return {"when": when, "who": who, "items": items,
            "full": sum(1 for i in items if i["verb"] == "continue") >= 4}


def _sig_ok(L, frag):
    """Is this chart line the same dose and route as the order-sheet text?"""
    f = re.sub(r"\s+", "", frag.lower())
    dose = re.sub(r"\s+", "", str(L["dose"]).lower())
    d_ok = True
    if dose:
        if re.search(r"(?<![\d.])" + re.escape(dose) + r"(?![\d.])", f):
            d_ok = True
        else:
            m = re.search(r"(\d+(?:\.\d+)?)\s*(?:mg|mcg|ug|g|ml|iu|units?|u)\b", frag, re.I)
            try:
                d_ok = bool(m) and abs(float(m[1]) - float(dose)) < 1e-9
            except ValueError:
                d_ok = False
    rm = _ROUTE_RX.search(frag)
    r_ok = not (rm and L["route"]) or ROUTES.get(rm[1].lower().replace(" ", ""), rm[1].upper()) == L["route"]
    return d_ok and r_ok


def _sheet_line(item):
    """Turn an order-sheet fragment ('Lasix 80mg po TID') into a chart-style line."""
    t = item["text"]
    m = re.match(r"^\s*([A-Za-z][A-Za-z\- ]*?)\s*(\d.*)$", t)
    name, rest = (m[1], m[2]) if m else (t, "")
    dm = re.match(r"[\d./]+\s*(?:mg|mcg|ug|g|ml|iu|units?)?", rest, re.I)
    rm, fm = _ROUTE_RX.search(rest), _FREQ_RX.search(rest)
    return _chart_line(f"{name}, {dm[0].strip() if dm else ''}, {rm[1] if rm else ''}, {fm[1] if fm else ''}")


def _chart_orders(lines, events, status, latest, sheet=None):
    """One card per chart line: its doses, hold / stop marks and a state worked out from the chart AND the order sheet.
    OFF CHART never means 'stopped' or 'held' by itself: it only means the nurses have not charted this exact line
    recently and no stop was written. The reason is stated on the card."""
    lines = dict(lines)
    if sheet:                                          # doctor's order not yet on the nurses' chart -> its own card
        for it in sheet["items"]:
            if it["verb"] != "continue":
                continue
            if not any(_same_drug(L["name"], it["word"]) and _sig_ok(L, it["text"]) for L in lines.values() if not L.get("sheet_only")):
                L = _sheet_line(it)
                if L["key"] not in lines:
                    L.update(first_when=sheet["when"], first_by=sheet["who"], last_when=sheet["when"], last_by=sheet["who"],
                             last_idx=-1, sheet_only=True, sheet_text=it["text"])
                    lines[L["key"]] = L
    by_key = {}
    for ev in events:
        by_key.setdefault(ev["line"], []).append(ev)
    newest = max((L["last_when"] for L in lines.values() if not L.get("sheet_only")), default="")
    cut = (datetime.strptime(newest[:16], "%Y-%m-%d %H:%M") - timedelta(hours=CHART_WINDOW_H)).strftime("%Y-%m-%d %H:%M") if newest else ""
    out = []
    for k in lines:
        L = lines[k]
        evs = sorted(by_key.get(k, []), key=lambda x: (x["date"], x["time"]))
        sts = sorted((x for x in status if x["key"] == k), key=lambda x: x["when"])
        marks = sorted([(e["recorded"], e["by"]) for e in evs] + [(x["when"], x["by"]) for x in sts]
                       + [(L[z + "_when"], L[z + "_by"]) for z in ("first", "last") if L.get(z + "_when")])
        first, first_by = marks[0]
        last, last_by = marks[-1]
        lastst = sts[-1] if sts else None
        later_dose = lambda t: any(e["outcome"] == "GIVEN" and e["recorded"] > t for e in evs)
        stopped = bool(lastst) and lastst["status"] == "discontinue" and not later_dose(lastst["when"])
        held = bool(lastst) and lastst["status"] == "hold" and not later_dose(lastst["when"])
        stop_at, stop_by, stop_note = (lastst["when"], lastst["by"], lastst["note"]) if stopped else ("", "", "")
        hold_at, hold_by, hold_note = (lastst["when"], lastst["by"], lastst["note"]) if held else ("", "", "")
        sheet_hist, reason, warn = [], "", L["warn"]
        act = None
        if sheet and not L.get("sheet_only"):
            act = next((i for i in reversed(sheet["items"]) if _same_drug(i["word"], L["name"])), None)
        elif sheet:
            act = {"verb": "continue", "text": L["sheet_text"]}
        newer_line = next((M for M in lines.values() if M is not L and not M.get("sheet_only") and _same_drug(M["name"], L["name"])
                           and M["key"] != L["key"] and M.get("last_when", "") > L.get("last_when", "")), None)
        recent = bool(L.get("last_when")) and L["last_when"] >= cut and not L.get("sheet_only")
        if not (stopped or held) and act and act["verb"] == "stop" and sheet["when"] >= first:
            stopped, stop_at, stop_by, stop_note = True, sheet["when"], sheet["who"], "ORDER SHEET: " + act["text"]
        elif not (stopped or held) and act and act["verb"] == "hold" and sheet["when"] >= first:
            if later_dose(sheet["when"]):
                warn = (warn + " · " if warn else "") + f"order sheet ({sheet['when']}) says HOLD but a dose was charted as given after that - confirm"
            else:
                held, hold_at, hold_by, hold_note = True, sheet["when"], sheet["who"], "ORDER SHEET: " + act["text"]
        if stopped:
            state = "STOPPED"
        elif held:
            state = "ON HOLD"
        elif L.get("sheet_only"):
            state = "ACTIVE"
        elif act and act["verb"] == "continue" and _sig_ok(L, act["text"]):
            state = "ACTIVE"                                         # the doctors' newest order sheet confirms this exact line
            if not recent:
                warn = (warn + " · " if warn else "") + f"on the order sheet ({sheet['when']}) but not charted by nursing since {last[:16]}"
        elif act and act["verb"] == "continue":
            state = "OFF CHART"
            reason = (f"Order sheet {sheet['when']} ({sheet['who'] or 'doctor'}) now says: {act['text']}. "
                      "This chart line is the older dose / route - no stop was written.")
        elif sheet and sheet["full"] and sheet["when"] > last and not act:
            state = "OFF CHART"
            reason = (f"Not on the newest ORDER SHEET ({sheet['when']}, {sheet['who'] or 'doctor'}) - probably stopped or "
                      "replaced, but no stop was recorded. Confirm.")
        elif recent:
            state = "ACTIVE"
        elif newer_line is not None:
            state = "OFF CHART"
            reason = f"Replaced on the Drug Chart by: {newer_line['raw']} (dose / route / frequency changed). No stop was written."
        else:
            state = "OFF CHART"
            reason = (f"Not charted since {last[:16]}. No stop or hold was recorded"
                      + ("" if sheet else " (no order sheet found to check)") + ".")
        if state in ("ON HOLD", "STOPPED") and newer_line is not None:
            warn = (warn + " · " if warn else "") + (f"same drug charted later as: {newer_line['raw']} - this older line was probably replaced")
        hist = [(first, "First recorded" if not L.get("sheet_only") else "Ordered on the order sheet", first_by, L["raw"])]
        hist += [(x["when"], STATUS_LABEL.get(x["status"], "Marked: " + x["status"]), x["by"], x["note"]) for x in sts]
        if state == "STOPPED" and not stop_at == (lastst or {}).get("when"):
            hist.append((stop_at, "Stopped on the order sheet", stop_by, stop_note))
        if state == "ON HOLD" and hold_note.startswith("ORDER SHEET"):
            hist.append((hold_at, "Put on hold on the order sheet", hold_by, hold_note))
        if state == "OFF CHART":
            hist.append((last, "Last seen on the Drug Chart", last_by, reason))
        o = {"name": L["name"], "form": "", "strength": "", "dose": L["dose"], "dose_units": L["units"], "route": L["route"],
             "frequency": L["freq"], "as_needed": L["prn"], "duration": "", "duration_units": "", "quantity": "",
             "quantity_units": "", "start": first, "stop": stop_at, "planned_end": "",
             "ordered": first, "action": "", "instructions": "", "additional_instructions": "", "reason": "", "comment": "",
             "prescriber": "", "order_number": "", "uuid": "chart|" + k, "previous_uuid": "", "discontinued": stopped,
             "expired": False, "stopped_by": stop_by, "stop_note": stop_note,
             "extra_hist": hist, "chart": True, "chart_state": state, "source": "Order sheet" if L.get("sheet_only") else "Drug Chart",
             "warn": warn, "off_reason": reason, "sheet_only": bool(L.get("sheet_only")),
             "chart_hold": {"hold": held, "hold_at": hold_at, "hold_by": hold_by, "hold_note": hold_note},
             "last_seen": last, "last_seen_by": last_by, "doses": evs}
        for ev in evs:
            ev["order_key"] = o["uuid"]
        out.append(o)
    return out


@memo_d
def order_sheets(d):
    """The doctors' free-text ORDER SHEET entries, newest first: (datetime, who, tags, text)."""
    out = []
    for e in encounters_of(d):
        for o in e.get("observations") or []:
            rows = list(flat_obs(o))
            if not rows or not ORDERSHEET_RX.search(rows[0][1][0]):
                continue
            vals = [str(r[2]).strip() for r in rows if str(r[2]).strip()]
            tags = [v for v in vals if len(v) <= 40 and "\n" not in v]
            body = "\n".join(v for v in vals if v not in tags)
            out.append((rows[0][0] or ts(e.get("encounterDateTime")), "; ".join(_obs_people(o) or _people(e)), tags, body))
    return sorted(out, key=lambda x: x[0], reverse=True)


def _okey(o):
    return o["uuid"] or o["order_number"] or f"{o['name']}|{o['start']}"


def _link_doses(orders, events):
    """Attach every dose to ITS order (same drug name AND given while that order was running)."""
    for o in orders:
        o["doses"] = []
    for ev in sorted(events, key=lambda x: (x["date"], x["time"])):
        c = [o for o in orders if ev["drug"] and _name_match(o["name"], ev["drug"])]
        if not c:
            continue
        inwin = [o for o in c if (o["start"][:10] or "0000-00-00") <= ev["date"]
                 and (not (o["discontinued"] or o["expired"]) or not o["stop"] or ev["date"] <= o["stop"][:10])]
        pick = max(inwin or c, key=lambda o: o["start"] or "")
        pick["doses"].append(ev)
        ev["order_key"] = _okey(pick)


def _finish_orders(orders):
    now = now_local().strftime("%Y-%m-%d %H:%M")
    for o in orders:
        doses = o["doses"]
        last = doses[-1] if doses else None
        txt = " · ".join(x for x in (o["instructions"], o["additional_instructions"], o["comment"], o["reason"]) if x)
        m = HOLD_TEXT.search(txt)
        o.update(hold=False, hold_at="", hold_by="", hold_note="")
        o.setdefault("source", "Bahmni order")
        if o.get("chart"):
            o.update(o["chart_hold"])
        elif not (o["discontinued"] or o["expired"]):
            text_hold = bool(m) and not (last and last["outcome"] == "GIVEN" and f"{last['date']} {last['time']}" > (o["ordered"] or ""))
            if text_hold:
                a, b = max(0, m.start() - 40), min(len(txt), m.end() + 60)
                o.update(hold=True, hold_at=o["ordered"], hold_by=o["prescriber"], hold_note=txt[a:b].strip())
            elif last and last["outcome"] == "HELD":
                o.update(hold=True, hold_at=f"{last['date']} {last['time']}".strip(), hold_by=last["by"],
                         hold_note=last["note"] or "last dose was marked held")
        if o.get("chart"):
            o["state"] = o["chart_state"]
        elif o["discontinued"]:
            o["state"] = "STOPPED"
        elif o["expired"]:
            o["state"] = "COMPLETED"
        elif o["hold"]:
            o["state"] = "ON HOLD"
        elif o["start"] and not _past(o["start"]):
            o["state"] = "SCHEDULED"
        else:
            o["state"] = "ACTIVE"
        o["status"] = "STOPPED" if o["state"] in ("STOPPED", "COMPLETED", "OFF CHART") else "ACTIVE"     # old two-value status
        o["key"] = o["order_key"] = _okey(o)
        given = [x for x in doses if x["outcome"] == "GIVEN"]
        o["n_given"] = len(given)
        lg = given[-1] if given else None
        o["last_given"] = f"{lg['date']} {lg['time']}".strip() if lg else ""
        o["last_given_by"] = lg["by"] if lg else ""
        hist = [(o["ordered"] or o["start"], "Ordered", o["prescriber"], _dose_line(o))] + list(o["extra_hist"])
        if o["start"] and o["start"][:10] != (o["ordered"] or o["start"])[:10]:
            hist.append((o["start"], "Planned start", "", ""))
        if o["hold"]:
            hist.append((o["hold_at"], "Put on hold", o["hold_by"], o["hold_note"]))
        if o["state"] == "STOPPED":
            hist.append((o["stop"], "Stopped", o["stopped_by"], o["stop_note"] or o["reason"]))
        elif o["state"] == "COMPLETED":
            hist.append((o["stop"], "Course finished (end date reached)", "", ""))
        if o.get("chart"):
            hist = list(o["extra_hist"])
        o["history"] = sorted((h for h in hist if h[0] or h[1]), key=lambda h: str(h[0] or ""))
    orders.sort(key=lambda r: r["start"] or "", reverse=True)          # newest first ...
    orders.sort(key=lambda r: STATE_ORDER.index(r["state"]))             # ... inside each state
    return orders


_DV = {}


def drug_view(d):
    """(orders, doses) - every order with its state, history and its own doses; every dose with who/outcome."""
    hit = _DV.get(id(d))
    if hit and hit[0] is d:
        return hit[1]
    real = _orders_raw(d)
    lines, events, status, latest = chart_model(d)
    if USE_ADMIN_FORM:
        for ev in _admin_events_raw(d):
            if ev["drug"]:
                L = _chart_line(ev["drug"])
                lines.setdefault("adm|" + L["key"], L)
                ev["line"] = "adm|" + L["key"]
            events.append(ev)
    _link_doses(real, events)                                         # only if Bahmni really holds drug orders
    orders = real + _chart_orders(lines, [e for e in events if not e["order_key"] and e.get("line")], status, latest, _sheet_actions(d))
    _finish_orders(orders)
    _DV[id(d)] = (d, (orders, events))
    return orders, events


def drug_orders(d):
    return drug_view(d)[0]


def admin_events(d):
    return drug_view(d)[1]


def all_drugs(d):
    return [[x["status"], x["name"], f"{x['dose']} {x['dose_units']}".strip(), x["route"], x["frequency"],
             f"{x['duration']} {x['duration_units']}".strip(), x["start"], x["stop"], x["instructions"], x["state"]]
            for x in drug_orders(d)]


def _dose_line(x):
    parts = [f"{x['dose']} {x['dose_units']}".strip(), x["frequency"], x["route"],
             f"for {x['duration']} {x['duration_units']}".strip() if x["duration"] != "" else ""]
    return " · ".join(p for p in parts if p)


def _detail_fields(ev):
    skip = [k for k in ev["fields"] if re.search(r"\btime\b", k, re.I) or DRUG_FIELD_RX.search(k.split(" › ")[-1].strip())]
    return "; ".join(f"{k}: {v}" for k, v in ev["fields"].items() if k not in skip)


# ---------------------------------------------------------------- drug page ----
def _pill(txt, cls=None):
    return f"<span class='pill {cls or re.sub(r'[^A-Za-z]', '', txt)}'>{E(txt)}</span>"


def _who(x, fallback="not recorded"):
    return f"<span class=who>{E(x)}</span>" if x else f"<span class=nw>{fallback}</span>"


def _hist_html(hist):
    if not hist:
        return ""
    out, cur = [], None
    for dt, what, who, note in hist:
        dt = str(dt or "")
        day, tm = dt[:10], dt[11:16]
        if day != cur:                                   # the day is written once, the events of that day under it
            out.append(f"<li class=hday><b>{E(day or 'Date unknown')}</b></li>")
            cur = day
        out.append(f"<li><time>{E(tm)}</time><b>{E(what)}</b>" + (f" · by {_who(who)}" if who else " ")
                   + (f"<small>{E(note)}</small>" if note else "") + "</li>")
    return "<ol class=hist>" + "".join(out) + "</ol>"


def _dose_table(doses):
    if not doses:
        return "<p class=none>No dose recorded</p>"
    more = any(_detail_fields(g) for g in doses if g.get("fields"))
    rows = [(g["date"], [E(short_time(g["time"])), E(g["dose"]) or "–", E(g["route"]) or "–",
                         _pill({"GIVEN": "Given", "HELD": "Held", "NOT GIVEN": "Not given"}[g["outcome"]], g["outcome"].replace(" ", "")),
                         _who(g["by"]), E(g["note"])] + ([E(_detail_fields(g) if g.get("fields") else "")] if more else []))
            for g in sorted(doses, key=lambda x: (x["date"], x["time"]), reverse=True)]
    return day_table(["Time", "Dose", "Route", "Result", "Given / recorded by", "Notes"] + (["Other details"] if more else []), rows, "dosetab")


def _drug_all_fields(x):
    """Every filled-in field of one order, so nothing about the drug is only in the database."""
    pairs = [("Drug", x.get("name")), ("Form", x.get("form")), ("Strength", x.get("strength")),
             ("Dose", f"{x.get('dose', '')} {x.get('dose_units', '')}".strip()), ("Route", x.get("route")),
             ("Frequency", x.get("frequency")), ("As needed (PRN)", "yes" if x.get("as_needed") else ""),
             ("Duration", f"{x.get('duration', '')} {x.get('duration_units', '')}".strip()),
             ("Quantity", f"{x.get('quantity', '')} {x.get('quantity_units', '')}".strip()),
             ("Ordered", x.get("ordered")), ("Start", x.get("start")), ("Planned end", x.get("planned_end")),
             ("Stopped / finished", x.get("stop")), ("Action", x.get("action")), ("State", x.get("state")),
             ("Prescriber", x.get("prescriber")), ("Order number", x.get("order_number")),
             ("Instructions", x.get("instructions")), ("Additional instructions", x.get("additional_instructions")),
             ("Reason", x.get("reason")), ("Comment", x.get("comment")),
             ("Stopped by", x.get("stopped_by")), ("Stop note", x.get("stop_note")),
             ("On hold since", x.get("hold_at")), ("Put on hold by", x.get("hold_by")), ("Hold note", x.get("hold_note")),
             ("Doses given", x.get("n_given")), ("Doses recorded", len(x.get("doses") or [])),
             ("Last given", x.get("last_given")), ("Last given by", x.get("last_given_by")), ("Source", x.get("source")),
             ("Warning", x.get("warn"))]
    rows = [[E(k), E(str(v))] for k, v in pairs if v not in (None, "", 0) or (k == "Doses recorded" and v)]
    return table(["Field", "Value"], rows, "kv") if rows else ""


def _drug_card(x):
    st = x["state"]
    prn = _pill("PRN") if x["as_needed"] else ""
    sub = E((x["form"] + " " + x["strength"]).strip())
    if st in ("STOPPED", "COMPLETED"):
        c3 = (f"<b>{'Stopped' if st == 'STOPPED' else 'Finished'}</b> {E(x['stop'] or '?')}"
              + (f" by {_who(x['stopped_by'], 'unknown')}" if st == "STOPPED" else "")
              + (f"<small>{E(x['stop_note'] or x['reason'])}</small>" if (x['stop_note'] or x['reason']) and st == 'STOPPED' else ""))
    elif st == "ON HOLD":
        c3 = (f"<b>On hold</b> since {E(x['hold_at'] or '?')} by {_who(x['hold_by'], 'unknown')}"
              + (f"<small>{E(x['hold_note'])}</small>" if x["hold_note"] else ""))
    elif st == "OFF CHART":
        c3 = (f"<b>Last on the Drug Chart</b> {E(x.get('last_seen') or '?')} by {_who(x.get('last_seen_by'))}"
              f"<small>{E(x.get('off_reason') or 'no stop was recorded')}</small>")
    elif x.get("sheet_only"):
        c3 = (f"<b>Ordered on the order sheet</b> {E(x['ordered'] or '?')} by {_who(x['history'][0][2] if x['history'] else '')}"
              "<small>not yet on the nurses' Drug Chart</small>")
    elif x.get("chart"):
        c3 = f"<b>First recorded</b> {E(x['ordered'] or '?')} by {_who(x['history'][0][2] if x['history'] else '')}"
    else:
        c3 = (f"<b>Ordered</b> {E(x['ordered'] or x['start'] or '?')} by {_who(x['prescriber'], 'unknown')}"
              + (f"<small>Planned end {E(x['planned_end'])}</small>" if x["planned_end"] else ""))
    c4 = (f"<b>Last given</b> {E(x['last_given'])} by {_who(x['last_given_by'])}<small>{x['n_given']} dose(s) given in total</small>"
          if x["last_given"] else f"<b>No dose given recorded</b><small>{len(x['doses'])} dose entries recorded</small>" if x["doses"]
          else "<b>No dose recorded</b>")
    note = " · ".join(b for b in (x["instructions"], x["additional_instructions"],
                                  f"Reason: {x['reason']}" if x["reason"] else "",
                                  f"Comment: {x['comment']}" if x["comment"] else "") if b)
    if x.get("warn"):
        note = (note + " · " if note else "") + "⚠ " + x["warn"]
    return (f"<details class='dg {st.replace(' ', '')}' data-drug='{E(x['name'].lower(), quote=True)}' "
            f"data-ats='{E('|'.join(str(h[0]) for h in x['history']), quote=True)}'><summary>"
            f"<div class=c1><b>{E(x['name'])}</b> <small>{sub}</small><div>{_pill(STATE_LABEL[st].split(' (')[0], st.replace(' ', ''))}{prn}</div></div>"
            f"<div class=c2>{E(_dose_line(x)) or '–'}</div><div class=c3>{c3}</div><div class=c4>{c4}</div></summary>"
            + (f"<p class=dnote>{E(note)}</p>" if note else "")
            + "<h5>All details</h5>" + _drug_all_fields(x)
            + f"<h5>What happened to this {'drug' if x.get('chart') else 'order'} (full history)</h5>" + _hist_html(x["history"])
            + f"<h5>Doses recorded ({len(x['doses'])})</h5>" + _dose_table(x["doses"]) + "</details>")


_PERDAY = [(re.compile(r"\b(od|qd|daily|once|nocte|qhs|stat)\b", re.I), 1), (re.compile(r"\b(bid|bd|twice|q12h?)\b", re.I), 2),
           (re.compile(r"\b(tid|tds|thrice|q8h?)\b", re.I), 3), (re.compile(r"\b(qid|qds|q6h?)\b", re.I), 4)]


def _per_day(freq):
    """Doses per day the frequency text implies (None = PRN / unknown: no expectation)."""
    f = str(freq or "")
    if re.search(r"\b(prn|sos)\b", f, re.I):
        return None
    for rx, n in _PERDAY:
        if rx.search(f):
            return n
    return None


MAX_GRID_DAYS = 366


def _iso_day(s):
    s = str(s or "")[:10]
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return s
    except ValueError:
        return ""


def mar_grid_html(orders, events, days=7):
    """Drug chart grid: ONE row per drug (every state: active, on hold, stopped, finished ...) and one column per day, from the
    first day anything was recorded up to the present day. The page opens on the last `days` days; the buttons above the table
    change the window (7 / 14 / 30 days / all), move it earlier or later, or jump back to the latest day.
    '-' = nothing recorded that day; 1/2 = 1 of the 2 doses the frequency implies."""
    if not orders:
        return ""
    ref = as_of_day()
    end = datetime.strptime(max([ref] + [x for x in (_iso_day(e["date"]) for e in events) if x]), "%Y-%m-%d")
    firsts = [x for x in [_iso_day(e["date"]) for e in events] + [_iso_day(o.get("start")) for o in orders] if x]
    start = min([datetime.strptime(x, "%Y-%m-%d") for x in firsts] + [end - timedelta(days=days - 1)])
    if (end - start).days + 1 > MAX_GRID_DAYS:
        start = end - timedelta(days=MAX_GRID_DAYS - 1)
    n = (end - start).days + 1
    dates = [(start + timedelta(days=k)).strftime("%Y-%m-%d") for k in range(n)]
    lo = max(0, n - days)
    sym = {"GIVEN": ("G", "\u2713"), "NOT GIVEN": ("N", "\u2717"), "HELD": ("H", "\u23f8")}

    def mark(g):
        c, ch = sym.get(g["outcome"], ("G", "\u2713"))
        early = bool(g.get("early"))
        tip = (f"{g['date']} {g['time']} \u00b7 {g['outcome'].lower()} \u00b7 {g['by'] or 'not recorded'}"
               + (f" \u00b7 {g['note']}" if g["note"] else ""))
        return f"<span class='mk {c}{' early' if early else ''}' title='{E(tip, quote=True)}'>{E(g['time'][:5])}{ch}{'?' if early else ''}</span>"
    rank = {s: i for i, s in enumerate(STATE_ORDER)}
    rows = []
    for o in sorted(orders, key=lambda x: rank.get(x["state"], 99)):          # on hold, active, ... stopped; the order inside a state is kept
        exp = _per_day(o["frequency"])
        first_day = _iso_day(o.get("start")) or "0000-00-00"
        live = o["state"] in ("ACTIVE", "ON HOLD")
        last_day = ref if live else _iso_day(o.get("stop"))                    # a stopped drug is expected up to the day it was stopped
        by_day = {}
        for g in o["doses"]:
            by_day.setdefault(g["date"], []).append(g)
        cells = []
        for i, dd in enumerate(dates):
            ds = sorted(by_day.get(dd, []), key=lambda g: g["time"])
            inner = "".join(mark(g) for g in ds)
            if not ds and last_day and first_day <= dd <= last_day:
                inner = "<span class=nr title='nothing recorded for this day'>\u2013</span>"
            elif ds and exp and dd < ref and len(ds) < exp:
                inner += f"<small class=inc title='{len(ds)} recorded, the frequency ({E(o['frequency'])}) implies {exp} a day'>{len(ds)}/{exp}</small>"
            cells.append(f"<td data-i='{i}' class='md{' off' if i < lo else ''}'>{inner}</td>")
        st = o["state"]
        flag = "" if st == "ACTIVE" else " " + _pill(STATE_LABEL[st].split(" (")[0], st.replace(" ", ""))
        given = sum(1 for g in o["doses"] if g["outcome"] == "GIVEN")
        tot = f"{given} given of {len(o['doses'])} recorded" if o["doses"] else "no dose recorded"
        rows.append(f"<tr class='{st.replace(' ', '')}'><th>{E(o['name'])}{flag}<small>{E(_dose_line(o))}</small><small class=mgt>{tot}</small></th>{''.join(cells)}</tr>")
    if not rows:
        return ""
    head = "".join(f"<th data-i='{i}' data-day='{x}' class='md{' off' if i < lo else ''}{' today' if x == ref else ''}'>"
                   f"{datetime.strptime(x, '%Y-%m-%d').strftime('%a')}<br>{dspan(x, True)}</th>" for i, x in enumerate(dates))
    wins = [(7, "7 days"), (14, "14 days"), (30, "30 days"), ("all", f"All ({n} days)")]
    ctl = ""
    if n > days:
        ctl = ("<div class=mgc><span class=mgs>"
               + "".join(f"<button type=button data-mw='{k}'{' class=on' if k == days else ''}>{t}</button>" for k, t in wins if k == "all" or k < n)
               + "</span><span class=mgs><button type=button data-mm=1>\u2039 Earlier</button><button type=button data-mm=0>Latest</button>"
               "<button type=button data-mm=-1>Later \u203a</button></span><span class=mgl></span></div>")
    return (f"<div class=mgw data-n='{n}' data-win='{days}' data-off='0'>{ctl}"
            f"<div class=scroll><table class=mgrid><tr><th>Drug \u00b7 dose \u00b7 route \u00b7 frequency</th>{head}</tr>"
            + "".join(rows) + "</table></div><p class=legend><span class='mk G'>06:00\u2713</span> given "
            "<span class='mk N'>14:00\u2717</span> not given \u00b7 <span class='mk G early'>18:00\u2713?</span> ticked before its due time "
            f"\u00b7 \u2013 nothing recorded \u00b7 1/2 = 1 of 2 expected doses. Every drug is listed, stopped ones too. "
            f"The newest column is {E(ref)} (the day this data was downloaded). Hover for who and why.</p></div>")


def drug_section_html(d):
    orders, events = drug_view(d)
    sheets = order_sheets(d)
    if not orders and not events and not sheets:
        return "<p class=none>No Drug Chart or drug orders recorded</p>"
    cnt = {s: sum(1 for o in orders if o["state"] == s) for s in STATE_ORDER}
    nowhy = sum(1 for e in events if not e["by"])
    last_day = max((e["date"] for e in events), default="")
    n_now = cnt["ACTIVE"] + cnt["ON HOLD"]
    strip = (f"<div class=dstrip><span class='ds total'><b>{n_now}</b>drug{'' if n_now == 1 else 's'} on the Drug Chart now</span>" + "".join(
        f"<span class='ds {s.replace(' ', '')}'><b>{cnt[s]}</b>{E(STATE_LABEL[s].split(' (')[0])}</span>" for s in STATE_ORDER if cnt[s])
        + f"<span class='ds today'><b>{sum(1 for e in events if e['date'] == last_day and e['outcome'] == 'GIVEN')}</b>doses given on {dspan(last_day, True) if last_day else '–'}</span></div>")
    out = [strip]
    info = chart_info(d)
    if info:
        age = (datetime.strptime(as_of_day(), "%Y-%m-%d") - datetime.strptime(info["last"][:10], "%Y-%m-%d")).days
        out.append(f"<p class=chartinfo>Drug Chart last saved <b>{E(info['last'])}</b> by {_who(info['by'])} · "
                   f"{info['saves']} saves since {E(info['first'][:10])}"
                   + (f" · <b class=stale>{age} day(s) before this data was downloaded ({E(as_of_day())})</b>" if age >= 1 else "") + "</p>")
    att = [f"<b>{E(o['name'])}</b> <small>{E(_dose_line(o))}</small> is <b>on hold</b> since {E(o['hold_at'] or '?')} by {_who(o['hold_by'], 'unknown')}"
           + (f" — {E(o['hold_note'])}" if o["hold_note"] else "") for o in orders if o["state"] == "ON HOLD"]
    recent = sorted({e["date"] for e in events})[-3:]
    att += [f"{E(e['date'])} {E(short_time(e['time']))} <b>{E(e['drug'] or '?')}</b> <b>{E(e['outcome'].lower())}</b>"
            + (f" — {E(e['note'])}" if e["note"] else " — no reason written") + (f" ({E(e['by'])})" if e["by"] else "")
            for e in sorted(events, key=lambda x: (x["date"], x["time"]), reverse=True) if e["outcome"] != "GIVEN" and e["date"] in recent]
    att += [f"<b>{E(o['name'])}</b>: {E(o['warn'])}" for o in orders if o.get("warn")]
    if info and (datetime.strptime(as_of_day(), "%Y-%m-%d") - datetime.strptime(info["last"][:10], "%Y-%m-%d")).days >= 1:
        att.insert(0, f"The Drug Chart was last saved on <b>{E(info['last'][:10])}</b>: nothing given after that is shown here.")
    early = [e for e in events if e.get("early")]
    if att:
        out.append("<div class=attn><h5>Look at these first</h5><ul>" + "".join(f"<li>{x}</li>" for x in att) + "</ul></div>")
    if early:                                  # a quiet note, not an alarm: the chart stores when the form was first saved, not each tick
        out.append(f"<details class=earlynote><summary><b>{len(early)}</b> dose(s) ticked given more than {EARLY_GRACE_MIN} min before their due time "
                   "<small>(dashed ? in the chart below)</small></summary>"
                   "<p class=legend>The Drug Chart keeps the time the form was first saved, not the minute each box was ticked, so a tick added later on the same form "
                   "can look early. Confirm with the nurse before drawing a conclusion.</p><ul>"
                   + "".join(f"<li>{E(e['date'])} {E(e['time'])} <b>{E(e['drug'])}</b> <span class=k>({E(e['fields'].get('Reason', ''))})</span></li>" for e in early[:60])
                   + (f"<li class=k>… and {len(early) - 60} more</li>" if len(early) > 60 else "") + "</ul></details>")
    grid = mar_grid_html(orders, events)
    if grid:
        out.append(f"<h4 class=sh>Drug chart by day <em>{len(orders)} drug{'' if len(orders) == 1 else 's'}</em></h4>" + grid)
    if sheets:
        def sheet(x, open_=False):
            dt, who, tags, body = x
            return (f"<details class=osheet data-at='{E(dt, quote=True)}'{' open' if open_ else ''}><summary><b>{E(dt)}</b> · {_who(who)} "
                    + "".join(f"<span class=pill>{E(t)}</span>" for t in tags) + f"</summary><pre>{E(body or ' · '.join(tags))}</pre></details>")
        out.append("<h4 class=sh>Doctor's order sheet <em>" + str(len(sheets)) + "</em></h4>" + sheet(sheets[0], True)
                   + (f"<details class=fold><summary>earlier order sheets ({len(sheets) - 1})</summary>" + "".join(sheet(x) for x in sheets[1:]) + "</details>"
                      if len(sheets) > 1 else ""))
    if events and nowhy:
        out.append(f"<p class=warn>{nowhy} of {len(events)} doses show no name of who gave them: Bahmni did not return the nurse who saved the Drug Chart.</p>")
    if orders:
        out.append("<h4 class=sh>All drugs on the Drug Chart</h4><div class=dhead><span>Drug</span><span>Dose · route · frequency</span>"
                   "<span>Who recorded / stopped / held</span><span>Last dose</span></div>")
    for s in STATE_ORDER:
        grp = [o for o in orders if o["state"] == s]
        if not grp:
            continue
        body = "".join(_drug_card(x) for x in grp)
        out.append(f"<h4 class='sh {s.replace(' ', '')}'>{E(STATE_LABEL[s])} <em>{len(grp)}</em></h4>"
                   + body)                                  # stopped / finished drugs are no longer folded away
    days = {}
    for e in events:
        days.setdefault(e["date"], []).append(e)
    log = ""
    for n, dday in enumerate(sorted(days, reverse=True)):
        rows = [[E(short_time(g["time"])), f"<b>{E(g['drug'] or '?')}</b>", E(g["dose"]) or "–",
                 _pill({"GIVEN": "Given", "HELD": "Held", "NOT GIVEN": "Not given"}[g["outcome"]], g["outcome"].replace(" ", "")),
                 _who(g["by"]), E(g["note"])] for g in sorted(days[dday], key=lambda x: x["time"], reverse=True)]
        gv = sum(1 for g in days[dday] if g["outcome"] == "GIVEN")
        log += section(f"{dday} · {len(days[dday])} entries · {gv} given",
                       table(["Time", "Drug", "Dose", "Result", "Recorded by", "Reason / notes"], rows, "dosetab"), open_=n < 1)
    out.append(f"<h4 class=sh>Dose log by day (newest first) <em>{len(events)}</em></h4>" + (log or "<p class=none>No doses recorded</p>"))
    return "".join(out)


CURRENT_STATES = ("ON HOLD", "ACTIVE", "SCHEDULED")


def _drug_rules():
    global DRUG_RULES
    if DRUG_RULES is None:
        DRUG_RULES = [(re.compile(r"(?<![a-z])" + re.escape(w.strip().lower())), cls)
                      for cls, words in DRUG_CLASS_TABLE for w in words.split(",") if w.strip()]
    return DRUG_RULES


def patient_drug_rows(d):
    """One plain row per drug of this patient: generic name, class, dose line, state."""
    rows = []
    for x in drug_orders(d):
        nm = str(x.get("name") or "").strip()
        if not nm:
            continue
        base = drug_base(nm)
        dose = f"{x['dose']} {x['dose_units']}".strip()
        det = " · ".join(b for b in (dose, str(x["route"] or ""), str(x["frequency"] or ""), "PRN" if x["as_needed"] else "") if b)
        rows.append({"g": base, "k": classify_drug(base + " " + nm, _drug_rules()), "nm": nm,
                     "form": (str(x.get("form") or "") + " " + str(x.get("strength") or "")).strip(),
                     "det": det, "state": x["state"]})
    return rows


def drug_list_html(d, rows=None):
    """Patient tab 'Drug list': only the drugs, by pharmacological class or A-Z. On hold is marked; stopped ones are folded away."""
    rows = patient_drug_rows(d) if rows is None else rows
    cur = [r for r in rows if r["state"] in CURRENT_STATES]
    old = [r for r in rows if r["state"] not in CURRENT_STATES]
    az = lambda r: (r["g"].lower(), r["nm"].lower())

    def li(r, show_state=False):
        pill = ""
        if r["state"] == "ON HOLD":
            pill = _pill("On hold", "ONHOLD")
        elif r["state"] == "SCHEDULED":
            pill = _pill("Not started", "SCHEDULED")
        elif show_state:
            pill = _pill(STATE_LABEL.get(r["state"], r["state"]).split(" (")[0], r["state"].replace(" ", ""))
        full = r["nm"] if r["nm"].lower() != r["g"].lower() else ""
        return (f"<li class='{r['state'].replace(' ', '')}'><b>{E(r['g'])}</b>"
                + (f" <small>{E(full if full else r['form'])}</small>" if (full or r["form"]) else "")
                + (f" <span class=dl-d>{E(r['det'])}</span>" if r["det"] else "") + pill + "</li>")

    if not rows:
        return "<p class=none>No drugs recorded</p>"
    n_hold = sum(1 for r in cur if r["state"] == "ON HOLD")
    head = (f"<p class=dl-sum><b>{len(cur)}</b> drug{'' if len(cur) == 1 else 's'} now"
            + (f" · <span class=dl-hold><b>{n_hold}</b> on hold</span>" if n_hold else "") + "</p>")
    seg = "<div class=seg><button class=on data-s=cls>By class</button><button data-s=az>A–Z</button></div>"
    by = {}
    for r in cur:
        by.setdefault(r["k"], []).append(r)
    ks = sorted(by, key=lambda k: (k == UNCLASSIFIED, k.lower()))
    cls_html = "".join(f"<div class=dl-grp><h4>{E(k)}<em>{len(by[k])}</em></h4><ul class=dli>"
                       + "".join(li(r) for r in sorted(by[k], key=az)) + "</ul></div>" for k in ks)
    az_html = "<ul class=dli>" + "".join(li(r) for r in sorted(cur, key=az)) + "</ul>"
    none = "<p class=none>Nothing active or on hold right now</p>"
    old_html = (f"<details class=dl-old><summary>Stopped / finished / off the chart ({len(old)})</summary><ul class=dli>"
                + "".join(li(r, True) for r in sorted(old, key=az)) + "</ul></details>") if old else ""
    return (head + seg + f"<div class=sub data-s=cls>{cls_html or none}</div><div class=sub data-s=az hidden>{az_html if cur else none}</div>" + old_html)


def drug_section_md(d):
    orders, events = drug_view(d)
    L = []
    for s in STATE_ORDER:
        grp = [x for x in orders if x["state"] == s]
        if not grp:
            continue
        L.append(f"### {STATE_LABEL[s]} ({len(grp)})")
        for x in grp:
            L.append(f"- **{x['name']}** {(x['form'] + ' ' + x['strength']).strip()} {'(PRN)' if x['as_needed'] else ''}".rstrip())
            L.append(f"  - {_dose_line(x) or '–'}")
            for dt, what, who, note in x["history"]:
                L.append(f"  - {dt} · {what}" + (f" · by {who}" if who else "") + (f" · {note}" if note else ""))
            if x["last_given"]:
                L.append(f"  - Last given {x['last_given']} by {x['last_given_by'] or '?'} ({x['n_given']} given)")
        L.append("")
    if not orders:
        L += ["_No drug orders recorded_", ""]
    sheets = order_sheets(d)
    if sheets:
        L += [f"### Doctor's latest order sheet ({sheets[0][0]}, {sheets[0][1] or 'author not recorded'})", "",
              md_fence(sheets[0][3] or " · ".join(sheets[0][2])), ""]
    L += [f"### Administration log ({len(events)})",
          md_table(["Date", "Time", "Drug", "Dose", "Result", "Given / recorded by", "Notes"],
                   [[ev["date"], ev["time"], ev["drug"], ev["dose"], ev["outcome"], ev["by"], ev["note"]] for ev in events])]
    return "\n".join(L)


DRUG_CSS = """
.dstrip{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 10px}.ds{border:1px solid var(--line);background:var(--card);border-radius:10px;padding:5px 12px;font-size:.85em;color:var(--mut)}
.ds b{font-size:1.35em;color:var(--ink);margin-right:6px}.ds.ONHOLD{border-color:#d98a00}.ds.ONHOLD b{color:#d98a00}.ds.ACTIVE b{color:#2e9d5b}.ds.today b{color:var(--acc2)}
.dhead,.dg>summary{display:grid;grid-template-columns:2.2fr 1.6fr 2.2fr 2fr;gap:6px 14px;align-items:start}
.dhead{font-size:.72em;text-transform:uppercase;letter-spacing:.05em;color:var(--mut);padding:0 12px;margin-top:4px}
h4.sh{margin:14px 0 4px;display:flex;align-items:center;gap:8px;border-bottom:2px solid var(--line);padding-bottom:3px}h4.sh em{font-style:normal;background:var(--soft);border-radius:9px;padding:0 8px;font-size:.8em}
h4.sh.ONHOLD{border-color:#d98a00;color:#b36d00}h4.sh.ACTIVE{border-color:#2e9d5b}h4.sh.STOPPED,h4.sh.COMPLETED{border-color:#8793a0;color:var(--mut)}
.dg{border:1px solid var(--line);border-left:6px solid #2e9d5b;border-radius:10px;margin:6px 0;background:var(--card);box-shadow:var(--shadow)}
.dg.ONHOLD{border-left-color:#d98a00;background:rgba(217,138,0,.08)}.dg.STOPPED{border-left-color:#c0392b}.dg.COMPLETED{border-left-color:#8793a0}.dg.SCHEDULED{border-left-color:#2f6fd6}
.dg>summary{cursor:pointer;padding:9px 12px;list-style:none;font-weight:400}.dg>summary::-webkit-details-marker{display:none}.dg>summary:hover{background:var(--soft)}
.dg .c1 small,.dg .c3 small,.dg .c4 small{display:block;color:var(--mut);font-weight:400}.dg .c3,.dg .c4{font-size:.9em}.dg .c2{font-size:.95em}
.dg h5{margin:10px 12px 3px;font-size:.78em;text-transform:uppercase;letter-spacing:.05em;color:var(--mut)}.dg .dnote{margin:2px 12px 6px;font-size:.88em;white-space:pre-wrap}
.dg .scroll,.dg .none{margin:0 12px 10px}.who{font-weight:600}.nw{color:var(--mut);font-style:italic;font-size:.9em}
ol.hist{list-style:none;margin:0 12px 6px;padding:0 0 0 14px;border-left:2px solid var(--line)}ol.hist li{margin:5px 0;padding-left:8px;font-size:.9em;position:relative}
ol.hist li::before{content:"";position:absolute;left:-20px;top:.45em;width:8px;height:8px;border-radius:50%;background:var(--acc2)}
ol.hist time{display:inline-block;min-width:3.6em;color:var(--mut);font-variant-numeric:tabular-nums}ol.hist small{display:block;margin-left:3.6em;color:var(--mut)}
ol.hist li.hday{margin-top:12px;padding-left:0;font-size:.95em;color:var(--acc2)}ol.hist li.hday::before{display:none}
table.kv td:first-child{color:var(--mut);white-space:nowrap;width:1%}
.pill.ONHOLD,.pill.HELD{background:#d98a00}.pill.STOPPED,.pill.NOTGIVEN{background:#c0392b}.pill.COMPLETED{background:#6b7c93}.pill.SCHEDULED{background:#2f6fd6}.pill.GIVEN,.pill.Active{background:#2e9d5b}
.warn{background:rgba(217,138,0,.12);border:1px solid #d98a00;border-radius:8px;padding:6px 10px;font-size:.85em}
details.fold>summary{cursor:pointer;color:var(--acc2);margin:4px 0}table.dosetab td,table.dosetab th{font-size:.88em;white-space:nowrap}table.dosetab td:last-child{white-space:normal}
@media(max-width:760px){.dhead{display:none}.dg>summary{grid-template-columns:1fr 1fr}.dg .c1{grid-column:1/3}}
/* timeline */
.tlf{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 10px}.tlf button{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:16px;padding:4px 12px;font:inherit;font-size:.85em;cursor:pointer}
.tlf button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
.tday{font-weight:700;margin:14px 0 4px;padding:3px 0;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:1}
.te{display:grid;grid-template-columns:3.4em 1fr;gap:2px 10px;padding:5px 0 5px 10px;border-left:3px solid var(--line);margin-left:6px}
.te time{color:var(--mut);font-variant-numeric:tabular-nums;font-size:.88em}.te .tt{font-weight:600}.te small{color:var(--mut)}
.te.major{border-left-color:var(--acc2);background:var(--soft);border-radius:0 8px 8px 0;padding:8px 10px;margin:6px 0 6px 6px}.te.major .tt{font-size:1.05em}
.te.k-ADMIT{border-left-color:#2e9d5b}.te.k-TRANSFER{border-left-color:#d98a00}.te.k-DISCHARGE{border-left-color:#c0392b}.te.k-DRUG{border-left-color:#8e5bd6}
.te ul.around{margin:4px 0 0;padding-left:16px;font-size:.85em;color:var(--mut)}
.tag{display:inline-block;font-size:.68em;font-weight:700;padding:0 7px;border-radius:8px;color:#fff;background:#6b7c93;margin-right:6px;vertical-align:middle}
.tag.ADMIT{background:#2e9d5b}.tag.TRANSFER{background:#d98a00}.tag.DISCHARGE{background:#c0392b}.tag.DRUG{background:#8e5bd6}.tag.MOVE{background:#2f6fd6}
"""

DRUG_CSS += """
.pill.OFFCHART,.ds.OFFCHART b{background:#8793a0}.ds.OFFCHART b{background:none;color:#8793a0}.dg.OFFCHART{border-left-color:#8793a0;opacity:.88}h4.sh.OFFCHART{border-color:#8793a0;color:var(--mut)}
.chartinfo{color:var(--mut);font-size:.88em;margin:2px 0 8px}
.attn{border:1px solid #d98a00;background:rgba(217,138,0,.1);border-radius:10px;padding:4px 14px 8px;margin:8px 0}.attn h5{margin:6px 0 2px;font-size:.78em;text-transform:uppercase;letter-spacing:.05em;color:#b36d00}
.attn ul{margin:2px 0;padding-left:18px}.attn li{margin:3px 0}
table.mgrid{border-collapse:collapse;width:100%}table.mgrid th,table.mgrid td{border:1px solid var(--line);padding:4px 6px;vertical-align:top;font-size:.88em}
table.mgrid .off{display:none}table.mgrid small.mgt{font-size:.75em;opacity:.8}
.mgc{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;margin:4px 0 8px}.mgs{display:inline-flex;border:1px solid var(--line);border-radius:10px;overflow:hidden}
.mgs button{border:0;border-radius:0;padding:7px 12px;font:inherit;background:var(--card);color:var(--ink);cursor:pointer;min-height:36px}.mgs button+button{border-left:1px solid var(--line)}
.mgs button.on{background:var(--acc);color:#fff}.mgs button:disabled{opacity:.4;cursor:default}.mgl{color:var(--mut);font-size:.88em}
table.mgrid th:first-child{text-align:left;min-width:190px;position:sticky;left:0;background:var(--card);z-index:1}table.mgrid th small{display:block;font-weight:400;color:var(--mut)}
table.mgrid tr.ONHOLD th,table.mgrid tr.ONHOLD td{background:rgba(217,138,0,.1)}table.mgrid tr.STOPPED th,table.mgrid tr.OFFCHART th{color:var(--mut)}
.mk{display:inline-block;border-radius:7px;padding:0 5px;margin:1px;font-size:.85em;border:1px solid;white-space:nowrap}.mk.G{background:#e4f5ea;border-color:#2e9d5b;color:#14502d}
.mk.N{background:#fbdcd8;border-color:#c0392b;color:#5a0f07}.mk.H{background:#fff1d6;border-color:#d98a00;color:#533600}.legend{font-size:.8em;color:var(--mut)}
html[data-theme=dark] .mk.G{background:#14502d;color:#e4f5ea}html[data-theme=dark] .mk.N{background:#5a0f07;color:#fbdcd8}
details.osheet{border:1px solid var(--line);border-radius:8px;margin:5px 0;background:var(--card)}details.osheet>summary{cursor:pointer;padding:6px 10px}details.osheet pre{margin:0;padding:6px 12px 10px;white-space:pre-wrap;font:inherit}
"""

DRUG_CSS += """
.mk.early{border-style:dashed}.nr{color:var(--mut)}.inc{display:block;color:#b36d00;font-size:.75em}table.mgrid th.today{background:var(--soft)}
.ds.total b{color:var(--acc)}.chartinfo .stale{color:#c0392b}
"""

CSS += DRUG_CSS
CSS += """
.spark2{color:var(--acc2);vertical-align:middle}.spark2 .ln,.lplot .ln{fill:none;stroke:currentColor;stroke-width:1.5;stroke-linejoin:round}
.lplot{color:var(--acc2);max-width:100%;height:auto}.band{fill:var(--ok);opacity:.14}.lp{fill:currentColor;stroke:var(--card);stroke-width:1}
.lp.H{fill:var(--hi)}.lp.L{fill:var(--lo)}.lp.A{fill:#d98a00}.lp.qual{fill:var(--card);stroke:currentColor;stroke-width:1.4}.ax{font-size:9px;fill:var(--mut)}
.lcards{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:10px}.lcard{border:1px solid var(--line);background:var(--card);border-radius:10px;padding:8px 10px;box-shadow:var(--shadow)}
.lv2{font-size:1.25em;font-weight:700;margin:2px 0}.lv2 small{font-weight:400;font-size:.6em}
[data-jump]{cursor:pointer}.te.jumpable:hover{background:var(--soft)}
@keyframes flash{0%,60%{box-shadow:0 0 0 3px #f5b400;background:rgba(245,180,0,.22)}100%{box-shadow:none}}.flash{animation:flash 3.5s ease-out}
"""


# ---- phone / small screens (screen only: the PDF is not affected) ----
MOBILE_CSS = """
@media screen and (max-width:760px){
html{-webkit-text-size-adjust:100%}
body{padding:0 8px calc(40px + env(safe-area-inset-bottom,0px));font-size:15px;max-width:100%}
.topbar{margin:0 -8px 6px;padding:6px 8px;gap:5px}
button,.tab,select{min-height:40px}
button{padding:7px 13px}
h1{font-size:1.2em}h2{font-size:1.08em;padding:9px 10px}h3{font-size:1.05em}
.chart{display:inline-block;margin:4px 0 0;font-size:.7em}
.pn{float:none;margin:6px 0 0}.pt-sec .pn a{padding:8px 16px;font-size:.8em}
.tabbar{top:53px;gap:6px;padding:5px 0}
.tab{padding:7px 13px}
input.pf{min-width:0;width:34%;max-width:none;font-size:16px;min-height:40px}
.ctl>input,select{font-size:16px}
.row{gap:8px}.row label{display:inline-flex;align-items:center;gap:5px;min-height:36px}
details{padding:5px 8px}summary{padding:6px 0}
.ent{padding:8px 10px}
.card{grid-template-columns:1fr 1fr}.glance{grid-template-columns:1fr}.tiles{grid-template-columns:1fr 1fr}
figure{max-width:100%;margin:6px 0}
table{display:block;max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch;font-size:.82em}
th,td{padding:5px 6px}
table.lab td:first-child,table.lab th:first-child{min-width:105px}
td.lv,th.lc{min-width:130px}
table.lab2{table-layout:auto}
table.mar td.note{max-width:190px}
.lhd{flex-wrap:wrap;gap:4px 10px}
/* round list: each bed becomes a card instead of an 8-column table */
.rm table{display:block;overflow:visible}.rm tbody{display:block}
.rm tr:first-child{display:none}
.rm tr[data-sex]{display:grid;grid-template-columns:auto 1fr auto;gap:2px 10px;margin:6px 0;padding:9px 11px;
 background:var(--card);border:1px solid var(--line);border-radius:10px;box-shadow:var(--shadow)}
.rm td{display:block;border:0;padding:1px 0;white-space:normal}
.rm td:nth-child(1)::before{content:"Bed ";color:var(--mut)}
.rm td:nth-child(2){font-weight:700}
.rm td:nth-child(4){grid-column:1/-1;font-weight:600}
.rm td:nth-child(5)::before{content:"Day ";color:var(--mut)}
.rm td:nth-child(6)::before{content:"Drugs ";color:var(--mut)}
.rm td:nth-child(7)::before{content:"Abn labs ";color:var(--mut)}
.rm td:nth-child(5),.rm td:nth-child(6),.rm td:nth-child(7){display:inline-block;margin-right:12px}
.rm td:nth-child(8){grid-column:1/-1;color:var(--mut);font-size:.9em}
}
@media screen and (max-width:420px){.card,.tiles{grid-template-columns:1fr}}
"""

CSS += MOBILE_CSS

# ====================================================================================
#  TIMELINE: admission, transfers, discharge, bed/ward changes, drug changes, notes - with WHO and WHERE
# ====================================================================================
KIND_RX = [("DISCHARGE", re.compile(r"discharge|death|died|lama|dama|abscond|left against", re.I)),
           ("TRANSFER", re.compile(r"transfer|shift|refer", re.I)),
           ("ADMIT", re.compile(r"admit|admission", re.I))]

KIND_LABEL = {"ADMIT": "ADMITTED", "TRANSFER": "TRANSFER", "DISCHARGE": "DISCHARGE", "MOVE": "MOVED", "DRUG": "DRUG", "NOTE": "NOTE", "VISIT": "VISIT"}

KIND_CAT = {"ADMIT": "major", "TRANSFER": "major", "DISCHARGE": "major", "DRUG": "drug", "MOVE": "note", "NOTE": "note", "VISIT": "note"}

ADMIT_VISIT_RX = re.compile(r"admission|in-?patient|\bipd\b|\bward\b", re.I)


def _dispositions(d):
    """Admit / transfer / discharge decisions with who made them and where."""
    out, seen = [], set()
    items = list(d.get("dispositions")) if isinstance(d.get("dispositions"), list) else []
    for e in encounters_of(d):
        if isinstance(e.get("disposition"), dict):
            x = dict(e["disposition"])
            x.setdefault("_loc", e.get("locationName") or "")
            x.setdefault("_who", _people(e))
            items.append(x)
    for x in items:
        if not isinstance(x, dict):
            continue
        name = str(x.get("conceptName") or x.get("code") or "?")
        dt = ts(x.get("dispositionDateTime"))
        if (name, dt) in seen:
            continue
        seen.add((name, dt))
        extra = "; ".join(str(val(o.get("value"))) for o in (x.get("additionalObs") or []) if isinstance(o, dict))
        note = str(x.get("dispositionNote") or x.get("note") or "")
        who = _people(x) or list(x.get("_who") or [])
        out.append({"dt": dt, "name": name, "extra": "; ".join(b for b in (extra, note) if b),
                    "who": ", ".join(who), "loc": str(x.get("_loc") or "")})
    return out


def _enc_list(d):
    out = []
    for e in encounters_of(d):
        forms = []
        for o in e.get("observations") or []:
            rows = [r for r in flat_obs(o) if r[3] not in SKIP_CLASSES]
            if rows:
                forms.append(rows[0][1][0])
        out.append({"dt": ts(e.get("encounterDateTime")), "type": str(e.get("encounterType") or ""),
                    "loc": str(e.get("locationName") or ""), "who": ", ".join(_people(e)),
                    "forms": list(dict.fromkeys(forms))})
    return sorted(out, key=lambda x: x["dt"])


@memo_d
def course_events(d):
    """One flat, dated list of everything that happened to the patient's stay (oldest first)."""
    ev, encs = [], _enc_list(d)

    def add(dt, kind, title, where="", who="", detail="", src=""):
        ev.append({"dt": dt or "", "kind": kind, "cat": KIND_CAT[kind], "title": title, "where": where,
                   "who": who, "detail": detail, "src": src})

    def loc_near(dt):
        t = _dtm(dt)
        c = [(abs((_dtm(e["dt"]) - t).total_seconds()), e["loc"]) for e in encs if e["loc"] and t and _dtm(e["dt"])]
        c = [x for x in c if x[0] < 12 * 3600]
        return min(c)[1] if c else ""

    # decisions (admit / transfer / discharge ...)
    for x in _dispositions(d):
        kind = next((k for k, rx in KIND_RX if rx.search(x["name"])), "MOVE")
        add(x["dt"], kind, x["name"], x["loc"] or loc_near(x["dt"]), x["who"], x["extra"], "disposition")
    # visits (hospital stay opened / closed)
    visits = (d.get("visits") or {}).get("results", []) if isinstance(d.get("visits"), dict) else []
    for v in visits:
        vt = str((v.get("visitType") or {}).get("display") or "")
        loc = str((v.get("location") or {}).get("display") or "")
        stay = bool(ADMIT_VISIT_RX.search(vt))
        add(ts(v.get("startDatetime")), "ADMIT" if stay else "VISIT",
            f"{'Admission' if stay else 'Visit'} opened ({vt})" if vt else "Visit opened", loc, "", "", "visit")
        if v.get("stopDatetime"):
            add(ts(v.get("stopDatetime")), "DISCHARGE" if stay else "VISIT",
                f"{'Admission' if stay else 'Visit'} closed", loc, "", "", "visit")
    # a visit event that duplicates a decision (same kind, within a day) is dropped, its location is kept
    decided = [e for e in ev if e["src"] == "disposition"]
    keep = []
    for e in ev:
        if e["src"] == "visit" and e["kind"] in ("ADMIT", "DISCHARGE"):
            t = _dtm(e["dt"])
            twin = next((o for o in decided if o["kind"] == e["kind"] and t and _dtm(o["dt"])
                         and abs((_dtm(o["dt"]) - t).total_seconds()) < 86400), None)
            if twin:
                twin["where"] = twin["where"] or e["where"]
                if e["where"] and e["where"] != twin["where"]:
                    twin["detail"] = "; ".join(x for x in (twin["detail"], f"Hospital visit location: {e['where']}") if x)
                continue
        keep.append(e)
    ev = keep
    # ward / location changes seen in the notes, and every encounter
    prev = ""
    for e in encs:
        if e["loc"] and prev and e["loc"] != prev:
            add(e["dt"], "MOVE", "Location changed", e["loc"], e["who"], f"{prev} → {e['loc']}", "enc")
        prev = e["loc"] or prev
        add(e["dt"], "NOTE", e["type"] or "Encounter", e["loc"], e["who"],
            ("Forms: " + ", ".join(e["forms"])) if e["forms"] else "", "enc")
    # drugs: ordered / put on hold / stopped / finished, and doses that were held or not given
    orders, doses = drug_view(d)
    for o in orders:
        for dt, what, who, note in o["history"]:
            if what == "Planned start":
                continue
            add(dt, "DRUG", f"{what}: {o['name']}", "", who, note or _dose_line(o), "drug")
    for g in doses:
        if g["outcome"] != "GIVEN":
            add(f"{g['date']} {short_time(g['time'])}".strip(), "DRUG",
                f"Dose {'held' if g['outcome'] == 'HELD' else 'NOT given'}: {g['drug'] or '?'}", g["location"], g["by"], g["note"], "dose")
    # "what else happened that day" under every admission / transfer / discharge
    for m in ev:
        if m["cat"] == "major":
            same = [e for e in ev if e is not m and e["dt"][:10] == m["dt"][:10] and e["dt"] and e["cat"] != "major"
                    and not (e["kind"] == "NOTE" and e["detail"] == "" and not e["who"])]
            m["around"] = [f"{e['dt'][11:16]} {e['title']}" + (f" — {e['who']}" if e["who"] else "") + (f" ({e['detail']})" if e["detail"] and e["kind"] != "NOTE" else "")
                           for e in sorted(same, key=lambda e: e["dt"])]
    return sorted(ev, key=lambda e: (e["dt"] or "9999", e["cat"] != "major"))


def timeline_html(d):
    evs = course_events(d)
    room, bed = bed_info(d)
    ward = bed_section(d)
    now = (f"<p class=nowat><b>Now:</b> {E(' · '.join(x for x in (ward, room, ('Bed ' + bed) if bed != '?' else '') if x))}</p>"
           if room != "No room" else "")
    if not evs:
        return now + "<p class=none>No admission, transfer or note events recorded</p>"
    js = ("var p=this.closest('.pane');p.querySelectorAll('.tlf button').forEach(function(b){b.classList.remove('on')});"
          "this.classList.add('on');var f=this.dataset.f;p.querySelectorAll('.te').forEach(function(e){"
          "e.style.display=(f=='all'||e.dataset.k==f)?'':'none'});p.querySelectorAll('.tday').forEach(function(h){"
          "var n=h.nextElementSibling,any=false;while(n&&n.classList.contains('te')){if(n.style.display!='none')any=true;n=n.nextElementSibling}"
          "h.style.display=any?'':'none'})")
    cnt = {c: sum(1 for e in evs if e["cat"] == c) for c in ("major", "drug", "note")}
    bar = ("<div class=tlf>" + "".join(
        f"<button data-f='{f}' onclick=\"{js}\"{' class=on' if f == 'all' else ''}>{E(t)}{(' ' + str(n)) if n is not None else ''}</button>"
        for f, t, n in (("all", "Everything", len(evs)), ("major", "Admission · transfer · discharge", cnt["major"]),
                        ("drug", "Drug changes", cnt["drug"]), ("note", "Notes · ward moves", cnt["note"]))) + "</div>")
    out, last = [now, bar], None
    for e in sorted(evs, key=lambda e: (e["dt"] or "0000", e["cat"] == "major"), reverse=True):
        day = e["dt"][:10] or "Date unknown"
        if day != last:
            out.append(f"<div class=tday>{E(day)}</div>")
            last = day
        meta = " · ".join(x for x in (e["where"], f"by {e['who']}" if e["who"] else "") if x)
        det = f"<br><small>{E(e['detail'])}</small>" if e["detail"] else ""
        around = ("<ul class=around>" + "".join(f"<li>{E(a)}</li>" for a in e.get("around", [])) + "</ul>") if e.get("around") else ""
        around = f"<div class=sd><small>Same day:</small>{around}</div>" if around else ""
        out.append(f"<div class='te {'major ' if e['cat'] == 'major' else ''}k-{e['kind']}' data-k='{e['cat']}' data-at='{E(e['dt'], quote=True)}'>"
                   f"<time>{E(e['dt'][11:16])}</time><div><span class='tag {e['kind']}'>{KIND_LABEL[e['kind']]}</span>"
                   f"<span class=tt>{E(e['title'])}</span>" + (f"<br><small>{E(meta)}</small>" if meta else "") + det + around + "</div></div>")
    return "".join(out)


def timeline_md(d):
    L = []
    for e in sorted(course_events(d), key=lambda e: e["dt"] or "0000", reverse=True):
        if e["kind"] == "NOTE" and not e["detail"]:
            continue
        L.append(f"- {e['dt'] or '?'} · **{KIND_LABEL[e['kind']]}** {e['title']}"
                 + (f" · {e['where']}" if e["where"] else "") + (f" · by {e['who']}" if e["who"] else "")
                 + (f" · {e['detail']}" if e["detail"] else ""))
    return "\n".join(L) or "_Nothing recorded_"



ROUND_KINDS = [("MDT", "Doctors' round (MDT)", re.compile(r"\bmdt\b|multi.?disciplinary|ward round|doctors?'?s? round", re.I)),
               ("NRND", "Nursing round", re.compile(r"nursing.*round|round log", re.I)),
               ("HAND", "Shift handover (SBAR)", re.compile(r"sbar|hand.?over", re.I)),
               ("ORD", "Doctor's order sheet", re.compile(r"order\s*sheet", re.I)),
               ("PROG", "Progress report", re.compile(r"progress (report|note)", re.I)),
               ("ADMF", "Admission assessment / history", re.compile(r"admission|history and physical|client assessment", re.I))]


CAL_LABEL = {"ADMIT": "Admitted", "TRANSFER": "Transfer", "DISCHARGE": "Discharge", "MOVE": "Moved", "DRUG": "Drug",
             "MDT": "MDT round", "NRND": "Nurse round", "HAND": "Handover", "ORD": "Orders", "PROG": "Progress", "ADMF": "Adm. forms"}


CAL_ORDER = ["ADMIT", "TRANSFER", "DISCHARGE", "MOVE", "MDT", "NRND", "HAND", "ORD", "PROG", "ADMF", "DRUG"]


_ROLE_RX = re.compile(r"\b(consultant|senior|resident|intern|gp|pharmacist|nurse|nutritionist|physiotherapist|r[1-4])\b", re.I)


_NAME_RX = re.compile(r"\b(?:Dr|Prof|Sr|Sister|Nurse)\.?\s+[A-Z][\w\-]+(?:\s+[A-Z][\w\-]+)?")


_SHIFT_RX = re.compile(r"\b(morning|afternoon|evening|night|day)\b", re.I)


def round_events(d):
    """Rounds, handovers, order sheets and progress notes with WHO did them (from the form + the encounter's providers)."""
    out = []
    for e in encounters_of(d):
        for o in e.get("observations") or []:
            rows = [r for r in flat_obs(o) if r[3] not in SKIP_CLASSES]
            if not rows:
                continue
            form = rows[0][1][0]
            kind = next((k for k, _, rx in ROUND_KINDS if rx.search(form)), None)
            if not kind:
                continue
            vals = [str(r[2]) for r in rows if str(r[2]).strip()]
            txt = ", ".join(vals)
            who = _obs_people(o) or _people(e)
            detail = []
            if kind in ("MDT", "NRND", "HAND"):
                sh = next((m[1].capitalize() for v in vals if len(v) < 40 for m in [_SHIFT_RX.search(v)] if m), "")
                present = list(dict.fromkeys(_NAME_RX.findall(txt) + [m.capitalize() if len(m) > 3 else m.upper() for m in _ROLE_RX.findall(txt)]))
                if sh:
                    detail.append(f"{sh} shift")
                if present:
                    detail.append("present / named: " + ", ".join(present))
            out.append({"dt": rows[0][0] or ts(e.get("encounterDateTime")), "kind": kind, "label": form, "who": "; ".join(who),
                        "where": str(e.get("locationName") or ""), "detail": " · ".join(detail),
                        "enc": ts(e.get("encounterDateTime")), "form": form, "text": txt,
                        "lead": next((("Dr " + m[1].capitalize()) for m in [LEAD_RX.search(txt)] if m), "")})
    return out


@memo_d
def calendar_events(d):
    ev = []
    for e in course_events(d):
        if e["cat"] == "major" or e["kind"] == "MOVE" or (e["kind"] == "DRUG" and re.match(r"(Put on hold|Hold lifted|Stopped)", e["title"])):
            if e["dt"]:
                ev.append({"dt": e["dt"], "kind": e["kind"], "label": e["title"], "who": e["who"], "where": e["where"], "detail": e["detail"],
                           "drug": e["title"].split(": ", 1)[1] if e["kind"] == "DRUG" and ": " in e["title"] else ""})
    ev += [x for x in round_events(d) if x["dt"]]
    return sorted(ev, key=lambda x: x["dt"])


def _jump(e):
    """Where a calendar item leads: (tab, time to find, form / drug to find)."""
    k = e["kind"]
    if k == "DRUG":
        return "drugs", e["dt"], e.get("drug", "").lower()
    if k == "ORD":
        return "drugs", e["dt"], ""
    if k in ("ADMIT", "TRANSFER", "DISCHARGE", "MOVE"):
        return "timeline", e["dt"], ""
    return "notes", e.get("enc") or e["dt"], e.get("form", "")


def _jattr(e):
    tab, at, find = _jump(e)
    return (f" role=button tabindex=0 data-jump='{tab}' data-at='{E(at, quote=True)}' "
            f"data-find='{E(find, quote=True)}' data-kind='{e['kind']}'")


# ====================================================================================
#  CALENDAR TAB (interactive): Ethiopian + Gregorian month grid; click a day -> that day's events with WHO and WHERE;
#  staff names open their provider record in Bahmni; "open >" jumps to the note / drug / timeline entry it came from.
#  Events come from calendar_events() above (admission, transfers, rounds, handovers, order sheets, drug holds / stops ...).
# ====================================================================================
PROFILE_BASE = ""      # set by build: server address used to open a staff member's provider record
ROUND_SET = {k for k, _, _ in ROUND_KINDS}
LEAD_RX = re.compile(r"\b(?:dr|doctor)\.?\s+([A-Za-z][\w\-]+)", re.I)


def _people_ids(x):
    """[{'n': name, 'u': provider uuid or ''}] for the staff attached to a Bahmni object."""
    out, seen = [], set()
    if isinstance(x, dict):
        cands = [p for p in (x.get("providers") or []) if isinstance(p, dict)]
        if isinstance(x.get("provider"), dict):
            cands.append(x["provider"])
        for p in cands:
            n = str(p.get("name") or p.get("display") or "").strip()
            if n and n not in seen:
                seen.add(n)
                out.append({"n": n, "u": str(p.get("uuid") or "")})
    return out


def _obs_people_ids(o, depth=0):
    p = _people_ids(o)
    if p or depth > 3:
        return p
    for m in o.get("groupMembers") or []:
        p = _obs_people_ids(m, depth + 1)
        if p:
            return p
    return []


def calendar_data(d):
    """Everything the Calendar tab needs, as plain data: events (who / where / where-to-jump), ward by day, encounters per day."""
    ids, wards, enc_n = {}, {}, {}
    for e in encounters_of(d):
        dt = ts(e.get("encounterDateTime"))
        if not dt:
            continue
        enc_n[dt[:10]] = enc_n.get(dt[:10], 0) + 1
        loc = str(e.get("locationName") or "")
        if loc and loc not in wards.setdefault(dt[:10], []):
            wards[dt[:10]].append(loc)
        for p in _people_ids(e) + [q for o in e.get("observations") or [] for q in _obs_people_ids(o)]:
            if p["u"]:
                ids[p["n"]] = p["u"]
    ev = []
    for x in calendar_events(d):
        names = [n.strip() for n in x["who"].split("; " if x["kind"] in ROUND_SET else ", ") if n.strip()]
        lead = str(x.get("lead") or "")
        if lead and not any(_name_match(lead, n) for n in names):
            names.append(lead)
        tab, at, find = _jump(x)
        ev.append({"d": x["dt"][:10], "t": x["dt"][11:16], "k": x["kind"], "ti": x["label"], "w": x["where"],
                   "who": [{"n": n, "u": ids.get(n, "")} for n in names], "lead": lead,
                   "de": "\n".join(p for p in (x["detail"], str(x.get("text") or "")) if p), "j": [tab, at, find]})
    admit = next((e["d"] for e in ev if e["k"] == "ADMIT"), "")
    return {"ev": ev, "wards": wards, "enc": enc_n, "base": PROFILE_BASE, "admit": admit}


def calendar_html(d, label=""):
    cd = calendar_data(d)
    blob = json.dumps(cd, ensure_ascii=False).replace("</", "<\\/")
    return (f"<div class=calw data-code='{E(label)}'></div><script type='application/json' class=caldata>{blob}</script>")


CAL_CSS = """
.calw .cbar{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:6px 0}.calw .cbar button{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:8px;padding:6px 12px;font:inherit;cursor:pointer}
.calw .cbar button.on{background:var(--acc);border-color:var(--acc);color:#fff}.calw .cbar button:disabled{opacity:.35;cursor:default}
.calw .cmt{flex:1;text-align:center;font-weight:700;min-width:150px}.calw .cmt small{display:block;font-weight:400;color:var(--mut)}
.calw .cleg{display:flex;gap:5px;flex-wrap:wrap;margin:4px 0 8px}.calw .lg{border:1px solid var(--line);border-radius:99px;padding:2px 9px;font-size:.78em;display:flex;gap:5px;align-items:center;cursor:pointer;background:var(--card)}
.calw .lg i{width:9px;height:9px;border-radius:50%;display:inline-block}.calw .lg.off{opacity:.4}.calw .lg.loc{cursor:default}.calw .lg.loc i{border-radius:3px;border:1px solid var(--line)}
.calw .cg{display:grid;grid-template-columns:repeat(7,1fr);gap:2px}.calw .dow{font-size:.75em;color:var(--mut);text-align:center}
.calw .cc{background:var(--card);border:1px solid var(--line);border-radius:6px;min-height:76px;padding:3px;overflow:hidden;cursor:pointer;position:relative}
.calw .cc.out{opacity:.35;cursor:default}.calw .cc.sel{outline:2px solid var(--acc2)}.calw .cc.today{box-shadow:inset 0 0 0 2px #2f6fd6}
.calw .n{font-weight:700}.calw .s{font-size:.68em;color:var(--mut);margin-left:3px}.calw .cnt{position:absolute;right:3px;top:3px;font-size:.65em;color:var(--mut)}.calw .dn{position:absolute;right:3px;bottom:2px;font-size:.6em;color:var(--mut)}
.calw .cp{display:block;font-size:.66em;line-height:1.25;color:#fff;border-radius:3px;padding:0 3px;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.calw .cd{display:flex;gap:2px;flex-wrap:wrap;margin-top:3px}.calw .cd i{width:7px;height:7px;border-radius:50%}
.calw .cpanel{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px;margin-top:10px}.calw .cpanel h4{margin:0 0 2px}
.calw .ce{border-left:4px solid;padding:4px 8px;margin:7px 0;background:var(--soft);border-radius:0 6px 6px 0}.calw .ce .ct{font-size:.68em;font-weight:700;color:#fff;border-radius:3px;padding:0 5px;margin-right:5px}
.calw .ce .cw a{color:inherit;text-decoration:underline dotted;font-weight:600}.calw .ce pre{white-space:pre-wrap;font:inherit;font-size:.88em;color:var(--mut);margin:3px 0 0}
.calw .cj{float:right;font-size:.8em;color:var(--acc2);cursor:pointer;text-decoration:underline}
@media(max-width:520px){.calw .cc{min-height:62px}.calw .cp{font-size:.6em}.calw .s{display:block;margin:0}}
"""
CSS += CAL_CSS

CAL_JS = "<script>" + r"""(function(){
var K={ADMIT:['Admitted','#2e9d5b'],TRANSFER:['Transfer','#2f6fd6'],DISCHARGE:['Discharge','#c0392b'],MOVE:['Moved','#7a5cc9'],MDT:["Doctors' round",'#8e44ad'],NRND:['Nurse round','#16a0a0'],
 HAND:['Handover','#d98a00'],ORD:['Order sheet','#4b5d73'],PROG:['Progress','#a0522d'],ADMF:['Admission forms','#5f8f3a'],DRUG:['Drug hold / stop','#a0612b']};
var BIG={ADMIT:1,TRANSFER:1,DISCHARGE:1},PAL=['#fdf3dc','#e3eefc','#e6f5ea','#f3e6fb','#fde7e4','#e4f4f6'],PALD=['#3a3217','#1c2f4b','#173b27','#35214a','#4a2320','#173b40'];
var ET=['Meskerem','Tikimt','Hidar','Tahsas','Tir','Yekatit','Megabit','Miazia','Ginbot','Sene','Hamle','Nehase','Pagume'],
 GR=['January','February','March','April','May','June','July','August','September','October','November','December'],
 DOW=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],WD=['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
function jdn(y,m,d){return Math.floor(Date.UTC(y,m-1,d)/864e5)+2440588}
function g2e(y,m,d){var q=jdn(y,m,d)-1723856,r=((q%1461)+1461)%1461,n=r%365+365*Math.floor(r/1460);return[4*Math.floor(q/1461)+Math.floor(r/365)-Math.floor(r/1460),Math.floor(n/30)+1,n%30+1]}
function e2g(y,m,d){var j=1723856+365*y+Math.floor(y/4)+30*(m-1)+d-1;return new Date((j-2440588)*864e5)}
function iso(t){return t.toISOString().slice(0,10)}function P(s){return s.split('-').map(Number)}
function gl(s){var p=P(s);return WD[new Date(Date.UTC(p[0],p[1]-1,p[2])).getUTCDay()]+', '+p[2]+' '+GR[p[1]-1]+' '+p[0]}
function el(s){var p=P(s),e=g2e(p[0],p[1],p[2]);return e[2]+' '+ET[e[1]-1]+' '+e[0]+' EC'}
function esc(x){return String(x==null?'':x).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function dark(){return document.documentElement.dataset.theme=='dark'}
function todayIso(){var n=new Date();return n.getFullYear()+'-'+('0'+(n.getMonth()+1)).slice(-2)+'-'+('0'+n.getDate()).slice(-2)}
function init(w){
  var s=w.nextElementSibling;while(s&&!(s.classList&&s.classList.contains('caldata')))s=s.nextElementSibling;if(!s)return;
  var D=JSON.parse(s.textContent),ev=D.ev,days=Object.keys(D.wards).concat(ev.map(function(e){return e.d})).concat(Object.keys(D.enc)).sort().filter(function(x,i,a){return i==0||a[i-1]!=x});
  if(!days.length){w.innerHTML='<p class=none>No admission, transfer or round events recorded</p>';return}
  var tdy=todayIso();if(tdy>days[days.length-1])days.push(tdy);
  var locs=[];Object.keys(D.wards).sort().forEach(function(k){D.wards[k].forEach(function(l){if(locs.indexOf(l)<0)locs.push(l)})});
  var first=days[0],last=days[days.length-1],st={sel:ev.length?ev[ev.length-1].d:last,cur:null,off:{}};
  function cal(){return (typeof CAL!='undefined'&&CAL=='E')?'et':'gr'}
  function key(s){var p=P(s);if(cal()=='gr')return p[0]*100+p[1];var e=g2e(p[0],p[1],p[2]);return e[0]*100+e[1]}
  function months(){var o=[];days.forEach(function(x){var k=key(x);if(o.indexOf(k)<0)o.push(k)});
    var a=P(first),b=P(last),all=[];
    if(cal()=='gr'){for(var y=a[0],m=a[1];y*100+m<=b[0]*100+b[1];m++){if(m>12){m=1;y++}all.push(y*100+m)}}
    else{var e0=g2e(a[0],a[1],a[2]),e1=g2e(b[0],b[1],b[2]);for(var y2=e0[0],m2=e0[1];y2*100+m2<=e1[0]*100+e1[1];m2++){if(m2>13){m2=1;y2++}all.push(y2*100+m2)}}
    return all}
  function mdays(k){var y=Math.floor(k/100),m=k%100,o=[],n;
    if(cal()=='gr'){n=new Date(Date.UTC(y,m,0)).getUTCDate();for(var d=1;d<=n;d++)o.push(iso(new Date(Date.UTC(y,m-1,d))))}
    else{n=m==13?(y%4==3?6:5):30;for(var d2=1;d2<=n;d2++)o.push(iso(e2g(y,m,d2)))}return o}
  function mname(k){var y=Math.floor(k/100),m=k%100;return cal()=='gr'?GR[m-1]+' '+y:ET[m-1]+' '+y+' EC'}
  function link(p){var n=esc(p.n);if(!D.base||/not recorded/i.test(p.n))return n;
    var u=p.u?D.base+'/openmrs/ws/rest/v1/provider/'+p.u+'?v=full':D.base+'/openmrs/ws/rest/v1/provider?q='+encodeURIComponent(p.n.replace(/\b(dr|ns|nurse|intern|senior)\b\.?/ig,'').trim())+'&v=default';
    return '<a href="'+esc(u)+'" target="_blank" rel="noopener">'+n+'</a>'}
  function shown(e){return !st.off[e.k]}
  function bg(day){var l=D.wards[day];if(!l||!l.length)return '';var P2=dark()?PALD:PAL,a=P2[locs.indexOf(l[0])%P2.length],b=P2[locs.indexOf(l[l.length-1])%P2.length];
    return a==b?'background:'+a:'background:linear-gradient(135deg,'+a+' 50%,'+b+' 50%)'}
  function dday(s){if(!D.admit||s<D.admit)return '';return 'D'+Math.round((Date.UTC.apply(null,P(s).map(function(v,i){return i==1?v-1:v}))-Date.UTC.apply(null,P(D.admit).map(function(v,i){return i==1?v-1:v})))/864e5)}
  function draw(){
    var ms=months();if(st.cur==null||ms.indexOf(st.cur)<0)st.cur=ms.indexOf(key(st.sel))>=0?key(st.sel):ms[ms.length-1];
    var ds=mdays(st.cur),a=ds[0],b=ds[ds.length-1],sub=cal()=='gr'?el(a)+' – '+el(b):'';
    var h='<div class=cbar><button data-a=et class="'+(cal()=='et'?'on':'')+'">Ethiopian</button><button data-a=gr class="'+(cal()=='gr'?'on':'')+'">Gregorian</button>'+
      '<button data-a=prev'+(ms.indexOf(st.cur)<=0?' disabled':'')+'>‹</button><span class=cmt>'+esc(mname(st.cur))+'<small>'+esc(sub)+'</small></span><button data-a=next'+(ms.indexOf(st.cur)>=ms.length-1?' disabled':'')+'>›</button></div>';
    h+='<div class=cleg>'+Object.keys(K).filter(function(k){return ev.some(function(e){return e.k==k})}).map(function(k){return '<span class="lg'+(st.off[k]?' off':'')+'" data-k='+k+'><i style="background:'+K[k][1]+'"></i>'+K[k][0]+'</span>'}).join('')+
      locs.map(function(l,i){return '<span class="lg loc"><i style="background:'+(dark()?PALD:PAL)[i%PAL.length]+'"></i>'+esc(l)+'</span>'}).join('')+'</div>';
    h+='<div class=cg>'+DOW.map(function(x){return '<div class=dow>'+x+'</div>'}).join('');
    var wd0=(new Date(a+'T00:00:00Z').getUTCDay()+6)%7;for(var i=0;i<wd0;i++)h+='<div></div>';
    ds.forEach(function(s){var p=P(s),e=g2e(p[0],p[1],p[2]),inr=s>=first&&s<=last,big=cal()=='gr'?p[2]:e[2],small=cal()=='gr'?e[2]+' '+ET[e[1]-1].slice(0,3):p[2]+' '+GR[p[1]-1].slice(0,3);
      var pills='',dots='';ev.filter(function(x){return x.d==s&&shown(x)}).forEach(function(x){
        if(BIG[x.k])pills+='<span class=cp style="background:'+K[x.k][1]+'">'+K[x.k][0]+' '+esc(x.t)+'</span>';
        else if(x.k=='MDT'){var ld=x.lead||(x.who.filter(function(q){return /^dr\b/i.test(q.n)})[0]||x.who[0]||{}).n;pills+='<span class=cp style="background:'+K.MDT[1]+'">'+esc(ld||'Round')+'</span>'}
        else if(K[x.k])dots+='<i style="background:'+K[x.k][1]+'"></i>'});
      h+='<div class="cc'+(inr?'':' out')+(s==st.sel?' sel':'')+(s==tdy?' today':'')+'" data-d='+s+' style="'+(inr?bg(s):'')+'"><span class=n>'+big+'</span><span class=s>'+small+'</span>'+(D.enc[s]?'<span class=cnt>'+D.enc[s]+'</span>':'')+pills+'<div class=cd>'+dots+'</div><span class=dn>'+dday(s)+'</span></div>'});
    h+='</div><div class=cpanel>'+panel()+'</div>';w.innerHTML=h}
  function panel(){var s=st.sel,E=ev.filter(function(x){return x.d==s&&shown(x)}),h='<h4>'+esc(cal()=='gr'?gl(s):gl(s).split(', ')[0]+', '+el(s))+'</h4><small>'+(cal()=='gr'?esc(el(s))+' · ':'')+esc((D.wards[s]||[]).join(' → ')||'no ward recorded')+(dday(s)?' · '+dday(s):'')+(D.enc[s]?' · '+D.enc[s]+' encounters':'')+'</small>';
    if(!E.length)h+='<p class=none>Nothing recorded for this day.</p>';
    E.forEach(function(x){var k=K[x.k]||['?','#888'];h+='<div class=ce style="border-color:'+k[1]+'"><span class=cj role=button tabindex=0 data-jump="'+esc(x.j[0])+'" data-at="'+esc(x.j[1])+'" data-find="'+esc(x.j[2])+'">open ›</span><span class=ct style="background:'+k[1]+'">'+esc(k[0])+'</span><b>'+esc(x.t)+'</b> '+esc(x.ti)+
      '<div class=cw>'+(x.who.length?'by '+x.who.map(link).join(', '):'')+(x.w?(x.who.length?' · ':'')+esc(x.w):'')+'</div>'+(x.de?'<pre>'+esc(x.de)+'</pre>':'')+'</div>'});
    return h}
  w.addEventListener('click',function(e){var t=e.target;
    if(t.closest('a,[data-jump]'))return;
    var c=t.closest('.cc');if(c&&!c.classList.contains('out')){st.sel=c.dataset.d;draw();return}
    var l=t.closest('.lg[data-k]');if(l){st.off[l.dataset.k]=!st.off[l.dataset.k];draw();return}
    var b=t.closest('button[data-a]');if(!b)return;var ms=months(),a=b.dataset.a;
    if(a=='prev')st.cur=ms[ms.indexOf(st.cur)-1];else if(a=='next')st.cur=ms[ms.indexOf(st.cur)+1];
    else{var want=a=='et'?'E':'G';if(typeof CAL!='undefined'&&CAL!=want&&typeof setCal=='function'){setCal(want);return}}
    draw()});
  w._draw=function(){st.cur=null;draw()};draw()}
function all(){document.querySelectorAll('.calw').forEach(function(w){if(!w._draw)init(w);else w._draw()})}
var o=window.paintCal;window.paintCal=function(r){if(o)o(r);all()};
if(document.readyState=='complete')all();else window.addEventListener('load',all);
})();""" + "</script>"


START, END = "<!-- MY-NOTES-START -->", "<!-- MY-NOTES-END -->"

DEFAULT_NOTES = f"""{START}
**Problem list:**
-

**Plan / orders to suggest:**
-

**To do on round:**
- [ ]
{END}"""


def c(x):
    """Make a value safe inside a Markdown table cell."""
    return str(x if x is not None else "").replace("|", "/").replace("\r", "").replace("\n", "<br>").strip()   # tables cannot hold real line breaks


def md_fence(text):
    """A fenced block shows the text exactly as typed (new lines, indentation, spacing)."""
    t = "```"
    while t in text:
        t += "`"
    return f"{t}text\n{text}\n{t}"


def md_item(label, v, mark="", note=""):
    """One bullet. Multi-line or indented text goes in an exact-text block so nothing is re-flowed."""
    s_ = str(v)
    if "\n" in s_ or s_ != s_.lstrip():
        return [f"- {mark}**{label or 'Text'}**" + (f" _({note})_" if note else "") + ":", "", md_fence(s_), ""]
    return [f"- {mark}{(label + ': ') if label else ''}{s_}" + (f" _({note})_" if note else "")]


def md_topics(d):
    ents, L = note_entries(d), ["## Clinical topics (latest first)"]
    for key in TOPIC_ORDER:
        L.append(f"### {TOPIC_TITLES[key]}")
        if not ents[key]:
            L += ["_None recorded_", ""]
            continue
        for i, en in enumerate(ents[key]):
            L += [f"**{'Latest' if i == 0 else 'Earlier'} · {en['dt']} · {en['etype']}**", ""]
            if key == "plan":
                for _, t_, its in plan_sections(en["items"]):
                    L += [f"_{t_}_", ""]
                    for k, v, ab in its:
                        L += md_item(k, v, "⚠ " if ab else "")
                    L.append("")
                continue
            for k, v, ab in en["items"]:
                L += md_item(k, v, "⚠ " if ab else "")
            L.append("")
    return L


def md_table(headers, rows):
    if not rows:
        return "_None recorded_\n"
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(c(x) for x in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def old_notes_block(path):
    if path.exists():
        t = path.read_text(encoding="utf-8")
        if START in t and END in t:
            return t[t.index(START):t.index(END) + len(END)]
    return DEFAULT_NOTES


def render_md(label, d, files, notes, fprefix="files/", ward="", pmeta=None):
    person = ((d.get("person") or {}).get("person")) or {}
    visits = (d.get("visits") or {}).get("results", []) if isinstance(d.get("visits"), dict) else []
    active = next((v for v in visits if not v.get("stopDatetime")), None)
    sex = {"M": "Male", "F": "Female"}.get(str(person.get("gender") or "?")[:1].upper(), "?")
    head = f"# {label} · {sex} · {person.get('age','?')}y"
    br = (d.get("bed") or {}).get("results", []) if isinstance(d.get("bed"), dict) else []
    if br:
        head += f" · {ward + ' / ' if ward else ''}{(br[0].get('physicalLocation') or {}).get('name','')} / Bed {br[0].get('bedNumber','')}"
    if active:
        start = datetime.strptime(ts(active["startDatetime"])[:10], "%Y-%m-%d").date()
        head += f" · admitted {start} (day {admit_day(start.isoformat())})"
    L = [head, f"_Updated from server: {now_local():%Y-%m-%d %H:%M}_"]
    if label in CHART_LINKS:
        L.append(f"[Open chart in Bahmni]({CHART_LINKS[label]})")
    L += ["",
         "## My notes (yours: kept on every update)", notes, ""]

    g = glance_data(d)
    L += ["## At a glance",
          "**Diagnoses:** " + ("; ".join(f"{'**'+n_+'**' if 'PRIMARY' in t.upper() else n_}" + (f" ({t})" if t else "") for n_, t in g["dx"]) or "none recorded"),
          "", "**Active drugs:** " + ("; ".join(g["drugs"]) or "none active"),
          "", f"**Abnormal labs{' (' + g['abn_date'] + ')' if g['abn_date'] else ''}:** " + ("; ".join(g["abn"]) or "none"),
          "", "**Allergy / key history:** " + ("; ".join(g["allergy"]) or "none recorded"), ""]
    L += md_topics(d) + [""]
    L += ["## Diagnoses", md_table(["Date", "Diagnosis", "Order", "Certainty", "Status", "Comment"], all_diagnoses(d)), ""]

    L.append("## History (latest recorded)")
    for f, items in history_rows(d).items():
        L.append(f"**{f}**")
        for k, v, dt in items:
            L += md_item(k, v, note=dt)
        L.append("")
    if not history_rows(d):
        L += ["_None recorded_", ""]

    L += ["## Drugs and administration", drug_section_md(d), "", "## Timeline (admission, transfers, drug changes)", timeline_md(d), ""]

    labs = d.get("labs") if isinstance(d.get("labs"), dict) else {}
    res = labs.get("results", [])
    dates = sorted({ts(r.get("resultDateTime") or r.get("accessionDateTime"))[:10] for r in res} - {""}, reverse=True)
    grid, meta = {}, {}
    for r in res:
        dt = ts(r.get("resultDateTime") or r.get("accessionDateTime"))[:10]
        key = (r.get("preferredPanelName") or r.get("panelName") or "Other tests",
               r.get("preferredTestName") or r.get("testName") or "?")
        one = f"{r.get('result','')}{' ⚠' if r.get('abnormal') else ''}{' (outside)' if r.get('referredOut') else ''}"
        prev = grid.setdefault(key, {}).get(dt)
        grid[key][dt] = f"{prev} / {one}" if prev else one
        rng = f"{r.get('minNormal')}–{r.get('maxNormal')}" if r.get("minNormal") is not None or r.get("maxNormal") is not None else ""
        meta[key] = " ".join(x for x in (str(r.get("testUnitOfMeasurement") or ""), f"[{rng}]" if rng else "") if x)
    L.append("## Laboratory results (newest first)")
    _pr, _tr = lab_order(lab_list(d))
    _tn = {}
    for (_t, _u), _i in _tr.items():
        _tn[_t] = min(_i, _tn.get(_t, 10 ** 9))
    for panel in sorted({k[0] for k in grid}, key=lambda p: _pr.get(p, 10 ** 9)):
        L += [f"### {panel}", md_table(["Test"] + dates, [[k[1] + (f" ({meta[k]})" if meta[k] else "")] +
              [grid[k].get(x, "") for x in dates] for k in sorted((g_ for g_ in grid if g_[0] == panel), key=lambda g_: (_tn.get(g_[1].strip(), 10 ** 9), g_[1]))])]
    if not grid:
        L.append("_None recorded_\n")

    encs = encounters_of(d)
    encs.sort(key=lambda e: str(e.get("encounterDateTime") or ""), reverse=True)
    vit, notes_md = {}, []
    for e in encs:
        rows = [r for r in flat_obs_all(e.get("observations") or []) if r[3] not in SKIP_CLASSES]
        if not rows:
            continue
        notes_md.append(f"### {ts(e.get('encounterDateTime'))} · {e.get('encounterType','')} · {e.get('locationName') or ''}")
        forms = {}
        for dt, path, v, _, ab in rows:
            forms.setdefault(path[0], []).append((" › ".join(path[1:]), v, ab))
        for f, items in forms.items():
            notes_md.append(f"**{f}**")
            for k, v, ab in items:
                notes_md += md_item(k, v, "⚠ " if ab else "")
            notes_md.append("")
    vit = vitals_by_time(d)                              # the same complete series as the Vitals tab
    cols = [l for l, _ in VITALS if any(l in v for v in vit.values())]
    L += ["## Vitals trend", md_table(["Time"] + cols, [[dt] + [vit[dt].get(x, "") for x in cols]
          for dt in sorted(vit, reverse=True)]) if cols else "_None recorded_\n", ""]
    _vf = vitals_flagged(d)
    if _vf:
        L += ["### Readings outside the expected range (kept as entered; not charted)", md_table(["Time", "Vital", "Value"], [list(_r) for _r in _vf]), ""]

    orows = []
    for tname, lst in (d.get("orders") or {}).items() if isinstance(d.get("orders"), dict) else []:
        for o in (lst if isinstance(lst, list) else lst.get("results", []) if isinstance(lst, dict) else []):
            if isinstance(o, dict):
                orows.append([ts(o.get("dateCreated") or o.get("orderDate") or o.get("effectiveStartDate")), tname,
                              (o.get("concept") or {}).get("name") or o.get("conceptName") or o.get("display") or "?",
                              o.get("action"), o.get("commentToFulfiller") or o.get("instructions")])
    L += ["## Orders (investigations, radiology, procedures)",
          md_table(["Date", "Type", "Order", "Action", "Comment"], sorted(orows, reverse=True)), ""]
    L += ["## Clinical notes and forms (newest first)"] + (notes_md or ["_None recorded_"]) + [""]

    L.append("## Images and documents")
    for f in files:
        if f.get("file"):
            p = f"{fprefix}{quote(file_dirname(pmeta, label))}/{quote(f['file'])}"
            L.append(f"- {f['date']} · {f['label']}: " + (f"![{f['label']}]({p})" if is_image_name(f["file"]) else f"[open file]({p})"))
        else:
            L.append(f"- {f['date']} · {f['label']}: could not download, open it in Bahmni")
    if not files:
        L.append("_None found_")
    L += ["", "## Visits", md_table(["Start", "End", "Type", "Location"],
          [[ts(v.get("startDatetime")), ts(v.get("stopDatetime")) or "ACTIVE",
            (v.get("visitType") or {}).get("display"), (v.get("location") or {}).get("display")] for v in visits])]
    counts, errs = check_summary(d)
    L += ["", "## Data check (what was downloaded)", md_table(["Item", "Count"], list(counts.items()))]
    L += [f"- ⚠ {x}" for x in errs] or ["_No download errors_"]
    return "\n".join(L)



# ------------------------------------------------------------ SQLite store ----
SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots(id INTEGER PRIMARY KEY AUTOINCREMENT, fetched_at TEXT, base TEXT, complete INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS patients(snapshot_id INTEGER, code TEXT, patient_id TEXT, name TEXT, given_name TEXT,
  middle_name TEXT, family_name TEXT, phone TEXT, birthdate TEXT, ward TEXT, section TEXT, room TEXT, bed TEXT,
  sex TEXT, age INTEGER, admitted TEXT, day INTEGER, primary_dx TEXT, meta_json TEXT, raw_json TEXT, raw_full_json TEXT, files_json TEXT,
  PRIMARY KEY(snapshot_id, code));
CREATE TABLE IF NOT EXISTS diagnoses(snapshot_id INTEGER, code TEXT, date TEXT, diagnosis TEXT, order_type TEXT,
  certainty TEXT, status TEXT, comment TEXT);
CREATE TABLE IF NOT EXISTS drugs(snapshot_id INTEGER, code TEXT, name TEXT, form TEXT, strength TEXT, dose TEXT,
  dose_units TEXT, route TEXT, frequency TEXT, as_needed INTEGER, duration TEXT, duration_units TEXT, quantity TEXT,
  quantity_units TEXT, start TEXT, stop TEXT, planned_end TEXT, ordered TEXT, action TEXT, status TEXT,
  instructions TEXT, additional_instructions TEXT, reason TEXT, comment TEXT, prescriber TEXT, order_number TEXT);
CREATE TABLE IF NOT EXISTS administrations(snapshot_id INTEGER, code TEXT, date TEXT, time TEXT, drug TEXT,
  details TEXT, fields_json TEXT, recorded TEXT);
CREATE TABLE IF NOT EXISTS labs(snapshot_id INTEGER, code TEXT, date TEXT, panel TEXT, test TEXT, result TEXT,
  unit TEXT, normal_min TEXT, normal_max TEXT, abnormal INTEGER, outside INTEGER, notes TEXT);
CREATE TABLE IF NOT EXISTS vitals(snapshot_id INTEGER, code TEXT, time TEXT, name TEXT, value TEXT);
CREATE TABLE IF NOT EXISTS observations(snapshot_id INTEGER, code TEXT, enc_datetime TEXT, enc_type TEXT,
  location TEXT, form TEXT, path TEXT, value TEXT, abnormal INTEGER);
CREATE TABLE IF NOT EXISTS orders(snapshot_id INTEGER, code TEXT, date TEXT, order_type TEXT, name TEXT, action TEXT,
  comment TEXT);
CREATE TABLE IF NOT EXISTS events(snapshot_id INTEGER, code TEXT, date TEXT, event TEXT, details TEXT);
CREATE TABLE IF NOT EXISTS visits(snapshot_id INTEGER, code TEXT, start TEXT, end TEXT, visit_type TEXT, location TEXT);
CREATE TABLE IF NOT EXISTS files(snapshot_id INTEGER, code TEXT, kind TEXT, label TEXT, date TEXT, rel TEXT, local_file TEXT);
CREATE TABLE IF NOT EXISTS timeline(snapshot_id INTEGER, code TEXT, dt TEXT, kind TEXT, title TEXT, location TEXT, who TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS fetch_errors(snapshot_id INTEGER, code TEXT, item TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS raw_records(snapshot_id INTEGER, code TEXT, section TEXT, json TEXT,
  PRIMARY KEY(snapshot_id, code, section));
CREATE TABLE IF NOT EXISTS blobs(h TEXT PRIMARY KEY, z BLOB) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS i_pat ON patients(code);
CREATE TABLE IF NOT EXISTS patient_index(
  patient_id TEXT PRIMARY KEY,
  name TEXT, given_name TEXT, middle_name TEXT, family_name TEXT,
  first_seen TEXT, last_seen TEXT, latest_snapshot_id INTEGER
);
CREATE INDEX IF NOT EXISTS i_pat_id ON patients(patient_id);
CREATE INDEX IF NOT EXISTS i_drug ON drugs(snapshot_id, code);
CREATE INDEX IF NOT EXISTS i_lab ON labs(snapshot_id, code);
CREATE INDEX IF NOT EXISTS i_obs ON observations(snapshot_id, code);
CREATE INDEX IF NOT EXISTS i_tl ON timeline(snapshot_id, code);
CREATE INDEX IF NOT EXISTS i_fe ON fetch_errors(snapshot_id, code);
"""


# columns added in v3b (an older database gets them automatically; old snapshots are filled again by 'build')
NEW_COLS = {"drugs": {"state": "TEXT", "stopped_by": "TEXT", "stop_note": "TEXT", "hold_note": "TEXT", "hold_by": "TEXT", "hold_at": "TEXT",
                      "last_given": "TEXT", "last_given_by": "TEXT", "doses_given": "INTEGER", "order_key": "TEXT", "source": "TEXT"},
            "observations": {"topic": "TEXT", "plan_group": "TEXT"}, "vitals": {"flag": "TEXT"},
            "administrations": {"outcome": "TEXT", "given_by": "TEXT", "given_by_source": "TEXT", "dose": "TEXT", "route": "TEXT",
                                "note": "TEXT", "order_key": "TEXT"}}


def ensure_new_cols(conn):
    if "complete" not in {r[1] for r in conn.execute('PRAGMA table_info("snapshots")')}:
        conn.execute('ALTER TABLE snapshots ADD COLUMN "complete" INTEGER DEFAULT 0')
        conn.execute("UPDATE snapshots SET complete=1")      # snapshots from before this check were whole downloads
    # 'latest' = newest snapshot whose download finished (a stopped fetch is not used by default)
    conn.execute("DROP VIEW IF EXISTS latest")
    conn.execute("CREATE VIEW latest AS SELECT COALESCE("
                 "(SELECT id FROM snapshots WHERE complete=1 ORDER BY fetched_at DESC, id DESC LIMIT 1), "
                 "(SELECT id FROM snapshots ORDER BY fetched_at DESC, id DESC LIMIT 1)) AS snapshot_id")
    for t, cols in NEW_COLS.items():
        have = {r[1] for r in conn.execute(f'PRAGMA table_info("{t}")')}
        for c, ty in cols.items():
            if c not in have:
                conn.execute(f'ALTER TABLE "{t}" ADD COLUMN "{c}" {ty}')



# ------------------------------------------------ compact storage (no duplicated data) ----
# Every big JSON record (a patient's cleaned copy and the complete server archive) is cut into pieces; each piece is
# compressed and stored ONCE in table `blobs`, keyed by its hash. A patient row only keeps a small manifest of hashes.
# Pieces that did not change between snapshots (old encounters, visits, person ...) and pieces shared by the cleaned
# copy and the archive are therefore never stored twice. Long lists are split by a stable hash of each item's uuid, so
# adding one new encounter or observation changes only one piece. Old rows (plain JSON text) are still read as before.
import zlib, hashlib
try:
    import lzma
except ImportError:          # some minimal Python builds (Termux / proot) have no lzma: zlib is used for NEW pieces instead
    lzma = None

CAS_MIN_LIST = 64        # lists shorter than this are stored as one piece
CAS_BUCKETS = 32


def _jdump(o):
    return json.dumps(o, default=str, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _pack_bytes(raw):
    """LZMA gives the smallest pieces; pieces are only compressed when new, so the slower speed is paid once."""
    if lzma is None:
        return zlib.compress(raw, 9)
    return lzma.compress(raw, format=lzma.FORMAT_ALONE, preset=LZMA_PRESET)


def _unpack_bytes(z):
    if z[:1] == b"x":
        return zlib.decompress(z)
    if lzma is None:
        raise RuntimeError("this database piece was packed with LZMA and this Python has no lzma module (Termux: pkg install python again, or open the database on a PC)")
    return lzma.decompress(z)     # b"x" = zlib (older pieces), else LZMA


_CAS_PENDING = None      # {hash: raw} while save_patient collects a patient's pieces; None = every piece is written at once


def cas_put(conn, raw):
    h = hashlib.blake2b(raw, digest_size=16).hexdigest()
    if _CAS_PENDING is not None:         # v3z-save: collected now, stored together by cas_flush (one lookup, parallel compression)
        _CAS_PENDING.setdefault(h, raw)
        return h
    if conn.execute("SELECT 1 FROM blobs WHERE h=?", (h,)).fetchone() is None:
        conn.execute("INSERT OR IGNORE INTO blobs(h, z) VALUES(?,?)", (h, _pack_bytes(raw)))
    return h


def cas_threads():
    """How many pieces may be compressed at the same time (LZMA releases the GIL, so threads really run in parallel).
    One on a low-RAM device / Termux; otherwise limited by the CPU cores and by the free RAM (preset 6 needs ~100 MB each)."""
    if LOW_MEM or lzma is None:
        return 1
    try:
        free, _tot = mem_mb()
    except Exception:
        free = None
    per = 100 if LZMA_PRESET >= 6 else 40
    return max(1, min(os.cpu_count() or 1, 4, int((free if free else 400) // per)))


def _pack_verified(raw):
    """Compress, then decompress and compare BEFORE the piece is stored: a bad piece can never reach the database."""
    z = _pack_bytes(raw)
    if _unpack_bytes(z) != raw:
        raise RuntimeError("compression self-check failed (the packed piece does not give back the original data); nothing was saved")
    return z


def cas_flush(conn):
    """Store the pieces collected by cas_put: ONE query finds which already exist, the new ones are compressed in parallel and
    verified, then inserted in one batch (same transaction as the patient rows, committed by the caller)."""
    global _CAS_PENDING
    pend, _CAS_PENDING = _CAS_PENDING or {}, None
    keys = list(pend)
    have = set()
    for i in range(0, len(keys), 400):
        part = keys[i:i + 400]
        have.update(r[0] for r in conn.execute(f"SELECT h FROM blobs WHERE h IN ({','.join('?' * len(part))})", part))
    new = [h for h in keys if h not in have]
    if not new:
        return 0
    n = cas_threads()
    if n > 1 and len(new) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(n) as ex:
            zs = list(ex.map(lambda h: _pack_verified(pend[h]), new))
    else:
        zs = [_pack_verified(pend[h]) for h in new]
    conn.executemany("INSERT OR IGNORE INTO blobs(h, z) VALUES(?,?)", zip(new, zs))
    return len(new)


def cas_get(conn, h):
    row = conn.execute("SELECT z FROM blobs WHERE h=?", (h,)).fetchone()
    if row is None:
        raise KeyError(f"stored piece {h} is missing from the database (run: compact is safe; restore a backup if needed)")
    return _unpack_bytes(row[0])


def _bucket(item):
    key = None
    if isinstance(item, dict):
        key = item.get("uuid") or item.get("encounterUuid") or item.get("id")
    if key is None:
        key = _jdump(item)
        return zlib.crc32(key) % CAS_BUCKETS
    return zlib.crc32(str(key).encode("utf-8")) % CAS_BUCKETS


def cas_pack(conn, obj):
    """-> small JSON text (manifest) that cas_unpack turns back into exactly the same data."""
    if not isinstance(obj, dict):
        return json.dumps({"$cas": 1, "whole": cas_put(conn, _jdump(obj))})
    keys = {}
    for k, v in obj.items():
        if isinstance(v, list) and len(v) >= CAS_MIN_LIST:
            buckets, order = [[] for _ in range(CAS_BUCKETS)], bytearray()
            for it in v:
                b = _bucket(it)
                order.append(b)
                buckets[b].append(it)
            keys[k] = {"l": [cas_put(conn, _jdump(b)) if b else "" for b in buckets], "o": order.hex()}
        else:
            keys[k] = cas_put(conn, _jdump(v))
    return json.dumps({"$cas": 1, "keys": keys}, separators=(",", ":"))


def is_cas(text):
    return isinstance(text, str) and text.startswith('{"$cas"')


def cas_unpack(conn, text):
    m = json.loads(text)
    if "whole" in m:
        return json.loads(cas_get(conn, m["whole"]))
    out = {}
    for k, v in m["keys"].items():
        if isinstance(v, str):
            out[k] = json.loads(cas_get(conn, v))
        else:
            its = [iter(json.loads(cas_get(conn, h))) if h else iter(()) for h in v["l"]]
            out[k] = [next(its[b]) for b in bytes.fromhex(v["o"])]
    return out


def cas_hashes(text):
    """All piece hashes a manifest refers to."""
    if not is_cas(text):
        return set()
    m = json.loads(text)
    if "whole" in m:
        return {m["whole"]}
    hs = set()
    for v in m["keys"].values():
        hs.update([v] if isinstance(v, str) else [h for h in v["l"] if h])
    return hs


def load_json(conn, text):
    """Read a stored JSON column: new manifest, or old plain JSON text."""
    if text is None or text == "":
        return None
    return cas_unpack(conn, text) if is_cas(text) else json.loads(text)


def tune_db(conn):
    """Faster writes and reads; the file stays one ordinary SQLite database."""
    # NOT WAL: WAL keeps new data in a second file (master.db-wal), so master.db alone looks empty / old when it is copied,
    # opened in another program or the run is stopped. TRUNCATE keeps everything in the one master.db file.
    for q in ("PRAGMA journal_mode=TRUNCATE", "PRAGMA synchronous=NORMAL",
              "PRAGMA temp_store=" + ("FILE" if LOW_MEM else "MEMORY"),
              "PRAGMA cache_size=" + ("-8192" if LOW_MEM else "-65536"),
              "PRAGMA mmap_size=" + ("0" if LOW_MEM else "268435456")):
        try:
            conn.execute(q)
        except Exception:
            pass


def open_db(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    tune_db(conn)
    # in the sql command: SELECT cas(raw_json) FROM patients ... shows the stored record as JSON text
    conn.create_function("cas", 1, lambda t: None if t is None else json.dumps(load_json(conn, t), default=str, ensure_ascii=False))
    conn.executescript(SCHEMA)
    ensure_new_cols(conn)
    have_pat = {r[1] for r in conn.execute("PRAGMA table_info(\"patients\")")}
    if "raw_full_json" not in have_pat:
        conn.execute('ALTER TABLE patients ADD COLUMN "raw_full_json" TEXT')
    conn.execute("CREATE TABLE IF NOT EXISTS raw_records(snapshot_id INTEGER, code TEXT, section TEXT, json TEXT, PRIMARY KEY(snapshot_id, code, section))")
    for c, ty in {"patient_id":"TEXT", "name":"TEXT", "given_name":"TEXT", "middle_name":"TEXT",
                  "family_name":"TEXT", "phone":"TEXT", "birthdate":"TEXT"}.items():
        if c not in have_pat:
            conn.execute(f'ALTER TABLE patients ADD COLUMN "{c}" {ty}')
    conn.commit()
    add_sql_calendar(conn)
    if ensure_et_columns(conn):   # older database: fill in the Ethiopian dates once
        update_et(conn)
        conn.execute("UPDATE snapshots SET fetched_at_et = eth(fetched_at)")
        conn.commit()
    return conn


def _ins(conn, table, cols, rows):
    if rows:
        conn.executemany(f"INSERT INTO {table}({','.join(cols)}) VALUES({','.join('?' * len(cols))})", rows)


def download_errors(data):
    """Every request that failed while this patient was downloaded: (item, message)."""
    out = [(k, str(v["_error"])) for k, v in data.items() if isinstance(v, dict) and "_error" in v]
    orders = data.get("orders")
    if isinstance(orders, dict) and "_error" not in orders:
        out += [(f"orders / {t}", str(v["_error"])) for t, v in orders.items() if isinstance(v, dict) and "_error" in v]
    encs = data.get("encounters")
    if isinstance(encs, list):
        out += [(f"encounter {e.get('encounterDateTime') or '?'}", str(e["_error"])) for e in encs
                if isinstance(e, dict) and "_error" in e]
    return out


def save_patient(conn, sid, code, meta, data, files):
    """All rows of one patient + all new pieces, in the caller's transaction (it commits, or rolls everything back)."""
    global _CAS_PENDING
    _CAS_PENDING = {}
    try:
        _save_patient_rows(conn, sid, code, meta, data, files)
        cas_flush(conn)
    finally:
        _CAS_PENDING = None


def _save_patient_rows(conn, sid, code, meta, data, files):
    """Save the existing HTML-friendly record plus the exact complete server response in SQLite."""
    # FIX: raw_json is the working (cleaned) copy. It used to carry the whole un-scrubbed server response again under
    # "_raw_complete" (stored 3x: raw_json, raw_full_json, raw_records; every build re-parsed it; scrub/redact was moot).
    has_raw = isinstance(data, dict) and "_raw_complete" in data
    work = {k: v for k, v in data.items() if k != "_raw_complete"} if isinstance(data, dict) else data
    if has_raw:
        raw_full = cas_pack(conn, data["_raw_complete"])
    else:      # re-saved from the database (build / drugs / export): keep the archive that is already stored, never replace it with the cleaned copy
        old = conn.execute("SELECT raw_full_json FROM patients WHERE snapshot_id=? AND code=?", (sid, code)).fetchone()
        raw_full = old[0] if old and old[0] else cas_pack(conn, work)
    if not str(meta.get("patient_id") or "").strip() or str(meta.get("patient_id")) == "[removed]":
        raise ValueError("Patient has no valid patient ID; refusing to save an unidentified patient record")
    conn.execute("INSERT OR REPLACE INTO patients(snapshot_id, code, patient_id, name, given_name, middle_name, family_name, phone, birthdate, "
                 "ward, section, room, bed, sex, age, admitted, day, primary_dx, meta_json, raw_json, raw_full_json, files_json) "
                 "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (sid, code, meta.get("patient_id", ""), meta.get("name", ""), meta.get("given_name", ""),
                  meta.get("middle_name", ""), meta.get("family_name", ""), meta.get("phone", ""), meta.get("birthdate", ""),
                  meta["ward"], meta["section"], meta["room"], meta["bed"], meta["sex"],
                  meta["age"] if isinstance(meta["age"], int) else None, meta["admitted"],
                  meta["day"] if isinstance(meta["day"], int) else None, meta["primary"],
                  json.dumps(meta, default=str), cas_pack(conn, work), raw_full,
                  json.dumps(files, default=str)))
    # Patient identity is the patient ID, not the generated code.  The index is the
    # master identity table; snapshots retain the full extraction history.
    patient_id = str(meta.get("patient_id") or "").strip()
    if not patient_id:
        raise ValueError("Patient has no patient ID; refusing to save an unidentified patient record")
    stamp = conn.execute("SELECT fetched_at FROM snapshots WHERE id=?", (sid,)).fetchone()
    stamp = stamp[0] if stamp else now_local().isoformat(timespec="seconds")
    conn.execute("""
        INSERT INTO patient_index(patient_id,name,given_name,middle_name,family_name,first_seen,last_seen,latest_snapshot_id)
        VALUES(?,?,?,?,?,?,?,?)
        ON CONFLICT(patient_id) DO UPDATE SET
          name=excluded.name, given_name=excluded.given_name, middle_name=excluded.middle_name,
          family_name=excluded.family_name, last_seen=excluded.last_seen, latest_snapshot_id=excluded.latest_snapshot_id
    """, (patient_id, meta.get("name", ""), meta.get("given_name", ""), meta.get("middle_name", ""),
          meta.get("family_name", ""), stamp, stamp, sid))
    # raw_records (the archive cut into sections) was a third copy of raw_full_json: no longer written.
    conn.execute("DELETE FROM raw_records WHERE snapshot_id=? AND code=?", (sid, code))
    for t in ("diagnoses", "drugs", "administrations", "labs", "vitals", "observations", "orders", "events", "visits", "files", "timeline",
              "fetch_errors"):
        conn.execute(f"DELETE FROM {t} WHERE snapshot_id=? AND code=?", (sid, code))
    k = (sid, code)
    _ins(conn, "fetch_errors", ["snapshot_id", "code", "item", "error"], [k + e for e in download_errors(data)])
    _ins(conn, "diagnoses", "snapshot_id,code,date,diagnosis,order_type,certainty,status,comment".split(","),
         [k + tuple(str(c) if c is not None else "" for c in r) for r in all_diagnoses(data)])
    dcols = ["name", "form", "strength", "dose", "dose_units", "route", "frequency", "as_needed", "duration",
             "duration_units", "quantity", "quantity_units", "start", "stop", "planned_end", "ordered", "action",
             "status", "instructions", "additional_instructions", "reason", "comment", "prescriber", "order_number",
             "state", "stopped_by", "stop_note", "hold_note", "hold_by", "hold_at", "last_given", "last_given_by", "order_key",
             "source"]
    _ins(conn, "drugs", ["snapshot_id", "code"] + dcols + ["doses_given"],
         [k + tuple(str(x[c]) if c != "as_needed" else int(x[c]) for c in dcols) + (x["n_given"],) for x in drug_orders(data)])
    _ins(conn, "administrations",
         "snapshot_id,code,date,time,drug,details,fields_json,recorded,outcome,given_by,given_by_source,dose,route,note,order_key".split(","),
         [k + (ev["date"], ev["time"], ev["drug"], _detail_fields(ev), json.dumps(ev["fields"]), ev["recorded"], ev["outcome"],
               ev["by"], ev["by_src"], ev["dose"], ev["route"], ev["note"], ev["order_key"])
          for ev in admin_events(data)])
    labs = (data.get("labs") or {}).get("results", []) if isinstance(data.get("labs"), dict) else []
    _ins(conn, "labs", "snapshot_id,code,date,panel,test,result,unit,normal_min,normal_max,abnormal,outside,notes".split(","),
         [k + (ts(r.get("resultDateTime") or r.get("accessionDateTime")), r.get("panelName") or "", r.get("testName") or "",
               str(r.get("result") if r.get("result") is not None else ""), r.get("testUnitOfMeasurement") or "",
               str(r.get("minNormal") if r.get("minNormal") is not None else ""),
               str(r.get("maxNormal") if r.get("maxNormal") is not None else ""),
               int(bool(r.get("abnormal"))), int(bool(r.get("referredOut"))), str(r.get("notes") or "")) for r in labs])
    _ins(conn, "vitals", "snapshot_id,code,time,name,value,flag".split(","),
         [k + (r["dt"], r["lab"], r["text"], "" if r["ok"] else "outside usual range") for r in vitals_readings(data)])
    obs = []
    for e in encounters_of(data):
        for o in e.get("observations") or []:
            for dt, path, v, cls, ab in flat_obs_all([o]):
                tp = topic_of(path)
                obs.append(k + (ts(e.get("encounterDateTime")), str(e.get("encounterType") or ""),
                                str(e.get("locationName") or ""), path[0], " › ".join(path[1:]), str(v), int(bool(ab)),
                                tp, plan_group(" › ".join(path[1:])) if tp == "plan" else ""))
    _ins(conn, "observations", "snapshot_id,code,enc_datetime,enc_type,location,form,path,value,abnormal,topic,plan_group".split(","), obs)
    orows = []
    for tname, lst in (data.get("orders") or {}).items() if isinstance(data.get("orders"), dict) else []:
        for o in (lst if isinstance(lst, list) else lst.get("results", []) if isinstance(lst, dict) else []):
            if isinstance(o, dict):
                orows.append(k + (ts(o.get("dateCreated") or o.get("orderDate") or o.get("effectiveStartDate")), tname,
                                  str((o.get("concept") or {}).get("name") or o.get("conceptName") or o.get("display") or "?"),
                                  str(o.get("action") or ""), str(o.get("commentToFulfiller") or o.get("instructions") or "")))
    _ins(conn, "orders", "snapshot_id,code,date,order_type,name,action,comment".split(","), orows)
    _ins(conn, "events", "snapshot_id,code,date,event,details".split(","), [k + tuple(r) for r in all_dispositions(data)])
    _ins(conn, "visits", "snapshot_id,code,start,end,visit_type,location".split(","),
         [k + (ts(v.get("startDatetime")), ts(v.get("stopDatetime")), str((v.get("visitType") or {}).get("display") or ""),
               str((v.get("location") or {}).get("display") or ""))
          for v in (data.get("visits") or {}).get("results", []) if isinstance(data.get("visits"), dict)])
    _ins(conn, "timeline", "snapshot_id,code,dt,kind,title,location,who,detail".split(","),
         [k + (e["dt"], e["kind"], e["title"], e["where"], e["who"], e["detail"]) for e in course_events(data)])
    _ins(conn, "files", "snapshot_id,code,kind,label,date,rel,local_file".split(","),
         [k + (f.get("kind"), f.get("label"), f.get("date"), f.get("rel"), f.get("file") or "") for f in files])
    update_et(conn, sid, code)



# ------------------------------------------------------ drug chart export ----
def short_time(t):
    return re.sub(r"(\d{1,2}:\d{2}):\d{2}", r"\1", str(t or "")).strip()


def export_drugs(conn, sid, out, formats=("html", "csv", "xlsx")):
    """Ward-wide drug chart straight from the database: HTML (printable), CSV and Excel."""
    row = conn.execute("SELECT fetched_at FROM snapshots WHERE id=?", (sid,)).fetchone()
    if not row:
        sys.exit(f"No snapshot {sid} in the database.")
    stamp = row[0][:10]
    pcols = ("code", "ward", "section", "room", "bed", "sex", "age", "primary_dx")
    pats = {r[0]: dict(zip(pcols, r)) for r in conn.execute(
        "SELECT code, ward, section, room, bed, sex, age, primary_dx FROM patients WHERE snapshot_id=?", (sid,))}
    dcols = ["name", "form", "strength", "dose", "dose_units", "route", "frequency", "as_needed", "duration", "duration_units",
             "quantity", "quantity_units", "start", "stop", "planned_end", "ordered", "status", "state", "instructions",
             "additional_instructions", "reason", "comment", "prescriber", "order_number", "stopped_by", "stop_note",
             "hold_note", "hold_by", "hold_at", "last_given", "last_given_by", "doses_given", "order_key", "source"]
    drugs = {}
    for r in conn.execute(f"SELECT code, {','.join(dcols)} FROM drugs WHERE snapshot_id=?", (sid,)):
        x = dict(zip(dcols, r[1:]))
        x["state"] = x["state"] or ("ACTIVE" if x["status"] == "ACTIVE" else "STOPPED")
        drugs.setdefault(r[0], []).append(x)
    acols = ["date", "time", "drug", "dose", "route", "outcome", "given_by", "note", "order_key"]
    events = {}
    for r in conn.execute(f"SELECT code, {','.join(acols)} FROM administrations WHERE snapshot_id=? ORDER BY date, time", (sid,)):
        events.setdefault(r[0], []).append(dict(zip(acols, r[1:])))
    order = sorted(pats.values(), key=lambda p: (natkey(p["ward"]), natkey(p["section"]), natkey(p["room"]), natkey(p["bed"])))
    ddir = tagged(out / "drugs" / stamp)
    made = []
    rank = {s: i for i, s in enumerate(STATE_ORDER)}
    RES = {"GIVEN": "Given", "HELD": "Held", "NOT GIVEN": "Not given", "": "Given", None: "Given"}

    def doses_of(code, x):
        return [e for e in events.get(code, []) if e["order_key"] and e["order_key"] == x["order_key"]]

    # ---- flat rows (CSV / Excel)
    head = ["Code", "Ward", "Side", "Room", "Bed", "Sex", "Age", "Main diagnosis", "State", "Drug", "Form", "Strength",
            "Dose", "Dose units", "Route", "Frequency", "PRN", "Duration", "Duration units", "Quantity",
            "Ordered", "Ordered by", "Start", "Stopped / ends", "Stopped by", "Stop reason / note", "Hold note", "Hold by",
            "Instructions", "Additional instructions", "Reason", "Comment", "Order no.",
            "Doses given", "Last given", "Last given by", "Every dose (date time - result - by)",
            "Ordered (EC)", "Start (EC)", "Stopped / ends (EC)", "Last given (EC)", "Source"]
    flat = []
    for p in order:
        for x in sorted(drugs.get(p["code"], []), key=lambda x: (rank.get(x["state"], 9), x["start"] or "")):
            g = doses_of(p["code"], x)
            flat.append([p["code"], p["ward"], p["section"], p["room"], p["bed"], p["sex"], p["age"], p["primary_dx"],
                         x["state"], x["name"], x["form"], x["strength"], x["dose"], x["dose_units"], x["route"], x["frequency"],
                         "yes" if x["as_needed"] else "", x["duration"], x["duration_units"], f"{x['quantity']} {x['quantity_units']}".strip(),
                         x["ordered"], x["prescriber"], x["start"], x["stop"] or x["planned_end"], x["stopped_by"], x["stop_note"],
                         x["hold_note"], x["hold_by"], x["instructions"], x["additional_instructions"], x["reason"], x["comment"],
                         x["order_number"], x["doses_given"] if x["doses_given"] is not None else len(g), x["last_given"], x["last_given_by"],
                         "; ".join(f"{e['date']} {short_time(e['time'])} - {RES.get(e['outcome'], e['outcome'])} - {e['given_by'] or '?'}" for e in g),
                         eth_iso(x["ordered"]), eth_iso(x["start"]), eth_iso(x["stop"] or x["planned_end"]), eth_iso(x["last_given"]),
                         x["source"] or "Bahmni order"])
    ahead = ["Code", "Ward", "Side", "Room", "Bed", "Date", "Time", "Drug", "Dose", "Route", "Result", "Given / recorded by", "Notes", "Date (EC)"]
    arows = [[p["code"], p["ward"], p["section"], p["room"], p["bed"], e["date"], short_time(e["time"]), e["drug"], e["dose"], e["route"],
              RES.get(e["outcome"], e["outcome"]), e["given_by"], e["note"], eth_iso(e["date"])]
             for p in order for e in sorted(events.get(p["code"], []), key=lambda e: (e["date"], e["time"]))]
    thead = ["Code", "Ward", "Room", "Bed", "Date time", "Kind", "Event", "Where", "By", "Details", "Date (EC)"]
    trows = [[p["code"], p["ward"], p["room"], p["bed"]] + list(r) + [eth_iso(r[0])]
             for p in order for r in conn.execute(
                 "SELECT dt, kind, title, location, who, detail FROM timeline WHERE snapshot_id=? AND code=? "
                 "AND kind NOT IN ('NOTE') ORDER BY dt", (sid, p["code"]))]
    sheets = ((("Drug orders", head, flat), ("Doses given", ahead, arows), ("Timeline", thead, trows)))

    if "csv" in formats:
        for name, h, rows in (("drugs.csv", head, flat), ("administrations.csv", ahead, arows), ("timeline.csv", thead, trows)):
            tgt = resolve_path(ddir / name)
            if tgt:
                with open(tgt, "w", newline="", encoding="utf-8-sig") as f:   # BOM so Excel shows symbols correctly
                    w = csv.writer(f)
                    w.writerow(h)
                    w.writerows(rows)
                made.append(str(tgt))
    if "xlsx" in formats:
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Alignment, Font, PatternFill
            from openpyxl.utils import get_column_letter
            wb = Workbook()
            fills = {"ON HOLD": "FFF1D6", "STOPPED": "FBDCD8", "COMPLETED": "E6EAF0", "OFF CHART": "E6EAF0", "SCHEDULED": "DCE8FB", "ACTIVE": "E4F5EA",
                     "Held": "FFF1D6", "Not given": "FBDCD8", "Given": "E4F5EA"}
            for ws, (title, h, rows) in zip([wb.active, wb.create_sheet(), wb.create_sheet()], sheets):
                ws.title = title
                ws.append(h)
                for r_ in rows:
                    ws.append(r_)
                for c in ws[1]:
                    c.font = Font(bold=True, color="FFFFFF")
                    c.fill = PatternFill("solid", fgColor="14365D")
                    c.alignment = Alignment(wrap_text=True, vertical="top")
                ws.freeze_panes = "C2"
                ws.auto_filter.ref = ws.dimensions
                for i, col in enumerate(ws.columns, 1):
                    ws.column_dimensions[get_column_letter(i)].width = min(max(len(str(c.value or "")) for c in col) + 2, 45)
                idx = {"Drug orders": 8, "Doses given": 10}.get(title)
                if idx is not None:
                    for row_ in ws.iter_rows(min_row=2):
                        colr = fills.get(row_[idx].value)
                        if colr:
                            for c in row_[:idx + 2]:
                                c.fill = PatternFill("solid", fgColor=colr)
            tgt = resolve_path(ddir / "drugs.xlsx")
            if tgt:
                wb.save(tgt)
                made.append(str(tgt))
        except ImportError:
            print("  (Excel file skipped: run  pip install openpyxl  to get drugs.xlsx; the CSV opens in Excel too)")

    # ---- HTML drug chart
    if "html" in formats or "pdf" in formats:
        from datetime import timedelta
        days = [(datetime.strptime(stamp, "%Y-%m-%d").date() - timedelta(days=k)).isoformat() for k in range(6, -1, -1)]
        every = [(p, x) for p in order for x in drugs.get(p["code"], [])]
        n_state = {s: sum(1 for _, x in every if x["state"] == s) for s in STATE_ORDER}

        def where(p):
            return f"{p['room']} / bed {p['bed']} ({p['code']})"
        by_drug = {}
        for p, x in every:
            if x["state"] in ("ACTIVE", "ON HOLD"):
                by_drug.setdefault((x["name"], f"{x['form']} {x['strength']}".strip()), []).append(
                    where(p) + (" - ON HOLD" if x["state"] == "ON HOLD" else ""))
        summ = "".join(f"<tr><td><b>{E(k[0])}</b> <small>{E(k[1])}</small></td><td>{len(v)}</td><td>{E('; '.join(v))}</td></tr>"
                       for k, v in sorted(by_drug.items(), key=lambda kv: (-len(kv[1]), kv[0][0].lower())))
        holds = [[E(where(p)), f"<b>{E(x['name'])}</b>", E(x["hold_at"] or ""), E(x["hold_by"] or "not recorded"), E(x["hold_note"])]
                 for p, x in every if x["state"] == "ON HOLD"]
        cutoff = (datetime.strptime(stamp, "%Y-%m-%d") - timedelta(days=3)).strftime("%Y-%m-%d")
        recent = [[E(where(p)), f"<b>{E(x['name'])}</b>", E(x["stop"] or ""), E(x["stopped_by"] or "not recorded"), E(x["stop_note"] or x["reason"])]
                  for p, x in sorted(every, key=lambda t: t[1]["stop"] or "", reverse=True)
                  if x["state"] == "STOPPED" and (x["stop"] or "")[:10] >= cutoff]
        body = [f"<h1>Drug chart <small>{stamp}</small></h1>",
                "<div class=dstrip>" + "".join(f"<span class='ds {s.replace(' ', '')}'><b>{n_state[s]}</b>{E(STATE_LABEL[s].split(' (')[0])}</span>"
                                               for s in STATE_ORDER if n_state[s])
                + f"<span class='ds today'><b>{sum(len(v) for v in events.values())}</b>doses recorded</span><span class=ds><b>{len(order)}</b>patients</span></div>",
                "<p><input id=q placeholder='Search drug, bed, room, diagnosis, nurse...' oninput='ap()' "
                "style='width:100%;padding:8px;border:1px solid var(--line);border-radius:6px;font-size:1em;background:var(--card);color:var(--ink)'></p>"
                "<p><label><input type=checkbox id=act onchange='ap()'> Hide stopped / finished orders</label></p>",
                "<details open><summary>On hold now</summary>"
                + table(["Where", "Drug", "Since", "By", "Note"], holds) + "</details>",
                "<details open><summary>Stopped in the last 3 days</summary>"
                + table(["Where", "Drug", "Stopped", "By", "Reason / note"], recent) + "</details>",
                "<details><summary>Drugs on the ward (active + on hold), by drug</summary><div class=scroll><table><tr><th>Drug</th><th>Patients</th><th>Where</th></tr>"
                + (summ or "<tr><td colspan=3 class=none>No active orders</td></tr>") + "</table></div></details>"]
        last = None
        for p in order:
            wl = " / ".join(x for x in (p["ward"], p["section"]) if x)
            if wl != last:
                body.append(f"<h3 class=ward>{E(wl)}</h3>")
                last = wl
            rows = []
            for x in sorted(drugs.get(p["code"], []), key=lambda x: (rank.get(x["state"], 9), x["start"] or "")):
                g = doses_of(p["code"], x)
                cells = "".join("<td class=day>" + "".join(
                    f"<span class='{e['outcome'].replace(' ', '') or 'GIVEN'}' title='{E(RES.get(e['outcome'], ''))} by {E(e['given_by'] or 'not recorded', quote=True)}'>{E(short_time(e['time']))}</span>"
                    for e in g if e["date"] == d_) + "</td>" for d_ in days)
                dose = " · ".join(b for b in (f"{x['dose']} {x['dose_units']}".strip(), x["frequency"], x["route"]) if b)
                st = x["state"]
                chart = (x["source"] or "") == "Drug Chart"
                who_line = (f"Stopped {x['stop'] or '?'} by <b>{E(x['stopped_by'] or 'not recorded')}</b>" if st == "STOPPED" else
                            f"Finished {E(x['stop'] or '?')}" if st == "COMPLETED" else
                            f"On hold since {E(x['hold_at'] or '?')} by <b>{E(x['hold_by'] or 'not recorded')}</b>" if st == "ON HOLD" else
                            f"Starts {E(x['start'] or '?')}" if st == "SCHEDULED" else
                            "Not current - no stop recorded (see reason in the Drugs tab)" if st == "OFF CHART" else "On the Drug Chart" if chart else f"Started {E(x['start'] or '?')}")
                ord_line = (f"First recorded {E(x['ordered'] or x['start'] or '?')}" if chart else
                            f"Ordered {E(x['ordered'] or x['start'] or '?')} by <b>{E(x['prescriber'] or 'not recorded')}</b>")
                _extra = x["hold_note"] if st == "ON HOLD" else x["stop_note"] if st == "STOPPED" else ""
                note = " · ".join(b for b in (x["instructions"], x["additional_instructions"], f"Reason: {x['reason']}" if x["reason"] else "",
                                              _extra if _extra and _extra not in (x["instructions"] or "") else "") if b)
                lastg = f"{E(x['last_given'])}<br><small>by {E(x['last_given_by'] or 'not recorded')}</small>" if x["last_given"] else "–"
                prn = "<span class='pill PRN'>PRN</span>" if x["as_needed"] else ""
                rows.append(f"<tr class='{st.replace(' ', '')}' data-status='{'STOPPED' if st in ('STOPPED', 'COMPLETED', 'OFF CHART') else 'ACTIVE'}'>"
                            f"<td><span class='pill {st.replace(' ', '')}'>{E(STATE_LABEL[st].split(' (')[0])}</span></td>"
                            f"<td><b>{E(x['name'])}</b> <small>{E((x['form'] + ' ' + x['strength']).strip())}</small>{prn}</td>"
                            f"<td>{E(dose)}</td><td class=note>{ord_line}<br>{who_line}"
                            + (f"<br><small>{E(note)}</small>" if note else "") + f"</td>{cells}<td>{len(g)}</td><td>{lastg}</td></tr>")
            th = "".join(f"<th>{dspan(d_, True)}</th>" for d_ in days)
            tbl = (f"<div class=scroll><table class=mar><tr><th>State</th><th>Drug</th><th>Dose · frequency · route</th><th>Who / when</th>{th}<th>Given</th><th>Last dose</th></tr>"
                   + "".join(rows) + "</table></div>") if rows else "<p class=none>No drug orders recorded</p>"
            sx = p["sex"]
            q = " ".join([p["code"], p["room"], p["bed"], p["primary_dx"] or "", wl] + [x["name"] + " " + (x["prescriber"] or "") + " " + (x["stopped_by"] or "") for x in drugs.get(p["code"], [])]
                         + [e["given_by"] or "" for e in events.get(p["code"], [])]).lower()
            body.append(f"<section class=pt data-q='{E(q, quote=True)}'><h2>{p['code']} <span class='badge {sx}'>{'Male' if sx == 'M' else 'Female' if sx == 'F' else sx}</span>"
                        f"<small>{E(p['room'])} · Bed {E(p['bed'])} · {p['age']}y · {E(p['primary_dx'] or '')}</small></h2>{tbl}</section>")
        body.append("<script>function ap(){var q=document.getElementById('q').value.toLowerCase(),a=document.getElementById('act').checked;"
                    "document.querySelectorAll('section.pt').forEach(s=>{s.style.display=(s.dataset.q.indexOf(q)>-1)?'':'none';"
                    "s.querySelectorAll('tr[data-status]').forEach(r=>r.style.display=(a&&r.dataset.status!='ACTIVE')?'none':'')})}</script>")
        extra = (".mar td.day{text-align:center;min-width:54px;background:var(--card)}.mar td.day span{display:block;background:var(--chip);border:1px solid var(--chipb);"
                 "border-radius:8px;margin:1px;padding:0 4px;font-size:.78em}.mar td.day span.HELD{background:#ffe9bf;border-color:#d98a00;color:#533600}"
                 ".mar td.day span.NOTGIVEN{background:#ffd9d4;border-color:#c0392b;color:#5a0f07}.mar tr.STOPPED td,.mar tr.COMPLETED td,.mar tr.OFFCHART td{color:var(--mut);background:var(--soft)}"
                 ".mar tr.ONHOLD td{background:rgba(217,138,0,.10)}.mar td.note{max-width:300px;font-size:.84em}"
                 "h1 small{font-size:.5em;color:var(--mut)}@media print{section.pt{break-inside:avoid}input,label{display:none!important}"
                 "details[open]{display:block!important}body{background:#fff}}")
        doc = (f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1,viewport-fit=cover'>"
               f"<title>Drug chart {stamp}</title>{THEME_INIT}<style>{CSS}{extra}</style>" + CAL_BAR + dualize_html("\n".join(body)))
        if "html" in formats:
            tgt = resolve_path(ddir / "DRUG_CHART.html")
            if tgt:
                tgt.write_text(doc, encoding="utf-8")
                made.append(str(tgt))
        if "pdf" in formats:
            pdf_ = make_pdf_from_html(doc, tagged(out / "pdf" / stamp) / "DRUG_CHART.pdf", landscape=True)
            if pdf_:
                made.append(str(pdf_))
    for m_ in made:
        print("Drug export:", m_)
    return made



# ------------------------------------------------- analysis export (jamovi) ----
import io

DATA_TABLES = ["patients", "diagnoses", "drugs", "administrations", "labs", "vitals", "observations", "orders",
               "events", "visits", "timeline", "files"]

JSON_COLS = {"meta_json", "raw_json", "raw_full_json", "files_json", "fields_json"}
# long free-text columns (can contain names): left out with --no-text
TEXT_COLS = {"diagnoses": {"comment"},
             "drugs": {"instructions", "additional_instructions", "comment", "stop_note", "hold_note", "reason"},
             "administrations": {"details", "note"}, "labs": {"notes"}, "orders": {"comment"},
             "events": {"details"}, "timeline": {"detail"}}

NUM_TWIN = {"labs": ("result", "result_num"), "vitals": ("value", "value_num"), "observations": ("value", "value_num")}

VITAL_NAMES = ["Temp", "Pulse", "RR", "Sys", "Dia", "SpO2", "Wt", "GCS", "Pain", "EWS"]


def _csv_bytes(cols, rows, encoding="utf-8-sig"):
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow(cols)
    for r in rows:
        w.writerow(["" if x is None else x for x in r])
    return buf.getvalue().encode(encoding)


def _numfmt(x):
    return "" if x is None else (int(x) if float(x).is_integer() else x)


def _col_type(cols, rows):
    """numeric / text, as jamovi would guess it (all non-empty values are numbers => numeric)."""
    out = {}
    for i, c in enumerate(cols):
        vals = [r[i] for r in rows if r[i] not in (None, "")]
        isnum = bool(vals) and all(re.fullmatch(r"-?\d+(\.\d+)?", str(v).strip()) for v in vals)
        out[c] = ("numeric" if isnum else "text", len(rows) - len(vals), len({str(v) for v in vals}))
    return out


def export_data(conn, sid, out, text=True, encoding="utf-8-sig"):
    """Flat CSV files for jamovi / R / SPSS, straight from the database (no server needed)."""
    row = conn.execute("SELECT fetched_at FROM snapshots WHERE id=?", (sid,)).fetchone()
    if not row:
        sys.exit(f"No snapshot {sid} in the database.")
    folder = tagged(Path(out) / "data" / f"snapshot_{sid}_{row[0][:10]}")
    made, book = [], []                    # book = data dictionary rows

    def write(name, cols, rows):
        save_file(folder / name, _csv_bytes(cols, rows, encoding))
        made.append(name)
        for c, (ty, miss, uniq) in _col_type(cols, rows).items():
            book.append([name, c, ty, len(rows), miss, uniq])

    cache = {}
    for t in DATA_TABLES:
        cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")') if r[1] not in JSON_COLS]
        if not text:
            cols = [c for c in cols if c not in TEXT_COLS.get(t, ())]
        rows = [list(r) for r in conn.execute(f'SELECT {",".join(chr(34) + c + chr(34) for c in cols)} FROM "{t}" '
                                              f'WHERE snapshot_id=?', (sid,))]
        cache[t] = (cols, rows)
        if t in NUM_TWIN and rows:
            src, new = NUM_TWIN[t]
            i = cols.index(src)
            if t == "observations" and not text:               # long free-text answers out, short coded ones stay
                for r in rows:
                    if len(str(r[i] or "")) > 60:
                        r[i] = ""
            fi = cols.index("flag") if t == "vitals" and "flag" in cols else None
            for r in rows:
                r.append("" if (fi is not None and r[fi]) else _numfmt(_num(r[i])))       # a flagged reading is never a number for analysis
            cols = cols + [new]
            if t == "labs":                                    # '<5' / '>200' results keep their sign here
                j = cols.index("result")
                cols.append("result_sign")
                for r in rows:
                    m = re.match(r"^\s*([<>≤≥])", str(r[j] or ""))
                    r.append(m[1] if m else "")
            cache[t] = (cols, rows)
        write(f"{t}.csv", cols, rows)

    # ---- one row per patient (the file to start with) ----
    pc, pr = cache["patients"]
    pidx = {c: i for i, c in enumerate(pc)}
    cnt = lambda t, where="": {r[0]: r[1] for r in conn.execute(
        f'SELECT code, COUNT(*) FROM "{t}" WHERE snapshot_id=? {where} GROUP BY code', (sid,))}
    n_dx, n_drug, n_act = cnt("diagnoses"), cnt("drugs"), cnt("drugs", "AND state='ACTIVE'")
    n_prn, n_lab, n_ab = cnt("drugs", "AND as_needed=1"), cnt("labs"), cnt("labs", "AND abnormal=1")
    n_dose, n_ord, n_file = cnt("administrations"), cnt("orders"), cnt("files")
    latest = {}                                               # code -> vital name -> number (latest)
    firstv = {}
    for code, tm, name, v in conn.execute("SELECT code, time, name, value FROM vitals WHERE snapshot_id=? AND COALESCE(flag,'')='' ORDER BY time", (sid,)):
        d = latest.setdefault(code, {})
        if name == "BP" and re.match(r"^\s*\d+\s*/\s*\d+", str(v)):
            a, b = re.findall(r"\d+", str(v))[:2]
            d["Sys"], d["Dia"] = float(a), float(b)
        elif _num(v) is not None:
            d[name] = _num(v)
    wcols = ["code", "ward", "section", "room", "bed", "sex", "age", "admitted", "admitted_et", "day", "primary_dx"]
    wcols = [c for c in wcols if c in pidx]
    extra = ["n_diagnoses", "n_drugs", "n_active_drugs", "n_prn_drugs", "n_doses_recorded", "n_labs", "n_abnormal_labs",
             "n_orders", "n_files"] + [f"last_{v.lower()}" for v in VITAL_NAMES]
    wrows = []
    for r in pr:
        code = r[pidx["code"]]
        vit = latest.get(code, {})
        wrows.append([r[pidx[c]] for c in wcols] +
                     [n_dx.get(code, 0), n_drug.get(code, 0), n_act.get(code, 0), n_prn.get(code, 0), n_dose.get(code, 0),
                      n_lab.get(code, 0), n_ab.get(code, 0), n_ord.get(code, 0), n_file.get(code, 0)] +
                     [_numfmt(vit.get(v)) for v in VITAL_NAMES])
    write("patients_analysis.csv", wcols + extra, wrows)

    # ---- vitals: one row per patient and time (repeated measures) ----
    vt = {}
    for code, tm, name, v in conn.execute("SELECT code, time, name, value FROM vitals WHERE snapshot_id=? AND COALESCE(flag,'')='' ORDER BY code, time", (sid,)):
        d = vt.setdefault((code, tm), {})
        if name == "BP" and re.match(r"^\s*\d+\s*/\s*\d+", str(v)):
            a, b = re.findall(r"\d+", str(v))[:2]
            d["Sys"], d["Dia"] = float(a), float(b)
        elif _num(v) is not None:
            d[name] = _num(v)
    write("vitals_wide.csv", ["code", "time", "time_et"] + VITAL_NAMES,
          [[c, t, eth_iso(t)] + [_numfmt(d.get(v)) for v in VITAL_NAMES] for (c, t), d in vt.items()])

    # ---- labs: latest numeric result of every test, one row per patient ----
    last, tests = {}, {}
    for code, dt, test, res in conn.execute("SELECT code, date, test, result FROM labs WHERE snapshot_id=? ORDER BY date", (sid,)):
        if test and _num(res) is not None:
            last.setdefault(code, {})[test] = _num(res)
            tests[test] = tests.get(test, 0) + 1
    tl = sorted(tests, key=lambda k: (-tests[k], k))
    write("labs_latest_wide.csv", ["code"] + tl, [[c] + [_numfmt(last[c].get(t)) for t in tl] for c in sorted(last)])

    # ---- data dictionary + short guide ----
    book.insert(0, ["file", "column", "type_guess", "rows", "missing", "distinct_values"])
    hdr, body = book[0], book[1:]
    save_file(folder / "data_dictionary.csv", _csv_bytes(hdr, body, encoding))
    guide = f"""Files for jamovi (snapshot {sid}, fetched {row[0]})
Open in jamovi: File > Open > Browse, choose any .csv here. Codes (Pt-001 ...) are the only patient identifier.

patients_analysis.csv   ONE ROW PER PATIENT - start here (age, sex, length of stay, counts, last vital signs)
vitals_wide.csv         one row per patient and time: Temp, Pulse, RR, Sys, Dia, SpO2, Wt, GCS (repeated measures)
labs_latest_wide.csv    one row per patient, latest numeric result of each test (join to patients_analysis on 'code')
labs.csv                one row per result (result_num = number, result_sign = < or > if the lab reported one)
drugs.csv, administrations.csv, diagnoses.csv, observations.csv, orders.csv, events.csv, visits.csv, timeline.csv, files.csv
                        the database tables, one row per item; 'code' links them to patients
data_dictionary.csv     every column: type guess, missing, distinct values

In jamovi: sex, ward, bed, drug names are Nominal; age, day, lab values are Continuous (check the little icon in Data).
Dates are text 'YYYY-MM-DD HH:MM'; the *_et columns are the same dates in the Ethiopian calendar.
To combine tables, join them on 'code' first, e.g. with the sql command:  sql "SELECT ... JOIN ... USING(snapshot_id, code)" --csv mine.csv
{'' if text else 'Long free-text columns were left out (--no-text).'}
"""
    save_file(folder / "README.txt", guide)
    print(f"Analysis data ({len(made) + 1} files) -> {folder}")
    return folder


# ------------------------------------------------------- views from the DB ----
def latest_snapshot(conn):
    r = conn.execute("SELECT snapshot_id FROM latest").fetchone()
    return r[0] if r else None


def load_snapshot(conn, sid):
    rows = conn.execute("SELECT code, meta_json, raw_json, files_json FROM patients WHERE snapshot_id=?", (sid,)).fetchall()
    out = []
    for r in rows:
        meta = json.loads(r[1])
        rec_ = load_json(conn, r[2])
        try:     # FIX: the summary (latest vitals, birth date, payment ...) was stored when the patient was DOWNLOADED, so old
                 # mistakes (raw birth date 'T00:00:00', score values as vitals) never went away. Recompute it from the stored record.
            if isinstance(rec_, dict):
                fresh = patient_meta(r[0], rec_, meta.get("ward", ""), (meta.get("room"), meta.get("bed"), meta.get("section", "")))
                fresh.pop("ward", None)
                meta.update(fresh)
        except Exception:
            pass
        if meta.get("admitted"):
            meta["day"] = admit_day(meta["admitted"])      # always counted from the computer's day today, not the download day
        rec = rec_
        if isinstance(rec, dict):
            rec.pop("_raw_complete", None)       # old databases: drop the duplicate archive copy; the archive lives in raw_full_json
        out.append((r[0], meta, rec, json.loads(r[3])))
    return out


def rel_prefix(target, start):
    return os.path.relpath(target, start).replace(os.sep, "/") + "/"


def patient_folder(root, meta):
    return root / safe(meta["ward"]) / (safe(meta["section"]) if meta["section"] else "") / safe(meta["room"])


def patient_stem(meta):
    """Name of the personal notes file (.md). Unchanged, so your 'MY NOTES' files keep being found."""
    name = safe(meta.get("name") or "Unknown_Patient")
    pid = safe(meta.get("patient_id") or meta.get("label") or "unknown")
    return f"{name}_{pid}"


def html_stem(meta):
    """Name of every patient HTML file and of the entries in the ward lists:  Name_Room_PatientNumber_ID
    PatientNumber = the patient ID from Bahmni; ID = the first 8 characters of the patient's unique Bahmni id."""
    def part(x, n):
        return re.sub(r"\s+", "_", safe(x))[:n].strip("_.") if str(x or "").strip() else ""
    parts = [part(meta.get("name") or "Unknown_Patient", 40), part(meta.get("room"), 20),
             part(meta.get("patient_id") or meta.get("label") or "unknown", 24), part(meta.get("uid"), 8)]
    return "_".join(x for x in parts if x)


def write_notes(root, pts):
    """Editable Markdown files. Text between the MY NOTES markers survives every update."""
    (root / "history").mkdir(parents=True, exist_ok=True)
    metas = []
    for code, meta, data, files in pts:
        folder = patient_folder(root, meta)
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / (patient_stem(meta) + ".md")
        old = sorted((p for p in root.rglob(f"*_{code}.md") if "history" not in p.parts),
                     key=lambda p: p.stat().st_mtime, reverse=True)
        notes = old_notes_block(old[0]) if old else DEFAULT_NOTES
        sect = " / " + meta["section"] if meta["section"] else ""
        text = dual_md(render_md(code, data, files, notes, rel_prefix(root.parent / "files", folder), meta["ward"] + sect, meta))
        if ON_EXISTS == "skip" and target.exists():
            pass                                   # leave the existing file exactly as it is
        elif ON_EXISTS == "version":
            save_file(target, text)                # new timestamped file, nothing moved or deleted
        else:                                      # overwrite: old copy goes to history/, your notes are carried over
            for p in old:
                shutil.copy(p, root / "history" / f"{code}_{datetime.now():%Y-%m-%d_%H%M%S}.md")
                if p != target:
                    p.unlink()
            target.write_text(text, encoding="utf-8")
        metas.append((meta, target))
    n = {s: sum(1 for m, _ in metas if m["sex"] == s) for s in "MF"}
    L = [f"# Patients ({today_local()})", "", f"{len(metas)} patients: Male {n['M']}, Female {n['F']}", ""]
    for ward in sorted({m["ward"] for m, _ in metas}, key=natkey):
        L += [f"## {ward}", ""]
        last = None
        for section, room in sorted({(m["section"], m["room"]) for m, _ in metas if m["ward"] == ward},
                                    key=lambda p: (natkey(p[0]), natkey(p[1]))):
            if section and section != last:
                L += [f"### {section}", ""]
                last = section
            L.append(f"#### {room}")
            for m, t in sorted(((m, t) for m, t in metas if m["ward"] == ward and m["room"] == room and m["section"] == section),
                               key=lambda x: natkey(x[0]["bed"])):
                sexw = {"M": "Male", "F": "Female"}.get(m["sex"], m["sex"])
                L.append(f"- Bed {m['bed']}: [{m['label']}]({quote(t.relative_to(root).as_posix())}) · {sexw} {m['age']}y · {m['primary']}"
                         + (f" · day {m['day']}" if m["day"] != "" else ""))
            L.append("")
    L.append("_De-identified. Keep this folder on an encrypted disk._")
    save_file(root / "INDEX.md", "\n".join(L) + "\n")


# ------------------------------------------------------------------ PDF ----
PDF_CSS = ("body{background:#fff!important;font-size:10pt}.scroll,.pane .scroll{overflow:visible!important;max-height:none!important}#fhdr{display:none!important}table{max-width:100%}tr{break-inside:avoid}"
           "input,button,.topbar{display:none!important}.pdfpt{break-before:page}h2,h3{break-after:avoid}"
           "h3.ptab{background:#eaf0f7;border-left:4px solid #14365d;padding:3px 8px;margin:14px 0 6px;color:#14365d}"
           ".mar{font-size:8.5pt}.mar td.note{max-width:220px}.warn{border:1px solid #d98a00;padding:4px 8px;background:#fff7e6}")

_PDF_WARNED = []


def find_browser():
    """A Chrome-family browser that can print to PDF without opening a window (env PDF_BROWSER wins)."""
    env = os.environ.get("PDF_BROWSER")
    if env and Path(env).exists():
        return env
    for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge",
              "microsoft-edge-stable", "msedge"):
        w = shutil.which(n)
        if w:
            return w
    roots = [os.environ.get(k, "") for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    fixed = [r + sub for r in roots if r for sub in (r"\Google\Chrome\Application\chrome.exe", r"\Microsoft\Edge\Application\msedge.exe",
                                                      r"\Chromium\Application\chrome.exe")]
    fixed += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    return next((f for f in fixed if Path(f).exists()), None)


def _run_browser(cmd, part, limit):
    """Run headless Chrome/Edge and stop it as soon as the PDF is written (it often never exits by itself)."""
    import subprocess
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}   # no pipes: a leftover child cannot block us
    if os.name == "nt":
        kw["creationflags"] = 0x00000200                        # CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    proc = subprocess.Popen(cmd, **kw)
    t0, last, size = time.time(), None, -1
    try:
        while time.time() - t0 < limit:
            if proc.poll() is not None:
                return "exited"
            if part.exists():
                sz = part.stat().st_size
                if sz > 0 and sz == size:                       # file stopped growing: PDF is done
                    return "written"
                size = sz
            time.sleep(1.0)
        return "timeout"
    finally:
        if proc.poll() is None:
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
                else:
                    import signal
                    os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass


def html_to_pdf(src, dst):
    """Print an HTML file to PDF. Chrome / Edge / Chromium first, WeasyPrint second. True if the PDF exists afterwards."""
    import tempfile
    src, dst = Path(src).resolve(), Path(dst).resolve()
    part = dst.with_name(dst.stem + ".part.pdf")
    why = []
    limit = int(os.environ.get("PDF_TIMEOUT", "120"))
    b = find_browser()
    if b:
        for mode in ("--headless=new", "--headless=old", "--headless"):      # newer Chrome / older Chrome / very old
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as prof:
                cmd = [b, mode, "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
                       "--disable-extensions", "--disable-background-networking", "--disable-sync",
                       "--run-all-compositor-stages-before-draw", "--virtual-time-budget=15000",
                       f"--user-data-dir={prof}", "--no-pdf-header-footer", "--print-to-pdf-no-header", f"--print-to-pdf={part}",
                       src.as_uri()]
                if hasattr(os, "geteuid") and os.geteuid() == 0:    # Chrome refuses to start as root without this
                    cmd.insert(2, "--no-sandbox")
                try:
                    part.unlink(missing_ok=True)
                    print(f"  printing {dst.name} with {Path(b).name} ({mode}) ...", flush=True)
                    res = _run_browser(cmd, part, limit)
                except OSError as e:
                    why.append(f"{Path(b).name}: {e}")
                    break
            if part.exists() and part.stat().st_size > 0:
                os.replace(part, dst)
                return True
            why.append(f"{Path(b).name} {mode}: {res}, no PDF")
    try:
        print(f"  printing {dst.name} with WeasyPrint ...", flush=True)
        from weasyprint import HTML
        HTML(filename=str(src)).write_pdf(str(part))
        os.replace(part, dst)
        return True
    except ImportError:
        why.append("WeasyPrint is not installed")
    except Exception as e:
        why.append(f"WeasyPrint: {str(e)[:120]}")
    if not _PDF_WARNED:
        _PDF_WARNED.append(1)
        print("  PDF not made (" + "; ".join(why) + ").\n"
              "  Fix: install Google Chrome, Microsoft Edge or Chromium (found automatically), or  pip install weasyprint .\n"
              "  Meanwhile: open the .html page in your browser, press Ctrl+P and choose 'Save as PDF'.")
    return False


def print_ready(doc, landscape=True):
    """The page as it should look on paper: every <details> open, the chosen calendar, A4 page size."""
    doc = re.sub(r"<details\b(?![^>]*\bopen\b)", "<details open", doc, flags=re.I)
    if PDF_CALENDAR == "eth":
        doc = re.sub(r"<span class=dt data-g='[^']*' data-e='([^']*)'>[^<]*</span>", r"\1", doc)
    css = "@page{size:A4 %s;margin:10mm}" % ("landscape" if landscape else "portrait") + PDF_CSS
    i = doc.find("</style>")
    return doc if i < 0 else doc[:i + 8] + f"<style>{css}</style>" + doc[i + 8:]


def make_pdf_from_html(doc, dst, landscape=True):
    """Write the PDF to dst (honours --on-exists). Returns the path, or None if skipped / no PDF engine."""
    dst = resolve_path(dst)
    if dst is None:
        return None
    tmp = dst.parent / f".print_{dst.stem}.html"          # next to the PDF so image paths (files/...) still work
    tmp.write_text(print_ready(doc, landscape), encoding="utf-8")
    try:
        ok = html_to_pdf(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)
    return dst if ok else None


def pdf_page(title, body):
    """A plain page for paper: no top bar, no scripts."""
    return (f"<!doctype html><html><head><meta charset=utf-8><title>{E(title)}</title><style>{CSS}</style></head>"
            f"<body>{dualize_html(body)}</body></html>")


def export_round_pdf(pts, out, stamp):
    """ROUND_SHEET.pdf: a summary page, then one page-break per patient (ward -> side -> room -> bed)."""
    global HIDE_IDENTITY, PDF_MODE
    pdir = tagged(out / "pdf" / stamp)
    saved_links = dict(CHART_LINKS)
    CHART_LINKS.clear()                                    # the links re-identify patients: never in a shared file
    HIDE_IDENTITY, PDF_MODE = not PDF_IDENTITY, True
    try:
        items = [(meta, render_patient(code, data, files, rel_prefix(out / "files", pdir), meta)) for code, meta, data, files in pts]
    finally:
        HIDE_IDENTITY, PDF_MODE = False, False
        CHART_LINKS.update(saved_links)
    items.sort(key=lambda t: (natkey(t[0]["ward"]), natkey(t[0]["section"]), natkey(t[0]["room"]), natkey(t[0]["bed"])))
    rows = [[E(m["ward"] + (" / " + m["section"] if m["section"] else "")), E(m["room"]), E(m["bed"]), m["label"],
             f"{m['sex']} {m['age']}y", E(str(m.get("day", ""))), E(str(m.get("primary") or "")), str(m["drugs"])] for m, _ in items]
    cover = (f"<h1>Ward round sheet <small>{stamp}</small></h1>"
             + table(["Ward / side", "Room", "Bed", "Code", "Sex / age", "Day", "Main diagnosis", "Active drugs"], rows)
             + "<p class=warn>Patients are identified by code, ward, room and bed. Free-text notes can still contain names: "
               "check before sharing outside the ward.</p>")
    body = cover + "".join(f"<section class=pdfpt>{b}</section>" for _, b in items)
    made = make_pdf_from_html(pdf_page("Ward round sheet", body), pdir / "ROUND_SHEET.pdf", landscape=True)
    return [str(made)] if made else []


# ====================================================================================
#  WARD DRUGS: every ward + the whole hospital, drugs grouped by pharmacological class (else A-Z), filter by dates / disease
# ====================================================================================
UNCLASSIFIED = "Unclassified (A-Z)"
DRUG_CLASS_TABLE = [   # (class, comma-separated generic names). First match wins, so specific classes come first. Edit drug_classes.csv to change.
    ("Antibiotics - penicillins", "amoxicillin,ampicillin,penicillin,benzathine,cloxacillin,flucloxacillin,piperacillin,augmentin,amoxiclav"),
    ("Antibiotics - cephalosporins", "ceftriaxone,cefazolin,cefuroxime,cefotaxime,ceftazidime,cefixime,cefepime,cephalexin,cefalexin,cefoperazone"),
    ("Antibiotics - carbapenems", "meropenem,imipenem,ertapenem"),
    ("Antibiotics - macrolides", "azithromycin,erythromycin,clarithromycin"),
    ("Antibiotics - fluoroquinolones", "ciprofloxacin,levofloxacin,ofloxacin,moxifloxacin,norfloxacin"),
    ("Antibiotics - aminoglycosides", "gentamicin,gentamycin,amikacin,streptomycin,tobramycin"),
    ("Antibiotics - others", "metronidazole,vancomycin,clindamycin,doxycycline,tetracycline,cotrimoxazole,co-trimoxazole,sulfamethoxazole,trimethoprim,nitrofurantoin,chloramphenicol,linezolid,colistin,teicoplanin,tigecycline"),
    ("Anti-TB", "rifampicin,rifampin,isoniazid,pyrazinamide,ethambutol,rhze,rhz,rifabutin,bedaquiline,delamanid"),
    ("Antiretrovirals", "tenofovir,lamivudine,dolutegravir,efavirenz,zidovudine,abacavir,nevirapine,lopinavir,ritonavir,atazanavir,tdf,3tc,dtg"),
    ("Antifungals", "fluconazole,amphotericin,nystatin,clotrimazole,ketoconazole,itraconazole,voriconazole,griseofulvin,terbinafine,caspofungin"),
    ("Antivirals", "acyclovir,aciclovir,oseltamivir,valganciclovir,ganciclovir"),
    ("Antimalarials", "artemether,lumefantrine,artesunate,quinine,chloroquine,primaquine,coartem,amodiaquine,sulfadoxine"),
    ("Anthelmintics / antiparasitic", "albendazole,mebendazole,praziquantel,ivermectin,tinidazole,secnidazole"),
    ("Diuretics", "furosemide,frusemide,spironolactone,hydrochlorothiazide,hctz,torsemide,torasemide,bumetanide,indapamide,acetazolamide,mannitol,chlorthalidone,amiloride"),
    ("ACE inhibitors / ARBs", "enalapril,lisinopril,captopril,ramipril,perindopril,losartan,valsartan,candesartan,telmisartan,irbesartan,sacubitril"),
    ("Beta blockers", "atenolol,bisoprolol,carvedilol,metoprolol,propranolol,nebivolol,labetalol,sotalol"),
    ("Calcium channel blockers", "amlodipine,nifedipine,diltiazem,verapamil,felodipine,nicardipine"),
    ("Other antihypertensives / vasodilators", "hydralazine,methyldopa,clonidine,prazosin,doxazosin,minoxidil,nitroprusside"),
    ("Nitrates / antianginals", "isosorbide,nitroglycerin,glyceryl,gtn,nicorandil,ranolazine,trimetazidine"),
    ("Antiplatelets", "aspirin,clopidogrel,ticagrelor,prasugrel,dipyridamole,cilostazol"),
    ("Anticoagulants", "heparin,enoxaparin,warfarin,rivaroxaban,apixaban,dabigatran,fondaparinux,dalteparin,tinzaparin"),
    ("Lipid-lowering (statins etc.)", "atorvastatin,simvastatin,rosuvastatin,pravastatin,lovastatin,fenofibrate,gemfibrozil,ezetimibe"),
    ("Antiarrhythmics / cardiac glycosides", "amiodarone,digoxin,procainamide,flecainide,adenosine,ivabradine"),
    ("Inotropes / vasopressors", "dopamine,dobutamine,norepinephrine,noradrenaline,epinephrine,adrenaline,vasopressin,milrinone,phenylephrine"),
    ("Insulins", "insulin,glargine,detemir,aspart,lispro,nph,mixtard,actrapid,lantus,humulin"),
    ("Oral antidiabetics", "metformin,glibenclamide,glyburide,gliclazide,glimepiride,glipizide,pioglitazone,sitagliptin,vildagliptin,linagliptin,dapagliflozin,empagliflozin,canagliflozin,acarbose,glucophage"),
    ("Corticosteroids", "prednisolone,prednisone,dexamethasone,hydrocortisone,methylprednisolone,betamethasone,fludrocortisone,triamcinolone,budesonide"),
    ("Thyroid / endocrine", "levothyroxine,thyroxine,carbimazole,propylthiouracil,methimazole,cabergoline,bromocriptine,desmopressin,octreotide"),
    ("Proton pump inhibitors / antacids", "omeprazole,pantoprazole,esomeprazole,lansoprazole,rabeprazole,antacid,magnesium trisilicate,aluminium hydroxide,sucralfate,simethicone"),
    ("H2 blockers", "ranitidine,famotidine,cimetidine"),
    ("Antiemetics / prokinetics", "ondansetron,metoclopramide,promethazine,domperidone,granisetron,prochlorperazine,cyclizine,dimenhydrinate"),
    ("Laxatives / bowel", "lactulose,bisacodyl,senna,polyethylene,macrogol,glycerin,docusate,sodium picosulfate,mesalazine,sulfasalazine,loperamide,hyoscine,butylscopolamine,buscopan,rifaximin"),
    ("Fluids and electrolytes", "normal saline,saline,sodium chloride,nacl,ringer,lactated,dextrose,glucose,potassium chloride,kcl,sodium bicarbonate,bicarbonate,magnesium sulfate,magnesium sulphate,calcium gluconate,calcium chloride,water for injection,albumin,plasma,ors,oral rehydration,hartmann,mannitol 20,dns,half strength,potassium phosphate"),
    ("Vitamins / minerals / haematinics", "vitamin,folic,folate,thiamine,pyridoxine,cyanocobalamin,b12,b-complex,b complex,multivitamin,ferrous,iron,ascorbic,zinc,calcium carbonate,calcium,phytomenadione,phytonadione,vitamin k,cholecalciferol,ergocalciferol,retinol,erythropoietin,epoetin"),
    ("Analgesics (non-opioid) / NSAIDs", "paracetamol,acetaminophen,ibuprofen,diclofenac,naproxen,indomethacin,ketorolac,celecoxib,meloxicam,piroxicam"),
    ("Opioids", "morphine,tramadol,pethidine,meperidine,codeine,fentanyl,oxycodone,buprenorphine,methadone,nalbuphine,tapentadol"),
    ("Anticonvulsants", "phenytoin,carbamazepine,valproate,valproic,levetiracetam,phenobarbital,phenobarbitone,lamotrigine,topiramate,gabapentin,pregabalin,oxcarbazepine,epanutin"),
    ("Sedatives / hypnotics / anxiolytics", "diazepam,midazolam,lorazepam,clonazepam,alprazolam,zolpidem,bromazepam,chlordiazepoxide,propofol,ketamine,thiopental,etomidate,dexmedetomidine"),
    ("Antipsychotics", "haloperidol,risperidone,olanzapine,chlorpromazine,quetiapine,aripiprazole,clozapine,fluphenazine,flupentixol,lithium"),
    ("Antidepressants", "amitriptyline,fluoxetine,sertraline,citalopram,escitalopram,imipramine,paroxetine,mirtazapine,venlafaxine,fluvoxamine,clomipramine"),
    ("Bronchodilators / respiratory", "salbutamol,albuterol,ipratropium,aminophylline,theophylline,formoterol,salmeterol,tiotropium,terbutaline,beclomethasone,fluticasone,montelukast,acetylcysteine,bromhexine,ambroxol,guaifenesin,dextromethorphan"),
    ("Antihistamines / allergy", "chlorpheniramine,cetirizine,loratadine,diphenhydramine,hydroxyzine,fexofenadine,desloratadine,levocetirizine"),
    ("Antispasmodics / muscle relaxants", "baclofen,tizanidine,orphenadrine,methocarbamol,cyclobenzaprine,dantrolene,neostigmine,pyridostigmine,atropine,glycopyrrolate"),
    ("Oxytocics / haemostatics / obstetric", "oxytocin,misoprostol,methylergometrine,ergometrine,carbetocin,tranexamic,anti-d,magnesium"),
    ("Antigout / bone / rheumatology", "allopurinol,colchicine,febuxostat,alendronate,methotrexate,hydroxychloroquine,azathioprine,cyclophosphamide,mycophenolate,tacrolimus,cyclosporine,leflunomide"),
    ("Urological / renal", "tamsulosin,finasteride,oxybutynin,sevelamer,calcitriol,alfacalcidol,sodium polystyrene,kayexalate,calcium acetate,tolterodine,solifenacin"),
    ("Antidotes / reversal", "naloxone,flumazenil,atropine sulfate,pralidoxime,n-acetylcysteine,activated charcoal,charcoal,protamine,vitamin k1,antivenom,glucagon,sugammadex"),
    ("Local anaesthetics / topical", "lignocaine,bupivacaine,lidocaine,silver sulfadiazine,povidone,chlorhexidine,gentian,calamine,hydrocortisone cream,mupirocin,fusidic,benzoyl,permethrin,benzyl benzoate,petroleum,zinc oxide,tetracaine,proparacaine"),
    ("Eye / ear preparations", "tetracycline eye,chloramphenicol eye,timolol,latanoprost,pilocarpine,tropicamide,ciprofloxacin ear,ear drops,eye drops"),
    ("Chemotherapy / oncology", "cisplatin,carboplatin,paclitaxel,docetaxel,doxorubicin,vincristine,etoposide,fluorouracil,5-fu,gemcitabine,tamoxifen,letrozole,anastrozole,imatinib,rituximab,bleomycin,cytarabine,hydroxyurea,mercaptopurine,leucovorin"),
]
_FORM_WORDS = {"tablet", "tablets", "tab", "tabs", "capsule", "capsules", "cap", "caps", "injection", "inj", "syrup", "suspension", "susp",
               "drops", "cream", "ointment", "infusion", "solution", "sol", "sachet", "vial", "ampoule", "amp", "iv", "im", "po", "oral",
               "gel", "inhaler", "spray", "powder", "patch", "suppository", "supp", "ophthalmic", "topical", "sc", "sl", "bolus", "stat"}


def drug_base(name):
    """'Ceftriaxone 1 g injection' -> 'Ceftriaxone' (the drug without strength / form), original spelling kept."""
    words, out = str(name or "").replace(",", " ").split(), []
    for w in words:
        t = w.strip("().;:").lower()
        if out and (any(ch.isdigit() for ch in t) or t in _FORM_WORDS):
            break
        if not out and (not t or t in _FORM_WORDS):
            continue
        out.append(w.strip(";:"))
    base = " ".join(out).strip(" +-/") or str(name or "?").strip()
    return base[:1].upper() + base[1:]


def load_drug_classes(out):
    """[(compiled word-regex, class)]: drug_classes.csv in the output folder (edit it; delete to reset) else the built-in table."""
    f = Path(out) / "drug_classes.csv"
    if not f.exists():
        try:
            with open(f, "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh)
                w.writerow(["drug word (lower case)", "class"])
                for cls, words in DRUG_CLASS_TABLE:
                    for x in words.split(","):
                        w.writerow([x.strip(), cls])
        except OSError:
            pass
    pairs = []
    try:
        with open(f, newline="", encoding="utf-8-sig") as fh:
            rd = csv.reader(fh)
            next(rd, None)
            pairs = [(r[0].strip().lower(), r[1].strip()) for r in rd if len(r) > 1 and r[0].strip() and r[1].strip()]
    except OSError:
        pass
    if not pairs:
        pairs = [(x.strip(), cls) for cls, words in DRUG_CLASS_TABLE for x in words.split(",")]
    return [(re.compile(r"(?<![a-z])" + re.escape(wd)), cls) for wd, cls in pairs]


def classify_drug(name, rules):
    low = str(name or "").lower()
    for rx, cls in rules:
        if rx.search(low):
            return cls
    return UNCLASSIFIED


def ward_drug_data(conn, sid, out):
    """Newest record of every patient up to this snapshot (people no longer on the list keep their last known ward)."""
    rules = load_drug_classes(out)
    stamp_of = {r[0]: r[1][:10] for r in conn.execute("SELECT id, fetched_at FROM snapshots")}
    latest = {}
    for s_, code, pid in conn.execute("SELECT p.snapshot_id, p.code, p.patient_id FROM patients p JOIN snapshots s ON s.id=p.snapshot_id "
                                      "WHERE p.snapshot_id<=? AND (s.complete=1 OR s.id=?) ORDER BY p.snapshot_id", (sid, sid)):
        latest[pid or f"code:{code}"] = (s_, code)
    pts, rx = [], []
    for s_, code in sorted(latest.values()):
        r = conn.execute("SELECT name, ward, section, room, bed, sex, age, admitted, primary_dx FROM patients WHERE snapshot_id=? AND code=?", (s_, code)).fetchone()
        if not r:
            continue
        dx, dxd = [], []
        rows_dx = [(str(q[0] or "").strip(), str(q[1] or "")[:10]) for q in conn.execute(
            "SELECT diagnosis, date FROM diagnoses WHERE snapshot_id=? AND code=? AND UPPER(COALESCE(certainty,'')) NOT LIKE '%RULED%' "
            "AND UPPER(COALESCE(status,'')) NOT LIKE '%RULED%'", (s_, code))]
        dmap = {}
        for n_, d_ in rows_dx:                       # first day a disease was diagnosed
            if n_ and d_ and (n_.lower() not in dmap or d_ < dmap[n_.lower()]):
                dmap[n_.lower()] = d_
        for x in [r[8]] + [n_ for n_, _d in rows_dx]:
            x = str(x or "").strip()
            if x and x.lower() not in {y.lower() for y in dx}:
                dx.append(x)
                dxd.append(dmap.get(x.lower(), ""))
        i = len(pts)
        pts.append({"c": code, "n": r[0] or "", "w": r[1] or "(no ward)", "r": r[3] or "", "b": r[4] or "", "sx": r[5] or "", "ag": r[6] if r[6] is not None else "",
                    "adm": r[7] or "", "old": s_ != sid, "dx": dx, "dxd": dxd})
        seen = stamp_of.get(s_, "")
        for d_ in conn.execute("SELECT name, form, strength, dose, dose_units, route, frequency, as_needed, start, stop, planned_end, ordered, state, status, "
                               "prescriber, last_given FROM drugs WHERE snapshot_id=? AND code=?", (s_, code)):
            nm = str(d_[0] or "").strip()
            if not nm:
                continue
            state = d_[12] or ("ACTIVE" if d_[13] == "ACTIVE" else "STOPPED")
            s0 = str(d_[8] or d_[11] or "")[:10]
            e0 = str(d_[9] or d_[10] or "")[:10]
            if not e0:
                e0 = max(seen, s0) if state == "ACTIVE" else (str(d_[15] or "")[:10] or s0)
            base = drug_base(nm)
            rx.append({"p": i, "g": base, "k": classify_drug(base + " " + nm, rules), "nm": nm, "st": str(d_[2] or ""),
                       "ds": f"{d_[3] or ''} {d_[4] or ''}".strip(), "rt": str(d_[5] or ""), "fq": str(d_[6] or ""), "prn": 1 if d_[7] else 0,
                       "s": s0, "e": e0, "state": str(state), "by": str(d_[14] or "")})
    return {"pts": pts, "rx": rx}


def html_dir_for(out, stamp):
    """Folder of the patient pages for this day (so ward-drug rows can link to them)."""
    cands = sorted(p for p in (Path(out) / "html").glob(stamp + "*") if p.is_dir() and (p / "ALL_PATIENTS.html").exists())
    pref = tagged(Path(out) / "html" / stamp)
    return pref if pref in cands else (cands[-1] if cands else None)


WARD_JS = r"""(function(){
var D=JSON.parse(document.getElementById('wdata').textContent),pts=D.pts,rx=D.rx,root=document.getElementById('wd');
var ET=['Meskerem','Tikimt','Hidar','Tahsas','Tir','Yekatit','Megabit','Miazia','Ginbot','Sene','Hamle','Nehase','Pagume'],
 GR=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
function jdn(y,m,d){return Math.floor(Date.UTC(y,m-1,d)/864e5)+2440588}
function g2e(y,m,d){var q=jdn(y,m,d)-1723856,r=((q%1461)+1461)%1461,n=r%365+365*Math.floor(r/1460);return[4*Math.floor(q/1461)+Math.floor(r/365)-Math.floor(r/1460),Math.floor(n/30)+1,n%30+1]}
function e2g(y,m,d){var j=1723856+365*y+Math.floor(y/4)+30*(m-1)+d-1;return new Date((j-2440588)*864e5).toISOString().slice(0,10)}
function esc(x){return String(x==null?'':x).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function ec(s){if(!s)return '';var p=s.split('-').map(Number),e=g2e(p[0],p[1],p[2]);return e[2]+' '+ET[e[1]-1]+' '+e[0]}
function fmt(s){return s?esc(s)+' <small>('+ec(s)+' EC)</small>':'-'}
var S={ward:'',from:'',to:'',mode:'any',dis:'',state:'',q:'',old:true,view:'class',sort:'az',open:{}};
function loc(d){return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2)}
function addd(d,k){var x=new Date(d.getFullYear(),d.getMonth(),d.getDate()+k);return x}
function calE(){return (window.CAL||'E')=='E'}
function show(s){return !s?'':(calE()?ec(s):s)}
function quick(q){var n=new Date(),t=loc(n);
  if(q=='all')return['',''];if(q=='today')return[t,t];
  if(q=='month'){if(calE()){var e=g2e(n.getFullYear(),n.getMonth()+1,n.getDate()),ld=e[1]==13?(e[0]%4==3?6:5):30;return[e2g(e[0],e[1],1),e2g(e[0],e[1],ld)]}
    return[loc(new Date(n.getFullYear(),n.getMonth(),1)),loc(new Date(n.getFullYear(),n.getMonth()+1,0))]}
  return[loc(addd(n,-(+q-1))),t]}
function picker(w){var v=S[w],lab=w=='from'?'From':'To';
  if(!calE())return '<label class=dp>'+lab+' <input type=date id=wf'+w+' value="'+v+'"></label>';
  var p=v?g2e.apply(null,v.split('-').map(Number)):[0,0,0],ny=g2e.apply(null,loc(new Date()).split('-').map(Number))[0],ys=[],y,i;
  for(y=ny-4;y<=ny+1;y++)ys.push(y);if(p[0]&&ys.indexOf(p[0])<0){ys.push(p[0]);ys.sort()}
  return '<span class="ecs dp" data-for='+w+'><b>'+lab+'</b> <select data-e='+w+'d><option value="">Day</option>'+Array.apply(null,Array(30)).map(function(_,i){return '<option'+(p[2]==i+1?' selected':'')+'>'+(i+1)+'</option>'}).join('')+'</select>'+
    '<select data-e='+w+'m><option value="">Month</option>'+ET.map(function(m,i){return '<option value='+(i+1)+(p[1]==i+1?' selected':'')+'>'+m+'</option>'}).join('')+'</select>'+
    '<select data-e='+w+'y><option value="">Year</option>'+ys.map(function(y){return '<option'+(p[0]==y?' selected':'')+'>'+y+'</option>'}).join('')+'</select></span>'}
function qbtns(){var list=[['all','All dates'],['today','Today'],['7','7 days'],['14','14 days'],['30','30 days'],['month','This month']];
  return '<div class=wq>'+list.map(function(x){var r=quick(x[0]),on=(r[0]==S.from&&r[1]==S.to);return '<button type=button data-q='+x[0]+(on?' class=on':'')+'>'+x[1]+'</button>'}).join('')+'</div>'}
var wards=[];pts.forEach(function(p){if(wards.indexOf(p.w)<0)wards.push(p.w)});
wards.sort(function(a,b){return a.localeCompare(b,undefined,{numeric:true})});
function inRange(r){if(!S.from&&!S.to)return true;
  if(!r.s)return true;var f=S.from||'0000-00-00',t=S.to||'9999-99-99';
  return S.mode=='start'?(r.s>=f&&r.s<=t):(r.s<=t&&(r.e||r.s)>=f)}
function pass(r,skipWard){var p=pts[r.p];
  if(!skipWard&&S.ward&&p.w!=S.ward)return false;
  if(!S.old&&p.old)return false;
  if(S.dis&&p.dx.map(function(x){return x.toLowerCase()}).indexOf(S.dis.toLowerCase())<0)return false;
  if(S.state&&r.state!=S.state)return false;
  if(S.q&&(r.nm+' '+r.g+' '+r.k).toLowerCase().indexOf(S.q.toLowerCase())<0)return false;
  return inRange(r)}
function rows(skipWard){return rx.filter(function(r){return pass(r,skipWard)})}
function uniq(a){return a.filter(function(x,i){return a.indexOf(x)==i})}
function group(R,key){var m={};R.forEach(function(r){var k=key(r);(m[k]=m[k]||[]).push(r)});return m}
function cnt(R){return uniq(R.map(function(r){return r.p})).length}
function cmp(a,b){return a.localeCompare(b,undefined,{sensitivity:'base'})}
function link(p){return D.link?'<a href="'+esc(D.link)+'#'+encodeURIComponent(p.c)+'" target="_blank">'+esc(p.c)+'</a>':esc(p.c)}
function drugBlock(g,R){var id='d'+(g+'|'+R[0].k).replace(/[^a-z0-9]/gi,'_'),P=cnt(R),open=S.open[id],wd='';
  if(!S.ward){var bw=group(R,function(r){return pts[r.p].w});wd=Object.keys(bw).sort(cmp).map(function(w){return '<span class=wc>'+esc(w)+' '+cnt(bw[w])+'</span>'}).join('')}
  var h='<div class=wdrug><div class=wdh data-o="'+id+'"><b>'+esc(g)+'</b> <span class=wn>'+P+' patient'+(P==1?'':'s')+' · '+R.length+' prescription'+(R.length==1?'':'s')+'</span>'+wd+'</div>';
  if(open){h+='<table class=wt><tr><th>Patient</th><th>Ward / bed</th><th>Disease</th><th>Prescription</th><th>From – to</th><th>State</th></tr>';
    R.slice().sort(function(a,b){return cmp(pts[a.p].c,pts[b.p].c)||cmp(a.s,b.s)}).forEach(function(r){var p=pts[r.p];
      h+='<tr><td>'+link(p)+'<br><small>'+esc(p.n)+'</small></td><td>'+esc(p.w)+'<br><small>'+esc(p.r)+(p.b?' · bed '+esc(p.b):'')+'</small></td><td>'+esc(p.dx.join('; '))+'</td><td>'+esc(r.nm)+'<br><small>'+esc([r.ds,r.rt,r.fq,r.prn?'PRN':''].filter(Boolean).join(' · '))+'</small></td><td>'+fmt(r.s)+'<br>'+fmt(r.e)+'</td><td>'+esc(r.state)+'</td></tr>'});
    h+='</table>'}
  return h+'</div>'}
function render(){
  var R=rows(),allw=rows(true),h='';
  var byw=group(allw,function(r){return pts[r.p].w});
  h+='<div class=wtabs><button data-w="" class="'+(!S.ward?'on':'')+'">Whole hospital <small>'+cnt(allw)+'</small></button>'+wards.map(function(w){return '<button data-w="'+esc(w)+'" class="'+(S.ward==w?'on':'')+'">'+esc(w)+' <small>'+(byw[w]?cnt(byw[w]):0)+'</small></button>'}).join('')+'</div>';
  var dis={};pts.forEach(function(p){if(S.ward&&p.w!=S.ward)return;p.dx.forEach(function(x){var k=x.toLowerCase();dis[k]=dis[k]||{n:x,c:0};dis[k].c++})});
  h+='<details class=wfd'+((S.from||S.to||S.dis||S.state||S.q||innerWidth>700)?' open':'')+'><summary><b>Filters</b> <span class=wn>dates · disease · drug state · search</span></summary><div class=wf>'+picker('from')+' '+picker('to')+qbtns()+'<small class=wn>'+(calE()?'Ethiopian':'Gregorian')+' calendar - change it with the Dates button at the top</small>'+
    '<label>Disease <select id=wdis><option value="">All diseases</option>'+Object.keys(dis).sort(function(a,b){return cmp(dis[a].n,dis[b].n)}).map(function(k){return '<option value="'+esc(dis[k].n)+'"'+(S.dis.toLowerCase()==k?' selected':'')+'>'+esc(dis[k].n)+' ('+dis[k].c+')</option>'}).join('')+'</select></label> '+
    '<label>Drug is <select id=wstate><option value="">any state</option>'+D.states.map(function(x){return '<option value="'+esc(x[0])+'"'+(S.state==x[0]?' selected':'')+'>'+esc(x[1])+'</option>'}).join('')+'</select></label> '+
    '<label>Count a drug when <select id=wmode><option value=any'+(S.mode=='any'?' selected':'')+'>it was on the chart in the dates</option><option value=start'+(S.mode=='start'?' selected':'')+'>it was started in the dates</option></select></label> '+
    '<input id=wq placeholder="Search drug / class" value="'+esc(S.q)+'"> <label><input type=checkbox id=wold'+(S.old?' checked':'')+'> include patients from earlier downloads</label></div></details>';
  var P=cnt(R),G=uniq(R.map(function(r){return r.g.toLowerCase()})).length;
  h+='<div class=wsum><b>'+P+'</b> patients · <b>'+G+'</b> different drugs · <b>'+R.length+'</b> prescriptions'+((S.from||S.to)?' · '+esc(S.from?show(S.from):'start')+' → '+esc(S.to?show(S.to):'today'):'')+
    ' <button id=wcsv>Download CSV</button></div>';
  h+='<div class=wtabs><button data-v=class class="'+(S.view=='class'?'on':'')+'">By pharmacological class</button><button data-v=az class="'+(S.view=='az'?'on':'')+'">All drugs A–Z</button><button data-v=dis class="'+(S.view=='dis'?'on':'')+'">By disease</button>'+
    (S.view!='dis'?' <button data-s=az class="'+(S.sort=='az'?'on':'')+'">sort A–Z</button><button data-s=n class="'+(S.sort=='n'?'on':'')+'">sort by patients</button>':'')+'</div>';
  if(!R.length)h+='<p class=none>No prescriptions match these filters.</p>';
  else if(S.view=='class'){var byc=group(R,function(r){return r.k}),ks=Object.keys(byc).sort(function(a,b){return (a.indexOf('Unclassified')==0)-(b.indexOf('Unclassified')==0)||cmp(a,b)});
    ks.forEach(function(k){var byg=group(byc[k],function(r){return r.g.toLowerCase()}),gs=Object.keys(byg);
      gs.sort(function(a,b){return S.sort=='n'?cnt(byg[b])-cnt(byg[a])||cmp(a,b):cmp(a,b)});
      h+='<details class=wcls open><summary><b>'+esc(k)+'</b> <span class=wn>'+gs.length+' drug'+(gs.length==1?'':'s')+' · '+cnt(byc[k])+' patient'+(cnt(byc[k])==1?'':'s')+'</span></summary>'+gs.map(function(g){return drugBlock(byg[g][0].g,byg[g])}).join('')+'</details>'})}
  else if(S.view=='az'){var bg=group(R,function(r){return r.g.toLowerCase()}),gk=Object.keys(bg).sort(function(a,b){return S.sort=='n'?cnt(bg[b])-cnt(bg[a])||cmp(a,b):cmp(a,b)});
    h+=gk.map(function(g){return drugBlock(bg[g][0].g,bg[g])}).join('')}
  else{var bd={};R.forEach(function(r){pts[r.p].dx.forEach(function(x){var k=x.toLowerCase();(bd[k]=bd[k]||{n:x,r:[]}).r.push(r)})});
    var dk=Object.keys(bd).sort(function(a,b){return cnt(bd[b].r)-cnt(bd[a].r)||cmp(a,b)});
    h+='<table class=wt><tr><th>Disease</th><th>Patients on drugs</th><th>Different drugs</th><th>Drugs used (patients)</th></tr>'+dk.map(function(k){var x=bd[k],bg2=group(x.r,function(r){return r.g.toLowerCase()}),top=Object.keys(bg2).sort(function(a,b){return cnt(bg2[b])-cnt(bg2[a])||cmp(a,b)});
      return '<tr><td><a href="#" data-dis="'+esc(x.n)+'">'+esc(x.n)+'</a></td><td>'+cnt(x.r)+'</td><td>'+top.length+'</td><td>'+top.map(function(g){return esc(bg2[g][0].g)+' ('+cnt(bg2[g])+')'}).join(', ')+'</td></tr>'}).join('')+'</table>'}
  root.innerHTML=h}
function ecs_unused(){['from','to'].forEach(function(w){var s=root.querySelector('.ecs[data-for='+w+']');if(!s)return;var v=S[w];
  var p=v?g2e.apply(null,v.split('-').map(Number)):[0,0,0];
  s.innerHTML='<select data-e="'+w+'d">'+Array.apply(null,Array(30)).map(function(_,i){return '<option'+(p[2]==i+1?' selected':'')+'>'+(i+1)+'</option>'}).join('')+'</select><select data-e="'+w+'m">'+ET.map(function(m,i){return '<option value='+(i+1)+(p[1]==i+1?' selected':'')+'>'+m+'</option>'}).join('')+'</select><input data-e="'+w+'y" type=number style="width:6.5em" value="'+(v?p[0]:'')+'" placeholder="EC year">'})}
root.addEventListener('click',function(e){var t=e.target,b;
  if(t.closest('a[href]:not([data-dis])'))return;
  if(b=t.closest('[data-w]')){S.ward=b.dataset.w;S.open={};render()}
  else if(b=t.closest('[data-v]')){S.view=b.dataset.v;render()}
  else if(b=t.closest('[data-s]')){S.sort=b.dataset.s;render()}
  else if(b=t.closest('[data-o]')){S.open[b.dataset.o]=!S.open[b.dataset.o];render()}
  else if(b=t.closest('[data-dis]')){e.preventDefault();S.dis=b.dataset.dis;S.view='class';render()}
  else if(b=t.closest('[data-q]')){var qr=quick(b.dataset.q);S.from=qr[0];S.to=qr[1];render()}
  else if(t.id=='wcsv'){var R=rows(),L=[['Ward','Class','Drug','Prescription','Patient','Disease','Dose','Route','Frequency','From','To','State'].join(',')];
    R.forEach(function(r){var p=pts[r.p];L.push([p.w,r.k,r.g,r.nm,p.c,p.dx.join('; '),r.ds,r.rt,r.fq,r.s,r.e,r.state].map(function(x){return '"'+String(x==null?'':x).replace(/"/g,'""')+'"'}).join(','))});
    var a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+L.join('\n')],{type:'text/csv'}));a.download='ward_drugs.csv';a.click()}});
root.addEventListener('change',function(e){var t=e.target;
  if(t.id=='wffrom'){S.from=t.value;render()}else if(t.id=='wfto'){S.to=t.value;render()}
  else if(t.id=='wdis'){S.dis=t.value;render()}else if(t.id=='wstate'){S.state=t.value;render()}else if(t.id=='wmode'){S.mode=t.value;render()}
  else if(t.id=='wold'){S.old=t.checked;render()}
  else if(t.dataset&&t.dataset.e){var w=t.dataset.e.slice(0,-1),box=t.closest('.ecs'),d=box.querySelector('[data-e='+w+'d]').value,m=box.querySelector('[data-e='+w+'m]').value,y=box.querySelector('[data-e='+w+'y]').value;
    if(!d&&!m&&!y){S[w]='';render()}
    else if(d&&m&&y){d=+d;m=+m;y=+y;if(m==13&&d>(y%4==3?6:5))d=(y%4==3?6:5);S[w]=e2g(y,m,d);if(S.from&&S.to&&S.from>S.to){var sw=S.from;S.from=S.to;S.to=sw}render()}}});
root.addEventListener('input',function(e){if(e.target.id=='wq'){S.q=e.target.value;var p=e.target.selectionStart;render();var q=root.querySelector('#wq');q.focus();q.setSelectionRange(p,p)}});
if(window.CALHOOKS)CALHOOKS.push(function(){render()});
render()})();"""

WARD_CSS = """
.wtabs{display:flex;gap:5px;flex-wrap:wrap;margin:8px 0}.wtabs button,.wf button,.wsum button{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:8px;padding:6px 11px;font:inherit;cursor:pointer}
.wtabs button.on{background:var(--acc);border-color:var(--acc);color:#fff}.wtabs small{opacity:.75}
.wf{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 10px;display:flex;gap:8px 14px;flex-wrap:wrap;align-items:center;margin:6px 0}
.wf input,.wf select{font:inherit;padding:3px 6px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink);max-width:100%}.wq{display:flex;gap:4px}
.ecs select,.ecs input{font-size:.85em;margin-right:2px}.dp{display:inline-flex;gap:4px;align-items:center;flex-wrap:wrap}.wq button.on{background:var(--acc);border-color:var(--acc);color:#fff}.wq{flex-wrap:wrap}.wsum{margin:8px 0}.wcls{margin:8px 0;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:4px 10px}.wcls>summary{cursor:pointer;padding:5px 0}
.wfd>summary{cursor:pointer;padding:4px 0}.wn{color:var(--mut);font-size:.85em}.wdrug{border-top:1px solid var(--line);padding:4px 0}.wdh{cursor:pointer}.wc{display:inline-block;margin-left:6px;font-size:.72em;border:1px solid var(--line);border-radius:99px;padding:0 7px;color:var(--mut)}
table.wt{width:100%;border-collapse:collapse;font-size:.88em;margin:6px 0}table.wt th,table.wt td{border:1px solid var(--line);padding:3px 6px;text-align:left;vertical-align:top}table.wt th{background:var(--soft)}
"""
CSS += WARD_CSS


LIST_DATA_JS = r"""(function(){
var el=document.getElementById('ldata');if(!el)return;
var D=JSON.parse(el.textContent),pts=D.pts,rx=D.rx,root=document.getElementById('ld'),here={};
D.here.forEach(function(c){here[c]=1});
var ET=['Meskerem','Tikimt','Hidar','Tahsas','Tir','Yekatit','Megabit','Miazia','Ginbot','Sene','Hamle','Nehase','Pagume'];
function jdn(y,m,d){return Math.floor(Date.UTC(y,m-1,d)/864e5)+2440588}
function g2e(y,m,d){var q=jdn(y,m,d)-1723856,r=((q%1461)+1461)%1461,n=r%365+365*Math.floor(r/1460);return[4*Math.floor(q/1461)+Math.floor(r/365)-Math.floor(r/1460),Math.floor(n/30)+1,n%30+1]}
function e2g(y,m,d){var j=1723856+365*y+Math.floor(y/4)+30*(m-1)+d-1;return new Date((j-2440588)*864e5).toISOString().slice(0,10)}
function esc(x){return String(x==null?'':x).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function ec(s){if(!s)return '';var p=s.split('-').map(Number),e=g2e(p[0],p[1],p[2]);return e[2]+' '+ET[e[1]-1]+' '+e[0]}
function loc(d){return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2)}
function addd(d,k){return new Date(d.getFullYear(),d.getMonth(),d.getDate()+k)}
function calE(){return (window.CAL||'E')=='E'}
function show(s){return !s?'':(calE()?ec(s):s)}
function cmp(a,b){return a.localeCompare(b,undefined,{sensitivity:'base'})}
function uniq(a){return a.filter(function(x,i){return a.indexOf(x)==i})}
function group(R,key){var m={};R.forEach(function(r){var k=key(r);(m[k]=m[k]||[]).push(r)});return m}
function cnt(R){return uniq(R.map(function(r){return r.p})).length}
function nHold(R){return uniq(R.filter(function(r){return r.state=='ON HOLD'}).map(function(r){return r.p})).length}
var CUR={'ON HOLD':1,'ACTIVE':1,'SCHEDULED':1},
 LAB={'ON HOLD':'On hold','ACTIVE':'Active','SCHEDULED':'Not started','OFF CHART':'Off chart','STOPPED':'Stopped','COMPLETED':'Finished'},
 PILL={'ON HOLD':'ONHOLD','ACTIVE':'Active','SCHEDULED':'SCHEDULED','OFF CHART':'OFFCHART','STOPPED':'STOPPED','COMPLETED':'COMPLETED'};
var wards=uniq(pts.map(function(p){return p.w})).sort(function(a,b){return a.localeCompare(b,undefined,{numeric:true})});
var S={ward:wards.indexOf(D.cur)>=0?D.cur:(wards[0]||''),scope:'ward',pat:'',view:'class',show:'cur',q:'',open:{},from:'',to:'',mode:'any'};
function dateOn(){return S.scope!='pat'&&!!(S.from||S.to)}
function isOpen(id){return S.open[id]===undefined?S.scope=='pat':S.open[id]}
function quick(q){var n=new Date(),t=loc(n);
  if(q=='all')return['',''];if(q=='today')return[t,t];
  if(q=='month'){if(calE()){var e=g2e(n.getFullYear(),n.getMonth()+1,n.getDate()),ld=e[1]==13?(e[0]%4==3?6:5):30;return[e2g(e[0],e[1],1),e2g(e[0],e[1],ld)]}
    return[loc(new Date(n.getFullYear(),n.getMonth(),1)),loc(new Date(n.getFullYear(),n.getMonth()+1,0))]}
  return[loc(addd(n,-(+q-1))),t]}
function picker(w){var v=S[w],lab=w=='from'?'From':'To';
  if(!calE())return '<label class=dp>'+lab+' <input type=date id=lf_'+w+' value="'+v+'"></label>';
  var p=v?g2e.apply(null,v.split('-').map(Number)):[0,0,0],ny=g2e.apply(null,loc(new Date()).split('-').map(Number))[0],ys=[],y;
  for(y=ny-4;y<=ny+1;y++)ys.push(y);if(p[0]&&ys.indexOf(p[0])<0){ys.push(p[0]);ys.sort()}
  return '<span class="ecs dp" data-for='+w+'><b>'+lab+'</b> <select data-e='+w+'d><option value="">Day</option>'+Array.apply(null,Array(30)).map(function(_,i){return '<option'+(p[2]==i+1?' selected':'')+'>'+(i+1)+'</option>'}).join('')+'</select>'+
    '<select data-e='+w+'m><option value="">Month</option>'+ET.map(function(m,i){return '<option value='+(i+1)+(p[1]==i+1?' selected':'')+'>'+m+'</option>'}).join('')+'</select>'+
    '<select data-e='+w+'y><option value="">Year</option>'+ys.map(function(y){return '<option'+(p[0]==y?' selected':'')+'>'+y+'</option>'}).join('')+'</select></span>'}
function qbtns(){var list=[['all','All dates'],['today','Today'],['7','7 days'],['14','14 days'],['30','30 days'],['month','This month']];
  return '<div class=wq>'+list.map(function(x){var r=quick(x[0]),on=(r[0]==S.from&&r[1]==S.to);return '<button type=button data-lq='+x[0]+(on?' class=on':'')+'>'+x[1]+'</button>'}).join('')+'</div>'}
function firstPat(){var c=-1;pts.forEach(function(p,i){if(c<0&&(!S.ward||p.w==S.ward)&&here[p.c])c=i});
  if(c<0)pts.forEach(function(p,i){if(c<0&&(!S.ward||p.w==S.ward))c=i});return c<0?'':c}
function scope(){var ok={};
  if(S.scope=='pat'){if(S.pat!=='')ok[S.pat]=1;return ok}
  if(!S.ward){pts.forEach(function(p,i){ok[i]=1});return ok}
  var all=[],hr=[];pts.forEach(function(p,i){if(p.w==S.ward){all.push(i);if(here[p.c])hr.push(i)}});
  (hr.length?hr:all).forEach(function(i){ok[i]=1});return ok}
function inRange(r){if(!dateOn()||!r.s)return true;var f=S.from||'0000-00-00',t=S.to||'9999-99-99';
  return S.mode=='start'?(r.s>=f&&r.s<=t):(r.s<=t&&(r.e||r.s)>=f)}
function dxOf(p){if(!dateOn())return p.dx;var f=S.from||'0000-00-00',t=S.to||'9999-99-99',out=[];
  p.dx.forEach(function(n,i){var d=(p.dxd&&p.dxd[i])||p.adm||'';
    if(!d||(S.mode=='start'?(d>=f&&d<=t):d<=t))out.push(n)});return out}
function rows(ok){return rx.filter(function(r){
  if(!ok[r.p])return false;
  if(S.show=='cur'&&!CUR[r.state])return false;
  if(S.show=='hold'&&r.state!='ON HOLD')return false;
  if(S.q&&(r.nm+' '+r.g+' '+r.k).toLowerCase().indexOf(S.q.toLowerCase())<0)return false;
  return inRange(r)})}
function chip(p,r){var t=esc(p.c)+(p.b?' · bed '+esc(p.b):''),c='ldc'+(r&&r.state=='ON HOLD'?' hold':'');
  return here[p.c]?'<a class="'+c+'" href="#'+encodeURIComponent(p.c)+'">'+t+'</a>':'<span class="'+c+' off" title="Not on this page (other ward or an earlier download)">'+t+'</span>'}
function drugBlock(g,R){var id='d|'+g.toLowerCase()+'|'+R[0].k,P=cnt(R),H=nHold(R),open=isOpen(id),wd='';
  if(S.scope!='pat'&&!S.ward){var bw=group(R,function(r){return pts[r.p].w});wd=Object.keys(bw).sort(cmp).map(function(w){return '<span class=wc>'+esc(w)+' '+cnt(bw[w])+'</span>'}).join('')}
  var h='<div class=wdrug><div class=wdh data-lo="'+esc(id)+'"><b>'+esc(g)+'</b> <span class=wn>'+P+' patient'+(P==1?'':'s')+'</span>'+(H?' <span class=ldh>'+H+' on hold</span>':'')+wd+'</div>';
  if(open){h+='<table class=wt><tr><th>Patient</th><th>Ward</th><th>Disease</th><th>Prescription</th><th>From – to</th><th>State</th></tr>';
    R.slice().sort(function(a,b){return cmp(pts[a.p].c,pts[b.p].c)}).forEach(function(r){var p=pts[r.p];
      h+='<tr><td>'+chip(p,r)+'</td><td>'+esc(p.w)+'<br><small>'+esc(p.r)+'</small></td><td>'+esc(p.dx.join('; '))+'</td><td>'+esc(r.nm)+'<br><small>'+esc([r.ds,r.rt,r.fq,r.prn?'PRN':''].filter(Boolean).join(' · '))+'</small></td><td>'+(r.s?esc(show(r.s)):'-')+(r.e&&r.e!=r.s?' – '+esc(show(r.e)):'')+'</td><td><span class="pill '+PILL[r.state]+'">'+esc(LAB[r.state]||r.state)+'</span></td></tr>'});
    h+='</table>'}
  return h+'</div>'}
function patPick(){var byw=group(pts.map(function(p,i){return {p:i,w:p.w}}),function(o){return o.w}),h='<option value="">Choose a patient…</option>';
  Object.keys(byw).sort(function(a,b){return a.localeCompare(b,undefined,{numeric:true})}).forEach(function(w){
    h+='<optgroup label="'+esc(w)+'">'+byw[w].sort(function(a,b){return cmp(pts[a.p].c,pts[b.p].c)}).map(function(o){var p=pts[o.p];
      return '<option value="'+o.p+'"'+(S.pat===o.p?' selected':'')+'>'+esc(p.c+(p.b?' · bed '+p.b:'')+(p.dx.length?' · '+p.dx[0]:''))+'</option>'}).join('')+'</optgroup>'});
  return '<div class=wf><label>Patient <select id=lpat>'+h+'</select></label> <small class=wn>Drugs and diseases of one patient (no date filter).</small></div>'}
function dateBox(){if(S.scope=='pat')return '';
  return '<div class=wf>'+picker('from')+' '+picker('to')+qbtns()+
    '<label>Count when <select id=lmode><option value=any'+(S.mode=='any'?' selected':'')+'>present in the dates (drug on the chart / patient in the ward)</option><option value=start'+(S.mode=='start'?' selected':'')+'>started / diagnosed in the dates</option></select></label>'+
    '<small class=wn>'+(S.from||S.to?'Dates: '+esc(S.from?show(S.from):'start')+' → '+esc(S.to?show(S.to):'today'):'No date filter: all dates')+'</small></div>'}
function render(){
  var ok=scope(),R=rows(ok),idx=Object.keys(ok).map(Number),h='',np=idx.length;
  if(dateOn()){var hit={};R.forEach(function(r){hit[r.p]=1});idx.forEach(function(i){if(dxOf(pts[i]).length)hit[i]=1});np=Object.keys(hit).length}
  h+='<div class=wtabs>'+wards.map(function(w){var n=pts.filter(function(p){return p.w==w}).length;
    return '<button data-ls="'+esc(w)+'" class="'+(S.scope=='ward'&&S.ward==w?'on':'')+'">'+esc(w)+' <small>'+n+'</small></button>'}).join('')+
    '<button data-ls="" class="ldall '+(S.scope=='ward'&&!S.ward?'on':'')+'">🌍 All wards <small>'+pts.length+'</small></button>'+
    '<button data-lp=1 class="ldall '+(S.scope=='pat'?'on':'')+'">👤 One patient</button></div>';
  if(S.scope=='pat'){h+=patPick();if(S.pat===''){root.innerHTML=h+'<p class=none>Choose a patient above.</p>';return}}
  var sc=S.scope=='pat'?'patient '+esc(pts[S.pat].c):(S.ward?esc(S.ward):'every ward downloaded so far');
  h+='<div class=wsum><b>'+np+'</b> patient'+(np==1?'':'s')+' · <b>'+uniq(R.map(function(r){return r.g.toLowerCase()})).length+'</b> different drugs · <b>'+nHold(R)+'</b> patient'+(nHold(R)==1?'':'s')+' with a drug on hold · <b>'+R.length+'</b> prescriptions'+
    ' <span class=wn>('+sc+')</span></div>';
  h+=dateBox();
  h+='<div class=wf><label>Show <select id=lshow><option value=cur'+(S.show=='cur'?' selected':'')+'>Active + on hold</option><option value=hold'+(S.show=='hold'?' selected':'')+'>On hold only</option><option value=all'+(S.show=='all'?' selected':'')+'>Everything incl. stopped</option></select></label> '+
    '<input id=lq placeholder="Search drug / class" value="'+esc(S.q)+'"> <button id=lcsv>Download CSV</button></div>';
  h+='<div class=wtabs><button data-lv=class class="'+(S.view=='class'?'on':'')+'">💊 Drugs by class</button><button data-lv=az class="'+(S.view=='az'?'on':'')+'">💊 Drugs A–Z</button><button data-lv=dis class="'+(S.view=='dis'?'on':'')+'">🩺 Disease list</button></div>';
  if(S.view=='dis'){
    var bd={};idx.forEach(function(i){var p=pts[i],ds=dxOf(p);if(!ds.length){if(dateOn())return;ds=['(no diagnosis recorded)']}
      ds.forEach(function(x){var k=x.toLowerCase();(bd[k]=bd[k]||{n:x,ps:[]}).ps.push(i)})});
    var dk=Object.keys(bd).sort(function(a,b){return bd[b].ps.length-bd[a].ps.length||cmp(bd[a].n,bd[b].n)});
    if(!dk.length)h+='<p class=none>No diseases match these dates.</p>';
    dk.forEach(function(k){var x=bd[k],set={};x.ps.forEach(function(i){set[i]=1});
      var DR=R.filter(function(r){return set[r.p]}),id='x|'+k,bg=group(DR,function(r){return r.g.toLowerCase()}),top=Object.keys(bg).sort(function(a,b){return cnt(bg[b])-cnt(bg[a])||cmp(a,b)});
      h+='<div class=wdrug><div class=wdh data-lo="'+esc(id)+'"><b>'+esc(x.n)+'</b> <span class=wn>'+x.ps.length+' patient'+(x.ps.length==1?'':'s')+' · '+top.length+' different drug'+(top.length==1?'':'s')+'</span>'+(nHold(DR)?' <span class=ldh>'+nHold(DR)+' on hold</span>':'')+'</div>';
      if(isOpen(id)){h+='<div class=ldp>'+x.ps.map(function(i){return chip(pts[i],null)}).join(' ')+'</div>'+
        (top.length?'<table class=wt><tr><th>Drug</th><th>Class</th><th>Patients</th></tr>'+top.map(function(g){return '<tr><td>'+esc(bg[g][0].g)+'</td><td>'+esc(bg[g][0].k)+'</td><td>'+cnt(bg[g])+'</td></tr>'}).join('')+'</table>':'<p class=none>No drugs for these patients.</p>')}
      h+='</div>'})}
  else if(!R.length)h+='<p class=none>No drugs match.</p>';
  else if(S.view=='class'){var byc=group(R,function(r){return r.k}),ks=Object.keys(byc).sort(function(a,b){return (a.indexOf('Unclassified')==0)-(b.indexOf('Unclassified')==0)||cmp(a,b)});
    ks.forEach(function(k){var byg=group(byc[k],function(r){return r.g.toLowerCase()}),gs=Object.keys(byg).sort(cmp);
      h+='<details class=wcls open><summary><b>'+esc(k)+'</b> <span class=wn>'+gs.length+' drug'+(gs.length==1?'':'s')+' · '+cnt(byc[k])+' patient'+(cnt(byc[k])==1?'':'s')+'</span></summary>'+gs.map(function(g){return drugBlock(byg[g][0].g,byg[g])}).join('')+'</details>'})}
  else{var bg2=group(R,function(r){return r.g.toLowerCase()});h+=Object.keys(bg2).sort(cmp).map(function(g){return drugBlock(bg2[g][0].g,bg2[g])}).join('')}
  root.innerHTML=h}
function setDates(f,t){S.from=f;S.to=t;if((f||t)&&S.show=='cur')S.show='all';S.open={};render()}
root.addEventListener('click',function(e){var t=e.target,b;
  if(t.closest('a[href]'))return;
  if((b=t.closest('[data-ls]'))){S.scope='ward';S.ward=b.dataset.ls;S.open={};render()}
  else if((b=t.closest('[data-lp]'))){S.scope='pat';if(S.pat==='')S.pat=firstPat();S.open={};render()}
  else if((b=t.closest('[data-lq]'))){var qr=quick(b.dataset.lq);setDates(qr[0],qr[1])}
  else if((b=t.closest('[data-lv]'))){S.view=b.dataset.lv;render()}
  else if((b=t.closest('[data-lo]'))){var id=b.dataset.lo;S.open[id]=!isOpen(id);render()}
  else if(t.id=='lcsv'){var L=[['Ward','Class','Drug','Prescription','Patient','Disease','Dose','Route','Frequency','From','To','State'].join(',')];
    rows(scope()).forEach(function(r){var p=pts[r.p];L.push([p.w,r.k,r.g,r.nm,p.c,p.dx.join('; '),r.ds,r.rt,r.fq,r.s,r.e,LAB[r.state]||r.state].map(function(x){return '"'+String(x==null?'':x).replace(/"/g,'""')+'"'}).join(','))});
    var a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+L.join('\n')],{type:'text/csv'}));a.download='ward_data_drugs.csv';a.click()}});
root.addEventListener('change',function(e){var t=e.target;
  if(t.id=='lshow'){S.show=t.value;render()}
  else if(t.id=='lmode'){S.mode=t.value;render()}
  else if(t.id=='lpat'){S.pat=t.value===''?'':+t.value;S.open={};render()}
  else if(t.id=='lf_from'){setDates(t.value,S.to)}
  else if(t.id=='lf_to'){setDates(S.from,t.value)}
  else if(t.dataset&&t.dataset.e){var w=t.dataset.e.slice(0,-1),box=t.closest('.ecs'),d=box.querySelector('[data-e='+w+'d]').value,m=box.querySelector('[data-e='+w+'m]').value,y=box.querySelector('[data-e='+w+'y]').value;
    if(!d&&!m&&!y){S[w]='';render()}
    else if(d&&m&&y){d=+d;m=+m;y=+y;if(m==13&&d>(y%4==3?6:5))d=(y%4==3?6:5);S[w]=e2g(y,m,d);if(S.from&&S.to&&S.from>S.to){var sw=S.from;S.from=S.to;S.to=sw}setDates(S.from,S.to)}}});
root.addEventListener('input',function(e){if(e.target.id=='lq'){S.q=e.target.value;var p=e.target.selectionStart;render();var q=root.querySelector('#lq');q.focus();q.setSelectionRange(p,p)}});
window.ldWard=function(w){if(w&&S.scope=='ward'&&S.ward!=w){S.ward=w;S.open={};render()}};
window.ldGo=function(o){o=o||{};if(typeof o=='string')o={ward:o};
  if(o.code!=null){var i=-1;pts.forEach(function(p,k){if(i<0&&p.c==o.code)i=k});if(i>=0){S.scope='pat';S.pat=i;S.ward=pts[i].w}}
  else{S.scope='ward';if(o.ward!=null&&o.ward!=='*')S.ward=o.ward;if(o.ward==='*')S.ward=''}
  S.open={};render();if(window.ltab)ltab('data')};
if(window.CALHOOKS)CALHOOKS.push(function(){render()});
render()})();"""

LD_CSS = """
.ltabs{display:flex;gap:6px;margin:8px 0}.ltabs button{border-radius:18px;padding:8px 18px;font-size:.95em}.ltabs button.on{background:var(--acc);border-color:var(--acc);color:#fff;box-shadow:0 2px 8px rgba(20,54,93,.35)}
#lt-pts[hidden],#lt-data[hidden]{display:none}.ldall{border-color:var(--acc2)!important;font-weight:700}.ldc{display:inline-block;margin:1px 3px 1px 0;padding:0 8px;border:1px solid var(--line);border-radius:10px;font-size:.85em;text-decoration:none;background:var(--card)}
.ldc.hold{border-color:#d98a00;background:rgba(217,138,0,.12)}.ldc.off{color:var(--mut)}.ldh{display:inline-block;margin-left:6px;font-size:.72em;font-weight:700;color:#fff;background:#d98a00;border-radius:9px;padding:0 8px}.ldp{margin:4px 0 6px}
.dl-sum{margin:2px 0 8px}.dl-hold{color:#b36d00}.dl-grp{margin:12px 0}.dl-grp h4{margin:0 0 4px;font-size:.8em;text-transform:uppercase;letter-spacing:.05em;color:var(--acc2);border-bottom:1px solid var(--line);padding-bottom:2px}
.dl-grp h4 em{font-style:normal;background:var(--soft);border-radius:9px;padding:0 8px;margin-left:6px;color:var(--mut)}ul.dli{list-style:none;margin:0;padding:0}
ul.dli li{padding:5px 8px;border-bottom:1px dashed var(--line);display:flex;flex-wrap:wrap;gap:2px 10px;align-items:baseline}ul.dli li.ONHOLD{background:rgba(217,138,0,.1);border-left:4px solid #d98a00}
ul.dli small,.dl-d{color:var(--mut)}.dl-old{margin-top:14px}
"""
CSS += LD_CSS

LD2_CSS = """
.wo{border:1px dashed var(--line);background:var(--card);color:var(--ink);border-radius:8px;padding:5px 10px;font:inherit;cursor:pointer}
#wsheet{position:fixed;inset:0;z-index:99;background:rgba(10,20,35,.55);display:flex;align-items:flex-end;justify-content:center;animation:wsin .15s ease both}
@keyframes wsin{from{opacity:0}to{opacity:1}}
.ws-box{background:var(--card);color:var(--ink);width:min(520px,100%);max-height:80vh;overflow:auto;border-radius:16px 16px 0 0;padding:14px;box-shadow:0 -6px 30px rgba(0,0,0,.3)}
@media(min-width:700px){#wsheet{align-items:center}.ws-box{border-radius:16px}}
.ws-h{font-weight:700;display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}.ws-x{border:0;background:none;color:inherit;font-size:1.2em;cursor:pointer}
.ws-b{display:block;width:100%;text-align:left;margin:5px 0;padding:11px 14px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink);font:inherit;cursor:pointer}
.ws-b.on{background:var(--acc);border-color:var(--acc);color:#fff}.ws-b small{opacity:.75;margin-left:6px}.ws-b.dt2{border-style:dashed}
"""
CSS += LD2_CSS

WARDSW_JS = "<script>" + r"""(function(){
function esc(x){return String(x==null?'':x).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function wl(){if(window.WARDS&&window.WARDS.length)return window.WARDS;
  var m={};[].forEach.call(document.querySelectorAll('.pc[data-ward]'),function(e){var w=e.dataset.ward;m[w]=(m[w]||0)+1});
  return Object.keys(m).sort().map(function(w){return [w,m[w],m[w]]})}
function shut(){var s=document.getElementById('wsheet');if(s)s.remove()}
function isCombined(){return !!document.getElementById('listview')&&typeof ap=='function'&&typeof F=='object'}
function pvOf(el){return el&&el.closest?el.closest('.pv'):null}
function sheet(cur,pv){shut();var phone=!!pv&&pv.dataset.list=='PHONE.html',L=wl(),
  h='<div id=wsheet><div class=ws-box role=dialog aria-label="Change ward"><div class=ws-h><span>🏥 Change ward</span><button type=button class=ws-x aria-label=Close>✕</button></div>'+
    '<button type=button class=ws-b data-w="*">🌍 All wards</button>';
  L.forEach(function(x){
    if(x[1]>0)h+='<button type=button class="ws-b'+(x[0]==cur?' on':'')+'" data-w="'+esc(x[0])+'">'+esc(x[0])+' <small>'+x[1]+' patient'+(x[1]==1?'':'s')+'</small></button>';
    else if(!phone)h+='<button type=button class="ws-b dt2" data-w="'+esc(x[0])+'" data-data=1>📊 '+esc(x[0])+' <small>'+x[2]+' · drugs &amp; diseases only</small></button>'});
  document.body.insertAdjacentHTML('beforeend',h+'</div></div>')}
function choose(w,dataOnly,pv){
  if(isCombined()){
    if(dataOnly){location.hash='';if(window.ldGo)ldGo({ward:w})}
    else{F.ward=w=='*'?'':w;F.side='';R='';var rs=document.getElementById('roomsel');if(rs)rs.value='';location.hash='';ap();if(window.ltab)ltab('pts')}
    shut();return}
  var list=(pv&&pv.dataset.list)||'PHONE.html',root=(pv&&pv.dataset.root)||'',phone=list=='PHONE.html',day=pv?pv.dataset.day:'';
  try{
    if(dataOnly)localStorage.setItem('rs_go',JSON.stringify({day:day,ward:w,t:Date.now()}));
    else if(!phone){var f=JSON.parse(localStorage.getItem('rs_flt')||'{}');f.ward=w=='*'?'':w;f.side='';f.room='';localStorage.setItem('rs_flt',JSON.stringify(f))}
  }catch(e){}
  location.href=root+list+((phone&&!dataOnly&&w!='*')?'#'+encodeURIComponent(w):'')}
document.addEventListener('click',function(e){var t=e.target,b;
  if((b=t.closest('a.wsw'))){e.preventDefault();var pn=b.closest('.pn');sheet(pn?pn.dataset.ward:'',pvOf(b));return}
  if((b=t.closest('a.plst'))){e.preventDefault();var pv=pvOf(b),code=pv?pv.dataset.code:'';
    if(isCombined()&&window.ldGo){location.hash='';ldGo({code:code})}
    else{try{localStorage.setItem('rs_go',JSON.stringify({day:pv?pv.dataset.day:'',code:code,t:Date.now()}))}catch(x){}
      location.href=((pv&&pv.dataset.root)||'')+((pv&&pv.dataset.list)||'ALL_PATIENTS.html')}
    return}
  if(!document.getElementById('wsheet'))return;
  if(t.id=='wsheet'||t.closest('.ws-x'))return shut();
  if((b=t.closest('.ws-b'))){var pv2=document.querySelector('.pt-sec.cur .pv')||document.querySelector('.pv[data-me]');choose(b.dataset.w,!!b.dataset.data,pv2)}});
window.addEventListener('keydown',function(e){if(e.key=='Escape'&&document.getElementById('wsheet')){shut();e.stopPropagation()}},true);
})();""" + "</script>"

UI_CSS = """
/* ====== look and motion (loaded last) ====== */
:root{--r:12px;--ease:cubic-bezier(.2,.8,.2,1);--sh2:0 1px 2px rgba(16,40,70,.06),0 6px 18px rgba(16,40,70,.07)}
html[data-theme=dark]{--sh2:0 1px 2px rgba(0,0,0,.5),0 6px 18px rgba(0,0,0,.35)}
td,th,.tile b,.lv2,.lt b{font-variant-numeric:tabular-nums}
:focus-visible{outline:2px solid var(--acc2);outline-offset:2px}
.panes{overflow-x:clip}

/* patient header and cards share one radius and one shadow */
h2{border-radius:14px;box-shadow:0 8px 22px rgba(20,54,93,.20)}
details,.ent,.drug,.tile,.card div,.gl,.pb,.lcard,.lreq,.bpbox{border-radius:var(--r);box-shadow:var(--sh2)}
.pane>h3:first-child{font-size:1.16em;letter-spacing:-.01em;margin:2px 0 12px}
.topbar button{border-radius:999px}

/* content eases in from the side you moved towards: opacity + a short slide only, so it stays smooth */
@keyframes tabin{from{opacity:0;transform:translateX(var(--dx,10px))}to{opacity:1;transform:none}}
.pv[data-dir=r] .pane.in,.sub[data-dir=r]:not([hidden]){--dx:12px;animation:tabin .26s cubic-bezier(.2,.8,.2,1) both}
.pv[data-dir=l] .pane.in,.sub[data-dir=l]:not([hidden]){--dx:-12px;animation:tabin .26s cubic-bezier(.2,.8,.2,1) both}
/* hundreds of rows animating at once made big tabs stutter */
table.lab tr,.dosetab tr,tr.dayrow{animation:none}
/* the page must not shift by itself when a tab swaps its content: the script keeps the position */
html,body{overflow-anchor:none}
/* ---- lab flowsheet ---- */
.lab-wrap .scroll{border:1px solid var(--line);border-radius:var(--r);background:var(--card);box-shadow:var(--sh2)}
table.labx{display:table;border-collapse:separate;border-spacing:0;width:max-content;min-width:100%;font-size:.86em;overflow:visible}
table.labx th,table.labx td{white-space:normal;overflow-wrap:normal;word-break:normal;border-bottom:1px solid var(--line);padding:8px 10px;vertical-align:middle;animation:none}
table.labx .t0{position:sticky;left:0;z-index:2;background:var(--card);min-width:132px;max-width:200px;box-shadow:1px 0 0 var(--line)}
table.labx th.t0{background:var(--soft);z-index:3;vertical-align:bottom}
.t0 .tn{font-weight:650;line-height:1.25}
.t0 .tm{display:flex;flex-wrap:wrap;gap:1px 8px;margin-top:2px;font-size:.82em;color:var(--mut)}.t0 .tm .tr{white-space:nowrap}
table.labx th.sp,table.labx td.sp{min-width:92px;text-align:center;background:var(--soft)}
table.labx td.sp{background:transparent;padding:6px 10px}
table.labx th.sp small{display:block;font-weight:400;color:var(--mut);font-size:.8em}
table.labx th{background:var(--soft);text-align:left}
table.labx th.ld{text-align:center;font-weight:650;color:var(--acc2);border-left:1px solid var(--line);padding:7px 10px}
table.labx th.lc{min-width:140px;background:var(--card);border-left:1px solid var(--line);padding:9px 10px 8px}
table.labx th.lc.new{box-shadow:inset 0 3px 0 var(--acc2)}
.lhd{display:grid;grid-template-columns:1fr auto 1fr;align-items:end;gap:4px}
.lt{font-size:.82em;line-height:1.3;font-weight:400;white-space:nowrap}.lt+.lt{padding-left:0;border-left:0}
.lt span{display:block;font-size:.76em;color:var(--mut);font-weight:500}
.lt b{font-size:1.1em;font-weight:700;color:var(--ink)}
.lt .nd{display:block;font-style:normal;font-size:.74em;font-weight:500;color:var(--mut)}
.lar{font-style:normal;color:var(--mut);padding-bottom:3px}
.tat{display:inline-block;margin-top:6px;font-size:.72em;color:var(--mut);background:var(--soft);border-radius:999px;padding:1px 9px}
table.labx td.lv{min-width:140px;text-align:center;border-left:1px solid var(--line)}
table.labx td.lv b{font-size:1.06em}
table.labx tr.ph td{position:static;background:var(--soft);padding:6px 10px;border-right:0;min-width:0;max-width:none}
.phl{position:sticky;left:10px;display:inline-block;font-weight:700;color:var(--acc2)}
table.labx tr:not(.ph):not(.h2):hover td:not(.lv.H):not(.lv.L):not(.lv.A){background:var(--soft)}
table.labx tr:last-child td{border-bottom:0}

/* ---- request cards and graph cards ---- */
.lreq{padding:11px 14px}
.flow{background:var(--soft);border-radius:999px;padding:4px 14px}
table.lab2{border-collapse:separate;border-spacing:0}
table.lab2 th{font-weight:600;color:var(--mut);font-size:.82em}
.lcard{padding:12px 14px}
@media (max-width:640px){
  .lreq .scroll{overflow:visible}
  .lreq table.lab2{display:block;width:100%;table-layout:auto;overflow:visible}
  .lreq table.lab2 tbody{display:block}
  .lreq table.lab2 tr:first-child{display:none}
  .lreq table.lab2 tr{display:grid;grid-template-columns:1fr auto auto;gap:0 10px;align-items:baseline;padding:8px 2px;border-bottom:1px solid var(--line)}
  .lreq table.lab2 td{display:block;border:0;padding:1px 0;width:auto}
  .lreq table.lab2 td:empty{display:none}
  .lreq table.lab2 td:nth-child(1){font-weight:600}
  .lreq table.lab2 td:nth-child(2){font-size:1.08em;text-align:right}
  .lreq table.lab2 td:nth-child(4){grid-column:1/3;color:var(--mut);font-size:.84em}
  .lreq table.lab2 td:nth-child(4)::before{content:"Reference "}
  .lreq table.lab2 td:nth-child(5){grid-column:3;color:var(--mut);font-size:.8em;text-align:right}
  .lreq table.lab2 td:nth-child(6),.lreq table.lab2 td:nth-child(7){grid-column:1/-1;color:var(--mut);font-size:.84em}
  table.labx .t0{min-width:112px;max-width:150px}
  table.labx th.lc,table.labx td.lv{min-width:124px}
  table.labx th,table.labx td{padding:7px 8px}
}

/* second pass */
.lt span{text-transform:none;letter-spacing:0}
table.labx td.sp svg,table.labx td.sp .spark2{width:78px;height:auto;display:block;margin:0 auto}
.lreq .tscroll td:first-child,.lreq td:first-child{position:static;box-shadow:none;background:transparent}
@media (max-width:640px){
  table.labx th.sp,table.labx td.sp{min-width:86px;padding:6px}
  .lh2{display:grid;grid-template-columns:1fr;gap:6px}
  .flow{display:grid;grid-template-columns:1fr 1fr;border-radius:12px;gap:2px 12px;width:100%;padding:8px 12px}
  .flow .arrow{display:none}.flow .k{grid-column:1/-1}.flow>span{display:block}.flow>span>b{display:block;white-space:nowrap}
}
@media print{table.labx{width:100%;min-width:0;font-size:8pt}table.labx .t0{position:static}.ink{display:none}}
"""
CSS += UI_CSS

GRAPH_CSS = """
/* ---- interactive graphs ---- */
svg.ix{touch-action:pan-y;cursor:crosshair;-webkit-tap-highlight-color:transparent}
svg.ix:focus{outline:none}svg.ix:focus-visible{outline:2px solid var(--acc2);outline-offset:3px;border-radius:6px}
svg.ix circle.hot{r:6;stroke:var(--ink);stroke-width:1.6}
svg.spark2.ix circle.hot{r:3.6;stroke-width:1.2}
svg.ix .gd{stroke:var(--acc2);stroke-width:1;stroke-dasharray:3 3;opacity:.75;pointer-events:none}
.spark2.ix{padding:3px 0}
.lcard{position:relative}
.gx{position:absolute;top:8px;right:8px;min-height:0;width:30px;height:30px;padding:0;border-radius:50%;line-height:1;font-size:1.05em;color:var(--mut);background:var(--soft);border-color:transparent}
.gx:hover{color:var(--acc2)}
#gtip{position:fixed;z-index:80;max-width:250px;padding:8px 11px;border-radius:12px;background:var(--card);color:var(--ink);border:1px solid var(--line);
  box-shadow:0 10px 28px rgba(0,0,0,.28);font-size:.85em;line-height:1.35;pointer-events:none;animation:tipin .14s ease-out both}
#gtip.pin{pointer-events:auto}#gtip[hidden]{display:none}
#gtip .gv{display:flex;align-items:center;gap:6px;font-size:1.08em}#gtip .gt2{color:var(--mut);font-size:.9em}#gtip .gt3{margin-top:3px;font-size:.88em}
#gtip .gopen{margin-top:7px;width:100%;font-size:.85em;background:var(--acc);color:#fff;border-color:var(--acc)}
@keyframes tipin{from{opacity:0;transform:translateY(3px)}to{opacity:1;transform:none}}
#gz{position:fixed;inset:0;z-index:70;display:flex;align-items:center;justify-content:center;padding:12px;background:rgba(10,20,34,.55);animation:gzfade .18s ease-out both}
.gz-card{width:100%;max-width:780px;max-height:92vh;overflow:auto;background:var(--card);color:var(--ink);border-radius:16px;padding:14px 16px 16px;box-shadow:0 24px 60px rgba(0,0,0,.4);animation:gzpop .22s cubic-bezier(.2,.8,.2,1) both}
.gz-h{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;margin-bottom:8px;padding-right:2px}.gz-h b{font-size:1.15em}.gz-x{margin-left:auto;min-height:0;width:34px;height:34px;padding:0;border-radius:50%}
.gz-svg svg{width:100%;height:auto;display:block;overflow:visible}.gz-svg .ax.big{font-size:12px}.gz-svg .gr{stroke:var(--line);stroke-width:1}
.gz-svg .ln{stroke-width:2.2}.gz-hint{margin:6px 0 10px;font-size:.82em}
.gz-tw{overflow-x:auto;border:1px solid var(--line);border-radius:10px}.gz-t{width:100%;font-size:.88em}.gz-t td.rv{white-space:nowrap}
.gz-t th{position:static}
@keyframes gzfade{from{opacity:0}to{opacity:1}}@keyframes gzpop{from{opacity:0;transform:translateY(10px) scale(.98)}to{opacity:1;transform:none}}
html.gzopen{overflow:hidden}
@media print{#gtip,#gz,.gx{display:none!important}}
"""
CSS += GRAPH_CSS

FIX_CSS = """
/* ===== auto9: one layout for Android, Linux and Windows browsers ===== */
html{-webkit-text-size-adjust:100%;text-size-adjust:100%;scrollbar-width:thin;scrollbar-color:var(--line) transparent}
body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans","Ubuntu",Cantarell,"Helvetica Neue",Arial,"Noto Color Emoji","Segoe UI Emoji",sans-serif;
  max-width:min(1500px,100%);padding-left:max(12px,env(safe-area-inset-left,0px));padding-right:max(12px,env(safe-area-inset-right,0px));line-height:1.45;
  overflow-wrap:break-word;-webkit-font-smoothing:antialiased}
button,.tab,summary,[role=button],a.back,.pn a{touch-action:manipulation;-webkit-tap-highlight-color:transparent}
img,svg,video{max-width:100%}
::-webkit-scrollbar{width:10px;height:10px}::-webkit-scrollbar-thumb{background:var(--line);border-radius:8px;border:2px solid transparent;background-clip:content-box}
::-webkit-scrollbar-thumb:hover{background:var(--mut);background-clip:content-box;border:2px solid transparent}

/* every table lives in its own scroll box: headers and the first column stay put, so a header is always over its own column */
.pane .scroll{overflow:auto;-webkit-overflow-scrolling:touch;max-height:calc(100vh - 120px);max-height:calc(100dvh - 120px);position:relative;
  border:1px solid var(--line);border-radius:10px;background:var(--card)}
.pane .scroll table:not(.lab2){display:table;overflow:visible;max-width:none;margin:0}
.pane .scroll table:not(.labx):not(.lab2){width:100%}
.pane .scroll th{position:sticky;top:0;z-index:3;background:var(--soft);box-shadow:inset 0 -1px 0 var(--line)}
.tscroll th:first-child{left:0;z-index:5}
.tscroll td:first-child{z-index:2}
/* lab flowsheet: two header rows (day, then sent/resulted) and the test-name column are all sticky */
table.labx{border-collapse:separate;border-spacing:0}
table.labx tr:first-child th{top:0;z-index:4}
table.labx tr.h2 th{top:var(--h1,34px);z-index:4;background:var(--card)}
table.labx tr th.t0{left:0;top:0;z-index:8!important;background:var(--soft)}
table.labx td.t0{left:0;z-index:2}
table.labx th.sp{top:0;z-index:4}
table.labx tr.h2 th.lc{background:var(--card)}
table.labx td.lv{vertical-align:middle}
.pane .lreq .scroll{max-height:none;overflow:visible;border:0;background:transparent}
.pane .lreq .scroll th{position:static;box-shadow:none}
.lab-wrap{position:relative}
@media screen and (max-width:760px){
  .pane .scroll{max-height:calc(100vh - 150px);max-height:calc(100dvh - 150px);border-radius:8px}
  .pane .scroll table:not(.lab2):not(.labx){min-width:100%}
  th,td{padding:6px 7px}
  .pane .scroll td{min-width:56px}
  h2{display:flex;flex-wrap:wrap;gap:4px 8px;align-items:baseline}h2 small{flex-basis:100%}
  .pn{margin-left:auto}
  .seg{display:flex;width:100%}.seg button{flex:1}
  .lcards{grid-template-columns:1fr}
  .topbar{padding-top:max(6px,env(safe-area-inset-top,0px))}
}
@media screen and (min-width:1100px){
  .pane .scroll{max-height:calc(100vh - 150px)}
  .card{grid-template-columns:repeat(auto-fit,minmax(200px,1fr))}
}
/* images and documents */
.pane[data-p=files] figure{display:inline-block;vertical-align:top;margin:8px;max-width:min(320px,100%);background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px;box-shadow:var(--shadow)}
.pane[data-p=files] figure img{display:block;width:100%;height:auto;border:0}
.pane[data-p=files] figcaption{font-size:.8em;color:var(--mut);margin-top:5px}
.pane[data-p=files] figure a.miss{display:block;word-break:break-all}
@media screen and (max-width:760px){.pane[data-p=files] figure{display:block;max-width:100%;margin:8px 0}}
@media print{.pane .scroll{max-height:none!important;overflow:visible!important;border:0}.pane .scroll th{position:static}}
"""
CSS += FIX_CSS

NEW_CSS = """
/* ===== auto13 ===== */
/* drugs tab: only the HEADER row of the 7-day grid sticks to the top; drug names only stick to the left, so they never pile up */
table.mgrid{border-collapse:separate;border-spacing:0}
.pane .scroll table.mgrid th{position:static;top:auto;z-index:auto;box-shadow:none;background:var(--card);border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
.pane .scroll table.mgrid tr:first-child th{position:sticky;top:0;z-index:4;background:var(--soft)}
.pane .scroll table.mgrid th:first-child{position:sticky;left:0;z-index:3;min-width:170px;max-width:240px;white-space:normal;overflow-wrap:anywhere}
.pane .scroll table.mgrid tr:first-child th:first-child{z-index:6}
table.mgrid td{border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
.dg .scroll,.dg table{max-height:none}.dg .scroll{max-height:60vh}
.dg>summary>div{min-width:0;overflow-wrap:anywhere}
/* drug chart inside notes */
table.dctab td,table.dctab th{white-space:normal;overflow-wrap:anywhere;vertical-align:middle}table.dctab td.sl{min-width:110px}
.dcw{max-height:none!important}.pane .dcw{max-height:none}
/* diagnoses */
.dxday{font-weight:700;color:var(--acc2);margin:14px 0 4px;padding-bottom:3px;border-bottom:1px solid var(--line)}
.dxc{background:var(--card);border:1px solid var(--line);border-left:5px solid #8793a0;border-radius:10px;padding:8px 12px;margin:6px 0;box-shadow:var(--shadow)}
.dxc.main{border-left-color:var(--ok)}
.dxh{display:flex;flex-wrap:wrap;gap:4px 8px;align-items:center}.dxh b{flex:1 1 220px;overflow-wrap:anywhere}
.dxb{font-size:.7em;font-weight:700;padding:1px 9px;border-radius:9px;background:var(--soft);color:var(--mut);white-space:nowrap}
.dxb.o-PRIMARY{background:var(--ok);color:#06240f}.dxb.c-CONFIRMED{background:#2f6fd6;color:#fff}.dxb.c-PRESUMED{background:#d98a00;color:#fff}
.dxby{font-size:.78em;color:var(--mut);margin-top:2px}
.dxn{margin-top:6px;padding:6px 10px;background:var(--soft);border-radius:8px}.dxn .txt{font-size:.92em}
/* orders */
tr.typerow td{background:var(--card);font-weight:700;color:var(--ink);border-top:1px solid var(--line)}tr.typerow em{font-style:normal;color:var(--mut);font-weight:400;font-size:.85em}
table.otab td.tm{white-space:nowrap;color:var(--mut);font-variant-numeric:tabular-nums}
table.otab td{white-space:normal;overflow-wrap:anywhere}
/* vitals: clickable boxes */
.tile[data-vit],.bph[data-vit]{cursor:pointer}.tile.on{border-color:var(--acc);box-shadow:0 0 0 2px var(--acc2)}
.bpbox.on{border-color:var(--acc);box-shadow:0 0 0 2px var(--acc2)}
.bph[data-vit]::after{content:"tap: big graph, all readings";font-size:.72em;color:var(--mut);margin-left:auto}
.vbar{display:flex;align-items:center;gap:10px;background:var(--soft);border:1px solid var(--line);border-radius:10px;padding:6px 12px;margin:4px 0 8px;font-size:.9em}
.vbar[hidden]{display:none}.vbar button{margin-left:auto;white-space:nowrap}
/* ===== phone (Android) ===== */
@media screen and (max-width:760px){
body{overflow-x:clip;font-size:15px}
.brand{display:none}
.topbar button{font-size:.78em;padding:6px 10px;min-height:38px}
.tabs{gap:4px}.tab{padding:6px 11px;font-size:.88em;min-height:38px}
.tabbar{flex-wrap:nowrap}input.pf{flex:0 0 30%;width:30%;min-width:90px}
h2{font-size:1.02em}h3{font-size:1em}
.card{grid-template-columns:1fr}.tiles{grid-template-columns:1fr 1fr}.tile b{font-size:1.15em}
.bpbox{padding:8px}.bph{gap:4px 10px}.bph[data-vit]::after{flex-basis:100%;margin-left:0}
.dxc{padding:8px 10px}
.pane .scroll table.mgrid th:first-child{min-width:120px;max-width:150px;font-size:.85em}
table.mgrid th,table.mgrid td{padding:3px 4px}
.dg>summary{padding:8px 9px;grid-template-columns:1fr 1fr;gap:4px 10px}.dg .c1,.dg .c2{grid-column:1/3}
.dg .scroll,.dg .none{margin:0 8px 8px}
ol.hist{margin:0 6px 6px}
.dstrip{gap:6px}.ds{padding:4px 9px;font-size:.8em}
.attn{padding:4px 10px 8px}
.pane .scroll{max-height:none;border-radius:8px}
.pane .scroll.tscroll{max-height:75vh}
table.otab td:nth-child(3){white-space:normal}
.gz-card{padding:10px}
details.osheet pre{font-size:.9em}
.lcards{grid-template-columns:1fr}
}
@media screen and (max-width:420px){.tiles{grid-template-columns:1fr 1fr}.topbar{gap:4px}}
"""
CSS += NEW_CSS
CSS += """
/* v3z-auto23 */
.pc-dx{display:flex;flex-wrap:wrap;gap:5px;align-items:center}.dxc{border:1px solid var(--line);background:var(--card);border-radius:10px;padding:1px 9px;font-size:.84em;overflow-wrap:anywhere}
.dxc.pri{border-color:var(--acc2);font-weight:600;background:var(--soft)}.dxc[hidden]{display:none}.dxm{border:0;background:none;color:var(--acc2);font-size:.82em;padding:2px 4px;cursor:pointer}
.pn .pos{align-self:center;font-size:.8em;opacity:.9;padding:0 4px;white-space:nowrap}.pn a.dis{opacity:.35;pointer-events:none}
.pv[data-me] .pn a{display:inline-block}.pv[data-me] .pn .pos{color:#fff}
@media(max-width:760px){.pv[data-me] .pn a{padding:8px 16px;font-size:.8em}.pv[data-me] .pn{display:flex;flex-wrap:wrap;gap:6px;align-items:center}}
.plist{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:10px;margin:6px 0 14px}
.pc{background:var(--card);border:1px solid var(--line);border-left:5px solid #778;border-radius:12px;padding:10px 12px;cursor:pointer;box-shadow:var(--shadow);min-width:0}
.pc[data-sex=F]{border-left-color:#d6479a}.pc[data-sex=M]{border-left-color:#2f6fd6}.pc:hover{background:var(--soft)}
.pc-top{display:flex;justify-content:space-between;gap:8px;align-items:baseline}.pc-name{font-weight:700;font-size:1.04em;overflow-wrap:anywhere;text-decoration:none}
.pc-sx{white-space:nowrap;color:var(--mut);font-size:.9em}.pc-sub{color:var(--mut);font-size:.88em;margin:1px 0 5px}.pc-dx{margin:3px 0 8px;overflow-wrap:anywhere}
.pc-chips,.ovst{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 8px}.ovst{margin:8px 0}
.chip{display:inline-flex;gap:5px;align-items:baseline;border:1px solid var(--line);border-radius:14px;padding:2px 10px;background:var(--soft);font-size:.86em;color:var(--mut)}
.chip b{color:var(--ink)}.chip.ab{border-color:var(--ab)}.chip.ab b{color:var(--ab)}.chip.al{border-color:var(--ab);background:var(--warnbg);color:var(--ink)}
.pc-vit{display:flex;flex-wrap:wrap;gap:6px}.vc{display:inline-flex;flex-direction:column;min-width:52px;padding:3px 9px;border:1px solid var(--line);border-radius:9px;background:var(--soft)}
.vc small{font-size:.68em;text-transform:uppercase;letter-spacing:.04em;color:var(--mut)}.vc b{font-size:.98em}.vc i{font-style:normal;font-size:.66em;color:var(--mut)}
.vc.H{border-color:var(--hi)}.vc.H b{color:var(--hi)}.vc.L{border-color:var(--lo)}.vc.L b{color:var(--lo)}.vc.x{background:none}.vc.x b{font-weight:600}
.ovnote{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:7px 11px;margin:8px 0}.ovnote span{font-size:.78em;color:var(--mut)}.ovnote b{font-weight:600}
.flb{display:none;margin-top:8px;border-color:var(--acc2);color:var(--acc2)}.ctl.fold>.row{display:none}@media(max-width:760px){.flb{display:inline-block}}
details.idc{margin:12px 0}details.idc summary{cursor:pointer;font-weight:600}details.idc summary small{font-weight:400;margin-left:6px}
.idg{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin-top:8px}.idg div{background:var(--soft);border-radius:8px;padding:5px 9px}
.idg span{display:block;font-size:.7em;color:var(--mut)}.idg b{font-weight:600;font-size:.92em;overflow-wrap:anywhere}
.pane[data-p=notes] details,.pane[data-p=drugs] details.dg,.pane[data-p=labs] .lcard{content-visibility:auto;contain-intrinsic-size:auto 90px}
.lplot .ln2{stroke:#2f6fd6}.lplot .ln.sys{stroke:#d1453b}.lplot circle.lp.sys{fill:#d1453b}.gz-t{width:100%}.gz-chip{flex:1 1 96px}.lplot circle.lp.d2{fill:#2f6fd6}
.gz-stat{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 10px}.gz-chip{flex:1 1 120px;background:var(--soft);border:1px solid var(--line);border-radius:10px;padding:6px 10px}
.gz-chip small{display:block;color:var(--mut);font-size:.72em;text-transform:uppercase;letter-spacing:.04em}.gz-chip b{font-size:.98em;overflow-wrap:anywhere}
details.earlynote{margin:8px 0;border:1px solid var(--line);border-radius:10px;padding:6px 12px;background:var(--soft)}details.earlynote summary{cursor:pointer}
details.earlynote ul{margin:6px 0 4px 18px;padding:0}details.earlynote small{color:var(--mut)}
ul.utok{list-style:none;margin:2px 0;padding:0}ul.utok li{padding:3px 0;border-bottom:1px solid var(--line)}ul.utok .by{color:var(--mut)}
.form>b{display:block;margin:6px 0 2px}
.ssub{display:block;font-weight:400;font-size:.78em;color:var(--mut);margin-top:2px;overflow-wrap:anywhere}
.ent .fld.sh,.form .fld.sh{display:inline-block;vertical-align:top;min-width:92px;margin:2px 16px 8px 0}
.form .fld.sh .txt{font-weight:600}
table.dctab td,table.dctab th{overflow-wrap:break-word;word-break:normal}
table.dctab td:first-child{min-width:120px}
tr.dayrow em{font-style:normal;color:var(--mut);font-weight:400;font-size:.85em}
@media screen and (max-width:760px){
  /* search: a round button that opens when tapped, so it never squeezes the tabs */
  input.pf{flex:0 0 40px;width:40px;min-width:0;height:38px;padding:0;border-radius:19px;text-indent:-999px;overflow:hidden;
    background:var(--card) url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='%238a94a0' stroke-width='2.4' stroke-linecap='round'><circle cx='10.5' cy='10.5' r='6.5'/><path d='M16 16l5 5'/></svg>") center/18px no-repeat}
  input.pf:focus,input.pf:not(:placeholder-shown){flex:0 0 62%;width:62%;text-indent:0;padding:0 12px;background-image:none}
  /* nurses' drug chart in the notes: one card per drug, nothing cut or broken in the middle of a word */
  .dcw{overflow:visible!important;border:0!important;background:none!important;box-shadow:none!important}
  table.dctab,table.dctab tbody{display:block;width:100%;min-width:0;border:0}
  table.dctab tr:first-child{display:none}
  table.dctab tr{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:3px 10px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:9px 11px;margin:0 0 8px}
  table.dctab td{display:block;border:0!important;padding:0!important;min-width:0!important;white-space:normal!important;background:none!important}
  table.dctab td:not(:first-child):not(.sl):not(.ex)::before{content:attr(data-l);display:block;font-size:.66em;text-transform:uppercase;letter-spacing:.04em;color:var(--mut)}
  table.dctab td:first-child,table.dctab td.sl,table.dctab td.ex{grid-column:1/-1}
  table.dctab td:first-child{font-size:1.04em}
  table.dctab td.ex:empty{display:none}
  table.dctab td.ex{color:var(--mut);font-size:.88em}
  .ent .fld.sh,.form .fld.sh{min-width:30%;margin-right:8px}
}
"""

FIX_JS = "<script>" + r"""(function(){
var D=document;
function fixH(){   // height of the first lab header row, so the second one sticks right under it
  D.querySelectorAll('table.labx').forEach(function(t){var r=t.rows[0];if(r&&r.offsetHeight)t.style.setProperty('--h1',r.offsetHeight+'px')})}
addEventListener('load',function(){fixH();setTimeout(fixH,300)});addEventListener('resize',fixH);addEventListener('hashchange',function(){setTimeout(fixH,80)});
D.addEventListener('click',function(){setTimeout(fixH,60);setTimeout(fixH,400)});
if(window.ResizeObserver){var ro=new ResizeObserver(fixH);D.querySelectorAll('table.labx').forEach(function(t){ro.observe(t)})}
})();""" + "</script>"


def ltabs_html(wdata):
    if not wdata:
        return ""
    return ("<div class=ltabs><button class=on data-lt=pts onclick=\"ltab('pts')\">Patients</button>"
            "<button data-lt=data onclick=\"ltab('data')\">📊 Data: drugs &amp; diseases</button></div>"
            "<script>function ltab(k){document.querySelectorAll('.ltabs button').forEach(function(b){b.classList.toggle('on',b.dataset.lt==k)});"
            "document.getElementById('lt-pts').hidden=k!='pts';document.getElementById('lt-data').hidden=k!='data';window.scrollTo(0,0)}</script>")


def list_data_pane(wdata, metas):
    """The 'Data' tab of the patient list: all drugs and diseases of the ward, with an 'All wards' button."""
    if not wdata:
        return ""
    pts = [{"c": p["c"], "w": p["w"], "r": p["r"], "b": p["b"], "dx": p["dx"], "dxd": p.get("dxd", []), "adm": p.get("adm", "")}
           for p in wdata["pts"]]      # no names
    rx = [{k: r[k] for k in ("p", "g", "k", "nm", "ds", "rt", "fq", "prn", "state", "s", "e")} for r in wdata["rx"]]
    blob = json.dumps({"pts": pts, "rx": rx, "here": [m["label"] for m in metas], "cur": metas[0]["ward"] if metas else ""},
                      ensure_ascii=False).replace("</", "<\\/")
    return ("<div id=lt-data hidden><p class=sub>Drug list and disease list for <b>one ward</b>, <b>🌍 every ward</b> downloaded so far, or "
            "<b>👤 one patient</b>. For a ward or every ward, pick dates to see only what was on the chart (or started / diagnosed) in them. "
            "Click a drug or disease for its patients; a patient on this page opens its sheet. Classes come from <code>drug_classes.csv</code>.</p>"
            "<div id=ld></div>"
            f"<script type='application/json' id=ldata>{blob}</script><script>{LIST_DATA_JS}</script></div>")


def export_ward_drugs(conn, sid, out):
    """WARD_DRUGS.html (+ ward_drugs.csv): the drugs of every ward and of the whole hospital, with date / disease filters."""
    row = conn.execute("SELECT fetched_at FROM snapshots WHERE id=?", (sid,)).fetchone()
    stamp = row[0][:10]
    data = ward_drug_data(conn, sid, out)
    wdir = tagged(Path(out) / "wards" / stamp)
    wdir.mkdir(parents=True, exist_ok=True)
    hd = html_dir_for(out, stamp)
    data["states"] = [[s_, STATE_LABEL.get(s_, s_)] for s_ in STATE_ORDER]
    data["link"] = (os.path.relpath(hd / "ALL_PATIENTS.html", wdir).replace(os.sep, "/") if hd else "")
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    body = (f"<h1>Ward drugs: every ward and the whole hospital</h1>"
            f"<p class=sub>Data as of {E(stamp)}. Drugs belong to the patient's latest known ward. Classes come from "
            f"<code>drug_classes.csv</code> in the output folder (edit it to add or move a drug; anything not listed is shown A-Z under "
            f"'{UNCLASSIFIED}').</p><div id=wd></div><script type='application/json' id=wdata>{blob}</script><script>{WARD_JS}</script>")
    target = save_file(wdir / "WARD_DRUGS.html", page("Ward drugs", body))
    flat = [[data["pts"][r["p"]]["w"], r["k"], r["g"], r["nm"], data["pts"][r["p"]]["c"], "; ".join(data["pts"][r["p"]]["dx"]), r["ds"], r["rt"], r["fq"],
             r["s"], r["e"], r["state"]] for r in data["rx"]]
    csv_path = resolve_path(wdir / "ward_drugs.csv")
    if csv_path:
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Ward", "Class", "Drug", "Prescription", "Patient", "Disease", "Dose", "Route", "Frequency", "From", "To", "State"])
            w.writerows(flat)
    return [str(wdir / "WARD_DRUGS.html") + "  (all wards + whole hospital; classes in drug_classes.csv)"]


def pt_codes_by_uuid(out):
    """{uuid: [every code the patient ever had]} from pt_map.csv (older runs used Pt-001 style codes for the file folders)."""
    m = {}
    path = Path(out) / "pt_map.csv"
    if path.exists():
        with open(path, newline="") as f:
            for row in csv.reader(f):
                if len(row) == 2:
                    m.setdefault(row[1], []).append(row[0])
    return m


def _free_name(folder, name):
    p = Path(folder) / name
    if not p.exists():
        return name
    stem, ext = os.path.splitext(name)
    for i in range(2, 100):
        if not (Path(folder) / f"{stem}_{i}{ext}").exists():
            return f"{stem}_{i}{ext}"
    return name


def reconcile_files(conn, out, sid, pts, uuid_of):
    """Make the saved files and the file lists agree (run by every build, no server needed):
       - files saved earlier under an old patient code folder (Pt-001 ...) are moved into the patient's folder
       - names are corrected: right extension (from the file's bytes) and the current  date_ID_name_label_file  pattern
       - a list entry whose file is missing is linked to the file found on disk
       - files on disk that no entry knows about are added to the list, so the Images tab shows them.
       Every older snapshot of the patient is updated with the new names too."""
    out = Path(out)
    codes = pt_codes_by_uuid(out)
    total = {"renamed": 0, "moved": 0, "linked": 0, "added": 0}
    for code, meta, data, files in pts:
        try:
            main = out / "files" / file_dirname(meta, code)
            dirs = [main] + [out / "files" / safe(c) for c in [code] + codes.get(uuid_of.get(code, ""), [])]     # old ID-only folders too
            dirs = [d for d in dict.fromkeys(dirs) if d.is_dir()]
            if not dirs:
                continue
            rename = {}                                   # old name -> new name (inside the patient's folder)
            pid, pname = safe(meta.get("patient_id") or code), safe(meta.get("name") or "Unknown")
            # 1. move everything into the one folder, fix extensions
            for d in dirs:
                for f in sorted(d.iterdir()):
                    if not f.is_file() or f.name.startswith(".") or f.suffix == ".part":
                        continue
                    head = f.read_bytes()[:16]
                    real = sniff_ext(head)
                    stem, ext = os.path.splitext(f.name)
                    name = f.name
                    if real and ext.lower() not in FILE_EXTS:
                        name = stem + real if ext == "" else f.name + real
                    elif real in (".jpg", ".png", ".gif", ".webp", ".pdf") and ext.lower() != real and not (real == ".jpg" and ext.lower() in (".jpeg", ".jfif")):
                        name = stem + real
                    if d != main or name != f.name:
                        main.mkdir(parents=True, exist_ok=True)
                        if (main / name).exists() and (main / name).stat().st_size == f.stat().st_size and (main / name) != f:
                            f.unlink()                    # identical copy already there
                        else:
                            new = _free_name(main, name)
                            f.rename(main / new)
                            name = new
                        total["moved" if d != main else "renamed"] += 1
                    rename[f.name] = name
            for d in dirs:                                   # old folders that are empty now
                if d != main:
                    try:
                        d.rmdir()
                    except OSError:
                        pass
            if not main.is_dir():
                continue
            on_disk = {f.name for f in main.iterdir() if f.is_file()}
            # 2. entries -> files
            used = set()
            for w in files:
                cur = w.get("file")
                found = None
                if cur:
                    cur = rename.get(cur, cur)
                    found = cur if cur in on_disk else None
                if not found and w.get("rel"):
                    base = re.sub(r"[^\w.\-]+", "_", os.path.splitext(os.path.basename(w["rel"]))[0]).strip("_")
                    cands = sorted(n for n in on_disk if base and os.path.splitext(n)[0].endswith(base) and n not in used)
                    if cands:
                        found = cands[0]
                        total["linked"] += 1
                if not found:
                    w["file"] = None
                    continue
                std = saved_name(w, pid, pname, (main / found).read_bytes()[:16], "") if w.get("rel") else found
                if std != found:                          # the current naming pattern
                    new = _free_name(main, std)
                    (main / found).rename(main / new)
                    for k_, v_ in list(rename.items()):      # chain: original name -> intermediate -> final
                        if v_ == found:
                            rename[k_] = new
                    rename[found] = new
                    on_disk.discard(found); on_disk.add(new)
                    found = new
                    total["renamed"] += 1
                w["file"] = found
                used.add(found)
            # 3. files nobody lists
            for n in sorted(on_disk - used):
                mt = datetime.fromtimestamp((main / n).stat().st_mtime).strftime("%Y-%m-%d")
                dm = re.match(r"(\d{4}-\d{2}-\d{2})_", n)
                files.append({"kind": "file", "rel": "", "label": "Saved file", "date": dm.group(1) if dm else mt, "file": n})
                total["added"] += 1
            # 4. save the names into every snapshot of this patient
            for sid_, fj in conn.execute("SELECT snapshot_id, files_json FROM patients WHERE code=?", (code,)).fetchall():
                lst = json.loads(fj or "[]") if sid_ != sid else files
                if sid_ != sid:
                    relmap = {w["rel"]: w["file"] for w in files if w.get("rel") and w.get("file")}
                    for w in lst:
                        if w.get("rel") in relmap:                # same Bahmni file -> same saved file
                            w["file"] = relmap[w["rel"]]
                        elif w.get("file") and w["file"] in rename:
                            w["file"] = rename[w["file"]]
                conn.execute("UPDATE patients SET files_json=? WHERE snapshot_id=? AND code=?", (json.dumps(lst, default=str), sid_, code))
        except Exception as e:
            print(f"  (files of {code}: could not be tidied: {str(e)[:80]})", flush=True)
    conn.commit()
    if any(total.values()):
        print("  image files: " + ", ".join(f"{v} {k}" for k, v in total.items() if v), flush=True)
    return total


_T_BUILD0 = time.time()


_IMG_HAVE = None          # {"<folder>/<file>"} present in the html folder after bundle_images (None = not checked)


def bundle_images(out, hdir, pts):
    """Copy every saved image / document into <html folder>/files/, so the pages and their pictures travel together
    (copy the whole html folder to the phone and the Images tab works; before, the pages pointed to ../../files outside it)."""
    global _IMG_HAVE
    _IMG_HAVE = set()
    copied = missing = 0
    anywhere = {}                                    # file name -> path, built once, only if something is missing
    for code, meta, data, files in pts:
        dn = file_dirname(meta, code)
        for f in files or []:
            fn = f.get("file")
            if not fn:
                continue
            src = Path(out) / "files" / dn / fn
            dst = Path(hdir) / "files" / dn / fn
            if not src.exists():
                if not anywhere:                     # the picture may sit in an older / renamed patient folder
                    try:
                        for p_ in (Path(out) / "files").rglob("*"):
                            if p_.is_file():
                                anywhere.setdefault(p_.name, p_)
                    except OSError:
                        pass
                    anywhere.setdefault("", None)
                if anywhere.get(fn):
                    src = anywhere[fn]
                elif dst.exists() and dst.stat().st_size > 0:
                    _IMG_HAVE.add(f"{dn}/{fn}")      # only the html copy is left: still fine
                    continue
                else:
                    missing += 1
                    continue
            try:
                if dst.exists() and dst.stat().st_size == src.stat().st_size:
                    _IMG_HAVE.add(f"{dn}/{fn}")
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                _IMG_HAVE.add(f"{dn}/{fn}")
                copied += 1
            except Exception as e:
                print(f"  (image {fn}: not copied into the html folder: {str(e)[:60]})", flush=True)
    print(f"  images in the html folder: {copied} copied" + (f", {missing} not found in {Path(out) / 'files'}" if missing else ""), flush=True)



# ---------------------------------------------------------------- where does the time go? (auto15) ----
_MY_FILE = (lambda: None).__code__.co_filename
_SKIP_NAMES = {"start", "finish", "_run", "step", "<module>", "<lambda>", "<genexpr>", "<listcomp>", "wrap", "_render_one", "build_views", "cmd_build", "main",
               "render_all_patients", "render_patient", "_one_patient", "w"}


class _Sampler:
    """A tiny sampling profiler (no slow-down): every 50 ms it notes which of this script's functions are running."""

    def __init__(self, every=0.05):
        self.c, self.n, self.every, self.stop = {}, 0, every, False

    def start(self):
        import threading
        self.tid = threading.get_ident()
        self.t = threading.Thread(target=self._run, daemon=True)
        self.t.start()
        return self

    def _run(self):
        while not self.stop:
            fr = sys._current_frames().get(self.tid)
            seen = set()
            while fr is not None:
                co = fr.f_code
                if co.co_filename == _MY_FILE:
                    seen.add(co.co_name)
                fr = fr.f_back
            for k in seen:
                self.c[k] = self.c.get(k, 0) + 1
            self.n += 1
            time.sleep(self.every)

    def finish(self, k=6):
        self.stop = True
        top = sorted(((v, n) for n, v in self.c.items() if n not in _SKIP_NAMES), reverse=True)[:k]
        return ", ".join(f"{n} {100 * v // max(1, self.n)}%" for v, n in top) if self.n >= 10 else ""


_PTS_G = _HDIR_G = None
_SIB_JSON = "[]"
_WARDS_JSON = "[]"        # [[ward, patients on this page, patients in the database]] for the Ward button
PT_NAV_JS = r"""(function(){var pv=document.querySelector('.pv');if(!pv||document.getElementById('listview')||!pv.dataset.me)return;
var root=pv.dataset.root||'',me=pv.dataset.me,back=pv.querySelector('.pn .back'),pr=pv.querySelector('.pn .prev'),nx=pv.querySelector('.pn .next'),sib=[],ord=null,filt=false;
try{sib=JSON.parse(pv.dataset.sib||'[]')}catch(e){}
try{var o=JSON.parse(localStorage.getItem('rs_ord')||'null');if(o&&o.day==pv.dataset.day&&o.list.some(function(x){return x[1]==me})){ord=o.list;filt=!!o.filtered}}catch(e){}
var L=ord||sib,i=L.findIndex(function(x){return x[1]==me});
function lk(x){return root+x[1].split('/').map(encodeURIComponent).join('/')}
if(back)back.href=root+(pv.dataset.list||'PHONE.html');
if(pr){if(i>0){pr.href=lk(L[i-1]);pr.title='Previous: '+L[i-1][0]}else{pr.classList.add('dis');pr.removeAttribute('href')}}
if(nx){if(i>=0&&i<L.length-1){nx.href=lk(L[i+1]);nx.title='Next: '+L[i+1][0]}else{nx.classList.add('dis');nx.removeAttribute('href')}}
var pn=pv.querySelector('.pn');if(pn&&i>=0){var s=document.createElement('span');s.className='pos';s.textContent=(i+1)+' / '+L.length+(filt?' \u00b7 filtered':'');pn.insertBefore(s,nx)}
})();"""
_FP_SENTINEL = "\x01FP\x01"


def _render_one(i):
    """Patient i: render once, write its own page; return (i, list-copy body, page MB, build s, save s, slowest parts)."""
    code, meta, data, files = _PTS_G[i]
    hdir = _HDIR_G
    smp = _Sampler().start()
    t0 = time.time()
    folder = patient_folder(hdir, meta)
    folder.mkdir(parents=True, exist_ok=True)
    dual = lazify(dualize_html(render_patient(code, data, files, _FP_SENTINEL, meta)))
    me = os.path.relpath(folder / (html_stem(meta) + ".html"), hdir).replace(os.sep, "/")
    dual = dual.replace(f"<div class=pv data-code='{code}'>", f"<div class=pv data-code='{code}' data-day='{E(hdir.name, quote=True)}' "
                        f"data-root='{E(os.path.relpath(hdir, folder).replace(os.sep, '/') + '/', quote=True)}' data-me='{E(me, quote=True)}' "
                        f"data-list='{'PHONE.html' if PHONE_MODE else 'ALL_PATIENTS.html'}' data-sib='{E(_SIB_JSON, quote=True)}'>", 1)
    t1 = time.time() - t0
    h = page(code, dual.replace(_FP_SENTINEL, rel_prefix(hdir / "files", folder)) + "<script>window.WARDS=" + _WARDS_JSON + "</script><script>" + PT_NAV_JS + "</script>", dual=False)
    save_file(folder / (html_stem(meta) + ".html"), h)
    body = "" if PHONE_MODE else dual.replace(_FP_SENTINEL, rel_prefix(hdir / "files", hdir))      # the list copy is only for the combined pages
    return i, body, len(h) / 1e6, t1, time.time() - t0 - t1, smp.finish()


def _jobs(n):
    env = os.environ.get("BAHMNI_JOBS")
    if env and env.isdigit():
        return max(1, min(int(env), n))
    if LOW_MEM or os.name != "posix":
        return 1
    try:
        free, _tot = mem_mb()
    except Exception:
        free = None
    if not free:
        return 1
    return max(1, min(os.cpu_count() or 1, 4, n, int(free // 900)))      # one more page at a time only per ~900 MB of free RAM


def render_all_patients(pts, hdir):
    """-> {patient index: list-copy body}; each patient page is written on the way."""
    global _PTS_G, _HDIR_G, _SIB_JSON
    _PTS_G, _HDIR_G = pts, hdir
    ms = sorted((p[1] for p in pts), key=lambda m: (natkey(m["ward"]), natkey(m["section"]), natkey(m["room"]), natkey(m["bed"])))
    set_rel(hdir, ms)
    _SIB_JSON = json.dumps([[shown_name(m), m["rel"]] for m in ms], ensure_ascii=False)
    n, res, t0 = len(pts), {}, time.time()

    def report(r, k):
        res[r[0]] = r[1]
        print(f"    patient {k}/{n}: built {r[3]:.1f}s, saved {r[4]:.1f}s, {r[2]:.1f} MB  [{time.time() - t0:.0f}s]"
              + (f"\n      time went to: {r[5]}" if r[5] else ""), flush=True)

    jobs = _jobs(n)
    if jobs > 1 and n > 1:
        try:
            import multiprocessing as mp
            print(f"  building the pages in {jobs} parallel processes (BAHMNI_JOBS=1 to turn this off) ...", flush=True)
            _MEMO.clear()
            gc.collect()
            gc.freeze()
            with mp.get_context("fork").Pool(jobs) as pool:
                for r in pool.imap_unordered(_render_one, range(n)):
                    report(r, len(res) + 1)
        except Exception as e:
            print(f"  (parallel build stopped: {str(e)[:90]}; the rest is built one by one)", flush=True)
    for i in range(n):
        if i in res:
            continue
        report(_render_one(i), len(res) + 1)
        _MEMO.clear()                                  # auto15: this patient's derived data is not needed again -> RAM stays flat
        _FLATC.clear()
        _FLATC_N[0] = 0
    return res


def build_views(conn, sid, out, views, base="", chart_links=False):
    row = conn.execute("SELECT fetched_at, base FROM snapshots WHERE id=?", (sid,)).fetchone()
    if not row:
        sys.exit(f"No snapshot {sid} in the database.")
    stamp, base = row[0][:10], base or row[1] or ""
    global AS_OF, RUN_TAG, PROFILE_BASE, DRUG_RULES, _T_BUILD0, _WARDS_JSON
    _T_BUILD0 = time.time()
    gc.set_threshold(200000, 50, 50)          # far fewer garbage-collector passes while millions of small objects are built
    DRUG_RULES = load_drug_classes(out)
    PROFILE_BASE = base.rstrip("/")
    RUN_TAG = pick_run_tag([p for v, p in (("html", out / "html" / stamp), ("case", out / "case" / stamp), ("drugs", out / "drugs" / stamp),
                                           ("data", out / "data" / f"snapshot_{sid}_{stamp}"), ("wards", out / "wards" / stamp),
                                           ("pdf", out / "pdf" / stamp)) if v in views])
    if RUN_TAG:
        print(f"Earlier files for {stamp} already exist: this save goes into new folder(s) ending in '{RUN_TAG}' (nothing overwritten).")
    AS_OF = stamp                      # the grid / day counts are measured from the day the data was downloaded
    _DV.clear()
    pts = load_snapshot(conn, sid)
    uuid_of = {code: u for u, code in load_map(out / "pt_map.csv").items()}
    for code, meta, data, files in pts:                 # the short unique id used in the file names
        meta["uid"] = (uuid_of.get(code) or "")[:8]
    reconcile_files(conn, out, sid, pts, uuid_of)         # saved images: right folder, right names, listed in the Images tab
    CHART_LINKS.clear()
    if chart_links:
        CHART_LINKS.update({c: f"{base.rstrip('/')}/bahmni/clinical/index.html#/default/patient/{u}/dashboard"
                            for c, u in uuid_of.items()})
    done = []
    filled = []

    def fill():       # make sure the drug state / who / dates columns are filled from the stored raw record (once per build)
        if not filled:
            for code, meta, data, files in pts:
                save_patient(conn, sid, code, meta, data, files)
            conn.commit()
            filled.append(1)

    if "html" in views:
        fill()
        wdata = ward_drug_data(conn, sid, out)      # every ward downloaded so far, for the 'Data' tab
        _wc, _wt = {}, {}
        for _c, _m, _d, _f in pts:
            _wc[_m["ward"]] = _wc.get(_m["ward"], 0) + 1
        for _p in wdata["pts"]:
            _wt[_p["w"]] = _wt.get(_p["w"], 0) + 1
        _WARDS_JSON = json.dumps([[w, _wc.get(w, 0), max(_wt.get(w, 0), _wc.get(w, 0))] for w in sorted(set(_wc) | set(_wt), key=natkey)],
                                 ensure_ascii=False).replace("</", "<\\/")
        hdir = tagged(out / "html" / stamp)
        hdir.mkdir(parents=True, exist_ok=True)
        metas, bodies = [], {}
        _t0 = time.time()
        print(f"  [{_t0 - _T_BUILD0:5.0f}s] data loaded, copying images ...", flush=True)
        bundle_images(out, hdir, pts)
        print(f"  [{time.time() - _T_BUILD0:5.0f}s] images done, writing {len(pts)} patient pages ...", flush=True)
        _res = render_all_patients(pts, hdir)
        for _i, (code, meta, data, files) in enumerate(pts):
            bodies[code] = _res[_i]
            metas.append(meta)
        del _res
        print(f"  [{time.time() - _T_BUILD0:5.0f}s] writing the combined pages ...", flush=True)
        build_pages(hdir, metas, bodies, base.rstrip("/"), {c: uuid_of.get(c, "") for c in bodies}, wdata)
        write_ward_lists(hdir, metas)
        write_phone_index(hdir, metas, hdir.name, "../../DAYS.html")
        print(f"  [{time.time() - _T_BUILD0:5.0f}s] html done", flush=True)
        done.append(f"{hdir / 'PHONE.html'}  (the phone list: each card opens one patient)" if PHONE_MODE
                    else f"{hdir / 'ALL_PATIENTS.html'}  (also MALE_/FEMALE_PATIENTS.html; phone list: PHONE.html)")
    if "md" in views:
        write_notes(out / "notes", pts)
        done.append(f"{out / 'notes' / 'INDEX.md'}")
    if "drugs" in views:
        fill()
        export_drugs(conn, sid, out)
    if "wards" in views:
        if not ({"drugs", "data"} & set(views)):           # make sure the drug state / dates are filled from the stored raw record
            fill()
        done += export_ward_drugs(conn, sid, out)
    if "data" in views:
        if "drugs" not in views:                   # make sure the v3b columns (state, given_by ...) are filled
            fill()
        export_data(conn, sid, out, text=not NO_TEXT, encoding=DATA_ENCODING)
    if "case" in views:
        fill()
        cdir_, f_all_, made_ = write_case_files(out, pts, stamp)
        done.append(f"{f_all_}  (+ CASE_<patient>.md for each of the {len(made_)} patients)")
    if "pdf" in views:
        if not ({"drugs", "data"} & set(views)):           # fill who / state / timeline from the stored raw record
            fill()
        print("Making PDFs ...", flush=True)
        for m_ in export_round_pdf(pts, out, stamp) + export_drugs(conn, sid, out, {"pdf"}):
            done.append(m_)
    for d_ in done:
        print("Open:", d_)



# ------------------------------------------------------------ CASE PACK ----
# One compact, de-identified Markdown file per patient (+ CASES_ALL.md with everyone) in the order of a case presentation.
# Plain text is the easiest thing to upload to Claude: headings, short tables, exact note text in fenced blocks.
CASE_LAB_KEEP = 0          # 0 = every result of every test (--case-labs N keeps only the newest N per test)


def _case_vitals(d):
    return vitals_by_time(d)              # one source for every page: the case pack used to rebuild its own, shorter series


def _case_labs_md(d):
    rows = lab_list(d)
    if not rows:
        return ["_None recorded_", ""]
    L, panels = [], {}
    for r in sorted(rows, key=lambda r: (r["trk"] if r.get("trk") is not None else 10 ** 6, r["ord"])):   # Bahmni's order
        panels.setdefault(r["panel"], {}).setdefault(r["test"], []).append(r)
    L.append("Flags: H = high, L = low, A = abnormal (no range). Sent = time requested, Resulted = time reported.")
    L.append("")
    for panel in panels:            # dict keeps the server's order (first appearance), not alphabetical
        L += [f"### {panel}", ""]
        trs = []
        for test in panels[panel]:
            rs = sorted(panels[panel][test], key=lambda r: r["got"] or r["sent"], reverse=True)
            if CASE_LAB_KEEP:
                rs = rs[:CASE_LAB_KEEP]
            for r in rs:
                trs.append([test, r["res"] + (" (outside lab)" if r["ext"] else ""), r["flag"], r["unit"], r["rng"], r["sent"], r["got"]])
        L += [md_table(["Test", "Result", "Flag", "Unit", "Reference", "Sent", "Resulted"], trs)]
    return L


def render_case_md(code, d, meta, files=None):
    sex = {"M": "Male", "F": "Female"}.get(str(meta.get("sex") or "?")[:1].upper(), "?")
    place = " / ".join(x for x in (meta.get("ward"), meta.get("section"), meta.get("room"), ("Bed " + str(meta["bed"])) if meta.get("bed") else "") if x)
    head = f"# CASE {code} · {sex} · {meta.get('age', '?')}y" + (f" · {place}" if place else "")
    if meta.get("admitted"):
        head += f" · admitted {str(meta['admitted'])[:10]} (hospital day {admit_day(meta['admitted'])})"
    L = [head, f"_De-identified. Data downloaded {now_local():%Y-%m-%d %H:%M}. 'Not recorded' means nothing was found in Bahmni, not that it was normal._", ""]

    g = glance_data(d)
    dx_working = [(n_, t) for n_, t in g["dx"] if "RULED" not in t.upper()]
    dx_ruled = [(n_, t) for n_, t in g["dx"] if "RULED" in t.upper()]
    fmt_dx = lambda lst: "; ".join(f"{n_}" + (f" ({t})" if t else "") for n_, t in lst)
    labs_ = lab_list(d)                                    # SAME rule as the lab tables below: out of range OR flagged abnormal by the lab
    last_ = max([r["got"][:10] or r["sent"][:10] for r in labs_] or [""])
    abn_ = [f"{r['test']}: {r['res']} {r['unit']}".strip() + f" ({r['flag']})" for r in labs_ if r["flag"] and (r["got"][:10] or r["sent"][:10]) == last_]
    L += ["## 1. Summary",
          "- **Working diagnoses:** " + (fmt_dx(dx_working) or "not recorded"),
          "- **Ruled out:** " + (fmt_dx(dx_ruled) or "none recorded"),
          "- **Active drugs:** " + ("; ".join(g["drugs"]) or "none active"),
          "- **Abnormal labs" + (f" (latest results, {last_})" if last_ else "") + ":** " + ("; ".join(abn_) or "none"),
          "- **Allergy / key history:** " + ("; ".join(g["allergy"]) or "not recorded"), ""]

    topics = md_topics(d)                       # CC, HPI, history, exam, assessment/plan: latest first, exact spacing kept
    topics[0] = "## 2. Clinical notes (latest first)"
    L += topics + [""]

    vit = _case_vitals(d)
    cols = [l for l, _ in VITALS if any(l in v for v in vit.values())]
    L += ["## 3. Vitals (newest first)",
          md_table(["Time"] + cols, [[dt] + [vit[dt].get(x, "") for x in cols] for dt in sorted(vit, reverse=True)]) if cols else "_None recorded_\n", ""]
    _vf = vitals_flagged(d)
    if _vf:
        L += ["_Readings outside the expected range (kept as entered; not charted):_", md_table(["Time", "Vital", "Value"], [list(_r) for _r in _vf]), ""]

    L += ["## 4. Investigations", "### Laboratory results (newest first)", ""] + _case_labs_md(d)
    orows = []
    for tname, lst in (d.get("orders") or {}).items() if isinstance(d.get("orders"), dict) else []:
        for o in (lst if isinstance(lst, list) else lst.get("results", []) if isinstance(lst, dict) else []):
            if isinstance(o, dict):
                orows.append([ts(o.get("dateCreated") or o.get("orderDate") or o.get("effectiveStartDate")), tname,
                              (o.get("concept") or {}).get("name") or o.get("conceptName") or o.get("display") or "?",
                              o.get("action"), o.get("commentToFulfiller") or o.get("instructions")])
    L += ["### Orders: radiology, procedures, other investigations", md_table(["Date", "Type", "Order", "Action", "Comment"], sorted(orows, reverse=True)), ""]
    if files:
        L += ["### Images and documents on file (not included here: describe or paste findings if needed)"]
        L += [f"- {f.get('date', '')} · {f.get('label', '')}" for f in files] + [""]

    L += ["## 5. Diagnoses (all recorded)", md_table(["Date", "Diagnosis", "Order", "Certainty", "Status", "Comment"], all_diagnoses(d)), ""]

    L.append("## 6. Drugs")
    orders, events = drug_view(d)
    for st in STATE_ORDER:
        grp = [x for x in orders if x["state"] == st]
        if not grp:
            continue
        L.append(f"### {STATE_LABEL[st]} ({len(grp)})")
        for x in grp:
            L.append(f"- **{x['name']}** {(x['form'] + ' ' + x['strength']).strip()}{' (PRN)' if x['as_needed'] else ''} · {_dose_line(x) or '–'}"
                     + (f" · last given {x['last_given']}" if x["last_given"] else "")
                     + (f" · {x['history'][-1][1]} {x['history'][-1][0]}" if st in ("ON HOLD", "STOPPED") and x["history"] else ""))
        L.append("")
    if not orders:
        L += ["_No drug orders recorded_", ""]
    sheets = order_sheets(d)
    if sheets:
        L += [f"### Doctor's latest order sheet ({sheets[0][0]})", "", md_fence(sheets[0][3] or " · ".join(sheets[0][2])), ""]

    tl = timeline_md(d).split("\n")
    L += ["## 7. Course in hospital (newest first, every entry)"] + tl + [""]

    counts, errs = check_summary(d)
    L += ["## 8. Data completeness"] + ([f"- ⚠ {x}" for x in errs] or ["- No download errors"])
    return "\n".join(L).rstrip() + "\n"


def write_case_files(out, pts, stamp, only=None):
    """case/<date>/CASE_<code>.md for every patient and CASES_ALL.md (index + all patients in one file)."""
    cdir = tagged(out / "case" / stamp)
    cdir.mkdir(parents=True, exist_ok=True)
    made, allparts, index = [], [], []
    for code, meta, data, files in sorted(pts, key=lambda p: natkey(p[0])):
        if only and code not in only:
            continue
        text = render_case_md(code, data, meta, files)
        save_file(cdir / f"CASE_{safe(code)}.md", text)
        made.append(code)
        allparts.append(text)
        sexw = {"M": "M", "F": "F"}.get(str(meta.get("sex") or "?")[:1].upper(), "?")
        index.append(f"| {code} | {sexw} {meta.get('age', '?')}y | {meta.get('ward', '')} {meta.get('room', '')} {('bed ' + str(meta['bed'])) if meta.get('bed') else ''} | {meta.get('day', '')} | {meta.get('primary', '')} |")
    head = [f"# CASES {stamp} ({len(made)} patients)", "", "| Patient | Age/sex | Place | Day | Primary diagnosis |", "|---|---|---|---|---|"] + index + ["", "---", ""]
    f_all = save_file(cdir / "CASES_ALL.md", "\n".join(head) + "\n\n---\n\n".join(allparts))
    return cdir, f_all, made


def cmd_case(a):
    """Case-presentation files from the database (no server needed)."""
    out = Path(a.out)
    conn = open_db(a.db or out / "master.db")
    sid = a.snapshot or latest_snapshot(conn)
    if not sid:
        sys.exit("The database is empty: run 'fetch' first.")
    globals()["CASE_LAB_KEEP"] = a.case_labs
    only = {x.strip() for x in a.patient.split(",") if x.strip()} if a.patient else None
    stamp = conn.execute("SELECT fetched_at FROM snapshots WHERE id=?", (sid,)).fetchone()[0][:10]
    globals()["AS_OF"] = stamp
    globals()["RUN_TAG"] = pick_run_tag([out / "case" / stamp])
    globals()["DRUG_RULES"] = load_drug_classes(out)
    _DV.clear()
    pts = load_snapshot(conn, sid)
    for code, meta, data, files in pts:
        save_patient(conn, sid, code, meta, data, files)       # fills drug state / who / timeline from the stored record
    conn.commit()
    cdir, f_all, made = write_case_files(out, pts, stamp, only)
    if only and not made:
        sys.exit("No patient with that code in this snapshot. Codes look like Pt-001 (see pt_map.csv / INDEX.md).")
    print(f"{len(made)} case file(s) in {cdir}")
    print(f"Upload this ONE file to Claude: {f_all}")


# -------------------------------------------------------------- commands ----
def add_server_args(p):
    p.add_argument("--base", required=True, help="e.g. https://192.168.10.6")
    p.add_argument("--patients", help="file with patient links/UUIDs instead of a ward")
    p.add_argument("--patient-id", help="download only these patients by patient ID, e.g. 1856871 (comma separated for several)")
    p.add_argument("--ward", help='ward name hint, e.g. "Medical Ward 9"')
    p.add_argument("--admission", help='bed-management ward name(s), comma separated')
    p.add_argument("--all-wards", action="store_true", help="include every admission ward")
    p.add_argument("--ward-uuid")
    p.add_argument("--list-query", help="exact query copied from the Bahmni ward list")
    p.add_argument("--debug", action="store_true")
    p.add_argument("--timeout", type=int, default=180, help="read timeout seconds (default 180)")
    p.add_argument("--verify-tls", action="store_true")
    p.add_argument("--workers", type=int, help="parallel requests (default: chosen by the self-test)")
    p.add_argument("--obs-workers", type=int, help="parallel pages of the big observation list (default: chosen by the self-test)")
    p.add_argument("--obs-page", type=int, help="rows per page of the big observation list (default: chosen by the self-test)")
    p.add_argument("--status-every", type=int, default=15, metavar="SECONDS",
                   help="print a status line whenever nothing else was printed for this many seconds (default 15; 0 = off)")
    p.add_argument("--no-tune", action="store_true", help="skip the self-test of the server (the device is still checked)")
    p.add_argument("--retune", action="store_true", help="test the server again even if a test from the last 12 hours is on file")
    p.add_argument("--low-memory", action="store_true", help="smallest pages, 2 workers: for phones / small computers")


def connect(a):
    if not a.verify_tls:
        urllib3.disable_warnings()
    api = Bahmni(a.base, a.verify_tls, a.timeout)
    api.check_reachable()
    user = getattr(a, "user", None) or USERNAME
    pw = getattr(a, "password", None) or PASSWORD
    if not user:
        user = ask("Bahmni username: ").strip()
    if not pw:
        pw = getpass.getpass("Bahmni password (input hidden): ")
    if not user or not pw:
        sys.exit("A personal Bahmni username and password are required; no shared credentials are bundled.")
    for attempt in range(1, 4):
        try:
            api.login(user, pw)
            STATUS.phase = "looking up wards"
            STATUS.start(api, getattr(a, "status_every", 15))      # status lines from now on, also while the ward list loads
            return api
        except LoginError as e:
            print(f"  LOGIN ERROR: username or password not accepted ({e}).", flush=True)
            if attempt == 3 or not sys.stdin.isatty():
                sys.exit("Login failed: check your personal Bahmni username/password; do not put shared credentials in the source file.")
            print(f"  Please type them again (try {attempt + 1} of 3).", flush=True)
            user = ask(f"Username [{user}]: ").strip() or user
            STATUS.quiet = True
            try:
                pw = getpass.getpass("Password: ")
            finally:
                STATUS.quiet = False


def pick_patients(api, a):
    place_of = {}
    if getattr(a, "patient_id", None):
        ward_of = {}
        for ident in [x.strip() for x in a.patient_id.split(",") if x.strip()]:
            res = api.get("patient", identifier=ident, v="custom:(uuid,identifiers:(identifier))").get("results", [])
            exact = [r["uuid"] for r in res if any(str(i.get("identifier", "")).split("_")[0] == ident for i in r.get("identifiers", []))]
            found = exact or [r["uuid"] for r in res]
            if not found:
                print(f"  patient ID {ident}: not found")
            for u in found[:1]:
                ward_of[u] = "Listed patients"
    elif a.patients:
        ward_of = {u: "Listed patients" for u in dict.fromkeys(UUID.findall(Path(a.patients).read_text()))}
    else:
        wards = choose_wards(api, a.ward, a.admission, a.ward_uuid, a.all_wards, auto=getattr(a, "demo_pick", False))
        ward_of = find_patients_in_wards(api, wards, a.list_query, a.debug, place_of)
    return ward_of, place_of


def next_pt_code(conn, pmap):
    """Next free sequential code Pt-001, Pt-002 ... (never reuses a number already in the database or pt_map.csv)."""
    used = [r[0] for r in conn.execute("SELECT code FROM patients")] + list(pmap.values())
    nums = [int(m[1]) for c in used for m in [re.fullmatch(r"Pt-(\d+)", str(c))] if m]
    code = f"Pt-{max(nums, default=0) + 1:03d}"
    pmap[f"__pt__{code}"] = code        # reserve it for this run
    return code


# =============================================================== self-test: device + server ====
PROFILE_MAX_AGE = 12 * 3600      # a server test is reused for 12 hours (--retune tests again)


def is_termux():
    return bool(os.environ.get("TERMUX_VERSION")) or "com.termux" in os.environ.get("PREFIX", "") \
        or os.path.isdir("/data/data/com.termux/files")


def _meminfo_mb(key):
    try:
        with open("/proc/meminfo", encoding="ascii", errors="ignore") as f:
            for line in f:
                if line.startswith(key):
                    return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def mem_mb():
    """(free MB, total MB); None where the system does not say. Respects container / cgroup limits."""
    avail, total = _meminfo_mb("MemAvailable:"), _meminfo_mb("MemTotal:")
    if avail is None:                       # older Android kernels: free + buffers + page cache is what can be given back
        parts = [_meminfo_mb(k) for k in ("MemFree:", "Buffers:", "Cached:")]
        if parts[0] is not None:
            avail = sum(p or 0 for p in parts)
    if avail is None:
        try:
            ps = os.sysconf("SC_PAGE_SIZE")
            avail = os.sysconf("SC_AVPHYS_PAGES") * ps // 2**20
            total = os.sysconf("SC_PHYS_PAGES") * ps // 2**20
        except (ValueError, OSError, AttributeError):
            pass
    if avail is None:
        try:
            import psutil                   # optional: only used where /proc/meminfo and sysconf give nothing
            vm = psutil.virtual_memory()
            avail, total = vm.available // 2**20, vm.total // 2**20
        except Exception:
            pass
    for p, used in (("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current"),
                    ("/sys/fs/cgroup/memory/memory.limit_in_bytes", "/sys/fs/cgroup/memory/memory.usage_in_bytes")):
        try:
            v = Path(p).read_text().strip()
            if v.isdigit() and int(v) < 2**50:
                lim = int(v) // 2**20
                if total is None or lim < total:
                    total = lim
                try:
                    left = lim - int(Path(used).read_text().strip()) // 2**20     # what the container may still use
                except (OSError, ValueError):
                    left = lim
                avail = left if avail is None else min(avail, left)
        except OSError:
            pass
    return avail, total


def cpu_count():
    try:
        return max(1, len(os.sched_getaffinity(0)))
    except (AttributeError, OSError):
        return max(1, os.cpu_count() or 1)


def _sample_json(n_bytes):
    row = {"uuid": "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0", "display": "Systolic blood pressure", "value": 120,
           "obsDatetime": "2026-10-05T11:25:30.094+0300", "concept": {"uuid": "a", "name": "Systolic"}, "comment": None}
    out, size, i = [], 0, 0
    while size < n_bytes:
        r = dict(row, value=100 + i % 60, uuid=f"{i:08x}-4b5a-6978-8796-a5b4c3d2e1f0")
        t = json.dumps(r)
        out.append(t)
        size += len(t)
        i += 1
    return "\n".join(out).encode()


def device_info(out):
    """Test the device: platform, CPU, RAM, free disk, disk write speed, compression speed. Takes about 1-2 seconds."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    d = {"termux": is_termux(), "os": platform.system(), "machine": platform.machine(), "python": platform.python_version(),
         "cpus": cpu_count(), "lzma": lzma is not None}
    d["ram_free_mb"], d["ram_total_mb"] = mem_mb()
    try:
        d["disk_free_mb"] = shutil.disk_usage(out).free // 2**20
    except OSError:
        d["disk_free_mb"] = None
    try:                                                    # disk: write 4 MB and force it to the storage
        blob = os.urandom(4 * 2**20)
        f = out / ".speedtest.tmp"
        t0 = time.time()
        with open(f, "wb") as fh:
            fh.write(blob)
            fh.flush()
            os.fsync(fh.fileno())
        d["disk_mbs"] = round(4 / max(time.time() - t0, 0.001), 1)
        f.unlink(missing_ok=True)
    except OSError:
        d["disk_mbs"] = None
    sample = _sample_json(2 * 2**20)                        # CPU: how fast does this device compress?
    t0 = time.time()
    gzip.compress(sample, compresslevel=3)
    d["gzip3_mbs"] = round(2 / max(time.time() - t0, 0.001), 1)
    if lzma is not None:
        if d["ram_free_mb"] is not None and d["ram_free_mb"] < 400:
            d["lzma6_s_per_mb"] = 99.0                     # preset 6 needs about 100 MB: not even tried
        else:
            try:
                t0 = time.time()
                lzma.compress(sample[:2**20], format=lzma.FORMAT_ALONE, preset=6)
                d["lzma6_s_per_mb"] = round(time.time() - t0, 2)
            except (MemoryError, Exception):
                d["lzma6_s_per_mb"] = 99.0
    return d


def device_settings(d):
    """What the device can carry. (Fewer workers / smaller pages when RAM is short, lighter compression on slow CPUs.)"""
    why = []
    ram = d.get("ram_free_mb")                              # AVAILABLE now (what other programs left), not what is installed
    usable = None if ram is None else int(ram * (0.7 if d["termux"] else 0.85))     # keep a margin: Android kills apps first, Linux swaps
    very_low = usable is not None and usable < 500
    low = usable is not None and usable < 1200
    cap = 8 if d["cpus"] >= 4 else 4
    if usable is not None:
        cap = max(1, min(cap, usable // 200))               # about 200 MB of working memory per parallel request
        why.append(f"{ram} MB RAM available now, {usable} MB planned for use")
    if d["termux"]:
        cap = min(cap, 6)                                   # phone: battery, heat, mobile Wi-Fi
        why.append("Termux: at most 6 parallel requests")
    if low:
        cap = min(cap, 3)
        why.append(f"little free RAM ({ram} MB): at most 3 parallel requests, smaller pages")
    if very_low:
        cap = 2
        why.append("very little free RAM: 2 parallel requests, smallest pages")
    gz = 3 if d["gzip3_mbs"] >= 20 else 1
    if gz == 1:
        why.append(f"slow CPU ({d['gzip3_mbs']} MB/s): lightest gzip for the saved parts")
    preset = 6
    if low or d.get("lzma6_s_per_mb", 0) > 1.2:
        preset = 3
        why.append("lighter LZMA for the database pieces")
    if d.get("disk_mbs") is not None and d["disk_mbs"] < 8:
        why.append(f"slow storage ({d['disk_mbs']} MB/s): saving may be the slow part, not the server")
    return {"usable": usable, "cap": cap, "page": 25 if very_low else (50 if low else 100), "files": 1 if very_low else (2 if low else 3),
            "gz": gz, "preset": preset, "low_mem": low, "why": why}


def _probe_get(api, path, params, timeout):
    """One request OUTSIDE the gate (the test measures the server itself). -> (seconds, status or None)."""
    t0 = time.time()
    try:
        r = api.s.get(f"{api.base}/openmrs/ws/rest/v1/{path}", params=params, timeout=timeout)
        return time.time() - t0, r.status_code
    except requests.RequestException:
        return time.time() - t0, None


def probe_server(api, uuid, cap, budget=45):
    """Test the server gently (a few small, read-only requests): how fast it answers, how many requests it takes at the same
    time without an error, and whether the big observation list can be asked while other requests run."""
    from concurrent.futures import ThreadPoolExecutor
    t_end = time.time() + budget
    res = {"latency_s": None, "light_workers": 1, "ladder": {}, "obs_ok": None, "obs_page": None, "overlap": False, "obs_workers": 1, "notes": []}
    path, params = "visit", {"patient": uuid, "includeInactive": "true", "v": "custom:(uuid)", "limit": 5}
    lat = []
    for _ in range(3):
        t, st = _probe_get(api, path, params, (10, 30))
        if st is not None and st < 500:
            lat.append(t)
    if not lat:
        res["notes"].append("the server did not answer the test requests cleanly: using 1 request at a time")
        return res
    res["latency_s"] = round(statistics.median(lat), 3)
    best, best_tp = 1, 3 / max(sum(lat), 0.001)
    res["ladder"][1] = round(best_tp, 1)
    for L in [x for x in (2, 3, 4, 6, 8) if x <= cap]:
        if time.time() > t_end:
            break
        n = L * 3
        t0 = time.time()
        with QuickPool(max_workers=L) as pool:
            got = list(pool.map(lambda _: _probe_get(api, path, params, (10, 30)), range(n)))
        wall = max(time.time() - t0, 0.001)
        if any(st is None or st >= 500 for _, st in got):
            res["ladder"][L] = "errors"
            res["notes"].append(f"{L} at once gave errors: stopped at {best}")
            break
        res["ladder"][L] = round(n / wall, 1)
        if n / wall < best_tp * 1.15:                       # not clearly faster than the level below: no point in more
            break
        best, best_tp = L, n / wall
    res["light_workers"] = best
    # the big observation list: one small page, then two together
    if time.time() < t_end - 5:
        find_lean_form(api, uuid)
        kw = {k: v for k, v in obs_variants(uuid)[_OBS_VARIANT if _OBS_VARIANT is not None else OBS_LEAN_INDEX].items() if k != "page"}
        t1, st1 = _probe_get(api, "obs", dict(kw, limit=20, startIndex=0), (10, 45))
        if st1 is None or st1 >= 400:
            res["obs_ok"] = False
            res["obs_page"] = 25
            res["notes"].append("a small page of the observation list was slow or refused: pages of 25, nothing overlaps it")
        else:
            res["obs_ok"] = True
            rate = 20 / max(t1, 0.05)                       # rows per second at the start of the list (it only gets slower)
            res["obs_page"] = 100 if rate * 12 >= 100 else (50 if rate * 12 >= 50 else (25 if rate * 12 >= 25 else 10))
            if best >= 2 and t1 < 20 and time.time() < t_end - 2 * t1 - 5:
                t0 = time.time()
                with QuickPool(max_workers=2) as pool:
                    got = list(pool.map(lambda st: _probe_get(api, "obs", dict(kw, limit=20, startIndex=st), (10, 60)), (20, 40)))
                wall = time.time() - t0
                if all(st is not None and st < 400 for _, st in got) and wall <= 1.6 * t1 + 0.5:
                    res["overlap"], res["obs_workers"] = True, 2
                else:
                    res["notes"].append("two observation pages at once were refused or no faster: they are asked one at a time")
    return res


def _profile_key(a):
    import hashlib
    return hashlib.sha1(f"{a.base.rstrip('/')}|{platform.node()}|{platform.machine()}".encode()).hexdigest()[:16]


def tune_apply(api, out, uuid, a, report_only=False):
    """Run the self-test (device always; server unless a fresh result is on file), print what was found, set the globals."""
    global WORKERS, OBS_WORKERS, OBS_PAGE, GZ_LEVEL, LZMA_PRESET, OVERLAP_HEAVY, FILE_WORKERS, LOW_MEM
    out = Path(out)
    low_flag = bool(getattr(a, "low_memory", False))
    dev = device_info(out)
    ds = device_settings(dev)
    if low_flag:
        ds.update(cap=min(ds["cap"], 2), page=25, files=1, low_mem=True)
        ds["why"].append("--low-memory")
    srv, from_file = None, False
    pf = out / "tune_profile.json"
    if not getattr(a, "no_tune", False):
        try:
            prof = json.loads(pf.read_text(encoding="utf-8"))
            if prof.get("key") == _profile_key(a) and time.time() - prof.get("at", 0) < PROFILE_MAX_AGE and not getattr(a, "retune", False):
                srv, from_file = prof["server"], True
                srv["ladder"] = {int(k): v for k, v in srv.get("ladder", {}).items()}
        except Exception:
            pass
        if srv is None:
            print("Testing the server (a few small read-only requests, under a minute) ...", flush=True)
            srv = probe_server(api, uuid, ds["cap"])
            try:
                if srv.get("latency_s") is not None:           # a test that got no clean answer is not kept: the next run tests again
                    pf.write_text(json.dumps({"key": _profile_key(a), "at": time.time(), "server": srv}), encoding="utf-8")
            except OSError:
                pass
    workers = min(ds["cap"], srv["light_workers"]) if srv else min(ds["cap"], 2)
    obs_workers = min(2, srv["obs_workers"], workers) if srv else 1
    overlap = bool(srv and srv["overlap"] and workers >= 2 and not ds["low_mem"])
    page = min(ds["page"], srv["obs_page"] or 100) if srv else ds["page"]
    # a value given by hand always wins
    if getattr(a, "workers", None):
        workers = a.workers
    elif "BAHMNI_WORKERS" in os.environ:
        workers = WORKERS
    if getattr(a, "obs_workers", None):
        obs_workers = a.obs_workers
    elif "BAHMNI_OBS_WORKERS" in os.environ:
        obs_workers = OBS_WORKERS
    if getattr(a, "obs_page", None):
        page = a.obs_page
    WORKERS, OBS_WORKERS, OBS_PAGE, OVERLAP_HEAVY = workers, max(1, obs_workers), max(5, page), overlap
    GZ_LEVEL, LZMA_PRESET, FILE_WORKERS, LOW_MEM = ds["gz"], ds["preset"], max(1, min(ds["files"], workers)), ds["low_mem"]
    api.gate.set(workers, workers)
    gb = lambda mb: "?" if mb is None else (f"{mb/1024:.1f} GB" if mb >= 1024 else f"{mb} MB")
    print("\nSelf-test", flush=True)
    print(f"  device : {'Android (Termux)' if dev['termux'] else dev['os'] + ' (terminal)'} {dev['machine']} | {dev['cpus']} CPU | RAM {gb(dev['ram_free_mb'])} free of "
          f"{gb(dev['ram_total_mb'])} | disk {gb(dev['disk_free_mb'])} free, writes {dev['disk_mbs']} MB/s | "
          f"gzip {dev['gzip3_mbs']} MB/s | Python {dev['python']}", flush=True)
    if srv:
        lad = ", ".join(f"{k} at once: {v}" + ("" if v == "errors" else "/s") for k, v in sorted(srv["ladder"].items()))
        print(f"  server : " + (f"answers in {srv['latency_s']} s" if srv["latency_s"] is not None else "no clean answer to the test requests") + f" | {lad}" + (" (from the test of the last 12 hours)" if from_file else ""), flush=True)
        for n in srv["notes"]:
            print(f"           - {n}", flush=True)
    print(f"  chosen : up to {WORKERS} parallel requests (adapts by itself), observation pages of {OBS_PAGE} rows, "
          f"{OBS_WORKERS} page(s) at a time, big list {'overlaps the others' if OVERLAP_HEAVY else 'runs alone'}, "
          f"{FILE_WORKERS} file download(s) at once, gzip {GZ_LEVEL}, LZMA {LZMA_PRESET}", flush=True)
    for w in ds["why"]:
        print(f"           - {w}", flush=True)
    return dev, srv


def keep_awake():
    """Termux: the phone must not sleep in the middle of a download (Android pauses the app). Linux: nothing to do."""
    if not is_termux():
        return
    exe = shutil.which("termux-wake-lock")
    if exe:
        try:
            subprocess.run([exe], timeout=8, capture_output=True)
            un = shutil.which("termux-wake-unlock")
            if un:
                atexit.register(lambda: subprocess.run([un], timeout=8, capture_output=True))
            print("Termux: wake lock on (the phone stays awake while this runs).", flush=True)
        except Exception:
            pass
    print("Termux tip: Android Settings > Apps > Termux > Battery > Unrestricted, and keep the Termux notification, "
          "so Android does not stop the download.", flush=True)


def storage_warning(out):
    p = str(Path(out).resolve())
    if is_termux() and (p.startswith("/storage/") or p.startswith("/sdcard") or "/storage/emulated" in p):
        print("WARNING: the output folder is on Android shared storage (slow, and SQLite can fail there). Use a folder inside Termux, "
              "e.g. --out ~/ward_data, and copy the pages to shared storage afterwards.", flush=True)


_MEMCHK = [0.0]
_MEM_SAVED = []          # the settings before memory_guard lowered them


def disk_guard(out, need_mb=150):
    """Before each patient: stop cleanly (everything saved so far is kept and resumable) instead of failing half-way through one."""
    try:
        free = shutil.disk_usage(out).free // 2**20
    except OSError:
        return
    if free < need_mb:
        raise DiskError(f"only {free} MB free in {out} (at least {need_mb} MB are needed for the next patient)")


def memory_guard(api):
    """Before each patient: if the device is nearly out of RAM, go to the smallest settings instead of being killed."""
    global WORKERS, OBS_PAGE, LOW_MEM
    if time.time() - _MEMCHK[0] < 5:                        # reading /proc is cheap, but not needed more often than this
        return
    _MEMCHK[0] = time.time()
    free, _ = mem_mb()
    if free is not None and free >= 900 and _MEM_SAVED:         # RAM is back: restore what the self-test chose
        WORKERS, OBS_PAGE, LOW_MEM, top = _MEM_SAVED.pop()
        api.gate.set(top, top)
        print(f"  ({free} MB RAM free again: back to {WORKERS} parallel requests)", flush=True)
        return
    if free is not None and free < 300 and (WORKERS > 1 or OBS_PAGE > 25):
        _MEM_SAVED[:] = [(WORKERS, OBS_PAGE, LOW_MEM, api.gate.top)]
        WORKERS, OBS_PAGE, LOW_MEM = 1, min(OBS_PAGE, 25), True
        api.gate.set(1, 1)
        gc.collect()
        print(f"  (only {free} MB RAM free: 1 request at a time, pages of {OBS_PAGE} rows)", flush=True)


def cmd_tune(a):
    api = connect(a)
    ward_of, _ = pick_patients(api, a)
    uuids = list(ward_of)
    if not uuids:
        sys.exit("No patients found. If a line above says 'failed', the server did not answer: run the same command again. "
                 "Otherwise the ward may be empty: use --patients patients.txt instead.")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    hints_load(out)
    storage_warning(out)
    a.retune = True
    tune_apply(api, out, uuids[0], a, report_only=True)
    print("\nSaved in", out / "tune_profile.json", "- fetch uses it for the next 12 hours.")



def cmd_fetch(a):
    api = connect(a)
    ward_of, place_of = pick_patients(api, a)
    uuids = list(ward_of)
    if not uuids:
        sys.exit("No patients found. If a line above says 'failed', the server did not answer: run the same command again. "
                 "Otherwise the ward may be empty: use --patients patients.txt instead.")
    if a.list_only:
        print(f"{len(uuids)} patients found.")
        return
    # No client-side patient quota.  Every patient returned by the selected ward(s) is downloaded.
    if not getattr(a, "yes", False) and ask(f"Download {len(uuids)} patients? [y/N] ").strip().lower() != "y":
        sys.exit("Cancelled.")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    conn = open_db(a.db or out / "master.db")
    hints_load(out)                      # v3y: which request forms worked on this server last time
    storage_warning(out)
    keep_awake()
    tune_apply(api, out, uuids[0], a)      # v3z: test the device and the server, choose the settings
    tune_db(conn)                        # again, now that the RAM class is known
    # Every patient is committed on its own; FULL makes each commit survive a power cut / dead battery (the few commits cost nothing).
    try:
        conn.execute("PRAGMA synchronous=FULL")
    except Exception:
        pass
    print(f"  saving: one commit per patient (synchronous=FULL), pieces compressed {cas_threads()} at a time and checked before they are stored", flush=True)
    base = a.base.rstrip("/")
    sid = None
    # An unfinished download (stopped by Ctrl+C, network, crash, out of memory) is CONTINUED AUTOMATICALLY when it was started
    # today: patients already saved are skipped and the patient that was in progress continues from its saved parts.
    # An unfinished download from an earlier day is not continued (the data would be a mix of two days) unless you give --resume.
    # --new always starts a fresh snapshot.
    r = None if getattr(a, "new", False) else conn.execute(
        "SELECT id, fetched_at FROM snapshots WHERE complete=0 AND base=? AND id > "
        "COALESCE((SELECT MAX(id) FROM snapshots WHERE complete=1), 0) ORDER BY id DESC LIMIT 1", (base,)).fetchone()
    if r:
        today = now_local().date().isoformat()
        explicit = bool(getattr(a, "patient_id", None) or getattr(a, "patients", None))
        kept = Path(out) / "raw_spool" / f"snapshot_{r[0]}"
        has_parts = any((kept / f"{u_}.ckpt").exists() for u_ in uuids)
        same_day = str(r[1])[:10] == today and (not explicit or has_parts)     # a hand-picked patient only joins a snapshot it was already part of
        n_done = conn.execute("SELECT COUNT(*) FROM patients WHERE snapshot_id=? AND code NOT IN "
                              "(SELECT code FROM fetch_errors WHERE snapshot_id=?)", (r[0], r[0])).fetchone()[0]
        if same_day:
            sid = r[0]
            print(f"Continuing today's unfinished download (snapshot {sid}, started {str(r[1])[11:16]}): {n_done} patient(s) already "
                  f"saved are skipped. (start from scratch instead: add --new)", flush=True)
        elif getattr(a, "resume", False):
            if getattr(a, "yes", False) or ask(f"Unfinished download found (snapshot {r[0]}, started {r[1]}, {n_done} patients "
                                                 f"already saved). Continue it? [Y/n] (n = start a new one) ").strip().lower() in ("", "y", "yes"):
                sid = r[0]
                print(f"Continuing snapshot {sid}: {n_done} patients already saved will be skipped.", flush=True)
        else:
            print(f"(an unfinished download from {str(r[1])[:10]} is left as it is; add --resume to continue that one instead)", flush=True)
    if sid is None:
        sid = conn.execute("INSERT INTO snapshots(fetched_at, base) VALUES(?,?)",
                           (now_local().isoformat(timespec="seconds"), base)).lastrowid
        conn.execute("UPDATE snapshots SET fetched_at_et = eth(fetched_at) WHERE id=?", (sid,))
        conn.commit()
    done = {r[0] for r in conn.execute("SELECT code FROM patients WHERE snapshot_id=? AND code NOT IN "
                                       "(SELECT code FROM fetch_errors WHERE snapshot_id=?)", (sid, sid))}
    pmap = load_map(out / "pt_map.csv")
    start = time.time()
    fetched = 0
    skipped = []
    print(f"\nDownloading {len(uuids)} patients ...", flush=True)
    todo = sum(1 for u_ in uuids if pmap.get(u_) not in done)
    every = getattr(a, "status_every", 15)
    free_mb, _tot = mem_mb()
    try:
        disk_mb = shutil.disk_usage(out).free // 2**20
    except OSError:
        disk_mb = None
    print(f"  snapshot {sid} | {todo} to download, {len(uuids) - todo} already saved | RAM {fmt_mb(free_mb)} free, disk {fmt_mb(disk_mb)} free | "
          + (f"a status line appears whenever nothing else is printed for {every} s (--status-every 0 = off)" if every else "status line off"), flush=True)
    STATUS.start(api, every)
    try:
        for i, u in enumerate(uuids, 1):
            # The patient ID is discovered from the server response.  It becomes the
            # stable SQL identity and replaces the old generated Pt-### code.
            if pmap.get(u) in done:      # FIX: already saved in this snapshot -> do not download everything again
                print(f"[{i}/{len(uuids)}] {pmap[u]}  already saved, skipped", flush=True)
                continue
            disk_guard(out)
            memory_guard(api)
            STATUS.patient(i, len(uuids))
            ck = Ckpt(out, sid, u)
            if ck.count():
                print(f"[{i}/{len(uuids)}] resuming this patient: {ck.count()} saved part(s) are read from disk, only the rest is downloaded", flush=True)
            data = collect(api, u, ck)
            spool_raw(out, sid, u, data)
            counts, errs = check_summary(data)
            identity = data.setdefault("_patient_identity", {})
            patient_id = str(identity.get("patient_id") or "").strip()
            if not patient_id or patient_id == "[removed]":
                # No patient ID from the server (or it was blanked by the redaction): reuse this patient's earlier Pt-### code, else take the next number in sequence.
                patient_id = pmap.get(u) or next_pt_code(conn, pmap)
                identity["patient_id"] = patient_id
                print(f"    no patient ID on the server -> using {patient_id}", flush=True)
            if str(identity.get("name") or "").strip() in ("", "Unknown"):
                identity["name"] = patient_id        # no name either: the code is the name
            code = patient_id
            if code in done:
                print(f"[{i}/{len(uuids)}] {code}  already saved, skipped", flush=True)
                continue
            print(f"[{i}/{len(uuids)}] {patient_id}  {identity.get('name') or 'Unknown'}", flush=True)
            print("    summary: " + ", ".join(f"{k.lower()} {v}" for k, v in counts.items() if v or k in ("Diagnoses", "Drugs")) +
                  f", administrations {len(admin_events(data))}" + (f"  | PROBLEMS: {'; '.join(errs)}" if errs else ""), flush=True)

            # A patient is atomic: any failed request means the extraction is
            # incomplete, so nothing for that patient is committed to master.db.
            incomplete = bool(errs or download_errors(data))
            if incomplete:
                # FIX: used to discard everything downloaded for this patient. Now it is saved, the failed requests are
                # listed in fetch_errors, the snapshot stays unfinished and --resume downloads this patient again.
                print(f"    INCOMPLETE: saving what was downloaded for {patient_id}; failed requests are in fetch_errors", flush=True)
                skipped.append(patient_id)

            files = []
            meta = patient_meta(code, data, ward_of[u], place_of.get(u))
            if not a.no_files:
                wanted = find_files(data)
                if wanted:
                    print(f"    files        ... {len(wanted)} found", end=" ", flush=True)
                    files = fetch_files(api, wanted, out / "files" / file_dirname(meta, code), meta)
                    print(f"({sum(1 for f in files if f['file'])} saved)", flush=True)
            try:
                # Transaction boundary: until this commit succeeds, this patient
                # does not exist in the combined master database.
                save_patient(conn, sid, code, meta, data, files)
                conn.commit()
            except Exception:
                conn.rollback()
                print(f"    NOT APPENDED: SQL save failed for patient {patient_id}", flush=True)
                raise
            if not incomplete:
                done.add(code)
                if not getattr(a, "keep_spool", False):
                    drop_spool(out, sid, u)
            if pmap.get(u) != code:       # FIX: map written only for saved patients, once
                pmap[u] = code
                with open(out / "pt_map.csv", "a", newline="") as f:
                    csv.writer(f).writerow([code, u])
            fetched += 1
            avg = (time.time() - start) / fetched
            print(f"  appended to master database ({meta['name']} / {meta['ward']} / "
                  f"{(meta['section'] + ' / ') if meta['section'] else ''}{meta['room']} / bed {meta['bed']}). "
                  f"~{avg*(len(uuids)-i)/60:.1f} min left", flush=True)
            secs, rq, by = STATUS.patient_done()
            print(f"    took {fmt_dur(secs)} | {rq} requests | {fmt_size(by)} downloaded | this run: {fetched} of {todo} patients, "
                  f"{fmt_dur(time.time() - start)} elapsed", flush=True)
            data = files = meta = None            # free this patient before the next one is downloaded (the old one used to stay in memory)
            import gc
            gc.collect()
    except (KeyboardInterrupt, DiskError, Exception) as e:
        STATUS.stop()
        conn.rollback()                              # drop the half-saved patient; everyone before is already committed
        n_saved = conn.execute("SELECT COUNT(*) FROM patients WHERE snapshot_id=?", (sid,)).fetchone()[0]
        if isinstance(e, KeyboardInterrupt):
            why = "Stopped by you (Ctrl+C)"
        elif isinstance(e, DiskError):
            why = f"Stopped because nothing more can be written to the disk ({str(e)[:150]}). Free some space first"
        else:
            why = f"Stopped by an error ({str(e)[:150]})"
        print(f"\n{why}. {n_saved} of {len(uuids)} patients are saved in snapshot {sid}.\n"
              f"Run the same fetch command again today to continue this unfinished snapshot (add --new to start a fresh one).", flush=True)
        if isinstance(e, KeyboardInterrupt):
            hard_exit(130)
        if isinstance(e, DiskError):
            hard_exit(3)
        raise
    if skipped:   # keep the snapshot resumable when any patient failed
        print(f"\n⚠ {len(skipped)} patient(s) were saved INCOMPLETE (some requests failed): " + ", ".join(map(str, skipped)) +
              "\n  Snapshot left unfinished: run the same command again today to download them again (nothing is lost meanwhile).", flush=True)
        n_saved = conn.execute("SELECT COUNT(*) FROM patients WHERE snapshot_id=?", (sid,)).fetchone()[0]
        if n_saved == 0:
            print("No patients were saved; skipping page/export generation.", flush=True)
            sys.exit(1)
    else:
        conn.execute("UPDATE snapshots SET complete=1 WHERE id=?", (sid,))
        conn.commit()
        if not getattr(a, "keep_spool", False):
            drop_spool(out, sid)
    bad = conn.execute("SELECT code, COUNT(*) FROM fetch_errors WHERE snapshot_id=? GROUP BY code ORDER BY code", (sid,)).fetchall()
    if bad:
        print(f"\n⚠ {len(bad)} patient(s) had failed downloads - their data is INCOMPLETE (see: sql \"SELECT * FROM fetch_errors "
              f"WHERE snapshot_id={sid}\"):  " + ", ".join(f"{c} ({n})" for c, n in bad))
    el = time.time() - start
    print(f"\nDownload finished in {fmt_dur(el)}: {fetched} patient(s) saved this run" + (f", {len(skipped)} INCOMPLETE" if skipped else "")
          + f" | {STATUS.requests} requests ({STATUS.errors} failed or refused) | {fmt_size(STATUS.bytes)} | "
          f"{STATUS.requests / max(el, 1):.1f} requests/s | server slow-downs: {api.gate.downs}", flush=True)
    STATUS.phase = "building pages and exports"
    print(f"\nStep 1 of 2 done: snapshot {sid} is saved in {a.db or out / 'master.db'}")
    try:
        conn.execute("PRAGMA synchronous=NORMAL")      # the data is safe; the build writes many small rows, so speed matters again
    except Exception:
        pass
    print("Step 2 of 2: building the views from the saved data (no server needed) ...", flush=True)
    build_err = None
    try:                                               # a problem in a page must never stop the safety steps below
        build_views(conn, sid, out, views_of(a), a.base, a.chart_links)
        if "html" in views_of(a):
            if not getattr(a, "no_other_days", False):
                build_missing_days(conn, out, a.base, a.chart_links)
            refresh_day_bars(out)
            write_range_page(conn, out)
        write_days_index(conn, out)
        if ON_EXISTS == "folder" and getattr(a, "prune_old_runs", False):
            prune_run_folders(out)
    except Exception as e:
        build_err = e
        conn.rollback()
        print(f"\n⚠ Building the views failed ({type(e).__name__}: {str(e)[:200]}). The downloaded data is saved and safe; "
              f"run  build  later (add --out/--db if you use other folders) to make them again.", flush=True)
    if not getattr(a, "no_tidy", False):
        print("\nTidying the database ...", flush=True)
        bk = None if getattr(a, "no_backup", False) else backup_db(conn, a.db or out / "master.db", out)
        n_tidy = tidy_db(conn, a.db or out / "master.db", keep_n(a), protect=[sid], out=out, keep_spool=getattr(a, "keep_spool", False))
        if not n_tidy:
            print("  nothing to tidy: the database is already compact", flush=True)
        if check_db(conn, backup=bk):
            drop_backup(bk, a)
    STATUS.stop()
    print(f"\nAll finished in {fmt_dur(time.time() - start)} (download + pages + exports). "
          + (f"{len(skipped)} patient(s) INCOMPLETE: run the same command again to fetch them." if skipped else "All patients complete."), flush=True)
    if skipped:
        sys.exit(2)
    if build_err is not None:
        sys.exit(4)


def views_of(a):
    """--views list; PDFs only when --pdf is given (the 'pdf' command always makes them)."""
    v = {x.strip() for x in a.views.split(",") if x.strip()}
    if getattr(a, "pdf", False):
        v.add("pdf")
    else:
        v.discard("pdf")
    return v


# ------------------------------------------------------------ other days ----
def list_days(conn):
    """One row per snapshot, newest first: (id, fetched_at, complete, patients)."""
    return conn.execute("SELECT s.id, s.fetched_at, s.complete, COUNT(p.code) FROM snapshots s "
                        "LEFT JOIN patients p ON p.snapshot_id=s.id GROUP BY s.id ORDER BY s.fetched_at DESC, s.id DESC").fetchall()


def snapshot_of_day(conn, day):
    """The best snapshot of a calendar day (YYYY-MM-DD): finished ones first, then the latest download of that day."""
    r = conn.execute("SELECT id FROM snapshots WHERE substr(fetched_at,1,10)=? ORDER BY complete DESC, fetched_at DESC, id DESC LIMIT 1",
                     (str(day).strip()[:10],)).fetchone()
    return r[0] if r else None


def last_snapshot_per_day(conn):
    ids = []
    for (day,) in conn.execute("SELECT DISTINCT substr(fetched_at,1,10) FROM snapshots ORDER BY 1").fetchall():
        sid = snapshot_of_day(conn, day)
        if sid:
            ids.append(sid)
    return ids


DAYBAR_MARK = "<!--DAYBAR--><!--/DAYBAR-->"
LIST_PAGES = ("ALL_PATIENTS.html", "MALE_PATIENTS.html", "FEMALE_PATIENTS.html", "FILES_LIST.html")


def day_folders(out):
    """{day: newest folder name} of the html pages made so far (2026-10-08, 2026-10-08a ... -> the last one)."""
    days = {}
    root = Path(out) / "html"
    if root.exists():
        for d in sorted(root.iterdir()):
            if d.is_dir() and re.match(r"\d{4}-\d{2}-\d{2}", d.name):
                days[d.name[:10]] = d.name
    return days


def day_bar(days, current_day, page_name):
    """Tabs for the latest days + a drop-down with every day; each link opens the SAME kind of page on the other day."""
    ordered = sorted(days)
    css = ("<style>.daybar{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0 0 12px;padding:8px 10px;background:var(--soft);"
           "border:1px solid var(--line);border-radius:10px}.daybar a.db{padding:4px 10px;border-radius:14px;text-decoration:none;"
           "border:1px solid var(--line);background:var(--card);color:var(--ink);font-size:.85em}.daybar a.db.on{background:var(--acc);"
           "color:#fff;border-color:var(--acc)}.daybar select{padding:4px 6px}</style>")

    def href(day):
        return quote(f"../{days[day]}/{page_name}")
    tabs = "".join(f"<a class='db{' on' if d == current_day else ''}' href='{href(d)}'>{dspan(d, True)}</a>" for d in ordered[-7:])
    dopts = "".join(f"<option value='{d}' class=dt data-g='{d}' data-e='{E(eth_long(d))}'{' selected' if d == current_day else ''}>{E(d)}</option>" for d in ordered)
    i = ordered.index(current_day) if current_day in ordered else len(ordered) - 1
    prev_ = f"<a class=db href='{href(ordered[i - 1])}' title='Previous day'>‹</a>" if i > 0 else ""
    next_ = f"<a class=db href='{href(ordered[i + 1])}' title='Next day'>›</a>" if i < len(ordered) - 1 else ""
    dmap = json.dumps({d: href(d) for d in ordered}).replace("</", "<\\/")
    rng = ("<details class=drp><summary id=dbs><span class=dt data-g='" + E(current_day) + "' data-e='" + E(eth_long(current_day)) + "'>" + E(current_day) + "</span> ▾</summary><div class=drpp>"
           "<label>From <select id=dbf>" + dopts + "</select></label> <label>To <select id=dbt>" + dopts + "</select></label> "
           "<button type=button onclick='dbGo()'>Show</button> <button type=button onclick='dbAll()'>All days</button></div></details>"
           "<script>(function(){var D=" + dmap + ",K=Object.keys(D).sort();var f=document.getElementById('dbf'),t=document.getElementById('dbt');"
           "window.dbGo=function(){var a=f.value,b=t.value;if(!a||!b)return;if(a>b){var x=a;a=b;b=x}"
           "if(a==b&&D[a]){location.href=D[a];return}location.href='../RANGE.html?from='+a+'&to='+b};"
           "window.dbAll=function(){location.href='../RANGE.html?from='+K[0]+'&to='+K[K.length-1]}})();</script>")
    css2 = ("<style>.daybar details.drp{position:relative}.daybar .drp summary{cursor:pointer;padding:4px 10px;border:1px solid var(--line);"
            "border-radius:14px;background:var(--card);font-size:.85em;list-style:none}.daybar .drp summary::-webkit-details-marker{display:none}"
            ".daybar .drpp{position:absolute;z-index:30;top:115%;left:0;display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px;"
            "background:var(--card);border:1px solid var(--line);border-radius:10px;box-shadow:0 4px 14px rgba(0,0,0,.18);min-width:min(88vw,330px)}</style>")
    return (f"<!--DAYBAR-->{css}{css2}<div class=daybar><b>📅 Day</b> {prev_}{tabs}{next_} {rng}</div><!--/DAYBAR-->")


def write_range_page(conn, out):
    """html/RANGE.html: patients over a FROM - TO range of days (default: today to today). One static page with all days' rows;
    the From / To boxes filter it in the browser. Each patient is listed once (room / bed of the newest day in the range),
    with a link to the round sheet of every day in the range."""
    out = Path(out)
    days = day_folders(out)
    if not days:
        return None
    uuid_of = {code: u for u, code in load_map(out / "pt_map.csv").items()}
    rows = []
    for sid in last_snapshot_per_day(conn):
        day = conn.execute("SELECT substr(fetched_at,1,10) FROM snapshots WHERE id=?", (sid,)).fetchone()[0]
        if day not in days:
            continue
        for code, mj in conn.execute("SELECT code, meta_json FROM patients WHERE snapshot_id=?", (sid,)).fetchall():
            m = json.loads(mj)
            m["uid"] = (uuid_of.get(code) or "")[:8]
            href = quote((patient_folder(Path(days[day]), m) / (html_stem(m) + ".html")).as_posix())
            rows.append([day, code, shown_name(m), m.get("ward", ""), m.get("room", ""), str(m.get("bed", "")), m.get("sex", ""),
                         m.get("age", ""), m.get("primary", ""), href])
    latest = days[max(days)]
    data = json.dumps({"rows": rows, "days": sorted(days)}).replace("</", "<\\/")
    body = ("<h1>Patients by date range</h1><p><a href='" + quote(latest) + "/ALL_PATIENTS.html'>← Round list (latest day)</a></p>"
            "<style>details.drp{display:inline-block;position:relative}.drp summary{cursor:pointer;padding:5px 12px;border:1px solid var(--line);"
            "border-radius:14px;background:var(--card)}.drpp{position:absolute;z-index:30;top:115%;left:0;display:flex;flex-wrap:wrap;gap:8px;"
            "align-items:center;padding:10px;background:var(--card);border:1px solid var(--line);border-radius:10px;"
            "box-shadow:0 4px 14px rgba(0,0,0,.18);min-width:min(88vw,330px)}</style>"
            "<div class=ctl><div class=row><details class=drp id=rd><summary id=rs>Select dates ▾</summary><div class=drpp>"
            "<label>From <select id=rf></select></label> <label>To <select id=rt></select></label> "
            "<button onclick='go();document.getElementById(\"rd\").open=false'>Show</button> <button onclick='tod()'>Today</button> "
            "<button onclick='allD()'>All days</button></div></details> <span id=rc class=k></span></div>"
            "<div class=row><input id=rq placeholder='Search name, room, bed, diagnosis...' oninput='go(1)'></div></div>"
            "<div class=scroll><table><thead><tr><th>Room</th><th>Bed</th><th>Patient</th><th>Sex/Age</th><th>Main diagnosis</th>"
            "<th>Days in range (click to open that day's sheet)</th></tr></thead><tbody id=rb></tbody></table></div>"
            "<script>var DATA=" + data + ";var q=new URLSearchParams(location.search);"
            "function iso(d){return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2)}"
            "function fill(){['rf','rt'].forEach(function(i){var e=document.getElementById(i);DATA.days.forEach(function(d){var o=document.createElement('option');o.value=d;o.dataset.eg=d;o.textContent=ecs(d);e.appendChild(o)})})}"
            "function setv(i,v){var e=document.getElementById(i),ds=DATA.days;if(ds.indexOf(v)<0){v=ds.filter(function(d){return d<=v}).pop()||ds[0]}e.value=v}"
            "function tod(){var t=iso(new Date());setv('rf',t);setv('rt',t);go()}"
            "function allD(){setv('rf',DATA.days[0]);setv('rt',DATA.days[DATA.days.length-1]);go()}"
            "function nat(a,b){return String(a).localeCompare(String(b),undefined,{numeric:true})}"
            "function go(keep){var f=document.getElementById('rf').value,t=document.getElementById('rt').value;if(f>t){var x=f;f=t;t=x}"
            "if(!keep)history.replaceState(null,'','?from='+f+'&to='+t);var s=document.getElementById('rq').value.toLowerCase(),P={};"
            "DATA.rows.forEach(function(r){if(r[0]<f||r[0]>t)return;var p=P[r[1]]||(P[r[1]]={days:[],last:r});p.days.push([r[0],r[9]]);if(r[0]>=p.last[0])p.last=r});"
            "var L=Object.keys(P).map(function(k){return P[k]}).filter(function(p){var r=p.last;return !s||[r[2],r[3],r[4],r[5],r[8]].join(' ').toLowerCase().indexOf(s)>=0});"
            "L.sort(function(a,b){return nat(a.last[3],b.last[3])||nat(a.last[4],b.last[4])||nat(a.last[5],b.last[5])});"
            "var tb=document.getElementById('rb');tb.textContent='';"
            "L.forEach(function(p){var r=p.last,tr=document.createElement('tr');"
            "[r[4]||'–',r[5]||'–',r[2],(r[6]||'?')+' '+r[7]+'y',r[8]].forEach(function(v,i){var td=document.createElement('td');td.textContent=v;if(i==1)td.style.fontWeight='700';tr.appendChild(td)});"
            "var td=document.createElement('td');p.days.sort().forEach(function(d){var a=document.createElement('a');a.href=d[1];a.textContent=ecs(d[0],true).slice(CAL=='E'?0:5);a.style.marginRight='8px';td.appendChild(a)});"
            "tr.appendChild(td);tb.appendChild(tr)});"
            "document.getElementById('rs').textContent=(f==t?ecs(f):ecs(f)+' → '+ecs(t))+' ▾';document.getElementById('rc').textContent=L.length+' patients'}"
            "(function(){var t=iso(new Date()),ds=DATA.days,def=ds.indexOf(t)>=0?t:ds[ds.length-1];"
            "fill();setv('rf',q.get('from')||def);setv('rt',q.get('to')||def);go(1);CALHOOKS.push(function(){go(1)})})();</script>")
    f = out / "html" / "RANGE.html"
    f.write_text(page("Date range", body), encoding="utf-8")
    return f


def refresh_day_bars(out):
    """Put the day tabs on the list pages of every day (run after pages were made, so the tabs know all days)."""
    days = day_folders(out)
    if len(days) < 1:
        return 0
    n = 0
    for day, fname in days.items():
        for d in sorted((Path(out) / "html").glob(day + "*")):
            if not d.is_dir():
                continue
            for f in list(d.glob("*_PATIENTS.html")) + list(d.glob("PHONE.html")) + list(d.glob("FILES_LIST.html")) + list(d.glob("WARD_*.html")):
                if f.name == "PT_LINKS_PRIVATE.html":
                    continue
                txt = f.read_text(encoding="utf-8")
                if "<!--DAYBAR-->" not in txt:
                    continue
                target = f.name if all((Path(out) / "html" / days[x] / f.name).exists() for x in days) else "ALL_PATIENTS.html"
                bar = day_bar(days, d.name[:10], target) if target == f.name else day_bar(days, d.name[:10], "ALL_PATIENTS.html")
                new = re.sub(r"<!--DAYBAR-->.*?<!--/DAYBAR-->", lambda m: bar, txt, count=1, flags=re.S)
                if new != txt:
                    f.write_text(new, encoding="utf-8")
                    n += 1
    return n


def build_missing_days(conn, out, base="", chart_links=False):
    """Make the round-sheet pages of every day in the database that has none yet (last download of each day)."""
    made = 0
    have = day_folders(out)
    for sid in last_snapshot_per_day(conn):
        day = conn.execute("SELECT substr(fetched_at,1,10) FROM snapshots WHERE id=?", (sid,)).fetchone()[0]
        if day in have:
            continue
        print(f"Making the pages of {day} (snapshot {sid}) ...", flush=True)
        build_views(conn, sid, out, {"html"}, base, chart_links)
        made += 1
    return made


RUN_DIR_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})([a-z]{0,2})$")


def dir_size(p):
    p = Path(p)
    if p.is_file():
        return p.stat().st_size
    n = 0
    for r, _d, fs in os.walk(p):
        for f in fs:
            try:
                n += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return n


def old_run_folders(out):
    """Folders of earlier runs of the same day (2026-10-08, 2026-10-08a ...): only the newest of each day is still used by the
    day bar, DAYS.html and RANGE.html; the older ones are exact leftovers that build can remake from the database."""
    old = []
    for kind in ("html", "drugs", "wards", "case", "pdf"):
        root = Path(out) / kind
        if not root.is_dir():
            continue
        by_day = {}
        for d in root.iterdir():
            m = RUN_DIR_RE.match(d.name)
            if d.is_dir() and m:
                by_day.setdefault(m.group(1), []).append((len(m.group(2)), m.group(2), d))
        for runs in by_day.values():
            runs.sort()
            old += [d for _l, _s, d in runs[:-1]]
    return old


def prune_run_folders(out, say=print):
    old = old_run_folders(out)
    freed = 0
    for d in old:
        freed += dir_size(d)
        shutil.rmtree(d, ignore_errors=True)
    if old:
        say(f"  removed {len(old)} older run folder(s) of the same days, freed {freed / 1e6:.1f} MB ")
    return freed


def write_days_index(conn, out):
    """DAYS.html in the output folder: every day in the database, with links to the pages already made for that day."""
    out = Path(out)
    rows = ""
    for sid, at, complete, n in list_days(conn):
        day = str(at)[:10]
        links = []
        for kind, pat, label in (("html", "ALL_PATIENTS.html", "round sheets"), ("html", "FILES_LIST.html", "file list"),
                                 ("drugs", "*.html", "drug chart"), ("wards", "WARD_DRUGS.html", "ward drugs")):
            for d in sorted((out / kind).glob(day + "*")):
                for f in sorted(d.glob(pat))[:1]:
                    links.append(f"<a href='{quote(os.path.relpath(f, out).replace(os.sep, '/'))}'>{label}{(' ' + d.name[len(day):]) if len(d.name) > len(day) else ''}</a>")
        todo = "" if links else f"<code>build --date {day}</code>"
        rows += (f"<tr><td><b>{E(day)}</b></td><td>{E(eth_iso(str(at)[:10]))}</td><td>{E(str(at)[11:16])}</td><td>{sid}</td><td>{n}</td>"
                 f"<td>{'yes' if complete else 'unfinished'}</td><td>{' · '.join(links) or todo}</td></tr>")
    body = ("<h2>Days in the database</h2><p>Open a day's pages below. A day without links is made with the command shown "
            "(add <code>--out</code> / <code>--db</code> if you use other folders); <code>build --all-days</code> makes every day.</p>"
            "<table><tr><th>Date</th><th>Ethiopian</th><th>Time</th><th>Snapshot</th><th>Patients</th><th>Finished</th><th>Pages</th></tr>"
            + rows + "</table>")
    save_file(out / "DAYS.html", page("Days", body))
    return out / "DAYS.html"


def cmd_days(a):
    conn = open_db(a.db or Path(a.out) / "master.db")
    print("snapshot  date        time   patients  finished")
    for sid, at, complete, n in list_days(conn):
        print(f"{sid:>8}  {str(at)[:10]}  {str(at)[11:16]}  {n:>8}  {'yes' if complete else 'unfinished'}")
    print("\nSee a day:  build --date YYYY-MM-DD      every day:  build --all-days      overview page:  DAYS.html")
    write_days_index(conn, Path(a.out))


def cmd_build(a):
    out = Path(a.out)
    conn = open_db(a.db or out / "master.db")
    if getattr(a, "all_days", False):
        sids = last_snapshot_per_day(conn)
    elif getattr(a, "date", None):
        sid = snapshot_of_day(conn, a.date)
        if not sid:
            days = ", ".join(sorted({str(r[1])[:10] for r in list_days(conn)}))
            sys.exit(f"No download from {a.date} in the database. Days available: {days}")
        sids = [sid]
    else:
        sid = a.snapshot or latest_snapshot(conn)
        sids = [sid] if sid else []
    if not sids:
        sys.exit("The database is empty: run 'fetch' first.")
    if not getattr(a, "no_tidy", False):
        print("Tidying the database (duplicates, unused data) ...", flush=True)
        bk = None if getattr(a, "no_backup", False) else backup_db(conn, a.db or out / "master.db", out)
        if not tidy_db(conn, a.db or out / "master.db", keep_n(a), protect=sids, out=out):
            print("  already compact")
        if check_db(conn, backup=bk):
            drop_backup(bk, a)
    for sid in sids:
        day = conn.execute("SELECT substr(fetched_at,1,10) FROM snapshots WHERE id=?", (sid,)).fetchone()[0]
        if getattr(a, "all_days", False) and not getattr(a, "rebuild", False) and (out / "html" / day).exists():
            print(f"{day}: pages already exist, skipped (use --rebuild to make them again)")
            continue
        print(f"Building views from snapshot {sid} ({conn.execute('SELECT fetched_at FROM snapshots WHERE id=?', (sid,)).fetchone()[0][:16]}; no server needed)")
        build_views(conn, sid, out, views_of(a), a.base, a.chart_links)
    if "html" in views_of(a) and not getattr(a, "no_other_days", False):
        build_missing_days(conn, out, a.base, a.chart_links)
    if "html" in views_of(a):
        refresh_day_bars(out)
        write_range_page(conn, out)
    print(f"Days overview: {write_days_index(conn, out)}")
    if ON_EXISTS == "folder" and getattr(a, "prune_old_runs", False):
        prune_run_folders(out)


def cmd_drugs(a):
    out = Path(a.out)
    conn = open_db(a.db or out / "master.db")
    sid = a.snapshot or latest_snapshot(conn)
    if not sid:
        sys.exit("The database is empty: run 'fetch' first.")
    _DV.clear()
    for code, meta, data, files in load_snapshot(conn, sid):    # fill who / state / timeline from the stored raw record
        save_patient(conn, sid, code, meta, data, files)
    conn.commit()
    day_ = conn.execute("SELECT fetched_at FROM snapshots WHERE id=?", (sid,)).fetchone()[0][:10]
    fmts = set(a.formats.split(","))
    if getattr(a, "pdf", False):
        fmts.add("pdf")
    else:
        fmts.discard("pdf")
    globals()["RUN_TAG"] = pick_run_tag(([out / "drugs" / day_] if fmts & {"html", "csv", "xlsx"} else [])
                                        + ([out / "pdf" / day_] if "pdf" in fmts else []))
    export_drugs(conn, sid, out, fmts)


def cmd_pdf(a):
    """PDFs to share: ward round sheet + drug chart, straight from the database."""
    out = Path(a.out)
    conn = open_db(a.db or out / "master.db")
    sid = a.snapshot or latest_snapshot(conn)
    if not sid:
        sys.exit("The database is empty: run 'fetch' first.")
    print(f"Making PDFs from snapshot {sid} (no server needed)")
    build_views(conn, sid, out, {"pdf"})


def cmd_export(a):
    out = Path(a.out)
    conn = open_db(a.db or out / "master.db")
    ids = [r[0] for r in conn.execute("SELECT id FROM snapshots WHERE complete=1 ORDER BY id")] if a.all_snapshots \
        else [a.snapshot or latest_snapshot(conn)]
    if not ids or ids == [None]:
        sys.exit("The database is empty: run 'fetch' first.")
    for sid in ids:
        _DV.clear()
        for code, meta, data, files in load_snapshot(conn, sid):    # fill who / state columns from the stored raw record
            save_patient(conn, sid, code, meta, data, files)
        conn.commit()
        day_ = conn.execute("SELECT fetched_at FROM snapshots WHERE id=?", (sid,)).fetchone()[0][:10]
        globals()["RUN_TAG"] = pick_run_tag([Path(out) / "data" / f"snapshot_{sid}_{day_}"])
        export_data(conn, sid, out, text=not a.no_text, encoding=a.encoding)


def cmd_drugfields(a):
    """Show how every field of the medication-administration form is understood (drug / time / who / dose / result / note)."""
    conn = open_db(a.db or Path(a.out) / "master.db")
    sid = a.snapshot or latest_snapshot(conn)
    if not sid:
        sys.exit("The database is empty: run 'fetch' first.")
    seen = {}
    for code, meta, data, files in load_snapshot(conn, sid):
        for e in encounters_of(data):
            for o in e.get("observations") or []:
                for dt, path, v, cls, ab in flat_obs(o):
                    if not ADMIN_RX.search(path[0]):
                        continue
                    leaf = path[-1].strip()
                    kind = ("time" if F_TIME.search(leaf) else "drug" if DRUG_FIELD_RX.search(leaf) else "WHO GAVE IT" if F_BY.search(leaf)
                            else "route" if F_ROUTE.search(leaf) else "note" if F_NOTE.search(leaf)
                            else "dose" if F_DOSE.search(leaf) and re.search(r"\d", str(v)) else "RESULT (given/held)" if F_STATUS.search(leaf)
                            else "dose" if F_DOSE.search(leaf) else "note (unrecognised)")
                    seen.setdefault((path[0], " › ".join(path[1:]) or path[0], kind), []).append(str(v))
    if not seen:
        print("No medication-administration form found in this snapshot.")
    print(f"{'understood as':<22} {'form':<28} field   (examples)")
    for (form, field, kind), vals in sorted(seen.items(), key=lambda kv: (kv[0][2], kv[0][0], kv[0][1])):
        print(f"{kind:<22} {form[:28]:<28} {field}   ({len(vals)}x, e.g. {', '.join(dict.fromkeys(v[:25] for v in vals[:6]))})")
    print("\nIf a field is in the wrong group, edit F_TIME / F_BY / F_ROUTE / F_NOTE / F_DOSE / F_STATUS near the top of the drug section.")


def cmd_fields(a):
    """List every form field in the latest snapshot and the tab it is sorted into (edit NOTE_TABS to change)."""
    conn = open_db(a.db or Path(a.out) / "master.db")
    sid = a.snapshot or latest_snapshot(conn)
    if not sid:
        sys.exit("The database is empty: run 'fetch' first.")
    seen = {}
    for form, path, n in conn.execute("SELECT form, path, COUNT(*) FROM observations WHERE snapshot_id=? GROUP BY form, path", (sid,)):
        full = (form,) + tuple(x for x in path.split(" › ") if x)
        skip = ADMIN_RX.search(form) or is_vitals_field(full)
        seen[(form, path)] = ("(vitals/drug chart - own tab)" if skip else topic_of(full), n)
    print(f"{'tab':<8} {'form':<30} field   (count)")
    for (form, path), (tab, n) in sorted(seen.items(), key=lambda kv: (kv[1][0], kv[0])):
        print(f"{tab:<8} {form[:30]:<30} {path}   ({n})")


def cmd_cal(a):
    """Convert dates, or turn an Ethiopian month into a Gregorian range for SQL."""
    today = today_local().isoformat()
    if a.month:                                    # --month 2019-01  (Ethiopian year-month)
        y, m = (int(x) for x in a.month.split("-"))
        first, last = eth_to_greg(y, m, 1), eth_to_greg(y, m, 30 if m < 13 else (6 if y % 4 == 3 else 5))
        f, l = "%04d-%02d-%02d" % first, "%04d-%02d-%02d" % last
        print(f"Ethiopian {ET_MONTHS[m - 1]} {y}  =  Gregorian {f}  to  {l}")
        print(f"SQL (Gregorian columns):  WHERE date BETWEEN '{f}' AND '{l} 23:59'")
        print(f"SQL (Ethiopian columns):  WHERE date_et LIKE '{y:04d}-{m:02d}-%'")
        return
    src = a.date or today
    if a.et:
        g = greg_iso(src)
        if not g:
            sys.exit(f"{src} is not a valid Ethiopian date (use YYYY-MM-DD, month 1-13)")
        print(f"Ethiopian {src}  =  Gregorian {g}")
    else:
        e = eth_iso(src)
        if not e:
            sys.exit(f"{src} is not a valid Gregorian date (use YYYY-MM-DD)")
        print(f"Gregorian {src}  =  Ethiopian {e}  ({eth_long(src)})")



DERIVED_TABLES = ("diagnoses", "drugs", "administrations", "labs", "vitals", "observations", "orders", "events", "visits",
                  "files", "timeline", "fetch_errors")


def keep_n(a):
    """--keep-derived: 'dup' (default) = delete only DUPLICATED table rows, keep everything that differs;
    'all' = delete nothing; a number N = old behaviour (keep the table rows of the newest N snapshots only)."""
    v = str(getattr(a, "keep_derived", "dup") or "dup").strip().lower()
    if v in ("dup", "dups", "dedupe", "duplicates"):
        return "dup"
    return None if v == "all" else max(1, int(v))


def dedupe_rows(conn, protect=(), say=print):
    """Delete a table row of an OLDER finished snapshot when the identical row (same patient, every column the same) is in a
    NEWER finished snapshot. The newest download stays complete; older ones keep only what changed or disappeared since.
    Rows inside one snapshot are never touched, unfinished downloads and the snapshots being built are left alone, and the
    complete server archive (raw_full_json) is untouched, so 'build --snapshot N' can always rebuild a full day."""
    done = [r[0] for r in conn.execute("SELECT id FROM snapshots WHERE complete=1 ORDER BY id DESC")]
    if len(done) < 2:
        return 0
    qs = ",".join("?" * len(done))
    prot = {int(x) for x in protect if x}
    total = 0
    for t in DERIVED_TABLES:
        if t == "fetch_errors":
            continue
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({t})") if r[1] != "snapshot_id"]
        if not cols:
            continue
        sel = ", ".join(f'"{c}"' for c in cols)
        seen, cur, cur_sid, dele = set(), set(), None, []
        for rid, sid, *vals in conn.execute(f"SELECT rowid, snapshot_id, {sel} FROM {t} WHERE snapshot_id IN ({qs}) "
                                            f"ORDER BY snapshot_id DESC", done):
            if sid != cur_sid:
                seen |= cur
                cur, cur_sid = set(), sid
            k = hashlib.blake2b(repr(vals).encode("utf-8", "replace"), digest_size=12).digest()
            if k in seen and sid not in prot:
                dele.append(rid)
            cur.add(k)
        for i in range(0, len(dele), 500):
            conn.executemany(f"DELETE FROM {t} WHERE rowid=?", ((r,) for r in dele[i:i + 500]))
        conn.commit()
        total += len(dele)
    if total:
        say(f"  removed {total} duplicated table row(s) (identical to the same row in a newer download; "
            f"the newest download and the full archive are kept)")
    return total


def backup_db(conn, db_path, out, keep=2, say=print):
    """Consistent copy of the database (SQLite online-backup API) BEFORE the tidy step rewrites it; the copy is checked,
    only the newest `keep` copies are kept. Contains patient data like the database itself: protect it the same way."""
    tmp = None
    try:
        db_path = Path(db_path)
        size = db_path.stat().st_size
        bdir = Path(out) / "backup"
        bdir.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(bdir).free < size * 1.3 + 50 * 2**20:
            say("  backup skipped: not enough free disk space (the database itself is untouched)")
            return None
        final = bdir / f"{db_path.stem}_{now_local():%Y-%m-%d_%H%M%S}.db"
        tmp = final.with_name(final.name + ".part")
        dst = sqlite3.connect(tmp)
        try:
            conn.backup(dst)
            ok = dst.execute("PRAGMA quick_check").fetchone()[0]
        finally:
            dst.close()
        if ok != "ok":
            raise RuntimeError("the copy failed its own check: " + str(ok)[:100])
        os.replace(tmp, final)
        for old in sorted(bdir.glob(f"{db_path.stem}_*.db"))[:-keep]:
            old.unlink(missing_ok=True)
        say(f"  safety copy of the database: {final}")
        return final
    except Exception as e:
        say(f"  safety copy skipped ({str(e)[:120]})")
        if tmp is not None:
            Path(tmp).unlink(missing_ok=True)
        return None


def drop_backup(bk, a):
    """The safety copy only has to exist while the tidy step runs; once the database passed its check it is removed (space)."""
    if bk and not getattr(a, "keep_backup", False):
        Path(bk).unlink(missing_ok=True)
        try:
            Path(bk).parent.rmdir()
        except OSError:
            pass


def check_db(conn, say=print, backup=None):
    ok = conn.execute("PRAGMA quick_check").fetchone()[0]
    if ok == "ok":
        say("  database check: ok")
        return True
    say(f"  ⚠ DATABASE CHECK FAILED: {str(ok)[:150]}" + (f"\n    the safety copy made just before is: {backup}" if backup else ""))
    return False


def tidy_db(conn, path, keep="dup", protect=(), out=None, keep_spool=False, say=print):
    """Remove everything that is stored twice or can be rebuilt, in one pass. Safe to run any time:
       1. old plain-JSON records -> shared compressed pieces, old zlib pieces -> LZMA
       2. raw_records (third copy of the archive) removed
       3. table rows (drugs, labs, observations ...) that are DUPLICATES of the same row in a newer download are deleted
          (--keep-derived dup, the default); 'all' keeps every row, a number N keeps only the newest N snapshots' rows
       4. pieces no record uses any more removed; finished download copies in raw_spool removed
       5. file shrunk (VACUUM) only when something was removed or more than 10% of the file is free space.
       Compression is only done for records / pieces that are NOT already compressed, so a second run does nothing."""
    wal = Path(str(path) + "-wal")
    before = Path(path).stat().st_size + (wal.stat().st_size if wal.exists() else 0)
    changed = 0
    # 1a. plain JSON -> pieces
    n = 0
    for sid, code, rj, fj in conn.execute(      # only records that are not yet compressed (already packed ones are not even read)
            "SELECT snapshot_id, code, raw_json, raw_full_json FROM patients "
            "WHERE (raw_json IS NOT NULL AND raw_json<>'' AND raw_json NOT LIKE '{\"$cas\"%') "
            "OR (raw_full_json IS NOT NULL AND raw_full_json<>'' AND raw_full_json NOT LIKE '{\"$cas\"%')").fetchall():
        new = {}
        for col, txt in (("raw_json", rj), ("raw_full_json", fj)):
            if txt and not is_cas(txt):
                obj = json.loads(txt)
                if col == "raw_json" and isinstance(obj, dict):
                    obj.pop("_raw_complete", None)
                new[col] = cas_pack(conn, obj)
        if new:
            conn.execute(f"UPDATE patients SET {', '.join(c + '=?' for c in new)} WHERE snapshot_id=? AND code=?", (*new.values(), sid, code))
            n += 1
            if n % 20 == 0:
                conn.commit()
    conn.commit()
    if n:
        say(f"  {n} patient record(s) moved to shared compressed storage")
        changed += n
    # 1b. zlib pieces -> LZMA
    old = conn.execute("SELECT h FROM blobs WHERE substr(z,1,1)=x'78'").fetchall()
    redone = 0
    for i, (h,) in enumerate(old, 1):
        z = conn.execute("SELECT z FROM blobs WHERE h=?", (h,)).fetchone()[0]
        z2 = _pack_bytes(zlib.decompress(z))
        if len(z2) < len(z):
            conn.execute("UPDATE blobs SET z=? WHERE h=?", (z2, h))
            redone += 1
        if i % 200 == 0:
            conn.commit()
    conn.commit()
    if redone:
        say(f"  {redone} stored piece(s) recompressed with LZMA")
        changed += redone
    # 2.
    k = conn.execute("DELETE FROM raw_records").rowcount
    if k:
        say(f"  removed {k} raw_records row(s) (duplicate of the archive)")
        changed += k
    # 3.
    if keep == "dup":
        changed += dedupe_rows(conn, protect, say)
    elif keep is not None:
        ids = [r[0] for r in conn.execute("SELECT id FROM snapshots ORDER BY fetched_at DESC, id DESC LIMIT ?", (keep,))]
        ids += [r[0] for r in conn.execute(      # an unfinished download newer than the last finished one stays (resumable)
            "SELECT id FROM snapshots WHERE complete=0 AND fetched_at > COALESCE((SELECT MAX(fetched_at) FROM snapshots WHERE complete=1), '')")]
        ids += [int(x) for x in protect if x]
        ids = sorted(set(ids))
        if ids:
            qs = ",".join("?" * len(ids))
            tot = 0
            for t in DERIVED_TABLES:
                tot += conn.execute(f"DELETE FROM {t} WHERE snapshot_id NOT IN ({qs})", ids).rowcount
            conn.commit()
            if tot:
                say(f"  removed {tot} table row(s) of older snapshots (kept snapshot(s) {ids}; "
                    f"older ones come back with:  build --snapshot N)")
                changed += tot
    # 4.
    used = set()
    for (rj, fj) in conn.execute("SELECT raw_json, raw_full_json FROM patients"):
        used |= cas_hashes(rj) | cas_hashes(fj)
    conn.execute("CREATE TEMP TABLE IF NOT EXISTS used(h TEXT PRIMARY KEY)")
    conn.execute("DELETE FROM used")
    conn.executemany("INSERT OR IGNORE INTO used VALUES(?)", ((h,) for h in used))
    g = conn.execute("DELETE FROM blobs WHERE h NOT IN (SELECT h FROM used)").rowcount
    conn.commit()
    if g:
        say(f"  removed {g} unused stored piece(s)")
        changed += g
    if out is not None and not keep_spool:
        sp = Path(out) / "raw_spool"
        if sp.exists():
            for d in sorted(sp.glob("snapshot_*")):
                try:
                    sid = int(d.name.split("_")[1])
                except ValueError:
                    continue
                r = conn.execute("SELECT complete FROM snapshots WHERE id=?", (sid,)).fetchone()
                if r and r[0] == 1:
                    shutil.rmtree(d, ignore_errors=True)
                    say(f"  removed raw_spool/{d.name} (finished; the data is in the database)")
    # 5.
    free = conn.execute("PRAGMA freelist_count").fetchone()[0]
    pages = conn.execute("PRAGMA page_count").fetchone()[0] or 1
    if changed or free / pages > 0.10:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.execute("ANALYZE")
        conn.commit()
        conn.execute("VACUUM")
    after = Path(path).stat().st_size + (wal.stat().st_size if wal.exists() else 0)
    if changed:
        say(f"  database file: {before/1e6:.1f} MB -> {after/1e6:.1f} MB")
    return changed


def cmd_compact(a):
    path = Path(a.db or Path(a.out) / "master.db")
    if not path.exists():
        sys.exit(f"{path} not found")
    conn = open_db(path)
    if not tidy_db(conn, path, keep_n(a), out=a.out, keep_spool=a.keep_spool):
        print("  nothing to tidy: the database is already compact")
    conn.close()


MERGE_TABLES = ("patients",) + DERIVED_TABLES


def cmd_merge(a):
    """Put several database files into ONE (master.db): same snapshots are never added twice, shared pieces stored once."""
    target = Path(a.db or Path(a.out) / "master.db")
    conn = open_db(target)
    for src in a.sources:
        sp = Path(src)
        if not sp.exists() or sp.resolve() == target.resolve():
            print(f"skipping {src}")
            continue
        conn.execute("ATTACH DATABASE ? AS src", (str(sp),))
        try:
            have = {r[0] for r in conn.execute("SELECT name FROM src.sqlite_master WHERE type='table'")}
            if "snapshots" not in have or "patients" not in have:
                print(f"{src}: not a round-tool database, skipped")
                continue
            scols = [r[1] for r in conn.execute("PRAGMA src.table_info(snapshots)")]
            tcols = [r[1] for r in conn.execute("PRAGMA main.table_info(snapshots)")]
            common = [c for c in scols if c in tcols and c != "id"]
            added = skipped = 0
            idmap = {}
            for row in conn.execute(f"SELECT id, {','.join(common)} FROM src.snapshots ORDER BY fetched_at, id").fetchall():
                d = dict(zip(["id"] + common, row))
                dup = conn.execute("SELECT id FROM main.snapshots WHERE fetched_at=? AND COALESCE(base,'')=COALESCE(?,'')",
                                   (d["fetched_at"], d.get("base"))).fetchone()
                if dup:
                    skipped += 1
                    continue
                cur = conn.execute(f"INSERT INTO main.snapshots({','.join(common)}) VALUES({','.join('?' * len(common))})",
                                   [d[c] for c in common])
                idmap[d["id"]] = cur.lastrowid
                added += 1
            if idmap and "blobs" in have:
                conn.execute("INSERT OR IGNORE INTO main.blobs SELECT h, z FROM src.blobs")
            for t in MERGE_TABLES:
                if t not in have:
                    continue
                s_ = [r[1] for r in conn.execute(f"PRAGMA src.table_info({t})")]
                t_ = [r[1] for r in conn.execute(f"PRAGMA main.table_info({t})")]
                cols = [c for c in s_ if c in t_ and c != "snapshot_id"]
                for old, new in idmap.items():
                    conn.execute(f"INSERT INTO main.{t}(snapshot_id,{','.join(cols)}) "
                                 f"SELECT ?,{','.join(cols)} FROM src.{t} WHERE snapshot_id=?", (new, old))
            conn.commit()
            print(f"{src}: {added} snapshot(s) added, {skipped} already in {target.name}")
        finally:
            conn.execute("DETACH DATABASE src")
    # patient index = first / last time each patient was downloaded, taken from the merged snapshots themselves
    conn.execute("INSERT OR IGNORE INTO patient_index(patient_id, first_seen, last_seen, latest_snapshot_id) "
                 "SELECT DISTINCT patient_id, '', '', 0 FROM patients WHERE COALESCE(patient_id,'')<>''")
    conn.execute("""UPDATE patient_index SET
        first_seen = (SELECT MIN(s.fetched_at) FROM patients p JOIN snapshots s ON s.id=p.snapshot_id WHERE p.patient_id=patient_index.patient_id),
        last_seen  = (SELECT MAX(s.fetched_at) FROM patients p JOIN snapshots s ON s.id=p.snapshot_id WHERE p.patient_id=patient_index.patient_id),
        latest_snapshot_id = (SELECT s.id FROM patients p JOIN snapshots s ON s.id=p.snapshot_id WHERE p.patient_id=patient_index.patient_id
                              ORDER BY s.fetched_at DESC, s.id DESC LIMIT 1)""")
    conn.execute("""UPDATE patient_index SET
        name=(SELECT p.name FROM patients p WHERE p.snapshot_id=patient_index.latest_snapshot_id AND p.patient_id=patient_index.patient_id),
        given_name=(SELECT p.given_name FROM patients p WHERE p.snapshot_id=patient_index.latest_snapshot_id AND p.patient_id=patient_index.patient_id),
        middle_name=(SELECT p.middle_name FROM patients p WHERE p.snapshot_id=patient_index.latest_snapshot_id AND p.patient_id=patient_index.patient_id),
        family_name=(SELECT p.family_name FROM patients p WHERE p.snapshot_id=patient_index.latest_snapshot_id AND p.patient_id=patient_index.patient_id)""")
    conn.commit()
    tidy_db(conn, target, keep_n(a), out=a.out, keep_spool=True)
    conn.close()
    print(f"Merged into {target}. You can delete the other database files once you have checked it.")


def cmd_sql(a):
    conn = open_db(a.db or Path(a.out) / "master.db")
    cur = conn.execute(a.query)
    cols = [c[0] for c in cur.description or []]
    rows = cur.fetchall()
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(rows)
        print(f"{len(rows)} rows written to {a.csv}")
        return
    print("\t".join(cols))
    for r in rows:
        print("\t".join("" if x is None else str(x) for x in r))
    print(f"({len(rows)} rows)")


def cmd_space(a):
    """Where the disk space goes, and what can be freed."""
    out = Path(a.out)
    db = Path(a.db or out / "master.db")
    if not out.exists():
        sys.exit(f"{out} does not exist.")
    notes = {"files": "images and documents downloaded from Bahmni (original size: the biggest part when there are many scans)",
             "html": "round-sheet pages, one folder per day AND per run (2026-10-08, 2026-10-08a, b ...) - each run is a full copy",
             "drugs": "drug chart pages/CSV/Excel, one folder per run", "wards": "ward drug pages, one folder per run",
             "case": "case packs, one folder per run", "pdf": "PDFs, one folder per run", "data": "CSV exports for jamovi, one folder per snapshot",
             "raw_spool": "crash-safety copy of the download (deleted when the snapshot is finished)",
             "backup": "safety copy of master.db (deleted after a successful check unless --keep-backup)",
             "master.db": "the database: every patient of every download (deduplicated, LZMA-packed)"}
    rows = sorted(((dir_size(p), p.name) for p in out.iterdir()), reverse=True)
    total = sum(r[0] for r in rows) or 1
    print(f"Disk use of {out}  (total {total / 1e6:.1f} MB)\n")
    for size, name in rows:
        if size < 1024:
            continue
        print(f"  {size / 1e6:>9.1f} MB  {100 * size / total:>4.0f}%  {name:<12} {notes.get(name, '')}")
    if db.exists():
        try:
            conn = sqlite3.connect(db)
            tb = conn.execute("SELECT name, SUM(pgsize) FROM dbstat GROUP BY name ORDER BY 2 DESC LIMIT 6").fetchall()
            print("\nInside master.db: " + ", ".join(f"{n} {b / 1e6:.1f} MB" for n, b in tb if b))
            free, pages = conn.execute("PRAGMA freelist_count").fetchone()[0], conn.execute("PRAGMA page_count").fetchone()[0] or 1
            print(f"  unused space inside the file: {100 * free / pages:.0f}%  (compact / VACUUM gives it back)")
            conn.close()
        except sqlite3.Error:
            print("\n(this SQLite has no table-size statistics; run: schema)")
    old = old_run_folders(out)
    if old:
        print(f"\nOlder run folders of the same days: {len(old)} folders, {sum(dir_size(d) for d in old) / 1e6:.1f} MB  -> python {Path(sys.argv[0]).name} space --clean")
    if getattr(a, "clean", False):
        print()
        prune_run_folders(out)
        bd = out / "backup"
        if bd.is_dir():
            print(f"  removed backup/ ({dir_size(bd) / 1e6:.1f} MB)")
            shutil.rmtree(bd, ignore_errors=True)
        print("  next: python " + Path(sys.argv[0]).name + " compact   (shrinks master.db)")
    else:
        print("\nSmaller from now on:  --no-files (skip images/documents)  |  --on-exists overwrite (no a/b/c copies)  |  --views html (fewer outputs)")


def cmd_schema(a):
    for name, sql in open_db(a.db or Path(a.out) / "master.db").execute(
            "SELECT name, sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY type DESC, name"):
        print(sql + ";\n")
    print("Handy: WHERE snapshot_id = (SELECT snapshot_id FROM latest)")


def dshape(x, depth=0, maxd=5):
    if isinstance(x, dict):
        if depth >= maxd:
            return f"dict({len(x)} keys)"
        return {k: dshape(v, depth + 1, maxd) for k, v in list(x.items())[:40]}
    if isinstance(x, list):
        return [f"list[{len(x)}]"] + ([dshape(x[0], depth + 1, maxd)] if x else [])
    return type(x).__name__


def cmd_probe(a):
    """Structure only (field names, types, counts, HTTP codes): safe to send for tuning."""
    R = []
    log = lambda *x: (R.append(" ".join(str(i) for i in x)), print(*x, flush=True))
    log("== environment ==")
    log("python", sys.version.split()[0], "| requests", requests.__version__, "|", platform.platform())
    api = connect(a)
    uuid = None
    if a.patients:
        uuid = (UUID.findall(Path(a.patients).read_text()) or [None])[0]
    else:
        log("\n== admission wards (names only) ==")
        for w in admission_wards(api):
            log(" -", w["name"])
        wards = choose_wards(api, a.ward, a.admission, a.ward_uuid, a.all_wards)

        def probe_loc(loc_uuid, name, depth=0):
            pad = "   " + "  " * depth
            try:
                r = api.get(f"admissionLocation/{loc_uuid}", v="full")
            except Exception as e:
                log(f"{pad}- {name}: FAILED {str(e)[:80]}")
                return
            bl = r.get("bedLayouts") or []
            log(f"{pad}- {name}: totalBeds={r.get('totalBeds')} occupiedBeds={r.get('occupiedBeds')} "
                f"bedLayouts={len(bl)} patients_in_beds={len(list(walk_patients(bl)))}")
            for ch in (r.get("ward") or {}).get("childLocations") or []:
                if depth < 4:
                    probe_loc(ch["uuid"], ch.get("display") or "?", depth + 1)
        for w in wards:
            log(f"\n-- {w['name']} (room tree)")
            probe_loc(w["uuid"], w["name"])
            place = {}
            ids = find_ward_patients(api, w, place=place)
            log(f"   find_ward_patients: {len(ids)} patients; rooms: "
                f"{sorted({(v[2] + ' / ' if len(v) > 2 and v[2] else '') + v[0] for v in place.values()})}")
            if ids and not uuid:
                uuid = ids[0]
    if not uuid:
        log("\nNo patient found to probe; send me the lines above.")
    else:
        log("\n== one patient (structure only) ==")
        data = collect(api, uuid)
        counts, errs = check_summary(data)
        log("counts:", json.dumps(counts))
        log("errors:", errs or "none")
        ev = admin_events(data)
        log(f"\nadministration events: {len(ev)}; form field names: {sorted({k for e in ev for k in e['fields']})}")
        orders = drug_orders(data)
        log(f"drug orders: {len(orders)}; empty fields in them: "
            f"{sorted({k for x in orders for k, v in x.items() if v in ('', None)})}")
        for k, v in data.items():
            log(f"\n[{k}]", json.dumps(dshape(v), indent=1)[:2500])
        wanted = find_files(data)
        log(f"\n== images/documents referenced: {len(wanted)} ==")
        for w in wanted[:4]:
            ext = w["rel"].rsplit(".", 1)[-1].lower()
            for b in ("document_images", "uploaded_results"):
                try:
                    r = api.raw(f"{api.base}/{b}/{quote(w['rel'].lstrip('/'))}")
                    log(f" kind={w['kind']} ext={ext} base=/{b}/ -> HTTP {r.status_code} {r.headers.get('Content-Type','')}")
                except requests.RequestException as e:
                    log(f" kind={w['kind']} ext={ext} base=/{b}/ -> error {str(e)[:60]}")
    Path("probe_report.txt").write_text("\n".join(R))
    print("\nWrote probe_report.txt: skim it, then send it to me.")


def load_mock_server():
    try:
        import bahmni_mock_server as ms
        return ms
    except ModuleNotFoundError:
        import importlib.util
        here = Path(__file__).resolve().parent
        found = sorted(here.glob("bahmni_mock_server*.py"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not found:
            sys.exit("Put bahmni_mock_server.py in the same folder as this script to use 'demo'.")
        spec = importlib.util.spec_from_file_location("bahmni_mock_server", found[0])
        ms = importlib.util.module_from_spec(spec)
        sys.modules["bahmni_mock_server"] = ms
        spec.loader.exec_module(ms)
        return ms


def cmd_demo(a):
    import threading
    ms = load_mock_server()
    srv = ms.run_mock_server(a.port, a.slow, quiet=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ns = argparse.Namespace(base=f"http://127.0.0.1:{a.port}", patients=None, ward="Medical Ward 9", admission=None,
                            all_wards=False, ward_uuid=None, list_query=None, debug=False, timeout=30, verify_tls=False,
                            out=a.out, db=None, views="html,md,drugs", max=None, list_only=False, no_files=False,
                            chart_links=True, on_exists=a.on_exists, yes=True, user="demo", password="demo", demo_pick=True)
    print("DEMO: fake hospital with invented patients. Nothing here is real.\n")
    cmd_fetch(ns)
    srv.shutdown()
    me = Path(sys.argv[0]).name
    print(f"\nDemo finished. Open these in your browser:\n  {a.out}/html/<today>/ALL_PATIENTS.html\n  {a.out}/drugs/<today>/DRUG_CHART.html\n"
          f"Then try:\n  python {me} sql \"SELECT code, name, status FROM drugs\" --out {a.out}\n"
          f"  python {me} drugs --out {a.out}\n  python {me} build --out {a.out} --on-exists version")


def main():
    ap = argparse.ArgumentParser(description="Bahmni ward tool: fetch -> SQLite database -> HTML / Markdown views")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--out", default="ward_data", help="working folder (default ward_data)")
        p.add_argument("--db", help="database file (default <out>/master.db)")

    def pdf_opts(p, flag=True):
        if flag:
            p.add_argument("--pdf", action="store_true", help="also make the PDFs (ward round sheet + drug chart). Without --pdf no PDF is made")
        p.add_argument("--calendar", choices=["greg", "eth"], default="greg", help="dates printed in the PDF: Gregorian (default) or Ethiopian")
        p.add_argument("--pdf-identity", action="store_true",
                       help="keep name / phone / birth date in the round-sheet PDF (default: left out, so the PDF can be shared)")
        p.add_argument("--pdf-tabs", help="sections in the round-sheet PDF, e.g. cc,hpi,plan,drugs  (default: all clinical ones; 'all' = every tab)")

    f = sub.add_parser("fetch", help="download from Bahmni into the database, then build the views")
    add_server_args(f)
    common(f)
    f.add_argument("--views", default="html,md,drugs,data,wards,case", help="html,md,drugs,data,wards,case,pdf (default: all but pdf - add --pdf for PDFs), or none")
    pdf_opts(f)
    f.add_argument("--max", type=int, default=None, help=argparse.SUPPRESS)  # legacy compatibility; no longer enforced
    f.add_argument("--list-only", action="store_true", help="only count the patients")
    f.add_argument("--no-other-days", action="store_true", help="do not also make the pages of other days that have none yet")
    f.add_argument("--keep-derived", default="dup", metavar="dup|N|all", help="after the download: dup (default) deletes table rows that are duplicates of a newer download; all keeps everything; N keeps only the newest N snapshots' rows")
    f.add_argument("--no-tidy", action="store_true", help="do not tidy the database after the download")
    f.add_argument("--no-backup", action="store_true", help="do not make a safety copy of the database (backup/) before tidying")
    f.add_argument("--keep-backup", action="store_true", help="keep the safety copy after the database check (default: removed, saves space)")
    f.add_argument("--keep-old-runs", action="store_true", help="(default now) older run folders of the same day (2026-10-08, 2026-10-08a ...) are kept")
    f.add_argument("--prune-old-runs", action="store_true", help="delete the older run folders of the same day after a good build (only the newest stays)")
    f.add_argument("--keep-spool", action="store_true", help="keep ward_data/raw_spool/ (a second copy of every download; by default deleted once saved in master.db)")
    f.add_argument("--yes", action="store_true", help="do not ask 'Download N patients?'")
    f.add_argument("--new", action="store_true", help="do not continue today's unfinished download: start a fresh snapshot")
    f.add_argument("--resume", action="store_true", help="also continue an unfinished download from an EARLIER day (today's is continued automatically)")
    f.add_argument("--chart-links", action="store_true",
                   help="add an 'Open chart in Bahmni' link to every sheet/note (opens the real chart when you are logged in)")
    f.add_argument("--no-text", action="store_true", help="analysis CSVs: leave out long free-text columns")
    f.add_argument("--no-files", action="store_true", help="skip image/document download")
    f.add_argument("--on-exists", choices=["folder", "overwrite", "skip", "version"], default="folder",
                   help="when files are saved again: folder (default: new folder 2026-10-08a, b, c ...), overwrite, skip, or version (keep both files)")
    f.set_defaults(fn=cmd_fetch)

    b = sub.add_parser("build", help="remake the views from the database (no server needed)")
    common(b)
    b.add_argument("--snapshot", type=int, help="snapshot id (default latest)")
    b.add_argument("--views", default="html,md,drugs,data,wards,case", help="html,md,drugs,data,wards,case,pdf (default: all but pdf - add --pdf for PDFs)")
    pdf_opts(b)
    b.add_argument("--chart-links", action="store_true",
                   help="add an 'Open chart in Bahmni' link to every sheet/note")
    b.add_argument("--base", default="", help="Bahmni address for the links (default: the one used when fetching)")
    b.add_argument("--on-exists", choices=["folder", "overwrite", "skip", "version"], default="folder",
                   help="when files are saved again: folder (default: new folder 2026-10-08a, b, c ...), overwrite, skip, or version (keep both files)")
    b.add_argument("--no-text", action="store_true", help="analysis CSVs: leave out long free-text columns")
    b.add_argument("--date", metavar="YYYY-MM-DD", help="build the pages of that day's download instead of the latest (see: days)")
    b.add_argument("--no-other-days", action="store_true", help="do not also make the pages of other days that have none yet")
    b.add_argument("--rebuild", action="store_true", help="with --all-days: also remake days whose pages already exist")
    b.add_argument("--all-days", action="store_true", help="build the pages of every day in the database (last download of each day)")
    b.add_argument("--keep-derived", default="dup", metavar="dup|N|all", help="tidy the database first: dup (default) deletes duplicated table rows; all keeps everything; N keeps the newest N snapshots' rows")
    b.add_argument("--no-tidy", action="store_true", help="do not tidy the database before building")
    b.add_argument("--no-backup", action="store_true", help="do not make a safety copy of the database (backup/) before tidying")
    b.add_argument("--keep-backup", action="store_true", help="keep the safety copy after the database check (default: removed, saves space)")
    b.add_argument("--keep-old-runs", action="store_true", help="(default now) older run folders of the same day (2026-10-08, 2026-10-08a ...) are kept")
    b.add_argument("--prune-old-runs", action="store_true", help="delete the older run folders of the same day after a good build (only the newest stays)")
    b.set_defaults(fn=cmd_build)

    cp = sub.add_parser("compact", help="shrink master.db: remove duplicated data, unused pieces, old spool copies (optionally old snapshot tables)")
    common(cp)
    cp.add_argument("--keep-derived", default="dup", metavar="dup|N|all",
                    help="dup (default) = delete the table rows (drugs, labs, observations ...) that are duplicated in a newer download and keep "
                         "every row that differs; N = keep only the newest N snapshots' rows (older ones are rebuilt from the archive by "
                         "'build --snapshot X'); all = keep every snapshot's tables")
    cp.add_argument("--keep-spool", action="store_true", help="do not delete raw_spool/")
    cp.set_defaults(fn=cmd_compact)

    dy = sub.add_parser("days", help="list the days in the database and make DAYS.html (links to each day's pages)")
    common(dy)
    dy.set_defaults(fn=cmd_days)

    mg = sub.add_parser("merge", help="put other database files into master.db (no duplicates), so you keep ONE database")
    common(mg)
    mg.add_argument("sources", nargs="+", help="the .db files to add")
    mg.add_argument("--keep-derived", default="dup", metavar="dup|N|all", help="as in compact")
    mg.set_defaults(fn=cmd_merge)

    q = sub.add_parser("sql", help='run a query, e.g. sql "SELECT * FROM drugs LIMIT 5"')
    common(q)
    q.add_argument("query")
    q.add_argument("--csv", help="write the result to this CSV file")
    q.set_defaults(fn=cmd_sql)

    dg = sub.add_parser("drugs", help="export the drug chart (HTML, CSV, Excel) from the database, no server needed")
    common(dg)
    dg.add_argument("--snapshot", type=int, help="snapshot id (default latest)")
    dg.add_argument("--formats", default="html,csv,xlsx", help="any of html,csv,xlsx,pdf (default html,csv,xlsx - add --pdf for the PDF)")
    pdf_opts(dg)
    dg.add_argument("--on-exists", choices=["folder", "overwrite", "skip", "version"], default="folder")
    dg.set_defaults(fn=cmd_drugs)

    pf = sub.add_parser("pdf", help="PDFs to share with staff: ward round sheet + drug chart (from the database, no server needed)")
    common(pf)
    pf.add_argument("--snapshot", type=int, help="snapshot id (default latest)")
    pf.add_argument("--on-exists", choices=["folder", "overwrite", "skip", "version"], default="folder")
    pdf_opts(pf, flag=False)
    pf.set_defaults(fn=cmd_pdf)

    cs = sub.add_parser("case", help="CASE_<patient>.md + CASES_ALL.md: compact de-identified files in case-presentation order (upload to Claude)")
    common(cs)
    cs.add_argument("--snapshot", type=int, help="snapshot id (default latest)")
    cs.add_argument("--patient", help="only these patient codes, e.g. Pt-004 or Pt-004,Pt-009 (default: everyone)")
    cs.add_argument("--case-labs", type=int, default=0, help="newest results kept per test (default 0 = all)")
    cs.add_argument("--on-exists", choices=["folder", "overwrite", "skip", "version"], default="folder")
    cs.set_defaults(fn=cmd_case)

    ex = sub.add_parser("export", help="CSV files for jamovi / R / SPSS from the database (one row per patient + long tables)")
    common(ex)
    ex.add_argument("--snapshot", type=int, help="snapshot id (default latest)")
    ex.add_argument("--all-snapshots", action="store_true", help="one folder for every snapshot in the database")
    ex.add_argument("--no-text", action="store_true", help="leave out long free-text columns (comments, notes ...)")
    ex.add_argument("--encoding", default="utf-8-sig", help="CSV encoding (default utf-8-sig; use utf-8 if jamovi shows odd first column)")
    ex.add_argument("--on-exists", choices=["folder", "overwrite", "skip", "version"], default="folder")
    ex.set_defaults(fn=cmd_export)

    df = sub.add_parser("drugs-fields", help="show how each field of your medication-administration form is understood (who gave, result ...)")
    common(df)
    df.add_argument("--snapshot", type=int, help="snapshot id (default latest)")
    df.set_defaults(fn=cmd_drugfields)

    cl = sub.add_parser("cal", help="convert a date between Gregorian and Ethiopian, or an Ethiopian month to a SQL range")
    cl.add_argument("date", nargs="?", help="YYYY-MM-DD (default today)")
    cl.add_argument("--et", action="store_true", help="the date you typed is Ethiopian")
    cl.add_argument("--month", help="Ethiopian YYYY-MM: print its Gregorian range and ready-made SQL")
    cl.set_defaults(fn=cmd_cal)

    fl = sub.add_parser("fields", help="show which tab (CC / HPI / History / Exam / Plan / other) each form field goes to")
    common(fl)
    fl.add_argument("--snapshot", type=int, help="snapshot id (default latest)")
    fl.set_defaults(fn=cmd_fields)

    sp = sub.add_parser("space", help="show where the disk space goes; --clean frees the leftovers")
    common(sp)
    sp.add_argument("--clean", action="store_true", help="delete older run folders of the same days and the backup/ folder")
    sp.set_defaults(fn=cmd_space)

    s = sub.add_parser("schema", help="show the database tables")
    common(s)
    s.set_defaults(fn=cmd_schema)

    dm = sub.add_parser("demo", help="one command: fake hospital + fetch + pages + database (invented patients)")
    common(dm)
    dm.add_argument("--port", type=int, default=8765)
    dm.add_argument("--slow", type=float, default=0.0)
    dm.add_argument("--on-exists", choices=["folder", "overwrite", "skip", "version"], default="folder")
    dm.set_defaults(fn=cmd_demo, out="demo_data")

    tn = sub.add_parser("tune", help="test this device and the server and show the settings fetch will use (no download)")
    add_server_args(tn)
    common(tn)
    tn.set_defaults(fn=cmd_tune)

    p = sub.add_parser("probe", help="structure-only report to send for tuning")
    add_server_args(p)
    p.set_defaults(fn=cmd_probe)

    a = ap.parse_args()
    globals()["ON_EXISTS"] = getattr(a, "on_exists", "folder")
    globals()["NO_TEXT"] = bool(getattr(a, "no_text", False))
    globals()["DATA_ENCODING"] = getattr(a, "encoding", "utf-8-sig")
    globals()["PDF_CALENDAR"] = getattr(a, "calendar", "greg")
    globals()["PDF_IDENTITY"] = bool(getattr(a, "pdf_identity", False))
    if getattr(a, "pdf_tabs", None):
        globals()["PDF_TABS"] = None if a.pdf_tabs.strip().lower() == "all" else {t.strip() for t in a.pdf_tabs.split(",") if t.strip()}
    try:
        a.fn(a)
    except KeyboardInterrupt:
        STATUS.stop()
        sys.exit("\nStopped by you (Ctrl+C). Everything already downloaded is saved: run the same command again today to continue.")
    except requests.exceptions.RequestException as e:
        STATUS.stop()
        code = getattr(getattr(e, "response", None), "status_code", None)
        if code and code < 500:
            why = f"the server refused a request (HTTP {code}: this account may not be allowed to read it, or the address is wrong)"
        elif code or "RetryError" in type(e).__name__ or "too many" in str(e).lower():
            why = "the server kept answering with errors (overloaded, restarting or down)"
        else:
            why = "the connection to the server failed or timed out"
        sys.exit(f"\nStopped: {why}.\n  {type(e).__name__}: {str(e)[:220]}\n"
                 "Already downloaded patients are saved. Check the hospital Wi-Fi/VPN and that Bahmni opens in your browser, then run the "
                 "same command again today to continue (add --timeout 300 for a slow server).")


if __name__ == "__main__":
    main()
