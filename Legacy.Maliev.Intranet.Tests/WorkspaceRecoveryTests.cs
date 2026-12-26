using System.Net;
using Bunit;
using Legacy.Maliev.Intranet.Client;
using Legacy.Maliev.Intranet.Client.Pages;
using Legacy.Maliev.Intranet.Client.Shared.Components;
using Microsoft.AspNetCore.Components;
using Microsoft.Extensions.DependencyInjection;

namespace Legacy.Maliev.Intranet.Tests;

public sealed class WorkspaceRecoveryTests
{
    [Theory]
    [InlineData("[]")]
    [InlineData("null")]
    [InlineData("42")]
    [InlineData("{\"pageReference\":null}")]
    [InlineData("{\"pageReference\":\"a\\nb\"}")]
    [InlineData("{\"pageReference\":\"\\uD800\"}")]
    [InlineData("{\"pageReference\":")]
    public void InvalidReferenceResponse_KeepsRecoveryAvailable(string payload)
    {
        using var context = new BunitContext();
        using var handler = new PendingResponse("/bff/error-context");
        context.Services.AddLocalization();
        context.Services.AddSingleton(new HttpClient(handler) { BaseAddress = new("https://localhost/") });
        context.Services.GetRequiredService<NavigationManager>().NavigateTo("/Error?code=503&incidentId=forged-reference");
        handler.Complete(payload);

        var page = context.Render<Error>();

        var alert = page.Find("[role='alert']");
        Assert.Contains("503", alert.TextContent, StringComparison.Ordinal);
        Assert.DoesNotContain("forged-reference", page.Markup, StringComparison.Ordinal);
        Assert.Equal("503", Assert.Single(page.FindAll("code")).TextContent);
        Assert.False(string.IsNullOrWhiteSpace(page.Find("a[href='/Dashboard']").TextContent));
        Assert.Equal(1, handler.Reads);
    }

    [Theory]
    [InlineData("https://example.invalid/")]
    [InlineData("//example.invalid/")]
    [InlineData("/\\example.invalid/")]
    [InlineData("/\r/login")]
    public void RecoveryActions_RejectNonLocalDestinations(string destination)
    {
        using var context = new BunitContext();

        Assert.Throws<ArgumentException>(() => context.Render<WorkspaceActionLink>(parameters => parameters
            .Add(link => link.Href, destination)
            .AddChildContent("Continue")));
    }

    [Fact]
    public async Task PendingEmployeeSession_AnnouncesProgressThenRedirectsToSignIn()
    {
        using var context = new BunitContext();
        using var handler = new PendingResponse("/bff/session");
        context.Services.AddLocalization();
        context.Services.AddLogging();
        context.Services.AddSingleton(new HttpClient(handler) { BaseAddress = new("https://localhost/") });
        context.Services.AddScoped<EmployeeSessionClient>();
        var navigation = context.Services.GetRequiredService<NavigationManager>();
        navigation.NavigateTo("/Index");
        var page = context.Render<Home>();

        var status = page.Find("[role='status']");
        Assert.False(string.IsNullOrWhiteSpace(status.TextContent));
        Assert.Equal("/Index", new Uri(navigation.Uri).AbsolutePath);

        var redirected = new TaskCompletionSource<string>(TaskCreationOptions.RunContinuationsAsynchronously);
        navigation.LocationChanged += (_, args) => redirected.TrySetResult(args.Location);
        handler.Complete("{\"isAuthenticated\":false,\"roles\":[],\"permissions\":[]}");
        var location = await redirected.Task.WaitAsync(TimeSpan.FromSeconds(5));
        Assert.Equal("/Login?returnUrl=%2FIndex", new Uri(location).PathAndQuery);
        Assert.Equal(1, handler.Reads);
    }

    private sealed class PendingResponse(string path) : HttpMessageHandler
    {
        private readonly TaskCompletionSource<HttpResponseMessage> _response =
            new(TaskCreationOptions.RunContinuationsAsynchronously);

        public int Reads { get; private set; }

        public void Complete(string payload) => _response.SetResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(payload, System.Text.Encoding.UTF8, "application/json"),
        });

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Assert.Equal(HttpMethod.Get, request.Method);
            Assert.Equal(path, request.RequestUri?.PathAndQuery);
            Reads++;
            return _response.Task.WaitAsync(cancellationToken);
        }
    }
}
