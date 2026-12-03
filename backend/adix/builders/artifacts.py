"""Inspect actual APK/IPA archive evidence without installing or running it."""

import hashlib
import zipfile


def inspect_artifact(manager, project_id, relative_path, kind):
    try:
        path = manager.resolve_safe_path(project_id, relative_path)
        size = path.stat().st_size
        if not path.is_file() or not 0 < size <= 512_000_000:
            return None
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            valid = "AndroidManifest.xml" in names if kind == "apk" else any(
                name.startswith("Payload/") and name.endswith(".app/Info.plist") for name in names
            )
            if not valid:
                return None
        with path.open("rb") as reader:
            digest = hashlib.file_digest(reader, "sha256").hexdigest()
        return {"size_bytes": size, "sha256": digest}
    except (OSError, ValueError, PermissionError, zipfile.BadZipFile):
        return None
