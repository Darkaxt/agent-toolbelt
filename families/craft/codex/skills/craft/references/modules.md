# Study modules

**Open source**: read the source with normal repository tools (the orchestrator clones it into `D:/Temp/craft/<job>/ref`,
which lives until study and checks end); no REA.
**Deep**: the reference is shipped; use REA through the Coordinator gate (`gate run --tool rea`, per the
reverse-engineer-anything skill and `E:/Tools/REA/STORAGE.md`). Static study needs no extra permission.

| Target kind | Open source | Deep (REA via gate) |
| --- | --- | --- |
| Native PE/ELF/Mach-O | source read | `open_binary` + Ghidra; PE imports/resources/certificates, hardening |
| .NET | source read | `inspect_managed_artifact`; NativeAOT via Ghidra |
| Java, Maven, Gradle | source read | archive inventory, `inspect_maven_gradle_metadata` |
| Android | source read | `inspect_android_package`, `inspect_apk_signature` |
| Apple | source read | `open_bundle_resources`, Mach-O tools |
| Electron / JavaScript | source read | `analyze_javascript_application`, `inspect_electron_fuses` |
| Website | Claude in Chrome reading | REA browser capture; HAR/SAZ via `inspect_web_network_capture` |
| Firmware | source read | `inspect_artifact` (UEFI, ESP32); firmware extraction where the host supports it |
| Packet capture | n/a | `inspect_pcap_capture`, `inspect_packet_capture` |
| Database | schema read | `inspect_sqlite_database` on a quiescent copy |
| Game files (Unity/Unreal/Godot) | source read | `inspect_il2cpp_metadata`, native routes |
| Two versions compared | `git diff` between tags | `compare_functions`, JavaScript version comparison |

If a route needs a host tool this machine lacks (for example Linux-only TShark or sigrok routes), record an Unknown
with the blocker; do not improvise another tool.

## Running the reference

Runtime observation (launching the reference, capturing its traffic or UI) happens only when the job brief allows
it, and only in a disposable Windows Sandbox guest (windows-sandbox-gate) or the Android emulator
(android-emulator-gate). Never on the host desktop or a physical device. Websites are read in Claude in Chrome as
any visitor would.
