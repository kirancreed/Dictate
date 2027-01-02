# Changelog

All notable changes to Dictate are listed here.
This project follows [Semantic Versioning](https://semver.org).

## [1.0.4] - 2027-01-02

### Fixed
- Dictating into Command Prompt, PowerShell, Windows Terminal and code editors such as VS Code, Cursor and
  Antigravity showed the copy popup instead of typing. These apps don't always tell Windows where the
  cursor is, so Dictate now types into them directly. The same goes for Word, Outlook, Teams and other
  known desktop apps.
- In a terminal, "new line" no longer runs the command before you check it, and Command Mode is off
  (what you say is typed as a command).

## [1.0.3] - 2026-12-29

### Added
- Emails and links by voice: "name at example dot com" -> name@example.com, "example dot com slash docs" -> example.com/docs, "report dot pdf" -> report.pdf.
- Spoken punctuation: comma, full stop, question mark, exclamation mark, colon, semicolon, new line, new paragraph, brackets and quotes.
- Symbols: hashtag, at the rate (@), ampersand, slash, underscore, hyphen.
- Spelled letters and codes: "S A M P L E" -> SAMPLE, "A B one two three" -> AB123.
- Short forms and names in the right case: AI, API, PDF, UPI, KYC, iPhone, GitHub, WhatsApp and more.
- Code editors and terminals: no capital or full stop added, "camel case", "snake case", "pascal case", "kebab case" and "constant case", and spoken symbols such as "equals", "dot" and "dash dash".
- Changes of mind work without the AI: "Tuesday, no wait, Wednesday" -> Wednesday, and "scratch that" removes the sentence before it.

### Changed
- Text fits where the cursor is: no capital letter in the middle of a sentence, a space before the text when it is needed, and no extra space or full stop before text that follows.
- Password boxes get exactly what you said: no AI, no capital or full stop, never kept on the clipboard, and the text isn't printed in the console.
- A lone code (an OTP or PIN) is typed with no full stop or space after it.
- Dictated text no longer shows up in Windows' clipboard history (Win+V).
- Long dictations are cleaned up a few hundred words at a time, so nothing is cut off.
- A cough, a sound or "mm-hmm" on its own types nothing.
- The microphone test in Settings masks swear words and your hidden words, like everywhere else.

## [1.0.2] - 2026-12-29

### Added
- Numbers are written the way people write them, on every PC and without the AI:
  counting with commas (1, 2, 3), phone numbers, OTPs, PINs and IDs as one string (1234567890),
  money (₹500, $10.50), percent (50%), times (5:30 PM), dates (March 3), years (2026), units (5 kg),
  ordinals (21st), decimals and versions (3.5, 1.0.1), ranges and simple maths.
  One to nine stay words in a normal sentence ("two options"), and phrases such as "one of them" are left alone.

### Fixed
- Repeated digits in a phone number or code ("seven seven eight") were treated as an accidental repeat and one was dropped.
- The AI clean-up keeps numbers exactly as written, and an AI answer that changes a phone number or code is not used.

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

[1.0.4]: https://github.com/kirancreed/Dictate/releases/tag/v1.0.4
[1.0.3]: https://github.com/kirancreed/Dictate/releases/tag/v1.0.3
[1.0.2]: https://github.com/kirancreed/Dictate/releases/tag/v1.0.2
[1.0.1]: https://github.com/kirancreed/Dictate/releases/tag/v1.0.1
[1.0.0]: https://github.com/kirancreed/Dictate/releases/tag/v1.0.0
