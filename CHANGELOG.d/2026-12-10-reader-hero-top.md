# Reader introduction alignment

- Refs #283 (scoped follow-up, not a new scientific gate). The tall measured chart centered the shorter desktop introduction vertically. Align the grid items at the start; preserve the mobile breakpoint and print layout.
- Extend the existing real-browser acceptance to check desktop top edges and non-overlap, narrow-screen stacking and the static no-JavaScript homepage. No changed HTML, data, scripts shipped to readers, or metric definitions.
- Local verification: exact master branch-root preview artifact 16333930553, SHA-256 7e9c164e0d3fb3aa2e3c11dfa610fdbf632c1e067b381399fc16abdb7459ac76; 35 CRCs, CSS and index Git blobs matched; stylesheet parse and one-rule change verified; all other preview bytes unchanged. Browser navigation on local HTTP was refused with ERR_BLOCKED_BY_ADMINISTRATOR. Visual verification and full hosted suite pending; no local browser PASS claimed.
