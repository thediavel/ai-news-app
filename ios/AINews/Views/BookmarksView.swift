import SwiftUI

struct BookmarksView: View {
    @Environment(BookmarkStore.self) private var bookmarks
    @State private var selected: NewsItem?

    var body: some View {
        NavigationStack {
            Group {
                if bookmarks.items.isEmpty {
                    ContentUnavailableView("No saved stories", systemImage: "bookmark",
                                           description: Text("Tap the bookmark on any card to save it here."))
                } else {
                    List {
                        ForEach(bookmarks.items) { item in
                            Button { selected = item } label: {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(item.title).font(.headline)
                                    Text("\(item.source) · \(item.category)")
                                        .font(.caption).foregroundStyle(.secondary)
                                }
                            }
                            .tint(.primary)
                            .swipeActions { Button("Remove", role: .destructive) { bookmarks.toggle(item) } }
                        }
                    }
                }
            }
            .navigationTitle("Saved")
            .sheet(item: $selected) { item in
                SafariView(url: item.url).ignoresSafeArea()
            }
        }
    }
}
