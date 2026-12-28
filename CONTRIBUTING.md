# Contributing to Dictate

Thanks for helping make Dictate better. Bug reports, ideas and pull requests are all welcome.

## Reporting a bug

Open a [bug report](https://github.com/kirancreed/Dictate/issues/new?template=bug_report.md) and include:

- your Windows version, and your PC's memory (RAM);
- what you did, what you expected, and what happened instead;
- the app you were typing in, if it matters;
- the output of `dictate.bat` if you can (quit Dictate from the tray, double-click `dictate.bat`,
  reproduce the problem, and copy the text from the window).

Please remove anything private from the output before you post it.

## Suggesting a feature

Open a [feature request](https://github.com/kirancreed/Dictate/issues/new?template=feature_request.md).
Describe the problem you want solved, not only the solution. Dictate aims to stay simple, free and
offline, so features that need an account, a paid service or the internet are unlikely to be added.

## Working on the code

Dictate is a Python app for Windows 10 and 11.

1. Fork the repository and clone your fork.
2. Run `install.bat` once. It creates `.venv` and downloads the models.
3. Run `dictate.bat` to start Dictate with a window that shows what it's doing.

Where things are:

| Path | What it is |
| --- | --- |
| `dictate/app.py` | Main loop: hotkey, record, transcribe, clean up, type |
| `dictate/smart.py` | AI clean-up and Command Mode (Ollama) |
| `dictate/recorder.py`, `live.py` | Recording, microphone choice, live transcription |
| `dictate/engines/` | Speech engines |
| `dictate/settings_window.py`, `welcome.py`, `indicator.py`, `ui/` | Settings, welcome, pill and shared UI |
| `dictate/output.py` | Text box detection, typing and selection |
| `install.bat`, `uninstall.bat`, `setup/` | Installer and uninstaller |

Guidelines:

- Keep it free and offline. No paid services, accounts or API keys.
- Keep the interface minimal. New options should be rare; prefer a good default.
- Use plain, professional wording in anything the user sees.
- Test on Windows before opening a pull request, and say in the pull request what you tested.
- Keep each pull request focused on one change.

## License

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
