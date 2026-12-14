# Coach matching and assignment lifecycle

[PT04 patient screen](../apps/web/src/care/Patient.tsx) / [CC01 coach screen](../apps/web/src/care/Coach.tsx) / [API](../apps/api/healthlink/modules/care/router.py) / [Transition rules](../apps/api/healthlink/modules/care/service.py)

## Try the two perspectives

After starting [Storybook](../README.md#try-the-demo), open **People / Directory**. Select Activity, find matches and request a coach. Try withdrawing the request. In **People / Coach Queue**, accept a synthetic request, inspect the assigned condition and end the assignment. The two stories use independent in-memory fixtures. Refresh to reset them.

For a connected test, follow [clinic setup](people.md#connected-preview). Use two separate browser profiles with different synthetic accounts. Configure one clinic, an active patient and an active coach with a current credential, available staff listing and approved coach grant. A provisioning operator must add a matching approved row to healthlink.coach_skill. Use a label such as Activity in both the approved skill and the patient's self-reported condition. The directory specialty is for display. Matching uses case-insensitive exact labels, with no clinical inference.

1. The patient opens /care-team, selects a saved condition and chooses **Find matches**. Only the condition identifier travels in the POST body. General staff search is separate.
2. The coach opens /coach/queue and refreshes the queue. The pending summary displays a timestamp without the patient's name, condition or chart. Declining requires a predefined reason. Patients can withdraw pending requests.
3. Acceptance turns the request into an active assignment with the same UUID. The coach can filter the loaded roster and view the selected condition, source, effective date, display name and language.
4. Either participant can end the assignment. The next chart read is denied and a queue refresh drops that patient. An already rendered remote tab clears on the next access check. Live cross-device updates are outside this milestone.

## API and invariants

All routes use the clinic prefix from the [people API](people.md). Use the same session, Origin and CSRF rules.

| Operation | Endpoint |
| --- | --- |
| Match | POST /coach-search with condition_id |
| Submit | POST /care-requests with coach and condition_id |
| Patient history | GET /care-requests |
| Decision | POST /care-requests/{id}/accept, /decline or /withdraw |
| Coach queue | GET /assignments with status pending or accepted and optional after UUID |
| Chart | GET /assignments/{id}/chart |
| End | POST /assignments/{id}/end |

A partial unique index allows one pending or accepted request per patient and coach in a clinic. A different condition for the same pair requires closing the first request. Duplicate or stale transitions return 409. The API locks the request and serializes capacity checks per clinic and coach. The pilot uses a fixed limit of 20 active assignments. Listing availability is checked again at acceptance. Every mutation commits with its decision and outbox event. Roster pages use stable UUID ordering, 25 entries by default. Clinical fields stay out of the outbox.

## Verification and rollout

Use the disposable cluster in [development setup](development.md). Run the backend suite and browser tests. The concurrency test uses distinct sessions and a barrier. A separate database probe reads the condition table under the restricted API role before acceptance, during assignment and after the patient ends access. Browser fixtures simulate both roles and denial in a stale tab.

Care and platform own revision 0005. Apply the migration and rerun infra/roles.py before launching the new API. Route /coach/queue and /care-team to the web entry point. Stop API and worker before rollback. On disposable data only, downgrading to 0004 removes coach skills, requests and assignments and drops the additional read policies. Audit and outbox records remain, including their supported event kinds. Restore the matching API and web build.
