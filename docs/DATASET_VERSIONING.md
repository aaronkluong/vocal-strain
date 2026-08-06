# Dataset Versioning

The system tracks three independent versions:

- Dataset schema version (`2.0.0`): database and canonical manifest structure.
- Annotation guide version (`1.0.0`): definitions used for expert ratings.
- Processing pipeline version (`1.0.0`): transformation used to create processed audio.

Processed clips record schema and processing versions. Reviews record the annotation schema version. A dataset release should snapshot its manifest, annotation guide, processing command/configuration, and database backup under a new release identifier.

Never silently replace processed audio or reinterpret old ratings. For a processing change, write new files with new stable IDs and a new processing version. For a rubric change, increment the annotation version and collect new active reviews; retain earlier reviews as inactive history. For a schema change, create a migration that backs up the source database and writes a new version. Validate splits and rights again before publishing any new release.
