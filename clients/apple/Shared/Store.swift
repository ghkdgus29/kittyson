import Foundation

/// The stops of the watch's crown: cat + JSON, timer, set counter, cat first (JSON faint).
enum Mode: String, CaseIterable {
    case json, timer, count, photo
}

/// The watch app's mode, count and timer, this device's votes, and the app group an app shares with its widget.
enum Store {
    static let group = "group.com.ghkdgus29.kittyson"
    static let defaults = UserDefaults(suiteName: group) ?? .standard

    static var mode: Mode {
        get { Mode(rawValue: defaults.string(forKey: "mode") ?? "") ?? .json }
        set { defaults.set(newValue.rawValue, forKey: "mode") }
    }

    static var counter: Counter {
        get { defaults.data(forKey: "counter").flatMap { try? JSONDecoder().decode(Counter.self, from: $0) } ?? Counter() }
        set { defaults.set(try? JSONEncoder().encode(newValue), forKey: "counter") }
    }

    /// What this device said of a day's cat or quote: "day id vote", the vote missing when there is none.
    /// Only the last day's is kept.
    private static func ballot(_ kind: Kind, day: String) -> [String]? {
        let kept = (defaults.string(forKey: "ballot.\(kind.rawValue)") ?? "").split(separator: " ").map(String.init)
        return kept.count >= 2 && kept[0] == day ? kept : nil
    }

    static func vote(_ kind: Kind, day: String) -> Side? {
        ballot(kind, day: day).flatMap { $0.count > 2 ? Side(rawValue: $0[2]) : nil }
    }

    /// The random id the vote is sent with. A new one for each day's cat and each day's quote, so that no two
    /// votes can be told to be of one device. Kept before the first vote is sent: sent again, it still counts once.
    static func voter(_ kind: Kind, day: String) -> String {
        if let kept = ballot(kind, day: day) { return kept[1] }
        let voter = UUID().uuidString
        defaults.set("\(day) \(voter)", forKey: "ballot.\(kind.rawValue)")
        return voter
    }

    static func keep(_ vote: Side?, for kind: Kind, day: String) {
        let ballot = [day, voter(kind, day: day), vote?.rawValue].compactMap { $0 }
        defaults.set(ballot.joined(separator: " "), forKey: "ballot.\(kind.rawValue)")
    }

    static var timer: Countdown {
        get { defaults.data(forKey: "timer").flatMap { try? JSONDecoder().decode(Countdown.self, from: $0) } ?? Countdown() }
        set { defaults.set(try? JSONEncoder().encode(newValue), forKey: "timer") }
    }
}
