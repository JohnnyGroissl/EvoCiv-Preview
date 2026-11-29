import SwiftUI

@main
@MainActor
struct EvoCivApp: App {
    @State private var store = V7Workspace()

    var body: some Scene {
        Window("EvoCiv · Research OS", id: "command-center") {
            V7CommandCenter(store: store)
                .frame(minWidth: 1000, minHeight: 680)
        }
        .defaultSize(width: 1360, height: 880)
    }
}
