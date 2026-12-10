import SwiftUI

/// Full-screen cards, one story per page, swipe up for the next (Inshorts-style).
struct FeedView: View {
    @Environment(FeedService.self) private var feed
    @State private var category: String?
    @State private var currentID: String?

    private var items: [NewsItem] { feed.items(in: category) }

    var body: some View {
        NavigationStack {
            Group {
                if items.isEmpty {
                    emptyState
                } else {
                    cards
                }
            }
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) { categoryMenu }
                ToolbarItem(placement: .topBarTrailing) { positionLabel }
            }
        }
    }

    private var cards: some View {
        ScrollView(.vertical) {
            LazyVStack(spacing: 0) {
                ForEach(items) { item in
                    NewsCardView(item: item)
                        .containerRelativeFrame([.horizontal, .vertical])
                        .id(item.id)
                }
            }
            .scrollTargetLayout()
        }
        .scrollTargetBehavior(.paging)
        .scrollPosition(id: $currentID)
        .scrollIndicators(.hidden)
        .refreshable { await feed.refresh() }
        .onChange(of: category) { currentID = items.first?.id }
    }

    private var emptyState: some View {
        ContentUnavailableView {
            Label(feed.isLoading ? "Loading today's AI news…" : "No stories yet",
                  systemImage: "newspaper")
        } description: {
            Text(feed.lastError ?? "Pull to refresh or check back later.")
        } actions: {
            Button("Retry") { Task { await feed.refresh() } }
        }
    }

    private var categoryMenu: some View {
        Menu {
            Button("All stories") { category = nil }
            Divider()
            ForEach(feed.categories, id: \.self) { name in
                Button(name) { category = name }
            }
        } label: {
            Label(category ?? "All", systemImage: "line.3.horizontal.decrease.circle")
        }
        .accessibilityIdentifier("categoryMenu")
    }

    @ViewBuilder private var positionLabel: some View {
        if let id = currentID ?? items.first?.id,
           let index = items.firstIndex(where: { $0.id == id }) {
            Text("\(index + 1)/\(items.count)")
                .font(.footnote.monospacedDigit())
                .foregroundStyle(.secondary)
        }
    }

    private var title: String {
        guard let date = feed.feed?.date else { return "AI Daily" }
        return "AI Daily · \(date)"
    }
}
