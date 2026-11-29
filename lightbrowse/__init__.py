"""Lightbrowse application package."""

import os

# ASR backends can load ONNX Runtime in native code. Set its process-wide
# privacy switch before importing or initializing any speech/model runtime.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"
