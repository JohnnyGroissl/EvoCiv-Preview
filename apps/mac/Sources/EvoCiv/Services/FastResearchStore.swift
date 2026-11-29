import Foundation
import Observation

@MainActor
@Observable
final class FastResearchStore {
    private let client = PrototypeClient()
    private(set) var snapshot: [String: Any] = [:]
    private(set) var busy = false
    private(set) var error: String?
    private(set) var output = ""
    private var refreshing = false
    var state: [String: Any] { snapshot["status"] as? [String: Any] ?? [:] }
    var active: Bool { state["state"] as? String == "running" }
    var reports: [[String: Any]] { snapshot["reports"] as? [[String: Any]] ?? [] }
    var agents: [String: Any] { snapshot["agents"] as? [String: Any] ?? [:] }
    var champion: [String: Any]? { snapshot["champion"] as? [String: Any] }

    func refresh() async {
        guard !refreshing else { return }
        refreshing = true
        defer { refreshing = false }
        do {
            let s = try await client.fastCommand(["status"])
            guard let value = try JSONSerialization.jsonObject(with: Data(s.utf8)) as? [String: Any] else { return }
            snapshot = value
        } catch {
            self.error = error.localizedDescription
        }
    }

    func execute(_ args: [String]) async {
        guard !busy && !active else { return }
        busy = true
        error = nil
        output = ""
        defer { busy = false }
        do { output = try await client.fastCommand(args) }
        catch { self.error = error.localizedDescription }
        await refresh()
    }

    func stop() async {
        do { _ = try await client.fastCommand(["stop"]) }
        catch { self.error = error.localizedDescription }
        await refresh()
    }
}
