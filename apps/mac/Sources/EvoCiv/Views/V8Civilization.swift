import SwiftUI
import AppKit

struct V8Memory: Decodable, Identifiable {
    let question: String
    let answer: String
    let time: Double
    var id: Double { time }
}
struct V8Citizen: Decodable, Identifiable {
    let id: String
    let name: String
    let role: String
    let district: String
    let mandate: String
    let adapter: String
    let interactions: Int
    let history: [V8Memory]
}
struct V8Mission: Decodable, Identifiable {
    let id: String
    let title: String
    let detail: String
    let done: Bool
    let run: String
}
struct V8Contribution: Decodable, Identifiable {
    let id: String
    let run: String
    let kind: String
    let protocolName: String
    let metrics: [V7Metric]
    let verified: Bool
    let imported: Double
    enum CodingKeys: String, CodingKey {
        case id, run, kind, metrics, verified, imported
        case protocolName = "protocol"
    }
}
struct V8Vote: Decodable, Identifiable {
    let citizen: String
    let name: String
    let role: String
    let output: String
    let choice: String
    let seconds: Double
    var id: String { citizen }
}
struct V8Council: Decodable, Identifiable {
    let id: String
    let created: Double
    let complete: Bool
    let votes: [V8Vote]
    let recommended: String
    let error: String
}
struct V8City: Decodable {
    let version: Int
    let id: String
    let name: String
    let theme: String
    let budget: Int
    let created: Double
    let citizens: [V8Citizen]
    let contributions: [V8Contribution]
    let missions: [V8Mission]
    let councils: [V8Council]
    var color: Color {
        switch theme {
        case "ember": return Color(red: 1, green: 0.56, blue: 0.38)
        case "verdant": return Color(red: 0.36, green: 0.85, blue: 0.64)
        default: return EvoDesign.accent
        }
    }
}

private let cityMuted = EvoDesign.muted
private let cityPanel = EvoDesign.surface
private let cityCanvas = EvoDesign.canvas

private struct District: Identifiable {
    let id: String
    let name: String
    let subtitle: String
    let icon: String
    let job: V7Job
    let tint: Color
    static let all = [
        District(id: "laboratory", name: "Research lab", subtitle: "Discover", icon: "flask", job: .learn, tint: .cyan),
        District(id: "academy", name: "Academy", subtitle: "Educate", icon: "graduationcap", job: .school, tint: .purple),
        District(id: "workshop", name: "Workshop", subtitle: "Engineer", icon: "gearshape.2", job: .repair, tint: .orange),
        District(id: "observatory", name: "Observatory", subtitle: "Verify", icon: "scope", job: .order, tint: .mint),
        District(id: "press", name: "Press & archives", subtitle: "Document", icon: "newspaper", job: .publicAudit, tint: .blue)
    ]
}

@MainActor
struct V8FoundingView: View {
    @Bindable var store: V7Workspace
    @State private var step = 0
    @State private var name = "Aurora"
    @State private var theme = "aurora"
    @State private var budget = 45
    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            HStack {
                EvoSectionLabel(text:"Create a workspace")
                Spacer()
                Text("Step \(step + 1) of 3").font(.caption).foregroundStyle(cityMuted)
            }
            HStack(spacing: 6) {
                ForEach(0..<3) { i in
                    Capsule().fill(i <= step ? EvoDesign.accent : Color.white.opacity(0.1)).frame(height: 3)
                }
            }
            if step == 0 {
                HStack(alignment:.center,spacing:14) {
                    EvoMark().frame(width:40,height:40)
                    Text("Give intelligence a home.").font(.system(size:30,weight:.semibold))
                }
                Text("Found a persistent AI research civilization on your Mac. Explore, educate, and test ideas through actual local computation.").foregroundStyle(cityMuted)
                TextField("Civilization name", text: $name).textFieldStyle(.roundedBorder).font(.title2)
                HStack(spacing: 12) {
                    ForEach(["aurora","ember","verdant"], id: \.self) { item in
                        Button { theme = item } label: {
                            VStack(spacing: 8) {
                                Circle().fill(item == "aurora" ? Color.cyan : item == "ember" ? Color.orange : Color.mint).frame(width: 30,height: 30)
                                Text(item.capitalized).font(.caption.weight(.medium))
                            }.frame(maxWidth: .infinity).padding(14)
                            .background(.white.opacity(theme == item ? 0.13 : 0.04), in: RoundedRectangle(cornerRadius: 12))
                            .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(theme == item ? EvoDesign.accent : EvoDesign.rule))
                        }.buttonStyle(.plain)
                    }
                }
            } else if step == 1 {
                Text("Meet your founding team.").font(.system(size: 28, weight: .semibold))
                Text("Five persistent research roles can consult a real local SmolLM3 model. Their identities and optional notes are stored on this device. They are not five independently trained models unless you assign different compatible adapters.").foregroundStyle(cityMuted)
                ForEach(District.all) { district in
                    HStack(spacing: 12) {
                        Image(systemName: district.icon).foregroundStyle(district.tint).frame(width: 30)
                        VStack(alignment: .leading) {
                            Text(district.name).font(.headline)
                            Text(district.subtitle).font(.caption).foregroundStyle(cityMuted)
                        }
                        Spacer()
                    }.padding(8)
                }
            } else {
                Text("Choose your pace.").font(.system(size: 28, weight: .semibold))
                Text("The guided research button launches one bounded experiment at a time. No background cloud spending or automatic publication. Your existing V7 evidence stays in place.").foregroundStyle(cityMuted)
                Picker("Default session limit", selection: $budget) {
                    Text("15 min · Explore").tag(15)
                    Text("45 min · Study").tag(45)
                    Text("90 min · Research").tag(90)
                }.pickerStyle(.radioGroup)
                Label("Initial model downloads may require internet and several GB of storage.", systemImage: "internaldrive").font(.caption).foregroundStyle(cityMuted)
            }
            HStack {
                if step > 0 { Button("Back") { step -= 1 }.buttonStyle(EvoActionStyle(kind:.secondary)) }
                Spacer()
                if step < 2 {
                    Button("Continue", systemImage: "arrow.right") { step += 1 }.buttonStyle(EvoActionStyle(kind:.primary))
                        .disabled(name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || name.count > 48)
                } else {
                    Button("Found civilization", systemImage: "sparkles") {
                        Task { await store.saveCity(name: name, theme: theme, budget: budget, founding: true) }
                    }.buttonStyle(EvoActionStyle(kind:.primary)).disabled(store.active)
                }
            }
        }.padding(28).frame(maxWidth: 680, alignment: .leading)
        .background(cityPanel,in:RoundedRectangle(cornerRadius:EvoDesign.radius))
        .overlay(RoundedRectangle(cornerRadius:EvoDesign.radius).strokeBorder(EvoDesign.rule))
    }
}

@MainActor
struct V8CampusView: View {
    @Bindable var store: V7Workspace
    let city: V8City
    let onRun: (V7Job) -> Void
    let onEvidence: (String) -> Void
    let onStarted: () -> Void
    @State private var selected = "laboratory"
    @State private var showProfile = false
    @State private var showSettings = false
    @State private var guideJob: V7Job?
    @State private var showLaunch = false
    @State private var showExplanation = false

    private var district: District { District.all.first { $0.id == selected } ?? District.all[0] }
    private var person: V8Citizen? { city.citizens.first { $0.district == selected } }
    private var next: V7Job {
        if !city.missions.contains(where: { $0.id == "qualify" && $0.done }) { return .qualify }
        if store.founderRuns.isEmpty { return .learn }
        if !city.missions.contains(where: { $0.id == "public" && $0.done }) { return .publicAudit }
        if !city.missions.contains(where: { $0.id == "school" && $0.done }) { return .school }
        if store.runs.contains(where: { $0.complete && $0.id.hasPrefix("repair-") }) { return .order }
        return .repair
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            HStack(alignment: .center) {
                VStack(alignment: .leading, spacing: 5) {
                    EvoSectionLabel(text:"Your civilization")
                    Text(city.name).font(.system(size: 30, weight: .semibold))
                    Text("\(city.citizens.count) research identities • \(city.missions.filter(\.done).count)/\(city.missions.count) milestones").font(.subheadline).foregroundStyle(cityMuted)
                }
                Spacer()
                Button { showSettings = true } label: { Image(systemName: "slider.horizontal.3") }.buttonStyle(EvoActionStyle(kind:.secondary)).disabled(store.active)
                Button("How it works",systemImage:"questionmark.circle") { showExplanation=true }.buttonStyle(EvoActionStyle(kind:.quiet))
            }
            nextAction
            ViewThatFits(in: .horizontal) {
                HStack(alignment:.top,spacing:12) {
                    campus.frame(minWidth:520)
                    districtInspector.frame(width:244)
                }
                VStack(spacing:12) {
                    campus
                    districtInspector
                }
            }
            council
            HStack {
                Text("Research progression").font(.system(size:17,weight:.semibold))
                Spacer()
                Text("\(city.missions.filter(\.done).count) of \(city.missions.count)").font(.caption.monospacedDigit()).foregroundStyle(cityMuted)
            }
            VStack(spacing:0) {
            ForEach(city.missions) { mission in
                HStack(spacing: 14) {
                    Image(systemName: mission.done ? "checkmark.seal.fill" : "circle.dotted").font(.title3)
                        .foregroundStyle(mission.done ? city.color : cityMuted)
                    VStack(alignment: .leading,spacing: 4) {
                        Text(mission.title).font(.headline)
                        Text(mission.detail).font(.caption).foregroundStyle(cityMuted)
                    }
                    Spacer()
                    if !mission.run.isEmpty {
                        Button("Evidence") { onEvidence(mission.run) }.buttonStyle(EvoActionStyle(kind:.secondary))
                    } else { Text(mission.done ? "Established" : "Not reached").font(.caption).foregroundStyle(cityMuted) }
                }.padding(.horizontal,14).padding(.vertical,12)
                if mission.id != city.missions.last?.id { Divider().overlay(EvoDesign.rule) }
            }
            }.background(cityPanel,in:RoundedRectangle(cornerRadius:EvoDesign.radius))
            .overlay(RoundedRectangle(cornerRadius:EvoDesign.radius).strokeBorder(EvoDesign.rule))
        }
        .sheet(isPresented: $showProfile) {
            if let person { V8CitizenProfile(store: store, person: person).frame(minWidth: 600,minHeight: 640) }
        }
        .sheet(isPresented:$showExplanation) {
            VStack(alignment:.leading,spacing:18) {
                Text("How EvoCiv works").font(.system(size:25,weight:.semibold))
                Text("A local research organization built around experiments, not a conventional chatbot.").foregroundStyle(cityMuted)
                explanationRow("01","Meet the team","Select a building to talk with its researcher. Their advice is generated by a local model, not verified evidence.")
                explanationRow("02","Run an experiment","Choose a research goal. The engine trains or evaluates real model checkpoints on your Mac.")
                explanationRow("03","Inspect the result","Read the recorded scores and generation history in Discoveries. A completed experiment may still be unsuccessful.")
                Text("Citizen identities initially share a model. They do not work autonomously in the background.").font(.caption).foregroundStyle(cityMuted)
                HStack { Spacer();Button("Got it") { showExplanation=false }.buttonStyle(EvoActionStyle(kind:.primary)) }
            }.padding(25).frame(width:530)
        }
        .sheet(isPresented: $showSettings) { V8CitySettings(store: store, city: city).frame(width: 460) }
        .confirmationDialog("Begin \(guideJob?.title ?? "experiment")?", isPresented: $showLaunch, titleVisibility: .visible) {
            Button("Start bounded local run") {
                guard let job = guideJob else { return }
                store.prepareGuided(job)
                guard store.canLaunch else {
                    onRun(job)
                    return
                }
                if store.launch() { onStarted() }
            }
        } message: { Text("Session limit: \(city.budget) minutes. Existing evidence is preserved. If source selections are missing, the research controls will open instead.") }
    }

    private func explanationRow(_ number:String,_ title:String,_ detail:String)->some View {
        HStack(alignment:.top,spacing:12) {
            Text(number).font(.system(size:12,weight:.semibold,design:.monospaced)).foregroundStyle(city.color).frame(width:27)
            VStack(alignment:.leading,spacing:4) {
                Text(title).font(.headline)
                Text(detail).font(.subheadline).foregroundStyle(cityMuted)
            }
        }
    }
    private var nextTitle:String {
        switch next {
        case .qualify:return "Find your starting model"
        case .learn:return "Teach your first model"
        case .publicAudit:return "Test what the model learned"
        case .school:return "Try passing knowledge to a new generation"
        case .repair:return "Investigate why learning stalled"
        case .order:return "Check reasoning for shortcuts"
        case .regrade:return "Review saved scores"
        }
    }
    private var nextDetail:String {
        switch next {
        case .qualify:return "Compare the available foundation models before training."
        case .learn:return "Train new adapters and compare them with an unchanged model."
        case .publicAudit:return "Evaluate the trained model on independent public questions."
        case .school:return "See whether an inherited model improves without losing earlier skills."
        case .repair:return "Compare alternate teaching methods and continuation settings."
        case .order:return "Test whether the same logical question gets the same answer when reordered."
        case .regrade:return "Recalculate previous benchmark results."
        }
    }
    private var nextAction:some View {
        VStack(alignment:.leading,spacing:12) {
            HStack {
                Label(store.active ? "Research in progress" : "Suggested next step",systemImage:store.active ? "waveform.path" : "lightbulb").font(.system(size:12,weight:.semibold)).foregroundStyle(city.color)
                Spacer()
                Text("Local · \(city.budget) min limit").font(.caption).foregroundStyle(cityMuted)
            }
            EvoActionTile(title:nextTitle,detail:nextDetail,icon:next.icon,primary:true) {
                guideJob=next;showLaunch=true
            }.disabled(store.active)
            Text("You can explore the campus below or open Research to choose another experiment.").font(.caption).foregroundStyle(cityMuted)
        }.padding(16).background(cityPanel,in:RoundedRectangle(cornerRadius:EvoDesign.radius))
        .overlay(RoundedRectangle(cornerRadius:EvoDesign.radius).strokeBorder(EvoDesign.rule))
    }

    private var council: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Label("Research council", systemImage: "person.3.sequence.fill").font(.title2.weight(.semibold))
                Spacer()
                Button("Ask the council", systemImage: "bubble.left.and.bubble.right") {
                    Task { await store.conveneCouncil() }
                }.buttonStyle(EvoActionStyle(kind:.primary)).disabled(store.active)
            }
            Text("Get three AI researchers to discuss which experiment to try next. Their recommendation is advice, not proof. Five-minute limit.").font(.caption).foregroundStyle(cityMuted)
            if let latest = city.councils.last {
                HStack {
                    Text(latest.complete ? "Session complete" : "Session incomplete").font(.caption.weight(.medium))
                    Spacer()
                    Text(Date(timeIntervalSince1970: latest.created).formatted(date: .abbreviated, time: .shortened)).font(.caption).foregroundStyle(cityMuted)
                }
                ForEach(latest.votes) { vote in
                    DisclosureGroup {
                        Text(vote.output).font(.caption).textSelection(.enabled).foregroundStyle(cityMuted).padding(.vertical, 8)
                    } label: {
                        HStack {
                            Text(vote.name + " · " + vote.role).font(.subheadline)
                            Spacer()
                            Text(V7Job(rawValue: vote.choice)?.title ?? "No valid vote").font(.caption).foregroundStyle(city.color)
                        }
                    }
                }
                if !latest.error.isEmpty { Text(latest.error).font(.caption).foregroundStyle(.orange) }
                if latest.complete, let job = V7Job(rawValue: latest.recommended) {
                    HStack {
                        Text("Recommended: " + job.title).font(.subheadline.weight(.medium))
                        Spacer()
                        Button("Review & configure") { onRun(job) }.buttonStyle(EvoActionStyle(kind:.secondary)).disabled(store.active)
                    }
                } else { Text("No majority recommendation.").font(.caption).foregroundStyle(cityMuted) }
            } else { Text("No council sessions yet.").font(.caption).foregroundStyle(cityMuted) }
        }.padding(18).background(cityPanel, in: RoundedRectangle(cornerRadius:EvoDesign.radius))
    }

    private var districtInspector: some View {
        VStack(alignment:.leading,spacing:16) {
            HStack {
                EvoSectionLabel(text:"District inspector")
                Spacer()
                Image(systemName:"sidebar.right").font(.caption).foregroundStyle(cityMuted)
            }
            Divider()
            HStack(spacing:9) {
                Image(systemName:district.icon).font(.system(size:18,weight:.medium)).foregroundStyle(district.tint)
                Text(district.name).font(.system(size:17,weight:.semibold))
            }
            if let person {
                VStack(alignment:.leading,spacing:5) {
                    Text(person.name).font(.system(size:22,weight:.medium))
                    Text(person.role).font(.caption).foregroundStyle(cityMuted)
                    Text(person.mandate).font(.system(size:12)).foregroundStyle(cityMuted).fixedSize(horizontal:false,vertical:true)
                }
                Divider()
                HStack {
                    Text("Consultations").foregroundStyle(cityMuted)
                    Spacer()
                    Text("\(person.interactions)").monospacedDigit()
                }.font(.caption)
                HStack(alignment:.top) {
                    Text("Model").foregroundStyle(cityMuted)
                    Spacer()
                    Text(person.adapter.isEmpty ? "Shared foundation" : "Assigned adapter").multilineTextAlignment(.trailing)
                }.font(.caption)
                EvoActionTile(title:"Talk to "+person.name,detail:"Ask a question",icon:"bubble.left.and.bubble.right",primary:true) { showProfile=true }.disabled(store.active)
                EvoActionTile(title:"Run research",detail:"Configure a local experiment",icon:"flask") { onRun(district.job) }.disabled(store.active)
            }
            Spacer(minLength:0)
            Text("Research identities are user-directed. District artwork represents organizational roles, not active training.").font(.caption2).foregroundStyle(cityMuted)
        }.padding(16).frame(maxWidth:.infinity,alignment:.topLeading)
            .background(cityPanel,in:RoundedRectangle(cornerRadius:EvoDesign.radius))
            .overlay(RoundedRectangle(cornerRadius:EvoDesign.radius).strokeBorder(EvoDesign.rule))
    }

    private var campus: some View {
        VStack(spacing:0) {
            HStack {
                Label("Campus",systemImage:"map").font(.system(size:13,weight:.semibold))
                Spacer()
                EvoStatusDot(active:store.active)
                Text(store.active ? "Engine occupied" : "Standby").font(.caption).foregroundStyle(cityMuted)
            }.padding(.horizontal,15).frame(height:39)
            Divider()
            GeometryReader { geo in
                let w=geo.size.width,h=geo.size.height
                let points:[CGPoint]=[
                    CGPoint(x:w*0.25,y:h*0.24),CGPoint(x:w*0.75,y:h*0.24),
                    CGPoint(x:w*0.19,y:h*0.66),CGPoint(x:w*0.81,y:h*0.66),
                    CGPoint(x:w*0.50,y:h*0.83)
                ]
                ZStack {
                    EvoCampusTerrain(accent:city.color)
                    VStack(spacing:0) {
                        EvoBuilding(district:"core",color:city.color,selected:false).frame(width:100,height:72)
                        Text("Central core").font(.system(size:10,weight:.medium)).foregroundStyle(cityMuted)
                    }.position(x:w*0.50,y:h*0.46)
                    ForEach(Array(District.all.enumerated()),id:\.element.id) { i,d in
                        Button { selected=d.id } label: {
                            VStack(spacing:2) {
                                EvoBuilding(district:d.id,color:d.tint,selected:selected==d.id)
                                    .frame(width:min(w*0.23,154),height:96)
                                HStack(spacing:4) {
                                    if selected==d.id { Circle().fill(d.tint).frame(width:5,height:5) }
                                    Text(d.name).font(.system(size:11,weight:selected==d.id ? .semibold:.medium))
                                }.foregroundStyle(EvoDesign.ink).padding(.horizontal,7).padding(.vertical,4)
                                    .background(EvoDesign.elevated.opacity(0.96),in:RoundedRectangle(cornerRadius:4))
                                    .overlay(RoundedRectangle(cornerRadius:4).strokeBorder(selected==d.id ? d.tint.opacity(0.6):EvoDesign.rule))
                            }.contentShape(Rectangle())
                        }.buttonStyle(.plain).position(points[i])
                            .accessibilityLabel(d.name)
                            .accessibilityAddTraits(selected==d.id ? .isSelected:[])
                    }
                }
            }.frame(height:340).clipped()
            Divider()
            HStack {
                Text("05 districts").font(.caption.monospacedDigit()).foregroundStyle(cityMuted)
                Spacer()
                Text("Select a district to inspect").font(.caption).foregroundStyle(cityMuted)
            }.padding(.horizontal,15).frame(height:32)
        }.background(cityCanvas,in:RoundedRectangle(cornerRadius:EvoDesign.radius))
        .overlay(RoundedRectangle(cornerRadius:EvoDesign.radius).strokeBorder(EvoDesign.rule))
    }

}

@MainActor
private struct V8CitySettings: View {
    @Bindable var store: V7Workspace
    @Environment(\.dismiss) private var dismiss
    @State var name: String
    @State var theme: String
    @State var budget: Int
    init(store: V7Workspace, city: V8City) {
        self.store=store; _name=State(initialValue:city.name); _theme=State(initialValue:city.theme); _budget=State(initialValue:city.budget)
    }
    var body: some View {
        VStack(alignment:.leading,spacing:18) {
            Text("Civilization settings").font(.title2.weight(.semibold))
            TextField("Name",text:$name)
            Picker("Theme",selection:$theme) { ForEach(["aurora","ember","verdant"],id:\.self) { Text($0.capitalized).tag($0) } }
            Picker("Default budget",selection:$budget) { ForEach([15,45,90],id:\.self) { Text("\($0) minutes").tag($0) } }
            HStack {
                Button("Cancel") { dismiss() }; Spacer()
                Button("Save") { Task { await store.saveCity(name:name,theme:theme,budget:budget,founding:false);if store.error==nil { dismiss() } } }
                    .buttonStyle(EvoActionStyle(kind:.primary)).disabled(store.active || name.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty || name.count>48)
            }
        }.padding(24)
    }
}

@MainActor
private struct V8CitizenProfile: View {
    @Bindable var store: V7Workspace
    let person: V8Citizen
    @Environment(\.dismiss) private var dismiss
    @State private var name: String
    @State private var adapter: String
    @State private var question = ""
    @State private var remember = false
    @State private var clear = false
    init(store: V7Workspace, person: V8Citizen) {
        self.store=store;self.person=person;_name=State(initialValue:person.name);_adapter=State(initialValue:person.adapter)
    }
    private var current: V8Citizen { store.city?.citizens.first(where:{$0.id==person.id}) ?? person }
    var body: some View {
        VStack(alignment:.leading,spacing:14) {
            HStack {
                ZStack {
                    RoundedRectangle(cornerRadius:10).fill(EvoDesign.elevated)
                    EvoMark(color:District.all.first(where:{$0.id==person.district})?.tint ?? EvoDesign.accent).frame(width:28,height:28)
                }.frame(width:52,height:52)
                VStack(alignment:.leading) { Text(current.name).font(.system(size:25,weight:.semibold));Text(current.role+" · "+current.district.capitalized).foregroundStyle(cityMuted) }
                Spacer()
                Button("Done") { dismiss() }
            }
            if let error=store.error { Text(error).foregroundStyle(.orange).font(.caption).textSelection(.enabled) }
            ScrollView {
                VStack(alignment:.leading,spacing:14) {
                    Text(current.mandate).foregroundStyle(cityMuted)
                    Text("Research consultations: \(current.interactions)").font(.caption.monospaced())
                    TextField("Citizen name",text:$name)
                    Picker("Model adapter",selection:$adapter) {
                        Text("Shared SmolLM3 foundation").tag("")
                        ForEach((store.snapshot?.checkpoints ?? []).filter(\.exists)) { c in Text(c.run+" / "+c.label).tag(c.path) }
                    }
                    Button("Save identity & adapter") { Task { await store.saveCitizen(id:person.id,name:name,adapter:adapter) } }.disabled(store.active || name.isEmpty || name.count>32)
                    Divider()
                    Text("Ask a researcher").font(.headline)
                    Text("Responses are real model inference, not verified results. Only the assigned model is loaded.").font(.caption).foregroundStyle(cityMuted)
                    TextEditor(text:$question).scrollContentBackground(.hidden).frame(height:90).padding(7).background(cityCanvas,in:RoundedRectangle(cornerRadius:8)).accessibilityLabel("Question for citizen")
                    Toggle("Remember this consultation locally",isOn:$remember)
                    HStack {
                        Spacer()
                        if store.cityBusy { ProgressView().controlSize(.small) }
                        Button("Consult",systemImage:"bubble.left.and.bubble.right") { Task { await store.consult(id:person.id,question:question,remember:remember) } }
                            .buttonStyle(EvoActionStyle(kind:.primary)).disabled(store.active || question.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty || question.count>2000)
                    }
                    if let result=store.citizenAnswer {
                        Text(result.output).textSelection(.enabled).frame(maxWidth:.infinity,alignment:.leading).padding(12).background(cityCanvas,in:RoundedRectangle(cornerRadius:8))
                        Text(String(format:"Local inference %.2f s",result.seconds)+(result.possiblyTruncated ? " · Possibly truncated":"")).font(.caption).foregroundStyle(cityMuted)
                    }
                    Divider()
                    HStack { Text("Saved memory").font(.headline);Spacer();Button("Clear",role:.destructive) { clear=true }.disabled(store.active || current.history.isEmpty) }
                    ForEach(current.history.reversed()) { m in
                        VStack(alignment:.leading,spacing:4) { Text(m.question).font(.caption.weight(.semibold));Text(m.answer).font(.caption).foregroundStyle(cityMuted).textSelection(.enabled) }.padding(7)
                    }
                }
            }
        }.padding(24).onAppear { store.citizenAnswer=nil }
        .confirmationDialog("Clear saved citizen consultations?",isPresented:$clear,titleVisibility:.visible) { Button("Clear memory",role:.destructive) { Task { await store.clearCitizenMemory(id:person.id) } } }
    }
}

@MainActor
struct V8CommunityView: View {
    @Bindable var store: V7Workspace
    @State private var run = ""
    var body: some View {
        VStack(alignment:.leading,spacing:18) {
            Text("Research exchange").font(.system(size:28,weight:.semibold))
            Text("Contribute evidence, not compute scores. This local exchange prepares and imports aggregate JSON files. Nothing is automatically uploaded, and imported results are never treated as verified research.").foregroundStyle(cityMuted)
            VStack(alignment:.leading,spacing:12) {
                Label("Share an experiment",systemImage:"square.and.arrow.up").font(.headline)
                Picker("Completed report",selection:$run) {
                    Text("Choose a run").tag("")
                    ForEach(store.runs.filter(\.complete)) { r in Text(r.kind+" · "+r.id).tag(r.id) }
                }
                Button("Export contribution file") { Task { await store.exportContribution(run:run) } }.buttonStyle(EvoActionStyle(kind:.primary)).disabled(store.active || run.isEmpty)
                Text("Includes aggregate metrics and the report digest. Excludes weights, prompts, raw model outputs, local paths and citizen notes.").font(.caption).foregroundStyle(cityMuted)
            }.padding(20).background(cityPanel,in:RoundedRectangle(cornerRadius:EvoDesign.radius))
            HStack {
                Text("Local contribution library").font(.title2.weight(.semibold));Spacer()
                Button("Import JSON",systemImage:"square.and.arrow.down") { Task { await store.importContribution() } }.disabled(store.active || store.city==nil)
            }
            if store.city==nil { Text("Found a civilization to keep a local contribution library.").foregroundStyle(cityMuted) }
            else if store.city?.contributions.isEmpty==true { Text("No imported contributions. Share files manually with other researchers.").foregroundStyle(cityMuted) }
            ForEach(store.city?.contributions ?? []) { item in
                VStack(alignment:.leading,spacing:8) {
                    HStack { Text(item.kind+" · "+item.run).font(.headline);Spacer();Text("UNVERIFIED").font(.caption2.monospaced()).foregroundStyle(.orange) }
                    Text(item.protocolName).font(.caption.monospaced()).foregroundStyle(cityMuted)
                    Text("\(item.metrics.count) aggregate metrics").font(.caption).foregroundStyle(cityMuted)
                    DisclosureGroup("Inspect imported metrics") {
                        ForEach(Array(item.metrics.enumerated()),id:\.offset) { _,m in
                            HStack { Text(m.series+" / "+m.domain).font(.caption);Spacer();Text(m.accuracy.formatted(.percent.precision(.fractionLength(1)))).font(.caption.monospacedDigit()) }
                        }
                    }
                }.padding(16).background(cityPanel,in:RoundedRectangle(cornerRadius:EvoDesign.radius))
            }
            Text("A hosted community and reproducibility-based leaderboard require server-side validation, moderation and infrastructure. They are not part of this offline preview.").font(.caption).foregroundStyle(cityMuted)
        }
    }
}
