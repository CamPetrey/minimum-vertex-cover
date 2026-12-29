import AppKit
import Charts
import SwiftUI

struct Result: Decodable, Identifiable {
    let n: Int
    let heuristic: String
    let first_trials: Int
    let first_misses: Int
    let final_trials: Int
    let final_misses: Int
    var id: String { "\(heuristic)-\(n)" }
    var firstRate: Double { Double(first_misses) / Double(first_trials) }
    var finalRate: Double { Double(final_misses) / Double(final_trials) }
}

struct Summary: Decodable {
    struct Settings: Decodable {
        let seeds: [Int]
        let attempt_limit: Int
    }
    let settings: [String: Settings]
    let results: [Result]
}

let firstColor = Color(red: 0.11, green: 0.30, blue: 0.56)
let finalColor = Color(red: 0.61, green: 0.28, blue: 0.10)
let stages = ["First pass", "Final"]

struct Panel: View {
    let title: String
    let rows: [Result]
    let upper: Double

    var body: some View {
        VStack(alignment: .leading, spacing: 9) {
            Text(title).font(.system(size: 15, weight: .semibold))
            Chart {
                ForEach(rows) { row in
                    ForEach(stages, id: \.self) { stage in
                        let rate = stage == stages[0] ? row.firstRate : row.finalRate
                        BarMark(x: .value("Vertices", String(row.n)), y: .value("Miss rate", rate))
                            .foregroundStyle(by: .value("Stage", stage))
                            .position(by: .value("Stage", stage))
                            .annotation(position: .top, spacing: 4) {
                                Text(rate.formatted(.percent.precision(.fractionLength(rate < 0.01 ? 2 : 1))))
                                    .font(.system(size: 10, weight: .medium))
                                    .foregroundStyle(stage == stages[0] ? firstColor : finalColor)
                            }
                    }
                }
            }
            .chartForegroundStyleScale(domain: stages, range: [firstColor, finalColor])
            .chartLegend(.hidden)
            .chartYScale(domain: 0...upper)
            .chartYAxis {
                AxisMarks(position: .leading, values: Array(stride(from: 0.0, through: upper, by: 0.1))) { tick in
                    AxisGridLine()
                    if let value = tick.as(Double.self) {
                        AxisValueLabel { Text(value.formatted(.percent.precision(.fractionLength(0)))) }
                    }
                }
            }
            .frame(height: 245)
            Text("Vertices").font(.system(size: 11)).frame(maxWidth: .infinity)
        }
        .frame(maxWidth: .infinity)
    }
}

struct Figure: View {
    let summary: Summary

    var body: some View {
        let upper = (summary.results.map(\.firstRate).max() ?? 0) + 0.055
        let seeds = Set(summary.settings.values.map { $0.seeds.count }).sorted()
        let caps = Set(summary.settings.values.map(\.attempt_limit)).sorted()
        let seedText = seeds.map(String.init).joined(separator: "/")
        let capText = caps.map(String.init).joined(separator: "/")
        VStack(alignment: .leading, spacing: 12) {
            Text("How often each vertex-cover heuristic missed OPT")
                .font(.system(size: 23, weight: .bold))
            Text("Share of trials returning a cover larger than OPT")
                .font(.system(size: 12)).foregroundStyle(.secondary)
            HStack(spacing: 18) {
                Label(stages[0], systemImage: "square.fill").foregroundStyle(firstColor)
                Label(stages[1], systemImage: "square.fill").foregroundStyle(finalColor)
            }
            .font(.system(size: 12))
            HStack(alignment: .top, spacing: 32) {
                Panel(title: "H1 · Degree-weighted sampling",
                      rows: summary.results.filter { $0.heuristic == "h1" }, upper: upper)
                Panel(title: "H2 · Degree first, then GNN scores",
                      rows: summary.results.filter { $0.heuristic == "h2" }, upper: upper)
            }
            Text("One labeling per graph structure · \(seedText) seeds per graph · Up to \(capText) cover constructions per trial")
                .font(.system(size: 11)).foregroundStyle(.secondary)
        }
        .padding(24)
        .frame(width: 860)
        .background(.white)
        .environment(\.colorScheme, .light)
    }
}

@MainActor func render() throws {
    guard (2...3).contains(CommandLine.arguments.count) else {
        throw CocoaError(.fileReadInvalidFileName)
    }
    let folder = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
    let output = CommandLine.arguments.count == 3
        ? URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
        : folder
    let data = try Data(contentsOf: folder.appendingPathComponent("summary.json"))
    let summary = try JSONDecoder().decode(Summary.self, from: data)
    let renderer = ImageRenderer(content: Figure(summary: summary))
    renderer.scale = 2
    guard let image = renderer.cgImage,
          let png = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:]) else {
        fatalError("Could not render the chart")
    }
    try png.write(to: output.appendingPathComponent("first-vs-final-miss-rate.png"))
}

try await MainActor.run { try render() }
