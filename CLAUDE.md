# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

**Note on AGENTS.md:** The file `AGENTS.md` in the repo root is a point-in-time English snapshot generated from this CLAUDE.md for AI assistants other than Claude Code (created 2026-07-14). It is not continuously maintained — this CLAUDE.md is the sole authoritative document.

## Documentation Workflow

Doc consistency is maintained via a read-only **audit** → `ERRATA.md` → separate **fix pass** cycle, defined in `DOC_AUDIT.md`. Before fixing any defect referenced by ID (e.g. "SP-011"), read `DOC_AUDIT.md` for the rules and `ERRATA.md` for the defect. Log every fix as one line in `CHANGELOG.md`.

**Note:** `DOC_AUDIT.md`, `ERRATA.md` and the CLAP handoff notes are local-only working documents and are intentionally not tracked in the public repository. Only `CHANGELOG.md` is public.

## Project Overview

Spotilyzer (v2.0) is an ML-based audio analysis tool that classifies tracks as **Hit / Mid / Flop** based on mainstream compatibility. Pipeline: audio file → MERT-v1-330M embeddings (1024-dim) → XGBoost 3-class classifier → GUI or CLI output.

The PySide6 GUI rewrite (from Tkinter) was designed around three pillars:
- **Three view modes**: Simple (drop zone only) / Balanced (default) / Pro (all dock panels)
- **Three UX tiers** (AppMode): same modes, control visibility of fields and features throughout
- **13 analysis fields per track**: rating, confidence, probabilities + 10 technical fields (BPM, LUFS, key, format, sample rate, bitrate, channels, duration, file size, energy)

### Dual-Goal Architecture

**Goal 1 (Priority):** Neutral, information-oriented song analysis. Technical and musical data for reproducing a sound and identifying strengths/weaknesses.

**Goal 2:** Hit-potential assessment as decision support for release prioritization and platform performance estimation (TikTok etc.).

When in doubt: Goal 1 takes priority.

Optional CLAP layer (zero-shot, per-request): genre + mood tags via `laion/clap-htsat-fused` (general-purpose; see Known Issues re: the music-specialized checkpoint).

---

## Repository Information

| | This Project | Training Sub-project |
|---|----------------|---------------------|
| **Purpose** | GUI, CLI, analysis pipeline | Data acquisition, labeling, model training |
| **Local** | this repository | sibling checkout `../SpotilyzerTraining` |
| **GitHub** | `github.com/AndreasV77/Spotilyzer` | `github.com/AndreasV77/SpotilyzerTraining` |

---

## Translation Policy

When translating between any language pair (e.g., DE↔EN, EN↔JP) anywhere in this
repository — documentation (CLAUDE.md, README.md), code comments, docstrings,
runtime strings, or UI locale files (`locale/*`) — technical correctness and
clarity take priority over tonal fidelity.

- Idiomatic, humorous, or culturally specific phrasings should be rendered as
  neutral, precise statements in the target language. No clarification question
  required.
- Exception: passages of clear literary merit may be preserved verbatim. Append
  the original to `poetry_collection.md` in the repo root (creating it if
  needed) with source language and context, then translate neutrally in place.

---

## IMPORTANT: Training Sub-project

**Model training has been moved to a separate repository.**

### What Goes Where?

| Task | Repository |
|---------|------------|
| GUI, CLI, analysis pipeline | **Spotilyzer** (here) |
| Deezer scouting, preview download | **SpotilyzerTraining** |
| Last.fm enrichment | **SpotilyzerTraining** |
| Label calculation, sample weighting | **SpotilyzerTraining** |
| XGBoost training | **SpotilyzerTraining** |
| MERT embedding extraction | **SpotilyzerTraining** |
| Finished model (.joblib) | Copied from Training → Spotilyzer |

### Interface Between Projects

**Input (Training → Spotilyzer):**
- `models/spotilyzer_model_*.joblib` — trained XGBoost model (full-named, e.g. `spotilyzer_model_MERTv1330M_main+spotify_charts+kworb_validated_20260529.joblib`)
- `models/training_report_*.json` — training metadata (full-named, e.g. `training_report_MERTv1330M_main+spotify_charts+kworb_validated_20260529.json`); optional but shown in GUI

**Report resolution:** `pipeline.py` (`_find_report_path()`) locates the report by matching the active model's date tag (last `_`-segment of the model stem, e.g. `20260713`) against `training_report_*{date}.json`, falling back to the newest `training_report_*.json` next to the model, then to the bare legacy name. The date-tag match handles the `_validated` suffix asymmetry between model and report filenames. (Bare-name-only lookup was SP-011, fixed 2026-05-30.)

**The main project has NO dependency on the training repo.** It only consumes the finished model.

### For Training-Related Questions

→ See `CLAUDE.md` in the SpotilyzerTraining checkout

**NOT in this repo:**
- Modify/extend data sources
- Adjust label strategy
- Define new genre clusters
- Change model architecture

---

## Setup

- **Python**: 3.12 (dev env); minimum 3.10 per `pyproject.toml`; venv at `.venv-spotilyzer/` (5.7 GB incl. CUDA libs)
- **Activate**: `.\.venv-spotilyzer\Scripts\Activate.ps1` (PowerShell)
- **Install core**: `pip install -e .`
- **Install with dev deps**: `pip install -e ".[dev]"` (adds pyinstaller, pytest)
- **Model required**: at least one `models/spotilyzer_model_*.joblib` must exist before running. The active model is selected via `models/active_model.txt` (filename pointer) or, if absent, the newest `*.joblib` by mtime. The bare `models/spotilyzer_model.joblib` is the legacy fallback only.
- **MERT-v1-330M model** (~1.3 GB): auto-downloaded by HuggingFace `transformers` on first run to `~/.cache/huggingface/hub/`
- **CLAP model** (~600 MB): auto-downloaded on first `--include-clap` run to `~/.cache/huggingface/hub/`

## Common Commands

```bash
# Run GUI
python main.py
# Or, after pip install:
spotilyzer          # GUI entry point
spotilyzer-gui      # Alias for GUI entry point

# CLI — analyze a single track
python -m spotilyzer.cli.analyze "track.mp3"
python -m spotilyzer.cli.analyze "track.mp3" --style json --device cuda
python -m spotilyzer.cli.analyze "track.mp3" --style minimal --no-audio-info
python -m spotilyzer.cli.analyze "track.mp3" --include-clap --vram-mode sequential
# Or, after pip install (IMPORTANT: run from worktree dir, not main repo root):
spotilyzer-cli "track.mp3" --include-clap --vram-mode sequential

# Build standalone Windows EXE
pyinstaller spotilyzer.spec
# After build, strip unnecessary CUDA libs (~1.5 GB savings):
python strip_cuda.py
```

**⚠ Dev-Worktree caveat**: The editable install's package lookup is shadowed by the main repo's `spotilyzer/` directory if Python is invoked from the main repo root. Always `cd` into the worktree before using `-m spotilyzer.cli.analyze`.

## Package Architecture

```
spotilyzer/              # installable package (pyproject.toml), version 2.0.0
  __init__.py            # SUPPORTED_FORMATS, MERT_MODEL_NAME="m-a-p/MERT-v1-330M",
                         # MERT_EMBEDDING_DIM=1024, CLAP_MODEL_NAME="laion/clap-htsat-fused",
                         # TARGET_SAMPLE_RATE=24000, MAX_AUDIO_LENGTH_SEC=30
  core/
    pipeline.py          # AnalysisPipeline — orchestrates Embedder + Predictor + AudioInfo + CLAP
    embedder.py          # MERTEmbedder (singleton) — loads MERT, extracts 1024-dim embeddings (330M) / 768-dim (95M)
    predictor.py         # SpotilyzerPredictor — wraps XGBoost model (.joblib dict)
    audio_info.py        # extract_audio_info(), extract_waveform_display(); LUFS via pyloudnorm
    clap_analyzer.py     # CLAPAnalyzer (singleton) — zero-shot genre/mood via LAION CLAP
  cli/
    analyze.py           # CLI entry; --style default|minimal|json, --include-clap, --vram-mode
  gui/
    app.py               # SpotilyzerApp (QMainWindow) — central coordinator, all wiring
    central.py           # CentralWidget — DropZone + result list + stats bar
    worker.py            # QThread workers: PipelineInitWorker, AnalysisWorker, WaveformWorker
    theme.py             # ThemeManager — generates QSS for Dark/Light + accent color
    panels/              # QDockWidgets: file_panel, highscore_panel, history_panel,
                         #               tech_panel (waveform + audio preview), settings_panel
    widgets/             # dropzone.py, result_card.py, confidence_bar.py, waveform.py
  data/
    models.py            # AnalysisResult, AudioInfo, ModelInfo, CLAPResult,
                         # Rating/AppMode/SortMode enums
    persistence.py       # save_results(), load_results(), ResultExporter (JSON/CSV/MD/TXT)
  locale/
    __init__.py          # t() translation function, load() locale loader
    EN/
      __init__.py
      strings.py         # All English UI strings
legacy/                  # archived old Spotify-API-based scripts (read-only reference)
resources/               # GUI assets (icons, images)
models/                  # spotilyzer_model_*.joblib + training_report_*.json (full-named),
                         # active_model.txt, model_names.json (bundled in exe)
# Root-level legacy files (NOT part of the package, kept for reference):
analyze_track.py         # legacy standalone CLI (predates spotilyzer.cli package)
spotilyzer_gui.py        # legacy Tkinter GUI (predates PySide6 rewrite)
```

### Legacy `training/` Folder (DEPRECATED)

The `training/` folder in this repository is **outdated**. The active training scripts are in:

```
../SpotilyzerTraining/
```

The old scripts are kept as reference but should no longer be used.

## Key Design Decisions

**MERTEmbedder is a singleton** (`MERTEmbedder.get_instance()`). Loading is slow — it stays in memory for the session. Call `MERTEmbedder.reset_instance()` in tests to reset.

**CLAPAnalyzer is a singleton** (`CLAPAnalyzer.get_instance()`). Same pattern as MERTEmbedder. Only loaded when `include_clap=True` is passed to `AnalysisPipeline.analyze()`. Call `CLAPAnalyzer.reset_instance()` in tests.

**Sequential VRAM mode** (`vram_mode="sequential"`): For 6 GB GPUs — MERT offloads to CPU before CLAP loads to GPU and vice versa. Both models have `offload_to_cpu()` / `restore_to_device()` / `_ensure_on_device()` methods. Default `vram_mode="concurrent"` keeps both on GPU simultaneously.

**CLAP tag sets**: `DEFAULT_TAG_SETS` in `clap_analyzer.py` defines genre and mood tag lists. Custom tag sets can be passed via `clap_tag_sets` parameter. Metal subgenres ("gothic metal", "doom metal", etc.) should be added for better accuracy on heavy music.

**Model file format**: `models/spotilyzer_model_*.joblib` is a `dict` with keys `"model"` (XGBoost) and `"label_encoder"` (sklearn LabelEncoder). The optional `models/training_report_*.json` (same date suffix as the model) provides metadata shown in the GUI. Lookup is date-tag matched with glob fallback — see "Report resolution" under Interface Between Projects above.

**Audio preprocessing**: mono conversion → resample to 24 kHz → split into 30s chunks (overlap-free, last chunk zero-padded, <5s tail discarded) → MERT embedding per chunk → XGBoost per chunk → mean(probabilities) → final rating. Each chunk is scored independently, matching the training format (Deezer 30s-previews = 1 chunk = 1 embedding).

**LUFS measurement**: `_estimate_lufs()` in `audio_info.py` uses `pyloudnorm` for full EBU R128 (K-weighting + 400ms block gating). Falls back to RMS→dBFS approximation if pyloudnorm unavailable.

**GUI threading**: all ML work runs in QThread workers (`worker.py`). Pipeline initializes 100ms after startup via `QTimer.singleShot`. Never call pipeline methods from the main thread.

**Three-tier UX (AppMode)**: all 13 analysis fields are always computed — the tier only controls visibility. `SIMPLE` hides all dock panels; `BALANCED` shows highscore, history, tech panels; `PRO` shows all panels including file browser and settings.

**Result card grid-snap**: Implemented. `ResultCard` uses `CARD_HEIGHTS = {SIMPLE: 68, BALANCED: 88, PRO: 104}` with `setFixedHeight()`. `CentralWidget.resizeEvent` calls `_adjust_results_viewport()` to snap the visible area to a multiple of card height. Scroll step is set to card height. DropZone collapses to 50px (compact mode) when results are present.

**Auto-save**: results persist to `spotilyzer_results.json` in CWD after each batch. Loaded automatically on startup. Format version `"2.0"`.

**Model search order** (GUI): Custom path in QSettings (highest priority) → `models/active_model.txt` (filename pointer) → glob `models/spotilyzer_model_*.joblib` (newest by mtime) → project root → `~/.spotilyzer/models/` → fallback to legacy `spotilyzer_model.joblib` → PyInstaller bundle (`sys._MEIPASS`).

**Audio preview**: `QMediaPlayer` + `QAudioOutput` from `PySide6.QtMultimedia`. Supports MP3, FLAC, WAV, OGG via Windows Media Foundation backend.

**Layout persistence**: dock panel positions saved/restored via `QSettings.saveState()` / `restoreState()`. Organization: `"Spotilyzer"`, App: `"Spotilyzer"`.

**Packaging**: PyInstaller `--onedir` via `spotilyzer.spec`. MERT-v1-330M and CLAP (~1.3 GB / ~600 MB) are NOT bundled — downloaded on first run. After build, `strip_cuda.py` removes unused CUDA DLLs saving ~1.5 GB. Total bundled size ~3 GB.

## Intended Usage Profile

**Batch size**: typically 1–10 tracks per session, rarely more. No streaming/bulk-pipeline requirements.
**Latency tolerance**: a few seconds per track is fine; throughput optimization is low priority.
**Training**: runs overnight unattended — hours-long GPU jobs are acceptable.
**Hardware target**: Windows PC with GTX 1660 Ti (6 GB VRAM), 16–32 GB RAM. CPU-only fallback must work but can be slower.
**Model upgrades** (e.g., MERT-330M): justified by quality gains, not speed — retrain in SpotilyzerTraining, swap `.joblib`.

This profile means: **quality over speed**, **correctness over throughput**, **single-user desktop app**.

## Supported Audio Formats

`.mp3`, `.flac`, `.wav`, `.ogg`, `.m4a`, `.aac`, `.wma`

## torchaudio Backend (⚠ torchaudio ≥ 2.5)

torchaudio ≥ 2.5 defaults to the `torchcodec` backend which requires the separate `torchcodec` package. We do **not** install torchcodec. All `torchaudio.load()` calls use a soundfile-first fallback pattern:

```python
try:
    waveform, sr = torchaudio.load(str(path), backend="soundfile")
except Exception:
    waveform, sr = torchaudio.load(path)  # last resort
```

This pattern is applied in `embedder.py`, `audio_info.py`, and `clap_analyzer.py`. `soundfile` is listed as a core dependency in `pyproject.toml`.

## Model Performance (current)

All metrics on real holdout set (20%). Source: SpotilyzerTraining `evaluation_report_*.json`. **Note:** holdout samples are 30s clips (one clip = one Deezer preview). Production inference averages chunk probabilities across the full track; song-level evaluation is still pending.

### Active Model: MERTv1330M_depth4refresh_main+spotify_charts+kworb_validated_20260713 (SLYZR 1.3, 1024-dim)

Trained on **24,170 validated samples** (Deezer scouting + Spotify Top 200 Charts + Kworb historical charts, 12 markets; refreshed 2026-07-13). XGBoost: max_depth=4, colsample=0.6, n_estimators=500 — the BA-optimal config from Session 8, now the standing default. Holdout: 4,834 samples.

| Metric | Value | Target |
|--------|-------|--------|
| Balanced Accuracy | **64.3%** | ≥ 65% |
| Hit Recall | **82.4%** ✓ | ≥ 80% |
| Flop Recall | **74.5%** ✓ | ≥ 50% |
| Mid Recall | 36.0% | — |

**Training ceiling reached (Session 8, 2026-03-31):** Hyperparameter sweeps (max_depth 4→6, colsample 0.6→0.8) show monotonic trade-off: more depth → Hit Recall ↑, BA/Flop ↓. Audio-only ceiling at ~64–65% BA. Next BA improvement requires additional features (librosa, metadata) or artist dedup in training.

**2026-07-13 decision:** depth=5/col=0.8 (previously deployed as `_20260529`, SLYZR 1.2: BA 63.0%/Hit 86.9%/Flop 67.5%) judged a taste-call trade — a few points of Hit Recall for lower BA/Flop Recall/confidence — not a technical win. **depth=4/col=0.6 is the standing hyperparameter default** (set in `SpotilyzerTraining/configs/training.yaml`), and this model is deployed as its 2026-07-13 refresh. `_20260529` retired to `<local-backup-archive>/Spotilyzer_model_20260529_retired_2026-07-13.zip`. Full sweep on fresh data (24,170 validated samples) before deciding:

| Config | BA | Hit R. | Flop R. |
|--------|-----|--------|---------|
| **depth=4/col=0.6 (deployed)** | **64.3%** | 82.4% | 74.5% |
| depth=4/col=0.7 | 64.5% | 82.8% | 74.7% |
| depth=4/col=0.8 | 64.7% | 82.8% | 75.2% |
| depth=3/col=0.8 (kept for manual spot-testing) | **65.3%** (first ≥65% BA) | 79.4% | 81.0% |
| depth=5/col=0.7 | 63.1% | 86.3% | 69.6% |
| depth=5/col=0.8 (= retired `_20260529` config, refreshed) | 62.2% | 86.5% | 67.7% |

`d3c08` (depth=3/col=0.8) is kept in `SpotilyzerTraining/outputs/models/` for manual testing on varied tracks — the only config crossing BA≥65%, at the cost of Hit Recall dropping below 80%. Not a deploy candidate yet. Post-hoc logit adjustment (τ=0.25) on the old depth=4/col=0.6 baseline achieved BA=65.3% but Hit Recall dropped to 73.2% — both targets simultaneously not achievable technically via that route either. Full detail: `SpotilyzerTraining/CLAUDE.md` Session 11, `models/MODEL_COMPARISON.md`.

**Practical use:** Hit Recall target ≥80% reached. Flop filter works well. Mid class remains difficult (36.0% Recall) — frequently confused with Hit.

**Model bias:** 85%+ confidence = genuine potential. < 60% = uncertain, treat as Mid. Deezer rank thresholds: Flop < 300k, Mid 300k–700k, Hit > 700k.

**Inference speed:** ~0.53s/track (95M) / ~0.8s/track (330M) on GTX 1660 Ti.

**Model comparison:** See `models/MODEL_COMPARISON.md`.

**For improvement:** Training hyperparameter space exhausted. BA improvement beyond 65% requires artist-level dedup in training (GroupKFold), librosa features, or LightGBM comparison. → SpotilyzerTraining.

## Known Issues & Gotchas

**Drag & Drop + admin shell (Windows UIPI):** D&D from Explorer does not work when the app runs in an elevated terminal. Run `python main.py` from a non-admin shell, or use the file-open dialog instead.

**PySide6 enum/string coercion:** `QComboBox.currentData()` and `QSettings.value()` return plain strings, not Python enum instances. The codebase guards against this (e.g., `AppMode(str(mode))` in `app.py`, `settings_panel.py`). Don't assume signal payloads are always enum instances when adding new signal connections.

**MERT first-run download:** ~1.3 GB, requires internet, cached at `~/.cache/huggingface/hub/models--m-a-p--MERT-v1-330M/`.

**CLAP first-run download:** ~600 MB, cached at `~/.cache/huggingface/hub/models--laion--clap-htsat-fused/`.

**MERT loads on CPU despite CUDA being available:** Likely a `torch` CPU-only wheel in the venv. Verify with `python -c "import torch; print(torch.cuda.is_available())"`. Reinstall with CUDA-enabled torch if needed.

**CLAP checkpoint `laion/larger_clap_music` is broken on the HF Hub — do not use (Session 2026-07-13):** its HF-converted text encoder collapses — `logit_scale_a.exp()` ≈ 1.0 (healthy: ~20–100), and text embeddings for arbitrary/unrelated inputs are 0.998–0.999 cosine-similar, so tag scores are noise decoupled from audio content. Confirmed via [LAION-AI/CLAP#126](https://github.com/LAION-AI/CLAP/issues/126) (R@1 0.9175→0.4700 after HF conversion of this exact checkpoint family) and [HF discussion](https://huggingface.co/laion/larger_clap_music/discussions/2) (reported Dec 2023, unfixed, 4 confirmations). The underlying original checkpoint (`music_audioset_epoch_15_esc_90.14.pt`, 90.14% zero-shot ESC50 / 71% GTZAN via the `laion_clap` pip package) is fine — only the HF conversion is defective. Switched to `laion/clap-htsat-fused` (verified healthy: `logit_scale_a.exp()` ≈ 27.8) as an immediate unblock. Full investigation: `CLAP_Handoff_2026-07-13_v2.md` (repo root).

**CLAP genre accuracy on niche genres:** `laion/clap-htsat-fused` is general-purpose, not music-specialized — it does not reliably distinguish metal subgenres (gothic, doom, black, death), and shows an unexplained bias toward "hip-hop" scoring high regardless of genre. Adding specific subgenre tags to `DEFAULT_TAG_SETS` helps marginally. Recovering the music-specialized model via the original `.pt` checkpoint + `laion_clap` package is planned (see handoff doc, Stage 2) but not yet implemented.

**BPM metric-level ambiguity (largely fixed 2026-12-04):** the old librosa path (DP beat tracker + periodogram, octave fold 70–180) returned exactly 2x on dense hi-hat material (Southern Rap: ~160 instead of ~80 BPM); the fold cannot catch this because 140–162 lies inside 70–180. BPM now comes from `spotilyzer/core/tempo.py` (single place for BPM, used by `AudioInfo.bpm` and `temporal["bpm"]`): Beat This! (CPJKU, ISMIR 2024, MIT; checkpoint `final0`, `dbn=False`, optional extra `tempo`) is primary, the unchanged librosa logic is always computed as second opinion and is the fallback when `beat-this` is missing. `AudioInfo` carries `bpm_source`, `bpm_alt` (librosa value when the two disagree), `tempo_agreement` (`agree`/`octave`/`disagree`/`single`, ±4 %) and `beats_per_bar`; the CLI shows `(alt X, octave)`. Against REAPER-tapped references: Beat This! 8/9, librosa 4/9, no regression on the 4 correct tracks. Remaining miss: OX1 (142.9 vs tapped 70; also hard for humans). Do not re-propose envelope variants, harmonic sum, or bass/backbeat autocorrelation as octave decider — tested and rejected. Cost (RTX 2080 Super loaner): ~0.4–0.9 s Beat This! inference per track, peak VRAM ~210–430 MB (scales with track length), tracker reload ~0.6 s per track in `vram_mode="sequential"` (released after the tempo step).

## Export Formats

| Format | Purpose |
|--------|----------|
| JSON | Default, re-importable, same schema as auto-save |
| CSV | Tabular, Excel-compatible |
| MD | Formatted report with table + medals |
| TXT | Plain-text terminal-style output |

---

## NEXT TASK: LAION CLAP Integration

### Goal

Zero-shot genre/mood classification as a new analysis feature. CLAP (Contrastive Language-Audio Pretraining) enables text-audio alignment: check arbitrary tags against audio without training.

### Model

`laion/clap-htsat-fused` on HuggingFace (switched from `laion/larger_clap_music` 2026-07-13 — that checkpoint's HF conversion is defective, see Known Issues & Gotchas)
- General-purpose (not music-specialized — accepted trade-off for now)
- Native `transformers` integration
- ~600 MB VRAM
- Apache 2.0 license

### Implementation

**New module:** `spotilyzer/core/clap_analyzer.py`

```python
# Singleton pattern like MERTEmbedder
class CLAPAnalyzer:
    _instance = None
    
    @classmethod
    def get_instance(cls, device: str = "cuda") -> "CLAPAnalyzer":
        ...
    
    def analyze(self, audio_path: Path, tag_sets: dict[str, list[str]]) -> CLAPResult:
        """
        Args:
            audio_path: Path to the audio file
            tag_sets: {"genre": ["metal", "pop", ...], "mood": ["aggressive", "melancholic", ...]}
        
        Returns:
            CLAPResult with similarity scores per tag set
        """
        ...
```

**New data model:** `spotilyzer/data/models.py`

```python
@dataclass
class CLAPResult:
    genre_scores: dict[str, float]    # {"metal": 0.72, "pop": 0.18, ...}
    mood_scores: dict[str, float]     # {"aggressive": 0.65, "melancholic": 0.12, ...}
    top_tags: list[str]               # Top-5 across all sets
    
    def to_dict(self) -> dict: ...
    
    @classmethod
    def from_dict(cls, data: dict) -> "CLAPResult": ...
```

### Hardware Policy (IMPORTANT)

Current hardware: GTX 1660 Ti (6 GB VRAM)
Planned: Upgrade to 16+ GB

**Architecture rules:**
1. Lazy-loading for CLAP model (do not load at startup)
2. Sequential loading possible: offload MERT → load CLAP → analyze → offload CLAP → load MERT
3. Config parameter: `vram_mode: "parallel" | "sequential"`
4. With 16 GB later: both models in VRAM simultaneously

**DO NOT make architecture decisions based on the 6 GB limitation.**

### Acceptance Criteria

- [x] `CLAPAnalyzer` singleton with lazy-loading
- [x] `CLAPResult` dataclass with serialization
- [x] Configurable tag sets (not hardcoded)
- [x] CLI integration: `--include-clap` flag
- [x] GUI integration: settings checkbox + display in Result-Card (PRO mode)
- [x] Sequential VRAM mode works on 6 GB
- [x] Tests for similarity calculation (`tests/test_clap.py`, 22 tests: serialization, resampling, chunking, score aggregation, top-tag ranking)

### Reference Documents

- `!BU/Spotilyzer_Feature_Matrix.md` — overview of all planned features
- `!BU/Spotilyzer_GenAI_Encoder_Analysis.md` — detailed analysis CLAP vs. HeartCLAP vs. ACE-Step

---

## Roadmap

**Outstanding (near-term):**
- ~~**CLAP GUI integration**~~ ✅ — Settings checkbox (PRO mode) + CLAPResult in ResultCard implemented
- ~~**librosa BPM fix**~~ ✅ — librosa Dynamic-Programming Beat Tracker + octave correction (Session 9, 2026-04-01)
- ~~**librosa Energy replacement**~~ ✅ — Spectral Centroid (Hz), Flatness (0-1), Onset Rate (/s) in AudioInfo (Session 9)
- ~~**`spotilyzer/analysis/` Phase-1 module**~~ ✅ — spectral, temporal, production features + FeatureExtractor + to_ki_context() (Session 9)
- ~~**Key detection**~~ ✅ — chroma_cqt + chroma_cens (librosa) instead of manual STFT loop (Session 9)
- ~~**`spotilyzer/analysis/` Phase-2 module**~~ ✅ — DiagnosticResult (7-band mix analysis) + RoleResult (HPSS instrument roles) (Session 10, 2026-04-02)
- ~~**CLI `--full-analysis` / `--no-rating`**~~ ✅ — spectral analysis integrated into CLI (Session 10)
- ~~**CLI `--threesome` batch mode**~~ ✅ — BPM/LUFS/TruePeak/PLR/Key as table, folder+glob support (Session 10)
- ~~**True Peak EBU R128**~~ ✅ — 4× oversampling via scipy.signal.resample_poly, detects inter-sample clipping (Session 10)
- ~~95M retraining~~ ✅ — MERTv195M_20260317 trained (BA=47.8%, Hit=5.6% — worse than 330M, not yet deployed)

**Medium-term:**
- **Essentia integration** — Stub `analysis/essentia_features.py` present (key+danceability+rhythm). No PyPI wheel for Windows; requires MSVC + CMake + Eigen3 + libav via vcpkg to compile. WSL/Conda excluded. Revisit when native Windows build is stable. **Do not bundle in portable EXE** (native C++ deps, PyInstaller-incompatible).
- ~~MERT-v1-330M upgrade~~ ✅ — done: embedder switched to `m-a-p/MERT-v1-330M` (1024-dim), XGBoost retrained; Hit Recall ≥80% reached (86.9%, Session 6)
- ~~More hit samples via Kworb scraper + Spotify Charts~~ ✅ — 22,722 samples, Hit Recall 86.9% (SpotilyzerTraining Sessions 5–6)
- "Sounds like ..." — similarity search in embedding space
- Genre classification — second model for cluster assignment
- In-app genre cluster editor + scouting trigger (PRO mode)
- Model comparison panel (PRO mode)
- ~~HF token support (`HF_TOKEN` env var)~~ ✅ — set as Windows user env var
- ACE-Step auto-labeling (BPM/Key/TimeSignature validation)
- HeartCLAP evaluation (if LAION CLAP insufficient for music)

**Long-term:**
- Genre-specific models (one per cluster)
- Portable Windows EXE (PyInstaller + CUDA strip, targeting ~3 GB)
- Stem-based analysis (Demucs/MDX-Net integration)
- BA ≥65% via GroupKFold training (artist dedup) or additional features (SpotilyzerTraining)

---

## Known Audio Metrics Issues (v2.0)

| Metric | Issue | Fix |
|--------|-------|-----|
| ~~**LUFS**~~ | ~~RMS approximation, not EBU R128~~ | ✅ `pyloudnorm` integrated (EBU R128 K-weighting) |
| ~~**BPM**~~ | ~~Tempo doubling/halving~~ | ✅ librosa DP beat tracker + octave correction (Session 9); Beat This! primary since 2026-12-04 |
| ~~**Energy**~~ | ~~Arbitrary scaling, unclear definition~~ | ✅ Spectral Centroid, Flatness, Onset Rate (Session 9) |
| ~~**True Peak**~~ | ~~Sample maximum does not detect inter-sample clipping~~ | ✅ 4× oversampling EBU R128 via scipy (Session 10) |
| ~~**BPM metric level**~~ | ~~Beat tracker hits quarter-note pulse, not always the perceived level (half-time/double-time feel)~~ | ✅ Beat This! primary, librosa as `bpm_alt` (2026-12-04); 8/9 tapped references, OX1 still off |
