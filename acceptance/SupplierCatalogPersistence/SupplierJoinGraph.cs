extern alias Bff;
extern alias CatalogApi;
extern alias ProcurementApi;

using System.Diagnostics;
using System.Reflection;
using System.Runtime.Loader;
using System.Runtime.Versioning;
using System.Security.Cryptography;
using System.Text.Json;

namespace SupplierCatalogPersistence.Acceptance;

/// <summary>Checks the actual in-process hosts and their separate, framework-specific build outputs before allocating backends.</summary>
internal static class SupplierJoinGraph
{
    private const string Defaults = "Legacy.Maliev.ServiceDefaults";
    private const string Contracts = "Legacy.Maliev.CompatibilityContracts";
    private const string DefaultsRevision = "abfd1a32cd6b4e96cd7657eb662d90f0d3dd9de0";
    private const string ContractsRevision = "fe17b8cea8ace3eef5434f8b29c9038f5c975613";
    private const string Catalog = "f083e26ccaf74816041b298bd0e260ccc3c253f1";
    private const string Procurement = "4ec8614b540b14de3e898cb52439585940a15a8b";

    internal sealed record Artifact(string Name, string Target, string Revision, string Version, string Sha256,
        string? LoadedFrom = null);

    internal static IReadOnlyList<Artifact> Verify()
    {
        var candidate = Required("SUPPLIER_CANDIDATE_SHA");
        var root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../.."));
        var dependencies = Required("MalievWorkspaceRoot");
        if (!File.Exists(Path.Combine(root, "Legacy.Maliev.Intranet.slnx"))
            || candidate.Length != 40 || !candidate.All(char.IsAsciiHexDigit))
            throw new InvalidDataException("Missing or malformed Intranet candidate identity.");

        var artifacts = new List<Artifact>();
        var hosts = new[]
        {
            (typeof(Bff::Program).Assembly, root, "Legacy.Maliev.Intranet.Bff", "net11.0", candidate),
            (typeof(CatalogApi::Program).Assembly, Path.Combine(dependencies, "Legacy.Maliev.CatalogService"),
                "Legacy.Maliev.CatalogService.Api", "net10.0", Catalog),
            (typeof(ProcurementApi::Program).Assembly, Path.Combine(dependencies, "Legacy.Maliev.ProcurementService"),
                "Legacy.Maliev.ProcurementService.Api", "net10.0", Procurement),
        };
        var references = new[]
        {
            (Defaults, DefaultsRevision),
            (Contracts, ContractsRevision),
        };
        foreach (var (host, directory, name, target, revision) in hosts)
        {
            var output = Path.Combine(directory, name, "bin", "Release", target);
            var built = Read(output, name, target, revision);
            MatchLoaded(host, built);
            artifacts.Add(built with { LoadedFrom = Path.GetRelativePath(root, host.Location) });
            foreach (var (dependency, pin) in references)
            {
                var library = Read(Path.Combine(dependencies, dependency, "src", dependency, "bin", "Release", target),
                    dependency, target, pin);
                if (!StringComparer.Ordinal.Equals(library.Sha256, Digest(Path.Combine(output, dependency + ".dll"))))
                    throw new InvalidDataException($"Unexpected {dependency} copy in {name}.");
                if (!artifacts.Contains(library)) artifacts.Add(library);
            }
        }

        // All three entry points share one CLR load context. The joined host must resolve the approved
        // .NET 11 shared assemblies, even though the producers were separately compiled for .NET 10.
        foreach (var (dependency, _) in references)
        {
            var loaded = AssemblyLoadContext.Default.LoadFromAssemblyName(new AssemblyName(dependency));
            var binding = artifacts.Single(item => item.Name == dependency && item.Target == "net11.0");
            MatchLoaded(loaded, binding);
            artifacts[artifacts.IndexOf(binding)] = binding with { LoadedFrom = Path.GetRelativePath(root, loaded.Location) };
        }
        return artifacts;
    }

    internal static void MatchLoaded(Assembly loaded, Artifact expected)
    {
        if (AssemblyLoadContext.GetLoadContext(loaded) != AssemblyLoadContext.Default
            || loaded.GetName().Name != expected.Name
            || loaded.GetCustomAttribute<TargetFrameworkAttribute>()?.FrameworkName != Framework(expected.Target)
            || loaded.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion != expected.Version
            || !expected.Version.EndsWith("+" + expected.Revision, StringComparison.Ordinal)
            || Path.GetFullPath(loaded.Location) != Path.Combine(AppContext.BaseDirectory, expected.Name + ".dll")
            || !StringComparer.Ordinal.Equals(expected.Sha256, Digest(loaded.Location)))
            throw new InvalidDataException($"Unexpected loaded assembly for {expected.Name} ({expected.Target}).");
    }

    private static Artifact Read(string directory, string name, string target, string revision)
    {
        var file = Path.Combine(directory, name + ".dll");
        using var deps = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(directory, name + ".deps.json")));
        var version = FileVersionInfo.GetVersionInfo(file).ProductVersion;
        if (deps.RootElement.GetProperty("runtimeTarget").GetProperty("name").GetString() != Framework(target)
            || AssemblyName.GetAssemblyName(file).Name != name
            || version is null || !version.EndsWith("+" + revision, StringComparison.Ordinal))
            throw new InvalidDataException($"Unexpected build identity for {name} ({target}).");
        return new(name, target, revision, version, Digest(file));
    }

    private static string Framework(string target) => target switch
    {
        "net10.0" => ".NETCoreApp,Version=v10.0",
        "net11.0" => ".NETCoreApp,Version=v11.0",
        _ => throw new InvalidDataException("Unsupported supplier proof target."),
    };

    private static string Digest(string file)
    {
        using var stream = File.OpenRead(file);
        return Convert.ToHexStringLower(SHA256.HashData(stream));
    }

    private static string Required(string variable) =>
        Environment.GetEnvironmentVariable(variable) is { Length: > 0 } value
            ? value : throw new InvalidDataException($"Missing {variable} for supplier proof.");
}
