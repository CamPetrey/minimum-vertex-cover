import AppKit
import Charts
import SwiftUI

struct LearningRow: Decodable {
    let group: String
    let budget: Int
    let count: Int
    let seeds: Int
    let gnn: Double
    let gnn_min: Double
    let gnn_max: Double
    let degree: Double
}

struct Point: Identifiable {
    let budget: Double
    let method: String
    let gap: Double
    var id: String { "\(method)-\(budget)" }
}

struct ShapeRow: Decodable, Identifiable {
    let depth: Int
    let width: Int
    let epochs: Int
    let gap: Double
    let parameters: Int
    let seed_gaps: [Double]
    var id: String { "\(epochs)-\(depth)-\(width)" }
}

let learnedBlue = Color(red: 0.10, green: 0.34, blue: 0.68)
let degreeGray = Color(red: 0.34, green: 0.39, blue: 0.45)

struct LearningPanel: View {
    let title: String
    let rows: [LearningRow]

    var body: some View {
        let points = rows.flatMap { row in
            [
                Point(budget: Double(row.budget), method: "GNN ranking", gap: row.gnn),
                Point(budget: Double(row.budget), method: "Degree ranking", gap: row.degree),
            ]
        }
        let budgets = rows.map { Double($0.budget) }
        let first = budgets.min() ?? 6
        let last = budgets.max() ?? 600
        let top = max(1, max(points.map(\.gap).max() ?? 1, rows.map(\.gnn_max).max() ?? 1) * 1.15)
        VStack(alignment: .leading, spacing: 8) {
            Text("\(title) · \(rows.first?.count ?? 0) graphs")
                .font(.system(size: 16, weight: .semibold))
            Text(rows.first?.group == "open" ? "% above matching lower bound" : "% above known OPT")
                .font(.system(size: 12))
                .foregroundStyle(.secondary)
            Chart {
                ForEach(rows, id: \.budget) { row in
                    if row.seeds > 1 {
                        RuleMark(x: .value("Training seconds", Double(row.budget)),
                                 yStart: .value("Lowest seed mean", row.gnn_min),
                                 yEnd: .value("Highest seed mean", row.gnn_max))
                            .foregroundStyle(learnedBlue.opacity(0.55))
                            .lineStyle(StrokeStyle(lineWidth: 4))
                    }
                }
                ForEach(points) { point in
                    LineMark(x: .value("Training seconds", point.budget), y: .value("Gap", point.gap))
                        .foregroundStyle(by: .value("Method", point.method))
                        .lineStyle(StrokeStyle(lineWidth: 2, dash: point.method == "Degree ranking" ? [5, 4] : []))
                    if point.method == "GNN ranking" {
                        PointMark(x: .value("Training seconds", point.budget), y: .value("Gap", point.gap))
                            .foregroundStyle(learnedBlue)
                    }
                }
            }
            .chartForegroundStyleScale(["GNN ranking": learnedBlue, "Degree ranking": degreeGray])
            .chartLegend(.hidden)
            .chartXScale(domain: (first / 1.25)...(last * 1.9), type: .log)
            .chartYScale(domain: 0...top)
            .chartXAxis {
                AxisMarks(values: budgets) { value in
                    AxisGridLine()
                    AxisTick()
                    if let seconds = value.as(Double.self) {
                        AxisValueLabel { Text("\(Int(seconds)) s") }
                    }
                }
            }
            .chartYAxis {
                AxisMarks(position: .leading, values: .automatic(desiredCount: 5)) { value in
                    AxisGridLine()
                    AxisTick()
                    if let percent = value.as(Double.self) {
                        AxisValueLabel { Text(String(format: "%.0f%%", percent)) }
                    }
                }
            }
            .frame(height: 175)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct LearningFigure: View {
    let rows: [LearningRow]

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Text("Offline training time and vertex-cover quality")
                .font(.system(size: 27, weight: .bold))
            Text("Same held-out graphs at every checkpoint · lower is better")
                .font(.system(size: 14))
                .foregroundStyle(.secondary)
            HStack(spacing: 22) {
                Label("GNN ranking", systemImage: "circle.fill").foregroundStyle(learnedBlue)
                Label("Degree ranking", systemImage: "line.horizontal.3").foregroundStyle(degreeGray)
            }
            .font(.system(size: 13, weight: .medium))
            HStack(spacing: 24) {
                LearningPanel(title: "Small (10–27 vertices)", rows: rows.filter { $0.group == "small" })
                LearningPanel(title: "Medium (120–360 vertices)", rows: rows.filter { $0.group == "medium" })
            }
            HStack(spacing: 24) {
                LearningPanel(title: "Large (600–5,000 vertices)", rows: rows.filter { $0.group == "large" })
                if rows.contains(where: { $0.group == "open" }) {
                    LearningPanel(title: "Open PACE instances", rows: rows.filter { $0.group == "open" })
                }
            }
            Text("Log time axis. Blue bars show seed ranges. The 600-second point uses one seed. Open gaps are relative to a certified lower bound.")
                .font(.system(size: 12))
                .foregroundStyle(.secondary)
        }
        .padding(28)
        .frame(width: 940)
        .background(.white)
        .environment(\.colorScheme, .light)
    }
}

func depthName(_ depth: Int) -> String {
    depth == 1 ? "1 layer" : "\(depth) layers"
}

let depthColors: [String: Color] = [
    "1 layer": learnedBlue,
    "2 layers": Color(red: 0.00, green: 0.50, blue: 0.40),
    "3 layers": Color(red: 0.67, green: 0.31, blue: 0.06),
    "4 layers": Color(red: 0.52, green: 0.29, blue: 0.66),
]

struct ArchitecturePanel: View {
    let epoch: Int
    let rows: [ShapeRow]
    let widths: [Double]
    let gapRange: ClosedRange<Double>
    let selected: ShapeRow?

    var body: some View {
        let depthDomain = depthColors.keys.sorted()
        let depthRange = depthDomain.map { depthColors[$0] ?? .gray }
        VStack(alignment: .leading, spacing: 12) {
            Text("\(epoch) epochs").font(.system(size: 16, weight: .semibold))
            Chart(rows) { row in
                LineMark(x: .value("Units", Double(row.width)), y: .value("Gap", row.gap))
                    .foregroundStyle(by: .value("Hidden depth", depthName(row.depth)))
                    .lineStyle(StrokeStyle(lineWidth: 1.8))
                PointMark(x: .value("Units", Double(row.width)), y: .value("Gap", row.gap))
                    .foregroundStyle(by: .value("Hidden depth", depthName(row.depth)))
                    .annotation(position: .overlay) {
                        if row.id == selected?.id {
                            Circle().strokeBorder(Color.orange, lineWidth: 2)
                                .frame(width: 14, height: 14)
                        }
                    }
            }
            .chartForegroundStyleScale(domain: depthDomain, range: depthRange)
            .chartLegend(.hidden)
            .chartXScale(domain: ((widths.first ?? 2) / 1.25)...((widths.last ?? 16) * 1.35),
                         type: .log)
            .chartYScale(domain: gapRange)
            .chartXAxis {
                AxisMarks(values: widths)
            }
            .chartYAxis {
                AxisMarks(position: .leading, values: .automatic(desiredCount: 5))
            }
            .frame(height: 205)
            Text("Units per hidden layer").font(.system(size: 12)).foregroundStyle(.secondary)
                .frame(maxWidth: .infinity)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct ArchitectureFigure: View {
    let rows: [ShapeRow]

    var selected: ShapeRow? {
        let final = rows.filter { $0.epochs == rows.map(\.epochs).max() }
        guard let best = final.min(by: { $0.gap < $1.gap }), best.seed_gaps.count > 1 else { return nil }
        let count = Double(best.seed_gaps.count)
        let variance = best.seed_gaps.reduce(0.0) { sum, gap in
            sum + (gap - best.gap) * (gap - best.gap)
        } / (count - 1)
        return final.filter { $0.gap <= best.gap + sqrt(variance / count) }
            .min(by: { ($0.parameters, $0.gap) < ($1.parameters, $1.gap) })
    }

    var body: some View {
        let epochs = Set(rows.map(\.epochs)).sorted()
        let widths = Set(rows.map { Double($0.width) }).sorted()
        let depths = Set(rows.map(\.depth)).sorted()
        let low = rows.map(\.gap).min() ?? 0
        let high = rows.map(\.gap).max() ?? 1
        let margin = max(0.002, (high - low) * 0.10)
        let gapRange = max(0, low - margin)...(high + margin)
        VStack(alignment: .leading, spacing: 15) {
            Text("Hidden layers and units per layer")
                .font(.system(size: 27, weight: .bold))
            Text("Mean percent above known OPT · lower is better · same vertical scale in all panels")
                .font(.system(size: 14))
                .foregroundStyle(.secondary)
            HStack(spacing: 20) {
                ForEach(depths, id: \.self) { depth in
                    let name = depthName(depth)
                    Label(name, systemImage: "circle.fill")
                        .foregroundStyle(depthColors[name] ?? .gray)
                }
            }
            .font(.system(size: 13, weight: .medium))
            HStack(alignment: .top, spacing: 26) {
                ForEach(epochs, id: \.self) { epoch in
                    ArchitecturePanel(epoch: epoch, rows: rows.filter { $0.epochs == epoch }
                                      .sorted { ($0.depth, $0.width) < ($1.depth, $1.width) },
                                      widths: widths, gapRange: gapRange, selected: selected)
                }
            }
            if let selected {
                let gap = String(format: "%.4f%%", selected.gap)
                Text("Selected \(depthName(selected.depth)) × \(selected.width) units · \(gap) validation gap")
                    .font(.system(size: 13, weight: .semibold))
            }
            if let best = rows.filter({ $0.epochs == epochs.last }).min(by: { $0.gap < $1.gap }),
               best.id != selected?.id {
                let gap = String(format: "%.4f%%", best.gap)
                Text("Lowest measured gap \(gap) · \(depthName(best.depth)) × \(best.width) units")
                    .font(.system(size: 12))
                    .foregroundStyle(.secondary)
            }
            Text("Later panels show the shapes that advanced. The ring marks the smallest finalist within one seed standard error of the best.")
                .font(.system(size: 12))
                .foregroundStyle(.secondary)
        }
        .padding(28)
        .frame(width: 1060, alignment: .leading)
        .background(.white)
        .environment(\.colorScheme, .light)
    }
}

@MainActor
func writePNG<V: View>(_ view: V, to url: URL) throws {
    let renderer = ImageRenderer(content: view)
    renderer.scale = 2
    guard let image = renderer.cgImage,
          let data = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:])
    else {
        throw CocoaError(.fileWriteUnknown)
    }
    try data.write(to: url)
}

@MainActor
func main() throws {
    guard (2...3).contains(CommandLine.arguments.count) else {
        throw CocoaError(.fileReadInvalidFileName)
    }
    let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
    let output = CommandLine.arguments.count == 3
        ? URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
        : root
    let decoder = JSONDecoder()
    let learning = root.appendingPathComponent("learning-summary.json")
    if FileManager.default.fileExists(atPath: learning.path) {
        let rows = try decoder.decode([LearningRow].self, from: Data(contentsOf: learning))
        try writePNG(LearningFigure(rows: rows), to: output.appendingPathComponent("training-time.png"))
    }
    let architecture = root.appendingPathComponent("architecture.json")
    if FileManager.default.fileExists(atPath: architecture.path) {
        let rows = try decoder.decode([ShapeRow].self, from: Data(contentsOf: architecture))
        try writePNG(ArchitectureFigure(rows: rows), to: output.appendingPathComponent("layers-and-width.png"))
    }
}

try await main()
