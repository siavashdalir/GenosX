"""Generic, contract-first capability invocation with authenticated production gates."""
from __future__ import annotations

import base64
import hashlib
import importlib
import json
import os
import re
import subprocess
import stat
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .registry import CapabilityRegistry


class CapabilityExecutionError(RuntimeError):
    """A registered capability failed during invocation or output validation."""


DEFAULT_EV02_APPROVAL_PUBLIC_KEY_FILE = Path("/etc/genosx/ev02-approval.pub")


def _assert_immutable_directory_chain(
    path: str | Path,
    *,
    boundary: str | Path = "/",
    owner_uid: int = 0,
    label: str = "production path",
) -> None:
    """Require every directory from path to boundary to be trusted and immutable.

    Checking a read-only file or checkout is not sufficient if a writable parent
    can rename it and replace the path after verification. The boundary and every
    intermediate directory must therefore have the expected owner and no group,
    other-user or effective-user write permission.
    """
    try:
        resolved_path = Path(path).expanduser().resolve(strict=True)
        resolved_boundary = Path(boundary).expanduser().resolve(strict=True)
    except OSError as exc:
        raise CapabilityExecutionError(
            f"Cannot resolve {label} directory chain: {exc}"
        ) from exc
    if resolved_path != resolved_boundary and resolved_boundary not in resolved_path.parents:
        raise CapabilityExecutionError(
            f"{label} is outside its trusted path boundary: {resolved_path}"
        )
    current = resolved_path if resolved_path.is_dir() else resolved_path.parent
    while True:
        try:
            metadata = current.stat()
        except OSError as exc:
            raise CapabilityExecutionError(
                f"Cannot inspect {label} directory {current}: {exc}"
            ) from exc
        if (
            not stat.S_ISDIR(metadata.st_mode)
            or metadata.st_uid != owner_uid
            or metadata.st_mode & 0o022
            or os.access(current, os.W_OK)
        ):
            raise CapabilityExecutionError(
                f"{label} directory chain is not owned by uid {owner_uid} and immutable: {current}"
            )
        if current == resolved_boundary:
            break
        current = current.parent


class ProductionReadinessApproval(BaseModel):
    """Cryptographically signed independent review approval for one exact revision."""
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    reviewer: Literal["claude"]
    decision: Literal["production_ready"]
    reviewed_commit_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    review_reference: str = Field(min_length=1, max_length=2048)
    reviewed_at: str = Field(min_length=1, max_length=64)
    signature_algorithm: Literal["ed25519"]
    signature: str = Field(min_length=80, max_length=128)


def canonical_approval_payload(approval: ProductionReadinessApproval | dict[str, Any]) -> bytes:
    """Return the exact canonical bytes that the trusted reviewer must sign."""
    attestation = (
        approval if isinstance(approval, ProductionReadinessApproval)
        else ProductionReadinessApproval.model_validate(approval)
    )
    payload = {
        "reviewer": attestation.reviewer,
        "decision": attestation.decision,
        "reviewed_commit_sha": attestation.reviewed_commit_sha,
        "review_reference": attestation.review_reference,
        "reviewed_at": attestation.reviewed_at,
        "signature_algorithm": attestation.signature_algorithm,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def get_repository_state(repo_root: str | Path | None = None) -> tuple[str, str]:
    """Read HEAD and worktree state from the checkout containing this code.

    A caller-supplied path is only an assertion: it must resolve to the source
    checkout containing this module. Git repository redirection environment
    variables are removed so the caller cannot point Git at another repository.
    """
    runtime_repository = Path(__file__).resolve().parents[2]
    if repo_root is not None:
        requested_repository = Path(repo_root).expanduser().resolve()
        if requested_repository != runtime_repository:
            raise CapabilityExecutionError(
                "Requested repository root does not match the checkout containing the executing GenosX code."
            )
    repository = runtime_repository
    git_executable = Path("/usr/bin/git")
    if not git_executable.is_file() or not os.access(git_executable, os.X_OK):
        raise CapabilityExecutionError("Trusted Git executable /usr/bin/git is unavailable.")
    git_env = {
        key: value for key, value in os.environ.items()
        if not key.startswith("GIT_")
    }
    git_env["GIT_CONFIG_NOSYSTEM"] = "1"
    git_env["GIT_CONFIG_GLOBAL"] = os.devnull
    try:
        top = subprocess.run(
            [str(git_executable), "rev-parse", "--show-toplevel"], cwd=repository,
            env=git_env, text=True, capture_output=True, check=False,
        )
        if top.returncode != 0:
            raise CapabilityExecutionError("Cannot determine the running GenosX repository root.")
        actual_repository = Path(top.stdout.strip()).resolve()
        if actual_repository != runtime_repository:
            raise CapabilityExecutionError(
                "Git repository root differs from the checkout containing the executing GenosX code."
            )
        head = subprocess.run(
            [str(git_executable), "rev-parse", "HEAD"], cwd=actual_repository,
            env=git_env, text=True, capture_output=True, check=False,
        )
        if head.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", head.stdout.strip()):
            raise CapabilityExecutionError("Cannot determine the running GenosX commit SHA.")
        status = subprocess.run(
            [
                str(git_executable), "-c", "core.fsmonitor=false",
                "-c", "core.untrackedCache=false",
                "-c", f"core.excludesFile={os.devnull}",
                "status", "--porcelain=v1", "--untracked-files=all",
            ],
            cwd=actual_repository, env=git_env,
            text=True, capture_output=True, check=False,
        )
        if status.returncode != 0:
            raise CapabilityExecutionError("Cannot verify that the GenosX working tree is clean.")
        return head.stdout.strip(), status.stdout
    except OSError as exc:
        raise CapabilityExecutionError(f"Cannot inspect the running GenosX checkout: {exc}") from exc


def _resolve_production_import_roots(
    entries: list[str] | tuple[str, ...],
    *,
    owner_uid: int = 0,
    boundary: str | Path = "/",
) -> list[Path]:
    """Validate deployment-controlled sys.path roots.

    CPython normally includes a versioned stdlib zip path even when that archive
    is absent. An absent *.zip entry is inert and may be ignored only when its
    parent directory is itself immutable; any existing import root must be an
    immutable root-owned directory or zip archive.
    """
    roots: list[Path] = []
    for entry in entries:
        if not entry:
            raise CapabilityExecutionError(
                "Production sys.path must not contain an empty/current-directory entry."
            )
        candidate = Path(entry).expanduser()
        if not candidate.is_absolute():
            raise CapabilityExecutionError(
                f"Production sys.path entry must be absolute: {entry!r}"
            )
        try:
            resolved = candidate.resolve(strict=True)
        except FileNotFoundError:
            if candidate.suffix.lower() == ".zip" and candidate.parent.is_dir():
                _assert_immutable_directory_chain(
                    candidate.parent, boundary=boundary, owner_uid=owner_uid,
                    label=f"Absent stdlib zip parent {entry!r}",
                )
                continue
            raise CapabilityExecutionError(
                f"Production import path does not exist: {entry!r}"
            )
        except OSError as exc:
            raise CapabilityExecutionError(
                f"Cannot verify production import path {entry!r}: {exc}"
            ) from exc

        if resolved.is_dir():
            _assert_immutable_directory_chain(
                resolved, boundary=boundary, owner_uid=owner_uid,
                label=f"Production import path {entry!r}",
            )
        elif resolved.is_file() and resolved.suffix.lower() == ".zip":
            metadata = resolved.stat()
            if (
                metadata.st_uid != owner_uid
                or metadata.st_mode & 0o022
                or os.access(resolved, os.W_OK)
            ):
                raise CapabilityExecutionError(
                    f"Production zip import archive must be owned by uid {owner_uid} and immutable: {resolved}"
                )
            _assert_immutable_directory_chain(
                resolved, boundary=boundary, owner_uid=owner_uid,
                label=f"Production zip import archive {entry!r}",
            )
        else:
            raise CapabilityExecutionError(
                f"Production import path must be a directory or a zip archive: {resolved}"
            )
        roots.append(resolved)
    return roots


def verify_runtime_code_integrity(
    repo_root: str | Path | None = None,
    *,
    require_immutable_runtime: bool = True,
    validate_loaded_packages: bool = True,
) -> dict[str, Any]:
    """Bind loaded GenosX Python code to the exact committed source tree.

    Git status alone is insufficient: skip-worktree entries, ignored modules,
    alternate import paths and bytecode caches can hide executable changes.
    Production additionally requires a read-only checkout and an isolated
    interpreter launched with -I -S -B and an empty external pycache prefix.
    """
    repository = (
        Path(repo_root).expanduser().resolve()
        if repo_root is not None else Path(__file__).resolve().parents[2]
    )
    if not (repository / ".git").exists():
        raise CapabilityExecutionError("Runtime integrity check requires a Git checkout.")

    if require_immutable_runtime:
        flags = sys.flags
        if not (flags.isolated and flags.no_site and flags.dont_write_bytecode):
            raise CapabilityExecutionError(
                "Production Python must run isolated with -I -S -B; site loading and bytecode writes must be disabled."
            )
        if sys.modules.get("sitecustomize") is not None or sys.modules.get("usercustomize") is not None:
            raise CapabilityExecutionError(
                "Production Python must not load sitecustomize or usercustomize."
            )
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            raise CapabilityExecutionError(
                "Production generation must run as an unprivileged user, not root."
            )
        cache_prefix = getattr(sys, "pycache_prefix", None)
        if not cache_prefix:
            raise CapabilityExecutionError(
                "Production Python requires an explicit external, empty -X pycache_prefix."
            )
        cache_root = Path(cache_prefix).expanduser().resolve()
        if cache_root == repository or repository in cache_root.parents:
            raise CapabilityExecutionError(
                "Python bytecode cache must be outside the GenosX checkout."
            )
        _assert_immutable_directory_chain(
            cache_root, boundary="/", label="External Python bytecode cache"
        )
        try:
            if any(cache_root.iterdir()):
                raise CapabilityExecutionError(
                    "External Python bytecode cache must be empty so no unverified bytecode can execute."
                )
        except OSError as exc:
            raise CapabilityExecutionError(
                f"Cannot verify external Python bytecode cache: {exc}"
            ) from exc
        _assert_immutable_directory_chain(
            repository, boundary="/", label="Production GenosX checkout"
        )
        git_path = repository / ".git"
        if git_path.is_file():
            if git_path.stat().st_uid != 0 or git_path.stat().st_mode & 0o022 or os.access(git_path, os.W_OK):
                raise CapabilityExecutionError("Production Git metadata pointer must be root-owned and read-only.")
            marker = git_path.read_text(encoding="utf-8").strip()
            if not marker.startswith("gitdir: "):
                raise CapabilityExecutionError("Production .git file has an invalid gitdir pointer.")
            git_directory = (repository / marker[7:]).resolve()
        else:
            git_directory = git_path.resolve()
        if not git_directory.is_dir():
            raise CapabilityExecutionError("Production Git metadata directory is missing.")
        _assert_immutable_directory_chain(
            git_directory, boundary="/", label="Production Git metadata"
        )
        for directory, subdirectories, filenames in os.walk(git_directory):
            directory_path = Path(directory)
            metadata = directory_path.stat()
            if metadata.st_uid != 0 or metadata.st_mode & 0o022 or os.access(directory_path, os.W_OK):
                raise CapabilityExecutionError(
                    f"Production Git metadata directory must be root-owned and read-only: {directory_path}"
                )
            for filename in filenames:
                file_path = directory_path / filename
                try:
                    file_metadata = file_path.lstat()
                except OSError as exc:
                    raise CapabilityExecutionError(f"Cannot inspect Git metadata file {file_path}: {exc}") from exc
                if file_metadata.st_uid != 0 or file_metadata.st_mode & 0o022 or os.access(file_path, os.W_OK):
                    raise CapabilityExecutionError(
                        f"Production Git metadata file must be root-owned and read-only: {file_path}"
                    )

    protected_import_roots: list[Path] = []
    if require_immutable_runtime:
        # Under -I -S the application must add only deployment-controlled paths.
        # Reject relative/CWD entries and user-writable roots before importing
        # adapters or third-party modules. A missing stdlib zip entry is inert;
        # existing archives are verified just like other import roots.
        protected_import_roots = _resolve_production_import_roots(
            sys.path, owner_uid=0, boundary="/"
        )

        verified_external_modules = 0
        for name, module in tuple(sys.modules.items()):
            module_file = getattr(module, "__file__", None)
            if module_file:
                spec = getattr(module, "__spec__", None)
                loader = getattr(spec, "loader", None)
                archive_value = getattr(loader, "archive", None)
                if archive_value:
                    archive_path = Path(archive_value).expanduser().resolve(strict=True)
                    if archive_path not in protected_import_roots or not str(module_file).startswith(str(archive_path) + os.sep):
                        raise CapabilityExecutionError(
                            f"Imported module {name} has an unprotected zip-archive origin: {module_file}"
                        )
                    archive_metadata = archive_path.stat()
                    if (
                        not stat.S_ISREG(archive_metadata.st_mode)
                        or archive_metadata.st_uid != 0
                        or archive_metadata.st_mode & 0o022
                        or os.access(archive_path, os.W_OK)
                    ):
                        raise CapabilityExecutionError(
                            f"Imported module {name} came from a mutable zip archive: {archive_path}"
                        )
                    _assert_immutable_directory_chain(
                        archive_path, boundary="/",
                        label=f"Imported module {name} zip archive"
                    )
                else:
                    resolved_file = Path(module_file).expanduser().resolve()
                    try:
                        file_metadata = resolved_file.stat()
                    except OSError as exc:
                        raise CapabilityExecutionError(
                            f"Cannot verify imported module {name} at {resolved_file}: {exc}"
                        ) from exc
                    if not stat.S_ISREG(file_metadata.st_mode):
                        raise CapabilityExecutionError(
                            f"Imported module {name} is not a regular file: {resolved_file}"
                        )
                    if not any(
                        root == resolved_file.parent or root in resolved_file.parents
                        for root in protected_import_roots
                    ):
                        raise CapabilityExecutionError(
                            f"Imported module {name} is outside protected production import paths: {resolved_file}"
                        )
                    if (
                        file_metadata.st_uid != 0
                        or file_metadata.st_mode & 0o022
                        or os.access(resolved_file, os.W_OK)
                    ):
                        raise CapabilityExecutionError(
                            f"Imported module {name} is not root-owned and immutable: {resolved_file}"
                        )
                    protected_root = next(
                        root for root in protected_import_roots
                        if root == resolved_file.parent or root in resolved_file.parents
                    )
                    _assert_immutable_directory_chain(
                        resolved_file, boundary=protected_root,
                        label=f"Imported module {name}"
                    )

                    # -B prevents writes but does not prevent Python reading an
                    # existing cache. Verify any bytecode file selected for this
                    # import, including its parent directory chain.
                    cached_value = getattr(module, "__cached__", None)
                    if cached_value:
                        cached_path = Path(cached_value).expanduser()
                        if cached_path.exists():
                            resolved_cache = cached_path.resolve(strict=True)
                            cache_metadata = resolved_cache.stat()
                            if (
                                not stat.S_ISREG(cache_metadata.st_mode)
                                or cache_metadata.st_uid != 0
                                or cache_metadata.st_mode & 0o022
                                or os.access(resolved_cache, os.W_OK)
                            ):
                                raise CapabilityExecutionError(
                                    f"Imported module {name} has mutable bytecode cache: {resolved_cache}"
                                )
                            _assert_immutable_directory_chain(
                                resolved_cache, boundary=protected_root,
                                label=f"Imported module {name} bytecode cache"
                            )
                verified_external_modules += 1
            else:
                spec = getattr(module, "__spec__", None)
                origin = getattr(spec, "origin", None)
                locations = getattr(spec, "submodule_search_locations", None)
                if origin not in (None, "built-in", "frozen"):
                    raise CapabilityExecutionError(
                        f"Imported module {name} has an unverifiable origin: {origin!r}"
                    )
                if locations:
                    for location in locations:
                        resolved_location = Path(location).expanduser().resolve()
                        if not any(
                            root == resolved_location or root in resolved_location.parents
                            for root in protected_import_roots
                        ):
                            raise CapabilityExecutionError(
                                f"Namespace package {name} has an unprotected search path: {resolved_location}"
                            )

    executable_digest: str | None = None
    if require_immutable_runtime:
        try:
            executable_path = Path(sys.executable).expanduser().resolve(strict=True)
            executable_metadata = executable_path.stat()
            if (
                not stat.S_ISREG(executable_metadata.st_mode)
                or executable_metadata.st_uid != 0
                or executable_metadata.st_mode & 0o022
                or os.access(executable_path, os.W_OK)
            ):
                raise CapabilityExecutionError(
                    f"Production Python executable must be root-owned and immutable: {executable_path}"
                )
            _assert_immutable_directory_chain(
                executable_path, boundary="/", label="Production Python executable"
            )
            executable_digest = hashlib.sha256(executable_path.read_bytes()).hexdigest()
        except OSError as exc:
            raise CapabilityExecutionError(
                f"Cannot verify production Python executable {executable_path}: {exc}"
            ) from exc

    git_executable = Path("/usr/bin/git")
    if not git_executable.is_file() or not os.access(git_executable, os.X_OK):
        raise CapabilityExecutionError("Trusted Git executable /usr/bin/git is unavailable.")
    if require_immutable_runtime:
        git_resolved = git_executable.resolve(strict=True)
        git_metadata = git_resolved.stat()
        if (
            git_metadata.st_uid != 0
            or git_metadata.st_mode & 0o022
            or os.access(git_resolved, os.W_OK)
        ):
            raise CapabilityExecutionError(
                "Production Git executable must be root-owned and immutable."
            )
        _assert_immutable_directory_chain(
            git_resolved, boundary="/", label="Production Git executable"
        )
    git_env = {
        key: value for key, value in os.environ.items()
        if not key.startswith("GIT_")
    }
    git_env["GIT_CONFIG_NOSYSTEM"] = "1"
    git_env["GIT_CONFIG_GLOBAL"] = os.devnull
    try:
        listing = subprocess.run(
            [str(git_executable), "ls-tree", "-rz", "--full-tree", "HEAD"],
            cwd=repository, env=git_env, capture_output=True, check=False,
        )
    except OSError as exc:
        raise CapabilityExecutionError(f"Cannot enumerate committed source files: {exc}") from exc
    if listing.returncode != 0:
        raise CapabilityExecutionError("Cannot enumerate Python source files in the reviewed commit.")

    tracked_python: set[str] = set()
    digest_rows: list[str] = []
    for entry in listing.stdout.split(b"\0"):
        if not entry:
            continue
        try:
            metadata, raw_path = entry.split(b"\t", 1)
            mode, object_type, expected_blob = metadata.decode("ascii").split()
            relative = os.fsdecode(raw_path)
        except (ValueError, UnicodeDecodeError) as exc:
            raise CapabilityExecutionError("Malformed Git tree entry during runtime integrity check.") from exc
        if object_type != "blob" or not relative.endswith(".py"):
            continue
        tracked_python.add(relative)
        if mode == "120000":
            raise CapabilityExecutionError(
                f"Committed Python source must not be a symbolic link: {relative}"
            )
        source_path = repository / relative
        try:
            resolved = source_path.resolve(strict=True)
            if repository not in resolved.parents:
                raise CapabilityExecutionError(
                    f"Committed Python source escapes the checkout: {relative}"
                )
            descriptor = os.open(resolved, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            with os.fdopen(descriptor, "rb") as stream:
                metadata_stat = os.fstat(stream.fileno())
                if not stat.S_ISREG(metadata_stat.st_mode):
                    raise CapabilityExecutionError(
                        f"Committed Python source is not a regular file: {relative}"
                    )
                if require_immutable_runtime and (
                    metadata_stat.st_uid != 0 or metadata_stat.st_mode & 0o022
                    or os.access(resolved, os.W_OK)
                ):
                    raise CapabilityExecutionError(
                        f"Production Python source must be root-owned and read-only: {relative}"
                    )
                if require_immutable_runtime:
                    _assert_immutable_directory_chain(
                        resolved, boundary=repository,
                        label=f"Production Python source {relative}"
                    )
                source_bytes = stream.read()
        except CapabilityExecutionError:
            raise
        except OSError as exc:
            raise CapabilityExecutionError(
                f"Cannot read committed Python source {relative}: {exc}"
            ) from exc
        actual_blob = hashlib.sha1(
            b"blob " + str(len(source_bytes)).encode("ascii") + b"\0" + source_bytes
        ).hexdigest()
        if actual_blob != expected_blob:
            raise CapabilityExecutionError(
                f"Executable Python source differs from reviewed HEAD despite Git status: {relative}"
            )
        digest_rows.append(f"{relative} {actual_blob}")

    if require_immutable_runtime:
        # No bytecode is trusted, including tracked bytecode committed alongside
        # source. -B stops writes but Python may still read existing .pyc files.
        for relative in tracked_python:
            source_file = repository / relative
            if any(part == "__pycache__" for part in source_file.parts):
                raise CapabilityExecutionError(
                    f"Committed bytecode cache is forbidden in production source: {relative}"
                )
        for cache_dir in repository.rglob("__pycache__"):
            if cache_dir.is_dir():
                raise CapabilityExecutionError(
                    f"Bytecode cache directory is forbidden in production source: {cache_dir}"
                )
        for bytecode_file in repository.rglob("*.pyc"):
            if bytecode_file.is_file():
                raise CapabilityExecutionError(
                    f"Python bytecode is forbidden in production source: {bytecode_file}"
                )

    # An ignored or .git/info/exclude-hidden Python file anywhere in the
    # checkout can shadow an imported package when the repository is on sys.path.
    for candidate in repository.rglob("*.py"):
        if ".git" in candidate.parts or "__pycache__" in candidate.parts:
            continue
        relative = candidate.relative_to(repository).as_posix()
        if relative not in tracked_python:
            raise CapabilityExecutionError(
                f"Untracked Python source is present in the GenosX checkout: {relative}"
            )

    if validate_loaded_packages:
        project_packages = ("genosx_core", "module0_registry", "module1_world_engine")
        loaded_project_modules = [
            (name, module)
            for name, module in tuple(sys.modules.items())
            if any(name == package or name.startswith(package + ".") for package in project_packages)
        ]
        # Check source origins before bytecode-cache policy so an injected
        # foreign package is reported directly rather than being masked by an
        # unrelated already-loaded module's checkout cache.
        for name, module in loaded_project_modules:
            module_file = getattr(module, "__file__", None)
            if not module_file:
                raise CapabilityExecutionError(
                    f"GenosX package {name} has no verifiable source-file origin."
                )
            resolved_module = Path(module_file).expanduser().resolve()
            if repository not in resolved_module.parents or resolved_module.suffix != ".py":
                raise CapabilityExecutionError(
                    f"GenosX package {name} was imported from outside the reviewed checkout: {resolved_module}"
                )
        for name, module in loaded_project_modules:
            cached_file = getattr(module, "__cached__", None)
            if cached_file:
                resolved_cache = Path(cached_file).expanduser().resolve()
                if repository == resolved_cache or repository in resolved_cache.parents:
                    raise CapabilityExecutionError(
                        f"GenosX package {name} loaded or selected bytecode inside the checkout."
                    )

    digest_rows.sort()
    source_manifest_sha256 = hashlib.sha256(
        "\n".join(digest_rows).encode("utf-8")
    ).hexdigest()
    return {
        "tracked_python_source_count": len(digest_rows),
        "source_manifest_sha256": source_manifest_sha256,
        "loaded_project_packages_bound_to_checkout": True,
        "immutable_runtime_required": require_immutable_runtime,
        "protected_import_paths": [str(path) for path in protected_import_roots],
        "protected_loaded_module_count": (
            verified_external_modules if require_immutable_runtime else 0
        ),
        "python_executable_sha256": (
            executable_digest if require_immutable_runtime else None
        ),
        "isolated_python_verified": bool(
            require_immutable_runtime
            and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
        ),
    }


def load_trusted_approval_public_key(*, repo_root: str | Path | None = None) -> bytes:
    """Load the one deployment-pinned Ed25519 key from its fixed root-owned path.

    The key file and all parent directories must be root-owned and not writable
    by group or other users. The path is fixed in DEFAULT_EV02_APPROVAL_PUBLIC_KEY_FILE;
    neither request data nor process environment can select a different trust root.
    """
    # This trust root is pinned in code and provisioned by the system administrator.
    # Neither request data nor the caller's process environment can select a key.
    path = DEFAULT_EV02_APPROVAL_PUBLIC_KEY_FILE
    if not path.is_absolute():
        raise CapabilityExecutionError("Trusted EV-02 approval key path must be absolute.")
    repository = (
        Path(repo_root).resolve()
        if repo_root is not None else Path(__file__).resolve().parents[2]
    )
    try:
        resolved_path = path.resolve(strict=True)
    except OSError as exc:
        raise CapabilityExecutionError(
            f"Cannot resolve deployment-trusted EV-02 approval key path: {exc}"
        ) from exc
    if resolved_path == repository or repository in resolved_path.parents:
        raise CapabilityExecutionError(
            "Trusted EV-02 approval key must be stored outside the GenosX repository."
        )
    for directory in resolved_path.parents:
        try:
            directory_metadata = directory.stat()
        except OSError as exc:
            raise CapabilityExecutionError(
                f"Cannot verify trusted EV-02 approval key directory {directory}: {exc}"
            ) from exc
        if not stat.S_ISDIR(directory_metadata.st_mode):
            raise CapabilityExecutionError(
                f"Trusted EV-02 approval key parent {directory} is not a directory."
            )
        if directory_metadata.st_uid != 0:
            raise CapabilityExecutionError(
                f"Trusted EV-02 approval key parent {directory} must be owned by root."
            )
        if directory_metadata.st_mode & 0o022:
            raise CapabilityExecutionError(
                f"Trusted EV-02 approval key parent {directory} must not be group/world writable."
            )
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(resolved_path, flags)
        with os.fdopen(descriptor, "rb") as stream:
            metadata = os.fstat(stream.fileno())
            if not stat.S_ISREG(metadata.st_mode):
                raise CapabilityExecutionError(
                    "Trusted EV-02 approval key must be a regular file."
                )
            if metadata.st_uid != 0:
                raise CapabilityExecutionError(
                    "Trusted EV-02 approval key file must be owned by root."
                )
            if metadata.st_mode & 0o022:
                raise CapabilityExecutionError(
                    "Trusted EV-02 approval key file must not be group/world writable."
                )
            encoded = stream.read(4097)
            if len(encoded) > 4096:
                raise CapabilityExecutionError(
                    "Trusted EV-02 approval key file is unexpectedly large."
                )
    except CapabilityExecutionError:
        raise
    except OSError as exc:
        raise CapabilityExecutionError(
            f"Cannot read deployment-trusted EV-02 approval key file: {exc}"
        ) from exc
    try:
        key_bytes = base64.b64decode(encoded.strip(), validate=True)
        if len(key_bytes) != 32:
            raise ValueError("key must decode to exactly 32 bytes")
    except (ValueError, TypeError) as exc:
        raise CapabilityExecutionError(
            f"Trusted EV-02 approval key file contains invalid base64 key data: {exc}"
        ) from exc
    return key_bytes


def verify_production_readiness_approval(
    approval: ProductionReadinessApproval | dict[str, Any] | None,
    expected_commit_sha: str | None = None,
    *,
    repo_root: str | Path | None = None,
) -> dict[str, Any]:
    """Verify a signed review, clean checkout and actual HEAD against a root-owned trust anchor.

    The public key comes from a root-owned, non-group/world-writable file outside
    the repository (default /etc/genosx/ev02-approval.pub). Only the private key
    holder can produce an approval signature; application callers cannot replace
    the trust anchor through request data or an environment-supplied key value.
    """
    if approval is None:
        raise CapabilityExecutionError(
            "Claude production-readiness approval is required for this capability."
        )
    try:
        attestation = (
            approval if isinstance(approval, ProductionReadinessApproval)
            else ProductionReadinessApproval.model_validate(approval)
        )
        reviewed_at = datetime.fromisoformat(attestation.reviewed_at.replace("Z", "+00:00"))
        if reviewed_at.tzinfo is None:
            raise ValueError("reviewed_at must include a timezone")
        signature = base64.b64decode(attestation.signature, validate=True)
        if len(signature) != 64:
            raise ValueError("Ed25519 signature must be 64 bytes")
    except (ValidationError, ValueError, TypeError) as exc:
        raise CapabilityExecutionError(f"Invalid production-readiness approval: {exc}") from exc

    running_sha, worktree_changes = get_repository_state(repo_root)
    if worktree_changes:
        raise CapabilityExecutionError(
            "Production execution is blocked because the running GenosX working tree is dirty."
        )
    if attestation.reviewed_commit_sha != running_sha:
        raise CapabilityExecutionError(
            "Review approval commit does not match the actual running GenosX HEAD."
        )

    runtime_integrity = verify_runtime_code_integrity(repo_root)
    public_key_bytes = load_trusted_approval_public_key(repo_root=repo_root)
    try:
        public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
    except ValueError as exc:
        raise CapabilityExecutionError(
            "Trusted EV-02 approval public key is invalid."
        ) from exc
    if expected_commit_sha is not None:
        if not re.fullmatch(r"[0-9a-f]{40}", expected_commit_sha):
            raise CapabilityExecutionError("expected_commit_sha must be a full 40-character commit SHA.")
        if expected_commit_sha != running_sha:
            raise CapabilityExecutionError(
                "Caller-supplied expected commit SHA does not match the actual running GenosX HEAD."
            )
    try:
        public_key.verify(signature, canonical_approval_payload(attestation))
    except InvalidSignature as exc:
        raise CapabilityExecutionError(
            "Production-readiness approval signature is invalid or has been altered."
        ) from exc

    return {
        "reviewer": attestation.reviewer,
        "decision": attestation.decision,
        "reviewed_commit_sha": attestation.reviewed_commit_sha,
        "review_reference": attestation.review_reference,
        "reviewed_at": attestation.reviewed_at,
        "signature_algorithm": attestation.signature_algorithm,
        "signature": attestation.signature,
        "public_key_sha256": hashlib.sha256(public_key_bytes).hexdigest(),
        "running_commit_sha": running_sha,
        "working_tree_clean": True,
        "runtime_code_integrity": runtime_integrity,
        "signature_verified": True,
    }


class CapabilityExecutor:
    """Execute registered adapters through the stable inputs/context protocol."""
    def __init__(self, registry: CapabilityRegistry):
        self.registry = registry

    def validate_production_approval(
        self, approval: dict[str, Any] | None, expected_commit_sha: str | None = None
    ) -> dict[str, Any]:
        return verify_production_readiness_approval(approval, expected_commit_sha)

    def execute(self, capability_id: str, inputs: dict[str, Any], *,
                context: dict[str, Any] | None = None,
                version: str | None = None,
                approval: dict[str, Any] | None = None,
                expected_commit_sha: str | None = None) -> dict[str, Any]:
        row = self.registry.resolve(capability_id, version)
        cap = row[2]
        execution_context = dict(context or {})
        production_review = None
        if cap.execution_gate == "external_production_review":
            try:
                production_review = self.validate_production_approval(
                    approval, expected_commit_sha
                )
            except CapabilityExecutionError:
                raise
            execution_context["production_approval"] = (
                approval.model_dump(mode="json") if isinstance(approval, ProductionReadinessApproval)
                else dict(approval or {})
            )
            execution_context["production_review"] = production_review

        self.registry.validate_payload(capability_id, "inputs", inputs, version)
        module_name, attribute = cap.implementation.split(":", 1)
        try:
            module = importlib.import_module(module_name)
            adapter = getattr(module, attribute)
            if not callable(adapter):
                raise TypeError(f"Registered adapter is not callable: {module_name}:{attribute}")
            outputs = adapter(inputs=inputs, context=execution_context)
            if not isinstance(outputs, dict):
                raise TypeError("Capability adapters must return an object keyed by output port")
            for port in cap.outputs:
                if port.name in outputs and port.contract.kind == "json_schema":
                    json.dumps(outputs[port.name], allow_nan=False)
            self.registry.validate_payload(capability_id, "outputs", outputs, version)
            return outputs
        except Exception as exc:
            if isinstance(exc, CapabilityExecutionError):
                raise
            raise CapabilityExecutionError(f"{capability_id} execution failed: {exc}") from exc
