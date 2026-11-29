import Foundation

struct Workspace: Decodable {
    var baseModel = ""
    var initialized = false
    var demoReady = false
    var modelReady = false
    var proposalCounts: [String: Int] = [:]
    var experimentCount = 0
    var releaseCount = 0
    var proposals: [Proposal] = []
    var experiments: [Experiment] = []
    var evaluations: [Evaluation] = []
    var releases: [Release] = []
}

struct Proposal: Decodable, Identifiable {
    let id: String
    let role: String
    let content: String
    let status: String
    let created: String
}

struct Experiment: Decodable, Identifiable {
    let id: String
    let status: String
    let created: String
    let elapsedS: Double?
    let error: String?
}

struct Evaluation: Decodable, Identifiable {
    let id: String
    let experimentId: String?
    let created: String
    let scores: [String: Double]
}

struct Release: Decodable, Identifiable {
    var id: String { version }
    let version: String
    let experimentId: String
    let created: String
    let adapterSha256: String
    let notes: String
}

enum LabSection: String, CaseIterable, Identifiable {
    case fast = "Fast Research"
    case overview = "Legacy Demo"
    case research = "Research"
    case experiments = "Experiments"
    case releases = "Checkpoints"

    var id: Self { self }

    var icon: String {
        switch self {
        case .fast: "bolt.circle"
        case .overview: "square.grid.2x2"
        case .research: "lightbulb"
        case .experiments: "chart.bar.xaxis"
        case .releases: "archivebox"
        }
    }
}
