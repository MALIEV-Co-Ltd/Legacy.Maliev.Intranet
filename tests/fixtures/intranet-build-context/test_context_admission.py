"""Offline controls for the actual-context receipt verifier; no Docker substitute."""
import importlib.util
import io
import json
import os
import socket
import subprocess
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location(
    "admission", ROOT / "scripts/verify-intranet-build-context.py")
admission = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(admission)


def archive(entries):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as output:
        for name, body in entries:
            info = tarfile.TarInfo(name)
            info.size = len(body)
            output.addfile(info, io.BytesIO(body))
    stream.seek(0)
    return stream


class ContextAdmissionTests(unittest.TestCase):
    def check(self, entries, required=None, forbidden=("nested/.git/sentinel",)):
        return admission.verify_archive(archive(entries),
            required or {"build/nuget-locks/library/packages.lock.json": admission.digest(b"lock")},
            forbidden)

    def test_exact_lock_bytes_pass(self):
        self.check([("context/build/nuget-locks/library/packages.lock.json", b"lock")])

    def test_missing_required_lock_rejects(self):
        with self.assertRaises(ValueError):
            self.check([])

    def test_modified_required_lock_rejects(self):
        with self.assertRaises(ValueError):
            self.check([("context/build/nuget-locks/library/packages.lock.json", b"changed")])

    def test_missing_asset_rejects(self):
        with self.assertRaises(ValueError):
            self.check([], {"Client/wwwroot/app.css": admission.digest(b"css")})

    def test_admitted_forbidden_path_rejects(self):
        with self.assertRaises(ValueError):
            self.check([("context/build/nuget-locks/library/packages.lock.json", b"lock"),
                        ("context/nested/.git/sentinel", b"synthetic")])

    def test_duplicate_required_path_rejects(self):
        with self.assertRaises(ValueError):
            self.check([("context/build/nuget-locks/library/packages.lock.json", b"lock")] * 2)

    def test_unsafe_archive_path_rejects(self):
        with self.assertRaises(ValueError):
            self.check([("context/../escape", b"synthetic")])

    def test_build_warning_rejects(self):
        with self.assertRaises(ValueError):
            admission.verify_build_output("Build succeeded.\n1 Warning(s)\n0 Error(s)")

    def test_compiler_warning_rejects(self):
        with self.assertRaises(ValueError):
            admission.verify_build_output("source.cs: warning CS1234: synthetic")

    def test_clean_build_output_passes(self):
        admission.verify_build_output("Build succeeded.\n0 Warning(s)\n0 Error(s)")

    def test_native_failure_cannot_satisfy_negative_control(self):
        def unavailable():
            raise ValueError("native_command_failed")
        with self.assertRaises(ValueError):
            admission.assert_reject(unavailable, "required_context_bytes_mismatch")

    def test_required_symlink_rejects(self):
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w") as output:
            info = tarfile.TarInfo("context/build/nuget-locks/library/packages.lock.json")
            info.type = tarfile.SYMTYPE
            info.linkname = "elsewhere"
            output.addfile(info)
        stream.seek(0)
        with self.assertRaises(ValueError):
            admission.verify_archive(stream,
                {"build/nuget-locks/library/packages.lock.json": admission.digest(b"lock")}, ())

    def test_negative_receipt_retains_exact_sanitized_diagnostics_and_exit(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            output = ("private-unrelated-output\n" + str(directory) +
                      "/source: error NU1004: lock mismatch https://synthetic.invalid/path\n").encode()
            receipt = admission.retain_lock_negative(output, 1, "Bff/Dockerfile", 1,
                                                      directory, directory)
            log = (directory / receipt["sanitizedDiagnosticLog"]).read_bytes()
            self.assertEqual(admission.digest(log), receipt["sanitizedDiagnosticLogSha256"])
            self.assertEqual(admission.digest(output), receipt["nativeOutputSha256"])
            self.assertEqual(1, receipt["nativeExitCode"])
            self.assertEqual("build", receipt["dockerTarget"])
            self.assertEqual("Bff/Dockerfile", receipt["dockerfile"])
            self.assertIn(b"NU1004", log)
            self.assertNotIn(b"private-unrelated-output", log)
            self.assertNotIn(b"https://", log)
            self.assertNotIn(str(directory).encode(), log)

    def test_failed_native_command_without_nu1004_is_not_lock_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            with self.assertRaises(ValueError):
                admission.retain_lock_negative(b"network unavailable", 1, "Bff/Dockerfile", 1,
                                                directory, directory)

    def test_success_with_nu1004_text_is_not_lock_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            with self.assertRaises(ValueError):
                admission.retain_lock_negative(b"NU1004", 0, "Bff/Dockerfile", 1,
                                                directory, directory)


class DockerOwnershipTests(unittest.TestCase):
    """Only fake process and engine responses. No daemon, images or network."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.runner = Path(temp.name)
        self.evidence = self.runner / "evidence"
        self.evidence.mkdir()
        self.identity = {"run": "2123", "attempt": "3", "job": "image-restore",
                         "lane": "restore", "sourceRevision": "a" * 40}
        self.owner = admission.DockerOwner(self.runner, self.evidence, self.identity)
        self.owner.reserve()
        self.owner.invoke = self.engine
        self.calls = []
        self.images = {}
        self.containers = {}
        self.fail_list = self.ignore_removal = False

    def engine(self, args, timeout=120):
        self.calls.append(args)
        if args[0] == "build":
            self.assertIn("--progress=plain", args)
            tag = args[args.index("--tag") + 1]
            self.assertIn(tag, self.read()["images"])
            self.images[tag] = "sha256:" + str(len(self.images) + 1) * 64
            return 0, b"Build succeeded.\n0 Warning(s)\n0 Error(s)"
        if args[0] == "create":
            name = args[args.index("--name") + 1]
            self.assertIn(name, self.read()["containers"])
            self.containers[name] = "c" * 64
            return 0, (self.containers[name] + "\n").encode()
        if args[:2] == ["buildx", "du"]:
            return 0, b"cache01\ncache02\n"
        rows = self.images if args[0] == "image" else self.containers
        if args[1] == "inspect":
            return 0, rows[args[2]].encode()
        if args[1] == "ls":
            if self.fail_list:
                return 1, b"unavailable"
            return 0, "".join(f"{k} {v}\n" for k, v in rows.items()).encode()
        if args[1] == "rm":
            self.assertNotIn("--force", args)
            if not self.ignore_removal:
                key = args[-1] if args[0] == "image" else next(k for k, v in rows.items() if v == args[-1])
                del rows[key]
            return 0, b""
        self.fail(f"Unexpected command: {args}")

    def read(self):
        return json.loads((self.evidence / "ownership.json").read_text())

    def create_resources(self):
        code, _, image = self.owner.build("probe.Dockerfile", ".")
        self.assertEqual(0, code)
        self.owner.create(image)

    def test_restore_executes_both_actual_dockerfile_targets_and_verifies_removals(self):
        receipt = {}
        admission.admit_restore(ROOT, self.owner, receipt)
        self.assertEqual(2, len(receipt["images"]))
        builds = [a for a in self.calls if a[0] == "build"]
        self.assertEqual(list(admission.DOCKERFILES),
                         [str(Path(a[a.index("--file") + 1]).relative_to(ROOT)) for a in builds])
        self.assertTrue(all(a[a.index("--target") + 1] == "build" for a in builds))
        self.owner.release_resources()
        self.assertFalse(self.images)
        self.assertEqual(["cache01", "cache02"], self.read()["cacheRecords"])

    def test_probe_cleanup_uses_full_ids_and_confirms_absence(self):
        self.create_resources()
        self.owner.release_resources()
        self.assertFalse(self.images or self.containers)
        self.assertIn(["container", "rm", "c" * 64], self.calls)
        self.assertTrue(self.read()["resourcesRemoved"])

    def test_foreign_tag_replacement_is_never_removed(self):
        self.create_resources()
        self.images[next(iter(self.images))] = "sha256:" + "f" * 64
        with self.assertRaises(ValueError):
            self.owner.release_resources()
        self.assertFalse(any("rm" in args for args in self.calls))

    def test_listing_error_cannot_be_treated_as_absence(self):
        self.create_resources()
        self.fail_list = True
        with self.assertRaises(ValueError):
            self.owner.release_resources()
        self.assertFalse(self.read()["resourcesRemoved"])

    def test_success_exit_without_removal_is_rejected(self):
        self.create_resources()
        self.ignore_removal = True
        with self.assertRaises(ValueError):
            self.owner.release_resources()
        self.assertFalse(self.read()["resourcesRemoved"])

    def test_successful_images_require_builder_cache_inventory(self):
        self.create_resources()
        with mock.patch.object(self.owner, "cache", return_value=[]), self.assertRaises(ValueError):
            self.owner.release_resources()
        self.assertFalse(self.read()["resourcesRemoved"])

    def test_wrong_owner_attempt_cannot_recover(self):
        other = admission.DockerOwner(self.runner, self.evidence, {**self.identity, "attempt": "4"})
        with self.assertRaises(ValueError):
            other.recover()
        self.assertTrue(self.owner.private.is_dir())

    def test_swapped_private_directory_cannot_be_removed(self):
        backup = self.runner / "backup"
        self.owner.private.rename(backup)
        self.owner.private.symlink_to(backup, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.owner.recover()
        self.assertTrue(backup.is_dir())

    def test_cleanup_requires_matching_rootless_engine(self):
        for output in [b'engine|/var/lib/docker|["name=rootless"]',
                       f'engine|{self.owner.private / "data"}|["name=seccomp"]'.encode()]:
            with self.subTest(output=output), self.assertRaises(ValueError):
                self.owner.engine_identity(output)

    def test_client_cannot_inherit_shared_engine_or_context(self):
        with mock.patch.dict(os.environ, {"DOCKER_HOST": "unix:///var/run/docker.sock",
                                         "DOCKER_CONTEXT": "default", "BUILDX_BUILDER": "ambient"}):
            env = self.owner.environment()
        self.assertTrue(env["DOCKER_HOST"].startswith(f"unix://{self.owner.private}/"))
        self.assertNotIn("DOCKER_CONTEXT", env)
        self.assertNotIn("BUILDX_BUILDER", env)
        self.assertTrue(all(Path(env[key]).is_relative_to(self.owner.private)
                            for key in ("HOME", "XDG_RUNTIME_DIR", "DOCKER_CONFIG", "BUILDX_CONFIG")))

    def test_non_hosted_rejected_before_native_access(self):
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_OS": "Linux",
                                          "RUNNER_ENVIRONMENT": "self-hosted"}, clear=True), \
                mock.patch.object(admission, "native") as native, self.assertRaises(ValueError):
            admission.run(ROOT, self.evidence)
        native.assert_not_called()

    def test_interrupted_creation_recovered_from_persisted_intent(self):
        def interrupted(args, timeout):
            self.engine(args, timeout)
            raise KeyboardInterrupt

        self.owner.invoke = interrupted
        with self.assertRaises(KeyboardInterrupt):
            self.owner.build("probe.Dockerfile", ".")
        self.assertEqual([None], list(self.read()["images"].values()))
        self.owner.invoke = self.engine
        self.owner.release_resources()
        self.assertEqual(["sha256:" + "1" * 64], list(self.read()["images"].values()))
        self.assertFalse(self.images)

    def test_cleanup_rejects_deleted_intent_or_unknown_container(self):
        self.create_resources()
        self.containers["external"] = "f" * 64
        with self.assertRaises(ValueError):
            self.owner.release_resources()
        self.assertFalse(any("rm" in args for args in self.calls))

    def test_daemon_pid_reuse_does_not_signal_a_replacement(self):
        self.owner.state.update(pid=12345, birth=789)
        with mock.patch.object(os, "pidfd_open", return_value=123), \
                mock.patch.object(os, "close"), mock.patch.object(admission, "process_birth", return_value=790), \
                mock.patch.object(admission.signal, "pidfd_send_signal") as send, self.assertRaises(ValueError):
            self.owner.stop()
        send.assert_not_called()
        self.assertFalse(self.owner.state["daemonStopped"])

    def test_owned_standin_process_is_joined_before_directory_removal(self):
        # Exercise the real Linux pidfd and process-group checks with no Docker.
        process = admission.subprocess.Popen(
            [admission.sys.executable, "-I", "-c", "import signal; signal.pause()"],
            cwd=self.owner.private, start_new_session=True)
        try:
            self.owner.process = process
            self.owner.state.update(launchRequested=True, pid=process.pid, birth=admission.process_birth(process.pid))
            self.owner.cleanup()
            self.assertIsNotNone(process.poll())
            self.assertTrue(self.read()["daemonStopped"])
            self.assertTrue(self.read()["privateRootRemoved"])
            self.assertFalse(self.owner.private.exists())
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)

    def test_running_daemon_blocks_removal_even_with_correct_ownership(self):
        self.owner.state["launchRequested"] = True
        with mock.patch.object(admission, "native") as native, self.assertRaises(ValueError):
            self.owner.remove_private_root()
        native.assert_not_called()
        self.assertTrue(self.owner.private.exists())

    def private_endpoint(self):
        endpoint = self.owner.private / "run/docker.sock"
        endpoint.parent.mkdir(exist_ok=True)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(listener.close)
        listener.bind(str(endpoint))
        self.owner.state.update(pid=os.getpid(), birth=admission.process_birth(os.getpid()))
        return endpoint

    def test_slow_startup_probe_still_requires_a_verified_engine(self):
        self.private_endpoint()
        info = f'fixture-001|{self.owner.private / "data"}|["name=rootless"]'.encode()
        self.owner.invoke = mock.Mock(side_effect=[subprocess.TimeoutExpired(["docker", "info"], 5),
                                                   (0, info)])
        self.assertFalse(self.owner.check_engine(startup=True))
        self.assertNotIn("engineId", self.owner.state)
        self.assertNotIn("emptyBuilderVerified", self.owner.state)
        self.assertEqual(1, self.read()["startupProbeTimeouts"])
        self.assertTrue(self.owner.check_engine(startup=True))
        self.assertEqual("fixture-001", self.read()["engineId"])
        self.assertNotIn("emptyBuilderVerified", self.read())

    def test_startup_probe_never_rebinds_to_a_replacement_socket(self):
        endpoint = self.private_endpoint()
        self.owner.invoke = mock.Mock(return_value=(1, b"unavailable"))
        self.assertFalse(self.owner.check_engine(startup=True))
        endpoint.rename(endpoint.with_suffix(".original"))
        self.private_endpoint()
        with self.assertRaisesRegex(ValueError, "private_socket_changed"):
            self.owner.check_engine(startup=True)
        self.owner.invoke.assert_called_once()

    def test_cleanup_probe_timeout_is_not_readiness(self):
        self.private_endpoint()
        self.owner.invoke = mock.Mock(side_effect=subprocess.TimeoutExpired(["docker", "info"], 5))
        with self.assertRaises(subprocess.TimeoutExpired):
            self.owner.check_engine()
        self.assertFalse(self.owner.state["resourcesRemoved"])

    def test_changed_private_socket_blocks_client_before_docker(self):
        endpoint = self.owner.private / "run/docker.sock"
        endpoint.parent.mkdir()
        endpoint.write_text("different endpoint")
        with mock.patch.object(admission, "native") as native, self.assertRaises(ValueError):
            admission.DockerOwner.invoke(self.owner, ["image", "ls"])
        native.assert_not_called()

    def test_unremoved_buildkit_data_cannot_be_attested(self):
        data = self.owner.private / "data"
        data.mkdir()
        self.owner.state["dataDirectory"] = [data.stat().st_dev, data.stat().st_ino]
        (data / "cache-fixture").touch()
        with mock.patch.object(self.owner, "verify_tools"), mock.patch.object(admission, "native", return_value=(0, b"")) as native, self.assertRaises(ValueError):
            self.owner.remove_private_root()
        self.assertEqual(str(data), native.call_args.args[0][-1])
        self.assertFalse(self.read()["privateRootRemoved"])

    def test_replaced_cache_directory_cannot_be_deleted(self):
        data = self.owner.private / "data"
        data.mkdir()
        self.owner.state["dataDirectory"] = [data.stat().st_dev, data.stat().st_ino]
        data.rename(self.owner.private / "original")
        data.mkdir()
        (data / "unowned").touch()
        with mock.patch.object(admission, "native") as native, self.assertRaises(ValueError):
            self.owner.remove_private_root()
        native.assert_not_called()
        self.assertTrue((data / "unowned").exists())

    def test_sigterm_during_registration_is_delivered_after_journaling(self):
        previous = admission.signal.getsignal(admission.signal.SIGTERM)
        with self.assertRaises(KeyboardInterrupt):
            with admission.register_before_cancel():
                admission.signal.raise_signal(admission.signal.SIGTERM)
                self.owner.state.update(pid=123, birth=456)
                self.owner.save()
        self.assertEqual(previous, admission.signal.getsignal(admission.signal.SIGTERM))
        self.assertEqual((123, 456), (self.read()["pid"], self.read()["birth"]))

    def test_recovery_is_bound_to_the_identical_scratch_directory(self):
        other = admission.DockerOwner(self.runner, self.evidence, self.identity)
        other.recover()
        self.assertTrue(self.read()["recoveryAttempted"])
        self.assertTrue(self.read()["privateRootRemoved"])
        self.assertFalse(other.private.exists())
        other.recover()
        other.private.mkdir()
        with self.assertRaises(ValueError):
            other.recover()
        self.assertTrue(other.private.is_dir())

    def test_only_reviewed_regular_tools_are_returned(self):
        accepted = [("./usr/bin/rootlesskit", b"first"), ("./usr/bin/dockerd-rootless.sh", b"other")]
        expected = {Path(name).name: body for name, body in accepted}
        hashes = {key: admission.digest(body) for key, body in expected.items()}
        with mock.patch.object(admission, "EXECUTABLES", hashes):
            result = admission.reviewed_tools(archive(accepted + [("./etc/unrelated", b"ignored")]).read())
            self.assertEqual(result, expected)
            for bad in (accepted[:1], accepted + accepted, accepted[:1] + [(accepted[1][0], b"changed")],
                        [("rootlesskit", b"first"), accepted[1]]):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    admission.reviewed_tools(archive(bad).read())

    def test_engine_drift_or_bad_download_prevents_extraction(self):
        valid = (0, ((admission.ENGINE_VERSION + "\n") * 2).encode())
        for responses in ([(0, b"other")], [valid, (0, b"unreviewed")], [valid, (1, b"")]):
            with self.subTest(count=len(responses)), \
                    mock.patch.object(admission, "native", side_effect=responses) as command, \
                    self.assertRaises(ValueError):
                self.owner.stage_tools()
            self.assertEqual(len(responses), command.call_count)
            self.assertFalse((self.owner.private / "bin").exists())
            self.assertFalse((self.owner.private / "extras.deb").exists())

    def test_tool_identity_and_directory_must_survive_until_cleanup(self):
        folder = self.owner.private / "bin"
        folder.mkdir(mode=0o700)
        tool = folder / "rootlesskit"
        tool.write_bytes(b"approved")
        tool.chmod(0o500)
        with mock.patch.object(admission, "EXECUTABLES", {tool.name: admission.digest(b"approved")}):
            self.owner.verify_tools()
            tool.chmod(0o700)
            with self.assertRaisesRegex(ValueError, "tool_changed"):
                self.owner.verify_tools()
            tool.write_bytes(b"replacement")
            tool.chmod(0o500)
            with self.assertRaisesRegex(ValueError, "tool_changed"):
                self.owner.verify_tools()
            (folder / "other").touch()
            with self.assertRaisesRegex(ValueError, "bin_changed"):
                self.owner.verify_tools()

    def test_unreviewed_cleanup_binary_cannot_delete_private_data(self):
        data = self.owner.private / "data"
        data.mkdir()
        self.owner.state["dataDirectory"] = [data.stat().st_dev, data.stat().st_ino]
        (data / "cache").touch()
        with mock.patch.object(admission, "native") as native, self.assertRaisesRegex(ValueError, "bin_changed"):
            self.owner.remove_private_root()
        native.assert_not_called()
        self.assertTrue((data / "cache").exists())

    def test_missing_rootless_binary_does_not_start_docker(self):
        def which(name, path):
            return None if name == "dockerd-rootless.sh" else "/usr/bin/" + name

        with mock.patch.object(admission.shutil, "which", side_effect=which), \
                mock.patch.object(admission.subprocess, "Popen") as launch, self.assertRaises(ValueError):
            self.owner.preflight()
        launch.assert_not_called()
        self.assertEqual(["dockerd-rootless.sh"], self.read()["missingPrerequisites"])

    def test_unchanged_real_graph_inputs_exercise_all_context_controls(self):
        # Assemble synthetic committed inputs from the current Dockerfiles and lock fixtures.
        paths = (*admission.DOCKERFILES, *admission.LOCKS, ".dockerignore", "Directory.Build.props", "nuget.config")
        files = {name: (ROOT / name).read_bytes() for name in paths}
        asset = "Legacy.Maliev.Intranet/wwwroot/sample.css"
        files[asset] = b"html{}"
        payload = archive(files.items()).read()
        context = None
        targets = []

        def fixture_engine(args, timeout=120):
            nonlocal context
            if args[0] == "build":
                context = Path(args[-1])
                file = Path(args[args.index("--file") + 1])
                if file.name == "Dockerfile":
                    stage = args[args.index("--target") + 1] if "--target" in args else "runtime"
                    targets.append((str(file.relative_to(context)), stage))
                    if stage == "build":
                        self.assertIn("[0.0.0, )", (context / admission.LOCKS[0]).read_text())
                        return 1, b"error NU1004: lock mismatch"
            if args[0] == "export":
                ignore = (context / ".dockerignore").read_text().splitlines()
                paths = [*files, ".dependencies/admission/source.cs"]
                if "!nested/logs/admission.log" in ignore:
                    paths.append("nested/logs/admission.log")
                exported = archive([("context/" + p, (context / p).read_bytes()) for p in paths if p not in ignore])
                Path(args[args.index("--output") + 1]).write_bytes(exported.read())
                return 0, b""
            return self.engine(args, timeout)

        self.owner.invoke = fixture_engine
        receipt = {"sourceRevision": self.identity["sourceRevision"], "negativeControls": []}
        with mock.patch.object(admission, "require_native", return_value=payload):
            admission.admit_context(ROOT, self.owner, receipt, self.evidence)
        self.assertEqual([(f, target) for target in ("runtime", "build") for f in admission.DOCKERFILES], targets)
        self.assertEqual(6, len(receipt["negativeControls"]))
        self.assertEqual(2, len(receipt["lockedRestoreNegatives"]))
        self.assertEqual(6, len(self.containers))
        self.owner.release_resources()
        self.assertTrue(self.read()["resourcesRemoved"])


class RequiredOutcomeTests(unittest.TestCase):
    """Execute the real final workflow shell against upstream outcomes."""

    def test_required_result_rejects_cancelled_skipped_failed_or_unbound_inputs(self):
        import subprocess
        import textwrap
        workflow = (ROOT / ".github/workflows/_build-and-test.yml").read_text()
        job = workflow.split("\n  required-result:\n", 1)[1].split("\n  validate:\n", 1)[0]
        self.assertIn("needs: [validate, image-restore]", job)
        self.assertEqual(job.count("if: always()"), 2)
        self.assertIn("if: cancelled()\n        run: exit 1", job)
        shell = textwrap.dedent(job.split("run: |\n", 1)[1])
        sha = "a" * 40
        valid = {"GITHUB_SHA": sha, "APPLICATION_RESULT": "success",
                 "IMAGE_RESTORE_RESULT": "success", "APPLICATION_SHA": sha, "IMAGE_RESTORE_SHA": sha}
        for key, expression in (("APPLICATION_RESULT", "needs.validate.result"),
                                ("APPLICATION_SHA", "needs.validate.outputs.source"),
                                ("IMAGE_RESTORE_RESULT", "needs.image-restore.result"),
                                ("IMAGE_RESTORE_SHA", "needs.image-restore.outputs.source")):
            self.assertIn(key + ": ${{ " + expression + " }}", job)
        cases = [{"GITHUB_SHA": ""}, {"GITHUB_SHA": "unbound", "IMAGE_RESTORE_SHA": "unbound",
                                       "APPLICATION_SHA": "unbound"}]
        for key in ("APPLICATION", "IMAGE_RESTORE"):
            cases.extend([{key + "_RESULT": result} for result in ("cancelled", "skipped", "failure", "")])
            cases.extend([{key + "_SHA": revision} for revision in ("b" * 40, "")])
        for change in [{}] + cases:
            with self.subTest(changes=change):
                check = subprocess.run(["bash", "-e", "-c", shell], env={**valid, **change},
                                       capture_output=True, timeout=5)
                self.assertEqual(not change, check.returncode == 0)


class AdmissionLifecycleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.runner = Path(temp.name).resolve()
        self.evidence = self.runner / "intranet-restore-admission-evidence"
        env = {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted", "RUNNER_OS": "Linux",
               "GITHUB_REPOSITORY": "MALIEV-Co-Ltd/Legacy.Maliev.Intranet", "GITHUB_RUN_ID": "42",
               "GITHUB_RUN_ATTEMPT": "2", "GITHUB_JOB": "image-restore", "GITHUB_SHA": "a" * 40,
               "RUNNER_TEMP": str(self.runner)}
        for patch in (mock.patch.dict(os.environ, env, clear=True),
                      mock.patch.object(os, "getuid", return_value=1001),
                      mock.patch.object(admission, "require_native", return_value=b"a" * 40),
                      mock.patch.object(admission.DockerOwner, "start"),
                      mock.patch.object(admission.subprocess, "Popen", side_effect=AssertionError("native call"))):
            patch.start()
            self.addCleanup(patch.stop)

    def read(self):
        return json.loads((self.evidence / "receipt.json").read_text())

    def test_cancellation_or_timeout_always_calls_cleanup_and_cannot_pass(self):
        for index, error in enumerate((KeyboardInterrupt(), admission.subprocess.TimeoutExpired("fixture", 2))):
            with self.subTest(error=type(error).__name__), mock.patch.object(admission, "admit_restore", side_effect=error), \
                    mock.patch.object(admission.DockerOwner, "cleanup") as cleanup:
                with self.assertRaises(type(error)):
                    admission.run(ROOT, self.evidence, "restore")
                cleanup.assert_called_once()
                self.assertEqual("cancelled" if index == 0 else "failed", self.read()["status"])
                if index == 1:
                    self.assertEqual("native_timeout", self.read()["failure"])
                self.assertFalse(self.read()["ownedDockerResourcesCleaned"])
                self.evidence.rename(self.runner / f"retained-{index}")

    def test_cleanup_failure_overrides_successful_build(self):
        with mock.patch.object(admission, "admit_restore"), \
                mock.patch.object(admission.DockerOwner, "cleanup", side_effect=ValueError("residual")), \
                self.assertRaises(ValueError):
            admission.run(ROOT, self.evidence, "restore")
        self.assertEqual("cleanup-failed", self.read()["status"])
        self.assertFalse(self.read()["ownedDockerResourcesCleaned"])

    def test_recovered_pending_receipt_remains_interrupted(self):
        with mock.patch.object(admission, "admit_restore", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            admission.run(ROOT, self.evidence, "restore")
        admission.write_receipt(self.evidence / "receipt.json", {**self.read(), "status": "pending"})
        with self.assertRaises(ValueError):
            admission.run(ROOT, self.evidence, "restore", cleanup_only=True)
        self.assertEqual("interrupted", self.read()["status"])

    def test_cross_lane_rejected_before_checkout_or_allocation(self):
        with mock.patch.object(admission, "require_native") as checkout, self.assertRaises(ValueError):
            admission.run(ROOT, self.evidence, "context")
        checkout.assert_not_called()
        self.assertFalse(self.evidence.exists())

    def test_mismatched_checkout_rejected_before_allocation(self):
        with mock.patch.object(admission, "require_native", return_value=b"b" * 40), self.assertRaises(ValueError):
            admission.run(ROOT, self.evidence, "restore")
        self.assertFalse(self.evidence.exists())


if __name__ == "__main__":
    unittest.main()
