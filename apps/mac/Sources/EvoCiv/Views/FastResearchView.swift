import SwiftUI

@MainActor
struct FastResearchView: View {
    let fast: FastResearchStore
    let legacyBusy: Bool
    @State private var minutes = 90
    @State private var rounds = 2
    @State private var steps = 24
    @State private var prompt = ""
    @State private var requireKnowledge = false
    @State private var inheritV2 = false
    @State private var useGrounded = true
    @State private var benchmarkCount = 24
    private var benchmarks: [String: Any] { fast.snapshot["public_benchmark"] as? [String: Any] ?? [:] }
    private var benchmarkPrepared: Bool { benchmarks["prepared"] as? Bool ?? false }
    private var grounded: [String: Any] { fast.snapshot["grounded"] as? [String: Any] ?? [:] }
    private var groundedChampion: [String: Any]? { grounded["champion"] as? [String: Any] }
    private var activeChampion: [String: Any]? { useGrounded ? groundedChampion : fast.champion }
    private var shownReports: [[String: Any]] { useGrounded ? grounded["reports"] as? [[String: Any]] ?? [] : fast.reports }
    private var locked: Bool { fast.busy || fast.active || legacyBusy }

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            PageTitle(title: "Fast Research", subtitle: "Local 0.5B model • controlled research alpha • no cloud compute")
            Panel {
                HStack {
                    VStack(alignment: .leading, spacing: 6) {
                        Text((fast.state["state"] as? String ?? "idle").capitalized).font(.title2.bold())
                        Text(fast.state["stage"] as? String ?? "Ready").foregroundStyle(.secondary)
                        if let n = fast.state["round"] as? Int, let total = fast.state["rounds"] as? Int {
                            Text("Round \(n) of \(total)").font(.caption)
                        }
                    }
                    Spacer()
                    if fast.active || fast.busy { ProgressView().controlSize(.small) }
                    Button(role: .destructive) { Task { await fast.stop() } } label: { Label("Stop", systemImage: "stop.fill") }
                        .disabled(!fast.active && !fast.busy)
                }
                if let e = fast.error ?? fast.state["error"] as? String {
                    Text(e).foregroundStyle(.red).textSelection(.enabled)
                }
                if let elapsed = fast.state["elapsed_seconds"] as? Int {
                    Text("Elapsed: \(elapsed / 60)m \(elapsed % 60)s").font(.caption.monospacedDigit())
                }
                if let mem = fast.state["memory_available_gib"] as? Double, let disk = fast.state["disk_free_gib"] as? Double {
                    Text("Available memory: \(mem.formatted(.number.precision(.fractionLength(1)))) GiB • Free disk: \(disk.formatted(.number.precision(.fractionLength(1)))) GiB").font(.caption).foregroundStyle(.secondary)
                }
                if let log = fast.state["log_tail"] as? String, !log.isEmpty {
                    Text(log).font(.caption.monospaced()).textSelection(.enabled)
                }
                Divider()
                Stepper("Session budget: \(minutes) min", value: $minutes, in: 5...180, step: 5).disabled(locked)
                Stepper("Research rounds: \(rounds)", value: $rounds, in: 1...5).disabled(locked)
                Stepper("Steps per candidate/control: \(steps)", value: $steps, in: 8...100, step: 4).disabled(locked)
                Picker("Research engine", selection: $useGrounded) {
                    Text("Grounded V4").tag(true)
                    Text("Legacy V2").tag(false)
                }.pickerStyle(.segmented).disabled(locked)
                if useGrounded {
                    Toggle("Require imported external knowledge", isOn: $requireKnowledge).disabled(locked)
                    Toggle("Use existing V2 checkpoint as initial parent", isOn: $inheritV2).disabled(locked || groundedChampion != nil)
                    Text("V4 preserves the V2 registry and evaluates a separate model lineage.").font(.caption).foregroundStyle(.secondary)
                }
                Button("Start Research", systemImage: "play.fill") {
                    var args = [useGrounded ? "grounded-run" : "run","--minutes",String(minutes),"--rounds",String(rounds),"--steps",String(steps)]
                    if useGrounded && requireKnowledge { args.append("--require-knowledge") }
                    if useGrounded && inheritV2 { args.append("--inherit-v2") }
                    let command = args
                    Task { await fast.execute(command) }
                }.buttonStyle(.borderedProminent).disabled(locked)
                Text("First run downloads the pinned Qwen2.5 0.5B model. Runs are sequential; the supervisor stops at the budget. No improvement is guaranteed.").font(.caption).foregroundStyle(.secondary)
            }
            if useGrounded {
                Panel {
                    Text("External knowledge").font(.headline)
                    Text(grounded["knowledge"] is [String: Any] ? "Source snapshot imported" : "No source imported").foregroundStyle(.secondary)
                    Text("World Bank Country API metadata. Imports are explicit; data remains local. Review source terms before importing.").font(.caption)
                    if let url = URL(string: "https://www.worldbank.org/ext/en/legal/terms-conditions/datasets") {
                        Link("World Bank data terms", destination: url)
                    }
                    Button("Import World Bank snapshot", systemImage: "arrow.down.circle") {
                        Task { await fast.execute(["import-worldbank"]) }
                    }.disabled(locked)
                    Text("Replay examples: \(grounded["replay_records"] as? Int ?? 0)").font(.caption)
                    let methods = grounded["methods"] as? [[String: Any]] ?? []
                    Text("Learning-method trials: \(methods.count)").font(.caption)
                }
            }
            Panel {
                Text("Model lineage").font(.headline)
                Text(activeChampion?["id"] as? String ?? "Base model — no promoted candidate").font(.body.monospaced())
                if useGrounded, groundedChampion == nil, let initial = grounded["initial_parent"] as? [String: Any], let id = initial["id"] as? String {
                    Text("Inherited initial parent: \(id)").font(.caption)
                }
                if let parent = activeChampion?["parent"] as? String {
                    Text("Parent: \(parent)").font(.caption)
                }
                Button("Export current candidate", systemImage: "square.and.arrow.up") {
                    Task { await fast.execute(useGrounded ? ["export","--grounded"] : ["export"]) }
                }.disabled(locked || activeChampion == nil)
                Text("Export creates a fused local model and checks that it reloads; full equivalence is not established.").font(.caption).foregroundStyle(.secondary)
                Button("Run transfer audit", systemImage: "checkmark.shield") {
                    Task { await fast.execute(useGrounded ? ["audit","--grounded","--seed","713041"] : ["audit","--seed","713041"]) }
                }.disabled(locked || activeChampion == nil)
                Text("Fixed-seed audit for comparison across generations. Not used for promotion.").font(.caption).foregroundStyle(.secondary)
                HStack {
                    TextField("Test the current model", text: $prompt)
                    Button("Send") { let query = prompt; Task { await fast.execute(useGrounded ? ["chat","--grounded",query] : ["chat",query]) } }
                        .disabled(locked || (useGrounded && activeChampion == nil) || prompt.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
                if !fast.output.isEmpty { Text(fast.output).textSelection(.enabled) }
                if let root = fast.snapshot["root"] as? String { Text(root).font(.caption).textSelection(.enabled) }
            }
            CivilizationPanel(fast: fast, locked: locked, minutes: minutes, steps: steps, benchmarkPrepared: benchmarkPrepared, benchmarkCount: benchmarkCount)
            Panel {
                Text("Independent public evaluation").font(.headline)
                Text("GSM8K mathematics and ARC-Easy science. Fixed test subsets, no training or promotion feedback. Public questions may occur in pretraining.").font(.caption).foregroundStyle(.secondary)
                HStack {
                    Button("Import benchmark datasets", systemImage: "arrow.down.circle") {
                        Task { await fast.execute(["benchmark-prepare"]) }
                    }.disabled(locked)
                    Text(benchmarkPrepared ? "Prepared" : "Not imported").font(.caption)
                }
                Stepper("\(benchmarkCount) questions per dataset", value: $benchmarkCount, in: 8...96, step: 8).disabled(locked)
                Button("Compare on public benchmarks", systemImage: "chart.bar.xaxis") {
                    let lineage = activeChampion == nil ? "base" : useGrounded ? "v4" : "v2"
                    let count = String(benchmarkCount)
                    Task { await fast.execute(["benchmark","--lineage",lineage,"--count",count,"--minutes",String(minutes)]) }
                }.disabled(locked || !benchmarkPrepared)
                let reports = benchmarks["reports"] as? [[String: Any]] ?? []
                if let report = reports.first {
                    let complete = report["complete"] as? Bool ?? false
                    Text(complete ? "Latest evaluation complete" : "Latest evaluation incomplete").font(.subheadline.bold())
                    if let count = report["count_per_dataset"] as? Int, let seed = report["seed"] as? Int {
                        Text("\(count) questions per dataset • seed \(seed)").font(.caption)
                    }
                    if let models = report["models"] as? [String: [String: Any]] {
                        ForEach(["base","champion"], id: \.self) { model in
                            if let result = models[model], let scores = result["scores"] as? [String: [String: Any]] {
                                Text("\(model.capitalized): \(result["id"] as? String ?? "")").font(.caption.monospaced())
                                ForEach(["gsm8k","arc_easy"], id: \.self) { name in
                                    if let score = scores[name], let accuracy = score["accuracy"] as? Double {
                                        HStack {
                                            Text(name == "gsm8k" ? "GSM8K" : "ARC-Easy").frame(width: 90, alignment: .leading)
                                            ProgressView(value: accuracy, total: 1)
                                            Text(accuracy, format: .percent.precision(.fractionLength(1)))
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                if let url = URL(string: "https://huggingface.co/datasets/openai/gsm8k") {
                    Link("GSM8K source and license", destination: url)
                }
                if let url = URL(string: "https://huggingface.co/datasets/allenai/ai2_arc") {
                    Link("ARC source and license", destination: url)
                }
            }
            if !useGrounded { Panel {
                Text("Research team").font(.headline)
                Text("Four persistent role records; shared model weights, sequential execution.").font(.caption).foregroundStyle(.secondary)
                ForEach(fast.agents.keys.sorted(), id: \.self) { name in
                    let a = fast.agents[name] as? [String: Any] ?? [:]
                    let votes = a["votes"] as? [[String: Any]] ?? []
                    HStack {
                        Text(name.capitalized).fontWeight(.medium)
                        Spacer()
                        Text("\(votes.count) proposals").foregroundStyle(.secondary)
                    }
                    if let last = votes.last?["output"] as? String { Text(last).font(.caption) }
                }
            }
            }
            Panel {
                Text("Research news & benchmarks").font(.headline)
                Text("Recorded screening results only. These synthetic tasks do not measure broad intelligence.").font(.caption).foregroundStyle(.secondary)
                if shownReports.isEmpty { Text("No completed comparisons.").foregroundStyle(.secondary) }
                ForEach(Array(shownReports.enumerated()), id: \.offset) { entry in
                    let report = entry.element
                    Divider()
                    let promoted = report["promoted"] as? Bool ?? false
                    let pending = report["finalized"] as? Bool == false
                    let identical = report["identical_training"] as? Bool == true
                    Text(pending ? "Incomplete comparison" : identical ? "No distinct training contrast" : promoted ? "Candidate promoted after confirmation" : "Candidate not promoted").font(.subheadline.bold())
                    Text(report["run"] as? String ?? "").font(.caption.monospaced())
                    Text("Curriculum: \(report["recipe"] as? String ?? "unknown")")
                    if let knowledge = report["knowledge_recall"] as? [String: Double],
                       let parent = knowledge["parent"], let candidate = knowledge["candidate"] {
                        Text("Source recall: \(parent.formatted(.percent)) → \(candidate.formatted(.percent))").font(.caption)
                    }
                    if let strict = report["strict"] as? [String: Double], let value = strict["candidate"] {
                        Text("Candidate strict accuracy: \(value.formatted(.percent))").font(.caption)
                    }
                    if let all = report["scores"] as? [String: [String: Double]] {
                        ForEach(["parent","control","candidate"], id: \.self) { key in
                            if let value = all[key]?["all"] {
                                HStack {
                                    Text(key.capitalized).frame(width: 84, alignment: .leading)
                                    ProgressView(value: value, total: 1)
                                    Text(value, format: .percent.precision(.fractionLength(1)))
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
