# Dictate user guide: voice typing and dictation on Windows

Version 1.0.3

- [Install](#install)
- [Your first dictation](#your-first-dictation)
- [Dictating (voice to text)](#dictating-voice-to-text)
- [Hands-free mode (continuous dictation)](#hands-free-mode-continuous-dictation)
- [AI clean-up (local AI, offline)](#ai-clean-up-local-ai-offline)
- [Numbers](#numbers)
- [Emails, punctuation and symbols](#emails-punctuation-and-symbols)
- [Command Mode (edit text by voice)](#command-mode-edit-text-by-voice)
- [The pill](#the-pill)
- [When no text box is selected](#when-no-text-box-is-selected)
- [The tray icon](#the-tray-icon)
- [Settings](#settings)
- [Microphones and headsets](#microphones-and-headsets)
- [Music and videos](#music-and-videos)
- [Sleep, lock and closing the lid](#sleep-lock-and-closing-the-lid)
- [Configuration](#configuration)
- [Speech models (speech recognition)](#speech-models-speech-recognition)
- [Troubleshooting voice typing](#troubleshooting-voice-typing)
- [Uninstall](#uninstall)

---

## Install

1. Download **`Dictate-1.0.3.zip`** from the [Releases page](https://github.com/kirancreed/Dictate/releases/latest).
2. Unzip it to a folder you'll keep, for example `Documents\Dictate`. Dictate runs from this folder,
   so don't delete it.
3. Double-click **`install.bat`**. If Windows SmartScreen appears, select **More info > Run anyway**.

The installer runs seven steps in one window:

| Step | What it does |
| --- | --- |
| 1 | Finds Python 3.11 to 3.14. If none is installed, it installs Python 3.13 for you. |
| 2 | Creates a private Python environment (`.venv`) inside the Dictate folder. |
| 3 | Installs the components Dictate needs. |
| 4 | Creates `config.toml` with the default settings, or keeps yours. |
| 5 | Downloads the speech model (about 630 MB). |
| 6 | Installs Ollama and downloads the AI clean-up model, Gemma 4 E4B. This is the largest download. |
| 7 | Adds Dictate to the Start menu, the desktop and **Installed apps**, and asks whether to start Dictate with Windows. |

If a download fails, the installer retries by itself. If a step can't finish, it says in one
sentence what to do, and you can run `install.bat` again at any time. It keeps your settings.

When it shows **Setup complete.**, Dictate starts. No administrator rights are needed.

## Your first dictation

The first time Dictate starts, a short welcome walks you through it with your own voice:

1. **Press:** hold **Ctrl + Win**. The keys light up as you press them.
2. **Speak:** say something. The wave follows your voice.
3. **Type:** let go and watch your words appear.

It ends by showing where to find Dictate: in the **^** hidden-icons area of the taskbar, and on
the desktop.

<p align="center"><img src="images/welcome-type.png" width="520" alt="Welcome: watch it type"></p>

## Dictating (voice to text)

1. Click where you want the text to go, in any app.
2. **Hold Ctrl + Win** and speak.
3. **Let go.** The text is typed at your cursor.

- A quick tap on its own is ignored, so accidental presses do nothing.
- If you don't say anything, nothing is typed.
- A soft tone plays when listening starts and stops.
- Dictate detects the language you speak by itself.
- Text is inserted by pasting, and your clipboard is put back straight after.

**Long dictations** are turned into text in parts while you talk, so even after a minute of speech
the text appears soon after you stop.

## Hands-free mode (continuous dictation)

For longer dictation without holding keys:

- **Double-tap Ctrl + Win** to start.
- Speak for as long as you like. There's no time limit.
- **Tap Ctrl + Win once**, or select the **tick** on the pill, to finish and type.
- Select the **cross** to cancel. Nothing is typed.

You can also add a dedicated hands-free shortcut, such as Ctrl + Win + Space, in
**Settings > Shortcuts > Change**.

## AI clean-up (local AI, offline)

Every dictation is tidied by an AI model on your own PC before it's typed. It:

- removes fillers and stutters ("um", "uh", repeated words, false starts);
- applies changes of mind: "let's meet at 5, actually 6pm" becomes "Let's meet at 6pm.";
- fixes punctuation, and starts a new paragraph when you move to a new topic;
- turns spoken lists ("first..., second..., third...") into a numbered list;
- fits the app you're typing in: casual in chat apps such as WhatsApp, complete sentences in
  email and documents, and almost no changes in code editors and terminals.

It uses [Ollama](https://ollama.com), a free app that runs AI models offline, with Google's
Gemma 4 E4B model. Both are installed by `install.bat`.

- The model stays loaded while Dictate runs, so results are quick. It uses a few GB of memory and
  is released when you quit Dictate.
- The first dictation after Dictate starts can take longer while the model loads.
- If Ollama isn't running, Dictate starts it. If the AI isn't available or takes too long,
  Dictate types your words without AI clean-up, so you never lose what you said.

## Numbers

Say numbers naturally. Dictate writes them the way people write them, even without the AI:

| You say | Dictate types |
| --- | --- |
| one two three four five | 1, 2, 3, 4, 5 |
| my number is nine eight four one two three four five six seven | my number is 9841234567 |
| the OTP is four five two eight one nine / PIN one two three four | the OTP is 452819 / PIN 1234 |
| five hundred rupees / ten dollars fifty / one lakh rupees | ₹500 / $10.50 / ₹100,000 |
| fifty percent | 50% |
| meet at five thirty pm / at six thirty | meet at 5:30 PM / at 6:30 |
| march third / on the fifth of june / twenty twenty six | March 3 / on 5 June / 2026 |
| twenty five students / fifteen hundred | 25 students / 1,500 |
| ten minutes / two hours | 10 minutes / 2 hours |
| five kilograms / thirty degrees celsius / eight GB | 5 kg / 30°C / 8 GB |
| the twenty first floor | the 21st floor |
| three point five / version one point two | 3.5 / version 1.2 |
| two plus two equals four | 2 + 2 = 4 |

- One to nine stay words in a normal sentence: "I have two options".
- Phone numbers, OTPs, PINs and IDs are written as one string, with no commas, spaces or hyphens.
- Phrases stay as words: "one of them", "no one", "at once", "first of all", "a hundred times better".
- A number that starts a sentence stays a word: "Twenty people came."

## Emails, punctuation and symbols

| You say | Dictate types |
| --- | --- |
| kiran at gmail dot com | kiran@gmail.com |
| github dot com slash kirancreed | github.com/kirancreed |
| report dot pdf | report.pdf |
| hello comma how are you question mark | Hello, how are you? |
| thanks full stop see you tomorrow | Thanks. See you tomorrow. |
| new line / new paragraph | a line break / a blank line |
| open bracket optional close bracket | (optional) |
| he said quote I will be there unquote | He said "I will be there" |
| hashtag launch / at the rate kiran | #launch / @kiran |
| salt ampersand pepper / and slash or | salt & pepper / and/or |
| K I R A N / A B one two three | KIRAN / AB123 |
| Tuesday, no wait, Wednesday | Wednesday |
| send it today, scratch that, send it tomorrow | Send it tomorrow. |

In code editors and terminals, Dictate adds no capital letter or full stop, and understands
"camel case user name" (userName), "snake case" (user_name), "pascal case" (UserName),
"kebab case" (user-name), "constant case" (USER_NAME), "equals", "dot" and "dash dash".

In a password box, Dictate types exactly what you said: the AI never sees it, it isn't kept on the
clipboard, and it isn't shown in the console.

## Command Mode (edit text by voice)

Change text you've already written by saying what you want.

1. **Select** the text.
2. **Hold Ctrl + Win** and say what to do.
3. **Let go.** The selection is replaced with the new version.

Things you can say:

| Kind | Examples |
| --- | --- |
| Tone | "make this formal", "make it friendly", "make it more polite" |
| Length | "shorten this", "make it one line", "expand this a bit" |
| Fixes | "fix the grammar", "fix the spelling" |
| Format | "make this a bullet list", "turn this into an email", "add a heading" |
| Language | "translate to Hindi", "translate to French" |

- With nothing selected, Dictate types what you say as usual. There's no extra shortcut.
- It only changes the text you selected. It can't open apps, send messages or search the web.
- If the AI can't do it, your text is left exactly as it was and the pill says so.
- Up to about 1,200 words can be changed at once.
- In terminals, code editors and Excel, Command Mode works only where Windows reports the
  selected text.

## The pill

A small pill at the bottom centre of the screen shows what Dictate is doing. It never takes the
keyboard focus, and clicks pass through it except on the hands-free buttons.

<p align="center"><img src="images/pill.png" width="276" alt="The pill: listening, hands-free and writing"></p>

| Pill | Meaning |
| --- | --- |
| Red dot, live waveform and timer | Listening. The bars follow your voice. |
| Cross, live waveform and tick | Hands-free. Tick finishes and types, cross cancels. |
| Three glowing dots | Writing your text. It fades out once the text is in. |
| Waveform goes flat and fades | No speech was heard, so nothing is typed. |
| Microphone with an amber slash | No microphone detected, access is off, or it's in use. |
| Red **!** with a message | Something went wrong, explained in plain words. |

## When no text box is selected

If the cursor isn't in a text box, the text is copied to the clipboard and a small popup shows it
for 8 seconds (hover over it to keep it open).

- **Copy again** copies it once more.
- **Edit** opens it in a box to fix, then **Copy** (or Ctrl + Enter).

## The tray icon

Dictate runs in the background with an icon near the clock. If you don't see it, select **^**.

- **Left-click** starts or stops a dictation.
- **Right-click** for **Start dictating**, **Settings**, **Restart Dictate** and **Quit Dictate**.

Its colour shows the state: white when ready (black on a light taskbar), red while listening and
blue while writing.

## Settings

Open Settings from the tray menu, or by starting Dictate again while it's running. Every change
applies immediately. There is no Save button. Each group has a **Learn more** link.

<p align="center"><img src="images/settings.png" width="520" alt="Settings"></p>

**Shortcuts.** Select **Change** to set the push-to-talk keys (select the pencil, then press the
new keys), add or remove a hands-free shortcut, or **Reset to default**. Dictate warns you about
keys that Windows already uses.

<p align="center"><img src="images/settings-shortcuts.png" width="440" alt="Shortcuts dialog"></p>

**Microphone.** Choose **Automatic (recommended)** or a specific microphone. **Test** shows a live
level bar and writes out the words it hears.

<p align="center"><img src="images/settings-microphone-test.png" width="420" alt="Microphone test"></p>

**Words.** **Mask profanity** types swear words as `****`. **Hidden words > Edit** lets you add
your own words or names to hide.

**System.** **Launch at startup** starts Dictate when you sign in to Windows.

## Microphones and headsets

With **Automatic**, Dictate uses the microphone Windows is set to and checks again every time you
start recording.

- Connect a headset or Bluetooth earbuds and the next dictation uses them, even if Windows didn't
  switch. Disconnect them and Dictate goes back to the Windows microphone.
- When the microphone changes, the pill shows its name for a moment.
- If the Windows microphone gives no sound (muted, blocked or disconnected), Dictate tries your
  other microphones after about 1.5 seconds and switches to one that hears you. Say your first
  words again when the pill shows the new name.

## Music and videos

When you start dictating, Dictate pauses whatever is playing through Windows media controls, such
as Spotify, YouTube in your browser, or Media Player. Apps that can't be paused that way are muted
instead. When you stop, exactly those are resumed or unmuted.

## Sleep, lock and closing the lid

If the PC sleeps, locks (Win + L) or the lid closes while you're dictating, Dictate stops and
discards what you were saying: nothing is typed and nothing pops up. When you come back, it finds
your microphone again and is ready for a fresh start.

## Configuration

Advanced options are in `config.toml` in the Dictate folder. Open it in Notepad, change a value,
save, then select **Restart Dictate** in the tray menu. Each setting is explained in the file.

| Setting | Values | Default |
| --- | --- | --- |
| `hotkey` | Keys joined by `+`: ctrl, alt, shift, win, space, f1 to f12, a to z, 0 to 9 | `ctrl+win` |
| `handsfree_hotkey` | An extra hands-free shortcut, for example `ctrl+win+space` | `""` (none) |
| `mode` | `smart` (hold, or double-tap for hands-free), `toggle`, `hold` | `smart` |
| `microphone` | `auto`, or a number or part of a name from `--list-mics` | `auto` |
| `mic_fallback` | Switch away from a silent microphone | `true` |
| `output` | `auto`, `type` (always type), `popup` (always show the popup) | `auto` |
| `popup_seconds` | How long the popup stays | `8` |
| `keep_on_clipboard` | Also leave typed text on the clipboard | `false` |
| `hide_curse_words` | Type swear words as `****` | `true` |
| `hidden_words` | Your own list, for example `["project falcon"]` | `[]` |
| `pause_media` | Pause music and videos while you talk | `true` |
| `language` | `auto`, or a code such as `en` or `hi` to force one | `auto` |
| `model` | `auto`, `base`, `parakeet-v3`, `large-v3-turbo` | `auto` |
| `indicator_position` | Pill at the `bottom` or `top` of the screen | `bottom` |
| `pill_effects` | Smooth edges and shadow on the pill | `true` |

Every setting also works as a command-line flag, for example `dictate.bat --output popup`.

**Useful commands** (in a Command Prompt in the Dictate folder):

```cmd
dictate.bat                                   run with a window that shows each step and its timing
.venv\Scripts\python -m dictate --help        list every option
.venv\Scripts\python -m dictate --list-mics   list microphones
.venv\Scripts\python -m dictate --show-config show the settings in use
.venv\Scripts\python -m dictate --list-models show downloaded speech models and their sizes
```

## Speech models (speech recognition)

Dictate uses one speech model by default, **NVIDIA Parakeet v3** (about 630 MB). It's fast on any
laptop, adds punctuation, and understands English and 24 European languages.

Two other free models can be set with `model` in `config.toml`. They download on first use.

| Model | `model =` | Download | Best for |
| --- | --- | --- | --- |
| Parakeet v3 (default) | `parakeet-v3` | about 630 MB | Accurate and fast on any laptop |
| Whisper base | `base` | about 145 MB | Very small PCs; quickest, more mistakes, all languages |
| Whisper large-v3-turbo | `large-v3-turbo` | about 1.6 GB | Highest accuracy and all languages, including Hindi and other Indian languages. Fast with an NVIDIA graphics card. |

## Troubleshooting voice typing

**Nothing happens when I hold Ctrl + Win.**
Check that the Dictate icon is in the tray (select **^**). If it isn't, open Dictate from the Start
menu. Apps running as administrator can't receive text from a normal app; run Dictate the same way
or dictate into another app.

**"No microphone detected".**
Open Windows **Settings > Privacy & security > Microphone** and make sure microphone access and
**Let desktop apps access your microphone** are on. Then use **Settings > Microphone > Test** in
Dictate.

**The text appears in a popup instead of my app.**
The cursor wasn't in a text box Dictate could see. The text is already copied, so press Ctrl + V.
If it keeps happening in one app, set `output = "type"` in `config.toml`.

**The text isn't cleaned up.**
The AI wasn't ready, so Dictate typed your words as they were. Run `dictate.bat` to see what it's
doing. If Ollama or the model is missing, run `install.bat` again.

**The first dictation is slow.**
The AI model loads the first time. Later dictations are quicker. On PCs with 8 GB of memory,
closing other heavy apps helps.

**The shortcut clashes with another app.**
Change it in **Settings > Shortcuts > Change**.

**The installer stopped with an error.**
Read the one-line message it shows, fix what it says (often the internet connection or free disk
space), and run `install.bat` again. It continues where it left off.

**I want to see what Dictate is doing.**
Quit Dictate from the tray and double-click `dictate.bat`. A window shows each step, for example
`[text] speech 0.4s, AI 0.9s, 1.3s in all`. Dictate keeps no log file.

## Uninstall

Open **Settings > Apps > Installed apps** (or Control Panel > Programs), find **Dictate**, and
select **Uninstall**. You can also double-click `uninstall.bat` in the Dictate folder.

After one confirmation it closes Dictate and removes the app folder and settings, the shortcuts,
the startup entry, the speech model and the AI model. If Dictate's installer installed Ollama,
Ollama is removed too. If you already had Ollama, it's left in place.
