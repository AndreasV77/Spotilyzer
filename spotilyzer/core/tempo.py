"""
Tempo-Schätzung — einzige Stelle für BPM im Paket.

Zwei Stimmen:

    beat_this   Beat This! (CPJKU, ISMIR 2024; Code + Gewichte MIT).
                Trainierter Beat-/Downbeat-Tracker. Primäre Quelle.
    librosa     DP-Beat-Tracker + Tempo-Periodogramm mit Oktavfaltung 70–180
                und Konsens < 5 BPM (bisherige Produktionslogik, unverändert).
                Wird immer berechnet und dient als zweite Stimme bzw. Fallback,
                wenn Beat This! nicht installiert ist oder fehlschlägt.

Hintergrund (bpm_probe1–4, 2026-12-04): Die librosa-Logik liegt auf getappten
Referenzen entweder exakt (1x) oder genau eine Oktave zu hoch (2x, dichtes
Hi-Hat-Material). Die Oktavfaltung greift dort nicht, weil ~160 BPM im Fenster
70–180 liegt. Beat This! trifft 8/9 getappte Tracks, librosa 4/9.

Eingabe ist immer ein bereits geladenes Mono-Signal (numpy); hier wird nichts
von Platte decodiert.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Literal, Optional

import numpy as np

logger = logging.getLogger(__name__)

TEMPO_SR = 22050                 # Analyse-Samplerate (librosa-Standard)
HOP_LENGTH = 512                 # librosa-Standard
BPM_MIN, BPM_MAX = 40.0, 240.0   # Plausibilitätsfenster für beide Quellen
AGREEMENT_TOLERANCE = 0.04       # ±4 % für "agree" und "octave"
BEAT_THIS_CHECKPOINT = "final0"

BpmSource = Literal["beat_this", "librosa"]
Agreement = Literal["agree", "octave", "disagree", "single"]


@dataclass(frozen=True)
class TempoResult:
    """
    Ergebnis der Tempo-Schätzung.

    bpm            Primärer Wert: Beat This!, sonst librosa. None, wenn keine
                   Quelle einen plausiblen Wert liefert.
    bpm_source     "beat_this" | "librosa" | None
    librosa_bpm    librosa-Wert (immer berechnet; None bei Fehlschlag)
    agreement      Verhältnis Beat This!/librosa:
                     "agree"     innerhalb ±4 %
                     "octave"    2:1 oder 1:2, jeweils ±4 %
                     "disagree"  sonst
                     "single"    nur eine Quelle hat einen Wert
                   None, wenn keine Quelle einen Wert hat.
    bpm_alt        librosa_bpm, wenn Beat This! primär ist und agreement
                   != "agree"; sonst None (kein Duplikat von bpm).
    beats_per_bar  Median der Beats zwischen aufeinanderfolgenden Downbeats
                   (nur Beat This!), sonst None.
    """

    bpm: Optional[float]
    bpm_source: Optional[BpmSource]
    librosa_bpm: Optional[float]
    agreement: Optional[Agreement]
    bpm_alt: Optional[float]
    beats_per_bar: Optional[float]


# ── Öffentliche API ──────────────────────────────────────────────────────────

def estimate_tempo(
    audio: np.ndarray,
    sr: int = TEMPO_SR,
    *,
    onset_env: Optional[np.ndarray] = None,
    use_beat_this: bool = True,
) -> TempoResult:
    """
    Schätzt das Tempo eines Mono-Signals.

    Args:
        audio:         Mono-Signal als 1-D numpy-Array (float). Sollte bereits
                       auf TEMPO_SR (22050 Hz) liegen; andere Raten werden
                       resampled.
        sr:            Samplerate von `audio`.
        onset_env:     Optional bereits berechnete librosa-Onset-Envelope
                       (hop_length=HOP_LENGTH, bei Samplerate `sr`), um die
                       Neuberechnung zu sparen.
        use_beat_this: False erzwingt den reinen librosa-Pfad.
    """
    audio = np.asarray(audio, dtype=np.float32).reshape(-1)
    if sr != TEMPO_SR:
        import librosa
        audio = librosa.resample(audio, orig_sr=sr, target_sr=TEMPO_SR)
        sr = TEMPO_SR
        onset_env = None  # passt nicht mehr zur neuen Rate

    lib_bpm = librosa_bpm(audio, sr, onset_env=onset_env)

    bt_bpm: Optional[float] = None
    bpb: Optional[float] = None
    if use_beat_this:
        bt_bpm, bpb = beat_this_tempo(audio, sr)

    return combine(bt_bpm, lib_bpm, bpb)


def combine(
    beat_this_bpm: Optional[float],
    librosa_value: Optional[float],
    beats_per_bar: Optional[float] = None,
) -> TempoResult:
    """Führt beide Stimmen zu einem TempoResult zusammen (reine Logik, testbar)."""
    agreement = classify_agreement(beat_this_bpm, librosa_value)

    if beat_this_bpm is not None:
        return TempoResult(
            bpm=beat_this_bpm,
            bpm_source="beat_this",
            librosa_bpm=librosa_value,
            agreement=agreement,
            bpm_alt=librosa_value if agreement != "agree" else None,
            beats_per_bar=beats_per_bar,
        )
    return TempoResult(
        bpm=librosa_value,
        bpm_source="librosa" if librosa_value is not None else None,
        librosa_bpm=librosa_value,
        agreement=agreement,
        bpm_alt=None,
        beats_per_bar=None,
    )


def classify_agreement(
    beat_this_bpm: Optional[float], librosa_value: Optional[float]
) -> Optional[Agreement]:
    """Einordnung des Verhältnisses beat_this_bpm / librosa_bpm."""
    if beat_this_bpm is None and librosa_value is None:
        return None
    if beat_this_bpm is None or librosa_value is None:
        return "single"
    ratio = beat_this_bpm / librosa_value
    if abs(ratio - 1.0) <= AGREEMENT_TOLERANCE:
        return "agree"
    for target in (2.0, 0.5):
        if abs(ratio / target - 1.0) <= AGREEMENT_TOLERANCE:
            return "octave"
    return "disagree"


# ── librosa-Pfad (bisherige Produktionslogik, unverändert) ───────────────────

def librosa_bpm(
    audio: Optional[np.ndarray],
    sr: int,
    *,
    onset_env: Optional[np.ndarray] = None,
) -> Optional[float]:
    """
    DP-Beat-Tracker + Tempo-Periodogramm, Oktavfaltung 70–180, Konsens < 5 BPM.

    Entweder `audio` oder `onset_env` (hop_length=HOP_LENGTH) muss gesetzt sein.
    """
    try:
        import librosa

        if onset_env is None:
            onset_env = librosa.onset.onset_strength(
                y=audio, sr=sr, hop_length=HOP_LENGTH
            )

        tempo_dp, _ = librosa.beat.beat_track(
            onset_envelope=onset_env, sr=sr, hop_length=HOP_LENGTH
        )
        tempo_dp = float(np.atleast_1d(tempo_dp)[0])

        tempo_global = librosa.feature.tempo(
            onset_envelope=onset_env, sr=sr, hop_length=HOP_LENGTH
        )
        tempo_global = float(np.atleast_1d(tempo_global)[0])

        tempo_dp = _fold_octave(tempo_dp)
        tempo_global = _fold_octave(tempo_global)

        # Konsens: beide nah beieinander → Mittelwert, sonst DP bevorzugen
        if abs(tempo_dp - tempo_global) < 5.0:
            bpm = (tempo_dp + tempo_global) / 2
        else:
            bpm = tempo_dp

        if BPM_MIN <= bpm <= BPM_MAX:
            return round(bpm, 1)
        return None
    except Exception:
        logger.debug("librosa BPM estimation failed", exc_info=True)
        return None


def _fold_octave(t: float) -> float:
    """Oktavfehler-Korrektur: präferiere 70–180 BPM."""
    if t > 180 and 70 <= t / 2 <= 180:
        return t / 2
    if t < 70 and 70 <= t * 2 <= 180:
        return t * 2
    return t


# ── Beat-This!-Pfad ──────────────────────────────────────────────────────────

_tracker = None
_tracker_unavailable = False
_tracker_lock = threading.Lock()


def _get_tracker():
    """Lädt Audio2Beats einmalig (Checkpoint-Download beim ersten Lauf, ~78 MB)."""
    global _tracker, _tracker_unavailable
    if _tracker is not None or _tracker_unavailable:
        return _tracker
    with _tracker_lock:
        if _tracker is not None or _tracker_unavailable:
            return _tracker
        try:
            import torch
            from beat_this.inference import Audio2Beats

            device = "cuda" if torch.cuda.is_available() else "cpu"
            _tracker = Audio2Beats(
                checkpoint_path=BEAT_THIS_CHECKPOINT, device=device, dbn=False
            )
            logger.info("Beat This! loaded (checkpoint=%s, device=%s)",
                        BEAT_THIS_CHECKPOINT, device)
        except Exception:
            # Nicht installiert oder Checkpoint nicht ladbar → librosa-Fallback
            # für den Rest der Sitzung, ohne bei jedem Track neu zu versuchen.
            _tracker_unavailable = True
            logger.warning("Beat This! unavailable, falling back to librosa",
                           exc_info=True)
    return _tracker


def reset_beat_tracker() -> None:
    """
    Gibt den gecachten Tracker frei (VRAM-Modus "sequential", Tests).

    Der nächste Aufruf lädt ihn neu. Ein bereits festgestelltes "nicht
    verfügbar" bleibt bestehen, damit fehlendes beat-this nicht pro Track
    einen neuen Ladeversuch samt Warnung auslöst.
    """
    global _tracker
    with _tracker_lock:
        _tracker = None


def beat_this_tempo(
    audio: np.ndarray, sr: int
) -> tuple[Optional[float], Optional[float]]:
    """
    Beat This! auf einem Mono-Signal.

    Returns:
        (beat_bpm, beats_per_bar); jeweils None, wenn nicht bestimmbar.
    """
    tracker = _get_tracker()
    if tracker is None:
        return None, None
    try:
        beats, downbeats = tracker(np.asarray(audio, dtype=np.float32), sr)
    except Exception:
        logger.warning("Beat This! inference failed", exc_info=True)
        return None, None
    return beat_stats(np.asarray(beats, dtype=float),
                      np.asarray(downbeats, dtype=float))


def beat_stats(
    beats: np.ndarray, downbeats: np.ndarray
) -> tuple[Optional[float], Optional[float]]:
    """
    Kennzahlen aus Beat-/Downbeat-Zeitpunkten (Sekunden).

        beat_bpm      = 60 / median(diff(beats))
        beats_per_bar = Median der Beats zwischen aufeinanderfolgenden Downbeats
    """
    bpm: Optional[float] = None
    if beats.size >= 4:
        ibi = float(np.median(np.diff(beats)))
        if ibi > 0:
            candidate = 60.0 / ibi
            if BPM_MIN <= candidate <= BPM_MAX:
                bpm = round(candidate, 1)

    bpb: Optional[float] = None
    if downbeats.size >= 3:
        # 50 ms Toleranz: ein Downbeat zählt als Beat seines eigenen Takts,
        # auch wenn er minimal vor dem gemeldeten Beat-Zeitpunkt liegt.
        counts = [
            int(np.sum((beats >= a - 0.05) & (beats < b - 0.05)))
            for a, b in zip(downbeats[:-1], downbeats[1:])
        ]
        bpb = float(np.median(counts))

    return bpm, bpb
