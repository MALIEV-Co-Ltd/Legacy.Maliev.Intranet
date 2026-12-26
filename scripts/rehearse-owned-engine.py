"""Run only the synthetic builder lifecycle on the isolated #332 diagnostic branch."""
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import sys

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("admission", root / "scripts/verify-intranet-build-context.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


def main():
    env = os.environ
    recipe = env["PROBE_CASE"]
    if (sys.platform != "linux" or os.getuid() == 0 or env["GITHUB_ACTIONS"] != "true"
            or env["RUNNER_ENVIRONMENT"] != "github-hosted" or env["RUNNER_ARCH"] != "X64"
            or env["GITHUB_JOB"] != "runner-prerequisites" or env["GITHUB_EVENT_NAME"] != "push"
            or env["GITHUB_REPOSITORY"] != "MALIEV-Co-Ltd/Legacy.Maliev.Intranet"
            or env["GITHUB_REF"] != "refs/heads/codex/intranet-rootless-prerequisites-332"
            or recipe not in ("ordinary", "interrupted") or sys.argv[1:] not in ([], ["--recover"])):
        raise ValueError("wrong_probe")
    runner = Path(env["RUNNER_TEMP"])
    sha = app.require_native(["git", "-C", str(root), "rev-parse", "HEAD"]).decode().strip()
    if (not re.fullmatch("[a-f0-9]{40}", sha) or sha != env["GITHUB_SHA"] or runner.resolve() != runner
            or runner.is_relative_to(root) or not runner.is_dir()):
        raise ValueError("wrong_source")
    identity = {"run": env["GITHUB_RUN_ID"], "attempt": env["GITHUB_RUN_ATTEMPT"],
                "job": env["GITHUB_JOB"], "lane": recipe, "sourceRevision": sha}
    evidence = runner / "iv-proof"
    path = evidence / "probe.json"
    owner = app.DockerOwner(runner, evidence, identity)
    if sys.argv[1:]:
        if evidence.is_symlink():
            raise ValueError("unowned_evidence")
        owner.recover()
        prior = json.loads(path.read_bytes())
        if (prior["identity"] != identity or prior["status"] != "rehearsed"
                or prior["scope"] != "scratch-only" or not owner.verified()):
            raise ValueError("incomplete_rehearsal")
        prior["secondProcessConfirmed"] = True
        app.write_receipt(path, prior)
        print("Builder lifecycle and subsequent cleanup check passed")
        return

    evidence.mkdir(mode=0o700)
    record = {"scope": "scratch-only", "identity": identity, "status": "started",
              "verifierSha256": app.digest(Path(app.__file__).read_bytes()),
              "applicationBuilt": False, "containerStarted": False, "deployed": False}
    app.write_receipt(path, record)
    owner.save()
    signal.signal(signal.SIGTERM, app.cancel)
    signal.signal(signal.SIGINT, app.cancel)
    try:
        owner.start()
        record["phase"] = "write-synthetic-files"
        context = owner.private / "synthetic"
        context.mkdir()
        payload = (sha + "\n").encode()
        (context / "marker").write_bytes(payload)
        dockerfile = context / "Dockerfile"
        dockerfile.write_text("FROM scratch\nCOPY marker /context/marker\n")
        record["phase"] = "build"
        code, output, image = owner.build(dockerfile, context, timeout=90)
        if code:
            raise ValueError("marker_build_failed")
        record.update(phase="export", image=image, logSha256=app.digest(output))
        container = owner.create(image)
        archive = owner.private / "probe.tar"
        owner.require(["export", "--output", str(archive), container])
        with archive.open("rb") as stream:
            app.verify_archive(stream, {"marker": app.digest(payload)}, ())
        record["exportVerified"] = True
        if recipe == "interrupted":
            try:
                os.kill(os.getpid(), signal.SIGTERM)
            except KeyboardInterrupt:
                record["simulatedInterruptObserved"] = True
            else:
                raise ValueError("signal_not_delivered")
        record["phase"] = "cleanup"
    except BaseException as error:
        record["failureType"] = type(error).__name__
        if isinstance(error, ValueError) and re.fullmatch("[a-z0-9_]{1,72}", str(error)):
            record["failure"] = str(error)
        record["status"] = "failed"
        raise
    finally:
        try:
            owner.cleanup()
            if not owner.verified():
                raise ValueError("incomplete_cleanup")
            if record["status"] == "started":
                record["status"] = "rehearsed"
        finally:
            app.write_receipt(path, record)


if __name__ == "__main__":
    main()
