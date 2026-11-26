// Copyright © 2026 Jonas Frey. All rights reserved.

import XCTest

@MainActor
final class MarketingCaptureTests: XCTestCase {
    func testCSVWalkthrough() throws {
        try XCTSkipUnless(ProcessInfo.processInfo.environment["MOVIE_DB_MARKETING_CAPTURE"] == "1")
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["--uitesting"]
        let fixture = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "SampleWatchlist", withExtension: "csv"))
        app.launchEnvironment["MOVIE_DB_CAPTURE_CSV"] = try String(contentsOf: fixture, encoding: .utf8)
        app.launch()

        tap(app, "tab-settings")
        let entry = app.buttons["title-csv-import"].firstMatch
        for _ in 0..<8 where !entry.isHittable { app.swipeUp() }
        XCTAssertTrue(entry.isHittable)
        entry.tap()

        let match = waitForButton(app, "title-import-match")
        hold("mapping", seconds: 5)
        match.tap()

        let next = waitForButton(app, "title-import-review-continue", timeout: 90)
        let firstMatch = waitForButton(app, "title-import-include-2")
        XCTContext.runActivity(named: marker("review")) { _ in
            Thread.sleep(forTimeInterval: 2.5)
            if !firstMatch.isSelected {
                firstMatch.tap()
            }
            Thread.sleep(forTimeInterval: 3.5)
        }
        XCTAssertTrue(next.isEnabled, "The sample CSV must produce an importable match")
        let review = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        review.name = "CSV Review"
        review.lifetime = .keepAlways
        add(review)
        next.tap()

        let confirm = waitForButton(app, "title-import-confirm")
        hold("confirm", seconds: 4)
        confirm.tap()
        let finish = waitForButton(app, "title-import-finish", timeout: 90)
        hold("summary", seconds: 5)
        finish.tap()

        tap(app, "tab-library")
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS[c] %@", "Matrix"))
            .firstMatch.waitForExistence(timeout: 15))
        hold("library", seconds: 6)
    }

    private func tap(_ app: XCUIApplication, _ identifier: String) {
        waitForButton(app, identifier).tap()
    }

    private func waitForButton(
        _ app: XCUIApplication,
        _ identifier: String,
        timeout: TimeInterval = 15
    ) -> XCUIElement {
        let button = app.buttons[identifier].firstMatch
        XCTAssertTrue(button.waitForExistence(timeout: timeout), "Missing capture control: \(identifier)")
        return button
    }

    /// Marks stable footage in wall-clock time shared with the host recorder.
    private func hold(_ stage: String, seconds: UInt32) {
        XCTContext.runActivity(named: marker(stage)) { _ in
            Thread.sleep(forTimeInterval: Double(seconds))
        }
    }

    private func marker(_ stage: String) -> String {
        "MOVIE_DB_CAPTURE \(stage) \(Date.now.timeIntervalSince1970)"
    }
}
