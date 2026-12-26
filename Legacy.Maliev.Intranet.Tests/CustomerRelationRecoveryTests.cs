using System.Net;
using System.Net.Http.Json;
using Bunit;
using Legacy.Maliev.Intranet.Client.Features.Customers.Components;
using Legacy.Maliev.Intranet.Contracts;
using Microsoft.Extensions.DependencyInjection;

namespace Legacy.Maliev.Intranet.Tests;

public sealed class CustomerRelationRecoveryTests
{
    [Theory]
    [InlineData("changed")]
    [InlineData("unattached")]
    [InlineData("wrongCustomer")]
    [InlineData("wrongCompany")]
    [InlineData("wrongVersion")]
    [InlineData("permissionChange")]
    [InlineData("invalidProfile")]
    [InlineData("reloadUnavailable")]
    public async Task ExplicitReloadResolvesTheCurrentAttachmentAndNeverRepeatsCreation(string scenario)
    {
        using var transport = new RelationTransport(scenario);
        await using var context = new BunitContext();
        var page = await SaveCompanyAsync(context, transport, canUpdate: true);
        Assert.Contains("RelationReloadRequired", page.Markup, StringComparison.Ordinal);
        Assert.True(page.Find("form button[type=submit]").HasAttribute("disabled"));
        await page.Find("form").SubmitAsync();
        Assert.Equal(["new"], transport.Writes);
        Assert.Equal(2, transport.Reads.Count);

        await page.FindAll("button").Single(button => button.TextContent.Trim() == "ReloadRelation").ClickAsync();
        Assert.Equal(["new"], transport.Writes);
        Assert.Equal("/bff/customers/42/versioned", transport.Reads[2]);
        if (scenario != "changed")
        {
            Assert.Empty(page.FindAll("form"));
            Assert.DoesNotContain(transport.Reads.Skip(2), path => path.EndsWith("/new", StringComparison.Ordinal));
            Assert.Equal(1, transport.SessionReads);
            return;
        }

        Assert.Equal(["/bff/customers/42/versioned", "/bff/customers/42/relations/company/91"], transport.Reads.Skip(2));
        Assert.Equal("Reconciled company", page.Find("#relation-company-name").GetAttribute("value"));
        Assert.False(page.Find("form button[type=submit]").HasAttribute("disabled"));
        Assert.Equal(1, transport.SessionReads);
        await page.Find("#relation-company-name").InputAsync("Reviewed company");
        await page.Find("form").SubmitAsync();
        Assert.Equal(["new", "91"], transport.Writes);
        Assert.Equal(2, transport.SessionReads);
        Assert.Empty(page.FindAll("form"));
        Assert.Contains("RelationSaved_company", page.Markup, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("cancel")]
    [InlineData("createOnly")]
    [InlineData("transport")]
    [InlineData("forbidden")]
    [InlineData("authority")]
    public async Task UnresolvedCreationCannotBeReopenedOrWrittenAfterScopeLoss(string scenario)
    {
        using var transport = new RelationTransport(scenario);
        await using var context = new BunitContext();
        var page = await SaveCompanyAsync(context, transport, canUpdate: scenario != "createOnly");
        if (scenario == "authority")
        {
            transport.Revision++;
            page.Render();
        }
        if (scenario != "cancel")
            Assert.DoesNotContain(page.FindAll("button"), button => button.TextContent.Trim() == "ReloadRelation");
        await page.FindAll("button").Single(button => button.TextContent.Trim() == "Cancel").ClickAsync();
        await page.Find(".customer-relations__actions button").ClickAsync();
        Assert.Empty(page.FindAll("form"));
        Assert.Contains("RelationOutcomeUnknown", page.Markup, StringComparison.Ordinal);
        Assert.Equal(2, transport.Reads.Count);
        Assert.Equal(1, transport.SessionReads);
        Assert.Equal(["new"], transport.Writes);
    }

    private static async Task<IRenderedComponent<CustomerRelations>> SaveCompanyAsync(
        BunitContext context, RelationTransport transport, bool canUpdate)
    {
        context.Services.AddSingleton(new HttpClient(transport) { BaseAddress = new("https://localhost/") });
        context.JSInterop.Mode = JSRuntimeMode.Loose;
        var permissions = new List<string> { "legacy-customer.customers.read", "legacy-customer.customers.update", "legacy-customer.companies.create" };
        if (canUpdate) permissions.AddRange(["legacy-customer.companies.read", "legacy-customer.companies.update"]);
        var page = context.Render<CustomerRelations>(parameters => parameters
            .Add(component => component.Customer, transport.Profile)
            .Add(component => component.Permissions, permissions)
            .Add(component => component.AuthorizationRevision, () => transport.Revision)
            .Add(component => component.Localize, key => key));
        await page.Find(".customer-relations__actions button").ClickAsync();
        await page.Find("#relation-company-name").InputAsync("Synthetic new company");
        await page.Find("form").SubmitAsync();
        Assert.Equal(["new"], transport.Writes);
        Assert.Equal(1, transport.SessionReads);
        return page;
    }

    private sealed class RelationTransport(string scenario) : HttpMessageHandler
    {
        public long Revision { get; set; } = 12;
        public CustomerDetail Profile { get; } = new(42, "Synthetic", "Customer", "Synthetic Customer", null, null, null,
            "synthetic@example.invalid", null, null, null, null, null, null, null, null, null);
        public List<string> Reads { get; } = [];
        public List<string> Writes { get; } = [];
        public int SessionReads { get; private set; }
        private static string RelationVersion(char value) => '"' + new string(value, 64) + '"';

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token)
        {
            var path = request.RequestUri!.PathAndQuery;
            Assert.True(request.RequestUri.IsLoopback);
            var reconciling = Writes.Count != 0;
            var version = reconciling ? "\"00000002\"" : "\"00000001\"";
            var etag = RelationVersion(reconciling ? 'b' : 'a');
            var target = reconciling ? "91" : "new";
            if (request.Method == HttpMethod.Get && path == "/bff/session")
            {
                SessionReads++;
                return new(HttpStatusCode.OK)
                {
                    Content = JsonContent.Create(new EmployeeSessionSummary(true, "employee", "Synthetic", ["Employee"], "synthetic", 7, []))
                };
            }
            if (request.Method == HttpMethod.Get)
            {
                Reads.Add(path);
                if (path == "/bff/customers/42/versioned")
                {
                    if (reconciling && scenario == "reloadUnavailable") return new(HttpStatusCode.ServiceUnavailable);
                    var profile = reconciling && scenario != "unattached"
                        ? Profile with { Id = scenario == "invalidProfile" ? 43 : 42, CompanyId = 91 }
                        : Profile;
                    return Versioned(new(HttpStatusCode.OK) { Content = JsonContent.Create(profile) }, version);
                }
                Assert.Equal("/bff/customers/42/relations/company/" + target, path);
                if (reconciling && scenario == "permissionChange") Revision++;
                var company = reconciling ? new CustomerCompanyDetail(scenario == "wrongCompany" ? 92 : 91,
                    "Reconciled company", null, null, null, null) : null;
                var value = new CustomerRelationDetail(reconciling && scenario == "wrongCustomer" ? 43 : 42,
                    reconciling ? 91 : null, company, null);
                var response = Versioned(new(HttpStatusCode.OK) { Content = JsonContent.Create(value) }, etag);
                response.Headers.Add("X-Customer-ETag", reconciling && scenario == "wrongVersion" ? "\"00000001\"" : version);
                return response;
            }
            Assert.Equal(HttpMethod.Put, request.Method);
            Assert.Equal("/bff/customers/42/relations/company/" + target, path);
            Assert.Equal("synthetic", Assert.Single(request.Headers.GetValues("X-CSRF-TOKEN")));
            Assert.Equal(version, Assert.Single(request.Headers.GetValues("X-Customer-If-Match")));
            Assert.Equal(etag, Assert.Single(request.Headers.GetValues("If-Match")));
            Assert.Equal(reconciling ? "Reviewed company" : "Synthetic new company",
                (await request.Content!.ReadFromJsonAsync<CustomerCompanyEdit>(token))!.Name);
            Writes.Add(target);
            if (!reconciling)
            {
                if (scenario == "transport") throw new HttpRequestException("Unconfirmed synthetic response");
                return new(scenario == "forbidden" ? HttpStatusCode.Forbidden : HttpStatusCode.ServiceUnavailable);
            }
            var saved = Versioned(new(HttpStatusCode.NoContent), RelationVersion('c'));
            saved.Headers.Add("X-Customer-ETag", "\"00000003\"");
            saved.Headers.Add("X-Relation-Id", "91");
            return saved;
        }

        private static HttpResponseMessage Versioned(HttpResponseMessage response, string etag)
        {
            response.Headers.ETag = new(etag);
            return response;
        }
    }
}
