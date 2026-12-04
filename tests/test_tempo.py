"""Tests für spotilyzer.core.tempo (reine Logik, ohne Modell-Download)."""

import numpy as np
import pytest

from spotilyzer.core import tempo
from spotilyzer.core.tempo import beat_stats, classify_agreement, combine


# ── classify_agreement ───────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "bt, lib, expected",
    [
        (81.1, 81.1, "agree"),
        (100.0, 104.0, "agree"),        # Verhältnis 0.9615 → innerhalb 4 %
        (100.0, 95.0, "disagree"),      # Verhältnis 1.0526 → außerhalb
        (81.1, 161.5, "octave"),        # Barbie-Fall: librosa 2x
        (160.0, 80.0, "octave"),
        (81.1, 170.0, "disagree"),      # 0.477 → außerhalb ±4 % um 0.5
        (125.0, 160.0, "disagree"),
        (90.0, None, "single"),
        (None, 90.0, "single"),
        (None, None, None),
    ],
)
def test_classify_agreement(bt, lib, expected):
    assert classify_agreement(bt, lib) == expected


# ── combine ─────────────────────────────────────────────────────────────────

def test_combine_beat_this_primary_agree_has_no_alt():
    r = combine(136.4, 136.0, 4.0)
    assert (r.bpm, r.bpm_source, r.agreement) == (136.4, "beat_this", "agree")
    assert r.librosa_bpm == 136.0
    assert r.bpm_alt is None
    assert r.beats_per_bar == 4.0


def test_combine_octave_exposes_librosa_as_alt():
    r = combine(81.1, 161.5, 4.0)
    assert r.bpm == 81.1
    assert r.agreement == "octave"
    assert r.bpm_alt == 161.5


def test_combine_fallback_to_librosa():
    r = combine(None, 123.0, None)
    assert (r.bpm, r.bpm_source, r.agreement) == (123.0, "librosa", "single")
    assert r.bpm_alt is None          # kein Duplikat von bpm
    assert r.beats_per_bar is None


def test_combine_nothing():
    r = combine(None, None)
    assert r.bpm is None and r.bpm_source is None and r.agreement is None


# ── beat_stats ──────────────────────────────────────────────────────────────

def test_beat_stats_regular_4_4():
    beats = np.arange(0, 32) * 0.5          # 120 BPM
    downbeats = beats[::4]
    bpm, bpb = beat_stats(beats, downbeats)
    assert bpm == 120.0
    assert bpb == 4.0


def test_beat_stats_3_4():
    beats = np.arange(0, 30) * 0.6          # 100 BPM
    downbeats = beats[::3]
    assert beat_stats(beats, downbeats) == (100.0, 3.0)


def test_beat_stats_too_few_events():
    assert beat_stats(np.array([0.0, 0.5, 1.0]), np.array([0.0])) == (None, None)


def test_beat_stats_implausible_tempo_rejected():
    beats = np.arange(0, 20) * 0.1          # 600 BPM
    bpm, _ = beat_stats(beats, np.array([]))
    assert bpm is None


# ── estimate_tempo: Fallback ohne Beat This! ────────────────────────────────

def _click_track(bpm: float, seconds: float = 20.0, sr: int = tempo.TEMPO_SR):
    y = np.zeros(int(seconds * sr), dtype=np.float32)
    click = np.hanning(256).astype(np.float32)
    for t in np.arange(0, seconds, 60.0 / bpm):
        i = int(t * sr)
        y[i:i + 256] += click[: len(y) - i]
    return y


def test_estimate_tempo_librosa_only():
    r = tempo.estimate_tempo(_click_track(120.0), use_beat_this=False)
    assert r.bpm_source == "librosa"
    assert r.bpm == pytest.approx(120.0, abs=3.0)
    assert r.agreement == "single"


def test_estimate_tempo_falls_back_when_tracker_unavailable(monkeypatch):
    monkeypatch.setattr(tempo, "_get_tracker", lambda: None)
    r = tempo.estimate_tempo(_click_track(100.0))
    assert r.bpm_source == "librosa"
    assert r.bpm == pytest.approx(100.0, abs=3.0)


def test_estimate_tempo_uses_tracker(monkeypatch):
    beats = np.arange(0, 40) * (60.0 / 82.0)
    monkeypatch.setattr(tempo, "_get_tracker", lambda: (lambda y, sr: (beats, beats[::4])))
    r = tempo.estimate_tempo(_click_track(164.0))
    assert r.bpm_source == "beat_this"
    assert r.bpm == 82.0
    assert r.beats_per_bar == 4.0
    assert r.agreement == "octave"
    assert r.bpm_alt == r.librosa_bpm


# ── known_bpm: keine zweite Tempo-Schätzung in der Feature-Extraktion ───────

def test_temporal_features_reuse_known_bpm(monkeypatch):
    from spotilyzer.analysis import temporal_features

    def _fail(*a, **k):
        raise AssertionError("estimate_tempo darf mit known_bpm nicht laufen")

    monkeypatch.setattr(temporal_features, "estimate_tempo", _fail)
    feats = temporal_features.extract_temporal_features(
        _click_track(120.0, seconds=12.0), tempo.TEMPO_SR, known_bpm=81.1
    )
    assert feats["bpm"].raw_value == 81.1
    assert "tempo_stability" in feats


# ── VRAM-Modus: Tracker freigeben ───────────────────────────────────────────

def test_reset_releases_tracker_but_keeps_unavailable(monkeypatch):
    monkeypatch.setattr(tempo, "_tracker", object())
    monkeypatch.setattr(tempo, "_tracker_unavailable", True)
    tempo.reset_beat_tracker()
    assert tempo._tracker is None
    assert tempo._tracker_unavailable is True


def _pipeline_stub(vram_mode):
    from spotilyzer.core.pipeline import AnalysisPipeline

    p = AnalysisPipeline.__new__(AnalysisPipeline)
    p.vram_mode = vram_mode
    p._notify = lambda msg: None
    p._model_info = None
    p._model_id = None
    p.embedder = type("E", (), {"process_file_chunks": lambda self, f: np.zeros((1, 4))})()
    p.predictor = type("P", (), {"predict_chunks": lambda self, e: ({"hit": 1.0}, "hit", 1.0)})()
    return p


@pytest.mark.parametrize("mode, expected", [("sequential", 1), ("parallel", 0)])
def test_pipeline_releases_tracker_only_in_sequential(monkeypatch, tmp_path, mode, expected):
    from spotilyzer.core import pipeline as pl

    calls = []
    monkeypatch.setattr(pl, "extract_audio_info", lambda f: None)
    monkeypatch.setattr(pl, "reset_beat_tracker", lambda: calls.append(1))
    result = _pipeline_stub(mode).analyze(tmp_path / "x.mp3")
    assert result.error is None
    assert len(calls) == expected


# ── CLI-Anzeige ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "kwargs, expected",
    [
        (dict(bpm=81.1, bpm_alt=161.5, tempo_agreement="octave"), "(alt 161.5, octave)"),
        (dict(bpm=125.0, bpm_alt=98.0, tempo_agreement="disagree"), "(alt 98.0, disagree)"),
        (dict(bpm=136.4, tempo_agreement="agree"), ""),
        (dict(bpm=123.0, bpm_source="librosa", tempo_agreement="single"), ""),
        (dict(bpm=152.0), ""),                       # alter Save ohne Tempo-Felder
    ],
)
def test_cli_bpm_alt_suffix(kwargs, expected):
    from spotilyzer.cli.analyze import _bpm_alt_suffix
    from spotilyzer.data.models import AudioInfo

    assert _bpm_alt_suffix(AudioInfo(**kwargs)) == expected
