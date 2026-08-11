## Summary

Describe the behavior and why it belongs in this paired Skill suite.

## Contract impact

- Ledger/report schema:
- A projection:
- B projection:
- Compare compatibility:
- Backward compatible: yes/no

## Verification

- [ ] `python scripts/check_repository.py`
- [ ] `python -m unittest discover -s tests -v`
- [ ] `python -m compileall -q skills scripts tests`
- [ ] No private reports, credentials, personal paths, or unlicensed third-party text added
- [ ] `verified-wired` is not presented as correctness
- [ ] New or changed Finding behavior has a synthetic regression fixture
