import XCTest

/// Drives the app through its main screens and saves a screenshot of each.
/// Screenshots go to $SCREENSHOT_DIR (set via TEST_RUNNER_SCREENSHOT_DIR) and
/// are also attached to the test result.
final class ScreenshotTests: XCTestCase {
    private var app: XCUIApplication!

    override func setUp() {
        continueAfterFailure = false
        app = XCUIApplication()
        app.launchArguments += ["-resetBookmarks"]
        app.launch()
    }

    func testCaptureMainScreens() {
        let bookmark = app.buttons["bookmarkButton"]
        XCTAssertTrue(bookmark.waitForExistence(timeout: 20), "feed never loaded")
        sleep(3) // let the hero image load
        snap("01-feed-card")

        tapVisible(bookmark)
        app.swipeUp()
        sleep(2)
        snap("02-next-card")
        tapVisible(bookmark)
        app.swipeUp()
        sleep(1)
        tapVisible(bookmark)

        app.buttons["categoryMenu"].tap()
        sleep(1)
        snap("03-category-menu")
        let category = app.buttons["Models & Research"]
        if category.waitForExistence(timeout: 3) {
            category.tap()
            sleep(2)
            snap("04-filtered-feed")
        }

        app.tabBars.buttons["Saved"].tap()
        sleep(1)
        snap("05-saved-tab")
    }

    /// Cards are pages in a lazy stack, so neighbours exist off-screen too.
    private func tapVisible(_ query: XCUIElement) {
        let matches = app.buttons.matching(identifier: query.identifier)
        for i in 0..<matches.count where matches.element(boundBy: i).isHittable {
            matches.element(boundBy: i).tap()
            return
        }
        XCTFail("no visible \(query.identifier)")
    }

    private func snap(_ name: String) {
        let shot = XCUIScreen.main.screenshot()
        let attachment = XCTAttachment(screenshot: shot)
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
        if let dir = ProcessInfo.processInfo.environment["SCREENSHOT_DIR"] {
            try? shot.pngRepresentation.write(to: URL(fileURLWithPath: dir).appendingPathComponent("\(name).png"))
        }
    }
}
