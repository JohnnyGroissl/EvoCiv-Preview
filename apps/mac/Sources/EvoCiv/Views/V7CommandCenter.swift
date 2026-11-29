import SwiftUI
import Charts

private let canvas = EvoDesign.canvas
private let panel = EvoDesign.surface
private let accent = EvoDesign.accent
private let muted = EvoDesign.muted

private enum V7Page: String, CaseIterable, Identifiable {
    case overview = "Overview", research = "Research", civilization = "Civilization"
    case benchmarks = "Benchmarks", models = "Models", news = "Research journal"
    case activity = "Activity", settings = "Settings", community = "Community", lineages = "Lineages"
    var id: String { rawValue }
    var friendlyTitle: String {
        switch self {
        case .civilization: return "Campus"
        case .overview: return "Summary"
        case .research: return "Experiments"
        case .benchmarks: return "Results"
        case .lineages: return "Generations"
        case .models: return "Models"
        case .news: return "Journal"
        case .community: return "Exchange"
        case .activity: return "Activity"
        case .settings: return "Settings"
        }
    }
    var section: EvoDestination {
        switch self {
        case .civilization,.overview: return .home
        case .research,.activity: return .lab
        case .benchmarks,.lineages,.models: return .library
        case .news,.community: return .network
        case .settings: return .settings
        }
    }
    var icon: String {
        switch self {
        case .overview: return "square.grid.2x2"
        case .research: return "flask"
        case .civilization: return "building.2.crop.circle"
        case .lineages: return "arrow.triangle.branch"
        case .community: return "globe"
        case .benchmarks: return "chart.xyaxis.line"
        case .models: return "shippingbox"
        case .news: return "newspaper"
        case .activity: return "waveform.path"
        case .settings: return "gearshape"
        }
    }
    var subtitle: String {
        switch self {
        case .overview: return "Local intelligence research, measured against evidence."
        case .research: return "Configure and execute a reproducible experiment."
        case .civilization: return "Your research campus, citizens and progression."
        case .lineages: return "Actual checkpoint inheritance and independently gated descendants."
        case .community: return "Portable local research contributions."
        case .benchmarks: return "Compare checkpoints on the same recorded evaluation."
        case .models: return "Inspect local adapter artifacts and their provenance."
        case .news: return "A factual record of completed experiments and setbacks."
        case .activity: return "Live worker output and persistent job logs."
        case .settings: return "Runtime, workspace and resource configuration."
        }
    }
}

private enum EvoDestination: String, CaseIterable, Identifiable {
    case home = "Civilization", lab = "Research", library = "Discoveries", network = "Community", settings = "Settings"
    var id: String { rawValue }
    var pages: [V7Page] {
        switch self {
        case .home: return [.civilization,.overview]
        case .lab: return [.research,.activity]
        case .library: return [.benchmarks,.lineages,.models]
        case .network: return [.news,.community]
        case .settings: return [.settings]
        }
    }
    var icon: String {
        switch self {
        case .home: return "building.2"
        case .lab: return "flask"
        case .library: return "books.vertical"
        case .network: return "person.2"
        case .settings: return "gearshape"
        }
    }
    var detail: String {
        switch self {
        case .home: return "Explore & meet citizens"
        case .lab: return "Run & monitor experiments"
        case .library: return "Inspect evidence & models"
        case .network: return "Read & exchange findings"
        case .settings: return "Manage your workspace"
        }
    }
}

@MainActor
struct V7CommandCenter: View {
    @Bindable var store: V7Workspace
    @State private var page: V7Page = .civilization
    @State private var confirmStop = false
    @State private var showCommands = false
    @State private var lastPages: [EvoDestination:V7Page] = [:]
    private func navigate(_ destination:EvoDestination) { page=lastPages[destination] ?? destination.pages[0] }
    var body: some View {
        HStack(spacing: 0) {
            sidebar
            Rectangle().fill(.white.opacity(0.08)).frame(width: 1)
            VStack(spacing: 0) {
                header
                Divider().overlay(EvoDesign.rule)
                if page.section.pages.count>1 {
                    EvoTabStrip(items:page.section.pages,selection:page,title:{$0.friendlyTitle},action:{page=$0})
                    Divider().overlay(EvoDesign.rule)
                }
                if let error = store.error { banner(error, icon: "exclamationmark.triangle", color: .orange) }
                if let notice = store.notice { banner(notice, icon: "info.circle", color: accent) }
                ScrollView {
                    VStack(alignment: .leading, spacing: 20) {
                        switch page {
                        case .overview: overview
                        case .research: V7ResearchPane(store: store, onStarted: { page = .activity })
                        case .civilization:
                            if let city = store.city {
                                V8CampusView(
                                    store: store,
                                    city: city,
                                    onRun: { job in
                                        store.prepareGuided(job)
                                        page = .research
                                    },
                                    onEvidence: { id in
                                        store.selectedRun = id
                                        page = .benchmarks
                                    },
                                    onStarted: { page = .activity }
                                )
                            } else if store.snapshot != nil {
                                V8FoundingView(store: store)
                            } else if let message = store.connectionError {
                                V7Card(title: "Couldn’t open the workspace", subtitle: message) {
                                    HStack {
                                        Button("Retry") { Task { await store.refreshManually() } }
                                        Button("Choose workspace…") { store.chooseWorkspace() }
                                    }
                                }
                            } else { ProgressView("Connecting to local workspace…") }
                        case .lineages: civilization
                        case .community: V8CommunityView(store: store)
                        case .benchmarks: V7BenchmarksPane(store: store)
                        case .models: models
                        case .news: journal
                        case .activity: activity
                        case .settings: settings
                        }
                    }
                    .padding(.horizontal, 30)
                    .padding(.vertical, 24)
                    .frame(maxWidth: 1350)
                    .frame(maxWidth: .infinity, alignment: .topLeading)
                }
            }
        }
        .background(canvas)
        .foregroundStyle(EvoDesign.ink)
        .preferredColorScheme(.dark)
        .tint(accent)
        .onChange(of:page) { _,value in lastPages[value.section]=value }
        .task {
            while !Task.isCancelled {
                await store.refresh()
                try? await Task.sleep(for: .seconds(2))
            }
        }
        .sheet(isPresented: $showCommands) {
            EvoCommandPalette(page: $page, store: store).frame(width: 540)
        }
        .confirmationDialog("Stop the active V7 experiment?", isPresented: $confirmStop, titleVisibility: .visible) {
            Button("Request stop", role: .destructive) { Task { await store.stop() } }
        } message: { Text("The engine will terminate its current worker at the next safety check. Existing completed checkpoints are preserved.") }
    }
    private var sidebar: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 10) {
                EvoMark().frame(width: 27,height: 27)
                VStack(alignment:.leading,spacing:3) {
                    Text("EvoCiv").font(.system(size:18,weight:.semibold))
                    Text(store.city?.name ?? "Local research").font(.system(size:11)).foregroundStyle(muted).lineLimit(1)
                }
                Spacer(minLength:0)
            }.padding(.horizontal,11).padding(.top,18).padding(.bottom,21)
            Button { showCommands = true } label: {
                HStack(spacing:8) {
                    Image(systemName:"magnifyingglass").font(.system(size:12,weight:.medium))
                    Text("Quick search").font(.system(size:12))
                    Spacer(minLength:0)
                    EvoKeycap(text:"⌘ K")
                }.padding(.horizontal,9).frame(height:31)
                    .foregroundStyle(muted)
                    .background(canvas,in:RoundedRectangle(cornerRadius:6))
                    .overlay(RoundedRectangle(cornerRadius:6).strokeBorder(EvoDesign.rule))
            }.buttonStyle(.plain).keyboardShortcut("k",modifiers:.command).padding(.bottom,20)
            EvoSectionLabel(text:"Workspace").padding(.leading,10).padding(.bottom,7)
            ScrollView {
                VStack(alignment:.leading,spacing:6) {
                    ForEach(EvoDestination.allCases.filter{$0 != .settings}) { destination in
                        destinationRow(destination)
                    }
                }
            }.scrollIndicators(.hidden)
            Spacer(minLength:8)
            Divider().padding(.vertical,10)
            EvoNavRow(title:"Settings",icon:EvoDestination.settings.icon,selected:page.section == .settings) { navigate(.settings) }
            HStack(spacing:8) {
                EvoStatusDot(active:store.active)
                VStack(alignment:.leading,spacing:3) {
                    Text(store.active ? "Local engine running" : "Local engine idle").font(.system(size:11,weight:.medium))
                    Text("Apple Silicon · V8").font(.system(size:10)).foregroundStyle(muted)
                }
                Spacer(minLength:0)
            }.padding(.horizontal,10).padding(.vertical,15)
        }.padding(.horizontal,12)
        .frame(width:205)
        .background(EvoDesign.sidebar)
    }
    private func destinationRow(_ destination:EvoDestination)->some View {
        Button { navigate(destination) } label: {
            HStack(alignment:.center,spacing:9) {
                Image(systemName:destination.icon).font(.system(size:16,weight:.medium)).frame(width:26)
                    .foregroundStyle(page.section==destination ? accent : muted)
                VStack(alignment:.leading,spacing:4) {
                    Text(destination.rawValue).font(.system(size:13,weight:.semibold))
                    Text(destination.detail).font(.system(size:10)).foregroundStyle(muted).fixedSize(horizontal:false,vertical:true)
                }
                Spacer(minLength:0)
                if page.section==destination { Image(systemName:"chevron.right").font(.system(size:9,weight:.semibold)).foregroundStyle(accent) }
            }.padding(9).frame(maxWidth:.infinity,alignment:.leading)
            .background(page.section==destination ? EvoDesign.elevated:.clear,in:RoundedRectangle(cornerRadius:7))
            .contentShape(Rectangle())
        }.buttonStyle(.plain).accessibilityAddTraits(page.section==destination ? .isSelected:[])
        .accessibilityHint(destination.detail)
    }
    private var header: some View {
        HStack(spacing:12) {
            Image(systemName:page.section.icon).font(.system(size:14,weight:.medium)).foregroundStyle(muted)
            Text(page.section.rawValue).font(.system(size:15,weight:.semibold))
            Spacer(minLength:8)
            if store.active {
                ProgressView().controlSize(.small)
                Button("Stop", systemImage:"stop.circle") { confirmStop=true }.buttonStyle(.bordered)
            }
            Button { Task { await store.refreshManually() } } label: {
                Image(systemName:"arrow.clockwise").font(.system(size:13,weight:.medium))
            }.buttonStyle(.borderless).accessibilityLabel("Refresh workspace")
                .help("Refresh workspace").keyboardShortcut("r",modifiers:.command)
            Button("New experiment",systemImage:"plus") { page = .research }
                .buttonStyle(EvoActionStyle(kind:.primary)).keyboardShortcut("n",modifiers:.command)
        }.padding(.horizontal,22).frame(height:52)
    }
    private func banner(_ text: String, icon: String, color: Color) -> some View {
        HStack(alignment: .top) {
            Image(systemName: icon)
            Text(text).font(.caption).textSelection(.enabled).lineLimit(5)
            Spacer()
            Button { store.error = nil; store.notice = nil } label: { Image(systemName: "xmark") }.buttonStyle(.plain).accessibilityLabel("Dismiss message")
        }.foregroundStyle(color).padding(12).frame(maxWidth: .infinity, alignment: .leading).background(color.opacity(0.08))
    }
    private var overview: some View {
        VStack(alignment: .leading, spacing: 20) {
            VStack(alignment: .leading, spacing: 12) {
                HStack {
                    Label("RESEARCH MISSION", systemImage: "sparkle").font(.caption.monospaced().weight(.medium)).foregroundStyle(accent)
                    Spacer()
                    Text("EXPERIMENTAL").font(.caption2.monospaced()).foregroundStyle(muted)
                }
                Text("Intelligence that learns.\nProgress that can be proven.").font(.system(size: 32, weight: .semibold))
                Text("Develop a small, standalone language model through verified learning. Every improvement must survive independent evaluation.").font(.subheadline).foregroundStyle(muted).frame(maxWidth: 620, alignment: .leading)
                HStack {
                    Button("Explore civilization", systemImage: "arrow.right") { page = .civilization }.buttonStyle(EvoActionStyle(kind:.primary))
                    Button("View evidence") { page = .benchmarks }.buttonStyle(.bordered)
                }.padding(.top, 4)
            }.padding(24).frame(maxWidth: .infinity, alignment: .leading)
            .background(panel, in: RoundedRectangle(cornerRadius: EvoDesign.radius))
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 145), spacing: 12)], spacing: 12) {
                stat("Experiments", "\(store.runs.count)", "Recorded V7 runs", "flask")
                stat("Completed", "\(store.runs.filter(\.complete).count)", "Not necessarily successful", "checkmark.circle")
                stat("Adapters", "\(store.snapshot?.checkpoints.count ?? 0)", "Local artifact records", "shippingbox")
                stat("Accepted heirs", "\(store.runs.reduce(0) { $0 + $1.accepted })", "School trial promotions", "arrow.triangle.branch")
            }
            V7Card(title: "Latest evidence", subtitle: "Select a run to inspect its recorded metrics.") {
                if store.runs.isEmpty { empty("No V7 evidence found", "Choose your existing workspace in Settings, or start a qualification experiment.") }
                ForEach(Array(store.runs.prefix(5))) { run in
                    Button {
                        store.selectedRun = run.id; page = .benchmarks
                    } label: { runRow(run) }.buttonStyle(.plain)
                    Divider()
                }
            }
            V7Card(title: "Local resources", subtitle: "Available resources, not estimated usage.") {
                HStack {
                    stat("Free disk", bytes(store.snapshot?.diskFree), "Workspace volume", "internaldrive")
                    stat("Available memory", bytes(store.snapshot?.memoryAvailable), "System-reported", "memorychip")
                }
            }
        }
    }
    private var civilization: some View {
        VStack(alignment: .leading, spacing: 16) {
            V7Card(title: "Organization state", subtitle: "Current V7 school engine") {
                Label("Citizen identities and local model consultations are available; autonomous training is not yet verified.", systemImage: "info.circle").foregroundStyle(muted)
                Text("The implemented civilization experiment compares adaptive education with balanced education. Both lineages inherit the same founder; a descendant is accepted only after the defined evaluation gates pass.").font(.subheadline).foregroundStyle(muted)
                HStack {
                    stat("School runs", "\(store.runs.filter { $0.kind == "School" }.count)", "Controlled trials", "graduationcap")
                    stat("Accepted", "\(store.runs.reduce(0) { $0 + $1.accepted })", "Recorded promotions", "checkmark.seal")
                }
            }
            ForEach(store.runs.filter { $0.kind == "School" || $0.kind == "Repair" }) { run in
                V7Card(title: run.kind + " experiment", subtitle: run.id) {
                    HStack(alignment: .top, spacing: 16) {
                        stat("Attempts", "\(run.attempts)", "Trained candidates", "brain.head.profile")
                        stat("Accepted", "\(run.accepted)", "School promotions", "checkmark.shield")
                    }
                    if !run.source.isEmpty { Text("Founder: " + run.source).font(.caption.monospaced()).foregroundStyle(muted) }
                    if !run.stages.isEmpty {
                        Divider()
                        ForEach(run.stages.sorted { ($0.generation, $0.arm) < ($1.generation, $1.arm) }) { stage in
                            HStack(spacing: 12) {
                                Image(systemName: stage.accepted ? "checkmark.circle.fill" : "xmark.circle")
                                    .foregroundStyle(stage.accepted ? Color.green : .orange)
                                Text("Generation \(stage.generation)").font(.caption.weight(.medium))
                                Text(stage.arm.capitalized).font(.caption).foregroundStyle(muted)
                                Spacer()
                                if let delta = stage.delta {
                                    Text(String(format: "%+.1f pp", delta * 100)).font(.caption.monospacedDigit())
                                        .foregroundStyle(delta >= 0 ? Color.green : .orange)
                                }
                                Text(stage.accepted ? "Accepted" : "Not accepted").font(.caption).foregroundStyle(muted)
                            }.padding(.vertical, 5)
                        }
                    }
                    Text(run.warning).font(.caption).foregroundStyle(muted)
                    Button("Inspect evidence", systemImage: "arrow.right") { store.selectedRun = run.id; page = .benchmarks }
                }
            }
        }
    }
    private var models: some View {
        VStack(alignment: .leading, spacing: 16) {
            V7Card(title: "Foundation models", subtitle: "Local receipts are records; verification is performed when a job loads a model.") {
                if let names = store.snapshot?.modelsReady, !names.isEmpty {
                    ForEach(names, id: \.self) { name in Label(name, systemImage: "cpu").font(.headline).padding(.vertical, 4) }
                } else { empty("No model receipts", "A qualification or learning experiment will download its foundation model when necessary.") }
            }
            V7Card(title: "Model test console", subtitle: "Run a private, local prompt against SmolLM3 or a recorded adapter. This does not train the model.") {
                Picker("Checkpoint", selection: $store.testAdapter) {
                    Text("Original SmolLM3-3B").tag("")
                    ForEach((store.snapshot?.checkpoints ?? []).filter(\.exists)) { c in
                        Text(c.run + " / " + c.label).tag(c.path)
                    }
                }.disabled(store.active)
                TextEditor(text: $store.testPrompt)
                    .font(.body)
                    .scrollContentBackground(.hidden)
                    .padding(8)
                    .frame(minHeight: 84, maxHeight: 150)
                    .background(canvas, in: RoundedRectangle(cornerRadius: 8))
                    .disabled(store.active)
                    .accessibilityLabel("Model test prompt")
                HStack {
                    Text("\(store.testPrompt.count)/4000 characters").font(.caption).foregroundStyle(muted)
                    Spacer()
                    if store.testing { ProgressView().controlSize(.small) }
                    Button("Run local inference", systemImage: "play.fill") { Task { await store.testModel() } }
                        .buttonStyle(EvoActionStyle(kind:.primary))
                        .disabled(store.active || store.testPrompt.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || store.testPrompt.count > 4000)
                }
                if let result = store.testResult {
                    Text(result.output).font(.body).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading)
                        .padding(12).background(canvas, in: RoundedRectangle(cornerRadius: 8))
                    Text(String(format: "Generation time: %.2f s", result.seconds) + (result.possiblyTruncated ? " • Possibly truncated" : ""))
                        .font(.caption).foregroundStyle(muted)
                }
            }
            V7Card(title: "Adapter registry", subtitle: "Experimental adapters, not standalone fused model releases.") {
                ForEach(store.snapshot?.checkpoints ?? []) { checkpoint in
                    HStack(alignment: .top, spacing: 12) {
                        Image(systemName: "cube.transparent").foregroundStyle(accent).font(.title2)
                        VStack(alignment: .leading, spacing: 5) {
                            Text(checkpoint.run).font(.headline.monospaced())
                            Text(checkpoint.label).font(.caption).foregroundStyle(muted).lineLimit(2)
                            Text(String(checkpoint.digest.prefix(16)) + "…").font(.caption2.monospaced()).foregroundStyle(muted)
                            if !checkpoint.exists { Text("Missing local directory").foregroundStyle(.orange).font(.caption) }
                        }
                        Spacer()
                        Button("Verify") { Task { await store.verify(checkpoint) } }.disabled(!checkpoint.exists || store.active)
                        Button { store.reveal(checkpoint.path) } label: { Image(systemName: "folder") }.disabled(!checkpoint.exists).help("Reveal in Finder")
                    }.padding(.vertical, 6)
                    Divider()
                }
            }
        }
    }
    private var journal: some View {
        VStack(alignment: .leading, spacing: 16) {
            if store.runs.isEmpty { empty("No journal entries", "Entries appear automatically from real experiment reports.") }
            ForEach(store.runs) { run in
                V7Card(title: run.kind + " • " + run.status, subtitle: run.date.formatted(date: .abbreviated, time: .shortened)) {
                    Text(run.id).font(.caption.monospaced()).foregroundStyle(accent)
                    if run.attempts > 0 { Text("\(run.attempts) attempted candidates. \(run.accepted) recorded school promotions.").font(.headline) }
                    if !run.error.isEmpty { Text(run.error).font(.subheadline).foregroundStyle(.orange) }
                    if !run.warning.isEmpty { Text(run.warning).font(.subheadline).foregroundStyle(muted) }
                    Button("Read recorded evidence", systemImage: "arrow.up.right") { store.selectedRun = run.id; page = .benchmarks }
                }
            }
        }
    }
    private var activity: some View {
        VStack(alignment: .leading, spacing: 16) {
            V7Card(title: store.active ? "Research is running" : "No experiment running", subtitle: "Monitor work on this Mac. You can leave this page without interrupting research.") {
                if store.active {
                    ProgressView().controlSize(.small)
                    Text("The engine is occupied. Logs may update as individual workers finish.").font(.caption).foregroundStyle(muted)
                } else {
                    EvoActionTile(title:"Choose another experiment",detail:"Open the research studio",icon:"flask") { page = .research }
                }
                if let latest=store.runs.first {
                    EvoActionTile(title:"Inspect latest recorded report",detail:latest.kind+" · "+latest.status,icon:"chart.bar.xaxis") { store.selectedRun=latest.id;page = .benchmarks }
                }
                Text(store.snapshot?.worker.isEmpty == false ? store.snapshot!.worker : "No active worker output.")
                    .font(.system(size: 11, design: .monospaced)).textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading).padding(12).background(canvas, in: RoundedRectangle(cornerRadius: 8))
            }
            V7Card(title: "Desktop job log", subtitle: "Latest local desktop job, including previous sessions") {
                Text(store.localLog.isEmpty ? "No desktop job log found." : store.localLog)
                    .font(.system(size: 11, design: .monospaced)).textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading).padding(12).background(canvas, in: RoundedRectangle(cornerRadius: 8))
                if let log = store.logURL { Button("Reveal log", systemImage: "folder") { store.reveal(log.path) } }
                Button("Open persistent log directory", systemImage: "folder") { store.reveal(store.state.appendingPathComponent("v7_foundation/desktop_jobs").path) }
                ForEach(store.snapshot?.logs ?? []) { log in
                    HStack {
                        Text(Date(timeIntervalSince1970: log.modified).formatted(date: .abbreviated, time: .shortened)).font(.caption)
                        Spacer()
                        Button("Open log", systemImage: "folder") { store.reveal(log.path) }
                    }
                }
            }
        }
    }
    private var settings: some View {
        VStack(alignment: .leading, spacing: 16) {
            V7Card(title: "Workspace", subtitle: "Select the existing state folder to retain access to your experiments.") {
                Text(store.state.path).font(.caption.monospaced()).textSelection(.enabled)
                HStack {
                    Button("Choose workspace…", systemImage: "folder") { store.chooseWorkspace() }.disabled(store.active)
                    Button("Reveal in Finder") { store.reveal(store.state.path) }
                }
                Text("No files are copied, migrated, or deleted when changing workspace. Existing absolute checkpoint paths must remain valid.").font(.caption).foregroundStyle(muted)
            }
            V7Card(title: "Runtime", subtitle: "Local Apple Silicon execution") {
                Text(store.snapshot?.python ?? V7Runtime(state: store.state).python.path).font(.caption.monospaced()).textSelection(.enabled)
                Text(V7Runtime.installed ? "Bundled installation" : "Source checkout").foregroundStyle(muted)
                if let version = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String,
                   let build = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String {
                    Text("EvoCiv \(version) (build \(build))").foregroundStyle(muted)
                }
                Text("Initial model and benchmark downloads may access the internet. Training and evaluation run locally. No cloud GPU or paid API is invoked.").font(.subheadline).foregroundStyle(muted)
            }
            if let warnings = store.snapshot?.warnings, !warnings.isEmpty {
                V7Card(title: "Evidence warnings", subtitle: "Unreadable or damaged reports") {
                    ForEach(warnings, id: \.self) { Text($0).font(.caption).foregroundStyle(.orange) }
                }
            }
            V7Card(title: "Research status", subtitle: "Not a general intelligence release") {
                Text("EvoCiv is an experimental research application. Cumulative capability improvement and genuine recursive self-improvement have not been established. Public distribution requires signing, notarization, licensing review and physical runtime verification.").font(.subheadline).foregroundStyle(muted)
            }
        }
    }
    private func stat(_ label: String, _ value: String, _ foot: String, _ icon: String) -> some View {
        VStack(alignment: .leading, spacing: 9) {
            Label(label, systemImage: icon).font(.caption.weight(.medium)).foregroundStyle(muted)
            Text(value).font(.system(size: 26, weight: .semibold, design: .rounded)).monospacedDigit()
            Text(foot).font(.caption2).foregroundStyle(muted)
        }.padding(14).frame(maxWidth: .infinity, alignment: .leading)
        .background(panel, in: RoundedRectangle(cornerRadius: EvoDesign.radius)).overlay(RoundedRectangle(cornerRadius: EvoDesign.radius).strokeBorder(EvoDesign.rule))
    }
    private func runRow(_ run: V7Run) -> some View {
        HStack {
            Image(systemName: run.complete ? "checkmark.circle" : "clock").foregroundStyle(run.complete ? Color.green : .orange)
            VStack(alignment: .leading, spacing: 4) {
                Text(run.kind + " / " + run.title).font(.subheadline.weight(.medium))
                Text(run.id).font(.caption2.monospaced()).foregroundStyle(muted)
            }
            Spacer()
            Text(run.status).font(.caption).foregroundStyle(muted)
            Image(systemName: "chevron.right").font(.caption2).foregroundStyle(muted)
        }.padding(.vertical, 6).contentShape(Rectangle())
    }
    private func empty(_ title: String, _ description: String) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(.headline)
            Text(description).font(.subheadline).foregroundStyle(muted)
        }.padding(.vertical, 8)
    }
    private func bytes(_ value: Int64?) -> String {
        guard let value else { return "—" }
        return ByteCountFormatter.string(fromByteCount: value, countStyle: .memory)
    }
}

private struct V7Card<Content: View>: View {
    let title: String
    let subtitle: String
    @ViewBuilder let content: Content
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 5) {
                Text(title).font(.system(size: 17, weight: .semibold))
                if !subtitle.isEmpty { Text(subtitle).font(.caption).foregroundStyle(muted) }
            }
            content
        }.padding(18).frame(maxWidth: .infinity, alignment: .leading)
        .background(panel, in: RoundedRectangle(cornerRadius: EvoDesign.radius))
        .overlay(RoundedRectangle(cornerRadius: EvoDesign.radius).strokeBorder(.white.opacity(0.075)))
    }
}

@MainActor
private struct V7ResearchPane: View {
    @Bindable var store: V7Workspace
    let onStarted: () -> Void
    @State private var confirm = false
    @State private var advanced = false
    private func plainTitle(_ job:V7Job)->String {
        switch job {
        case .qualify: return "Find a starting model"
        case .learn: return "Teach a model"
        case .school: return "Test a new generation"
        case .repair: return "Improve learning methods"
        case .publicAudit: return "Check against public tests"
        case .order: return "Investigate reasoning"
        case .regrade: return "Review existing scores"
        }
    }
    private func plainDetail(_ job:V7Job)->String {
        switch job {
        case .qualify: return "Compare models before choosing what to train."
        case .learn: return "Train and compare new experimental model adapters."
        case .school: return "Compare inherited learning with a balanced control."
        case .repair: return "Test alternative lessons and learning rates."
        case .publicAudit: return "Evaluate a trained model on established benchmarks."
        case .order: return "Check whether answers change when wording is reordered."
        case .regrade: return "Recalculate scores from saved responses, without training."
        }
    }
    private var missing: String? {
        if store.snapshot == nil { return "Wait for the local workspace to connect." }
        if (store.job.needsFounder || store.job == .regrade) && store.source.isEmpty { return "Select a completed source experiment first. If none exist, teach a model or run a public test." }
        if store.job == .order && store.secondary.isEmpty { return "Complete a learning-method experiment before investigating reasoning." }
        return nil
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            VStack(alignment:.leading,spacing:6) {
                Text("What would you like to explore?").font(.system(size:28,weight:.semibold))
                Text("Choose a research goal. EvoCiv handles the technical defaults; you control when it starts.").font(.subheadline).foregroundStyle(muted)
            }.padding(.bottom,4)
            ViewThatFits(in:.horizontal) {
                HStack(alignment:.top,spacing:14) {
                    protocolList.frame(minWidth:300,idealWidth:420)
                    configuration.frame(minWidth:350,idealWidth:470)
                }
                VStack(spacing:14) { protocolList;configuration }
            }
        }.confirmationDialog("Launch \(store.job.title)?", isPresented: $confirm, titleVisibility: .visible) {
            Button("Start") {
                if store.launch() { onStarted() }
            }
        } message: {
            if store.job == .regrade {
                Text("Recalculates scores from saved responses in this workspace.")
            } else {
                Text("Training and evaluation run on this Mac. If required files are missing, starting authorizes downloads of models or benchmark data from Hugging Face. Existing reports and checkpoints are preserved.")
            }
        }
    }
    private var protocolList:some View {
        VStack(spacing:0) {
            ForEach(V7Job.allCases) { job in
                Button { store.prepareGuided(job) } label: {
                    HStack(spacing:12) {
                        Image(systemName:job.icon).font(.system(size:16,weight:.medium))
                            .foregroundStyle(store.job == job ? accent : muted).frame(width:30)
                        VStack(alignment:.leading,spacing:4) {
                            Text(plainTitle(job)).font(.system(size:13,weight:.semibold))
                            Text(plainDetail(job)).font(.system(size:12)).foregroundStyle(muted)
                        }
                        Spacer(minLength:12)
                        Image(systemName:store.job == job ? "largecircle.fill.circle" : "circle")
                            .foregroundStyle(store.job == job ? accent : muted).font(.system(size:15))
                    }.padding(.horizontal,14).padding(.vertical,11)
                    .background(store.job == job ? EvoDesign.accent.opacity(0.07) : .clear)
                    .contentShape(Rectangle())
                }.buttonStyle(.plain).disabled(store.active)
                .accessibilityAddTraits(store.job == job ? .isSelected : [])
                if job != V7Job.allCases.last { Divider().padding(.leading,54) }
            }
        }.background(panel,in:RoundedRectangle(cornerRadius:EvoDesign.radius))
        .overlay(RoundedRectangle(cornerRadius:EvoDesign.radius).strokeBorder(EvoDesign.rule))
    }
    private var configuration:some View {
        V7Card(title: plainTitle(store.job), subtitle: plainDetail(store.job)) {
            if store.job.needsFounder || store.job == .regrade {
                Picker(store.job == .regrade ? "Audit" : "Learning run", selection: $store.source) {
                    Text("Select a completed run").tag("")
                    ForEach(store.sourceRuns) { run in Text(run.id + " • " + run.date.formatted(date: .abbreviated, time: .shortened)).tag(run.id) }
                }
            }
            if store.job == .repair || store.job == .order {
                Picker(store.job == .order ? "Repair trial" : "Exclude school trial", selection: $store.secondary) {
                    Text(store.job == .order ? "Select a repair trial" : "None").tag("")
                    ForEach(store.secondaryRuns) { run in Text(run.id).tag(run.id) }
                }
            }
            if store.job != .regrade {
                EvoSectionLabel(text:"Session time limit")
                HStack(spacing:7) {
                    ForEach([15,45,90],id:\.self) { limit in
                        Button { store.minutes=limit } label: {
                            VStack(spacing:4) {
                                Text(limit==15 ? "Explore" : limit==45 ? "Study" : "Research").font(.system(size:11,weight:.semibold))
                                Text("\(limit) min").font(.caption2).foregroundStyle(muted)
                            }.frame(maxWidth:.infinity).padding(.vertical,10)
                            .background(store.minutes==limit ? EvoDesign.elevated : canvas,in:RoundedRectangle(cornerRadius:7))
                            .overlay(RoundedRectangle(cornerRadius:7).strokeBorder(store.minutes==limit ? accent : EvoDesign.rule))
                            .contentShape(Rectangle())
                        }.buttonStyle(.plain).accessibilityAddTraits(store.minutes==limit ? .isSelected:[])
                    }
                }
                Text("A maximum, not a completion estimate. Current limit: \(store.minutes) min.").font(.caption2).foregroundStyle(muted)
                DisclosureGroup("Advanced parameters",isExpanded:$advanced) {
                    VStack(alignment:.leading,spacing:12) {
                        Text(store.job.title).font(.caption).foregroundStyle(muted)
                        Stepper("Time limit: \(store.minutes) minutes", value: $store.minutes, in: 5...180, step: 5)
                Stepper("Max output tokens: \(store.tokens)", value: $store.tokens, in: 64...384, step: 32)
                if [.learn, .repair, .school].contains(store.job) {
                    Stepper("Training steps: \(store.steps)", value: $store.steps, in: 24...300, step: 6)
                }
                if [.qualify, .learn, .repair, .school].contains(store.job) {
                    Picker("Evaluation cases", selection: $store.cases) {
                        ForEach(store.job == .learn || store.job == .qualify ? Array(stride(from: 12, through: 120, by: 6)) : [60, 72, 84, 96, 108, 120], id: \.self) { Text("\($0)").tag($0) }
                    }.pickerStyle(.menu)
                }
                if store.job == .school { Stepper("Attempted generations: \(store.rounds)", value: $store.rounds, in: 1...5) }
                if store.job == .publicAudit { Stepper("Questions per benchmark: \(store.count)", value: $store.count, in: 12...200, step: 4) }
                if store.job == .order { Stepper("Matched ordering groups: \(store.count)", value: $store.count, in: 12...120, step: 2) }
                HStack { Text("Experiment seed"); Spacer(); TextField("Seed", value: $store.seed, format: .number.grouping(.never)).frame(width: 120) }
                    }.padding(.top,9)
                }.font(.system(size:12,weight:.medium))

            }
            Divider()
            if let reason=missing {
                Label(reason,systemImage:"info.circle").font(.caption).foregroundStyle(muted)
            }
            EvoActionTile(title:"Start experiment",detail:store.job == .regrade ? "Recalculate saved results locally" : "Local execution · \(store.minutes) min maximum",icon:"play.fill",primary:true) { confirm=true }
                .disabled(!store.canLaunch)
            Text("No cloud charges. Existing checkpoints are preserved; some protocols require model downloads.").font(.caption).foregroundStyle(muted)
        }.disabled(store.active)
    }

}

@MainActor
private struct V7BenchmarksPane: View {
    @Bindable var store: V7Workspace
    @State private var domain = "all"
    @State private var filter = ""
    private var filteredRuns:[V7Run] { store.runs.filter { filter.isEmpty || ($0.kind+" "+$0.id+" "+$0.title).localizedCaseInsensitiveContains(filter) } }
    private var run: V7Run? { store.currentRun }
    private var domains: [String] { Array(Set(run?.metrics.map(\.domain) ?? [])).sorted() }
    private var effectiveDomain: String { domains.contains(domain) ? domain : domains.first ?? "" }
    private var rows: [V7Metric] { (run?.metrics ?? []).filter { $0.domain == effectiveDomain }.sorted { $0.series < $1.series } }
    var body: some View {
        VStack(alignment:.leading,spacing:16) {
            VStack(alignment:.leading,spacing:6) {
                Text("Evidence browser").font(.system(size:28,weight:.semibold))
                Text("Inspect individual reports and compare models within the same evaluation.").font(.subheadline).foregroundStyle(muted)
            }
            ViewThatFits(in:.horizontal) {
                HStack(alignment:.top,spacing:14) {
                    runList.frame(width:252)
                    detail.frame(minWidth:420,maxWidth:.infinity)
                }
                VStack(alignment:.leading,spacing:14) { runList;detail }
            }
        }
    }
    private var runList:some View {
        VStack(alignment:.leading,spacing:0) {
            HStack(spacing:8) {
                Image(systemName:"magnifyingglass").foregroundStyle(muted)
                TextField("Filter reports",text:$filter).textFieldStyle(.plain).font(.system(size:13))
                if !filter.isEmpty { Button { filter="" } label: { Image(systemName:"xmark.circle.fill") }.buttonStyle(.plain).foregroundStyle(muted) }
            }.padding(12)
            Divider()
            ScrollView {
                LazyVStack(alignment:.leading,spacing:3) {
                    ForEach(filteredRuns) { record in
                        Button {
                            store.selectedRun=record.id
                        } label: {
                            HStack(alignment:.top,spacing:9) {
                                Image(systemName:record.complete ? "checkmark.circle" : "clock").foregroundStyle(record.complete ? Color.green : .orange)
                                VStack(alignment:.leading,spacing:4) {
                                    Text(record.kind).font(.system(size:12,weight:.semibold))
                                    Text(record.id).font(.system(size:10,design:.monospaced)).foregroundStyle(muted).lineLimit(1)
                                    Text(record.date.formatted(date:.abbreviated,time:.shortened)).font(.caption2).foregroundStyle(muted)
                                }
                                Spacer(minLength:0)
                            }.padding(10).frame(maxWidth:.infinity,alignment:.leading)
                            .background(run?.id==record.id ? EvoDesign.elevated : .clear,in:RoundedRectangle(cornerRadius:6))
                            .contentShape(Rectangle())
                        }.buttonStyle(.plain).accessibilityAddTraits(run?.id==record.id ? .isSelected:[])
                    }
                    if filteredRuns.isEmpty { Text("No matching reports").font(.caption).foregroundStyle(muted).padding(12) }
                }.padding(6)
            }.frame(height:360)
            Divider()
            Text("\(filteredRuns.count) reports").font(.caption).foregroundStyle(muted).padding(10)
        }.background(panel,in:RoundedRectangle(cornerRadius:EvoDesign.radius))
        .overlay(RoundedRectangle(cornerRadius:EvoDesign.radius).strokeBorder(EvoDesign.rule))
    }
    @ViewBuilder private var detail:some View {
        if let run {
            V7Card(title:run.kind+" results",subtitle:run.id) {
                HStack {
                    Label(run.status,systemImage:run.complete ? "checkmark.circle":"clock").font(.caption).foregroundStyle(run.complete ? Color.green:.orange)
                    Spacer()
                    Text(run.protocolName).font(.caption.monospaced()).foregroundStyle(muted).lineLimit(1)
                }
                if run.corrected { Label("Corrected ARC grading",systemImage:"checkmark.seal").font(.caption).foregroundStyle(accent) }
                if !run.error.isEmpty { Text(run.error).foregroundStyle(.orange).font(.caption) }
                Divider()
                if !domains.isEmpty {
                    Picker("Capability",selection:Binding(get:{effectiveDomain},set:{domain=$0})) {
                        ForEach(domains,id:\.self) { Text($0.capitalized).tag($0) }
                    }
                    Chart(rows) { metric in
                        BarMark(x:.value("Accuracy",metric.accuracy*100),y:.value("Model",metric.series))
                            .foregroundStyle(metric.series=="base" || metric.series.hasSuffix(" / base") ? muted.opacity(0.65):accent)
                            .cornerRadius(3)
                    }
                    .chartXScale(domain:0...100)
                    .chartXAxis {
                        AxisMarks(values:[0.0,25.0,50.0,75.0,100.0]) { value in
                            AxisGridLine().foregroundStyle(EvoDesign.rule)
                            AxisValueLabel { if let x=value.as(Double.self) { Text("\(Int(x))%") } }
                        }
                    }.frame(height:CGFloat(max(180,rows.count*40)))
                    VStack(spacing:0) {
                        ForEach(rows) { metric in
                            HStack {
                                Text(metric.series).font(.system(size:12))
                                Spacer()
                                Text(metric.accuracy.formatted(.percent.precision(.fractionLength(2)))).font(.system(size:12,weight:.medium)).monospacedDigit()
                            }.padding(.vertical,9)
                            if metric.id != rows.last?.id { Divider() }
                        }
                    }
                } else { Text("No completed metrics in this report.").foregroundStyle(muted) }
                Text("Reported accuracy. Differences are not automatically statistically significant.").font(.caption).foregroundStyle(muted)
                if !run.warning.isEmpty { Text(run.warning).font(.caption).foregroundStyle(muted) }
                Button("Reveal evidence in Finder",systemImage:"folder") { store.reveal(run.path) }
            }
        } else {
            V7Card(title:"No evidence yet",subtitle:"Run a qualification or learning experiment to start the archive.") {
                Image(systemName:"chart.bar.xaxis").font(.system(size:32)).foregroundStyle(muted).padding(16)
            }
        }
    }

}

@MainActor
private struct EvoCommandPalette: View {
    @Binding var page: V7Page
    @Bindable var store: V7Workspace
    @Environment(\.dismiss) private var dismiss
    @FocusState private var focused: Bool
    @State private var query = ""
    private var matches:[V7Page] {
        V7Page.allCases.filter { query.isEmpty || ($0.rawValue+" "+$0.friendlyTitle+" "+$0.section.rawValue+" "+$0.subtitle).localizedCaseInsensitiveContains(query) }
    }
    private func open(_ item:V7Page) { page=item;dismiss() }
    var body: some View {
        VStack(alignment:.leading,spacing:0) {
            HStack(spacing:10) {
                Image(systemName:"magnifyingglass").foregroundStyle(EvoDesign.muted)
                TextField("Search pages and actions…",text:$query).textFieldStyle(.plain).focused($focused)
                    .font(.system(size:17)).onSubmit { if let first=matches.first { open(first) } }
                Button("Esc") { dismiss() }.buttonStyle(.plain).font(.caption).foregroundStyle(EvoDesign.muted)
            }.padding(17)
            Divider()
            ScrollView {
                VStack(alignment:.leading,spacing:3) {
                    EvoSectionLabel(text:"Navigate").padding(.horizontal,10).padding(.vertical,8)
                    ForEach(matches) { item in
                        EvoNavRow(title:item.section.rawValue+" / "+item.friendlyTitle,icon:item.icon,selected:page==item) { open(item) }
                    }
                    if matches.isEmpty { Text("No matching pages").font(.subheadline).foregroundStyle(EvoDesign.muted).padding(12) }
                }.padding(10)
            }.frame(maxHeight:420)
            Divider()
            HStack {
                Text("Return opens the first result").font(.caption).foregroundStyle(EvoDesign.muted)
                Spacer()
                EvoKeycap(text:"↵")
            }.padding(12)
        }.background(EvoDesign.surface).onAppear { focused=true }
    }
}
