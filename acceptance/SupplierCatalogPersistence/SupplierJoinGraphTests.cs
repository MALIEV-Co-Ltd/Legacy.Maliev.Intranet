using System.Reflection;
using System.Runtime.Loader;
using System.Text.Json;
using Xunit.Abstractions;

namespace SupplierCatalogPersistence.Acceptance;

public sealed class SupplierJoinGraphTests(ITestOutputHelper output)
{
    [Fact]
    public void ApplicationAndProducerBuilds_MatchLoadedJoin()
    {
        var artifacts = SupplierJoinGraph.Verify();
        Assert.Equal(7, artifacts.Count);
        var receipt = JsonSerializer.Serialize(new
        {
            schema = 1,
            project = typeof(SupplierJoinGraphTests).Assembly.GetName().Name,
            candidate = artifacts.Single(item => item.Name == "Legacy.Maliev.Intranet.Bff").Revision,
            artifacts,
        }, new JsonSerializerOptions { WriteIndented = true });
        File.WriteAllText(Path.Combine(AppContext.BaseDirectory, "supplier-join-graph.json"), receipt);
        output.WriteLine(receipt);
    }

    [Theory]
    [InlineData("Legacy.Maliev.ServiceDefaults", "ee2e4322d12b09570d7e6c717eca5781996062fa")]
    [InlineData("Legacy.Maliev.CompatibilityContracts", "99529ad665503b227184c0baa946ad4e62db978a")]
    public void SharedAssembly_RejectsMixedTargetOrHistoricalRevision(string name, string historicalRevision)
    {
        var artifacts = SupplierJoinGraph.Verify();
        var application = artifacts.Single(item => item.Name == name && item.Target == "net11.0");
        var producer = artifacts.Single(item => item.Name == name && item.Target == "net10.0");
        var loaded = AssemblyLoadContext.Default.LoadFromAssemblyName(new AssemblyName(name));
        Assert.NotEqual(application.Sha256, producer.Sha256);
        Assert.Throws<InvalidDataException>(() => SupplierJoinGraph.MatchLoaded(loaded, application with { Sha256 = producer.Sha256 }));
        Assert.Throws<InvalidDataException>(() => SupplierJoinGraph.MatchLoaded(loaded, application with { Revision = historicalRevision }));
    }
}
