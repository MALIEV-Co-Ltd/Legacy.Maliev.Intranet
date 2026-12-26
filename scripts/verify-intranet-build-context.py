"""Hosted-only admission of this repository's actual Docker context and images.

No publication, provider access, application requests or live data. Offline archive
controls test the verifier, not consumer acceptance. All Docker evidence is derived
from an exact committed scratch checkout with synthetic private-boundary sentinels.
"""
import argparse
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import re
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid

DOCKERFILES = ("Legacy.Maliev.Intranet/Dockerfile", "Legacy.Maliev.Intranet.Bff/Dockerfile")
LOCKS = (
    "build/nuget-locks/Legacy.Maliev.ServiceDefaults/packages.lock.json",
    "build/nuget-locks/Legacy.Maliev.CompatibilityContracts/packages.lock.json",
)
DEPENDENCY_REFS = (
    "abfd1a32cd6b4e96cd7657eb662d90f0d3dd9de0",
    "fe17b8cea8ace3eef5434f8b29c9038f5c975613",
)
FORBIDDEN = tuple(
    prefix + suffix for prefix in ("", "nested/") for suffix in (
        ".git/admission-sentinel", ".worktrees/admission-sentinel",
        ".codex/admission-sentinel", ".codex-staging-admission/admission-sentinel",
        ".superpowers/admission-sentinel", ".agents/admission-sentinel",
        ".qwen/admission-sentinel", "logs/admission.log", "archive/admission.bak",
        "archive/admission.backup", "bin/admission.dll", "obj/admission.cache",
        "TestResults/admission.txt", "node_modules/admission.js",
    )
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


# From Docker's signed stable/binary-amd64/Packages (Jammy, 16 December 2026).
# The disposable VM already supplies its matching engine, slirp4netns and uidmap.
# Extract two executable files only. No installation, package scripts or host changes.
ENGINE_VERSION = "5:28.0.4-1~ubuntu.22.04~jammy"
EXTRAS = ("https://download.docker.com/linux/ubuntu/dists/jammy/pool/stable/amd64/"
          "docker-ce-rootless-extras_28.0.4-1~ubuntu.22.04~jammy_amd64.deb")
EXTRAS_SHA256 = "58851cc39274c8528b898c80789a93b230343e87994d4acfe02feee42d4b2252"
EXECUTABLES = {
    "dockerd-rootless.sh": "5a4fcf228be8e5d2fd6c0676c858372a2afb95144675d02f215301272c344f65",
    "rootlesskit": "f967cf8587454a60f0a6fcfbf48b935dbfcf31baefc0ab60c41792d54d92a91e",
}


def reviewed_tools(payload):
    found = {}
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:") as archive:
        for entry in archive:
            name = entry.name.removeprefix("./usr/bin/")
            if name not in EXECUTABLES:
                continue
            if (entry.name != "./usr/bin/" + name or name in found or not entry.isfile()
                    or not 0 < entry.size < 16 * 1024 * 1024):
                raise ValueError("unreviewed_rootless_entry")
            data = archive.extractfile(entry).read()
            if digest(data) != EXECUTABLES[name]:
                raise ValueError("rootless_executable_mismatch")
            found[name] = data
    if found.keys() != EXECUTABLES.keys():
        raise ValueError("missing_rootless_executable")
    return found


def verify_archive(stream, required, forbidden):
    found = {}
    with tarfile.open(fileobj=stream, mode="r:*") as archive:
        for entry in archive:
            path = PurePosixPath(entry.name)
            if path.is_absolute() or ".." in path.parts or "\\" in entry.name:
                raise ValueError("unsafe_archive_path")
            name = path.as_posix()
            if not name.startswith("context/"):
                continue
            name = name.removeprefix("context/")
            if name in forbidden:
                raise ValueError("forbidden_context_input")
            if name in required:
                if name in found or not entry.isfile() or entry.size > 128 * 1024 * 1024:
                    raise ValueError("invalid_required_context_input")
                found[name] = digest(archive.extractfile(entry).read())
    if found != required:
        raise ValueError("required_context_bytes_mismatch")
    return found


def verify_build_output(output):
    if re.search(r"\b(?:warning|error)\s+[A-Z]+\d+\b", output, re.I):
        raise ValueError("compiler_diagnostic")
    if re.search(r"\b[1-9]\d*\s+(?:Warning|Error)\(s\)", output):
        raise ValueError("nonzero_build_diagnostics")


def native(arguments, timeout=1800, env=None, stdout_only=False):
    # Reap the CLI and any buildx subprocess on timeout or cancellation.
    with tempfile.TemporaryFile() as log:
        child = subprocess.Popen(arguments, env=env, stdout=log, start_new_session=True,
                                 stdin=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL if stdout_only else subprocess.STDOUT)
        try:
            code = child.wait(timeout=timeout)
        except BaseException:
            if child.poll() is None:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait(timeout=5)
            raise
        if log.tell() > 64 * 1024 * 1024:
            raise ValueError("native_output_bound_exceeded")
        log.seek(0)
        return code, log.read()


def require_native(arguments):
    code, output = native(arguments, stdout_only=True)
    if code:
        raise ValueError("native_command_failed")
    return output


def assert_reject(action, expected):
    try:
        action()
    except ValueError as failure:
        if str(failure) == expected:
            return
        raise
    raise ValueError("negative_control_not_rejected")


def retain_lock_negative(output, code, dockerfile, index, evidence, context):
    if code == 0 or b"NU1004" not in output:
        raise ValueError("locked_restore_negative_not_rejected")
    # Retain only the controlled lock-mismatch diagnostics, not arbitrary native
    # output. No actual credentials/private logs are introduced into this context.
    lines = [line for line in output.decode("utf-8", errors="replace").splitlines()
             if "NU1004" in line]
    if not lines or len(lines) > 80:
        raise ValueError("negative_diagnostic_bound_exceeded")
    text = "\n".join(lines).replace(str(context), "<context>")
    text = text.replace("/dependencies/", "<dependencies>/")
    text = re.sub(r"https?://\S+", "<url-redacted>", text) + "\n"
    data = text.encode("utf-8")
    if len(data) > 16384:
        raise ValueError("negative_diagnostic_bound_exceeded")
    name = "locked-restore-negative-" + str(index) + ".log"
    (evidence / name).write_bytes(data)
    return {"control": "locked-restore-rejected-image-" + str(index),
            "dockerfile": dockerfile, "dockerTarget": "build",
            "nativeExitCode": code, "requiredDiagnostic": "NU1004",
            "sanitizedDiagnosticLog": name, "sanitizedDiagnosticLogSha256": digest(data),
            "nativeOutputSha256": digest(output),
            "logScope": "NU1004 diagnostic excerpt only; not full native output"}


def write_receipt(path, value):
    temporary = path.with_suffix(".pending")
    with temporary.open("w", encoding="utf-8") as destination:
        json.dump(value, destination, indent=2, sort_keys=True)
        destination.write("\n")
        destination.flush()
        os.fsync(destination.fileno())
    os.replace(temporary, path)


def process_birth(pid):
    # Linux /proc/<pid>/stat field 22. The command in parentheses may contain spaces.
    return int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])


@contextmanager
def register_before_cancel():
    # Keep the launch-to-journal interval interruptible only after the owner PID
    # and birth token are durable. No readiness wait or build runs in this block.
    pending = []
    handlers = {kind: signal.signal(kind, lambda signum, frame: pending.append(signum))
                for kind in (signal.SIGINT, signal.SIGTERM)}
    try:
        yield
    finally:
        for kind, handler in handlers.items():
            signal.signal(kind, handler)
        if pending:
            raise KeyboardInterrupt


class DockerOwner:
    """Own one private rootless Docker daemon, including its embedded BuildKit cache.

    https://docs.docker.com/engine/security/rootless/tips/ documents direct startup.
    Never install prerequisites, use the runner daemon, prune, or publish an image.
    """

    def __init__(self, runner, evidence, identity):
        self.identity = identity
        self.owner = digest(json.dumps(identity, sort_keys=True).encode())[:20]
        self.private = runner / ("iv-" + self.owner)
        self.journal = evidence / "ownership.json"
        self.process = None
        self.cleanup_deadline = None
        self.state = {"identity": identity, "owner": self.owner, "images": {}, "containers": {},
                      "resourcesRemoved": False, "privateRootRemoved": False, "daemonStopped": False}

    def save(self):
        write_receipt(self.journal, self.state)

    def reserve(self):
        self.private.mkdir(mode=0o700)
        directory = self.private.stat()
        self.state["directory"] = [directory.st_dev, directory.st_ino, directory.st_uid]
        (self.private / "owner").write_text(self.owner, encoding="ascii")
        self.save()

    def verify_directory(self):
        directory = self.private.lstat()
        marker = self.private / "owner"
        if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid()
                or directory.st_mode & 0o077
                or self.state["directory"] != [directory.st_dev, directory.st_ino, directory.st_uid]
                or marker.is_symlink() or marker.read_text(encoding="ascii") != self.owner):
            raise ValueError("private_root_changed")

    def environment(self):
        # No inherited contexts, proxy settings, credentials, Buildx instances or hosts.
        return {"PATH": str(self.private / "bin") + ":/usr/bin:/bin:/usr/sbin:/sbin",
                "HOME": str(self.private / "home"), "XDG_RUNTIME_DIR": str(self.private / "run"),
                "DOCKER_HOST": "unix://" + str(self.private / "run/docker.sock"),
                "DOCKER_CONFIG": str(self.private / "client"), "BUILDX_CONFIG": str(self.private / "buildx"),
                "DOCKER_BUILDKIT": "1"}

    def stage_tools(self):
        self.verify_directory()
        env = self.environment()
        code, versions = native(["/usr/bin/dpkg-query", "--show", "--showformat=${Version}\n",
                                 "docker-ce", "docker-ce-cli"], timeout=15, env=env, stdout_only=True)
        if code or versions.decode().splitlines() != [ENGINE_VERSION] * 2:
            raise ValueError("unreviewed_engine_version")
        code, package = native(["/usr/bin/curl", "-q", "--fail", "--silent", "--proto", "=https",
                                "--max-time", "60", "--max-filesize", "6091998", "--retry", "2",
                                EXTRAS], timeout=200, env=env, stdout_only=True)
        if code or len(package) != 6091998 or digest(package) != EXTRAS_SHA256:
            raise ValueError("rootless_package_mismatch")
        source = self.private / "extras.deb"
        with source.open("xb") as stream:
            stream.write(package)
        code, archive = native(["/usr/bin/dpkg-deb", "--fsys-tarfile", str(source)],
                               timeout=30, env=env, stdout_only=True)
        source.unlink()
        if code:
            raise ValueError("rootless_package_unreadable")
        files = reviewed_tools(archive)
        directory = self.private / "bin"
        directory.mkdir(mode=0o700)
        for name, data in files.items():
            path = directory / name
            with path.open("xb") as stream:
                stream.write(data)
            path.chmod(0o500)
        self.state.update(enginePackage=ENGINE_VERSION, rootlessPackageSha256=EXTRAS_SHA256,
                          executableSha256=EXECUTABLES)
        self.save()

    def verify_tools(self):
        directory = self.private / "bin"
        if (directory.is_symlink() or not directory.is_dir() or directory.stat().st_uid != os.getuid()
                or directory.stat().st_mode & 0o077 or set(p.name for p in directory.iterdir()) != set(EXECUTABLES)):
            raise ValueError("rootless_bin_changed")
        for name, expected in EXECUTABLES.items():
            path = directory / name
            if (not stat.S_ISREG(path.lstat().st_mode) or path.stat().st_uid != os.getuid()
                    or stat.S_IMODE(path.stat().st_mode) != 0o500 or digest(path.read_bytes()) != expected):
                raise ValueError("rootless_tool_changed")

    def preflight(self):
        tools = ("docker", "dockerd", "dockerd-rootless.sh", "rootlesskit",
                 "newuidmap", "newgidmap", "slirp4netns")
        missing = [tool for tool in tools if not shutil.which(tool, path=self.environment()["PATH"])]
        if missing:
            self.state["missingPrerequisites"] = missing
            self.save()
            raise ValueError("rootless_tools_required")
        self.verify_tools()
        if shutil.which("docker-rootlesskit", path=self.environment()["PATH"]):
            raise ValueError("unexpected_rootless_wrapper")
        user = pwd.getpwuid(os.getuid()).pw_name
        for filename in ("/etc/subuid", "/etc/subgid"):
            ranges = [line.split(":") for line in Path(filename).read_text().splitlines()]
            if not any(len(row) == 3 and row[0] in (user, str(os.getuid())) and int(row[2]) >= 65536
                       for row in ranges):
                raise ValueError("rootless_id_range_required")

    def invoke(self, args, timeout=120):
        if self.cleanup_deadline is not None:
            timeout = min(timeout, self.cleanup_deadline - time.monotonic())
            if timeout <= 0:
                raise ValueError("cleanup_inventory_timeout")
        self.verify_directory()
        sock = self.private / "run/docker.sock"
        address = sock.lstat()
        if (not stat.S_ISSOCK(address.st_mode) or address.st_uid != os.getuid()
                or sock.resolve() != sock or self.state["socket"] != [address.st_dev, address.st_ino]
                or process_birth(self.state["pid"]) != self.state["birth"]):
            raise ValueError("private_socket_changed")
        env = self.environment()
        return native(["docker", "--host", env["DOCKER_HOST"], *args], timeout=timeout, env=env,
                      stdout_only=args[0] != "build")

    def require(self, args):
        code, output = self.invoke(args)
        if code:
            raise ValueError("private_docker_command_failed")
        return output.decode().strip()

    def engine_identity(self, output):
        engine, root, security = output.decode().strip().split("|")
        if (not re.fullmatch(r"[A-Za-z0-9:-]{8,100}", engine) or root != str(self.private / "data")
                or "name=rootless" not in json.loads(security)):
            raise ValueError("private_rootless_engine_required")
        return engine

    def check_engine(self, startup=False):
        self.verify_directory()
        if process_birth(self.state["pid"]) != self.state["birth"]:
            raise ValueError("daemon_identity_changed")
        socket = self.private / "run/docker.sock"
        if not socket.is_socket():
            return False
        if startup:
            address = socket.lstat()
            observed = [address.st_dev, address.st_ino]
            if self.state.setdefault("socket", observed) != observed:
                raise ValueError("private_socket_changed")
        try:
            code, output = self.invoke(["info", "--format", "{{.ID}}|{{.DockerRootDir}}|{{json .SecurityOptions}}"],
                                       timeout=5)
        except subprocess.TimeoutExpired:
            # The socket can appear before the engine is ready. The CLI has
            # been reaped by native(). Only the bounded startup loop may retry.
            if not startup:
                raise
            self.state["startupProbeTimeouts"] = self.state.get("startupProbeTimeouts", 0) + 1
            self.save()
            return False
        if code:
            return False
        engine = self.engine_identity(output)
        if startup:
            self.state["engineId"] = engine
            self.save()
        elif engine != self.state["engineId"]:
            raise ValueError("daemon_identity_changed")
        return True

    def launch(self):
        env = self.environment()
        self.state["launchRequested"] = True
        self.save()
        try:
            self.process = subprocess.Popen(
                ["dockerd-rootless.sh", "--host=" + env["DOCKER_HOST"],
                 "--data-root=" + str(self.private / "data"), "--exec-root=" + str(self.private / "exec"),
                 "--pidfile=" + str(self.private / "run/docker.pid")],
                env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                cwd=self.private, start_new_session=True)
        except OSError:
            self.state["launchRequested"] = False
            self.save()
            raise
        self.state.update(pid=self.process.pid, birth=process_birth(self.process.pid))
        self.save()

    def start(self):
        with register_before_cancel():
            self.reserve()
            for name in ("home", "run", "client", "buildx", "data", "exec"):
                (self.private / name).mkdir(mode=0o700)
            data = (self.private / "data").stat()
            self.state["dataDirectory"] = [data.st_dev, data.st_ino]
            self.save()
        self.stage_tools()
        self.preflight()
        with register_before_cancel():
            self.launch()
        deadline = time.monotonic() + 60
        while self.process.poll() is None and time.monotonic() < deadline:
            if self.check_engine(startup=True):
                if self.inventory("container") or self.inventory("image") or self.cache():
                    raise ValueError("private_builder_not_empty")
                self.state["emptyBuilderVerified"] = True
                self.save()
                return
            time.sleep(0.25)
        raise ValueError("private_engine_unavailable")

    def build(self, dockerfile, context, target=None, timeout=1800):
        tag = f"intranet-admission:{self.owner}-{len(self.state['images'])}"
        self.state["images"][tag] = None
        self.save()
        stage = ["--target", target] if target else []
        code, output = self.invoke(["build", "--progress=plain", "--file", str(dockerfile),
                                    *stage, "--tag", tag, str(context)], timeout=timeout)
        image = None
        if not code:
            image = self.require(["image", "inspect", tag, "--format", "{{.Id}}"])
            if not re.fullmatch("sha256:[0-9a-f]{64}", image):
                raise ValueError("invalid_image_identity")
            self.state["images"][tag] = image
            self.save()
        return code, output, image

    def create(self, image):
        name = f"intranet-probe-{self.owner}-{len(self.state['containers'])}"
        self.state["containers"][name] = None
        self.save()
        container = self.require(["create", "--name", name, image, "/not-executed"])
        if not re.fullmatch("[0-9a-f]{64}", container):
            raise ValueError("invalid_container_identity")
        self.state["containers"][name] = container
        self.save()
        return container

    def inventory(self, kind):
        if kind == "container":
            args = ["container", "ls", "--all", "--no-trunc", "--format", "{{.Names}} {{.ID}}"]
        else:
            args = ["image", "ls", "--no-trunc", "--format", "{{.Repository}}:{{.Tag}} {{.ID}}"]
        rows = {}
        for row in self.require(args).splitlines():
            name, identifier = row.split()
            prefix = "sha256:" if kind == "image" else ""
            if not re.fullmatch(prefix + "[0-9a-f]{64}", identifier) or name in rows:
                raise ValueError("invalid_resource_inventory")
            rows[name] = identifier
        return rows

    def cache(self):
        ids = self.require(["buildx", "du", "--format", "{{.ID}}"]).splitlines()
        if any(not re.fullmatch("[A-Za-z0-9:._-]{1,128}", entry) for entry in ids):
            raise ValueError("invalid_cache_inventory")
        return sorted(ids)

    def release_resources(self):
        # Inventory also covers interrupted creation between intent and ID capture.
        current = {}
        for kind in ("container", "image"):
            current[kind] = self.inventory(kind)
            planned = self.state[kind + "s"]
            if any(name not in planned or planned[name] not in (None, actual)
                   for name, actual in current[kind].items()):
                raise ValueError("unowned_resource")
            if not self.state.get("removing") and any(
                    identifier and name not in current[kind] for name, identifier in planned.items()):
                raise ValueError("owned_resource_disappeared")
            planned.update(current[kind])
        records = self.cache()
        if any(self.state["images"].values()) and not records:
            raise ValueError("missing_buildkit_inventory")
        self.state.update(cacheRecords=records, removing=True)
        self.save()
        for name, identifier in current["container"].items():
            self.require(["container", "rm", identifier])
        for tag, identifier in current["image"].items():
            # Several tags may legitimately share an image. Never force-delete an image ID.
            if self.require(["image", "inspect", tag, "--format", "{{.Id}}"]) != identifier:
                raise ValueError("image_identity_changed")
            self.require(["image", "rm", tag])
        if self.inventory("container") or self.inventory("image"):
            raise ValueError("resources_remaining")
        self.state["resourcesRemoved"] = True
        self.save()

    def stop(self):
        pid = self.state.get("pid")
        if not pid:
            if self.state.get("launchRequested"):
                raise ValueError("unverified_daemon_launch")
            return
        if type(pid) is not int or pid <= 1:
            raise ValueError("invalid_daemon_pid")
        if self.process:
            self.process.poll()
        try:
            fd = os.pidfd_open(pid)
        except ProcessLookupError:
            pass
        else:
            try:
                if (process_birth(pid) != self.state["birth"] or os.getsid(pid) != pid
                        or Path(f"/proc/{pid}/cwd").resolve() != self.private):
                    raise ValueError("daemon_identity_changed")
                signal.pidfd_send_signal(fd, signal.SIGTERM)
            finally:
                os.close(fd)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if self.process:
                self.process.poll()
            try:
                os.killpg(pid, 0)
            except ProcessLookupError:
                self.state["daemonStopped"] = True
                self.save()
                return
            time.sleep(0.1)
        raise ValueError("daemon_group_still_present")

    def remove_private_root(self):
        self.verify_directory()
        if self.state.get("launchRequested") and not self.state["daemonStopped"]:
            raise ValueError("private_engine_not_stopped")
        # The daemon writes subordinate-UID files. Use the same rootless namespace
        # for removal, scoped to this verified, fresh directory and filesystem.
        data = self.private / "data"
        if data.is_symlink() or data.is_mount():
            raise ValueError("private_data_changed")
        if "dataDirectory" in self.state:
            actual = data.lstat()
            if (not stat.S_ISDIR(actual.st_mode)
                    or [actual.st_dev, actual.st_ino] != self.state["dataDirectory"]):
                raise ValueError("private_data_changed")
        elif os.path.lexists(data):
            raise ValueError("unregistered_data_directory")
        if data.is_dir() and any(data.iterdir()):
            self.verify_tools()
            code, _ = native(["rootlesskit", "--net=none", "/bin/rm", "-rf", "--one-file-system",
                              "--", str(data)], timeout=120, env=self.environment())
            if code or os.path.lexists(data):
                raise ValueError("builder_cache_remaining")
        self.verify_directory()
        shutil.rmtree(self.private)
        if os.path.lexists(self.private):
            raise ValueError("private_root_remaining")
        self.state["privateRootRemoved"] = True
        self.save()

    def verified(self):
        return all(self.state.get(key) is True for key in (
            "emptyBuilderVerified", "resourcesRemoved", "daemonStopped", "privateRootRemoved"))

    def cleanup(self):
        if "directory" not in self.state:
            if os.path.lexists(self.private):
                raise ValueError("unowned_private_root")
            self.state["allocationSkipped"] = True
            self.save()
            return
        self.verify_directory()
        # Leave time in the independent three-minute recovery step for stopping
        # the daemon and removing its subordinate-UID data.
        self.cleanup_deadline = time.monotonic() + 30
        try:
            if self.state.get("engineId") and not self.state["resourcesRemoved"]:
                if not self.check_engine():
                    raise ValueError("private_engine_unavailable")
                self.release_resources()
        finally:
            self.stop()
            self.remove_private_root()

    def recover(self):
        record = json.loads(self.journal.read_text(encoding="utf-8"))
        if record["identity"] != self.identity or record["owner"] != self.owner:
            raise ValueError("ownership_mismatch")
        self.state = record
        if record["privateRootRemoved"] or record.get("allocationSkipped"):
            if os.path.lexists(self.private):
                raise ValueError("unexpected_private_root")
            if ((record.get("launchRequested") and not record["daemonStopped"])
                    or (record.get("engineId") and not record["resourcesRemoved"])):
                raise ValueError("incomplete_cleanup_evidence")
            return
        self.state["recoveryAttempted"] = True
        self.save()
        self.cleanup()


def admit_restore(root, owner, receipt):
    receipt["images"] = []
    for dockerfile in DOCKERFILES:
        code, output, image = owner.build(root / dockerfile, root, target="build")
        if code:
            raise ValueError("consumer_restore_failed")
        verify_build_output(output.decode("utf-8", errors="replace"))
        receipt["images"].append({"dockerfile": dockerfile, "imageId": image, "dockerTarget": "build",
                                  "dockerfileSha256": digest((root / dockerfile).read_bytes()),
                                  "nativeOutputSha256": digest(output)})


def admit_context(root, owner, receipt, evidence):
    sha = receipt["sourceRevision"]
    try:
        with tempfile.TemporaryDirectory(prefix="intranet-context-", dir=owner.private) as temporary:
            scratch = Path(temporary)
            context = scratch / "source"
            context.mkdir()
            payload = require_native(["git", "-C", str(root), "archive", "--format=tar", sha])
            with tarfile.open(fileobj=io.BytesIO(payload)) as archive:
                archive.extractall(context, filter="data")
            required = {}
            for path in context.rglob("*"):
                name = path.relative_to(context).as_posix()
                if path.is_file() and (name in LOCKS or name in ("nuget.config", "Directory.Build.props")
                        or (name.startswith("Legacy.Maliev.Intranet") and
                            ("/wwwroot/" in name or path.suffix in (".cs", ".csproj", ".razor", ".resx", ".json")))):
                    required[name] = digest(path.read_bytes())
            assets = sorted(name for name in required if "/wwwroot/" in name)
            if not assets or any(name not in required for name in LOCKS):
                raise ValueError("required_corpus_incomplete")
            for name in FORBIDDEN:
                path = context / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"SYNTHETIC-ADMISSION-SENTINEL-NOT-PRIVATE-DATA")
            dependency = ".dependencies/admission/source.cs"
            (context / dependency).parent.mkdir(parents=True)
            (context / dependency).write_bytes(b"// synthetic retained dependency source\n")
            required[dependency] = digest((context / dependency).read_bytes())
            policy = (context / ".dockerignore").read_bytes()
            receipt["ignoreSha256"] = digest(policy)
            probe = scratch / "context.Dockerfile"
            probe.write_text("FROM scratch\nCOPY . /context/\n", encoding="utf-8")

            def export():
                code, _, image = owner.build(probe, context)
                if code:
                    raise ValueError("native_command_failed")
                container = owner.create(image)
                destination = scratch / (uuid.uuid4().hex + ".tar")
                owner.require(["export", "--output", str(destination), container])
                if destination.stat().st_size > 2 * 1024 ** 3:
                    raise ValueError("context_export_bound_exceeded")
                with destination.open("rb") as stream:
                    return verify_archive(stream, required, FORBIDDEN)

            export()
            for label, rule in (("required-lock-excluded", LOCKS[0]),
                                ("required-asset-excluded", assets[0])):
                (context / ".dockerignore").write_bytes(policy + b"\n" + rule.encode() + b"\n")
                assert_reject(export, "required_context_bytes_mismatch")
                receipt["negativeControls"].append(label)
            (context / ".dockerignore").write_bytes(policy + b"\n!nested/logs/admission.log\n")
            assert_reject(export, "forbidden_context_input")
            receipt["negativeControls"].append("forbidden-admitted")
            (context / ".dockerignore").write_bytes(policy)
            lock = context / LOCKS[0]
            original_lock = lock.read_bytes()
            lock.write_bytes(original_lock + b"\n")
            assert_reject(export, "required_context_bytes_mismatch")
            receipt["negativeControls"].append("required-lock-bytes-modified")
            lock.write_bytes(original_lock)
            export()
            receipt["requiredSha256"] = required
            receipt["forbiddenSentinelCount"] = len(FORBIDDEN)
            receipt["images"] = []
            for index, dockerfile in enumerate(DOCKERFILES):
                dockerfile_bytes = (context / dockerfile).read_bytes()
                if (any(ref.encode() not in dockerfile_bytes for ref in DEPENDENCY_REFS)
                        or b"--locked-mode" not in dockerfile_bytes
                        or any(name.encode() not in dockerfile_bytes for name in LOCKS)):
                    raise ValueError("frozen_consumer_graph_mismatch")
                code, output, image = owner.build(context / dockerfile, context, timeout=2400)
                text = output.decode("utf-8", errors="replace")
                (evidence / ("image-" + str(index) + ".log")).write_text(text, encoding="utf-8")
                if code:
                    raise ValueError("consumer_image_build_failed")
                verify_build_output(text)
                receipt["images"].append({"dockerfile": dockerfile, "imageId": image,
                                          "dockerfileSha256": digest(dockerfile_bytes),
                                          "dependencyRefs": DEPENDENCY_REFS,
                                          "compilerWarnings": 0, "compilerErrors": 0})
            changed = json.loads(original_lock)
            directs = [package for framework in changed["dependencies"].values()
                       for package in framework.values() if package.get("type") == "Direct"]
            if not directs:
                raise ValueError("lock_negative_corpus_incomplete")
            directs[0]["requested"] = "[0.0.0, )"
            lock.write_text(json.dumps(changed), encoding="utf-8")
            receipt["lockedRestoreNegatives"] = []
            for index, dockerfile in enumerate(DOCKERFILES):
                code, output, _ = owner.build(context / dockerfile, context, target="build")
                negative = retain_lock_negative(output, code, dockerfile, index, evidence, context)
                receipt["lockedRestoreNegatives"].append(negative)
                receipt["negativeControls"].append(negative["control"])
    finally:
        # Keep partial control evidence if cancellation interrupts daemon cleanup.
        write_receipt(evidence / "receipt.json", receipt)


def run(root, evidence, lane="context", cleanup_only=False):
    env = os.environ
    if (env.get("GITHUB_ACTIONS") != "true" or os.name != "posix" or sys.platform != "linux"
            or env.get("RUNNER_ENVIRONMENT") != "github-hosted" or env.get("RUNNER_OS") != "Linux"
            or env.get("GITHUB_REPOSITORY") != "MALIEV-Co-Ltd/Legacy.Maliev.Intranet" or os.getuid() == 0):
        raise ValueError("hosted_linux_required")
    identity = {"run": env.get("GITHUB_RUN_ID", ""), "attempt": env.get("GITHUB_RUN_ATTEMPT", ""),
                "job": env.get("GITHUB_JOB", ""), "lane": lane, "sourceRevision": env.get("GITHUB_SHA", "")}
    expected = {"context": "context-admission", "restore": "image-restore"}
    if (identity["job"] != expected[lane] or not all(
            re.fullmatch("[1-9][0-9]*", identity[key]) for key in ("run", "attempt"))):
        raise ValueError("workflow_identity_mismatch")
    runner = Path(env["RUNNER_TEMP"])
    if (not runner.is_absolute() or runner.resolve() != runner or not runner.is_dir()
            or runner.is_relative_to(root) or evidence != runner / f"intranet-{lane}-admission-evidence"
            or evidence.is_symlink()):
        raise ValueError("private_evidence_required")
    sha = require_native(["git", "-C", str(root), "rev-parse", "HEAD"]).decode().strip()
    if not re.fullmatch(r"[0-9a-f]{40}", sha) or sha != identity["sourceRevision"]:
        raise ValueError("checkout_identity_mismatch")
    owner = DockerOwner(runner, evidence, identity)
    if cleanup_only:
        owner.recover()
        # Cleanup recovery never promotes an interrupted admission to success.
        path = evidence / "receipt.json"
        receipt = json.loads(path.read_text(encoding="utf-8"))
        if receipt["sourceRevision"] != sha or receipt["lane"] != lane:
            raise ValueError("receipt_identity_mismatch")
        if receipt["status"] == "pending":
            receipt["status"] = "interrupted"
            receipt["ownedDockerResourcesCleaned"] = owner.verified()
            write_receipt(path, receipt)
            raise ValueError("admission_interrupted")
        return
    evidence.mkdir(mode=0o700)
    receipt = {"sourceRevision": sha, "status": "pending", "negativeControls": [],
               "ownedDockerResourcesCleaned": False, "lane": lane}
    path = evidence / "receipt.json"
    write_receipt(path, receipt)
    owner.save()
    try:
        owner.start()
        if lane == "context":
            admit_context(root, owner, receipt, evidence)
        else:
            admit_restore(root, owner, receipt)
    except BaseException as exc:
        receipt["status"] = "cancelled" if isinstance(exc, KeyboardInterrupt) else "failed"
        if isinstance(exc, ValueError) and re.fullmatch("[a-z0-9_]{1,64}", str(exc)):
            receipt["failure"] = str(exc)
        elif isinstance(exc, subprocess.TimeoutExpired):
            receipt["failure"] = "native_timeout"
        elif isinstance(exc, OSError):
            receipt["failure"] = "native_io_error"
        elif isinstance(exc, (ValueError, TypeError)):
            receipt["failure"] = "invalid_native_response"
        raise
    finally:
        try:
            owner.cleanup()
        except BaseException:
            receipt["status"] = "cleanup-failed"
            raise
        else:
            receipt["ownedDockerResourcesCleaned"] = owner.verified()
            if receipt["status"] == "pending":
                if not owner.verified():
                    receipt["status"] = "cleanup-failed"
                    raise ValueError("cleanup_not_verified")
                receipt["status"] = ("accepted-context-and-image-build-only" if lane == "context"
                                     else "accepted-restore-targets-only")
        finally:
            write_receipt(path, receipt)


def cancel(signum, frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--lane", choices=("context", "restore"), default="context")
    parser.add_argument("--cleanup", action="store_true")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, cancel)
    signal.signal(signal.SIGINT, cancel)
    try:
        run(Path(__file__).resolve().parents[1], args.evidence.absolute(), args.lane, args.cleanup)
    except (Exception, KeyboardInterrupt):
        raise SystemExit("intranet_context_admission_failed; inspect bounded retained receipt")
