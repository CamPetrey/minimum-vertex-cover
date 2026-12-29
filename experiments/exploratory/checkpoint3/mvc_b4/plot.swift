import AppKit
import Charts
import SwiftUI

struct Results: Decodable {
    let max_training_vertices: Int
    let graphs_per_size: Int
    let expected_degree: Int
    let max_block_vertices: Int
    let budget_seconds: Double
    let points: [Result]
}

struct Result: Decodable {
    let vertices: Int
    let degree_mean_gap_percent: Double
    let gnn_mean_gap_percent: Double
}

struct Point: Identifiable {
    let vertices: Int
    let heuristic: String
    let gap: Double
    var id: String { "\(heuristic)-\(vertices)" }
}

let degreeName = "H1 · Randomized degree"
let gnnName = "H2 · GNN-assisted"
let degreeColor = Color(red: 0.38, green: 0.42, blue: 0.47)
let gnnColor = Color(red: 0.08, green: 0.33, blue: 0.68)
let cutoffColor = Color(red: 0.57, green: 0.33, blue: 0.11)

func axisStep(maximum: Double) -> Double {
    let approximateStep = max(0.01, maximum / 5)
    let magnitude = pow(10, floor(log10(approximateStep)))
    let steps: [Double] = [1, 2, 2.5, 5, 10]
    return (steps.first(where: { $0 * magnitude >= approximateStep }) ?? 10) * magnitude
}

struct Figure: View {
    let results: Results

    var body: some View {
        let points = results.points.flatMap { row in
            [
                Point(vertices: row.vertices, heuristic: degreeName, gap: row.degree_mean_gap_percent),
                Point(vertices: row.vertices, heuristic: gnnName, gap: row.gnn_mean_gap_percent)
            ]
        }
        let sizes = results.points.map { Double($0.vertices) }
        let maximum = points.map(\.gap).max() ?? 0
        let step = axisStep(maximum: maximum)
        let intervals = max(1, Int(ceil(maximum / step)))
        let top = Double(intervals) * step
        let ticks = (0...intervals).map { Double($0) * step }

        VStack(alignment: .leading, spacing: 12) {
            Text("Vertex-cover quality on random graphs")
                .font(.system(size: 26, weight: .bold))
            Text("Random graphs · Mean degree ≈ \(results.expected_degree) · \(results.graphs_per_size) graphs per size")
                .font(.system(size: 13))
                .foregroundStyle(.secondary)
            HStack(spacing: 22) {
                Label(degreeName, systemImage: "square.fill").foregroundStyle(degreeColor)
                Label(gnnName, systemImage: "circle").foregroundStyle(gnnColor)
                Label("Training maximum (\(results.max_training_vertices) vertices)", systemImage: "line.diagonal")
                    .foregroundStyle(cutoffColor)
            }
            .font(.system(size: 12, weight: .medium))
            .padding(.bottom, 5)

            Text("Mean gap above optimum")
                .font(.system(size: 13, weight: .semibold))
            Chart {
                RuleMark(x: .value("Training maximum", Double(results.max_training_vertices)))
                    .foregroundStyle(cutoffColor.opacity(0.75))
                    .lineStyle(StrokeStyle(lineWidth: 1.5, dash: [3, 3]))
                ForEach(points) { point in
                    let learned = point.heuristic == gnnName
                    LineMark(x: .value("Vertices", Double(point.vertices)),
                             y: .value("Gap", point.gap),
                             series: .value("Heuristic", point.heuristic))
                        .foregroundStyle(learned ? gnnColor : degreeColor)
                        .lineStyle(StrokeStyle(lineWidth: 2, dash: learned ? [] : [6, 4]))
                    PointMark(x: .value("Vertices", Double(point.vertices)), y: .value("Gap", point.gap))
                        .symbol {
                            if learned {
                                Circle().strokeBorder(gnnColor, lineWidth: 1.7).frame(width: 10, height: 10)
                            } else {
                                Rectangle().fill(degreeColor).frame(width: 5, height: 5)
                            }
                        }
                }
            }
            .chartXScale(domain: ((sizes.first ?? 10) / 1.2)...((sizes.last ?? 960) * 1.25), type: .log)
            .chartYScale(domain: 0...top, range: .plotDimension(startPadding: 7, endPadding: 8))
            .chartXAxis {
                AxisMarks(values: sizes) { axis in
                    AxisGridLine(stroke: StrokeStyle(lineWidth: 0.45))
                    AxisTick()
                    if let size = axis.as(Double.self) {
                        AxisValueLabel(anchor: .top) { Text("\(Int(size))") }
                    }
                }
            }
            .chartYAxis {
                AxisMarks(position: .leading, values: ticks) { axis in
                    AxisGridLine(stroke: StrokeStyle(lineWidth: 0.6))
                    AxisTick()
                    if let value = axis.as(Double.self) {
                        let formatted = value.formatted(.number.precision(.fractionLength(0...2)))
                        AxisValueLabel { Text("\(formatted)%") }
                    }
                }
            }
            .frame(height: 290)

            Text("Graph size (vertices, log scale)")
                .font(.system(size: 12, weight: .semibold))
                .frame(maxWidth: .infinity)
            Text("\(Int(results.budget_seconds * 1000)) ms per heuristic per graph · Gap = 100 × (cover size − OPT) / OPT")
                .font(.system(size: 11))
                .foregroundStyle(.secondary)
            Text("Above \(results.max_block_vertices) vertices, random cross edges join blocks while preserving the certified optimum.")
                .font(.system(size: 11))
                .foregroundStyle(.secondary)
        }
        .padding(24)
        .frame(width: 775)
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
    let data = try Data(contentsOf: folder.appendingPathComponent("size-summary.json"))
    let results = try JSONDecoder().decode(Results.self, from: data)
    let renderer = ImageRenderer(content: Figure(results: results))
    renderer.scale = 2
    guard let cgImage = renderer.cgImage,
          let png = NSBitmapImageRep(cgImage: cgImage).representation(using: .png, properties: [:]) else {
        fatalError("Could not render the chart")
    }
    try png.write(to: output.appendingPathComponent("heuristic-gap-by-size.png"))
}

try await MainActor.run { try render() }
