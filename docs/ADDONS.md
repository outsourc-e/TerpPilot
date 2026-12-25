# Add-ons that others wrote

How to look at one, get it, switch it on and get rid of it again, and what protects you while you do.

An add-on is a folder with a little Python in it that teaches TerpPilot something new, such as finding what you copied this morning. It runs inside TerpPilot, on your PC, under your Windows account. So the question is always the same: do you trust who wrote it?

Everything below is typed into a terminal in the TerpPilot folder. On Windows, write `.venv\Scripts\python` where it says `python`.

## Find one

There is no shop and no list that somebody checked. An add-on comes from a person: as a repository on GitHub, a zip or a folder. Those that come with TerpPilot are in `addons/`, and [three examples](../kit/GUIDE.md#three-to-learn-from) are in `kit/examples`.

```
python kit/share.py list
```

shows those you have, which are on, and what each may do.

## Read it first

```
python kit/share.py read https://github.com/OWNER/REPO
python kit/share.py read https://github.com/OWNER/REPO/tree/main/addons/NAME
python kit/share.py read https://example.com/NAME-1.0.zip
python kit/share.py read C:\Users\you\Downloads\NAME-1.0.zip
```

This changes nothing and runs nothing. It shows

- who says they wrote it, and which version it is. Anybody can write any name there
- what it may do, in plain words, and the first place in its code that uses each permission
- **what was not read.** Only its Python is. A program or script beside it is listed in capitals: look at it yourself, or leave the add-on alone
- from GitHub, the exact commit, with a link to read just that one there
- for a zip, its sha256. If the author told you that number somewhere else, compare the two

A permission is a wide thing. "Start programs and use Windows directly" can do nearly everything you can, also reach the internet, whether it asked for that or not.

## Get it

```
python kit/share.py get LINK
```

shows the same, asks, and puts it in `data/addons/NAME` when you type `yes`. **It stays off.** Getting one never switches it on.

What `read` calls WRONG is not taken, also not with `--yes`: code that does more than its list says, names that would land outside the folder, links, archives inside the zip, a zip that swells up, the name of a part TerpPilot has already.

A download has to begin with `https://`, and so does every address it leads on to. Addresses on your PC or in your own network are never asked.

## Switch it on and off

In TerpPilot's settings, under **Add-ons**. It says once more what the add-on may do, and asks you to confirm. The same switch turns it off. Only you should press it, never an AI agent for you.

## Update it

`get` the new version the same way. It shows both versions, which files differ, whether it wants to do more than before, and whether somebody else wrote it. The old one moves to `data/addons-removed`.

After an update it is off until you switch it on again in the settings. That holds for every change to its files, whoever made it.

## Remove it

Switch it off in the settings, then

```
python kit/share.py remove NAME
```

It asks, and moves the folder to `data/addons-removed`. The last line says how to get it back. Delete the folder there when you are sure.

What the add-on kept for itself stays in `data/addons-data/NAME`. Files it wrote elsewhere stay where they are.

## What this protects from, and what not

**It does:** nothing runs because you downloaded or read it. An add-on runs only after you switched it on, and only as long as its files are the ones you switched on. Its code is read before it is loaded, and it gets only what it asked for. When it asks you something, the question carries its name.

**It does not:** stop somebody who means harm. There is no cage around an add-on. Python can hide what it does from a reader as simple as this one, and "nothing wrong was found" says no more than that. An add-on you switched on can do what a program you started can do.

So read it, or let somebody you trust read it. When you cannot, leave it off. An add-on by a stranger that wants programs, files or the internet deserves the most doubt.

Two more things to know. `python kit/kit.py check NAME` is meant for authors, and it runs the add-on and its test: do not use it on one you have not read. And what an add-on tells TerpPilot goes to the AI model you chose, like everything else it reads: see [PRIVACY.md](PRIVACY.md).

[SAFETY.md](SAFETY.md) says what TerpPilot itself asks before it does it.

## Hand out your own

[kit/GUIDE.md](../kit/GUIDE.md) takes you, or your coding agent, from an idea to a tested add-on. Then

```
python kit/share.py pack NAME
```

makes `NAME-VERSION.zip` in the folder you are in, without `data`, `.git` and what Python left behind. It lists every file, so look for anything that is only yours. The same files always give the same zip, so the sha256 it shows is worth telling people, somewhere else than beside the zip.

A public repository on GitHub works as well, with `addon.toml` at the top or in a folder of its own.
