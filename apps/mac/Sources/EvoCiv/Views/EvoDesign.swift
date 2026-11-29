import SwiftUI

enum EvoDesign {
    static let canvas = Color(red: 0.067, green: 0.071, blue: 0.082)
    static let sidebar = Color(red: 0.086, green: 0.090, blue: 0.102)
    static let surface = Color(red: 0.100, green: 0.105, blue: 0.120)
    static let elevated = Color(red: 0.130, green: 0.136, blue: 0.151)
    static let ink = Color(red: 0.93, green: 0.94, blue: 0.96)
    static let muted = Color(red: 0.66, green: 0.68, blue: 0.73)
    static let accent = Color(red: 0.66, green: 0.71, blue: 0.99)
    static let rule = Color.white.opacity(0.085)
    static let radius: CGFloat = 9
}

struct EvoMark: View {
    var color: Color = EvoDesign.accent
    var body: some View {
        Canvas { context, size in
            let s = min(size.width, size.height)
            let o = CGPoint(x: (size.width-s)/2, y: (size.height-s)/2)
            func point(_ x: CGFloat, _ y: CGFloat) -> CGPoint {
                CGPoint(x:o.x+x*s,y:o.y+y*s)
            }
            let nodes=[point(0.5,0.08),point(0.86,0.29),point(0.86,0.71),point(0.5,0.92),point(0.14,0.71),point(0.14,0.29)]
            var perimeter=Path();perimeter.addLines(nodes);perimeter.closeSubpath()
            context.stroke(perimeter,with:.color(color.opacity(0.9)),style:StrokeStyle(lineWidth:s*0.065,lineJoin:.round))
            var interior=Path()
            interior.move(to:nodes[0]);interior.addLine(to:point(0.5,0.5));interior.addLine(to:nodes[2])
            interior.move(to:point(0.5,0.5));interior.addLine(to:nodes[4])
            context.stroke(interior,with:.color(color),style:StrokeStyle(lineWidth:s*0.065,lineCap:.round,lineJoin:.round))
            let d=s*0.16
            context.fill(Path(ellipseIn:CGRect(x:point(0.5,0.5).x-d/2,y:point(0.5,0.5).y-d/2,width:d,height:d)),with:.color(color))
        }.accessibilityHidden(true)
    }
}

struct EvoNavRow: View {
    let title: String
    let icon: String
    let selected: Bool
    let action: () -> Void
    @State private var hovered = false
    var body: some View {
        Button(action:action) {
            HStack(spacing:9) {
                Image(systemName:icon).font(.system(size:13,weight:.medium)).frame(width:18)
                    .foregroundStyle(selected ? EvoDesign.accent : EvoDesign.muted)
                Text(title).font(.system(size:13,weight:selected ? .semibold : .regular))
                Spacer(minLength:0)
                if selected { RoundedRectangle(cornerRadius:1).fill(EvoDesign.accent).frame(width:2,height:14) }
            }.padding(.horizontal,10).frame(height:32)
                .foregroundStyle(selected ? EvoDesign.ink : EvoDesign.muted)
                .background(selected ? EvoDesign.elevated : hovered ? Color.white.opacity(0.04) : .clear,in:RoundedRectangle(cornerRadius:6))
                .contentShape(Rectangle())
        }.buttonStyle(.plain).onHover { hovered=$0 }
        .accessibilityAddTraits(selected ? .isSelected : [])
    }
}

struct EvoSectionLabel: View {
    let text: String
    var body: some View {
        Text(text).font(.system(size:11,weight:.semibold)).foregroundStyle(EvoDesign.muted)
    }
}

struct EvoKeycap: View {
    let text: String
    var body: some View {
        Text(text).font(.system(size:10,weight:.medium,design:.monospaced))
            .foregroundStyle(EvoDesign.muted).padding(.horizontal,5).padding(.vertical,3)
            .background(EvoDesign.elevated,in:RoundedRectangle(cornerRadius:4))
            .overlay(RoundedRectangle(cornerRadius:4).strokeBorder(EvoDesign.rule))
    }
}

struct EvoStatusDot: View {
    let active: Bool
    var body: some View {
        Circle().fill(active ? Color.green : EvoDesign.muted).frame(width:6,height:6)
            .accessibilityHidden(true)
    }
}

enum EvoActionKind {
    case primary, secondary, quiet
}

struct EvoActionStyle: ButtonStyle {
    var kind: EvoActionKind = .secondary
    func makeBody(configuration: Configuration) -> some View {
        Face(configuration: configuration, kind: kind)
    }
    private struct Face: View {
        let configuration: ButtonStyle.Configuration
        let kind: EvoActionKind
        @Environment(\.isEnabled) private var enabled
        @Environment(\.accessibilityReduceMotion) private var reduceMotion
        @State private var hover = false
        private var fill: Color {
            switch kind {
            case .primary: return EvoDesign.accent
            case .secondary: return hover ? EvoDesign.elevated : EvoDesign.surface
            case .quiet: return hover ? EvoDesign.elevated : .clear
            }
        }
        var body: some View {
            configuration.label
                .font(.system(size:13,weight:.semibold))
                .foregroundStyle(kind == .primary && enabled ? EvoDesign.canvas : EvoDesign.ink)
                .padding(.horizontal,13).padding(.vertical,9)
                .frame(minHeight:36)
                .background(fill.opacity(configuration.isPressed ? 0.72 : 1),in:RoundedRectangle(cornerRadius:7))
                .overlay(RoundedRectangle(cornerRadius:7).strokeBorder(kind == .quiet ? .clear : kind == .primary ? .white.opacity(hover ? 0.38 : 0.18) : .white.opacity(hover ? 0.20 : 0.09)))
                .opacity(enabled ? 1 : 0.42)
                .scaleEffect(configuration.isPressed && !reduceMotion ? 0.98 : 1)
                .animation(reduceMotion ? nil : .easeOut(duration:0.12),value:configuration.isPressed)
                .onHover { hover=$0 }
        }
    }
}

struct EvoActionTile: View {
    let title: String
    let detail: String
    let icon: String
    var primary = false
    let action: () -> Void
    @Environment(\.isEnabled) private var enabled
    @State private var hovered = false
    var body: some View {
        Button(action:action) {
            HStack(spacing:12) {
                Image(systemName:icon).font(.system(size:17,weight:.medium))
                    .frame(width:38,height:38)
                    .foregroundStyle(primary ? EvoDesign.canvas : EvoDesign.accent)
                    .background(primary ? EvoDesign.accent : EvoDesign.elevated,in:RoundedRectangle(cornerRadius:8))
                VStack(alignment:.leading,spacing:4) {
                    Text(title).font(.system(size:13,weight:.semibold)).foregroundStyle(EvoDesign.ink)
                    Text(detail).font(.system(size:11)).foregroundStyle(EvoDesign.muted).fixedSize(horizontal:false,vertical:true)
                }
                Spacer(minLength:8)
                Image(systemName:"arrow.right").font(.system(size:12,weight:.semibold)).foregroundStyle(primary ? EvoDesign.accent : EvoDesign.muted)
            }.padding(12).frame(maxWidth:.infinity,alignment:.leading)
                .background(hovered ? EvoDesign.elevated : EvoDesign.surface,in:RoundedRectangle(cornerRadius:9))
                .overlay(RoundedRectangle(cornerRadius:9).strokeBorder(primary ? EvoDesign.accent.opacity(hovered ? 0.8 : 0.35) : .white.opacity(hovered ? 0.2 : 0.08)))
                .contentShape(Rectangle())
        }.buttonStyle(.plain).onHover { hovered=$0 }.opacity(enabled ? 1 : 0.45)
        .accessibilityLabel(title).accessibilityHint(detail)
    }
}

struct EvoTabStrip<Item: Hashable>: View {
    let items: [Item]
    let selection: Item
    let title: (Item) -> String
    let action: (Item) -> Void
    var body: some View {
        HStack(spacing:4) {
            ForEach(items,id:\.self) { item in
                Button { action(item) } label: {
                    VStack(spacing:0) {
                        Text(title(item)).font(.system(size:12,weight:selection==item ? .semibold:.medium))
                            .foregroundStyle(selection==item ? EvoDesign.ink:EvoDesign.muted)
                            .padding(.horizontal,13).frame(height:34)
                        Rectangle().fill(selection==item ? EvoDesign.accent:.clear).frame(height:2)
                    }.contentShape(Rectangle())
                }.buttonStyle(.plain).accessibilityAddTraits(selection==item ? .isSelected:[])
            }
            Spacer(minLength:0)
        }.padding(.horizontal,18)
    }
}
