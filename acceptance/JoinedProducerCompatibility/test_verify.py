"""Negative controls for package and assembly admission before a joined test can run."""
import base64
import copy
import hashlib
import json
import tempfile
import unittest
import xml.etree.ElementTree as xml
from pathlib import Path

import verify


class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(verify.archive.cache_clear)

    def test_quotation_does_not_require_or_change_any_other_checkout(self):
        api = "Legacy.Maliev.QuotationService.Api"
        project = self.root / "Legacy.Maliev.QuotationService" / api / (api + ".csproj")
        project.parent.mkdir(parents=True)
        original = ('<Project><ItemGroup><PackageReference Include="Microsoft.AspNetCore.OpenApi" Version="10.0.12"/>'
                    '<PackageReference Include="Microsoft.EntityFrameworkCore.Relational" Version="10.0.13"/>'
                    '</ItemGroup></Project>')
        project.write_text(original)
        target = xml.fromstring(verify.compatibility("QuotationRequestFinderPersistence", self.root))
        group, = target.findall("ItemGroup")
        self.assertIn("'$(IntranetHistoricalJoin)' == 'QuotationRequestFinderPersistence'", group.get("Condition"))
        self.assertIn("'$(TargetFramework)' == 'net10.0'", group.get("Condition"))
        self.assertIn("$(MalievWorkspaceRoot)/" + str(project.relative_to(self.root)), group.get("Condition"))
        self.assertEqual({"Microsoft.AspNetCore.OpenApi": "10.0.14",
                          "Microsoft.EntityFrameworkCore.Relational": "10.0.14"},
                         {n.get("Update"): n.get("Version") for n in group})
        self.assertEqual(original, project.read_text())
        project.write_text(original.replace("10.0.12", "10.0.13"))
        with self.assertRaisesRegex(ValueError, "Historical"):
            verify.compatibility("QuotationRequestFinderPersistence", self.root)

    def fixture(self):
        path = self.root / "example/1.0.0"
        path.mkdir(parents=True)
        archive = path / "example.1.0.0.nupkg"
        archive.write_bytes(b"synthetic package bytes")
        raw = base64.b64encode(hashlib.sha512(archive.read_bytes()).digest()).decode()
        Path(str(archive) + ".sha512").write_text(raw)
        (path / ".nupkg.metadata").write_text(json.dumps({"source": verify.FEED, "contentHash": "content"}))
        return {"project": {"restore": {"sources": {verify.FEED: {}}, "restoreAuditProperties": verify.AUDIT,
                                        "warningProperties": {"allWarningsAsErrors": True}}},
                "packageFolders": {str(self.root): {}}, "targets": {"net11.0": {}},
                "libraries": {"Example/1.0.0": {"type": "package", "sha512": "content", "path": "example/1.0.0"}}}

    def test_reject_archive_change_with_unchanged_metadata(self):
        assets = self.fixture()
        (self.root / "example/1.0.0/example.1.0.0.nupkg").write_bytes(b"other package bytes")
        with self.assertRaisesRegex(ValueError, "Archive changed"):
            verify.package_map(assets)

    def test_reject_different_origin_even_for_identical_bytes(self):
        assets = self.fixture()
        (self.root / "example/1.0.0/.nupkg.metadata").write_text(json.dumps({"source": "file:///other"}))
        with self.assertRaisesRegex(ValueError, "origin"):
            verify.package_map(assets)

    def test_reject_weak_audit_diagnostics_and_unverified_package_content(self):
        assets = self.fixture()
        for key, value in (("auditMode", "direct"), ("auditLevel", "high"), ("enableAudit", "false")):
            bad = copy.deepcopy(assets)
            bad["project"]["restore"]["restoreAuditProperties"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "audit"):
                verify.package_map(bad)
        with self.assertRaisesRegex(ValueError, "diagnostics"):
            verify.package_map(dict(assets, logs=[{"code": "NU1605"}]))
        assets["libraries"]["Example/1.0.0"]["sha512"] = "wrong"
        with self.assertRaisesRegex(ValueError, "content changed"):
            verify.package_map(assets)

    def test_runtime_and_resolution_must_match_even_after_restore(self):
        assets = self.fixture()
        expected = verify.graph_digest(verify.package_map(assets))
        (self.root / "obj").mkdir()
        (self.root / "obj/project.assets.json").write_text(json.dumps(assets))
        output = self.root / "bin/Release/net11.0"
        output.mkdir(parents=True)
        (output / "host.dll").write_bytes(b"synthetic assembly")
        graph = {"runtimeTarget": {"name": ".NETCoreApp,Version=v11.0"},
                 "libraries": {"Example/1.0.0": {"type": "package", "sha512": "sha512-content"}}}
        deps = output / "host.deps.json"
        deps.write_text(json.dumps(graph))
        inputs = self.root, "host", "net11.0"
        self.assertEqual(expected, verify.verify_project(*inputs, expected, joined=True)["packagesSha256"])
        with self.assertRaisesRegex(ValueError, "graph changed"):
            verify.verify_project(*inputs, "unreviewed", joined=True)
        graph["libraries"]["Example/1.0.0"]["sha512"] = "sha512-other"
        deps.write_text(json.dumps(graph))
        with self.assertRaisesRegex(ValueError, "runtime and restore"):
            verify.verify_project(*inputs, expected, joined=True)

    def test_reject_cross_framework_shared_assembly(self):
        output = self.root / "output"
        output.mkdir()
        for shared in verify.SHARED:
            name = verify.repository(shared)
            original = self.root / name / "src" / name / "bin/Release/net11.0" / (name + ".dll")
            original.parent.mkdir(parents=True)
            original.write_bytes(b"eleven")
            (output / original.name).write_bytes(b"eleven")
        self.assertEqual(2, len(verify.check_copies(output, self.root, "net11.0")))
        (output / "Legacy.Maliev.ServiceDefaults.dll").write_bytes(b"ten")
        with self.assertRaisesRegex(ValueError, "ServiceDefaults"):
            verify.check_copies(output, self.root, "net11.0")
