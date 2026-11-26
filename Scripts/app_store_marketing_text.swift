// Copyright © 2026 Jonas Frey. All rights reserved.

import AppKit

/// Renders one text layer with the same system font variants as Screenshot Studio.
enum MarketingText {
    /// Draws a multiline headline or centered caption to an RGBA PNG.
    /// - Throws: An error if arguments are invalid or the PNG cannot be rendered or saved.
    static func main() throws {
        let arguments = CommandLine.arguments
        guard arguments.count == 9,
              let width = Int(arguments[2]), let height = Int(arguments[3]),
              let pointSize = Double(arguments[4]),
              let color = UInt32(arguments[5].dropFirst(), radix: 16),
              let bitmap = NSBitmapImageRep(
                  bitmapDataPlanes: nil, pixelsWide: width, pixelsHigh: height,
                  bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
                  bytesPerRow: 0, bitsPerPixel: 0
              ), let context = NSGraphicsContext(bitmapImageRep: bitmap) else {
            throw CocoaError(.formatting)
        }

        let headline = arguments[1] == "headline"
        let paragraph = NSMutableParagraphStyle()
        paragraph.alignment = headline ? .left : .center
        paragraph.lineBreakMode = .byClipping
        let foreground = NSColor(
            srgbRed: Double((color >> 16) & 255) / 255,
            green: Double((color >> 8) & 255) / 255,
            blue: Double(color & 255) / 255,
            alpha: 1
        )
        let copy = NSAttributedString(string: arguments[7], attributes: [
            .font: NSFont.systemFont(ofSize: pointSize, weight: headline ? .bold : .light, width: .expanded),
            .foregroundColor: foreground,
            .paragraphStyle: paragraph,
        ])
        let bounds = CGSize(width: width, height: height)
        let options: NSString.DrawingOptions = [.usesLineFragmentOrigin, .usesFontLeading]
        let textSize = copy.boundingRect(with: bounds, options: options).integral.size
        let font = NSFont.systemFont(ofSize: pointSize, weight: headline ? .bold : .light, width: .expanded)
        let longest = arguments[7].split(separator: "\n").map {
            (String($0) as NSString).size(withAttributes: [.font: font]).width
        }.max() ?? 0
        guard longest <= bounds.width - 12, textSize.height <= bounds.height else {
            throw CocoaError(.formatting)
        }
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = context
        context.cgContext.clear(CGRect(origin: .zero, size: bounds))
        if arguments[6] != "-" {
            guard let rgb = UInt32(arguments[6].dropFirst(), radix: 16) else {
                NSGraphicsContext.restoreGraphicsState()
                throw CocoaError(.formatting)
            }
            let background = NSColor(
                srgbRed: Double((rgb >> 16) & 255) / 255,
                green: Double((rgb >> 8) & 255) / 255,
                blue: Double(rgb & 255) / 255,
                alpha: 0.96
            )
            background.setFill()
            NSBezierPath(roundedRect: CGRect(origin: .zero, size: bounds), xRadius: 29, yRadius: 29).fill()
        }
        copy.draw(
            with: CGRect(x: 0, y: (bounds.height - textSize.height) / 2, width: bounds.width, height: textSize.height),
            options: options
        )
        NSGraphicsContext.restoreGraphicsState()

        guard let data = bitmap.representation(using: .png, properties: [:]) else {
            throw CocoaError(.fileWriteUnknown)
        }
        try data.write(to: URL(fileURLWithPath: arguments[8]))
    }
}

try MarketingText.main()
