# Adepta Sororitas – Wahapedia 11e source extraction

Data source: https://wahapedia.ru/wh40k11ed/the-rules/data-export/
The source is community-maintained, not a Games Workshop publication. Its export records timestamp 2026-12-19 23:15:11 GMT+3. Datasheet source metadata identifies the standard faction pack as version 1.5 (2026-12-09). The five Legends datasheets are included separately by source ID.

## Files

- `sororitas_11e_facts.json`: actual extracted and linked factual fields of 38 datasheets. Rules, wargear options and other prose-bearing rows are identified by their source IDs/line numbers. This file does not distribute source rule descriptions or lore. It retains named abilities and their parameters, model and weapon characteristics, weapon ability tags, point labels and costs, unit composition and parsed starting loadouts, transport capacities, keywords, leader links, detachment and stratagem metadata, and source references.
- `source_manifest.json`: the 22 download links from the export specification plus byte sizes and SHA-256 checksums of the downloaded snapshot. Running the download script in future retrieves the current version; hashes will differ when the source changes.
- `download_waha.ps1`: optional Windows PowerShell helper for the source's published CSV export endpoints (no scraping or login).
- `extract_waha.py`: creates a faction-scoped JSON from local CSV export files. The `--preserve-local-text` option retains source fields supplied by you locally, provided your use is permitted; its output is not included here.

## Reproduce locally on Windows

1. Extract this ZIP into a new folder. Install Python 3 if necessary.
2. Open PowerShell in that folder and run `./download_waha.ps1` to download the publisher-provided export, or manually download the 22 linked CSV files from `source_manifest.json` into `csv-local`.
3. Run `python extract_waha.py csv-local --faction AS --output sororitas_11e_facts.json` to regenerate the factual snapshot.
4. If you have local data you are entitled to process and need to retain all source fields, `python extract_waha.py csv-local --faction AS --preserve-local-text --output local-private/sororitas_full.json` creates a local-only intermediate data file. This is not a NewRecruit import file.

The export uses a pipe delimiter and trailing pipe. Several source fields have embedded unquoted newlines. The parser reassembles them and checks field counts rather than silently misreading rows. It performs joins by IDs, includes directly referenced global rule definitions and checks for missing IDs and duplicate definition IDs.

## Current snapshot audit

- 38 datasheets (33 standard/5 Legends), 43 model profiles, 198 weapon profile rows, 182 datasheet ability assignments, 12 linked generic/faction ability definitions, 239 keyword assignments, 62 wargear-option references, 55 unit-composition rows, 123 cost rows, 68 leader relationships.
- 10 detachment entries (8 standard and 2 Boarding Actions), 10 detachment abilities, 59 referenced/faction stratagems (44 faction-specific, 15 others), 29 enhancements.
- All links checked by the script resolve. This verifies relationship consistency, not rules correctness. The costs table includes non-cost grouping headers and wargear/duplicate-unit cost tiers; it must not be interpreted as 123 independent price entries.

## Next step: BSData

The JSON is an intermediate source layer, not a .cat/.gst or NewRecruit JSON file. Use the existing 40kdc BSData/NewRecruit export as a scaffold. Match datasheet IDs/names and compare profiles and points, then implement selection groups, constraints, options, abilities, attachment and detachment conditions. Preserve stable IDs where possible. Test against the current GW faction pack and corrections. Do not mix Legends with ordinary selections by default. Keep original downloads and local files containing source text out of Git until you have established what storage/processing the corresponding licenses permit; `.gitignore` includes local data locations.
