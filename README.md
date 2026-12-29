<p align="center">
  <img src="docs/images/logo.png" width="96" alt="Dictate logo">
</p>

<h1 align="center">Dictate: free offline voice typing for Windows</h1>

<p align="center">
  <b>AI dictation and speech to text that runs entirely on your PC.</b><br>
  Hold a shortcut, speak, let go. Your words appear wherever your cursor is.
</p>

<p align="center">
  <a href="https://github.com/kirancreed/Dictate/stargazers"><img src="https://img.shields.io/github/stars/kirancreed/Dictate?style=social" alt="Stars"></a>
  <a href="https://github.com/kirancreed/Dictate/forks"><img src="https://img.shields.io/github/forks/kirancreed/Dictate?style=social" alt="Forks"></a>
  <a href="https://github.com/kirancreed/Dictate/watchers"><img src="https://img.shields.io/github/watchers/kirancreed/Dictate?style=social" alt="Watchers"></a>
  <a href="https://github.com/kirancreed/Dictate/releases"><img src="https://img.shields.io/github/downloads/kirancreed/Dictate/total?label=downloads&color=0a7bbb" alt="Downloads"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/kirancreed/Dictate?color=d4a017" alt="License: MIT"></a>
  <a href="https://github.com/kirancreed/Dictate/commits/main"><img src="https://img.shields.io/github/last-commit/kirancreed/Dictate?color=4c9a2a" alt="Last commit"></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D4" alt="Windows 10 and 11">
</p>

<p align="center">
  <a href="https://github.com/kirancreed/Dictate/releases/latest">Download</a> ·
  <a href="docs/USER_GUIDE.md">User guide</a> ·
  <a href="#faq">FAQ</a> ·
  <a href="CHANGELOG.md">What's new</a>
</p>

<p align="center">
  <img src="docs/images/welcome-type.png" width="600" alt="Dictate typing your words">
</p>

---

Dictate is a free, open-source **voice typing app for Windows 10 and 11**. It turns your speech into
text in any app, cleans it up with a local AI model, and works **offline**, with no account, no
subscription and no API key. Use it for voice-to-text in Word, Outlook, Gmail, WhatsApp, Teams, Slack,
your browser or any other text box.

## Why Dictate

- **Works in any app.** Word, Outlook, WhatsApp, your browser, Notepad: if you can type there, you can dictate there.
- **Clean text, not a raw transcript.** A built-in AI removes "um" and repeats, applies changes of mind ("at 5, actually 6pm" becomes "at 6pm"), adds punctuation and turns spoken lists into numbered lists.
- **Command Mode.** Select text, hold your shortcut and say "make this formal", "shorten this" or "translate to Hindi". The selection is rewritten in place.
- **Private and offline.** Speech recognition and the AI both run on your own PC. Your voice and your text never leave it.
- **Completely free.** No account, no subscription, no API key.

## Features of the voice typing app

| | |
| --- | --- |
| **Push to talk** | Hold **Ctrl + Win**, speak, let go. The text is typed at your cursor. |
| **Hands-free** | Double-tap the shortcut and speak as long as you like. Tap once to finish. |
| **AI clean-up** | Fillers, stutters, changes of mind, punctuation, paragraphs and lists, every time. |
| **Numbers done right** | Phone numbers, money, times, dates, percentages and units are written with digits: 1234567890, ₹500, 5:30 PM. |
| **Emails, links and punctuation** | Say "name at example dot com", "comma", "new line", "hashtag" or "S A M P L E" and get name@example.com, a comma, a line break, # and SAMPLE. |
| **Fits the app** | Casual in chat apps, complete sentences in email and documents, no capitals or full stops added in code editors and terminals. |
| **Fits the sentence** | No stray capital letter or double space when you dictate into the middle of a sentence. |
| **Command Mode** | Change selected text by saying what you want: tone, length, grammar, format or language. |
| **Smart microphone** | Follows your Windows microphone and switches to a headset as soon as you connect one. |
| **Media pause** | Music and videos pause while you speak and resume after. |
| **Sleep-safe** | If the PC sleeps, locks or the lid closes mid-sentence, nothing half-finished is typed. |
| **Hidden words** | Swear words, and any words you choose, are typed as `****`. |

<p align="center">
  <img src="docs/images/pill.png" width="300" alt="The Dictate pill: listening, hands-free and writing">
</p>

## System requirements

| | Minimum | Recommended |
| --- | --- | --- |
| Windows | Windows 10 (64-bit) | Windows 11 |
| Memory (RAM) | 8 GB | 16 GB or more |
| Free disk space | 15 GB | 20 GB |
| Processor | Any 64-bit processor from the last 5 years | 8 threads or more |
| Microphone | Built-in laptop microphone | A headset |
| Internet | Only during installation | |

No graphics card is needed. Python is installed for you if it's missing.

## Install

1. Go to [**Releases**](https://github.com/kirancreed/Dictate/releases/latest) and download **`Dictate-1.0.3.zip`**.
2. Unzip it to a folder you'll keep, for example `Documents\Dictate`.
3. Double-click **`install.bat`**. If Windows asks whether to run it, select **More info > Run anyway**.

   Or run it from Command Prompt: open **cmd**, go to the folder and run `install.bat`:

   ```
   cd %USERPROFILE%\Documents\Dictate
   install.bat
   ```

The installer shows each step in one window:

```
[1/7] Using Python 3.13
[2/7] Creating Dictate's Python environment (.venv)...
[3/7] Installing components (this takes a few minutes the first time)...
[4/7] Created config.toml with the default settings.
[5/7] Downloading the speech model (about 630 MB, one time)...
[6/7] Setting up AI clean-up (Ollama and the Gemma 4 model, one time)...
[7/7] Adding Dictate to the Start menu and desktop...

 Setup complete.
```

The downloads take a while the first time. If one fails, the installer tries again by itself.
When it's done, Dictate starts and a short welcome shows you how it works, using your own voice.

<p align="center">
  <img src="docs/images/welcome-intro.png" width="32%" alt="Welcome">
  <img src="docs/images/welcome-type.png" width="32%" alt="Try it">
  <img src="docs/images/welcome-finish.png" width="32%" alt="You're all set">
</p>

## How to use voice typing

| You do | What happens |
| --- | --- |
| **Hold** Ctrl + Win and speak | Dictate listens while you hold. Let go, and the text is typed. |
| **Double-tap** Ctrl + Win | Hands-free: speak freely. Tap once, or select the tick on the pill, to finish. The cross cancels. |
| Select text, then hold and say what to do | **Command Mode**: "make this formal", "fix the grammar", "make this a bullet list"... |
| Say nothing | Nothing is typed. |

Dictate lives in the system tray near the clock (select **^** if it's hidden). Right-click the icon
for **Start dictating**, **Settings**, **Restart Dictate** and **Quit Dictate**. Its colour shows what
it's doing: white when ready, red while listening, blue while writing.

The full walkthrough is in the [**User guide**](docs/USER_GUIDE.md).

## Settings

Everything you need is on one page, and every change applies at once.

<p align="center">
  <img src="docs/images/settings.png" width="560" alt="Dictate Settings">
</p>

- **Shortcuts:** change the push-to-talk keys and add an optional hands-free shortcut.
- **Microphone:** automatic, or pick one. **Test** shows your level and the words it hears.
- **Words:** mask profanity, and your own hidden words.
- **System:** start Dictate when you sign in to Windows.

Advanced options are in `config.toml` in the Dictate folder. See [Configuration](docs/USER_GUIDE.md#configuration).

## Privacy: offline speech recognition

- Your voice is turned into text **on your PC** by the speech model. Audio is never saved or sent anywhere.
- AI clean-up and Command Mode run **on your PC** through [Ollama](https://ollama.com).
- Dictate has no account, no analytics and no telemetry. It keeps no log file.
- Dictated text is kept out of Windows clipboard history. In a password box, the AI never sees what you say and nothing is kept.
- The internet is used only to download the components and models during installation.

## FAQ

**Is it really free?**
Yes. Dictate, the speech model, Ollama and the AI model are all free. There is no paid plan.

**Does it work offline?**
Yes, after installation. You can turn off Wi-Fi and keep dictating.

**Which languages does it understand?**
English and 24 European languages, detected automatically. For Hindi and other Indian languages,
see [Speech models](docs/USER_GUIDE.md#speech-models-speech-recognition).

**Why does the installer need 15 GB?**
The AI model that cleans up your text is several GB, and Ollama and the speech model need space too.

**The text appears a little after I let go. Is that normal?**
Yes. The speech model and the AI run on your processor, which takes a moment. The first
dictation after starting Dictate is the slowest while the AI loads.

**It typed the text in a popup instead of my app.**
That happens when no text box has the cursor. The text is already copied: press Ctrl + V.
More fixes are in [Troubleshooting](docs/USER_GUIDE.md#troubleshooting-voice-typing).

**Can I dictate emails, punctuation and symbols?**
Yes. Say "name at example dot com", "comma", "question mark", "new paragraph" or "hashtag launch".
The full list is in the [User guide](docs/USER_GUIDE.md#emails-punctuation-and-symbols).

**Can I change the shortcut?**
Yes: Settings > Shortcuts > Change.

## Contributing

Bug reports and ideas are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and use the
[issue templates](https://github.com/kirancreed/Dictate/issues/new/choose).

## Acknowledgements

Dictate is built on free, open projects, each under its own license:
[NVIDIA Parakeet](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) (speech model, through
[onnx-asr](https://github.com/istupakov/onnx-asr)),
[faster-whisper](https://github.com/SYSTRAN/faster-whisper),
[Ollama](https://ollama.com) and Google's [Gemma](https://ai.google.dev/gemma) (AI clean-up),
[pynput](https://github.com/moses-palmer/pynput),
[sounddevice](https://github.com/spatialaudio/python-sounddevice),
[pystray](https://github.com/moses-palmer/pystray) and [Pillow](https://python-pillow.org).

## License

Dictate is released under the [MIT License](LICENSE).

## Author

Created and maintained by [kirancreed](https://github.com/kirancreed).
