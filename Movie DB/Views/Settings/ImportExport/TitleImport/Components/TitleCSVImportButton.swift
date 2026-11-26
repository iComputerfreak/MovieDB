// Copyright © 2026 Jonas Frey. All rights reserved.

import OSLog
import SwiftUI
import UniformTypeIdentifiers

/// Starts title-based CSV import from settings after enforcing the free-library entry constraint.
struct TitleCSVImportButton: View {
    @Binding var config: SettingsViewModel
    @State private var isPickingFile = false
    @State private var workflow: TitleImportWorkflow?

    var body: some View {
        Button(action: beginFileSelection) {
            SettingsActionLabel(
                title: Strings.TitleImport.settingsAction,
                systemImage: "text.magnifyingglass",
                tint: .teal
            )
        }
        .accessibilityIdentifier("title-csv-import")
        .fileImporter(isPresented: $isPickingFile, allowedContentTypes: [.commaSeparatedText]) { result in
            do {
                workflow = TitleImportWorkflow(fileURL: try result.get())
            } catch {
                Logger.importExport.error("Error picking title import file: \(error, privacy: .public)")
            }
        }
        .fullScreenCover(item: $workflow) { workflow in
            TitleImportFlowView(workflow: workflow)
        }
    }

    /// Opens the file picker or presents Pro information when the free library is already full.
    private func beginFileSelection() {
        if !StoreManager.shared.hasPurchasedPro,
           (MediaLibrary.shared.mediaCount() ?? 0) >= JFLiterals.nonProMediaLimit {
            config.isShowingProInfo = true
        } else {
            #if DEBUG
            if CommandLine.launchArguments.contains(.uiTesting),
               let csv = ProcessInfo.processInfo.environment["MOVIE_DB_CAPTURE_CSV"] {
                do {
                    let fixture = TitleImportWorkflow(fileURL: .temporaryDirectory)
                    fixture.preflight = try TitleImportCSVParser().parse(string: csv)
                    fixture.stage = .preflight
                    workflow = fixture
                } catch {
                    Logger.importExport.error("Invalid capture CSV: \(error, privacy: .public)")
                }
                return
            }
            #endif
            isPickingFile = true
        }
    }
}

#if DEBUG
#Preview {
    List {
        TitleCSVImportButton(config: .constant(SettingsViewModel()))
    }
}
#endif
