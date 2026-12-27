import SwiftUI

/// What can be rated: the two things that are new each day.
enum Kind: String, CaseIterable {
    case cat, quote
    var name: String { self == .cat ? "고양이" : "명언" }
}

enum Side: String, CaseIterable {
    case up, down
    var icon: String { self == .up ? "hand.thumbsup" : "hand.thumbsdown" }
    var name: String { self == .up ? "좋아요" : "별로예요" }
}

/// Whom a photo or a quote is owed to, as /api/today gives it.
struct Credit: Codable, Equatable {
    var name: String
    var url: String
    var license = ""
    var license_url = ""
}

/// The cat or the quote on the screen: the day it was made for, and whom it is from.
struct Subject: Codable, Equatable {
    var day: String
    var credit: Credit?
}

/// Thumbs up or down for today's cat and quote. The server does not say who voted what, so this
/// device remembers its own vote (Store.vote).
struct RatingPanel: View {
    var snapshot: Snapshot
    @State private var votes: [Key: Side] = [:]   // as the buttons show them, ahead of the server
    @State private var sending: Set<Key> = []
    @State private var failed = false

    /// With the day, so that a vote still on its way at midnight is not taken for one on the new day's.
    private struct Key: Hashable { var kind: Kind; var day: String }

    private func key(_ kind: Kind) -> Key? { snapshot.rated[kind].map { Key(kind: kind, day: $0.day) } }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(Kind.allCases.filter { snapshot.rated[$0] != nil }, id: \.self) { kind in
                HStack {
                    Text(kind.name)
                    Spacer()
                    ForEach(Side.allCases, id: \.self) { side in button(kind, side) }
                }
                if let credit = snapshot.rated[kind]?.credit { line(credit, cropped: kind == .cat) }
            }
            if failed { Text("보내지 못했어요. 앱을 다시 열고 눌러 주세요.").font(.caption2).foregroundStyle(.secondary) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .onAppear(perform: recall)
        .onChange(of: snapshot.rated, recall)
    }

    private func button(_ kind: Kind, _ side: Side) -> some View {
        let on = key(kind).flatMap { votes[$0] } == side
        return Button { vote(kind, side) } label: {
            Image(systemName: on ? side.icon + ".fill" : side.icon)
                .foregroundStyle(on ? Color(hex: "#f2c14e") : .secondary)
                .frame(width: 44, height: 36)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel("\(kind.name) \(side.name)")
        .accessibilityAddTraits(on ? .isSelected : [])
    }

    private func line(_ credit: Credit, cropped: Bool) -> some View {
        let parts = [Self.link(credit.name, credit.url), Self.link(credit.license, credit.license_url), cropped ? "정사각형으로 자름" : ""]
        var text = AttributedString()
        for part in parts where !part.characters.isEmpty {
            if !text.characters.isEmpty { text += " · " }
            text += part
        }
        return Text(text).font(.caption2).foregroundStyle(.secondary).tint(.secondary)
    }

    /// Underlined and tappable on the iPhone. The watch has no browser to open it in, so there it is just the text.
    private static func link(_ text: String, _ url: String) -> AttributedString {
        var link = AttributedString(text)
        #if !os(watchOS)
        if url.hasPrefix("http"), let url = URL(string: url) {
            link.link = url
            link.underlineStyle = .single
        }
        #endif
        return link
    }

    private func recall() {
        for key in Kind.allCases.compactMap(key) where !sending.contains(key) {
            votes[key] = Store.vote(key.kind, day: key.day)
        }
    }

    /// The button answers at once and the vote is sent behind it. Taps made meanwhile are sent after it,
    /// only the last of them. When the server cannot be reached the button goes back to what it has.
    private func vote(_ kind: Kind, _ side: Side) {
        guard let key = key(kind) else { return }
        votes[key] = votes[key] == side ? nil : side   // the same button again takes the vote back
        failed = false
        guard sending.insert(key).inserted else { return }
        Task {
            var sent = Store.vote(kind, day: key.day)
            while votes[key] != sent {
                let new = votes[key]
                guard await Server.rate(kind, day: key.day, vote: new) else {
                    votes[key] = sent
                    failed = true
                    break
                }
                Store.keep(new, for: kind, day: key.day)
                sent = new
            }
            sending.remove(key)
        }
    }
}
