"""Pinned model/runtime source and license disclosures for first-run setup."""

D1_LICENSE_URL = (
    "https://huggingface.co/LiquidAI/d1-Omni-2B-GGUF/blob/"
    "36707287af55fc9ab03e34bda6a6cc82075499b1/LICENSE"
)
WHISPER_MODEL_URL = (
    "https://huggingface.co/Systran/faster-whisper-small/tree/"
    "536b0662742c02347bc0e980a01041f333bce120"
)
REAZON_MODEL_URL = (
    "https://huggingface.co/reazon-research/reazonspeech-k2-v2/tree/"
    "291488c8151be24d7da4bf7af26e533fad96e407"
)
LLAMA_CPU_LICENSE_URL = "https://github.com/ggml-org/llama.cpp/blob/b12651/LICENSE"
LLAMA_VULKAN_LICENSE_URL = "https://github.com/ggml-org/llama.cpp/blob/b12774/LICENSE"

ASSET_TERMS_TEXT = f"""Downloads and their pinned license terms:
- D1 Omni 2B Q8_0 weights/projector: Liquid AI LFM Open License v1.0. Commercial use by a legal entity with annual revenue of USD 10 million or more is not granted by this license. Redistribution, attribution, and patent terms also apply. {D1_LICENSE_URL}
- faster-whisper-small multilingual ASR: MIT. {WHISPER_MODEL_URL}
- ReazonSpeech K2 v2 Japanese ASR: Apache License 2.0. {REAZON_MODEL_URL}
- llama.cpp CPU/Vulkan inference runtime: MIT. CPU: {LLAMA_CPU_LICENSE_URL} Vulkan: {LLAMA_VULKAN_LICENSE_URL}

Lightbrowse asks for explicit acceptance of the D1 model terms before downloading. Review the other asset licenses at their pinned sources. Downloads require an internet connection; inference runs locally after setup."""

ASSET_TERMS_HTML = f"""<p><b>Downloads and their pinned license terms:</b></p>
<ul>
<li><b>D1 Omni 2B Q8_0 weights/projector — LFM Open License v1.0.</b> Commercial use by a legal entity with annual revenue of USD 10 million or more is not granted. Redistribution, attribution, and patent terms also apply. <a href="{D1_LICENSE_URL}">Review the D1 license</a></li>
<li><b>faster-whisper-small multilingual ASR — MIT.</b> <a href="{WHISPER_MODEL_URL}">Pinned model source and license metadata</a></li>
<li><b>ReazonSpeech K2 v2 Japanese ASR — Apache License 2.0.</b> <a href="{REAZON_MODEL_URL}">Pinned model source and license metadata</a></li>
<li><b>llama.cpp CPU/Vulkan inference runtime — MIT.</b> <a href="{LLAMA_CPU_LICENSE_URL}">CPU runtime license</a>; <a href="{LLAMA_VULKAN_LICENSE_URL}">Vulkan runtime license</a></li>
</ul>
Lightbrowse asks for explicit acceptance of the D1 model terms before downloading. Review the other asset licenses at their pinned sources."""
