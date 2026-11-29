import SwiftUI

@MainActor
struct OverviewView: View {
    let data: Workspace
    let store: WorkspaceStore
    let navigate: (LabSection) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            WorkspaceHero(initialized: !store.needsSetup, bundled: store.isBundled, preparing: store.operation != nil) {
                if !store.needsSetup {
                    Button("Open Research", systemImage: "arrow.right") { navigate(.research) }
                        .buttonStyle(.borderedProminent)
                        .tint(Color(red: 0.32, green: 0.32, blue: 0.78))
                } else {
                    Button(store.isBundled ? "Retry Setup" : "Set Up Workspace", systemImage: "arrow.down.circle") {
                        Task { await store.initialize() }
                    }
                        .buttonStyle(.borderedProminent)
                        .tint(Color(red: 0.32, green: 0.32, blue: 0.78))
                        .disabled(store.operation != nil)
                }
            }

            HStack(alignment: .top, spacing: 12) {
                metric("Pending review", data.proposalCounts["pending", default: 0], icon: "lightbulb", tone: .indigo)
                metric("Experiments", data.experimentCount, icon: "waveform.path", tone: .teal)
                metric("Checkpoints", data.releaseCount, icon: "archivebox", tone: .purple)
            }

            HStack(alignment: .top, spacing: 12) {
                Panel {
                    sectionHeader("Research queue", target: .research)
                    let pending = data.proposals.filter { $0.status == "pending" }.prefix(3)
                    if pending.isEmpty {
                        PanelEmpty(title: "No recent proposals to review",
                                   message: "New proposals appear here when a research role submits them.",
                                   icon: "tray")
                    } else {
                        ForEach(pending) { proposal in
                            VStack(alignment: .leading, spacing: 4) {
                                Text(proposal.role.capitalized).font(.subheadline.weight(.semibold))
                                Text(proposal.content).lineLimit(2).foregroundStyle(.secondary)
                            }
                            if proposal.id != pending.last?.id { Divider() }
                        }
                    }
                }
                Panel {
                    sectionHeader("Latest experiment", target: .experiments)
                    if let experiment = data.experiments.first {
                        Text(experiment.id).font(.system(.subheadline, design: .monospaced))
                        StatusPill(status: experiment.status)
                        if let error = experiment.error {
                            Text(error).foregroundStyle(.secondary).lineLimit(3)
                        }
                    } else {
                        PanelEmpty(title: "No training runs yet",
                                   message: "Completed and failed runs appear here when recorded by the prototype.",
                                   icon: "chart.xyaxis.line")
                    }
                }
            }

            Label(data.baseModel, systemImage: "cpu")
                .font(.caption.monospaced())
                .foregroundStyle(.secondary)
                .textSelection(.enabled)
                .accessibilityLabel("Base model: \(data.baseModel)")
        }
    }

    private func metric(_ title: String, _ value: Int, icon: String, tone: Color) -> some View {
        Panel {
            Image(systemName: icon)
                .font(.system(size: 15, weight: .semibold))
                .foregroundStyle(tone)
                .frame(width: 31, height: 31)
                .background(tone.opacity(0.13), in: RoundedRectangle(cornerRadius: 8))
                .accessibilityHidden(true)
            Text(value, format: .number)
                .font(.system(size: 30, weight: .semibold, design: .monospaced))
                .monospacedDigit()
            Text(title).font(.subheadline).foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(title): \(value)")
    }

    private func sectionHeader(_ title: String, target: LabSection) -> some View {
        HStack {
            Text(title).font(.headline).accessibilityAddTraits(.isHeader)
            Spacer(minLength: 6)
            Button { navigate(target) } label: {
                Image(systemName: "arrow.up.right")
            }
            .buttonStyle(.borderless)
            .accessibilityLabel("Open \(target.rawValue)")
            .help("Open \(target.rawValue)")
        }
    }
}
