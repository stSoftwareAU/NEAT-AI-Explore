# Security Policy

NEAT-AI Explore is a static viewer for NEAT network snapshots. It ships no
server and stores no user data, so the main security surface is the **supply
chain** — the browser libraries listed in
[`docs/vendor/manifest.json`](docs/vendor/manifest.json), which the site serves,
and the tools pinned in [`quality/tools.json`](quality/tools.json), which only
the checks run. This document is the single, discoverable place that says who to
contact about a suspected compromise and how to push an emergency fix.

> **🇦🇺 Note:** This project uses Australian English in documentation (e.g.
> `behaviour`, `organisation`). Tool and Web API names keep their original
> spelling.

---

## 🛡️ Reporting a vulnerability

Please report suspected vulnerabilities **privately** — do **not** open a public
GitHub issue for an undisclosed vulnerability.

- Email **<security@stsoftware.com.au>**, or
- Use GitHub's **"Report a vulnerability"** flow under the repository's
  **Security** tab (private vulnerability reporting).

Include, where you can: the affected file or dependency, the version, a
description of the impact, and steps to reproduce. We aim to acknowledge a
report within a few working days.

---

## 📋 Supported versions

Security fixes are applied to the current `0.1.x` release line, tracked in
[`version.json`](version.json). Older lines are not maintained — if you are on
an earlier release, upgrade to the latest `0.1.x` to receive fixes.

| Version | Supported |
| ------- | --------- |
| 0.1.x   | ✅ yes    |
| < 0.1   | ❌ no     |

---

## 🚨 Emergency dependency bump

Use this runbook when a pinned tool or browser library turns out to be malicious
or actively exploited. Nothing bumps a pin by itself, so every fix is a pull
request that follows these steps.

1. **Find the pin**: [`docs/vendor/manifest.json`](docs/vendor/manifest.json)
   for a browser library, [`quality/tools.json`](quality/tools.json) for a tool.
2. **Apply the fixed version.** Get the release from the source that the entry
   names and change every field that describes it: the version, the address, the
   SHA-256 and the release date. For a browser library, also replace its file in
   `docs/vendor/`.

   ```bash
   sha256sum <download>
   python3 scripts/vendored_libraries.py check
   ```

3. **Bypass the quarantine for an actively-exploited CVE.** The required
   `dependency-quarantine` check rejects a pin that was released less than
   `VIBE_BUMP_QUARANTINE_HOURS` (default 24h) ago. For a confirmed incident this
   delay is the wrong trade-off — see **Emergency quarantine bypass** below for
   the deliberate override path.
4. **Verify** the change locally:

   ```bash
   ./quality.sh < /dev/null
   ```

5. **Open a PR to `Develop`.** Reference the incident in the PR body. Once
   merged, production deploys via [`deploy.yml`](.github/workflows/deploy.yml).

---

## ⏩ Emergency quarantine bypass

The quarantine window is a deliberate trade-off: it blocks freshly-published
malicious versions, but it also delays _legitimate_ freshly-published security
fixes. During an actively-exploited supply-chain incident the team may need to
take the fix **inside** the window. The override lever already exists — this
section is the documented, deliberate path so responders do not have to
improvise under pressure.

The gate is `scripts/pin_quarantine_check.py`, run by
`.github/workflows/dependency-quarantine.yml` on every pull request as a
required status check. It reads the window from the repository variable
`VIBE_BUMP_QUARANTINE_HOURS` (default `24`) and ages each pin by the release
date beside it. To bypass the window for a confirmed, actively-exploited
advisory:

1. A repository **owner** sets the repository variable
   `VIBE_BUMP_QUARANTINE_HOURS` to `0` (**Settings → Secrets and variables →
   Actions → Variables**).
2. Open the pull request, or re-run its failed `dependency-quarantine` check, so
   the gate runs with a zero-hour window and allows the fresh fix.
3. **Record the CVE and the override decision** in the PR description, so the
   deliberate trade-off is auditable.
4. **Restore** `VIBE_BUMP_QUARANTINE_HOURS` to its default (`24`) once the fix
   has merged, re-arming the gate for every later PR.

Give the pin its real release date: a false date is not a way round the window,
and the version, checksum and date are required at `0` as well.

This override is intended only for an actively-exploited advisory where waiting
out the window is the greater risk. Outside an incident, leave the default
window in place.

---

## 🔗 Related

- Contributor-facing supply-chain conventions live in
  [`CONTRIBUTING.md`](CONTRIBUTING.md#-security-and-supply-chain).
- The dependency-update **quarantine window** itself is owned by the
  `security-scan` template and enforced by `scripts/pin_quarantine_check.py` on
  every pull request.
- The emergency quarantine **bypass** path (`SCR-QUARANTINE-OVERRIDE`) is
  documented above under **Emergency quarantine bypass**.
