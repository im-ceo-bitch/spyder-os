import SwiftUI
import AppKit
import UniformTypeIdentifiers

struct Device: Identifiable { let id: String; let state: String }
struct CommandResult { let status: Int32; let text: String }
func execute(_ path: URL, _ args: [String]) async -> CommandResult {
    await Task.detached(priority: .userInitiated) {
        let process = Process(), pipe = Pipe()
        process.executableURL = path; process.arguments = args
        process.standardOutput = pipe; process.standardError = pipe
        do {
            try process.run()
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            process.waitUntilExit()
            return CommandResult(status: process.terminationStatus, text: String(decoding: data, as: UTF8.self))
        } catch { return CommandResult(status: -1, text: error.localizedDescription) }
    }.value
}
@MainActor final class ConnectModel: ObservableObject {
    @Published var adb: URL? = ["/opt/homebrew/bin/adb", "/usr/local/bin/adb"].map { URL(fileURLWithPath: $0) }.first { FileManager.default.isExecutableFile(atPath: $0.path) }
    @Published var devices: [Device] = []
    @Published var serial = ""
    @Published var package: URL?
    @Published var message = "Choose Android Platform Tools (adb) and connect by USB."
    @Published var busy = false
    func chooseADB() {
        let panel = NSOpenPanel(); panel.canChooseDirectories = false; panel.canChooseFiles = true; panel.allowsMultipleSelection = false
        if panel.runModal() == .OK, let url = panel.url, url.lastPathComponent == "adb", FileManager.default.isExecutableFile(atPath: url.path) { adb = url; devices = []; serial = ""; message = "ADB selected. Refresh devices." }
    }
    func choosePackage() {
        let panel = NSOpenPanel(); panel.canChooseDirectories = false; panel.allowsMultipleSelection = false
        panel.allowedContentTypes = [UTType(filenameExtension: "spu") ?? .data]
        if panel.runModal() == .OK, let url = panel.url { accept(url) }
    }
    func accept(_ url: URL) {
        package = nil
        do {
            let values = try url.resourceValues(forKeys: [.isRegularFileKey,.isSymbolicLinkKey,.fileSizeKey])
            guard url.pathExtension.lowercased() == "spu", values.isRegularFile == true, values.isSymbolicLink != true, let size = values.fileSize, size >= 13, size <= 67_174_412 else { message = "Invalid review package size or type."; return }
            let handle = try FileHandle(forReadingFrom: url); defer { try? handle.close() }
            guard try handle.read(upToCount: 8) == Data("SPUREV01".utf8) else { message = "Not a Spyder review bundle."; return }
            package = url; message = "Format recognized; signatures NOT verified on the Mac. Transfer only."
        } catch { message = error.localizedDescription }
    }
    func refresh() async {
        guard !busy, let adb else { return }; busy = true; defer { busy = false }
        let result = await execute(adb, ["devices", "-l"])
        guard result.status == 0 else { devices = []; serial = ""; message = result.text; return }
        devices = result.text.split(separator: "\n").compactMap { line in
            let fields = line.split(whereSeparator: \.isWhitespace)
            guard fields.count >= 2, !line.hasPrefix("List of devices"), !line.hasPrefix("*"), fields[0].allSatisfy({ $0.isASCII && ($0.isLetter || $0.isNumber || "._-".contains($0)) }) else { return nil }
            // Require adb's USB transport marker; no TCP/IP device selection.
            guard fields.dropFirst(2).contains(where: { $0.hasPrefix("usb:") }) else { return nil }
            return Device(id: String(fields[0]), state: String(fields[1]))
        }
        if !devices.contains(where: { $0.id == serial && $0.state == "device" }) { serial = devices.first(where: { $0.state == "device" })?.id ?? "" }
        message = devices.isEmpty ? "No USB ADB device detected. Native Spyder OS may not expose ADB." : "Select an authorized USB device."
    }
    var canSend: Bool { !busy && adb != nil && package != nil && devices.contains { $0.id == serial && $0.state == "device" } }
    func send() async {
        guard canSend, let adb, let package else { return }; busy = true; defer { busy = false }
        // Explicitly target selected serial and an inert unique file in Downloads. Never shell, flash or reboot.
        let remote = "/sdcard/Download/spyder-review-\(UUID().uuidString.lowercased()).spu"
        let result = await execute(adb, ["-s", serial, "push", package.path, remote])
        message = result.status == 0 ? "Transferred only: \(remote)\nNo installation, reboot or signature verification performed." : "Transfer failed: \(result.text)"
    }
}
struct ConnectView: View {
    @StateObject private var model = ConnectModel()
    @State private var confirm = false
    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            HStack { Image(systemName: "cable.connector").font(.largeTitle); VStack(alignment: .leading) { Text("Spyder Connect").font(.largeTitle.bold()); Text("USB review transport · No flashing").foregroundStyle(.secondary) }; Spacer() }
            GroupBox("Connection") { VStack(alignment: .leading, spacing: 10) { HStack { Text(model.adb?.path ?? "ADB not selected").lineLimit(1); Spacer(); Button("Choose ADB") { model.chooseADB() }.disabled(model.busy); Button("Refresh") { Task { await model.refresh() } }.disabled(model.adb == nil || model.busy) }; Picker("USB device", selection: $model.serial) { Text("None").tag(""); ForEach(model.devices) { d in Text("\(d.id) · \(d.state)").tag(d.id) } }.disabled(model.busy) } }
            GroupBox("Update package") { VStack(spacing: 10) { Image(systemName: "shippingbox").font(.system(size: 42)); Text(model.package?.lastPathComponent ?? "Drop or choose a .spu review package"); Button("Choose package") { model.choosePackage() }.disabled(model.busy) }.frame(maxWidth: .infinity).padding(18).onDrop(of: [.fileURL], isTargeted: nil) { providers in guard let p = providers.first else { return false }; _ = p.loadObject(ofClass: NSURL.self) { object, _ in if let url = object as? URL { Task { @MainActor in if !model.busy { model.accept(url) } } } }; return true } }
            Text(model.message).font(.callout).textSelection(.enabled)
            Spacer(minLength: 0)
            HStack { if model.busy { ProgressView().controlSize(.small) }; Spacer(); Button("Transfer via USB") { confirm = true }.buttonStyle(.borderedProminent).disabled(!model.canSend) }
        }.padding(26).frame(minWidth: 550, minHeight: 440)
        .confirmationDialog("Transfer review package only?", isPresented: $confirm, titleVisibility: .visible) { Button("Transfer") { Task { await model.send() } }; Button("Cancel", role: .cancel) {} } message: { Text("This copies a file to Downloads. It does not install Spyder OS.") }
    }
}
@main struct SpyderConnectApp: App { var body: some Scene { WindowGroup { ConnectView() } } }
