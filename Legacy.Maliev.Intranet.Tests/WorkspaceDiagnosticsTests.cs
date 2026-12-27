using System.Net;
using System.Net.Http.Json;
using Bunit;
using Legacy.Maliev.Intranet.Client.Features.Diagnostics.Pages;
using Legacy.Maliev.Intranet.Contracts;
using Microsoft.AspNetCore.Components;
using Microsoft.Extensions.DependencyInjection;

namespace Legacy.Maliev.Intranet.Tests;

public sealed class WorkspaceDiagnosticsTests
{
    [Theory]
    [InlineData("""{"items":null,"pageIndex":1,"totalPages":1,"totalRecords":0}""")]
    [InlineData("""{"items":[null],"pageIndex":1,"totalPages":1,"totalRecords":1}""")]
    [InlineData("""{"items":[{}],"pageIndex":1,"totalPages":1,"totalRecords":1}""")]
    [InlineData("""{"items":[],"pageIndex":1,"totalPages":1,"totalRecords":1}""")]
    [InlineData("""{"items":[],"pageIndex":2,"totalPages":1,"totalRecords":0}""")]
    public void InvalidPage_IsUnavailableInsteadOfAnEmptyOrPartialResult(string body)
    {
        using var handler = new DiagnosticHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json"),
        }));
        using var context = CreateContext(handler);
        var page = context.Render<ErrorReport>();

        Assert.Equal("Operational diagnostics are temporarily unavailable.", page.Find("[role=alert]").TextContent.Trim());
        Assert.DoesNotContain("No recent BFF failures", page.Markup, StringComparison.Ordinal);
        Assert.Empty(page.FindAll("tbody tr"));
        Assert.Equal(1, handler.Reads);
    }

    [Fact]
    public async Task Refresh_ClearsPreviousResultsThroughPendingAndDeniedStates()
    {
        var pending = new TaskCompletionSource<HttpResponseMessage>(TaskCreationOptions.RunContinuationsAsynchronously);
        using var handler = new DiagnosticHandler(read => read == 1 ? Task.FromResult(Success()) : pending.Task);
        using var context = CreateContext(handler);
        var page = context.Render<ErrorReport>();
        Assert.Contains("safe-reference-1", page.Markup, StringComparison.Ordinal);

        var refresh = page.Find("button[aria-label='Refresh']").ClickAsync();
        page.WaitForAssertion(() => Assert.Contains("Loading recent failures", page.Find("[role=status]").TextContent, StringComparison.Ordinal));
        Assert.DoesNotContain("safe-reference-1", page.Markup, StringComparison.Ordinal);
        pending.SetResult(new HttpResponseMessage(HttpStatusCode.Forbidden) { Content = new StringContent("untrusted response") });
        await refresh.WaitAsync(TimeSpan.FromSeconds(5));

        Assert.Equal("You do not have access to operational diagnostics.", page.Find("[role=alert]").TextContent.Trim());
        Assert.DoesNotContain("safe-reference-1", page.Markup, StringComparison.Ordinal);
        Assert.DoesNotContain("untrusted response", page.Markup, StringComparison.Ordinal);
        Assert.Empty(page.FindAll("button[aria-label='Refresh']"));
        Assert.Equal(2, handler.Reads);
    }

    [Fact]
    public void EmptyResult_DistinguishesZeroRecordsFromUnavailableData()
    {
        using var handler = new DiagnosticHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = JsonContent.Create(new DiagnosticEventPage([], 1, 1, 0, false, false)),
        }));
        using var context = CreateContext(handler);
        var page = context.Render<ErrorReport>();

        Assert.Contains("No recent BFF failures were recorded.", page.Markup, StringComparison.Ordinal);
        Assert.Contains("0 records", page.Markup, StringComparison.Ordinal);
        Assert.Empty(page.FindAll("[role=alert]"));
        Assert.True(page.Find("button[aria-label='Next']").HasAttribute("disabled"));
    }

    [Fact]
    public async Task SearchDuringARefresh_IgnoresTheSupersededRequest()
    {
        var late = new TaskCompletionSource<HttpResponseMessage>(TaskCreationOptions.RunContinuationsAsynchronously);
        using var handler = new DiagnosticHandler(read => read == 2 ? late.Task : Task.FromResult(Success(read)));
        using var context = CreateContext(handler);
        var navigation = context.Services.GetRequiredService<NavigationManager>();
        var page = context.Render<ErrorReport>();
        var pending = page.Find("button[aria-label='Refresh']").ClickAsync();
        page.WaitForAssertion(() => Assert.Equal(2, handler.Reads));

        await page.Find("input[type='search']").InputAsync("  งาน & QA  ");
        Assert.Equal("/Server/ErrorReport?search=%E0%B8%87%E0%B8%B2%E0%B8%99%20%26%20QA&sort=LogTimestamp_Descending&index=1&size=10",
            new Uri(navigation.Uri).PathAndQuery);
        page.WaitForAssertion(() => Assert.Contains("safe-reference-3", page.Markup, StringComparison.Ordinal));

        late.SetResult(Success(2));
        await pending.WaitAsync(TimeSpan.FromSeconds(5));
        Assert.DoesNotContain("safe-reference-2", page.Markup, StringComparison.Ordinal);
        Assert.Contains("safe-reference-3", page.Markup, StringComparison.Ordinal);
        Assert.Equal(3, handler.Reads);
    }

    private static BunitContext CreateContext(DiagnosticHandler handler)
    {
        var context = new BunitContext();
        context.Services.AddLocalization();
        context.Services.AddLogging();
        context.Services.AddSingleton(new HttpClient(handler) { BaseAddress = new("https://localhost/") });
        context.Services.GetRequiredService<NavigationManager>().NavigateTo("/Server/ErrorReport");
        return context;
    }

    private static HttpResponseMessage Success(int id = 1)
    {
        var item = new DiagnosticEventItem(id, "Error", "HTTP_503", "Requests", "/orders/{id}", $"safe-reference-{id}", DateTimeOffset.UnixEpoch);
        return new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = JsonContent.Create(new DiagnosticEventPage([item], 1, 1, 1, false, false)),
        };
    }

    private sealed class DiagnosticHandler(Func<int, Task<HttpResponseMessage>> respond) : HttpMessageHandler
    {
        public int Reads { get; private set; }

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Assert.Equal(HttpMethod.Get, request.Method);
            Assert.Equal("/bff/diagnostics/events", request.RequestUri?.AbsolutePath);
            return respond(++Reads);
        }
    }
}
