import Foundation

struct PrototypeClient: Sendable {
    private let prototype: URL
    private let bundledPython: URL?
    private let state: URL
    private let environment: [String: String]

    var isBundled: Bool { bundledPython != nil }

    init() {
        environment = ProcessInfo.processInfo.environment
        if Bundle.main.object(forInfoDictionaryKey: "EvoCivBundledRuntime") as? Bool == true,
           let resources = Bundle.main.resourceURL {
            prototype = resources.appendingPathComponent("prototype", isDirectory: true)
            bundledPython = resources.appendingPathComponent("python/bin/python3.11")
            state = URL.applicationSupportDirectory.appendingPathComponent("EvoCiv", isDirectory: true)
            return
        }
        let checkout = Bundle.main.bundleURL.deletingLastPathComponent().deletingLastPathComponent()
        let root: URL
        if let override = environment["EVOCIV_ROOT"], !override.isEmpty {
            root = URL(fileURLWithPath: override, isDirectory: true)
        } else if FileManager.default.fileExists(atPath: checkout.appendingPathComponent("prototype/lab.py").path) {
            root = checkout
        } else {
            root = URL(fileURLWithPath: FileManager.default.currentDirectoryPath, isDirectory: true)
        }
        bundledPython = nil
        prototype = root.appendingPathComponent("prototype", isDirectory: true)
        state = prototype.appendingPathComponent("state", isDirectory: true)
    }

    func snapshot() async throws -> Workspace {
        let data = try await run(script: "desktop_snapshot.py", arguments: [])
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(Workspace.self, from: data)
    }

    func command(_ arguments: [String]) async throws -> String {
        let data = try await run(script: "lab.py", arguments: arguments)
        return String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
    }

    func fastCommand(_ arguments: [String]) async throws -> String {
        let data = try await run(script: "fast_research.py", arguments: arguments)
        return String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
    }

    func prepare() async throws {
        _ = try await run(script: "installed_setup.py", arguments: [])
    }

    private func run(script: String, arguments: [String]) async throws -> Data {
        try await Task.detached(priority: .userInitiated) {
            let scriptURL = prototype.appendingPathComponent(script)
            guard FileManager.default.isReadableFile(atPath: scriptURL.path) else {
                throw ClientError(isBundled ? "The EvoCiv installation is missing files. Reinstall the app."
                                           : "Open EvoCiv from its project checkout using script/build_and_run.sh.")
            }

            let localPython = prototype.appendingPathComponent(".venv/bin/python")
            let process = Process()
            var processEnvironment = environment
            processEnvironment["PATH"] = [localPython.deletingLastPathComponent().path, "/opt/homebrew/bin",
                                           "/usr/local/bin", environment["PATH"] ?? "/usr/bin:/bin"]
                .joined(separator: ":")
            if let bundledPython {
                processEnvironment.removeValue(forKey: "PYTHONHOME")
                processEnvironment.removeValue(forKey: "PYTHONPATH")
                processEnvironment["PYTHONNOUSERSITE"] = "1"
                processEnvironment["PYTHONDONTWRITEBYTECODE"] = "1"
                processEnvironment["EVOCIV_STATE"] = state.path
                processEnvironment["EVOCIV_LOCAL_MODEL"] = state.appendingPathComponent("models/smollm3-3b-4bit").path
                processEnvironment["HF_HUB_DISABLE_TELEMETRY"] = "1"
                processEnvironment["DO_NOT_TRACK"] = "1"
                processEnvironment["HF_HUB_OFFLINE"] = script == "installed_setup.py" ? "0" : "1"
                process.executableURL = bundledPython
                process.arguments = ["-E", "-s", "-B", scriptURL.path] + arguments
                process.currentDirectoryURL = FileManager.default.fileExists(atPath: state.path)
                    ? state : URL.applicationSupportDirectory.deletingLastPathComponent()
            } else if FileManager.default.isExecutableFile(atPath: localPython.path) {
                process.executableURL = localPython
                process.arguments = [scriptURL.path] + arguments
            } else {
                process.executableURL = URL(fileURLWithPath: "/usr/bin/env")
                process.arguments = ["python3", scriptURL.path] + arguments
            }
            process.environment = processEnvironment
            if !isBundled { process.currentDirectoryURL = prototype }
            let pipe = Pipe()
            process.standardOutput = pipe
            process.standardError = pipe
            try process.run()
            let output = pipe.fileHandleForReading.readDataToEndOfFile()
            process.waitUntilExit()
            guard process.terminationStatus == 0 else {
                let details = String(decoding: output, as: UTF8.self).split(whereSeparator: \.isNewline)
                    .suffix(8).joined(separator: "\n")
                throw ClientError(details.isEmpty ? "Python exited with code \(process.terminationStatus)." : details)
            }
            return output
        }.value
    }
}

private struct ClientError: LocalizedError {
    let message: String

    init(_ message: String) { self.message = message }

    var errorDescription: String? { message }
}
