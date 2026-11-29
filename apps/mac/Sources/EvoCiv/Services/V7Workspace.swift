import Foundation
import Observation
import AppKit
import UniformTypeIdentifiers

struct V7Metric: Decodable, Identifiable {
    let series: String
    let domain: String
    let accuracy: Double
    var id: String { series + "|" + domain }
}

struct V7Stage: Decodable, Identifiable {
    let id: String
    let generation: Int
    let arm: String
    let accepted: Bool
    let delta: Double?
    let pValue: Double?
}

struct V7Log: Decodable, Identifiable {
    let id: String
    let path: String
    let modified: Double
}

struct V7Run: Decodable, Identifiable {
    let id: String
    let kind: String
    let title: String
    let path: String
    let modified: Double
    let complete: Bool
    let error: String
    let protocolName: String
    let warning: String
    let seed: Int?
    let metrics: [V7Metric]
    let attempts: Int
    let stages: [V7Stage]
    let accepted: Int
    let corrected: Bool
    let selected: String
    let source: String
    enum CodingKeys: String, CodingKey {
        case id, kind, title, path, modified, complete, error, warning, seed, metrics, attempts, accepted, stages, corrected, selected, source
        case protocolName = "protocol"
    }
    var status: String {
        if complete { return "Complete" }
        if error == "Stop requested" { return "Stopped" }
        return error.isEmpty ? "Incomplete" : "Failed"
    }
    var date: Date { Date(timeIntervalSince1970: modified) }
}

struct V7Checkpoint: Decodable, Identifiable {
    let id: String
    let path: String
    let run: String
    let label: String
    let exists: Bool
    let digest: String
}

struct V7TestResult: Decodable {
    let output: String
    let seconds: Double
    let possiblyTruncated: Bool
}

struct V7Snapshot: Decodable {
    let civilization: V8City?
    let root: String
    let active: Bool
    let worker: String
    let workerPath: String
    let logs: [V7Log]
    let latestLog: String
    let runs: [V7Run]
    let checkpoints: [V7Checkpoint]
    let warnings: [String]
    let modelsReady: [String]
    let diskFree: Int64
    let memoryAvailable: Int64?
    let python: String
    let platform: String
    let time: Double
}

enum V7Job: String, CaseIterable, Identifiable {
    case qualify, learn, school, repair, publicAudit = "public", order, regrade
    var id: String { rawValue }
    var title: String {
        switch self {
        case .qualify: return "Foundation qualification"
        case .learn: return "Controlled learning"
        case .school: return "Generational school"
        case .repair: return "Continuation repair"
        case .publicAudit: return "Public benchmark"
        case .order: return "Ordering diagnostic"
        case .regrade: return "Offline public regrade"
        }
    }
    var detail: String {
        switch self {
        case .qualify: return "Compare local foundation models on the same procedural suite."
        case .learn: return "Compare four independently trained SmolLM3 adapters."
        case .school: return "Adaptive and balanced lineages with retention gates."
        case .repair: return "Compare explicit lessons and lower continuation rates."
        case .publicAudit: return "Frozen checkpoints on GSM8K and ARC-Easy."
        case .order: return "Counterbalanced question order; no weight updates."
        case .regrade: return "Correct ARC formatting artifacts using saved outputs."
        }
    }
    var icon: String {
        switch self {
        case .qualify: return "cpu"
        case .learn: return "brain.head.profile"
        case .school: return "graduationcap"
        case .repair: return "wrench.and.screwdriver"
        case .publicAudit: return "chart.bar.xaxis"
        case .order: return "arrow.triangle.branch"
        case .regrade: return "checkmark.seal"
        }
    }
    var needsFounder: Bool { [.school, .repair, .publicAudit, .order].contains(self) }
}

struct V7Runtime: Sendable {
    let script: URL
    let python: URL
    let state: URL
    let bundled: Bool
    static var checkout: URL {
        if let root = ProcessInfo.processInfo.environment["EVOCIV_ROOT"], !root.isEmpty {
            return URL(fileURLWithPath: root)
        }
        let bundle = Bundle.main.bundleURL.deletingLastPathComponent().deletingLastPathComponent()
        if FileManager.default.fileExists(atPath: bundle.appendingPathComponent("prototype/v7_desktop.py").path) { return bundle }
        return URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
    }
    static var installed: Bool { Bundle.main.object(forInfoDictionaryKey: "EvoCivBundledRuntime") as? Bool == true }
    static var stateOverride: URL? {
        guard let root = ProcessInfo.processInfo.environment["EVOCIV_STATE"], !root.isEmpty else { return nil }
        return URL(fileURLWithPath: root)
    }
    static var defaultState: URL {
        if let override = stateOverride { return override }
        return installed ? URL.applicationSupportDirectory.appendingPathComponent("EvoCiv") : checkout.appendingPathComponent("prototype/state")
    }
    init(state: URL) {
        self.state = state
        bundled = Self.installed
        let root = Self.checkout
        if bundled, let resources = Bundle.main.resourceURL {
            script = resources.appendingPathComponent("prototype/v7_desktop.py")
            python = resources.appendingPathComponent("python/bin/python3.11")
        } else {
            script = root.appendingPathComponent("prototype/v7_desktop.py")
            let candidates = [root.appendingPathComponent(".venv/bin/python"), root.appendingPathComponent("prototype/.venv/bin/python"), URL(fileURLWithPath: "/opt/homebrew/bin/python3")]
            python = candidates.first(where: { FileManager.default.isExecutableFile(atPath: $0.path) }) ?? candidates[0]
        }
    }
    func process(_ args: [String]) throws -> Process {
        guard FileManager.default.isReadableFile(atPath: script.path), FileManager.default.isExecutableFile(atPath: python.path) else {
            throw NSError(domain: "EvoCiv", code: 1, userInfo: [NSLocalizedDescriptionKey: "Python runtime or V7 engine missing. Build from the checkout with its virtual environment, or reinstall the bundled app."])
        }
        let p = Process()
        p.executableURL = python
        p.arguments = ["-u", script.path] + args
        var env = ProcessInfo.processInfo.environment
        env.removeValue(forKey: "PYTHONHOME")
        env.removeValue(forKey: "PYTHONPATH")
        env["EVOCIV_STATE"] = state.path
        env["PYTHONNOUSERSITE"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["HF_HUB_DISABLE_TELEMETRY"] = "1"
        env["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
        env["MLFLOW_DISABLE_TELEMETRY"] = "true"
        env["DO_NOT_TRACK"] = "1"
        env["TOKENIZERS_PARALLELISM"] = "false"
        env["PATH"] = python.deletingLastPathComponent().path + ":/opt/homebrew/bin:/usr/bin:/bin"
        p.environment = env
        p.currentDirectoryURL = script.deletingLastPathComponent()
        return p
    }
    func call(_ args: [String], input: String? = nil) async throws -> Data {
        try await Task.detached(priority: .utility) {
            let p = try process(args)
            let pipe = Pipe()
            p.standardOutput = pipe
            p.standardError = pipe
            let stdin = input == nil ? nil : Pipe()
            if let stdin { p.standardInput = stdin }
            try p.run()
            if let stdin, let input {
                try stdin.fileHandleForWriting.write(contentsOf: Data(input.utf8))
                try stdin.fileHandleForWriting.close()
            }
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            p.waitUntilExit()
            if p.terminationStatus != 0 {
                let message = String(decoding: data.suffix(4000), as: UTF8.self)
                throw NSError(domain: "EvoCiv", code: Int(p.terminationStatus), userInfo: [NSLocalizedDescriptionKey: message])
            }
            return data
        }.value
    }
}

@MainActor
@Observable
final class V7Workspace {
    var state: URL = {
        if let override = V7Runtime.stateOverride { return override }
        if let path = UserDefaults.standard.string(forKey: "V7StatePath") { return URL(fileURLWithPath: path) }
        return V7Runtime.defaultState
    }()
    var snapshot: V7Snapshot?
    var error: String?
    var notice: String?
    var localLog = ""
    var job: V7Job = .learn
    var source = ""
    var secondary = ""
    var minutes = 90
    var steps = 150
    var cases = 120
    var rounds = 3
    var count = 100
    var seed = 8291
    var tokens = 192
    var selectedRun: String?
    var refreshing = false
    var connectionError: String?
    var process: Process?
    var logURL: URL?
    var cityBusy = false
    var citizenAnswer: V7TestResult?
    var testing = false
    var testPrompt = ""
    var testAdapter = ""
    var testResult: V7TestResult?
    var active: Bool { process != nil || testing || cityBusy || snapshot?.active == true }
    var canLaunch: Bool {
        guard snapshot != nil, !active else { return false }
        if job.needsFounder && source.isEmpty { return false }
        if job == .regrade && source.isEmpty { return false }
        if job == .order && secondary.isEmpty { return false }
        return true
    }
    var runs: [V7Run] { snapshot?.runs ?? [] }
    var currentRun: V7Run? { runs.first(where: { $0.id == selectedRun }) ?? runs.first }
    var founderRuns: [V7Run] { runs.filter { $0.complete && $0.id.hasPrefix("learn-") } }
    var sourceRuns: [V7Run] {
        job == .regrade ? runs.filter { $0.complete && $0.id.hasPrefix("audit-") } : founderRuns
    }
    var secondaryRuns: [V7Run] {
        runs.filter { $0.complete && $0.id.hasPrefix(job == .order ? "repair-" : "school-") }
    }
    func selectJob(_ value: V7Job) {
        job = value
        source = sourceRuns.first?.id ?? ""
        secondary = value == .order ? secondaryRuns.first?.id ?? "" : ""
        count = value == .order ? 60 : 100
        tokens = value == .publicAudit ? 256 : 192
        minutes = value == .qualify || value == .order ? 45 : 90
    }
    func chooseWorkspace() {
        guard !active else { return }
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.allowsMultipleSelection = false
        panel.message = "Select the state directory (or its v7_foundation subdirectory). Existing files are not moved."
        panel.directoryURL = state
        if panel.runModal() == .OK, let url = panel.url {
            state = url.lastPathComponent == "v7_foundation" ? url.deletingLastPathComponent() : url
            if V7Runtime.stateOverride == nil { UserDefaults.standard.set(state.path, forKey: "V7StatePath") }
            snapshot = nil; citizenAnswer = nil; testAdapter = ""; testResult = nil; selectedRun = nil; source = ""; secondary = ""; logURL = nil; localLog = ""; error = nil; notice = nil
            Task { await refresh() }
        }
    }
    func refreshManually() async {
        await refresh()
        if connectionError == nil, let snapshot {
            notice = "Workspace refreshed at \(Date(timeIntervalSince1970: snapshot.time).formatted(date: .omitted, time: .standard))."
        }
    }
    func refresh() async {
        guard !refreshing else { return }
        refreshing = true
        let runtime = V7Runtime(state: state)
        defer { refreshing = false }
        do {
            let data = try await runtime.call(["snapshot"])
            let decoder = JSONDecoder()
            decoder.keyDecodingStrategy = .convertFromSnakeCase
            let value = try decoder.decode(V7Snapshot.self, from: data)
            guard state == runtime.state else { return }
            snapshot = value
            connectionError = nil
            if source.isEmpty { source = sourceRuns.first?.id ?? "" }
            if job == .order && secondary.isEmpty { secondary = secondaryRuns.first?.id ?? "" }
            if logURL == nil { localLog = value.latestLog }
            if let logURL, let handle = try? FileHandle(forReadingFrom: logURL) {
                defer { try? handle.close() }
                let end = try handle.seekToEnd()
                try handle.seek(toOffset: end > 24000 ? end - 24000 : 0)
                localLog = String(decoding: try handle.read(upToCount: 24000) ?? Data(), as: UTF8.self)
            }
        } catch {
            guard state == runtime.state else { return }
            snapshot = nil
            connectionError = error.localizedDescription
        }
    }
    func launch() -> Bool {
        guard canLaunch else { return false }
        error = nil; notice = nil; localLog = ""
        do {
            let root = state.appendingPathComponent("v7_foundation/desktop_jobs")
            try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
            let file = root.appendingPathComponent(UUID().uuidString + ".log")
            guard FileManager.default.createFile(atPath: file.path, contents: nil) else { throw CocoaError(.fileWriteUnknown) }
            let handle = try FileHandle(forWritingTo: file)
            let args = ["run",job.rawValue,"--source",source,"--secondary",secondary,"--minutes",String(minutes),
                        "--steps",String(steps),"--cases",String(cases),"--rounds",String(rounds),
                        "--count",String(count),"--seed",String(seed),"--tokens",String(tokens)]
            let p = try V7Runtime(state: state).process(args)
            p.standardOutput = handle
            p.standardError = handle
            p.terminationHandler = { [weak self] finished in
                let code = finished.terminationStatus
                try? handle.close()
                Task { @MainActor in
                    guard let self else { return }
                    self.process = nil
                    self.notice = code == 0 ? "Job finished. Inspect the recorded results." : "Job exited with status \(code). Inspect Activity for details."
                    await self.refresh()
                }
            }
            try p.run()
            logURL = file
            process = p
            return true
        } catch {
            self.error = error.localizedDescription
            return false
        }
    }
    func stop() async {
        do {
            let data = try await V7Runtime(state: state).call(["stop"])
            notice = String(decoding: data, as: UTF8.self)
            await refresh()
        } catch { self.error = error.localizedDescription }
    }
    func testModel() async {
        guard !active, !testPrompt.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        testing = true; error = nil; testResult = nil
        defer { testing = false }
        do {
            let data = try await V7Runtime(state: state).call(["test","--adapter",testAdapter], input: testPrompt)
            let decoder = JSONDecoder()
            decoder.keyDecodingStrategy = .convertFromSnakeCase
            testResult = try decoder.decode(V7TestResult.self, from: data)
        } catch { self.error = error.localizedDescription }
        await refresh()
    }
    var city: V8City? { snapshot?.civilization }
    private func cityRequest(_ arguments: [String], payload: [String: Any]? = nil) async throws -> Data {
        let body = try payload.map { String(decoding: try JSONSerialization.data(withJSONObject: $0), as: UTF8.self) }
        return try await V7Runtime(state: state).call(["city"] + arguments, input: body)
    }
    func saveCity(name: String, theme: String, budget: Int, founding: Bool) async {
        await mutateCity([founding ? "found" : "settings"], payload: ["name":name,"theme":theme,"budget":budget])
    }
    private func mutateCity(_ args: [String], payload: [String:Any]? = nil) async {
        guard !active else { return }
        cityBusy = true; error = nil
        defer { cityBusy = false }
        do {
            _ = try await cityRequest(args, payload: payload)
            notice = "Civilization saved locally."
            await refresh()
        } catch { self.error = error.localizedDescription }
    }
    func saveCitizen(id: String, name: String, adapter: String) async {
        await mutateCity(["configure","--citizen",id], payload: ["name":name,"adapter":adapter])
    }
    func clearCitizenMemory(id: String) async {
        await mutateCity(["forget","--citizen",id])
    }
    func consult(id: String, question: String, remember: Bool) async {
        guard !active else { return }
        cityBusy = true; error = nil; citizenAnswer = nil
        defer { cityBusy = false }
        do {
            let data = try await cityRequest(["ask","--citizen",id], payload: ["question":question,"remember":remember])
            let decoder = JSONDecoder(); decoder.keyDecodingStrategy = .convertFromSnakeCase
            citizenAnswer = try decoder.decode(V7TestResult.self, from: data)
            await refresh()
        } catch { self.error = error.localizedDescription }
    }
    func conveneCouncil() async {
        guard !active else { return }
        cityBusy = true; error = nil
        defer { cityBusy = false }
        do {
            let data = try await cityRequest(["council"])
            let decoder = JSONDecoder(); decoder.keyDecodingStrategy = .convertFromSnakeCase
            let result = try decoder.decode(V8Council.self, from: data)
            if !result.complete {
                notice = "Council stopped before completion."
            } else if result.recommended.isEmpty {
                notice = "Council completed without a majority recommendation."
            } else {
                notice = "Council completed. Review its advisory recommendation."
            }
            await refresh()
        } catch { self.error = error.localizedDescription }
    }
    func exportContribution(run: String) async {
        guard !active else { return }
        cityBusy = true; error = nil
        defer { cityBusy = false }
        do {
            let data = try await cityRequest(["export","--run",run])
            let path = String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
            notice = "Local contribution exported. Nothing was uploaded."
            reveal(path)
        } catch { self.error = error.localizedDescription }
    }
    func importContribution() async {
        guard !active else { return }
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.json]; panel.allowsMultipleSelection = false; panel.canChooseDirectories = false
        guard panel.runModal() == .OK, let url = panel.url else { return }
        await mutateCity(["import","--file",url.path])
    }
    func prepareGuided(_ value: V7Job) {
        selectJob(value)
        minutes = city?.budget ?? 45
        cases = 60; steps = 150; rounds = 1
        count = value == .order ? 12 : 24
        seed = Int.random(in: 1...2_000_000_000)
    }
    func verify(_ checkpoint: V7Checkpoint) async {
        do {
            let data = try await V7Runtime(state: state).call(["verify",checkpoint.path])
            notice = String(decoding: data, as: UTF8.self)
        } catch { self.error = error.localizedDescription }
    }
    func reveal(_ path: String) {
        NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: path)])
    }
}
