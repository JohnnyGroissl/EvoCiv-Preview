import SwiftUI

@MainActor
struct ExperimentsView: View {
    let data: Workspace
    let store: WorkspaceStore

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            PageTitle(title: "Experiments", subtitle: "Inspect training runs and their recorded evaluation results.")

            Panel {
                Text("Recent training runs").font(.headline).accessibilityAddTraits(.isHeader)
                if data.experiments.isEmpty {
                    PanelEmpty(title: "No training runs recorded",
                               message: "Approve a proposal in Research to run demo adapter training.",
                               icon: "chart.xyaxis.line")
                }
                ForEach(data.experiments) { run in
                    Divider()
                    HStack {
                        VStack(alignment: .leading, spacing: 5) {
                            Text(run.id).font(.subheadline.monospaced())
                            Text(run.created).font(.caption).foregroundStyle(.secondary)
                        }
                        Spacer()
                        if let elapsed = run.elapsedS {
                            Text("\(elapsed.formatted(.number.precision(.fractionLength(0...1)))) s")
                                .font(.caption.monospacedDigit())
                                .foregroundStyle(.secondary)
                        }
                        StatusPill(status: run.status)
                    }
                    if let error = run.error {
                        Label(error, systemImage: "exclamationmark.circle")
                            .foregroundStyle(.secondary)
                            .textSelection(.enabled)
                    }
                    if run.status == "completed" {
                        HStack {
                            Button("Evaluate Candidate") { Task { await store.evaluate(run) } }
                                .disabled(!store.canRunExperiment)
                            Button("Archive Checkpoint") { Task { await store.archive(run) } }
                                .disabled(data.releases.contains { $0.version == run.id })
                        }
                        .disabled(store.operation != nil)
                    }
                }
            }

            Panel {
                HStack {
                    Text("Toy evaluations").font(.headline).accessibilityAddTraits(.isHeader)
                    Spacer()
                    Button("Evaluate Baseline") { Task { await store.evaluate() } }
                        .disabled(store.operation != nil || !store.canRunExperiment)
                }
                Text("Scores measure accuracy on the prototype’s synthetic tasks.")
                    .font(.caption).foregroundStyle(.secondary)
                if data.evaluations.isEmpty {
                    PanelEmpty(title: "No evaluations recorded",
                               message: "Baseline and candidate evaluations appear here after they run.",
                               icon: "checklist")
                }
                ForEach(data.evaluations) { evaluation in
                    Divider()
                    DisclosureGroup {
                        VStack(alignment: .leading, spacing: 10) {
                            Text(evaluation.created).font(.caption).foregroundStyle(.secondary)
                            ForEach(evaluation.scores.keys.sorted(), id: \.self) { family in
                                if let score = evaluation.scores[family] {
                                    HStack {
                                        Text(family == "all" ? "Overall" : family.capitalized)
                                            .frame(width: 96, alignment: .leading)
                                        ProgressView(value: score, total: 1).tint(.indigo)
                                            .accessibilityHidden(true)
                                        Text(score, format: .percent.precision(.fractionLength(1)))
                                            .monospacedDigit()
                                            .frame(width: 58, alignment: .trailing)
                                    }
                                    .accessibilityElement(children: .combine)
                                }
                            }
                        }
                        .padding(.vertical, 8)
                    } label: {
                        VStack(alignment: .leading, spacing: 3) {
                            Text(evaluation.experimentId ?? "Baseline").font(.subheadline.weight(.semibold))
                            Text(evaluation.id).font(.caption.monospaced()).foregroundStyle(.secondary)
                        }
                    }
                }
            }
        }
    }
}
