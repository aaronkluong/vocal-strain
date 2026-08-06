# Operating Guide

1. Review licensing and consent with `DATA_COLLECTION_CHECKLIST.md`.
2. Place a small batch of authorized files in `data/incoming`.
3. Run ingestion with `--dry-run`, inspect the proposed paths, then run without it.
4. Complete clip metadata and preview 8–15 second clip proposals before using `--write`.
5. Create pseudonymous reviewers and read `ANNOTATION_GUIDE.md`.
6. Review clips in the browser. Use structured flags for quality limitations.
7. Generate singer-held-out splits only after singer and performance IDs are complete.
8. Run validation and resolve leakage, rights, consent, metadata, and disagreement warnings.
9. Export the appropriate canonical manifest; use `training-eligible` for modeling inputs.

Never alter originals, infer rights, expose personal identities, or interpret the ratings as diagnoses.
