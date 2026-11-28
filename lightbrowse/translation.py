"""Local Japanese→English text bridge for D1 Omni's English-focused decisions."""

from __future__ import annotations

from pathlib import Path


def translate_goal_for_d1(text: str, japanese_translator) -> str:
    """Translate Japanese goals to D1's English working language; pass English through."""
    value = text.strip()
    if not value:
        return ""
    if any("\u3040" <= char <= "\u30ff" or "\u3400" <= char <= "\u9fff" for char in value):
        return japanese_translator.translate(value)
    return value


class LocalJapaneseToEnglish:
    """CTranslate2/Marian adapter; inputs and outputs remain in memory only."""

    def __init__(self, model_dir: str | Path, *, threads: int = 4) -> None:
        self.model_dir = Path(model_dir)
        self.threads = threads
        self._translator = None
        self._source_tokenizer = None
        self._target_tokenizer = None
        self._cache: dict[str, str] = {}

    def _load(self) -> None:
        if self._translator is not None:
            return
        if not (self.model_dir / "model.bin").is_file():
            raise RuntimeError(f"local Japanese→English model is missing under {self.model_dir}")
        try:
            import ctranslate2
            import sentencepiece
        except ImportError as exc:
            raise RuntimeError("Japanese→English translation needs ctranslate2 and sentencepiece") from exc
        self._source_tokenizer = sentencepiece.SentencePieceProcessor(
            model_file=str(self.model_dir / "source.spm")
        )
        self._target_tokenizer = sentencepiece.SentencePieceProcessor(
            model_file=str(self.model_dir / "target.spm")
        )
        self._translator = ctranslate2.Translator(
            str(self.model_dir), device="cpu", compute_type="int8", intra_threads=self.threads
        )

    def translate(self, text: str) -> str:
        source = text.strip()
        if not source:
            return ""
        if source in self._cache:
            return self._cache[source]
        self._load()
        tokens = self._source_tokenizer.encode(source, out_type=str) + ["</s>"]
        result = self._translator.translate_batch(
            [tokens], beam_size=4, max_decoding_length=96
        )[0]
        translated = self._target_tokenizer.decode(result.hypotheses[0]).strip()
        if len(self._cache) >= 128:
            self._cache.clear()
        self._cache[source] = translated
        return translated

    def ensure_loaded(self) -> None:
        """Load and validate model files during app startup, before listening for tasks."""
        self._load()
