# Separate TED discovery and open-notice rechecks

The daily 14-day publication window is for discovering notices, not an expiry rule. The Dec 15 snapshot dropped all 46 previous TED records after the lower bound advanced to December 1. In the old file, 14 of those had not yet reached the recorded deadline; that did not prove all 14 were current. Do not republish the old file or declare all 14 active.

Each scan now uses the previous already-masked snapshot only to select valid publication numbers with future recorded tender dates. It refreshes those identifiers by exact TED Search API queries with ACTIVE scope and onlyLatestVersions, and sends fresh rows, not previous contents, through the same enrichment, masking, and publication gates. Confirmed non-matches, awards, terminations, expired or ambiguous deadlines are not carried forward. Failed, incomplete, or over-budget rechecks block replacement of the last snapshot. This uses date eligibility only; same-day cutoff, exact lot and newer related notices still merit direct verification. Limit: 120 rechecks in bounded batches of 30; discovery breadth is unchanged.

A narrow Dec 15 recovery includes Ostrov 828133-2026 and Weilheim 828220-2026. The official Search API returned both as competitions with termination false and recorded deadline dates December 29 and December 17 respectively. Recovery requests expire by those dates. This does not establish completeness of annexes, tender eligibility, or separate procedure-level changes outside that response.

Sources: https://docs.ted.europa.eu/api/latest/search.html ; https://docs.ted.europa.eu/ODS/latest/reuse/field-list.html .
