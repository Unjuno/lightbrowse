"""Copy license files from Lightbrowse's locked runtime dependency closure."""

from __future__ import annotations

import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path, PurePosixPath
import re
import sys
from typing import Iterable

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


LICENSE_NAME = re.compile(
    r"^(?:(?:license|licence|copying|notice|copyright)(?:[._-].*)?"
    r"|third[-_. ]?party[-_. ]?(?:licenses?|notices?)(?:[._-].*)?)$",
    re.IGNORECASE,
)
TEXT_LICENSE_SUFFIXES = {".adoc", ".html", ".json", ".license", ".md", ".rst", ".spdx", ".txt", ".xml", ".yaml", ".yml"}
SUPPLEMENTAL_LICENSES = {
    "ctranslate2": {
        "version": "4.9.1",
        "path": "ctranslate2-4.9.1/LICENSE",
        "sha256": "54aa79d9fe3c09e67a16dcd95b9e88676405a6ec174efda31036983cf7672ecb",
        "source": "https://github.com/OpenNMT/CTranslate2/blob/v4.9.1/LICENSE",
    },
    "flatbuffers": {
        "version": "25.12.19",
        "path": "flatbuffers-25.12.19/LICENSE",
        "sha256": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
        "source": "https://github.com/google/flatbuffers/blob/v25.12.19/LICENSE",
    },
    "sherpa-onnx-core": {
        "version": "2.0.3",
        "path": "sherpa-onnx-core-2.0.3/LICENSE",
        "sha256": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
        "source": "https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.3/LICENSE",
    },
    "tokenizers": {
        "version": "0.23.3",
        "path": "tokenizers-0.23.3/LICENSE",
        "sha256": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
        "source": "https://github.com/huggingface/tokenizers/blob/v0.23.3/LICENSE",
    },
}
LICENSE_METADATA_OVERRIDES = {
    "colorama": {
        "version": "0.4.6",
        "sha256": "cac35c02686e5d04a5a7140bfb3b36e73aed496656e891102e428886d7930318",
        "expression": "BSD-3-Clause",
        "source": "https://github.com/tartley/colorama/blob/0.4.6/LICENSE.txt",
    },
    "tokenizers": {
        "version": "0.23.3",
        "sha256": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
        "expression": "Apache-2.0",
        "source": "https://github.com/huggingface/tokenizers/blob/v0.23.3/LICENSE",
    },
}
SUPPLEMENTAL_NATIVE_LICENSES = {
    "portaudio": {
        "version": "19.7.0",
        "path": "portaudio-19.7.0/LICENSE.txt",
        "sha256": "ec52a1952d701f94e5135719a47376da4ee0b4a0201f1cafb49f61db6480ac3d",
        "source": "https://github.com/PortAudio/portaudio/blob/v19.7.0/LICENSE.txt",
    },
}
CPYTHON_RUNTIME_LICENSES = {
    "3.14.10": {
        "path": "cpython-3.14.10/LICENSE.txt",
        "sha256": "935cf13e19f8c31b497d20b05d73623431a226b230c3599bc30fa3348979bc68",
        "source": "https://www.python.org/ftp/python/3.14.10/python-3.14.10-embed-amd64.zip",
    }
}


def _is_license_material(path: PurePosixPath) -> bool:
    if LICENSE_NAME.fullmatch(path.name):
        return True
    in_license_directory = any(part.casefold() in {"license", "licenses"} for part in path.parts[:-1])
    if not in_license_directory or "__pycache__" in path.parts:
        return False
    return path.suffix.casefold() in TEXT_LICENSE_SUFFIXES or not path.suffix


def _license_relative_path(path: PurePosixPath) -> PurePosixPath:
    if ".." in path.parts:
        raise ValueError(f"unsafe license path in distribution metadata: {path}")
    dist_info_index = next(
        (index for index, part in enumerate(path.parts) if part.casefold().endswith(".dist-info")),
        None,
    )
    relative = PurePosixPath(*(path.parts[dist_info_index + 1 :])) if dist_info_index is not None else PurePosixPath(path.name)
    if relative == PurePosixPath(".") or relative.is_absolute():
        raise ValueError(f"invalid license path in distribution metadata: {path}")
    return relative


def _runtime_closure(distributions: Iterable[metadata.Distribution], root: str = "lightbrowse") -> list[metadata.Distribution]:
    by_name = {
        canonicalize_name(dist.metadata.get("Name", "")): dist
        for dist in distributions
        if dist.metadata.get("Name")
    }
    root_name = canonicalize_name(root)
    if root_name not in by_name:
        raise RuntimeError(f"runtime root distribution is not installed: {root}")

    environment = {**default_environment(), "extra": ""}
    visited: set[str] = set()
    pending = [root_name]
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        dist = by_name.get(name)
        if dist is None:
            raise RuntimeError(f"locked runtime dependency is missing from build environment: {name}")
        visited.add(name)
        for raw_requirement in dist.requires or ():
            requirement = Requirement(raw_requirement)
            if requirement.marker is not None and not requirement.marker.evaluate(environment):
                continue
            pending.append(canonicalize_name(requirement.name))
    return [by_name[name] for name in sorted(visited)]


def _component_record(dist: metadata.Distribution, destination: Path, supplemental_root: Path) -> dict:
    name = canonicalize_name(dist.metadata["Name"])
    version = dist.version
    component_directory = Path("licenses") / "Python" / f"{name}-{version}"
    copied = []
    for entry in sorted(dist.files or (), key=lambda item: str(item).casefold()):
        relative_entry = PurePosixPath(str(entry).replace("\\", "/"))
        if not _is_license_material(relative_entry):
            continue
        relative_license = _license_relative_path(relative_entry)
        source = Path(dist.locate_file(entry))
        if not source.is_file():
            continue
        target_relative = component_directory / Path(*relative_license.parts)
        target = destination / target_relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
        copied.append(
            {
                "path": target_relative.as_posix(),
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                "source": "installed distribution",
            }
        )

    supplemental = SUPPLEMENTAL_LICENSES.get(name)
    if not copied and supplemental and version == supplemental["version"]:
        supplemental_path = supplemental_root / supplemental["path"]
        if supplemental_path.is_file():
            supplemental_bytes = supplemental_path.read_bytes()
            supplemental_hash = hashlib.sha256(supplemental_bytes).hexdigest()
            if supplemental_hash != supplemental["sha256"]:
                raise RuntimeError(
                    f"pinned upstream license hash mismatch for {name} {version}: "
                    f"{supplemental_hash} != {supplemental['sha256']}"
                )
            target_relative = component_directory / "LICENSE"
            target = destination / target_relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(supplemental_bytes)
            copied.append(
                {
                    "path": target_relative.as_posix(),
                    "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                    "source": supplemental["source"],
                }
            )

    license_expression = dist.metadata.get("License-Expression")
    license_metadata_source = None
    if not license_expression:
        override = LICENSE_METADATA_OVERRIDES.get(name)
        if (override and version == override["version"]
                and any(item["sha256"] == override["sha256"] for item in copied)):
            license_expression = override["expression"]
            license_metadata_source = override["source"]

    return {
        "name": name,
        "version": version,
        "license_expression": license_expression,
        "license_metadata": dist.metadata.get("License"),
        "license_metadata_source": license_metadata_source,
        "homepage": dist.metadata.get("Home-page"),
        "license_files": copied,
        "license_material_missing": not copied,
    }


def stage_python_license_materials(
    distributions: Iterable[metadata.Distribution],
    destination: str | Path,
    supplemental_root: str | Path | None = None,
    runtime_version: str | None = None,
    runtime_license_path: str | Path | None = None,
) -> dict:
    """Copy available license texts for runtime dependencies and write a traceable index.

    Missing files are reported explicitly. This inventory is not a substitute for
    review of binary provenance, native transitive dependencies, or source offers.
    """
    destination = Path(destination)
    if supplemental_root is None:
        supplemental_root = Path(__file__).resolve().parents[1] / "licenses" / "python-runtime"
    supplemental_root = Path(supplemental_root)
    runtime_version = runtime_version or "{}.{}.{}".format(*sys.version_info[:3])
    pinned_runtime = CPYTHON_RUNTIME_LICENSES.get(runtime_version)
    if pinned_runtime is not None:
        runtime_license_source = (
            Path(runtime_license_path)
            if runtime_license_path
            else Path(__file__).resolve().parents[1] / "licenses" / "python-runtime" / pinned_runtime["path"]
        )
        expected_runtime_hash = pinned_runtime["sha256"]
        runtime_license_provenance = pinned_runtime["source"]
    else:
        runtime_license_source = Path(runtime_license_path) if runtime_license_path else Path(sys.base_prefix) / "LICENSE.txt"
        expected_runtime_hash = None
        runtime_license_provenance = f"CPython {runtime_version} build environment"
    if not runtime_license_source.is_file():
        raise RuntimeError(f"CPython runtime license material is missing: {runtime_license_source}")
    runtime_license_bytes = runtime_license_source.read_bytes()
    runtime_license_hash = hashlib.sha256(runtime_license_bytes).hexdigest()
    if expected_runtime_hash is not None and runtime_license_hash != expected_runtime_hash:
        raise RuntimeError(
            f"pinned CPython license hash mismatch for {runtime_version}: "
            f"{runtime_license_hash} != {expected_runtime_hash}"
        )
    runtime_license_relative = Path("licenses") / "Python" / f"cpython-{runtime_version}" / "LICENSE.txt"
    runtime_license_target = destination / runtime_license_relative
    runtime_license_target.parent.mkdir(parents=True, exist_ok=True)
    runtime_license_target.write_bytes(runtime_license_bytes)
    components = [
        _component_record(dist, destination, supplemental_root)
        for dist in _runtime_closure(distributions)
    ]
    native_components = []
    for name, supplemental in SUPPLEMENTAL_NATIVE_LICENSES.items():
        source = supplemental_root / supplemental["path"]
        if not source.is_file():
            raise RuntimeError(f"pinned native license material is missing: {source}")
        source_bytes = source.read_bytes()
        source_hash = hashlib.sha256(source_bytes).hexdigest()
        if source_hash != supplemental["sha256"]:
            raise RuntimeError(
                f"pinned native license hash mismatch for {name} {supplemental['version']}: "
                f"{source_hash} != {supplemental['sha256']}"
            )
        relative = Path("licenses") / "Native" / supplemental["path"]
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source_bytes)
        native_components.append(
            {
                "name": name,
                "version": supplemental["version"],
                "license_file": relative.as_posix(),
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                "source": supplemental["source"],
            }
        )
    manifest = {
        "schema_version": 1,
        "cpython_runtime": {
            "version": runtime_version,
            "license_file": runtime_license_relative.as_posix(),
            "sha256": runtime_license_hash,
            "source": runtime_license_provenance,
        },
        "scope": (
            "installed Lightbrowse runtime dependency closure; default platform markers; no extras; "
            "may include dependencies excluded from the standalone payload"
        ),
        "components": components,
        "supplemental_native_components": native_components,
        "components_missing_license_files": [
            component["name"] for component in components if component["license_material_missing"]
        ],
        "supplemental_license_sources": {
            name: record["source"]
            for name, record in SUPPLEMENTAL_LICENSES.items()
            if (supplemental_root / record["path"]).is_file()
        },
        "supplemental_native_license_sources": {
            name: record["source"] for name, record in SUPPLEMENTAL_NATIVE_LICENSES.items()
        },
        "notice": (
            "Generated from installed distribution metadata and available license files. "
            "It does not determine license applicability or completeness for native binaries, "
            "vendored assets, Qt/Chromium, or model weights."
        ),
    }
    license_root = destination / "licenses" / "Python"
    license_root.mkdir(parents=True, exist_ok=True)
    (license_root / "components.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (license_root / "README.txt").write_text(
        "Python runtime dependency license materials\n"
        "============================================\n"
        "This folder contains the CPython runtime license and license files copied from the\n"
        "installed runtime dependency closure. cpython-<version>/LICENSE.txt is the notice for\n"
        "the interpreter bundled with this build.\n"
        "Some dependency licenses may be listed even when the standalone packager excludes that\n"
        "dependency; compare this inventory with the final binary/package component inventory.\n"
        "components.json records versions, wheel metadata, copied file hashes, and missing files.\n"
        "licenses/Native includes explicitly pinned third-party native notices.\n"
        "A generated inventory is evidence for review, not a legal clearance. Native libraries,\n"
        "Qt/Chromium, model weights, source-offer obligations, and each transitive binary still\n"
        "require their own provenance and notice review.\n",
        encoding="utf-8",
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: stage_python_license_materials.py <distribution-directory>", file=sys.stderr)
        return 2
    manifest = stage_python_license_materials(metadata.distributions(), args[0])
    print(
        "Staged license materials for "
        f"{len(manifest['components'])} runtime Python distributions; "
        f"{len(manifest['components_missing_license_files'])} lack license files."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
