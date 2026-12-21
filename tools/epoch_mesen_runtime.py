"""Stage a private portable Mesen 2.1.1 session without replicating its binaries.

    exe = stage_runtime(source_app, run_dir / "app")

The executable, DLLs and database are hard links to a dedicated, write-denied
cache on the output volume. Never link the original installation. Settings,
Saves, debugger data and other state belong to the fresh session. Launch with
--doNotSaveSettings and keep the runner's normal private profile and input checks.
Use a fresh destination on each invocation. No fallback to full per-run copies.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile


# The same inputs as run_mesen_save_layout_native_v1, without importing its
# frozen ROM-builder dependencies or changing any historical source pins.
PAYLOADS = {
    "Mesen.exe": "d2eb03c2590c648bf329f127ebcfefd70130e7690a9e2ccdba8616faea1fe96b",
    "MesenCore.dll": "65f69a7bdb25c35fdca77c9c73e71ef3e8ec233380204d94cfc0179933048c74",
    "libHarfBuzzSharp.dll": "eb76238c9e8e41d44b5a5b18167c4c5b39ca5db4277af5dbe92d730f0fc14a7d",
    "libSkiaSharp.dll": "9a0d95e8caaa852c70d085af6a40a744242172ad9ea3fd6bc7599875a8a1dbcd",
    "MesenNesDB.txt": "cff835b8a3d5b07d9d111382da6c49ccae150cdbaa9a0e49e15aa381af471307",
}
SETTINGS_SHA256 = "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"


def _direct(path: Path, *, directory: bool) -> os.stat_result:
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if not kind(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"expected direct {'directory' if directory else 'file'}: {path}")
    return info


def _directory(path: Path, *, create: bool = False) -> Path:
    path = Path(path).absolute()
    if ".." in path.parts:
        raise ValueError(f"resolve parent references before staging: {path}")
    for item in (*reversed(path.parents), path):
        if create and not os.path.lexists(item):
            item.mkdir(exist_ok=True)
        _direct(item, directory=True)
    return path


def default_cache_root(destination: Path) -> Path:
    """Choose one persistent external cache per destination volume."""
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
    if os.name == "nt" and destination.absolute().drive.lower() != base.drive.lower():
        return Path(destination.absolute().anchor) / "ProjectEpochCache" / "Mesen"
    return base / "ProjectEpoch" / "Cache" / "Mesen"


def _protect(path: Path) -> None:
    if os.name == "nt":
        # The read-only attribute is shared by hard links and blocks unlinking
        # disposable sessions on Windows. Deny data writes/append instead.
        subprocess.run(
            [str(Path(os.environ["SystemRoot"]) / "System32" / "icacls.exe"),
             str(path), "/deny", "*S-1-1-0:(WD,AD)"],
            check=True, capture_output=True, timeout=15,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    else:
        path.chmod(0o555 if path.suffix == ".exe" else 0o444)


def _check_protection(path: Path) -> None:
    if os.name == "nt":
        # O_WRONLY alone neither truncates nor creates. Do not silently repair
        # access on an existing file, which may have links outside our cache.
        try:
            fd = os.open(path, os.O_WRONLY)
        except PermissionError as exc:
            if exc.errno == 13:  # EACCES
                return
            raise
        os.close(fd)
    elif not path.stat().st_mode & 0o222:
        return
    raise ValueError(f"writable Mesen cache file: {path}")


def _publish(cache_file: Path, source: Path, digest: str) -> None:
    # Publish by exclusive link only after protection. A concurrent runner
    # can win this race; both runners validate the file actually published.
    temp = tempfile.NamedTemporaryFile(dir=cache_file.parent, delete=False,
                                       suffix=cache_file.suffix)
    candidate = Path(temp.name)
    try:
        sha = hashlib.sha256()
        with temp, source.open("rb") as stream:
            while block := stream.read(1024 * 1024):
                sha.update(block)
                temp.write(block)
        if sha.hexdigest() != digest:
            raise ValueError(f"Mesen input SHA-256 mismatch: {source}")
        _protect(candidate)
        try:
            os.link(candidate, cache_file)
        except FileExistsError:
            pass
    finally:
        candidate.unlink()


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stage_runtime(source_app: Path, destination_app: Path, *, cache_root: Path | None = None) -> Path:
    """Return the staged executable. Both destination and cache must support hard links."""
    source = _directory(source_app)
    app = Path(destination_app).absolute()
    cache = Path(cache_root or default_cache_root(app)).absolute() / "2.1.1"
    if os.path.lexists(app):
        raise FileExistsError(f"fresh Mesen session required: {app}")
    for a, b in ((source, app), (cache, app), (source, cache)):
        if a.is_relative_to(b) or b.is_relative_to(a):
            raise ValueError(f"overlapping Mesen directories: {a} and {b}")
    for path in (app, cache):
        if any(os.path.lexists(p / ".git") for p in (path, *path.parents)):
            raise ValueError(f"keep Mesen cache and sessions outside any checkout: {path}")
    config_source = source / "settings.json"
    _direct(config_source, directory=False)
    settings = config_source.read_bytes()
    if hashlib.sha256(settings).hexdigest() != SETTINGS_SHA256:
        raise ValueError(f"Mesen input SHA-256 mismatch: {config_source}")
    parent = _directory(app.parent, create=True)
    cache = _directory(cache, create=True)
    if cache.stat().st_dev != parent.stat().st_dev:
        raise ValueError("Mesen cache and session must be on the same volume")

    with ExitStack() as cleanup:
        app.mkdir()
        cleanup.callback(app.rmdir)
        for name, digest in PAYLOADS.items():
            original, shared, target = source / name, cache / name, app / name
            _direct(original, directory=False)
            if not os.path.lexists(shared):
                _publish(shared, original, digest)
            elif _sha(original) != digest:
                raise ValueError(f"Mesen input SHA-256 mismatch: {original}")
            info = _direct(shared, directory=False)
            if shared.samefile(original):
                raise ValueError(f"refusing to share original Mesen installation: {original}")
            if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_READONLY:
                raise ValueError(f"Mesen hard link could not be unlinked safely: {shared}")
            os.link(shared, target)
            cleanup.callback(target.unlink)
            _direct(target, directory=False)
            _check_protection(target)
            if _sha(target) != digest or not target.samefile(shared):
                raise ValueError(f"Mesen cache SHA-256 mismatch: {shared}")
        (app / "Saves").mkdir()
        cleanup.callback((app / "Saves").rmdir)
        config = app / "settings.json"
        with config.open("xb") as output:
            cleanup.callback(config.unlink)
            output.write(settings)
        cleanup.pop_all()
    return app / "Mesen.exe"


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage a fresh portable Mesen app without launching it.")
    parser.add_argument("destination", type=Path, help="fresh local run directory ending in app")
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1] / "private/tools/mesen2/app")
    parser.add_argument("--cache-root", type=Path)
    args = parser.parse_args()
    exe = stage_runtime(args.source, args.destination, cache_root=args.cache_root)
    cache = args.cache_root or default_cache_root(exe)
    print(json.dumps({
        "evidence_level": "verified-static",
        "executable": str(exe),
        "cache": str(cache.absolute() / "2.1.1"),
        "stager_sha256": _sha(Path(__file__)),
        "shared_payloads_sha256": PAYLOADS,
        "shared_bytes": sum((exe.parent / name).stat().st_size for name in PAYLOADS),
        "private_settings_sha256": SETTINGS_SHA256,
        "reproduce_argv": [sys.executable, "-B", str(Path(__file__).resolve()), "<fresh-app>",
                           "--source", str(args.source.absolute()), "--cache-root", str(cache.absolute())],
    }, indent=2))


if __name__ == "__main__":
    main()
