"""Verify license-material indexes against the staged Windows package."""

import argparse
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath


def _relative_path(value):
    if not isinstance(value, str) or not value:
        raise ValueError("Package path must be a nonempty string")
    path = PurePosixPath(value.replace("\\", "/"))
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise ValueError(f"Unsafe package path: {value!r}")
    return path.as_posix()


def _read_index(path, required_columns, label):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or not set(required_columns).issubset(reader.fieldnames):
            raise ValueError(f"{label} is missing required columns: {', '.join(required_columns)}")
        result = {}
        for row in reader:
            relative = _relative_path(row["path"])
            key = relative.casefold()
            if key in result:
                raise ValueError(f"Duplicate {label} path: {relative}")
            try:
                size = int(row["bytes"])
            except (TypeError, ValueError) as error:
                raise ValueError(f"Invalid byte count for {label} path: {relative}") from error
            digest = (row["sha256"] or "").lower()
            if size < 0 or len(digest) != 64 or any(character not in "0123456789abcdef" for character in digest):
                raise ValueError(f"Invalid size or SHA-256 for {label} path: {relative}")
            result[key] = {"path": relative, "bytes": size, "sha256": digest}
    return result


def _hash_file(package_root, relative):
    root = Path(package_root).resolve(strict=True)
    candidate = (root / Path(*PurePosixPath(relative).parts)).resolve(strict=True)
    if not candidate.is_relative_to(root) or not candidate.is_file():
        raise ValueError(f"Package file is missing or outside the package root: {relative}")
    digest = hashlib.sha256()
    size = 0
    with candidate.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def verify_package_license_inventory(package_root, package_inventory_path, license_index_path):
    """Verify every indexed license file and Python manifest reference in the package."""
    package_root = Path(package_root).resolve(strict=True)
    package_inventory = _read_index(
        package_inventory_path, ("path", "bytes", "sha256"), "package inventory"
    )
    license_index = _read_index(
        license_index_path, ("path", "bytes", "sha256"), "license-material index"
    )

    package_license_paths = {
        key[len("licenses/") :]: record
        for key, record in package_inventory.items()
        if key.startswith("licenses/")
    }
    if set(package_license_paths) != set(license_index):
        missing = sorted(set(package_license_paths) - set(license_index))
        unlisted = sorted(set(license_index) - set(package_license_paths))
        raise ValueError(f"License index path set mismatch: unlisted={unlisted}; missing={missing}")

    for key, indexed in license_index.items():
        packaged = package_license_paths[key]
        if indexed["bytes"] != packaged["bytes"] or indexed["sha256"] != packaged["sha256"]:
            raise ValueError(f"Package inventory mismatch for license material: {indexed['path']}")
        actual_size, actual_hash = _hash_file(package_root, f"licenses/{indexed['path']}")
        if actual_size != indexed["bytes"] or actual_hash != indexed["sha256"]:
            raise ValueError(f"Staged package bytes mismatch for license material: {indexed['path']}")

    components_path = "licenses/Python/components.json"
    component_record = package_inventory.get(components_path.casefold())
    if component_record is None:
        raise ValueError("Package is missing licenses/Python/components.json")
    component_size, component_hash = _hash_file(package_root, components_path)
    if component_size != component_record["bytes"] or component_hash != component_record["sha256"]:
        raise ValueError("Package inventory mismatch for licenses/Python/components.json")
    component_data = json.loads((package_root / components_path).read_text(encoding="utf-8-sig"))
    components = component_data.get("components") if isinstance(component_data, dict) else None
    if not isinstance(components, list):
        raise ValueError("Python component manifest must contain a components list")

    reference_count = 0
    for component in components:
        name = component.get("name", "<unknown>") if isinstance(component, dict) else "<unknown>"
        if not isinstance(component, dict) or component.get("license_material_missing") is not False:
            raise ValueError(f"Python component license material is missing: {name}")
        expression = component.get("license_expression")
        if not isinstance(expression, str) or not expression.strip():
            raise ValueError(f"Python component has no normalized license expression: {name}")
        references = component.get("license_files")
        if not isinstance(references, list) or not references:
            raise ValueError(f"Python component has no license-file references: {name}")
        for reference in references:
            if not isinstance(reference, dict):
                raise ValueError(f"Invalid Python component license reference: {name}")
            relative = _relative_path(reference.get("path"))
            key = relative.casefold()
            indexed = package_inventory.get(key)
            licensed = license_index.get(key[len("licenses/") :]) if key.startswith("licenses/") else None
            expected_hash = reference.get("sha256")
            if indexed is None or licensed is None or expected_hash != indexed["sha256"]:
                raise ValueError(f"Python component license reference is absent or mismatched: {name}: {relative}")
            reference_count += 1

    return {
        "license_material_count": len(license_index),
        "python_component_count": len(components),
        "python_license_reference_count": reference_count,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package_root", type=Path)
    parser.add_argument("package_inventory", type=Path)
    parser.add_argument("license_index", type=Path)
    arguments = parser.parse_args()
    summary = verify_package_license_inventory(
        arguments.package_root, arguments.package_inventory, arguments.license_index
    )
    print(
        "Verified package license inventory: "
        f"{summary['license_material_count']} files, "
        f"{summary['python_component_count']} Python components, "
        f"{summary['python_license_reference_count']} Python license references"
    )


if __name__ == "__main__":
    main()
