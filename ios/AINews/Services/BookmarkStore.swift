import Foundation
import Observation

/// Saved stories, persisted as JSON in UserDefaults (fine for an MVP-sized list).
@Observable
@MainActor
final class BookmarkStore {
    private(set) var items: [NewsItem] = []
    private let key = "bookmarks.v1"

    init() {
        if ProcessInfo.processInfo.arguments.contains("-resetBookmarks") {
            UserDefaults.standard.removeObject(forKey: key)
        }
        if let data = UserDefaults.standard.data(forKey: key),
           let saved = try? JSONDecoder.feed.decode([NewsItem].self, from: data) {
            items = saved
        }
    }

    func contains(_ item: NewsItem) -> Bool { items.contains { $0.id == item.id } }

    func toggle(_ item: NewsItem) {
        if let index = items.firstIndex(where: { $0.id == item.id }) {
            items.remove(at: index)
        } else {
            items.insert(item, at: 0)
        }
        if let data = try? JSONEncoder.feed.encode(items) {
            UserDefaults.standard.set(data, forKey: key)
        }
    }
}
