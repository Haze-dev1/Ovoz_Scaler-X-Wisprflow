# Live follow-up · transfer, hosted storage and delivery

Follow the [shared implementation instructions](README.md) and take one dependency-ready issue per PR.

**#15 · Transfer and acknowledgement.** Requires #14 and #10. Test the provider’s call-leg and transfer behavior using approved test participants. Record an incident before the transfer request. A connected call updates transfer status. Only explicit acknowledgement updates the matching incident. Verify failed transfer, wrong-incident acknowledgement and timeout fallback. Use approved spoken wording before live role-play.

**#16 · Optional Supabase storage.** Requires #6 and #13. Select one authoritative store per run. Apply migrations and operation-specific row-level policies, keep privileged credentials on the server, and isolate synthetic data. Verify the shared record contract, authorized recipient access and rejection of cross-recipient reads/writes.

**#17 · Optional WhatsApp delivery.** Requires #13 and #9. Use the same family summary as the preview. Gate sending on an explicitly authorized sandbox recipient, persist the provider ID and track requested, delivered and failed states separately. Deduplicate callbacks and verify actual receipt before claiming delivery.

Record observed evidence or the specific external blocker separately for each issue. Keep key-free checks passing.
