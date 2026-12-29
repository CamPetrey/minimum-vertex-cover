import AppKit
import Charts
import SwiftUI

struct SwapResults: Decodable {
    struct Row: Decodable, Identifiable {
        let group: String, split: String, policy: String, retries: Int
        let graphs: Int, hard_trials: Int, hard_miss_rate: Double
        var id: String { "\(policy)-\(retries)" }
    }
    let rows: [Row]
}

struct TrapResults: Decodable {
    struct Pattern: Decodable, Identifiable {
        let graph6: String, missing_edges: Int, pattern: String, optimum: Int, gnn_cover: Int
        var id: String { graph6 }
    }
    struct Distribution: Decodable {
        struct Outlier: Decodable { let trials: Int }
        let selected_trials: Int, total_trials: Int
        let low: Double, q1: Double, median: Double, q3: Double, high: Double, best_mean: Double
        let outlier_values: [Outlier]
    }
    let patterns: [Pattern], distribution: Distribution
}

let dark = Color(red: 0.13, green: 0.17, blue: 0.22)
let blue = Color(red: 0.12, green: 0.32, blue: 0.60)
let rust = Color(red: 0.67, green: 0.29, blue: 0.15)
let gray = Color(red: 0.38, green: 0.41, blue: 0.46)
let policies = ["lexicographic", "removal_priority", "random"]
let names = ["Rank-order swaps", "Highest partner first", "Random swaps"]
let colors = [blue, rust, gray]

extension View {
    func page(width: CGFloat) -> some View {
        padding(30).frame(width: width, alignment: .leading).background(.white).environment(\.colorScheme, .light)
    }
}

struct Heading: View {
    let title: String, subtitle: String
    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(title).font(.system(size: 23, weight: .semibold)).foregroundStyle(dark)
            Text(subtitle).font(.system(size: 13)).foregroundStyle(.secondary)
        }
    }
}

struct SwapPanel: View {
    let rows: [SwapResults.Row], title: String, ticks: [Int]
    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(title).font(.system(size: 15, weight: .semibold))
            if let first = rows.first {
                Text("\(first.graphs.formatted()) graphs · \(first.hard_trials.formatted()) initially suboptimal trials")
                    .font(.system(size: 11)).foregroundStyle(.secondary)
            }
            Chart(rows) { row in
                LineMark(x: .value("Swap budget", row.retries), y: .value("Trials above OPT", row.hard_miss_rate),
                         series: .value("Order", row.policy))
                    .foregroundStyle(by: .value("Order", row.policy))
                    .lineStyle(StrokeStyle(lineWidth: 2, dash: row.policy == "lexicographic" ? [] : [5, 3]))
                PointMark(x: .value("Swap budget", row.retries), y: .value("Trials above OPT", row.hard_miss_rate))
                    .foregroundStyle(by: .value("Order", row.policy)).symbolSize(22)
            }
            .chartForegroundStyleScale(domain: policies, range: colors)
            .chartLegend(.hidden)
            .chartXScale(domain: 0...(ticks.last ?? 0), range: .plotDimension(startPadding: 8, endPadding: 14))
            .chartYScale(domain: 0...1, range: .plotDimension(startPadding: 5, endPadding: 10))
            .chartXAxis {
                AxisMarks(values: ticks) { axis in
                    AxisTick()
                    if let count = axis.as(Int.self) {
                        AxisValueLabel(anchor: .top) { Text("\(count)").fixedSize() }
                    }
                }
            }
            .chartYAxis {
                AxisMarks(position: .leading, values: [0.0, 0.25, 0.5, 0.75, 1.0]) { axis in
                    AxisGridLine()
                    if let rate = axis.as(Double.self) {
                        AxisValueLabel { Text(rate.formatted(.percent.precision(.fractionLength(0)))) }
                    }
                }
            }
            .chartXAxisLabel("Score-swap budget (candidate covers)", position: .bottom, alignment: .center)
            .chartYAxisLabel("Trials still above OPT (%)", position: .leading, alignment: .center)
            .frame(height: 250)
        }
    }
}

struct SwapFigure: View {
    let rows: [SwapResults.Row]
    var body: some View {
        VStack(alignment: .leading, spacing: 13) {
            Heading(title: "Score-swap order and recovery of optimal covers",
                    subtitle: "H2 retries on trials where the degree cover and first GNN cover both missed OPT")
            HStack(spacing: 20) {
                ForEach(Array(names.enumerated()), id: \.offset) { index, name in
                    Label(name, systemImage: "circle.fill").foregroundStyle(colors[index])
                }
            }.font(.system(size: 12))
            HStack(alignment: .top, spacing: 27) {
                SwapPanel(rows: rows.filter { $0.group == "Small" }, title: "6–9 vertices", ticks: [0, 8, 16, 30])
                SwapPanel(rows: rows.filter { $0.group == "Large" }, title: "16–128 vertices", ticks: [0, 30, 60, 120])
            }
            Text("Rank-order swaps try positions (1, 2), (1, 3), … in ascending GNN score order. Larger graphs are sampled from dense bipartite and connected-clique families.")
                .font(.system(size: 11)).foregroundStyle(.secondary)
        }.page(width: 910)
    }
}

struct PatternFigure: View {
    let patterns: [TrapResults.Pattern]
    var body: some View {
        VStack(alignment: .leading, spacing: 13) {
            Heading(title: "First GNN cover by missing-edge pattern",
                    subtitle: "All eight structures formed by deleting up to three edges from the complete bipartite graph K₄,₄")
            Text("Missing-edge pattern").font(.system(size: 12, weight: .medium))
            Canvas { context, size in
                let origin: CGFloat = 202, top: CGFloat = 3, bottom = size.height - 25
                let step = (bottom - top) / CGFloat(patterns.count)
                let unit = (size.width - origin - 20) / 6.5
                for tick in 0...6 {
                    let x = origin + CGFloat(tick) * unit
                    var line = Path()
                    line.move(to: CGPoint(x: x, y: top))
                    line.addLine(to: CGPoint(x: x, y: bottom + 3))
                    context.stroke(line, with: .color(.gray.opacity(tick == 0 ? 0.65 : 0.23)))
                    context.draw(Text("\(tick)").font(.system(size: 11)),
                                 at: CGPoint(x: x, y: bottom + 14))
                }
                for (index, row) in patterns.enumerated() {
                    let y = top + (CGFloat(index) + 0.5) * step
                    context.draw(Text(row.pattern).font(.system(size: 12)),
                                 at: CGPoint(x: origin - 10, y: y), anchor: .trailing)
                    let width = CGFloat(row.gnn_cover) * unit
                    let bar = Path(CGRect(x: origin, y: y - 8, width: width, height: 16))
                    context.fill(bar, with: .color(row.gnn_cover > row.optimum ? rust : blue))
                    context.draw(Text("\(row.gnn_cover)").font(.system(size: 11, weight: .medium)),
                                 at: CGPoint(x: origin + width + 6, y: y), anchor: .leading)
                }
                let reference = origin + 4 * unit
                var optimum = Path()
                optimum.move(to: CGPoint(x: reference, y: top))
                optimum.addLine(to: CGPoint(x: reference, y: bottom))
                context.stroke(optimum, with: .color(dark), style: StrokeStyle(lineWidth: 1.3, dash: [4, 3]))
            }.frame(height: 275)
            Text("Vertices in the first GNN cover").font(.system(size: 12))
                .frame(maxWidth: .infinity).padding(.leading, 202)
            Text("Dashed line marks OPT = 4 for every pattern. Bars use the vertex labels generated by geng.")
                .font(.system(size: 11)).foregroundStyle(.secondary)
        }.page(width: 785)
    }
}

struct WhiskerFigure: View {
    let d: TrapResults.Distribution
    let average = "Average candidate", best = "Best candidate"
    var body: some View {
        let outliers = d.outlier_values.reduce(0) { $0 + $1.trials }
        VStack(alignment: .leading, spacing: 13) {
            Heading(title: "Average and best cover quality within H2 trials",
                    subtitle: "Eight-vertex graphs · \(d.selected_trials.formatted()) trials where both starting covers missed OPT")
            Chart {
                RuleMark(x: .value("Candidate statistic", average), yStart: .value("Lower whisker", d.low),
                         yEnd: .value("Upper whisker", d.high)).foregroundStyle(dark)
                BarMark(x: .value("Candidate statistic", average), yStart: .value("Lower quartile", d.q1),
                        yEnd: .value("Upper quartile", d.q3), width: .fixed(58))
                    .foregroundStyle(Color(red: 0.80, green: 0.85, blue: 0.92))
                ForEach([d.low, d.high], id: \.self) { value in
                    PointMark(x: .value("Candidate statistic", average), y: .value("Whisker", value))
                        .symbol { Rectangle().fill(dark).frame(width: 22, height: 2) }
                }
                PointMark(x: .value("Candidate statistic", average), y: .value("Median", d.median))
                    .symbol { Rectangle().fill(blue).frame(width: 58, height: 3) }
                PointMark(x: .value("Candidate statistic", best), y: .value("Mean best gap", d.best_mean))
                    .symbol { Circle().fill(blue).frame(width: 8, height: 8) }
                    .annotation(position: .top, spacing: 6) {
                        Text("Mean \(d.best_mean, format: .number.precision(.fractionLength(3)))").font(.system(size: 11))
                    }
            }
            .chartXScale(domain: [average, best])
            .chartYScale(domain: 0...max(1.0, d.high + 0.1), range: .plotDimension(startPadding: 4, endPadding: 7))
            .chartXAxis { AxisMarks { AxisValueLabel() } }
            .chartYAxis { AxisMarks(position: .leading, values: [0.0, 0.25, 0.5, 0.75, 1.0]) }
            .chartXAxisLabel("Candidate statistic within a trial", position: .bottom, alignment: .center)
            .chartYAxisLabel("Extra vertices above OPT", position: .leading, alignment: .center)
            .frame(height: 235)
            Text("Trials contribute every completed candidate. Whiskers use the 1.5× IQR rule. \(outliers) outlying trial averages are omitted.")
                .font(.system(size: 11)).foregroundStyle(.secondary)
        }.page(width: 685)
    }
}

@MainActor func writeFigure(_ figure: some View, to url: URL) throws {
    let renderer = ImageRenderer(content: figure)
    renderer.scale = 2
    guard let image = renderer.cgImage,
          let png = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:]) else {
        fatalError("Could not render \(url.lastPathComponent)")
    }
    try png.write(to: url)
}

@MainActor func render() throws {
    guard (2...3).contains(CommandLine.arguments.count) else {
        throw CocoaError(.fileReadInvalidFileName)
    }
    let folder = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
    let output = CommandLine.arguments.count == 3
        ? URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
        : folder
    let decoder = JSONDecoder()
    let swaps = try decoder.decode(SwapResults.self, from: Data(contentsOf: folder.appendingPathComponent("pure-swap-results.json")))
    let traps = try decoder.decode(TrapResults.self, from: Data(contentsOf: folder.appendingPathComponent("trap-study.json")))
    try writeFigure(SwapFigure(rows: swaps.rows.filter { $0.split == "All" }),
                    to: output.appendingPathComponent("gnn-retry-policies.png"))
    try writeFigure(WhiskerFigure(d: traps.distribution), to: output.appendingPathComponent("h2-candidate-gaps.png"))
    try writeFigure(PatternFigure(patterns: traps.patterns.filter { $0.missing_edges <= 3 }),
                    to: output.appendingPathComponent("gnn-missing-edge-patterns.png"))
}

try await MainActor.run { try render() }
