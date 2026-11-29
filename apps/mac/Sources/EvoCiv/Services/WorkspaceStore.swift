import Foundation
import Observation

@MainActor
@Observable
final class WorkspaceStore {
    private let client = PrototypeClient()
    private(set) var workspace: Workspace?
    private(set) var operation: String?
    private(set) var updateTime: Date?
    private(set) var failure: String?
    private(set) var verification: String?
    private var didStart = false

    var isBundled: Bool { client.isBundled }
    var needsSetup: Bool {
        guard let workspace else { return false }
        return !workspace.initialized || (isBundled && (!workspace.demoReady || !workspace.modelReady))
    }
    var canRunModel: Bool { workspace?.initialized == true && (!isBundled || workspace?.modelReady == true) }
    var canRunExperiment: Bool { canRunModel && workspace?.demoReady == true }

    func start() async {
        guard !didStart else { return }
        didStart = true
        await refresh()
        // Legacy demo setup is now opt-in; Fast Research downloads its own small model.
    }

    func refresh() async {
        guard operation == nil else { return }
        operation = "Refreshing workspace"
        defer { operation = nil }
        failure = nil
        await reload()
    }

    func initialize() async {
        if isBundled {
            guard operation == nil else { return }
            operation = "Preparing workspace and downloading the model"
            defer { operation = nil }
            failure = nil
            do {
                try await client.prepare()
            } catch {
                failure = error.localizedDescription
            }
            await reload()
        } else {
            await execute(["init", "--seed-demo"], title: "Setting up workspace")
        }
    }

    func propose(role: String) async {
        let arguments = ["propose", "--roles", role] + (isBundled ? ["--local"] : [])
        await execute(arguments, title: "Consulting the \(role)")
    }

    func review(_ proposal: Proposal, approve: Bool) async {
        await execute(["review", proposal.id, approve ? "--yes" : "--no"], title: "Saving review")
    }

    func verify(_ release: Release) async {
        await execute(["verify", release.version], title: "Verifying \(release.version)", showOutput: true)
    }

    func train(_ proposal: Proposal) async {
        await execute(["train", "--proposal", proposal.id], title: "Running demo adapter training")
    }

    func evaluate(_ experiment: Experiment? = nil) async {
        let arguments = experiment.map { ["evaluate", "--experiment", $0.id] } ?? ["evaluate"]
        await execute(arguments, title: experiment == nil ? "Evaluating the baseline" : "Evaluating the candidate")
    }

    func archive(_ experiment: Experiment) async {
        await execute(["checkpoint", "--experiment", experiment.id, "--version", experiment.id],
                      title: "Archiving checkpoint")
    }

    private func execute(_ arguments: [String], title: String, showOutput: Bool = false) async {
        guard operation == nil else { return }
        operation = title
        defer { operation = nil }
        failure = nil
        verification = nil
        do {
            let result = try await client.command(arguments)
            if showOutput { verification = result }
        } catch {
            failure = error.localizedDescription
        }
        await reload()
    }

    private func reload() async {
        do {
            workspace = try await client.snapshot()
            updateTime = .now
        } catch {
            if failure == nil { failure = error.localizedDescription }
        }
    }
}
