# Security

TerpPilot clicks and types on your PC, so a hole in it matters. If you find one, please report it privately: on GitHub, **Security**, then **Report a vulnerability**. Not in a public issue.

Worth reporting: anything that gets a risky step done without the user's yes, a page or window that can give TerpPilot orders, another program getting in while "Let other agents use this PC" is off, or anything that leaks what is on the screen or in `data/`.

Known limits: a program that already runs under your Windows account can do most of what TerpPilot can. [docs/AGENTS.md](docs/AGENTS.md) says what the key for other agents does and does not protect from.

Only the newest release gets fixes. Setup, `update.cmd` and "update yourself" compare its ZIP with the checksum that was published beside it. That finds a damaged or swapped download, but it could not find a release made by somebody who got into the project's own GitHub account. A copy made with git gets its updates through git, without that ZIP.
