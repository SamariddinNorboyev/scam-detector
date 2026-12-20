# Data

- `collect.sqlite3` is the collection bot's database. It stays on the laptop and is not committed.
- `raw/messages.csv` and `raw/labels.csv` are written by `python -m scamdet.collect.export`.
- `public/raw/` holds the two public sets as downloaded by `python -m scamdet.public --download` (about 10.5 MB), and `public/*.csv` the converted ones. They were made by other people, see `docs/DISCLOSURE.md`. Not committed: each laptop fetches them once.

Before any export goes to GitHub, one team member reads it for names and other personal data, and the repository must be private. Then remove the `data/raw/` line from `.gitignore`.
