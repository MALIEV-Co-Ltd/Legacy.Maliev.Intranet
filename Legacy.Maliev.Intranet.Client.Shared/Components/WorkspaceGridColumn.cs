using Microsoft.AspNetCore.Components;

namespace Legacy.Maliev.Intranet.Client.Shared.Components;

public sealed record WorkspaceGridColumn<TItem>(
    string Key,
    string Heading,
    Func<TItem, string> Value,
    bool Sortable = false,
    bool Hideable = true,
    bool Monospace = false,
    bool ShowFullValue = false,
    RenderFragment<TItem>? Cell = null);

/// <summary>A single server query with a one-based page index. The owning feature maps sort keys to its contract.</summary>
public sealed record WorkspaceGridQuery(
    string Search,
    string? SortKey,
    bool Descending,
    int PageIndex,
    int PageSize);
