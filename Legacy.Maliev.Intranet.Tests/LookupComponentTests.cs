using System.Net;
using System.Net.Http.Json;
using Bunit;
using Legacy.Maliev.Intranet.Client.Shared.Components;
using Legacy.Maliev.Intranet.Client.Shared.Infrastructure;
using Legacy.Maliev.Intranet.Contracts;
using Microsoft.Extensions.DependencyInjection;

namespace Legacy.Maliev.Intranet.Tests;

public sealed class LookupComponentTests : BunitContext
{
    public LookupComponentTests()
    {
        Services.AddLocalization();
        JSInterop.Mode = JSRuntimeMode.Loose;
    }

    [Fact]
    public void NonThaiManualAddressDoesNotLaunchLookupRequests()
    {
        using var handler = new Handler();
        Services.AddSingleton(new HttpClient(handler) { BaseAddress = new("https://intranet.test") });
        var cut = Render<LookupAddressAssist>(parameters => parameters.Add(x => x.Id, "address").Add(x => x.CountryKey, "foreign"));
        Assert.Empty(cut.FindAll("input[type=text]"));
        Assert.Equal(0, handler.Calls);
    }

    [Fact]
    public async Task UnavailableSearchKeepsManualEntryAndAccessibleStatus()
    {
        var cut = Render<LookupSearchField<string>>(parameters => parameters
            .Add(x => x.Id, "company")
            .Add(x => x.Label, "Company")
            .Add(x => x.Display, x => x)
            .Add(x => x.MinimumLength, 2)
            .Add(x => x.Search, (_, _, _) => Task.FromException<LookupSearchPage<string>>(new LookupRequestException(HttpStatusCode.ServiceUnavailable))));
        await cut.Find("#company").InputAsync("test");
        cut.WaitForAssertion(() => Assert.Contains("unavailable", cut.Find("[role=status]").TextContent));
        Assert.False(cut.Find("input").HasAttribute("disabled"));
        Assert.Equal("company", cut.Find("label").GetAttribute("for"));
    }

    [Fact]
    public async Task Search_MergesMatchingPagesAndRequiresDeliberateChoice()
    {
        var choices = new List<string>();
        var cursors = new List<string?>();
        var cut = Render<LookupSearchField<string>>(parameters => parameters
            .Add(x => x.Id, "company")
            .Add(x => x.Label, "Company")
            .Add(x => x.Display, item => item)
            .Add(x => x.MinimumLength, 2)
            .Add(x => x.Search, (query, cursor, _) =>
            {
                Assert.Equal("QA", query);
                cursors.Add(cursor);
                return Task.FromResult(cursor is null
                    ? new LookupSearchPage<string>(["QA One", "QA Two"], "v1", true, "next")
                    : new LookupSearchPage<string>(["QA Two", "QA Three"], "v1", false, null));
            })
            .Add(x => x.ValueChanged, (string value) => choices.Add(value)));
        Assert.True(cut.Find("#company-results").HasAttribute("disabled"));
        await cut.Find("#company").InputAsync("Q");
        Assert.Empty(cursors);

        await cut.Find("#company").InputAsync(" QA ");
        Assert.False(cut.Find("#company-results").HasAttribute("disabled"));
        Assert.Equal("Company results", cut.Find("label[for='company-results']").TextContent.Trim());
        Assert.Equal("128", cut.Find("#company").GetAttribute("maxlength"));
        Assert.Empty(choices);
        await cut.Find("button").ClickAsync();

        Assert.Equal(new string?[] { null, "next" }, cursors);
        Assert.Equal(new[] { "QA One", "QA Two", "QA Three" },
            cut.FindAll("select option:not([disabled])").Select(option => option.TextContent));
        Assert.Equal("3 results available.", cut.Find("[role=status]").TextContent);
        Assert.Empty(cut.FindAll("button"));
        Assert.Empty(choices);
        var option = cut.FindAll("select option:not([disabled])").Last();
        await cut.Find("#company-results").ChangeAsync(option.GetAttribute("value"));
        Assert.Equal("QA Three", Assert.Single(choices));
    }

    [Fact]
    public async Task ChangedDataset_DropsPriorCandidatesAndRequiresAnotherSearch()
    {
        var choices = new List<string>();
        var cut = Render<LookupSearchField<string>>(parameters => parameters
            .Add(x => x.Id, "address")
            .Add(x => x.Label, "Address")
            .Add(x => x.Display, item => item)
            .Add(x => x.MinimumLength, 2)
            .Add(x => x.Search, (_, cursor, _) => Task.FromResult(cursor is null
                ? new LookupSearchPage<string>(["First address"], "v1", true, "next")
                : new LookupSearchPage<string>(["Changed address"], "v2", false, null)))
            .Add(x => x.ValueChanged, (string value) => choices.Add(value)));
        await cut.Find("#address").InputAsync("Road");
        Assert.Contains("First address", cut.Markup, StringComparison.Ordinal);
        await cut.Find("button").ClickAsync();

        Assert.Equal("The dataset changed. Search again.", cut.Find("[role=status]").TextContent);
        Assert.True(cut.Find("#address-results").HasAttribute("disabled"));
        Assert.Empty(cut.FindAll("select option:not([disabled])"));
        Assert.Empty(cut.FindAll("button"));
        Assert.Empty(choices);
    }

    [Fact]
    public async Task CompanyTaxMode_ClearsTheOldQueryAndRequiresThirteenCharacters()
    {
        using var handler = new Handler();
        Services.AddSingleton(new HttpClient(handler) { BaseAddress = new("https://intranet.test") });
        var cut = Render<LookupCompanyAssist>(parameters => parameters.Add(x => x.Id, "company"));
        await cut.Find("#company").InputAsync("x");
        await cut.Find("#company-tax-id").ChangeAsync(true);
        Assert.Empty(cut.Find("#company").GetAttribute("value") ?? string.Empty);
        await cut.Find("#company").InputAsync("012345678901");
        Assert.Equal("Enter at least 13 characters.", cut.Find("[role=status]").TextContent);
        Assert.Equal(0, handler.Calls);
    }

    private sealed class Handler : HttpMessageHandler
    {
        public int Calls { get; private set; }
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Calls++;
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = JsonContent.Create(new LookupAddressPage("v1", [], false, null)) });
        }
    }
}
