# Contributing

Thanks for helping improve ATS CV Checker!

1. Fork the repo and create a branch: `git checkout -b my-change`
2. Install dev dependencies: `pip install -e ".[dev]"`
3. Make your change and add a test in `tests/`
4. Run `pytest` and make sure everything passes
5. Open a pull request describing what you changed and why

## Good first contributions

- **Skills and synonyms**: add entries to `SKILLS` or `SYNONYMS` in `src/ats_checker/text.py`
- **Action verbs**: extend `ACTION_VERBS` in the same file
- **Section names**: add patterns to `SECTION_PATTERNS` in `src/ats_checker/scorer.py`
- **Sample data**: anonymised CVs and job ads in `tests/fixtures/` (never real personal data)

Please keep the tool dependency-light. CVs must never be sent over the network.
