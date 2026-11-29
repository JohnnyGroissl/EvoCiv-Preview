import SwiftUI

@MainActor
struct ResearchView: View {
    let data: Workspace
    let store: WorkspaceStore

    @State private var role = "scientist"
    @State private var selection: String?
    @State private var pendingOnly = false

    private var visibleProposals: [Proposal] {
        pendingOnly ? data.proposals.filter { $0.status == "pending" } : data.proposals
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            PageTitle(title: "Research", subtitle: "Read and review proposals from the local research roles.")
            Panel {
                HStack(spacing: 12) {
                    Picker("Research role", selection: $role) {
                        ForEach(["scientist", "engineer", "teacher", "critic"], id: \.self) {
                            Text($0.capitalized).tag($0)
                        }
                    }
                    .fixedSize()
                    Button("Request Proposal", systemImage: "plus") { Task { await store.propose(role: role) } }
                        .buttonStyle(.borderedProminent)
                        .disabled(store.operation != nil || !store.canRunModel)
                    Spacer(minLength: 0)
                }
                Text(store.canRunModel
                     ? (store.isBundled ? "Proposals use the model on this Mac." : "Requires the local MLX server on port 8080.")
                     : "Finish setup in Command Center first.")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }

            HStack {
                Text("Recent proposals").font(.headline).accessibilityAddTraits(.isHeader)
                Spacer()
                Toggle("Pending only", isOn: $pendingOnly)
            }

            if let proposal = visibleProposals.first(where: { $0.id == selection }) ?? visibleProposals.first {
                HStack(alignment: .top, spacing: 12) {
                    Panel {
                        ForEach(visibleProposals) { item in
                            proposalRow(item, selected: item.id == proposal.id)
                        }
                    }
                    .frame(width: 202)

                    ProposalDetail(proposal: proposal, store: store)
                        .id(proposal.id)
                }
            } else {
                Panel {
                    PanelEmpty(title: pendingOnly ? "No recent pending proposals" : "No proposals yet",
                               message: "Request a proposal from a research role to start reviewing.",
                               icon: "text.bubble")
                }
            }
        }
    }

    private func proposalRow(_ proposal: Proposal, selected: Bool) -> some View {
        Button { selection = proposal.id } label: {
            VStack(alignment: .leading, spacing: 5) {
                Label(proposal.role.capitalized, systemImage: selected ? "circle.inset.filled" : "circle")
                    .font(.subheadline.weight(.semibold))
                Text(proposal.content)
                    .foregroundStyle(.secondary)
                    .font(.caption)
                    .lineLimit(2)
                StatusPill(status: proposal.status)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(8)
            .background(selected ? Color.indigo.opacity(0.13) : Color.clear, in: RoundedRectangle(cornerRadius: 8))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(selected ? .isSelected : [])
    }
}

@MainActor
private struct ProposalDetail: View {
    let proposal: Proposal
    let store: WorkspaceStore
    @State private var confirmation = false
    @State private var trainingConfirmation = false

    var body: some View {
        Panel {
            HStack {
                Text(proposal.role.capitalized).font(.title3.weight(.semibold))
                Spacer()
                StatusPill(status: proposal.status)
            }
            Text(proposal.id)
                .font(.caption.monospaced())
                .foregroundStyle(.secondary)
                .textSelection(.enabled)
            Divider()
            Text(proposal.content)
                .textSelection(.enabled)
                .fixedSize(horizontal: false, vertical: true)

            if proposal.status == "pending" {
                HStack {
                    Button("Reject") { Task { await store.review(proposal, approve: false) } }
                    Button("Approve…") { confirmation = true }
                        .buttonStyle(.borderedProminent)
                }
                .disabled(store.operation != nil)
                .confirmationDialog("Approve this research proposal?", isPresented: $confirmation, titleVisibility: .visible) {
                    Button("Approve Proposal") { Task { await store.review(proposal, approve: true) } }
                } message: {
                    Text("Approval makes the proposal eligible for a demo training run.")
                }
            }
            if proposal.status == "approved" {
                Button("Train Demo Adapter…", systemImage: "play") { trainingConfirmation = true }
                    .disabled(store.operation != nil || !store.canRunExperiment)
                    .confirmationDialog("Run local demo training?", isPresented: $trainingConfirmation, titleVisibility: .visible) {
                        Button("Start Training") { Task { await store.train(proposal) } }
                    } message: {
                        Text("EvoCiv will run 40 steps on the demo dataset, with a 30-minute limit.")
                    }
            }
        }
    }
}
