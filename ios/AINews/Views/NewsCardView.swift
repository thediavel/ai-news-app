import SwiftUI

struct NewsCardView: View {
    let item: NewsItem
    @Environment(BookmarkStore.self) private var bookmarks
    @State private var showArticle = false

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            heroImage
                .frame(maxWidth: .infinity)
                .frame(height: 240)
                .clipped()

            VStack(alignment: .leading, spacing: 12) {
                HStack {
                    Text(item.category.uppercased())
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(.tint)
                    Spacer()
                    Text("#\(item.rank)")
                        .font(.caption.monospacedDigit())
                        .foregroundStyle(.secondary)
                }

                Text(item.title)
                    .font(.title2.weight(.bold))
                    .fixedSize(horizontal: false, vertical: true)

                Text(item.summary)
                    .font(.body)
                    .foregroundStyle(.primary.opacity(0.85))
                    .lineSpacing(3)
                    .fixedSize(horizontal: false, vertical: true)

                Spacer(minLength: 0)

                sourceLine
                actions
            }
            .padding(20)
        }
        .background(Color(.systemBackground))
        .sheet(isPresented: $showArticle) {
            SafariView(url: item.url).ignoresSafeArea()
        }
    }

    @ViewBuilder private var heroImage: some View {
        if let url = item.imageUrl {
            AsyncImage(url: url) { phase in
                if let image = phase.image {
                    image.resizable().scaledToFill()
                } else {
                    placeholder
                }
            }
        } else {
            placeholder
        }
    }

    private var placeholder: some View {
        LinearGradient(colors: [.indigo, .purple, .pink],
                       startPoint: .topLeading, endPoint: .bottomTrailing)
            .overlay(Image(systemName: "sparkles").font(.system(size: 48)).foregroundStyle(.white.opacity(0.8)))
    }

    private var sourceLine: some View {
        HStack(spacing: 4) {
            Text(item.source).fontWeight(.semibold)
            if !item.alsoCoveredBy.isEmpty {
                Text("+\(item.alsoCoveredBy.count) more")
            }
            Text("·")
            Text(item.publishedAt, format: .relative(presentation: .named))
        }
        .font(.footnote)
        .foregroundStyle(.secondary)
    }

    private var actions: some View {
        HStack {
            Button { showArticle = true } label: {
                Label("Read full story", systemImage: "safari")
            }
            .buttonStyle(.borderedProminent)

            Spacer()

            Button { bookmarks.toggle(item) } label: {
                Image(systemName: bookmarks.contains(item) ? "bookmark.fill" : "bookmark")
            }
            .accessibilityLabel(bookmarks.contains(item) ? "Remove bookmark" : "Bookmark")
            .accessibilityIdentifier("bookmarkButton")

            ShareLink(item: item.url, subject: Text(item.title), message: Text(item.summary)) {
                Image(systemName: "square.and.arrow.up")
            }
            .accessibilityLabel("Share")
        }
        .font(.title3)
    }
}
