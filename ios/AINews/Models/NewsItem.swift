import Foundation

/// Mirrors the JSON published by backend/ainews/models.py (DailyFeed / NewsItem).
struct DailyFeed: Codable, Equatable {
    let schemaVersion: Int
    let date: String
    let generatedAt: Date
    let ranking: String
    let items: [NewsItem]
}

struct NewsItem: Codable, Identifiable, Hashable {
    let id: String
    let rank: Int
    let title: String
    let summary: String
    let url: URL
    let source: String
    let publishedAt: Date
    let imageUrl: URL?
    let category: String
    let alsoCoveredBy: [String]
}

extension JSONDecoder {
    /// snake_case keys, ISO-8601 dates with or without fractional seconds.
    static let feed: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        decoder.dateDecodingStrategy = .custom { decoder in
            let raw = try decoder.singleValueContainer().decode(String.self)
            let withFraction = ISO8601DateFormatter()
            withFraction.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
            if let date = withFraction.date(from: raw) ?? ISO8601DateFormatter().date(from: raw) {
                return date
            }
            throw DecodingError.dataCorrupted(.init(codingPath: decoder.codingPath,
                                                    debugDescription: "Bad date: \(raw)"))
        }
        return decoder
    }()
}

extension JSONEncoder {
    static let feed: JSONEncoder = {
        let encoder = JSONEncoder()
        encoder.keyEncodingStrategy = .convertToSnakeCase
        encoder.dateEncodingStrategy = .iso8601
        return encoder
    }()
}
