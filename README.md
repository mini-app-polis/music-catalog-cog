# music-catalog-cog

The owner's music library, kept in step with the catalog in
**api-kaianolevine-com**: new-music intake, retagging from the catalog, the
library jobs (scan, trash, identify, backfill, sync, duplicates, reconcile),
fingerprinting, the music safety checks and rollback, FX Music, owner edits,
and the library's operator commands. It is deejay-cog's library side, moved
here whole (ecosystem-standards ADR-0020): same modes, same functions and
queues, same settings and feature flags. Set history (process-new-files,
ingest-live-history) runs on music-history-cog.

---

## What this cog does

It reads audio files in Google Drive (the music upload folder, the
new-music input folder, the library roots and FX Music), looks them up in
the catalog through api-kaianolevine-com, and writes the catalog's tags to
the files in place, never changing a file's audio. What it changed is kept
as run records in `MUSIC_TAGGING_STATE_FOLDER_ID`, and every run reports to
`POST /v1/notify`.

**Production** runs on AWS Lambda: three functions, each behind its own FIFO
SQS queue, declared in [`mini-app-polis/infra`](https://github.com/mini-app-polis/infra)
([ADR-0006](docs/decisions/ADR-0006-lambda-behind-sqs.md)). **watcher-cog**
detects Drive changes and POSTs `/v1/deejay/runs` with a `mode`;
api-kaianolevine-com enqueues one message on the mode's queue. The library
jobs `library-backfill` and `library-reconcile` are also sent on schedules
declared in infra; either can be run on demand (see
[PIPELINE.md](docs/PIPELINE.md#running-a-library-job-on-demand)).

| Function | Handler (as infra names it) | Runs |
|----------|-----------------------------|------|
| `deejay-library` | `deejay_cog.library_worker.lambda_handler` | `library-*` modes and `retag-music`; any other mode fails and dead-letters |
| `deejay-intake` | `deejay_cog.intake_worker.lambda_handler` | `new-music`, one run at a time; any other mode fails and dead-letters |
| `deejay-fingerprint` | `deejay_cog.fingerprint.lambda_handler` | one file per message: identifies it by its sound (AcoustID, MusicBrainz) and tags it, or takes a new-music file in |

The queue message is unchanged:
`{"type": "deejay.run", "version": 1, "payload": {"mode": "<mode>"}}`, with an
optional `request`. There is no shared `deejay` function here; that one
belongs to music-history-cog.

**Adding and removing songs:** every case, with what to do and what happens, is in [ADDING-AND-REMOVING-SONGS.md](docs/ADDING-AND-REMOVING-SONGS.md).

**Marking an owner edit:** a file you changed by hand (an intro cut, words censored) is an owner edit, a version with its own catalog entry and plays, never the published song's ([ADR-0008, 2026-11-11](docs/decisions/ADR-0008-catalog-source-of-truth.md#decided-with-the-owner-2026-11-11-owner-edits)). Mark it in the file's tags only, by writing its version in `< >` in the title: `Baby What You Want Me To Do <Intro Cut>`. Identify (for a new file) or the next reconcile (for one already linked) links it to an owner-edit entry; there is no setting on the WCS site. It is not a release label: Clean, Explicit, Radio Edit and an official No Intro Edit stay in `( )` and share the song's entry. Its fingerprint is only a hint at the recording it was cut from, never a reason to hold or relink it, and it is never sent to AcoustID as the official recording; the duplicates step never groups it with the published song's files. See [PIPELINE.md](docs/PIPELINE.md#the-library-jobs).

---

## The handler shim

Infra owns the three functions and their handlers, which still name
`deejay_cog`. So this build also ships a tiny top-level package,
`src/deejay_cog/`, whose `library_worker`, `intake_worker` and `fingerprint`
modules only re-export `lambda_handler` from the module of the same name in
`music_catalog_cog`. It keeps infra's handler names working until infra
points the functions at `music_catalog_cog`; then the package must be
deleted (and `src/deejay_cog` removed from `[tool.hatch.build.targets.wheel]`
in `pyproject.toml`). `tests/unit/test_handler_shims.py` checks that each
shim handler is the `music_catalog_cog` one.

---

## Modes

| Mode | Underlying flow | Script | Notes |
|------|-----------------|--------|--------|
| `retag-music` | **retag-music** | `retag_music_from_catalog.py` | Tags the music upload folder's files from the catalog; a file with no usable title or artist goes to the fingerprint function. |
| `new-music` | **new-music** | `new_music.py` | New music intake: copies each MP3 in the new-music input folder, tags and audio unchanged, into New Music under a name built from its own tags (`{title}_{artist}`) and keeps the original in processed-originals; anything else goes to needs-review. The library steps identify, group, reconcile and sync it from there. Off unless the `flags.deejay_cog.new_music` flag is `dry-run` or `write`. |
| `library-backfill` | **the library job** | `library_nightly.py` | The library job: six steps over the music library (`LIBRARY_ROOT_FOLDER_ID`), in this order, each off unless its `flags.deejay_cog.<step>` flag is `dry-run` or `write`. **Scan** (`library_scan.py`): files added to or removed from the library reach the library registry, metadata only. **Trash** (`library_trash.py`): the copies the owner sent to the trash on the WCS duplicates page go to Drive's trash, never deleted. **Identify** (`library_identify.py`): unidentified files are identified by their tags checked against the fingerprint function, or by the fingerprint alone, and linked to the catalog; only the link is written. FX Music's files link only to fx entries, made from their own tags, and main-library files never do. **Backfill** (`library_backfill.py`): the first linking pass over the library, from a manifest and cursor in `MUSIC_TAGGING_STATE_FOLDER_ID`; it reports `library_done` once every file is linked. **Sync** (`library_sync.py`): edits made in VirtualDJ go up to the catalog, then catalog edits and display-rule changes are written to the files they affect. **Duplicates** (`library_duplicates.py`): files that look like copies of one song are grouped for the duplicates page, different edits and release labels kept on purpose, each library root on its own (FX Music only within a folder; its copies across folders are listed in the run report); never writes music. Every step runs once per library root (the main library, then FX Music when `FX_LIBRARY_ROOT_FOLDER_ID` is set), with its state kept per root; FX Music's files win over the catalog, so no catalog value is written over one. No step renames, moves or deletes a library file except the trash step's move to Drive's trash. |
| `library-reconcile` | **library-reconcile** | `library_reconcile.py` | Library reconcile, its own scheduled mode: linked files compared with the catalog, every difference grouped by kind and sent to the owner's review page on the WCS site. Only files that changed since it last compared them (in Drive, or in their entry's display) are read, up to `LIBRARY_RECONCILE_CHUNK_SIZE` a run. In `write`, a run first settles the files with a difference the owner approved there (catalog wins: written over the file; file wins: sent up to the entry). A file the owner retitled as an owner edit (a version in `< >`) is linked to its owner-edit entry, with no approval needed. FX Music's files, reconciled after the main library's, win: every difference goes up to the file's fx entry with no approval and never to the review page. Off unless the `flags.deejay_cog.library_reconcile` flag is `dry-run` or `write`. |

Every flow that writes music goes through `music_safety.py` (modes, the
audio check, run records), and `music_rollback.py` undoes a run from its
record. Each step's mode (`off`, `dry-run`, `write`) is the API's feature
flag `flags.deejay_cog.<step>`, read at the start of each run; the flags
keep their names.

---

## Inputs

- **Drive folders**: the music upload folder (`MUSIC_UPLOAD_SOURCE_FOLDER_ID`),
  the new-music input folder (`NEW_MUSIC_INPUT_FOLDER_ID`), the library root
  (`LIBRARY_ROOT_FOLDER_ID`) and FX Music (`FX_LIBRARY_ROOT_FOLDER_ID`).
- **The catalog, feature flags and owner approvals** from
  api-kaianolevine-com.
- **AcoustID and MusicBrainz** for the fingerprint function, and Spotify's
  search for its second opinion.

---

## Outputs

- **Tags written in place** on the library's files, from the catalog; new
  music copied into New Music under a name from its own tags.
- **The library registry, catalog links and review items** in
  api-kaianolevine-com.
- **Run records** in `MUSIC_TAGGING_STATE_FOLDER_ID`, which
  `music_rollback` reads.
- **One run report per production run** to `POST /v1/notify`, under
  `repo="music-catalog-cog"`.

---

## Scripts

| Script | Purpose |
|--------|--------|
| **worker.py** | The shared handler both workers call, with the library's modes. |
| **library_worker.py** | The library worker: the shared handler, for `library-*` modes and `retag-music` only. |
| **intake_worker.py** | The intake worker: the shared handler, for `new-music` only. |
| **spotify_client.py** | The Spotify client the second opinion searches with. |
| **retag_music_from_catalog.py** | Production music tagging from the catalog (the `retag-music` mode). |
| **fingerprint.py** | The fingerprint function: identifies untagged music files by their sound. |
| **new_music.py** | Production new-music intake (the `new-music` mode). |
| **library_nightly.py** | The library job (the `library-backfill` mode): runs the six steps below in order. |
| **library_scan.py**, **library_trash.py**, **library_identify.py**, **library_backfill.py**, **library_sync.py**, **library_duplicates.py** | The library job's steps. |
| **library_reconcile.py** | Production library reconcile (the `library-reconcile` mode). |
| **second_opinion.py** | Breaks a tie when a file's fingerprint and its own tags disagree (AcoustID's other recordings, Spotify's track length). |
| **music_safety.py** | The safety layer every music-writing flow uses: modes, the audio check, run records. |
| **music_rollback.py** | Local CLI: undo a music-tagging run from its run record (dry run unless `--apply`). |
| **library_restore.py**, **restore_bpm.py**, **restore_styling.py**, **fingerprint_check.py**, **link_by_tags.py**, **relink.py** | Local repair CLIs for the library, each a dry run unless `--apply`; see [PIPELINE.md](docs/PIPELINE.md#run-records). |
| **fx_roles.py** | Local CLI: write each FX Music file's role, from its folder, at the start of its comment (a dry run unless `--write`); see [PIPELINE.md](docs/PIPELINE.md#tagging-fx-music-files-with-their-role). |
| **reconcile_admin.py** | Local CLI: review the library reconcile's differences by kind, print the approvals (set on the WCS review page), start a full pass and run it by hand. |
| **fx_untagged.py**, **fx_playlists.py**, **owner_edits.py**, **new_music_redo.py**, **unlink.py**, **link_audit.py** | Local operator CLIs for FX Music, owner edits, new-music redos and catalog links; see [PIPELINE.md](docs/PIPELINE.md#run-records). |

---

## Environment variables

Every variable this cog reads is listed, with its default and whether it is
required, in [`.env.example`](.env.example).
[docs/CONFIGURATION.md](docs/CONFIGURATION.md) covers how the deployed
functions load them and what each part does when one is missing. The API
key is this cog's own, `MUSIC_CATALOG_COG_API_KEY` (machine name
`music-catalog-cog`).

---

## Running locally with uv (DOC-013)

**Prerequisites:** Python ≥ 3.14, [uv](https://docs.astral.sh/uv/), and the
[Doppler CLI](https://docs.doppler.com/docs/install-cli). Secrets come from
this repo's own Doppler `dev` config — nothing reads a `.env` file, and local
commands use `dev`. A command that must act on production says
`--config prd` explicitly (ecosystem-standards CFG-003).

```bash
brew install gnupg dopplerhq/cli/doppler   # once per machine
doppler login                              # once per machine

git clone git@github.com:mini-app-polis/music-catalog-cog.git
cd music-catalog-cog
doppler setup                              # reads doppler.yaml: music-catalog-cog / dev
uv sync --all-extras
uv run pre-commit install
uv run pre-commit run --all-files
uv run check-doppler-keys                  # every required .env.example name is in dev
```

Anything that needs secrets runs under `doppler run -- …`; the tests do not.

**music_rollback** (a run id as argument; prints what it would undo, and
does it only with `--apply` — see [PIPELINE.md](docs/PIPELINE.md#rolling-a-music-run-back)):

```bash
doppler run -- uv run python -m music_catalog_cog.music_rollback <run_id>
doppler run -- uv run python -m music_catalog_cog.music_rollback <run_id> --apply
```

**reconcile_admin** (working sessions over the library reconcile — see
[PIPELINE.md](docs/PIPELINE.md#working-the-reconcile-from-a-session)):

```bash
doppler run --config prd -- uv run python -m music_catalog_cog.reconcile_admin review
doppler run --config prd -- uv run python -m music_catalog_cog.reconcile_admin approvals
doppler run --config prd -- uv run python -m music_catalog_cog.reconcile_admin full --apply
doppler run --config prd -- uv run python -m music_catalog_cog.reconcile_admin baseline --apply
doppler run --config prd -- uv run python -m music_catalog_cog.reconcile_admin run --mode dry-run --chunk 260
```

---

## Running tests

`tests/unit/` holds the unit tests and `tests/integration/` the tests that
run the Lambda handlers on SQS events; `uv run pytest` runs both.

```bash
uv sync --all-extras
uv run pytest
```

With coverage:

```bash
uv run pytest --cov=src --cov-report=term-missing
```

---

## Running pre-commit

```bash
uv run pre-commit install
```

```bash
uv run pre-commit run --all-files
```

Hooks match CI (ruff and related checks).

---

## Versioning

**semantic-release** on merge to `main`: conventional commits drive version bumps; do not hand-edit `pyproject.toml` or `CHANGELOG.md`.

---

## Dependencies

- **common-python-utils** — shared Google, MP3, Spotify and pipeline helpers ([GitHub](https://github.com/mini-app-polis/common-python-utils)).

---

## License

MIT © Kaiano Levine
