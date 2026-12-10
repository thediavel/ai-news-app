import SwiftUI

@main
struct AINewsApp: App {
    @State private var feed = FeedService()
    @State private var bookmarks = BookmarkStore()

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(feed)
                .environment(bookmarks)
                .task { await feed.load() }
        }
    }
}

struct RootView: View {
    var body: some View {
        TabView {
            FeedView()
                .tabItem { Label("Today", systemImage: "sparkles.rectangle.stack") }
            BookmarksView()
                .tabItem { Label("Saved", systemImage: "bookmark") }
        }
    }
}
