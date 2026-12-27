"""Bind four isolated acceptance builds to their reviewed historical inputs."""
import argparse
import base64
import hashlib
import json
import os
import subprocess
import xml.etree.ElementTree as xml
from functools import cache
from pathlib import Path

CONTRACT = json.loads(Path(__file__).with_name("contracts.json").read_bytes())
FEED = "https://api.nuget.org/v3/index.json"
SHARED = ("ServiceDefaults", "CompatibilityContracts")
AUDIT = {"enableAudit": "true", "auditMode": "all", "auditLevel": "low"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def repository(name):
    return "Legacy.Maliev." + ("CustomerService" if name == "CustomerRevision" else name)


def source(root, revision, tree=None):
    def git(*args):
        return subprocess.check_output(["git", "-C", root, *args], text=True, timeout=30).strip()

    require(Path(git("rev-parse", "--show-toplevel")).resolve() == root, "Missing source checkout")
    head = git("rev-parse", "HEAD")
    actual = git("rev-parse", "HEAD^{tree}")
    require(head == revision and (tree is None or actual == tree), "Unexpected source identity")
    require(not git("status", "--porcelain", "--untracked-files=no"), "Modified source")
    if tree is not None:
        require(not git("ls-files", "--others", "--exclude-standard"), "Extra producer files")
    return {"revision": head, "tree": actual}


def packages(project):
    return {item.get("Include"): item.get("Version")
            for item in xml.parse(project).iter("PackageReference") if item.get("Include")}


def compatibility(suite, workspace):
    # Only named net10.0 projects under the verified workspace can import these items.
    root = xml.Element("Project")
    producers = CONTRACT["suites"][suite]["producers"]
    for name, versions in CONTRACT["producerDependencies"].items():
        repo = name.rsplit(".", 1)[0]
        if repo.removeprefix("Legacy.Maliev.") not in producers:
            continue
        path = f"{repo}/{name}/{name}.csproj"
        original = packages(workspace / path)
        group = xml.SubElement(root, "ItemGroup", Condition=(
            f"'$(IntranetHistoricalJoin)' == '{suite}' And '$(TargetFramework)' == 'net10.0' And "
            f"'$(MSBuildProjectFullPath)' == '$(MalievWorkspaceRoot)/{path}'"))
        for package, (before, after) in versions.items():
            require(original.get(package) == before and (before is not None or package not in original),
                    f"Historical {name} reference changed for {package}")
            kind = "Include" if before is None else "Update"
            xml.SubElement(group, "PackageReference", {kind: package, "Version": after})
    xml.indent(root)
    return xml.tostring(root, encoding="utf-8")


@cache
def archive(folder, key):
    name, version = key.lower().split("/")
    directory = folder / name / version
    path = directory / f"{name}.{version}.nupkg"
    require(path.resolve().is_relative_to(folder), "Package outside cache")
    metadata = json.loads((directory / ".nupkg.metadata").read_bytes())
    require(metadata["source"] == FEED, f"Unexpected origin for {key}")
    with path.open("rb") as stream:
        raw = base64.b64encode(hashlib.file_digest(stream, "sha512").digest()).decode()
    require(raw == Path(str(path) + ".sha512").read_text().strip(), f"Archive changed for {key}")
    return {"archiveSha512": raw, "contentSha512": metadata["contentHash"]}


def package_map(assets):
    restore = assets["project"]["restore"]
    require(not assets.get("logs") and list(restore["sources"]) == [FEED], "Restore diagnostics or feed")
    require(restore["restoreAuditProperties"] == AUDIT, "Transitive low audit required")
    require(restore["warningProperties"]["allWarningsAsErrors"] is True, "Warnings must fail the build")
    folder, = assets["packageFolders"]
    records = {}
    for key, entry in assets["libraries"].items():
        if entry["type"] == "project":
            continue
        require(entry["type"] == "package" and entry["path"] == key.lower(), f"Unexpected library {key}")
        record = archive(Path(folder).resolve(), key)
        require(entry["sha512"] == record["contentSha512"], f"NuGet content changed for {key}")
        records[key] = record
    return records


def graph_digest(records):
    return hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify_project(project, name, framework, expected, *, joined=False):
    assets = json.loads((project / "obj/project.assets.json").read_bytes())
    require(list(assets["targets"]) == [framework], f"Unexpected target for {name}")
    records = package_map(assets)
    require(graph_digest(records) == expected, f"Resolved package graph changed for {name}")
    binary = project / "bin/Release" / framework
    deps = binary / (name + ".deps.json")
    if joined:
        runtime = json.loads(deps.read_bytes())
        require(runtime["runtimeTarget"]["name"] == ".NETCoreApp,Version=v11.0", "Wrong test runtime")
        loaded = {k: v["sha512"] for k, v in runtime["libraries"].items() if v["type"] == "package"}
        require(loaded == {k: "sha512-" + v["contentSha512"] for k, v in records.items()},
                "Test runtime and restore package identities differ")
    return {"framework": framework, "packagesSha256": expected, "packages": records,
            "dllSha256": digest(binary / (name + ".dll")), "depsSha256": digest(deps)}


def check_copies(output, workspace, framework):
    result = {}
    for shared in SHARED:
        name = repository(shared)
        source_dll = workspace / name / "src" / name / "bin/Release" / framework / (name + ".dll")
        result[name] = digest(source_dll)
        require(result[name] == digest(output / source_dll.name), f"Wrong {framework} {shared} assembly")
    return result


def proof(suite, workspace):
    config = CONTRACT["suites"][suite]
    project = Path("acceptance") / suite
    output = project / "bin/Release/net11.0"
    name = suite + ".AcceptanceTests"
    joined = verify_project(project, name, "net11.0", config["packagesSha256"], joined=True)
    joined["shared"] = check_copies(output, workspace, "net11.0")
    result = {name: joined}
    for pin in config["producers"]:
        source_pin = CONTRACT["sources"][pin]
        repo = repository(pin)
        for layer in (["Api", "Infrastructure"] if pin == "AuthService" else ["Api"]):
            assembly = repo + "." + layer
            location = workspace / repo / assembly
            key = "packagesSha256" if layer == "Api" else "infrastructurePackagesSha256"
            item = verify_project(location, assembly, "net10.0", source_pin[key])
            require(item["dllSha256"] == digest(output / (assembly + ".dll")), "Producer assembly mismatch")
            if layer == "Api":
                item["shared"] = check_copies(location / "bin/Release/net10.0", workspace, "net10.0")
            result[assembly] = item
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("prepare", "verify"))
    parser.add_argument("suite", choices=CONTRACT["suites"])
    args = parser.parse_args()
    workspace = Path(os.environ["MalievWorkspaceRoot"]).resolve(strict=True)
    temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    suite = args.suite
    sources = {"Intranet": source(Path.cwd(), os.environ["GITHUB_SHA"])}
    for name in (*SHARED, *CONTRACT["suites"][suite]["producers"]):
        pin = CONTRACT["sources"][name]
        sources[name] = source(workspace / repository(name), pin["revision"], pin["tree"])
    path = temp / (suite + ".targets")
    content = compatibility(suite, workspace)
    if args.stage == "prepare":
        with path.open("xb") as stream:
            stream.write(content)
        return
    require(path.read_bytes() == content, "Unexpected build settings")
    receipt = {"suite": suite, "sources": sources, "targetsSha256": digest(path),
               "feed": FEED, "audit": AUDIT, "projects": proof(suite, workspace)}
    with (temp / (suite + ".packages.json")).open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)


if __name__ == "__main__":
    main()
