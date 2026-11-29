import SwiftUI

struct PageTitle: View {
    let title: String
    let subtitle: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(.system(size: 31, weight: .semibold)).accessibilityAddTraits(.isHeader)
            Text(subtitle).foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct Panel<Content: View>: View {
    @ViewBuilder let content: Content

    var body: some View {
        VStack(alignment: .leading, spacing: 13) { content }
            .padding(18)
            .frame(maxWidth: .infinity, alignment: .topLeading)
            .background(.background, in: RoundedRectangle(cornerRadius: 14))
            .overlay {
                RoundedRectangle(cornerRadius: 14)
                    .strokeBorder(.primary.opacity(0.09))
                    .allowsHitTesting(false)
            }
    }
}

struct PanelEmpty: View {
    let title: String
    let message: String
    let icon: String

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Image(systemName: icon)
                .font(.title3)
                .foregroundStyle(.indigo)
                .accessibilityHidden(true)
            Text(title).font(.headline)
            Text(message).foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.vertical, 8)
    }
}

struct StatusPill: View {
    let status: String

    private var tone: Color {
        switch status {
        case "approved", "completed": .green
        case "pending", "timeout": .orange
        case "running": .indigo
        case "rejected", "failed": .red
        default: .secondary
        }
    }

    var body: some View {
        HStack(spacing: 5) {
            Circle().fill(tone).frame(width: 6, height: 6).accessibilityHidden(true)
            Text(status.capitalized)
                .font(.caption.weight(.medium))
        }
        .padding(.horizontal, 8)
        .padding(.vertical, 4)
        .background(tone.opacity(0.14), in: Capsule())
    }
}

struct WorkspaceNotice: View {
    let message: String
    let icon: String
    let tone: Color

    var body: some View {
        ScrollView {
            Label {
                Text(message).textSelection(.enabled)
            } icon: {
                Image(systemName: icon).foregroundStyle(tone)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 16)
            .padding(.vertical, 10)
        }
        .frame(maxHeight: 66)
        .background(tone.opacity(0.10))
    }
}
