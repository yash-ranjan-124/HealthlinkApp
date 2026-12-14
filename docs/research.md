# Research pilot

[Patient discovery](screens/trials.png) / [Site screening](screens/study-visits.png) / [Sponsor totals](screens/study-reports.png)

Use synthetic records only. This pilot records decisions for a demo. It does not establish valid consent, deliver clinical alerts or replace an approved research system.

## Try the journey

Run `uv run pytest tests/test_access.py -k "research_pilot or registry_reconciliation"` against an isolated database configured per [the test role guide](tenancy.md). The fixtures create separate clinics, two sites, a designated investigator and an aggregate-only reviewer. No live participant information is required.

1. **Trials (PT11)** lists approved sites. Filtering stays in the browser. Compare registry status, local availability, criteria and sync date. A listing older than seven days blocks new interest. Interest creates one record per patient and site.
2. **Participant decisions** record separate references for research authorization and informed consent. The pilot uses a 30-day authorization window. These are synthetic attestations. The external site is responsible for identity, signatures, legal basis, approval documents and retention. There is no waiver workflow.
3. **Study visits (TR01 and TR02)** combines screening and visit review. A research role needs a current site delegation. Each pilot protocol has one composite criterion. Record the evidence source and mark it met, unmet or unknown. Only the designated investigator can enroll. Activate the record to schedule a future visit. A protocol change invalidates previous authorization, consent and screening for progression.
4. **Operations** keeps one upcoming visit per enrollment. Schedule changes retain an audit trail. Deviation and safety entries record the designated investigator as recipient. They do not contact anyone. Use the site's independent reporting process. The demo does not run a reminder or participant disclosure queue. Withdrawing clears the pending visit, excludes the record from future totals and closes the workflow. Previous records remain stored.
5. **Study reports** requires a separate aggregate-only delegation. The CSV is calculated at download time. It shows counts for current, authorized and screened active or enrolled records, with groups below five suppressed. No participant identifiers are exported. Previously downloaded files cannot be recalled.

## Registry refresh

A trusted operator provisions approved study_site rows, named investigators and expiring delegation rows. Provision the registry runner with clinic-scoped access to study_site only. Use an external scheduler to run `PYTHONPATH=apps/api uv run python -m worker.registry CLINIC_UUID NCT_ID` once per configured public identifier. The adapter reads a single [ClinicalTrials.gov record](https://clinicaltrials.gov/data-api/api) per run. The registry receives the public identifier only. A full refresh iterates the configured identifiers, so there is no paginated catalog import.

A mismatched ID or failed request leaves the previous sync timestamp unchanged. A content hash prevents rewriting unchanged source fields. Changed eligibility pauses local recruitment and approval. Before re-enabling, review eligibility, increment the local protocol version as needed and verify site availability. The registry cannot grant approval. The scheduler, broad registry discovery and private partner integrations are outside this sandbox.

## Deployment rehearsal

Platform owns revision 0011. Apply the migration and reapply infra/roles.py. The aggregate view needs a trusted migration owner able to read underlying rows across participants. Never give that role to the API. Check site isolation, suppression and the withdrawal path on the target environment. Stop services before downgrading a disposable database to 0010. Rollback drops research data and preserves the platform audit and outbox history. Research governance, security and site owners must review any real deployment separately.
