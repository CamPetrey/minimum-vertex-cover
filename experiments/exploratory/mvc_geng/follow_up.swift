import AppKit
import Charts
import SwiftUI

struct DensityPoint: Decodable, Identifiable {
    let n: Int, m: Int, heuristic: String, bipartite: Bool, graphs: Int, miss_rate: Double
    var group: String { bipartite ? "Bipartite" : "Nonbipartite" }
    var id: String { "\(heuristic)-\(n)-\(m)-\(bipartite)" }
}

struct Failure: Decodable {
    struct Ranked: Decodable {
        let vertex: Int, score: Double
    }
    struct Trial: Decodable {
        let size: Int, attempts: Int
    }
    let graph6: String, edges: [[Int]], optimal_cover: [Int], gnn_cover: [Int]
    let critical_vertex: Int, critical_vertex_ranked_last_cover: [Int], ranked: [Ranked]
    let final_trials: [Trial]
}

struct FollowUp: Decodable {
    let density: [DensityPoint], `case`: Failure
}

let navy = Color(red: 0.10, green: 0.31, blue: 0.56)
let orange = Color(red: 0.72, green: 0.33, blue: 0.12)
let groupNames = ["Bipartite", "Nonbipartite"]

struct DensityPanel: View {
    let title: String, points: [DensityPoint], edgeCounts: [Int], top: Double

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.system(size: 15, weight: .semibold))
            Chart(points) { point in
                LineMark(x: .value("Edges", point.m), y: .value("Miss rate", point.miss_rate),
                         series: .value("Graph type", point.group))
                    .foregroundStyle(by: .value("Graph type", point.group))
                PointMark(x: .value("Edges", point.m), y: .value("Miss rate", point.miss_rate))
                    .symbol {
                        if point.bipartite {
                            Circle().fill(navy).frame(width: 7, height: 7)
                        } else {
                            Rectangle().fill(orange).frame(width: 7, height: 7)
                        }
                    }
            }
            .chartForegroundStyleScale(domain: groupNames, range: [navy, orange])
            .chartLegend(.hidden)
            .chartXScale(domain: edgeCounts.first!...edgeCounts.last!,
                         range: .plotDimension(startPadding: 12, endPadding: 12))
            .chartYScale(domain: 0...top, range: .plotDimension(startPadding: 6, endPadding: 6))
            .chartXAxis {
                AxisMarks(values: edgeCounts) { axis in
                    AxisGridLine()
                    AxisTick()
                    if let m = axis.as(Int.self) {
                        AxisValueLabel(anchor: .top) { Text("\(m)") }
                    }
                }
            }
            .chartYAxis {
                AxisMarks(position: .leading, values: (0...Int((top * 10).rounded())).map { Double($0) / 10 }) { axis in
                    AxisGridLine()
                    if let rate = axis.as(Double.self) {
                        AxisValueLabel { Text(rate.formatted(.percent.precision(.fractionLength(0)))) }
                    }
                }
            }
            .frame(height: 240)
            Text("Edges per graph").font(.system(size: 11)).frame(maxWidth: .infinity)
        }
    }
}

struct DensityFigure: View {
    let points: [DensityPoint]

    var body: some View {
        let edges = Set(points.map(\.m)).sorted()
        let top = ceil((points.map(\.miss_rate).max() ?? 0) * 10) / 10
        VStack(alignment: .leading, spacing: 12) {
            Text("First-cover misses by graph type and density")
                .font(.system(size: 23, weight: .bold))
            Text("Eight-vertex graphs · Compared at the same number of edges")
                .font(.system(size: 13)).foregroundStyle(.secondary)
            HStack(spacing: 20) {
                Label(groupNames[0], systemImage: "circle.fill").foregroundStyle(navy)
                Label(groupNames[1], systemImage: "square.fill").foregroundStyle(orange)
            }
            .font(.system(size: 12))
            HStack(alignment: .top, spacing: 26) {
                DensityPanel(title: "H1 · First randomized cover", points: points.filter { $0.heuristic == "h1" },
                             edgeCounts: edges, top: top)
                DensityPanel(title: "H2 · First cover from GNN scores", points: points.filter { $0.heuristic == "h2" },
                             edgeCounts: edges, top: top)
            }
            Grid(alignment: .trailing, horizontalSpacing: 18, verticalSpacing: 5) {
                GridRow { Text("Edges").gridColumnAlignment(.leading); ForEach(edges, id: \.self) { Text("\($0)") } }
                    .fontWeight(.semibold)
                ForEach(groupNames, id: \.self) { group in
                    GridRow {
                        Text("\(group) graphs")
                        ForEach(edges, id: \.self) { m in
                            Text((points.first { $0.m == m && $0.group == group }?.graphs ?? 0).formatted())
                        }
                    }
                }
            }
            .font(.system(size: 11, design: .monospaced))
            Text("Shown where both graph types have at least 5 examples. H1 uses three seeds per graph. The first GNN cover is deterministic.")
                .font(.system(size: 11)).foregroundStyle(.secondary)
        }
        .padding(24).frame(width: 940).background(.white).environment(\.colorScheme, .light)
    }
}

struct CoverDiagram: View {
    let failure: Failure, cover: [Int], highlightRemoval: Bool

    var body: some View {
        Canvas { drawing, size in
            let left = size.width * 0.26, right = size.width * 0.71
            let y = [0.13, 0.38, 0.63, 0.88].map { size.height * $0 }
            let positions = [CGPoint(x: left, y: y[0]), CGPoint(x: left, y: y[1]),
                             CGPoint(x: left, y: y[2]), CGPoint(x: left, y: y[3]),
                             CGPoint(x: right, y: y[0]), CGPoint(x: right, y: y[1]),
                             CGPoint(x: right, y: y[3]), CGPoint(x: right, y: y[2])]
            for edge in failure.edges {
                let a = positions[edge[0]], b = positions[edge[1]]
                let highlighted = highlightRemoval && edge.contains(failure.critical_vertex)
                var path = Path()
                path.move(to: a)
                if a.x == b.x {
                    path.addQuadCurve(to: b, control: CGPoint(x: size.width * 0.98, y: (a.y + b.y) / 2))
                } else {
                    path.addLine(to: b)
                }
                drawing.stroke(path, with: .color(highlighted ? orange : .gray.opacity(0.5)),
                               lineWidth: highlighted ? 2.3 : 1.4)
            }
            for (vertex, point) in positions.enumerated() {
                let kept = cover.contains(vertex)
                let critical = highlightRemoval && vertex == failure.critical_vertex
                let circle = Path(ellipseIn: CGRect(x: point.x - 14, y: point.y - 14, width: 28, height: 28))
                drawing.fill(circle, with: .color(kept ? navy : .white))
                drawing.stroke(circle, with: .color(critical ? orange : kept ? navy : .gray), lineWidth: critical ? 3 : 1.3)
                drawing.draw(Text("\(vertex)").font(.system(size: 12, weight: .bold))
                    .foregroundStyle(kept ? .white : critical ? orange : .black), at: point)
            }
        }
        .frame(height: 225)
        .background(Color(red: 0.96, green: 0.97, blue: 0.99), in: RoundedRectangle(cornerRadius: 12))
    }
}

struct FailureFigure: View {
    let failure: Failure

    var body: some View {
        let v = failure.critical_vertex
        let score = failure.ranked.first { $0.vertex == v }!.score
        let neighbors = failure.edges.filter { $0.contains(v) }.flatMap { $0.filter { $0 != v } }
        let forced = neighbors.map(String.init).joined(separator: ", ")
        VStack(alignment: .leading, spacing: 12) {
            Text("How removing vertex \(v) ruled out the optimal cover")
                .font(.system(size: 23, weight: .bold))
            Text("The same graph in both panels · graph6 \(failure.graph6)")
                .font(.system(size: 13)).foregroundStyle(.secondary)
            HStack(spacing: 22) {
                Label("Vertex kept in the cover", systemImage: "circle.fill").foregroundStyle(navy)
                Label("First GNN removal and its incident edges", systemImage: "circle").foregroundStyle(orange)
            }
            .font(.system(size: 12))
            HStack(spacing: 20) {
                panel("Optimal cover · \(failure.optimal_cover.count) vertices", cover: failure.optimal_cover, highlight: false)
                panel("First GNN cover · \(failure.gnn_cover.count) vertices", cover: failure.gnn_cover, highlight: true)
            }
            Text("Vertex \(v) had the lowest learned score (\(score.formatted(.number.precision(.fractionLength(3))))), so the algorithm removed it first. Vertices \(forced) then had to stay to cover its incident edges.")
                .font(.system(size: 13)).fixedSize(horizontal: false, vertical: true)
            Text("Changing only vertex \(v)’s score to consider it last returned a cover of size \(failure.critical_vertex_ranked_last_cover.count).")
                .font(.system(size: 13))
            if let final = failure.final_trials.first {
                Text("H2 returned \(final.size) vertices after \(final.attempts) constructions, including the degree and first GNN covers.")
                    .font(.system(size: 13, weight: .semibold))
            }
        }
        .padding(24).frame(width: 820).background(.white).environment(\.colorScheme, .light)
    }

    func panel(_ title: String, cover: [Int], highlight: Bool) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.system(size: 15, weight: .semibold))
            CoverDiagram(failure: failure, cover: cover, highlightRemoval: highlight)
            Text("Kept \(cover.map(String.init).joined(separator: ", "))")
                .font(.system(size: 11)).foregroundStyle(.secondary)
        }
    }
}

@MainActor func writeFigure(_ figure: some View, to output: URL) throws {
    let renderer = ImageRenderer(content: figure)
    renderer.scale = 2
    guard let image = renderer.cgImage,
          let png = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:]) else {
        fatalError("Could not render \(output.lastPathComponent)")
    }
    try png.write(to: output)
}

@MainActor func render() throws {
    guard (2...3).contains(CommandLine.arguments.count) else {
        throw CocoaError(.fileReadInvalidFileName)
    }
    let folder = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
    let output = CommandLine.arguments.count == 3
        ? URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
        : folder
    let data = try Data(contentsOf: folder.appendingPathComponent("follow-up.json"))
    let features = try JSONDecoder().decode(FollowUp.self, from: data)
    try writeFigure(DensityFigure(points: features.density.filter { $0.n == 8 }),
                    to: output.appendingPathComponent("miss-rate-by-density-and-type.png"))
    try writeFigure(FailureFigure(failure: features.case), to: output.appendingPathComponent("gnn-failure-covers.png"))
}

try await MainActor.run { try render() }
