import SwiftUI

@MainActor
struct CheckpointsView: View {
    let data: Workspace
    let store: WorkspaceStore

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            PageTitle(title: "Checkpoints", subtitle: "Browse archived adapters and verify their recorded weights.")
            if data.releases.isEmpty {
                Panel {
                    PanelEmpty(title: "No archived checkpoints",
                               message: "Checkpoints registered by the Python prototype appear here after a refresh.",
                               icon: "archivebox")
                }
            }
            ForEach(data.releases) { release in
                Panel {
                    HStack(alignment: .top) {
                        VStack(alignment: .leading, spacing: 5) {
                            Text(release.version).font(.title3.monospaced().weight(.semibold))
                            Text(release.experimentId).foregroundStyle(.secondary)
                        }
                        Spacer()
                        Button("Verify Weights", systemImage: "checkmark.shield") {
                            Task { await store.verify(release) }
                        }
                        .disabled(store.operation != nil)
                    }
                    Divider()
                    if !release.notes.isEmpty {
                        Text(release.notes).textSelection(.enabled)
                    }
                    Text(release.created).font(.caption).foregroundStyle(.secondary)
                    Text("SHA-256 \(release.adapterSha256)")
                        .font(.caption.monospaced())
                        .foregroundStyle(.secondary)
                        .textSelection(.enabled)
                }
            }
        }
    }
}
