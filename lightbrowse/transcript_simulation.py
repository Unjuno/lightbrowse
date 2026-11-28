"""Ephemeral post-ASR transcript injection for fast local pipeline evaluation.

This adapter deliberately bypasses audio capture and recognition.  It exists
to measure the downstream production route (transcript -> D1 -> browser), not
to stand in for ASR or microphone acceptance evidence.
"""

from __future__ import annotations

from hashlib import sha256

from .speech import ASRResult


SUPPORTED_LANGUAGES = frozenset({"ja", "en"})
MAX_TRANSCRIPT_CHARACTERS = 4096


def make_simulated_asr_result(text: str, language: str) -> ASRResult:
    """Create a high-quality synthetic ASR result without fabricating audio."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("simulated transcript must be non-empty")
    if len(text) > MAX_TRANSCRIPT_CHARACTERS:
        raise ValueError("simulated transcript exceeds the 4096-character limit")
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError("simulated transcript language must be 'ja' or 'en'")
    # The clear metrics activate the normal hands-free dispatch gate. They are
    # fixture metadata only; no corresponding speech or audio was measured.
    return ASRResult(
        text=text,
        language=language,
        language_probability=1.0,
        inference_seconds=0.0,
        average_log_probability=0.0,
        max_no_speech_probability=0.0,
        audio_wav=None,
    )


def transcript_summary(result: ASRResult) -> dict[str, object]:
    """Privacy-safe, explicitly qualified evidence for a simulated transcript."""
    encoded = result.text.encode("utf-8")
    return {
        "source": "simulated_post_asr_transcript",
        "language": result.language,
        "characters": len(result.text),
        "sha256": sha256(encoded).hexdigest(),
        "audio_attached": result.audio_wav is not None,
        "asr_validated": False,
        "microphone_validated": False,
    }
