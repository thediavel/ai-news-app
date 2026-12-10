import Foundation
import Observation

/// Loads today's feed: network first, then the on-disk cache, then the bundled sample.
@Observable
@MainActor
final class FeedService {
    enum Source { case network, cache, sample }

    private(set) var feed: DailyFeed?
    private(set) var source: Source?
    private(set) var isLoading = false
    private(set) var lastError: String?

    private let cacheURL = URL.cachesDirectory.appending(path: "latest-feed.json")

    var categories: [String] {
        Array(Set(feed?.items.map(\.category) ?? [])).sorted()
    }

    func items(in category: String?) -> [NewsItem] {
        guard let items = feed?.items else { return [] }
        guard let category else { return items }
        return items.filter { $0.category == category }
    }

    func load() async {
        if feed == nil { loadFromCacheOrSample() }
        await refresh()
    }

    func refresh() async {
        isLoading = true
        defer { isLoading = false }
        do {
            var request = URLRequest(url: AppConfig.feedURL)
            request.cachePolicy = .reloadRevalidatingCacheData
            let (data, response) = try await URLSession.shared.data(for: request)
            if let http = response as? HTTPURLResponse, !(200..<300).contains(http.statusCode) {
                throw URLError(.badServerResponse)
            }
            let fresh = try JSONDecoder.feed.decode(DailyFeed.self, from: data)
            feed = fresh
            source = .network
            lastError = nil
            try? data.write(to: cacheURL, options: .atomic)
        } catch {
            lastError = "Couldn't refresh: \(error.localizedDescription)"
        }
    }

    private func loadFromCacheOrSample() {
        if let data = try? Data(contentsOf: cacheURL),
           let cached = try? JSONDecoder.feed.decode(DailyFeed.self, from: data) {
            feed = cached
            source = .cache
        } else if let url = Bundle.main.url(forResource: "SampleFeed", withExtension: "json"),
                  let data = try? Data(contentsOf: url),
                  let sample = try? JSONDecoder.feed.decode(DailyFeed.self, from: data) {
            feed = sample
            source = .sample
        }
    }
}
