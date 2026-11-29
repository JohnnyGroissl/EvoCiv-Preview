import SwiftUI

@MainActor
struct ContentView: View {
    let store: WorkspaceStore
    @State private var selection: LabSection? = .fast
    @State private var fast = FastResearchStore()

    var body: some View {
        NavigationSplitView {
            VStack(spacing: 0) {
                HStack(spacing: 10) {
                    Image(systemName: "atom")
                        .font(.system(size: 18, weight: .semibold))
                        .foregroundStyle(.white)
                        .frame(width: 34, height: 34)
                        .background(Color.indigo.gradient, in: RoundedRectangle(cornerRadius: 9))
                        .accessibilityHidden(true)
                    Text("EvoCiv")
                        .font(.title3.weight(.semibold))
                    Spacer()
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 16)

                List(selection: $selection) {
                    ForEach(LabSection.allCases) { item in
                        Label(item.rawValue, systemImage: item.icon)
                            .tag(item)
                    }
                }
                .listStyle(.sidebar)
                .accessibilityLabel("Workspace navigation")
            }
            .navigationSplitViewColumnWidth(min: 180, ideal: 212, max: 250)
        } detail: {
            VStack(spacing: 0) {
                if let failure = store.failure {
                    WorkspaceNotice(message: failure, icon: "exclamationmark.circle", tone: .orange)
                }
                if let verification = store.verification {
                    WorkspaceNotice(message: verification, icon: "checkmark.shield", tone: .green)
                }
                ScrollView {
                    VStack(alignment: .leading, spacing: 22) {
                        if selection == .fast || selection == nil {
                            FastResearchView(fast: fast, legacyBusy: store.operation != nil)
                        } else if let data = store.workspace {
                            Group {
                            switch selection ?? .fast {
                            case .fast:
                                EmptyView()
                            case .overview:
                                OverviewView(data: data, store: store) { selection = $0 }
                            case .research:
                                ResearchView(data: data, store: store)
                            case .experiments:
                                ExperimentsView(data: data, store: store)
                            case .releases:
                                CheckpointsView(data: data, store: store)
                            }
                            }.disabled(fast.busy || fast.active)
                        } else if store.operation != nil {
                            ProgressView("Loading workspace…").padding(24)
                        } else {
                            PanelEmpty(title: "Workspace unavailable", message: "Check the message above and refresh to retry.",
                                       icon: "externaldrive.badge.exclamationmark")
                        }
                    }
                    .frame(maxWidth: 1040)
                    .padding(28)
                    .frame(maxWidth: .infinity)
                }
            }
            .navigationTitle((selection ?? .fast).rawValue)
            .toolbar {
                ToolbarItem(placement: .status) {
                    if let operation = store.operation {
                        HStack(spacing: 6) {
                            ProgressView().controlSize(.small)
                            Text(operation)
                        }
                        .foregroundStyle(.secondary)
                    } else if let time = store.updateTime {
                        HStack(spacing: 4) {
                            Text("Updated")
                            Text(time, style: .time)
                        }
                        .foregroundStyle(.secondary)
                        .font(.caption)
                    }
                }
                ToolbarItem(placement: .primaryAction) {
                    Button { Task { await store.refresh() } } label: {
                        Label("Refresh Workspace", systemImage: "arrow.clockwise")
                    }
                    .disabled(store.operation != nil)
                    .help("Refresh Workspace (⌘R)")
                }
            }
        }
        .tint(.indigo)
        .task {
            while !Task.isCancelled {
                await fast.refresh()
                try? await Task.sleep(for: .seconds(2))
            }
        }
    }
}
