# WindHub original_db

Release-owned, read-only SQLite baseline. Schema 2.1.0, pinned to the release qualification configuration file listed in the manifest.

- Includes all rows from the release protocol, data type, IEC 104, quantity/unit and business-point dictionaries; no rows were renamed or hand-curated.
- Keeps the complete release schema and a neutral Config Service self-record required by the schema consumer. All 39 other non-dictionary tables are empty, including farms, device models and instances, point tables and bindings, brokers, outputs, deployed services and tasks.
- Device categories remain application choices; schema 2.1.0 does not have a standalone device-category table. Do not create dummy device models.
- Treat the file as immutable. Copy it for a new farm or a new installation; do not replace a user's previously imported active DB on release upgrade.
- To regenerate from a trusted release checkout:

      python build_original_db.py /path/to/deploy/windhub_configuration.sqlite3 original_db.sqlite3 \
        --source-revision "$(git -C /path/to/release-checkout rev-parse HEAD)" \
        --manifest original_db.manifest.json

Check the manifest's input and output SHA-256 and review the contents on each release. The builder refuses unknown schema versions rather than guessing which data is safe to seed. Web Admin bundles this exact binary and verifies its size and digest before using a copy for a new 2.1.0 DB. Import, reopen and adding a farm to an existing DB do not load the baseline or replace existing records. The compatibility drawer may fetch a separate read-only IEC 104 reference; it never writes it back. The imported source was checked byte-for-byte against the qualification snapshot at the manifest revision before building. Web Server packaging can consume this same file and manifest.
