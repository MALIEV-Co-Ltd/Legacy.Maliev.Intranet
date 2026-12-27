#!/usr/bin/env python3
"""Locate package coupling in the tracked Intranet application, tests and published assets."""

import argparse
import collections
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "Maliev.ShadcnBlazor"
TOKENS = {
    "namespace": re.compile(r"(?:@?using\s+)(?:global::)?(Maliev\.ShadcnBlazor[.\w]*)"),
    "render": re.compile(r"(?<![\w.])<(Shadcn\w+)\b|\bOpenComponent\s*<\s*(Shadcn\w+)"),
    "symbol": re.compile(r"\b(?:AddMalievShadcn|Shadcn[A-Z]\w*|LucideIcon\w+)\b"),
    "icon": re.compile(r"\bLucideIconNames\.(\w+)"),
    "asset": re.compile(r"""_content/Maliev\.ShadcnBlazor/[^"'\s]+"""),
    "style": re.compile(r"(?:--|\.)shadcn-[\w-]+"),
    "theme": re.compile(r"\b(?:shadcnTheme|data-shadcn-[\w-]+)\b"),
}
MENTION = re.compile("shadcn|lucide", re.I)


def file_inventory(path):
    """Line numbers preserve multiple uses of the same symbol on one line."""
    if path.suffix in {".png", ".woff2"}:
        return {"asset_name": path.name} if MENTION.search(path.name) else None
    source = path.read_text(encoding="utf-8-sig")
    if not MENTION.search(source) and not MENTION.search(path.name):
        return None
    details = {}
    if path.suffix in (".csproj", ".props", ".targets"):
        packages = {}
        for node in ET.fromstring(source).iter():
            name = node.get("Include", node.get("Update", ""))
            if name.startswith(PACKAGE):
                packages[name] = node.get("Version", node.findtext("Version"))
        if packages:
            details["packages"] = packages
    if path.name == "packages.lock.json":
        details["locks"] = {
            tfm: {name: entry for name, entry in dependencies.items() if name.startswith(PACKAGE)}
            for tfm, dependencies in json.loads(source)["dependencies"].items()
            if any(name.startswith(PACKAGE) for name in dependencies)
        }
        return details
    lines = [(n, line) for n, line in enumerate(source.splitlines(), 1) if MENTION.search(line)]
    details["lines"] = [n for n, _ in lines]
    for kind, pattern in TOKENS.items():
        hits = collections.defaultdict(list)
        for n, line in lines:
            for match in pattern.finditer(line):
                hits[match.group(match.lastindex or 0)].append(n)
        if hits:
            details[kind] = hits
    return details


def inventory():
    # Use repository paths so prior build and restore outputs cannot inflate source counts.
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT
    ).decode().split("\0")
    sources = {"application": {}, "verification": {}}
    for relative in sorted(set(paths)):
        path = ROOT / relative
        if path.suffix not in {".csproj", ".props", ".targets", ".razor", ".cshtml", ".cs",
                               ".css", ".js", ".html", ".json", ".ps1", ".yml", ".yaml", ".resx",
                               ".svg", ".png", ".woff2", ".config", ".slnx", ".txt", ".py"}:
            continue
        if relative.startswith(("docs/", ".impeccable/")) or path == Path(__file__).resolve() or not path.is_file():
            continue
        if details := file_inventory(path):
            project = relative.split("/", 1)[0]
            scope = "verification" if project.endswith("Tests") or project in {
                "tests", "acceptance", "scripts", ".github"
            } else "application"
            sources[scope][relative] = details
    return sources


def summarize(sources):
    packages = collections.Counter()
    tags = collections.Counter()
    icons = collections.Counter()
    app_components = {Path(path).stem for path in sources if path.endswith(".razor")}
    by_project = collections.Counter()
    for path, detail in sources.items():
        for name in detail.get("packages", {}):
            packages[name] += 1
        for name, lines in detail.get("icon", {}).items():
            icons[name] += len(lines)
        for name, lines in detail.get("render", {}).items():
            tags[name] += len(lines)
            by_project[path.split("/", 1)[0]] += len(lines)
    return {
        "files": len(sources),
        "render_sites": sum(by_project.values()),
        "render_sites_by_project": by_project,
        "app_wrapper_sites": sum(tags[name] for name in app_components),
        "package_render_sites": sum(count for name, count in tags.items() if name not in app_components),
        "app_wrappers": {name: tags[name] for name in app_components if tags[name]},
        "package_projects": packages,
        "tags": tags,
        "icons": icons,
        "files_by_kind": {
            key: sum(key in detail for detail in sources.values()) for key in (*TOKENS, "packages", "locks")
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--published", type=Path, help="Also inspect a fresh published client wwwroot")
    parser.add_argument("--require-none", action="store_true", help="Fail on remaining app references")
    options = parser.parse_args()
    sources = inventory()
    result = {"summary": summarize(sources["application"]), **sources}
    if options.published:
        root = options.published.resolve()
        if not (root / "index.html").is_file() or not (root / "_framework").is_dir():
            parser.error("Expected the published Blazor client wwwroot")
        result["published"] = sorted(
            path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file() and (
                MENTION.search(path.relative_to(root).as_posix())
                or (path.suffix in {".html", ".css", ".js", ".json"} and
                    MENTION.search(path.read_text(encoding="utf-8-sig")))
            )
        )
    print(json.dumps(result, indent=2, sort_keys=True))
    return int(options.require_none and bool(sources["application"] or result.get("published")))


if __name__ == "__main__":
    raise SystemExit(main())
