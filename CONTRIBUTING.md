# Help build TerpPilot

**Most useful right now**

- **Scores from local models.** [docs/LOCAL.md](docs/LOCAL.md#add-your-model-to-the-table) shows the two commands. A bad score is as useful as a good one.
- **Reports from other PCs.** It was built on one. Say what worked and what did not, and paste what `.venv\Scripts\python src\doctor.py --report` says into an [issue](https://github.com/OnlyTerp/TerpPilot/issues/new/choose).
- **Short commands you say differently.** Add your words to [lab/commands_test.py](lab/commands_test.py), and open a pull request even if you cannot make them pass.
- **The guides.** If a sentence in [docs/](docs) is wrong or did not help you, change it. `python lab\docs_test.py` checks the links, and that the short commands in there really are short commands.
- **Add-ons.** [kit/GUIDE.md](kit/GUIDE.md) takes you, or your coding agent, from an idea to a tested one.

**Before a pull request**

You need Windows and a clone of the repository. `.venv` comes from `install.cmd`; without an installation, `python -m venv .venv` with Python 3.11 or newer is enough for these two lines:

```powershell
.venv\Scripts\python -m pip install -r lab\requirements.txt
.venv\Scripts\python lab\check.py
```

GitHub runs it too, on Python 3.11 and 3.13, and there it took 9 to 14 minutes (10 runs on 25 December 2026). It reads every file for real mistakes and private paths, and runs the tests that need no model. It opens nothing, plays nothing and leaves your settings alone. `lab\check.py quick` only reads, and `lab\check.py rules parts` runs only those two tests: the name is the file's, without `_test.py`. A new `lab\..._test.py` goes on one of the two lists in `lab\check.py`: `TESTS` if it can run there, or `ELSEWHERE`, with what it needs, if it opens a window or needs a speech model.

On Linux, `check.py` itself does not run. `python3 lab/commands_test.py` and `python3 lab/docs_test.py` do, and need no packages: enough for a short command or a guide. The Mac version has [its own tests](mac/README.md).

GitHub also opens File Explorer and practice windows for every pull request, and Paint if you changed how it draws there.

For changes to how it works in windows, also run `.venv\Scripts\python lab\aside.py lab\quick.py`, and `.venv\Scripts\python lab\aside.py lab\flow_test.py` if it is about typing. They use an invisible desktop. `.venv\Scripts\python lab\hidden.py` lists most of the tests that open windows; on GitHub, Actions, "windows on a hidden desktop" runs them on machines of its own.

- One thing per pull request, with a sentence on what was wrong or missing.
- What needs the user's yes is decided by code. A change there needs a test in `lab/voice/rules.py`, and will be looked at slowly.
- A number in the guides is one that somebody measured, with how often. Scores stand in `README.md` and [docs/MODELS.md](docs/MODELS.md), and nowhere else. In the README each one stands beside the file in `results` it was counted from, and `lab/docs_test.py` counts again.
- If a user would notice it, it gets a line at the top of [CHANGELOG.md](CHANGELOG.md), with something to say to try it. If the number at the top is out already, put the next one there and into `VERSION`. Releases are made by the owner, with `lab\release.py`.
- No keys, no real names, no recordings, nothing from `data/`.
- Written with an AI? Fine. Read it first, and say so.
