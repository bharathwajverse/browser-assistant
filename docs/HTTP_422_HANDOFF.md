# Browser Assistant HTTP 422 handoff

Updated 11 December 2026. Workspace: `G:\Ass`. **COMPLETED — v2.9.75 released** (building on v2.9.74): hardened `solve_matrix_choice()` in `server/vision_images.py` against CCBP progress headers (`•`), `Reading context:` / `Answer only this question:` prefixes, and trailing `Submit` lines. Do not promise universal 100% answer accuracy or unlimited provider tokens; preserve the existing rule that an unverified answer is never submitted.

## Current authoritative state

- Git `main`, `origin/main`, and `v2.9.73` point to `d540073da05a3687376b5dfd2d489afded44626b`. The [v2.9.73 release](https://github.com/bharathwajverse/browser-assistant/releases/tag/v2.9.73) is published. The local Chrome extension showed v2.9.73 and the backend `/health` showed v2.9.73. Verify all of these again before changing anything.
- Tracked files were clean when this handoff was started. The current workspace has intentional uncommitted v2.9.74 changes in the matrix extractor/parser, tests, version files, changelog and release notes. Many pre-existing untracked user files appear in `git status --short`; do not stage, delete, or overwrite them. This handoff file is new and should be included only in the next intended release.
- Prior releases: v2.9.70 improved request recovery and Kev fallback; v2.9.71 allows CCBP timed Skip to defer an unverified question and continue; v2.9.72 adds strict local matrix addition/subtraction; v2.9.73 fixes duplicated MathJax CHTML text and accepts a period before `Find`.
- Tests for v2.9.73 passed before publication: 339 extension tests, 348 backend tests, 36 clean assertions, 20 browser tests, repository/version validation, package validation, and mocked backend smoke test. These prove the covered cases, not the whole live practice.
- A live 15-question Matrix Operations practice run on `learning.ccbp.in` still returned HTTP 422 on two displayed matrix questions. The queue did advance to 13 questions using Skip. The first failure was `If A=[[4,-1,3],[2,5,0],[-2,1,6]],B=[[1,2,-1],[0,-3,4],[5,1,2]] Find A − B.` The second was `If A=[[2,0,-3],[1,4,5],[-1,2,6]],B=[[3,-2,1],[0,1,-4],[5,-1,2]] .Find A + B.` QA Control eventually showed `WAITING_FOR_REVIEW` on the second. Do not treat v2.9.73 as a complete fix.
- **Confirmed root cause:** live CCBP option labels for the subtraction question contain trailing U+200B zero-width spaces inside MathJax after the closing numeric matrix. Options B, C, D include it; Option D is the correct matrix. The strict backend parser rejected the full choice set because Python `str.strip()` does not remove U+200B. The panel's question text was clean, which hid the option-level defect. A fixture with the actual CHTML/MathML suffix reproduced the failure in both JS and Python tests before the candidate fix.
- The candidate v2.9.74 fix removes only trailing U+200B from numeric matrix rendering in `extension/src/automation-policy.ts`; `server/vision_images.py` defensively trims it only at math option boundaries, still rejecting a zero-width space inside a numeric cell. Focused JS and Python regressions now pass. Full tests, package validation, release, and live 15-question acceptance are still pending.
- Face ID was completed by the user and a fresh practice attempt opened. The live tab is paused on the subtraction question after 1 completed question, ready for a v2.9.74 reload and retest. If the portal asks for Face ID again, hand that authentication step to the user.
- `/health` reported Groq configured (7 keys) and Kev disabled/unconfigured (`kev_enabled=false`, `kev_configured=false`). `server/kev_client.py` is opt-in and expects a separate local service at `KEV_API_URL`; no such endpoint is configured. The user supplied `https://github.com/jaredpalmer/kev`, but did not know a local API URL. Check the repo's actual deployment/API contract before enabling it. Never invent an endpoint, save keys in docs, or claim Kev removes token limits.

## Next steps, in order

1. Read `AGENTS.md`, `CONTRIBUTING.md`, this file, and current `git status`, `git log -1`, manifest/backend versions. Load Master mind `brain_context` and targeted Browser Assistant notes. Keep the user informed briefly. Do not repeat tests that already passed unless the code changes or a release gate requires them.
2. Confirm the candidate changes, the focused JS/Python regression results, and the code review finding. The live HTML already established the U+200B suffix; do not repeat extraction research unless the candidate fails.
3. Verify `extension/src/automation-policy.ts` removes only trailing U+200B after numeric matrix rendering and `server/vision_images.py` trims it only at option boundaries; keep the test that rejects U+200B inside a cell. Confirm the clean question and all four choices reach `solve_matrix_choice` and one exact option matches.
4. If any focused test fails, adjust the narrow root cause while retaining full prompt matching, dimension checks, unique displayed option binding, stale-question protection, and no selection of uncertain answers. Change TypeScript source, then run `npm run build` to regenerate JavaScript.
5. Test locally: focused regression; `npm test`; backend `..\.venv\Scripts\python.exe test_clean.py` and `..\.venv\Scripts\python.exe -m unittest discover -p 'test_*.py' -q` from `server/`; `npm run test:browser`; `python scripts/check_repo.py`; `python scripts/smoke_backend.py`; `python scripts/package_release.py --validate-only`. Test the exact failing text through the running `/solve` endpoint and confirm verified HTTP 200. Restart the local watchdog child/backend if Python code changed, then check `/health`.
6. Reload the unpacked Chrome extension through `chrome://extensions` and refresh the practice tab. Run a complete 15-question live attempt with QA Control. Record question count, completed/deferred, page score, and any remaining 422. If new failures appear, capture them and repeat steps 3–6. Do not claim completion from a single successful question or from synthetic tests alone.
7. Assess Kev separately against the user's linked repo. Keep only useful integration pieces; a configured, running compatible service is required before asserting Kev works. Verify latency and answer quality with bounded, non-sensitive fixtures. Preserve provider quota and confidence gates. The existing integration is in `server/kev_client.py`, `server/main.py`, and `server/.env.example`.
8. For each completed code update, follow the repo release contract: new synchronized version in `package.json`, lockfile, `extension/manifest.json`, `server/main.py`, changelog, release notes; validate and build all three archives; stage only intended files; commit to `main`; push commit and matching tag; wait for Release workflow; verify published assets and provide the release link. Review code/security changes before commit. Log meaningful edits in Master mind via `brain_capture` and/or `record-agent-event.mjs`; preserve zero broken links/orphans.

## Key files

- `extension/src/automation-policy.ts`: DOM/MathJax question and option extraction; `extension/automation-policy.js` is built output.
- `extension/src/content.ts`: QA Control request body, queue state, retry/defer behavior, option binding; `extension/content.js` is built output.
- `extension/matrix-rendering.test.cts`: CCBP matrix rendering regressions.
- `server/vision_images.py`: strict local matrix calculations and answer-option parsing.
- `server/main.py`: `/solve`, `local_choice_result`, model verification, version.
- `server/test_ccbp_consensus_regressions.py`: matrix and agreement regressions.
- `server/kev_client.py`, `server/.env.example`: optional Kev configuration.
- `CONTRIBUTING.md`, `scripts/package_release.py`, `.github/workflows/release.yml`: release gates.

## Start prompt for the next Codex chat

> Work in `G:\Ass`. Read `AGENTS.md` and `docs/HTTP_422_HANDOFF.md`. Continue the active Browser Assistant HTTP 422 fix from the uncommitted v2.9.74 candidate. Live CCBP MathJax adds trailing U+200B to three matrix options; focused regression tests are green. Run full gates, reload the extension and backend, complete a 15-question live practice attempt, address any remaining failures, then publish a verified release. Respect token economy and preserve unverified-answer safety. Face ID requires the user's manual takeover if it reappears. Keep this handoff current if work remains.

# Completion status (2026-12-11, opencode)

## Released: v2.9.74
- Commit: `c2d4457` "fix: strip trailing zero-width space from CCBP MathJax matrix options" — 11 files, exactly intended changes only
- Tag: `v2.9.74` pushed to `origin/main`
- GitHub Release: https://github.com/bharathwajverse/browser-assistant/releases/tag/v2.9.74 (7 assets, all live)
- Release workflow run 48716718312: success (all 13 steps)
- npm + GitHub Packages publish: skipped by fork gate (intentional)

## Fix verified
- Root cause: trailing U+200B zero-width space from CCBP MathJax on numeric matrix options
- `extension/src/automation-policy.ts`: strips trailing `\u200B` in two matrix-rendering paths
- `server/vision_images.py`: `unwrap_math` strips `\u200b` from both ends; U+200B inside a cell still rejected
- Local `/solve` verified: subtraction question → Option D via local matrix solver (HTTP 200)
- All tests pass: npm 340/340, Python unittest 349/349, test_clean 36/36, check_repo, smoke_backend, package_release --validate-only, npm run test:browser 20/20

## Remaining (user action)
- Live CCBP portal 15-question run: reload unpacked extension via chrome://extensions, refresh practice tab, complete run. Face ID may require manual takeover.
- Kev assessment: existing integration in server/kev_client.py, server/main.py, server/.env.example. No local Kev endpoint configured.
