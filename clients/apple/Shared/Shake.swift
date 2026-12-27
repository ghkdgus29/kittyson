import Foundation

/// Tells a hard shake of the wrist from the rest, out of the accelerometer's samples.
/// Each turn of the hand is one peak, so shaking to and fro twice makes four of them.
struct Shake {
    static let rate = 50.0     // samples a second

    var hard = 2.0             // g, without gravity. A walking or raised arm stays well below
    var soft = 1.0             // it has to fall below this before the next peak counts
    var peaks = 4              // this many
    var window = 1.0           // within this many seconds
    var grace = 2.0            // seconds at the start that do not count, so that the alarm is felt first

    private var start: TimeInterval?
    private var times: [TimeInterval] = []
    private var up = false

    /// Whether this sample completes a shake. `force`: the acceleration in g, in whichever direction.
    mutating func feel(_ force: Double, at now: TimeInterval) -> Bool {
        let start = start ?? now
        self.start = start
        guard now - start >= grace else { return false }
        if up {
            if force < soft { up = false }
            return false
        }
        guard force > hard else { return false }
        up = true
        times = times.filter { now - $0 < window } + [now]
        return times.count >= peaks
    }
}
