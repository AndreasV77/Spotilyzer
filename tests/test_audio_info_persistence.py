"""AudioInfo-Tempo-Felder: Serialisierung und Laden alter Saves/Log-Einträge."""

import json

from spotilyzer.data.models import AnalysisResult, AudioInfo
from spotilyzer.data.persistence import load_log

# Echter Log-Eintrag vom 2026-05-31 (vor den Tempo-Feldern), gekürzt auf das Nötige
OLD_ENTRY = {
    "file": "Eyes Wide Open ARB1.mp3",
    "path": "D:\Firefox\Eyes Wide Open ARB1.mp3",
    "timestamp": "2026-05-31T10:33:52.929582",
    "model_id": "20260529",
    "rating": "mid",
    "confidence": 0.452454,
    "probabilities": {"flop": 0.129063, "hit": 0.418482, "mid": 0.452454},
    "audio_info": {
        "duration_sec": 246.19, "sample_rate": 44100, "channels": 2,
        "format": "mp3", "file_size_bytes": 5910195, "bitrate_kbps": 192,
        "bpm": 152.0, "lufs": -13.1, "key": "E major",
        "spectral_centroid": 2334.2, "spectral_flatness": 0.0214,
        "onset_rate": 2.79, "true_peak_dbfs": -0.8,
    },
}


def test_old_entry_loads_with_none_tempo_fields():
    ai = AnalysisResult.from_dict(OLD_ENTRY).audio_info
    assert ai.bpm == 152.0
    assert ai.bpm_source is None
    assert ai.bpm_alt is None
    assert ai.tempo_agreement is None
    assert ai.beats_per_bar is None


def test_old_entry_roundtrip_emits_no_new_keys():
    d = AnalysisResult.from_dict(OLD_ENTRY).audio_info.to_dict()
    for k in ("bpm_source", "bpm_alt", "tempo_agreement", "beats_per_bar"):
        assert k not in d


def test_old_log_file_loads(tmp_path):
    log = tmp_path / "spotilyzer_log.jsonl"
    log.write_text(json.dumps(OLD_ENTRY) + "\n", encoding="utf-8")
    results = load_log(log)
    assert len(results) == 1
    assert results[0].audio_info.tempo_agreement is None


def test_new_fields_roundtrip():
    ai = AudioInfo(bpm=81.1, bpm_source="beat_this", bpm_alt=161.5,
                   tempo_agreement="octave", beats_per_bar=4.0)
    d = ai.to_dict()
    assert d["bpm_source"] == "beat_this"
    assert d["bpm_alt"] == 161.5
    assert d["tempo_agreement"] == "octave"
    assert d["beats_per_bar"] == 4.0
    entry = dict(OLD_ENTRY, audio_info=d)
    back = AnalysisResult.from_dict(json.loads(json.dumps(entry))).audio_info
    assert (back.bpm, back.bpm_source, back.bpm_alt, back.tempo_agreement,
            back.beats_per_bar) == (81.1, "beat_this", 161.5, "octave", 4.0)
