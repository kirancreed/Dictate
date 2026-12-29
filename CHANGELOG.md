# Changelog

All notable changes to Dictate are listed here.
This project follows [Semantic Versioning](https://semver.org).

## [1.0.1] - 2026-12-29

### Fixed
- The copy popup's "Copied" button showed an empty box instead of a check mark. The check mark is now drawn properly, and the Edit box's button simply says "Copied".
- Settings switches showed square corners around the knob. The switch is now drawn as one smooth shape.
- The welcome tutorial's step ticks now use a font that always has the check mark.
- Dictating while one of Dictate's own windows is in front (such as the welcome's last screen)
  now shows the copy popup instead of typing into Dictate itself, which could make the window stop responding.
- When run from `dictate.bat`, clicking in the CMD window no longer pauses Dictate.

## [1.0.0] - 2026-12-28

First public release.

### Dictation
- Push to talk: hold Ctrl + Win, speak, let go, and the text is typed at your cursor in any app.
- Hands-free mode: double-tap the shortcut, speak for as long as you like, tap once to finish.
- Optional dedicated hands-free shortcut.
- Offline speech recognition with NVIDIA Parakeet v3; long dictations are transcribed while you talk.
- Automatic language detection.
- Copy popup with Copy again and Edit when no text box is selected.

### AI
- AI clean-up on every dictation, on your PC, with Ollama and Gemma 4 E4B: fillers, changes of
  mind, punctuation, paragraphs and numbered lists.
- Tone that fits the app: chat, email, documents and code.
- Command Mode: select text and say "make this formal", "shorten this", "translate to Hindi" and more.

### App
- One-page Settings: shortcuts, microphone with a live test, profanity masking, hidden words, launch at startup.
- Interactive welcome tutorial using your own voice.
- Tray icon with Start dictating, Settings, Restart Dictate and Quit Dictate; its colour shows the state.
- Status pill with live waveform, hands-free controls and clear messages.
- Automatic microphone selection, including headsets and Bluetooth earbuds.
- Music and videos pause while you dictate.
- Sleep, lock and lid close discard an unfinished dictation safely.
- One-click installer and uninstaller; listed in Windows Installed apps.

[1.0.1]: https://github.com/kirancreed/Dictate/releases/tag/v1.0.1
[1.0.0]: https://github.com/kirancreed/Dictate/releases/tag/v1.0.0
