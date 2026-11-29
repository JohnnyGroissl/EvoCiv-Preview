import SwiftUI

@MainActor
struct CivilizationPanel: View {
    let fast: FastResearchStore
    let locked: Bool
    let minutes: Int
    let steps: Int
    let benchmarkPrepared: Bool
    let benchmarkCount: Int
    @State private var epochs = 1
    @State private var inherit = false
    @State private var trialMinutes = 30
    @State private var trialInherit = false
    private var snapshot: [String: Any] { fast.snapshot["civilization"] as? [String: Any] ?? [:] }
    private var agents: [String: [String: Any]] { snapshot["agents"] as? [String: [String: Any]] ?? [:] }
    private var student: [String: Any]? { snapshot["student"] as? [String: Any] }
    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
        Panel {
            Text("Research civilization").font(.headline)
            Text("Two persistent private specialists and a shared student. Children inherit neural weights and mutate bounded research strategies. Only verified peer solutions select lessons; independent checks decide which adapters survive.").font(.caption).foregroundStyle(.secondary)
            ForEach(["reasoner","linguist"], id: \.self) { name in
                HStack {
                    Text(name.capitalized).fontWeight(.medium)
                    Spacer()
                    Text(agents[name]?["id"] as? String ?? "No accepted adapter").font(.caption.monospaced())
                }
                if let agent = agents[name], let genome = agent["genome"] as? [String: Any] {
                    Text("Generation \(agent["generation"] as? Int ?? 0) • \(genome["strategy"] as? String ?? "unknown") • difficulty \(genome["level"] as? Int ?? 3) • replay cap \(genome["replay"] as? Int ?? 6)").font(.caption).foregroundStyle(.secondary)
                }
            }
            Text("Shared student: \(student?["id"] as? String ?? "No accepted adapter")").font(.caption.monospaced())
            Stepper("\(epochs) civilization epochs", value: $epochs, in: 1...3).disabled(locked)
            Toggle("Initialize from accepted V4 champion", isOn: $inherit).disabled(locked || snapshot["initialized"] as? Bool == true)
            Button("Run civilization", systemImage: "person.2.fill") {
                var args = ["civilization-run","--epochs",String(epochs),"--steps",String(steps),"--minutes",String(minutes)]
                if inherit { args.append("--inherit-v4") }
                let command = args
                Task { await fast.execute(command) }
            }.buttonStyle(.borderedProminent).disabled(locked)
            Button("Evaluate civilization student", systemImage: "chart.bar.xaxis") {
                Task { await fast.execute(["benchmark","--lineage","civilization","--count",String(benchmarkCount),"--minutes",String(minutes)]) }
            }.disabled(locked || student == nil || !benchmarkPrepared)
            Button("Export civilization student", systemImage: "square.and.arrow.up") {
                Task { await fast.execute(["export","--civilization"]) }
            }.disabled(locked || student == nil)
            if let reports = snapshot["reports"] as? [[String: Any]], let latest = reports.first {
                Divider()
                Text(latest["complete"] as? Bool == true ? "Latest epoch completed" : "Latest epoch incomplete").font(.subheadline.bold())
                if let teaching = latest["teaching"] as? [String: Any] {
                    Text("Matched peer lessons: \(teaching["pairs"] as? Int ?? 0)").font(.caption)
                    Text("Student: \(teaching["status"] as? String ?? "pending")").font(.caption)
                }
            }
            Text("Specialist training adds compute; this is not yet an equal-total-compute comparison. V2/V4 registries are unchanged.").font(.caption).foregroundStyle(.secondary)
        }
        Panel {
            Text("Civilization efficiency experiment").font(.headline)
            Text("Fresh isolated civilization versus a single adaptive learner. Same starting weights and wall-clock allocation. No live checkpoint promotion.").font(.caption).foregroundStyle(.secondary)
            Stepper("\(trialMinutes) minutes per arm", value: $trialMinutes, in: 5...75, step: 5).disabled(locked)
            Toggle("Both arms start from V4 champion", isOn: $trialInherit).disabled(locked)
            Text("Total allocated: \(2 * trialMinutes + 15) min plus model setup").font(.caption)
            Button("Run controlled compute trial", systemImage: "scalemass") {
                var args = ["compute-trial","--arm-minutes",String(trialMinutes),"--eval-minutes","15","--steps",String(steps)]
                if trialInherit { args.append("--inherit-v4") }
                let command = args
                Task { await fast.execute(command) }
            }.buttonStyle(.borderedProminent).disabled(locked)
            let data = fast.snapshot["compute_trials"] as? [String: Any] ?? [:]
            if let reports = data["reports"] as? [[String: Any]], let report = reports.first {
                Divider()
                Text(report["complete"] as? Bool == true ? "Latest trial completed" : "Latest trial incomplete").font(.subheadline.bold())
                if let arms = report["arms"] as? [String: [String: Any]] {
                    ForEach(["civilization","baseline"], id: \.self) { name in
                        if let arm = arms[name] {
                            Text("\(name.capitalized): \(arm["completed_epochs"] as? Int ?? 0) completed epochs; \(arm["accepted_student_updates"] as? Int ?? 0) accepted updates").font(.caption)
                            if let elapsed = arm["elapsed_seconds"] as? Double {
                                Text("Elapsed: \(elapsed / 60, format: .number.precision(.fractionLength(1))) min").font(.caption)
                            }
                        }
                    }
                }
                if let comparison = report["comparison"] as? [String: Any],
                   let paired = comparison["civilization_vs_baseline"] as? [String: Any],
                   let delta = paired["delta"] as? Double {
                    Text("Civilization minus baseline: \(delta.formatted(.percent.precision(.fractionLength(1)))) points in accuracy").font(.caption.bold())
                }
            }
            Text("Equal allocated time is not equal GPU FLOPs. Final tests are procedural, not proof of general intelligence.").font(.caption).foregroundStyle(.secondary)
        }
        }
    }
}
