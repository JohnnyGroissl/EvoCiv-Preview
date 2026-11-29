import SwiftUI

struct WorkspaceHero<Action: View>: View {
    let initialized: Bool
    let bundled: Bool
    let preparing: Bool
    @ViewBuilder let action: Action

    private var description: String {
        if initialized { return "Review research proposals, inspect experiments, and verify model checkpoints." }
        if bundled { return "First launch prepares the local workspace and downloads the 1.75 GB model." }
        return "Create the local database and seed demo data to get started."
    }

    var body: some View {
        ZStack(alignment: .leading) {
            RoundedRectangle(cornerRadius: 18)
                .fill(LinearGradient(
                    colors: [Color(red: 0.065, green: 0.08, blue: 0.17), Color(red: 0.13, green: 0.17, blue: 0.36)],
                    startPoint: .leading, endPoint: .trailing
                ))
            OrbitArtwork()
                .clipped()
                .accessibilityHidden(true)
                .allowsHitTesting(false)
            VStack(alignment: .leading, spacing: 13) {
                Label(initialized ? "Workspace ready" : (preparing ? "Setting up" : "Setup required"),
                      systemImage: initialized ? "checkmark.circle.fill" : "circle.dotted")
                    .font(.system(.caption, design: .monospaced, weight: .medium))
                    .foregroundStyle(Color(red: 0.62, green: 0.87, blue: 0.98))
                Text("Command Center")
                    .font(.system(size: 41, weight: .semibold))
                    .tracking(-1.6)
                    .accessibilityAddTraits(.isHeader)
                Text(description)
                    .foregroundStyle(.white.opacity(0.78))
                    .fixedSize(horizontal: false, vertical: true)
                action
                    .controlSize(.large)
                    .padding(.top, 5)
            }
            .frame(maxWidth: 380, alignment: .leading)
            .padding(30)
        }
        .frame(minHeight: 228)
        .clipShape(RoundedRectangle(cornerRadius: 18))
        .foregroundStyle(.white)
        .environment(\.colorScheme, .dark)
    }
}

private struct OrbitArtwork: View {
    var body: some View {
        Canvas { context, size in
            let center = CGPoint(x: size.width * 0.79, y: size.height * 0.52)
            let radius = min(size.width * 0.16, size.height * 0.46)
            let cyan = Color(red: 0.35, green: 0.82, blue: 0.96)
            let violet = Color(red: 0.63, green: 0.56, blue: 0.97)
            var grid = Path()
            for x in stride(from: size.width * 0.48, to: size.width, by: 20) {
                grid.move(to: CGPoint(x: x, y: 0))
                grid.addLine(to: CGPoint(x: x, y: size.height))
            }
            for y in stride(from: 0.0, to: size.height, by: 20) {
                grid.move(to: CGPoint(x: size.width * 0.48, y: y))
                grid.addLine(to: CGPoint(x: size.width, y: y))
            }
            context.stroke(grid, with: .color(violet.opacity(0.09)), lineWidth: 1)

            let glow = CGRect(x: center.x - radius * 1.5, y: center.y - radius * 1.5,
                              width: radius * 3, height: radius * 3)
            context.fill(Path(ellipseIn: glow), with: .radialGradient(
                Gradient(colors: [violet.opacity(0.24), .clear]),
                center: center, startRadius: 0, endRadius: radius * 1.5
            ))

            for ring in 0..<4 {
                let angle = Double(ring) * .pi / 4 - 0.5
                var translated = context
                translated.translateBy(x: center.x, y: center.y)
                translated.rotate(by: .radians(angle))
                let bounds = CGRect(x: -radius * 1.25, y: -radius * 0.42,
                                    width: radius * 2.5, height: radius * 0.84)
                translated.stroke(Path(ellipseIn: bounds), with: .color(cyan.opacity(0.39 - Double(ring) * 0.06)),
                                  lineWidth: 1)
                let phase = Double(ring) * 1.7 + 0.3
                let point = CGPoint(x: CGFloat(cos(phase)) * radius * 1.25,
                                    y: CGFloat(sin(phase)) * radius * 0.42)
                translated.fill(Path(ellipseIn: CGRect(x: point.x - 2.5, y: point.y - 2.5, width: 5, height: 5)),
                                with: .color(ring.isMultiple(of: 2) ? cyan : violet))
            }

            let outer = CGRect(x: center.x - radius * 1.08, y: center.y - radius * 1.08,
                               width: radius * 2.16, height: radius * 2.16)
            context.stroke(Path(ellipseIn: outer), with: .color(violet.opacity(0.30)),
                           style: StrokeStyle(lineWidth: 1, dash: [2, 5]))
            let core = CGRect(x: center.x - 4, y: center.y - 4, width: 8, height: 8)
            context.fill(Path(ellipseIn: core), with: .color(.white.opacity(0.93)))
        }
    }
}
