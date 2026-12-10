import Foundation

enum AppConfig {
    /// Where the pipeline publishes the daily feed (GitHub Pages by default).
    /// Replace with your own URL, e.g. https://<user>.github.io/<repo>/latest.json
    static let feedURL = URL(string: "https://thediavel.github.io/ai-news-app/latest.json")!
}
