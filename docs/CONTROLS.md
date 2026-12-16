# Controls

This is a control template, not an operating control. Each row names a NIST control this repo supports and the command that shows it. "Supports" means the repo is evidence toward the control. It does not mean that any system has put the control in place or that the control works there.

<!-- controls:begin sha=b8f0b5f7 -->
| framework | control | control title | what this repo does | proving command |
|---|---|---|---|---|
| NIST AI RMF 1.0 | MEASURE 2.3 | AI systems evaluated for trustworthy characteristics | Measures retrieval strategies on a synthetic corpus against pinned floors and fails the gate on a breach. | `bash scripts/verify.sh` |
| NIST SP 800-53 Rev 5 | SI-7 | Software, Firmware, and Information Integrity | Compares two runs byte for byte and matches the committed results receipt. | `bash scripts/verify.sh` |
| NIST SP 800-53 Rev 5 | SA-11 | Developer Testing and Evaluation | Plants four defects and requires each to turn the gate RED while the control stays GREEN. | `make mutants` |
| NIST SSDF (SP 800-218) | PW.8 | Test Executable Code to Identify Vulnerabilities | Runs the pytest suite and the verify script on the working tree and in a fresh clone. | `make test` |
<!-- controls:end -->

The OSCAL file [controls/assessment-results.json](controls/assessment-results.json) also holds the 3 SP 800-53 and AI RMF rows. The receipts-to-oscal tool wrote it in OSCAL 1.1.x from one run of each command. It leaves out the CSF 2.0, SSDF and AI 600-1 rows, because the tool reads only SP 800-53 and AI RMF ids. A script writes this page. To change it, edit the row source and rebuild.
