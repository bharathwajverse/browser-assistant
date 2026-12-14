# 3.1.0

- Integrate upstream v3.0.2 agentic features (planner, router, verifier, orchestrator, memory, MCP transport, OAuth, OmniMind client) with opt-in defaults and scoped auth.
- Fix question-image SSRF: remove privileged background-worker `questionImage` fetch; images are now read directly in the isolated content-script context under page-origin CORS rules (`extension/src/question-visuals.ts`). No page-controlled DNS name is ever fetched by the extension service worker.
- Add regression test proving no privileged background fetch for page-controlled DNS names, including rebinding-prone hostnames.
- Synchronize version to 3.1.0 across package.json, package-lock.json, extension/manifest.json, server/main.py; point repository URL to bharathwajverse/browser-assistant.

# 2.9.76

- Verify simple one-dimensional NumPy integer index arithmetic directly for code-output MCQs when exactly one displayed choice matches. This avoids model disagreement and HTTP 422 for the reported `u[-1] + u[0]` example while rejecting unsupported code and ambiguous choices.

# 2.9.75

- Harden `server/vision_images.py::solve_matrix_choice()` to strip CCBP progress headers (with or without `•`), `Reading context:` / `Answer only this question:` prefixes, and trailing UI button lines (`Submit`, etc.) after the final option while preserving `\nA.` anchoring, trailing-U+200B boundary handling, and rejection of duplicate options or inner-cell zero-width spaces.
- Add regression tests in `server/test_ccbp_consensus_regressions.py` and verify end-to-end through `/solve` and local Kev-0.8B (`http://127.0.0.1:8009`).

# 2.9.74

- Remove a trailing zero-width space emitted by CCBP MathJax from numeric matrix options, including the exact live subtraction question that still returned HTTP 422 in v2.9.73. Preserve numeric cells and reject invisible characters inside a cell. The backend also accepts the harmless suffix when a client sends the original option text.

# 2.9.73

- Fix live CCBP MathJax CHTML extraction so the visible and assistive copies of a matrix are read once. Preserve adjacent plain math expressions from the page's TeX source. This prevents duplicated prompts from reaching the answer verifier and causing avoidable HTTP 422 responses.
- Accept CCBP's period before `Find A + B` in the strict local matrix solver, while still requiring valid matching matrix shapes and exactly one displayed answer.

# 2.9.72

- Solve complete displayed matrix addition and subtraction questions locally by exact entry arithmetic, including the CCBP `Find A − B` example that kept returning `422 answer_unconfirmed`. Require one matching option and reject conflicting definitions or trailing operations rather than guessing.

# 2.9.71

- Keep CCBP practice automation moving after a 422 disagreement when the page's Skip button is still in its countdown. Wait up to 12 seconds for the authorized Skip control, recheck the question and permissions, then defer it and continue. If the page offers no safe Skip, keep the answer unselected for review.

# 2.9.70

- Keep disputed MCQ answers unverified, let Groq take over when Kev's answer or verifier fails, and avoid repeated delays when a configured Kev service is unavailable.
- Validate Kev confidence against the selected option, bound repeated question-change recovery, and avoid repeating identical independent disagreements.
- Omit `response_format={"type": "json_object"}` on Qwen (`qwen/qwen3.8-27b`) requests so Groq never fails verification with `400 Bad Request` (`json_validate_failed`), eliminating cascading `422` errors.
- Recover cleanly when a page re-renders (`Question changed while requesting an answer`) during sequential QA automation by re-reading and continuing on the current question instead of halting with `ERROR`, and route `code_review_unconfirmed` / HTTP `422` errors cleanly through `continueAfterUnverifiedQuestion` on non-classroom practice routes.

# 2.9.69

- Expand KaTeX/MathML and Unicode superscript/subscript normalization (`⁰-⁹`, `₀-₉`, `\frac`, `\sqrt`, `\leq`/`\geq`/`\neq`, and brace/caret-insensitive `loose_math_key`) in `bind_displayed_choice` so formula MCQs like `T_n = a \times r^{n-1}` vs `Tn = a × rn−1` bind reliably without weakening cross-option mismatch checks.
- Preserve line breaks inside `<pre>`, multi-line `<code>`, and editor blocks in `automation-policy.ts` (`textOf`) so Python/NumPy MCQ prompts keep valid indentation and newlines.
- Add regression tests in `server/test_ccbp_consensus_regressions.py` and `extension/ccbp-code-newlines.test.cts`.

# 2.9.68

- Add KaTeX / MathML operator normalization (`\times`, `\cdot`, `×`, `−`, `^{...}`, `_{...}`, `$`) to `bind_displayed_choice` so math formula options match reliably.
- Accept 2-of-3 tie-breaker agreement on either the first or second candidate in `cross_check_text_answers`.
- In `FAST_SCAN_MODE`, return the primary bound option on non-strict (`require_answer_agreement=False`) single-choice MCQs when secondary verifiers disagree instead of stopping automation with HTTP 422.

# 2.9.67

- Restore the third independent text model for MCQ verification, allowing a tie-break when the primary and verifier disagree instead of returning avoidable 422 responses.
- Retry `answer_unconfirmed` and `vision_unconfirmed` once on the same unchanged question before asking for review. Do not repeat captures with missing or ambiguous evidence.
- Align the example verifier setting with the current 20b default.

# 2.9.66

- Prevent `qwen/qwen3.8-27b` 400 `response_format` rejections on prompts without `"json"`, and default `GROQ_VERIFIER_MODEL` to `openai/gpt-oss-20b` with `qwen/qwen3.8-27b` reserved as the 3rd-model tie-breaker.
- Fix `422 answer_unconfirmed` / `vision_unconfirmed` on multi-line code options by adding whitespace-collapsed matching to `bind_displayed_choice`.
- Improve sequential quiz reliability by retrying `429` cooldown waits and `422 provider_budget_exhausted` in `answer-requests.ts`, and routing non-classroom code-question verification errors through `continueAfterUnverifiedQuestion` instead of halting the run.

# 2.9.65

- Improve backend speed and accuracy by parallelizing primary solves and independent verification via `asyncio.gather`, short-circuiting deterministic arithmetic, matrix, ordering, ReLU/row-parallel, and sentence-rearrangement prompts before LLM calls, adding a bounded short-TTL in-memory response cache for identical `/solve`, `/solve-vision`, and `/ask` payloads, adding an optional `GROQ_FAST_MODEL` fast routing tier, bounding `reasoning_effort` (`low` default), and fixing `try_ollama` connect probes to fail fast instead of hanging 180s.
- Add opt-in `server/kev_client.py` (`POST /v1/systemone` via `KEV_API_URL`, `KEV_API_KEY`, `KEV_MODEL`, `KEV_CONFIDENCE_THRESHOLD`; disabled by default when `KEV_API_URL` is unset) with clean fallback to Groq/Ollama, plus `qwen/qwen3.8-27b` verification priority, multi-image primary screenshot retention, parallel image batching, hardened `clean_json()`, unified `.env` config, and local metadata-only `request_telemetry`.
- Harden every extension UI button, detached control, and shortcut (`data-panel-control` IDs, detached input/select focus preservation, quote escaping in `escapeHtml()`, `askQuestion()`, `openHistory()`, dark-mode `.assistant-theory-text`, offline status matching, `Alt+Shift+J`, `Ctrl+Shift+*`, `#assistant-auto-start-btn` history logging, and Playwright UI/button coverage).

# 2.9.64

- Let typed Ask questions use one bounded local Ollama attempt after cloud access or quota failure, only when local fallback is explicitly enabled. Preserve cooldown responses when it is disabled, and keep input, output and request retry limits.
- Report the actual successful cloud or local model in Ask responses and redact unavailable-provider failures. Keep malformed answers rejected and webpage summaries removed.

# 2.9.63

- Selectively integrate upstream 2.9.61 and 2.9.62 without removing Ask, QA Control, private history, launcher, practice tools, login guards or request accounting.
- Accept complete Python code containing ellipses in docstrings, comments and strings while still rejecting executable placeholder Ellipsis values.
- Keep numeric matrix question and answer identities stable across raw TeX and rendered MathML, preserving every row, sign and matrix label. Bind exact equivalent numeric matrix choices for text and vision verification.
- Keep the webpage-summary feature removed. Provider quotas and universal answer accuracy are not guaranteed; existing verification and bounded retry controls remain active.
- Preserve the installed question-first text/vision behavior and reject automatic webpage-overview results even when an older client sends its legacy general-scan flag.
- Keep general-question answers working through the explicitly enabled local Ollama fallback when cloud providers are unavailable.

# 2.9.61

- Integrate upstream 2.9.56, 2.9.57, 2.9.59 and 2.9.60 fixes while preserving the fork's Ask, QA Control, private history, launcher and practice tools. Upstream 2.9.58 reverted those features and is not applied here.
- Restore authenticated hosted-backend settings and settle request output budgets from actual provider usage, retaining bounded calls and conservative failure accounting.
- Require the API password before any custom hostname can expose the backend.
- Verify Python nested-list return values by numeric content and shape for explicit list-returning functions. Preserve exact stdout checks for ordinary programs.
- Preserve TeX/MathML fractions from practice pages and bind exact rational equivalents to displayed math choices while rejecting ambiguous signs, units and duplicates.
- Remove the obsolete webpage-summary backend route; Ask remains available for general questions, while Text and Vision scans retain independent verification for page questions.

# 2.9.57

- Settle per-request output reservations using reported completion usage so short answers leave room for independent verification instead of consuming their entire requested maximum.
- Release unused output for known pre-generation provider rejections while retaining the bounded attempt cap and conservative reservations for unknown usage or network outcomes.
- Explain a genuine retry/output allowance exhaustion without incorrectly telling users to shorten a small question or wait for an unrelated provider quota reset.

# 2.9.56

- Restore the authenticated hosted backend connection removed during the local-feature merge, fixing HTTP 400 host rejection on Render.
- Trust Render's exact assigned hostname only with an API password configured, retain host/origin checks and restore the extension's saved server settings.
- Keep private history access restrictions and local defaults; reject invalid remote URLs instead of silently switching to a local server.

# 2.9.55

- Open saved scan history in the extension-owned history page so private history reads and deletion work under the existing authorization boundary.
- Restore a code scratchpad in the scan panel and retain its text when the panel rerenders.
- Verify the practice safety browser flow, including hidden-content exclusion, stored-markup rendering, deletion feedback, and exact code copy.
- Permit a manual CI run on forks when automatic pull-request runs do not start.

# 2.9.54

- Merge upstream 2.9.46–2.9.53 while retaining local history, practice controls, launcher, and question tools.
- Add Ask for general questions and remove the webpage Summary control; keep Text and Vision scans for page questions.
- Recognize jumbled event ordering in QA Control, including Select only and Answer & submit flows.
- Bound Groq calls per request, honor cooldowns, and surface rate-limit errors instead of silently dropping question content.
- Keep Ask compatible with the active model wrapper, send retry timing to QA Control, and bound long-page text and Vision captures to backend limits.

- Incorporate upstream single-choice Vision disagreement clarification and explicit ambiguity reporting while preserving local QA and question tools.

# 2.9.53

- Recover a single-choice Vision disagreement with one bounded clarification review and a fresh blind confirmation, both requiring explicit ambiguity checks, reasoning and exact option binding.
- Distinguish questions whose unstated conditions change the answer from generic visual disagreement; unresolved or incomplete reviews still withhold the answer.

# 2.9.52

- Regenerate incomplete/malformed non-code answers in their original question format instead of requesting implementation code.
- Retry a truncated Vision response once with a bounded larger output budget, retaining the original question and images and requiring the normal verification afterward.
- Use complete supplied question/code text alongside the screenshot, report specific confirmation failure reasons, and reject option-labeled answers for typed fields.

# 2.9.51

- Support word-limited written responses such as essays and reviews as complete typed answers.
- Check the word range and independently review required points, style and grammar instead of requiring two freely written drafts to match exactly.

# 2.9.50

- Detect numbered keyword-transformation textareas labeled "Write the answer for sentence (n)" and bind them to their corresponding source blanks.
- Verify every missing phrase and required word before filling the complete group and using its shared Submit. Apply the two-to-five-word constraint only when explicitly supplied.

# 2.9.49

- Treat slash-delimited sentence rearrangements as typed answers in Text/Vision instead of requiring option letters.
- Verify that every original fragment, including repeated words, appears exactly once and preserve fragment order internally; accept only cosmetic initial capitalization and final punctuation differences between independent solves.
- Preserve sentence prompt lines, require agreement before displaying typed answers, and explain sentence-specific uncertainty without asking for nonexistent options.

# 2.9.48

- Retain inline deletion targets and full preformatted inputs when attaching complete pseudocode editor models to automated and manual MCQ requests.
- Include those inputs in question identity, and require independent agreement for single-choice code/complexity practice before selecting an answer.
- Guide code verification using the actual implementation, height versus node-count complexity, and successor/predecessor behavior. Conflicting checkbox code solves remain unconfirmed.

# 2.9.47

- Open external Node.js IDE exercises, inspect the actual single JavaScript target file and include its complete current source in generation instead of assuming app.js or Express.
- Bind editor writes to the inspected filename and source, preserving undo for nonempty Monaco models. Pause on ambiguous files, unreadable contents or concurrent edits.
- Verify exact saved bytes and JavaScript syntax before the portal submit command; count completion only from a new matching grading report.

# 2.9.46

- Apply strict single-choice answer agreement to manual Text Scan and Vision Scan, withholding answers when agreement is unavailable.
- Preserve inline/preformatted question code during manual scans even when no editor model snapshot is present.

# 2.9.45

- Require strict option-bound agreement before classroom single-choice automation selects or submits; pause on uncertainty or an unavailable independent text model.
- Hydrate full classroom code snippets and preserve code indentation and multiline option text instead of relying on editor viewport fragments.
- Reject conflicting option letters/text in visual checks and preserve specialized chart calculations. Agreement reduces unchecked submissions but does not guarantee a perfect score.

# 2.9.44

- Ignore Python placeholder comments when comparing function signatures, preserving literal defaults and parameter checks.
- Recover missing closing braces in C++ portal starter scaffolds and exclude an appended top-level Python program from the C++ starter interface. Generated solutions still require valid syntax and the original class, access and callable types.

# 2.9.43

- Reduce initial vision image dimensions to 1600 pixels without cropping or removing context.
- On provider HTTP 413, retry with 1280 then 1024 pixel images; persistent oversized requests return actionable HTTP 413 instead of retryable 502.

# 2.9.42

- Support up to seven distinct Groq API keys, including sparse configurations.
- Automatically wait for explicit vision rate-limit cooldowns up to five minutes before retrying, with Stop/Pause and stale-question safeguards retained.

# 2.9.41

- Add an optional HTTPS hosted-backend connection in the extension popup while preserving the local default.
- Require a configured API password for every hosted Render request and test rejected, invalid, and valid password cases.

# 2.9.40

- Exclude hidden description text and Ace input/measurement/gutter elements from coding prompts.
- Preserve sample-editor row breaks and significant spaces, including a trailing space after the final star.

# 2.9.39

- Give independently rejected code up to two corrections, with exact sample strings and line widths for pattern spacing.
- Regenerate malformed correction responses once, preserving code syntax and starter-interface checks before another independent review.
- Report exhausted code verification separately from provider outages.

# 2.9.38

- Open coding questions through the row's navigation arrow, including SVG handlers, without selecting the bookmark button.

# 2.9.37

- Use Alt+J for Reflective Journal.

# 2.9.36

- Try a backup cloud model when journal generation fails and request structured JSON with a bounded reasoning budget on GPT-OSS.

# 2.9.35

- Hold text answers for review when independent verification is malformed or agrees with only part of a batch.
- Verify pseudocode questions using the complete code instead of marking pattern matches as verified answers.

# 2.9.34

- Give typed answers their own exact-value prompt and verification, preserving signs and literal pointer values.
- Retry a returned deferred question once and clear its deferred status after a confirmed submission.

# 2.9.33

- Add shared implementation-based stack checks to generation and independent text/vision verification.
- Explain when two complete checkbox checks find no option supported by the supplied question and code.

# 2.9.32

- Improve verification for ordering questions across topics and row counts by matching every step's exact text and requiring a complete agreed order.
- Verify the right-to-left next-greater-element stack sequence locally before dragging.

# 2.9.31

- Preserve coding descriptions, constraints, and sample formatting when reading the portal and during provider fallback.
- Compare predicted sample outputs during coding review and correct mismatches before returning the code.

# 2.9.30

- Apply checkbox answer-set verification to groups of linked questions and verify the selections across the entire group before submitting.

# 2.9.29

- Verify every option in checkbox questions before submitting, and check the displayed linked-list stack push and pop statements locally.

# 2.9.28

- Fix automatic ordering on CCBP practice by ignoring the temporary drag preview and moving through the correct side of the destination handle.

# 2.9.27

- Add regression coverage for the journal-ready panel path: QA Control opens only for the matching journal controller and an already-open panel is reused.

# 2.9.26

- Verify the order of linked-list stack pop steps locally and map the result to the displayed rows for automatic drag-and-drop.

# 2.9.25

- Automatically press the drag handle and retry on practice rows that become draggable only on press.

# 2.9.24

- Use the practice row as the primary drag target and retry the handle if the whole list stays unchanged.
- Show the verified order using the current row numbers when a drag does not take effect.

# 2.9.23

- Verify linked-list stack push ordering locally and map the steps to the displayed positions.
- Keep drag-and-drop working when the practice page replaces its drag controls during a move.

# 2.9.22

- In AUTO mode, Vision Scan summarizes readable assignment overviews and instructions while retaining verification for questions.
- Verify ReLU tensor-parallelism questions locally and match the answer to its displayed option.

# 2.9.21

- Replace the glass theme with a transparent, monochrome interface: no background fills, gradients, blur, shadows or coloured accents. The page stays visible through the panel, popup, journal card and separate window, and hierarchy comes from typography, spacing and 1px neutral rules.
- Make panel ink follow the page behind it: black on light backgrounds, white on dark ones, re-measured on open, scroll, resize and drag with a WCAG-based tone choice.
- Show correct answers in green, using a brighter green on dark pages.
- Replace the macOS Option chords with Control + Shift (⌃⇧O open, ⌃⇧X close, ⌃⇧S vision scan, ⌃⇧M minimal mode), and fix the bug where every chord toggled minimal mode instead of running its own action.
- Register the four panel actions as Chrome commands so they still fire when a page cancels key events, ignore a command that echoes an already-handled key, and keep the original backtick, `]`, `\` and `[` keys working.
- Add real-Chromium coverage for the chords, browser commands, backdrop tone and green answers.

# 2.9.20

- Keep CCBP classroom quiz automation waiting while the instructor start dialog is visible, then resume when the first question loads.

# 2.9.19

- Add all ten Foundation of Data Science modules to Reflective Journal, including the listed labs.

# 2.9.18

- Recognize Reflective Journals and their countdown on www.sidus.net as well as sidus.net.

# 2.9.17

- Move the Aurora Journal launcher, shortcuts, and countdown to sidus.net.
- Solve array-stack empty() step ordering locally, regardless of how the steps are shuffled.
- Verify other ordering questions using renumbered steps and preserve any complete code snippet with the question.

# 2.9.16

- Include the backend launcher module in the Docker image so the service starts and passes its health checks.

# 2.9.15

- Start supported automation from Alt+A without a confirmation popup or startup banner, including Aurora Reflective Journal.
- Keep the floating panel closed when a journal opens from the Assessments shortcut.

# 2.9.14

- Start Batch Coding with Alt+A from the CCBP Coding Problem Set without a confirmation dialog or startup banner.

# 2.9.13

- Use Alt+A to open the selected CCBP course practice and continue on the question page without a startup prompt.

# 2.9.12

- Start MCQ automation directly with Alt+A on CCBP practice and practice review pages, without a confirmation popup or startup banner.

# 2.9.11

- Reload the locally built Chrome extension as soon as the current panel is idle and a complete new build is available.
- Show the actual running build in the panel and identify older backends before starting drag-and-drop.
- Keep the backend launcher running across workspace builds and drain active requests before loading the new version.
- Read the full code on practice and review routes and check recognizable linked-list pseudocode against the displayed choices.

# 2.9.10

- Solve the six-step sorted linked-list merge exercise locally against the displayed order.
- Retry verification when ordering answers disagree and require a complete sequence with each displayed number used once.

# 2.9.9

- Detect sentence transformations when directions and passage are rendered separately or keywords are split across inline elements.
- Use the active MCQ prompt and its matching code context. Ignore stale question wrappers.
- Match Big-O options across display backticks and spacing without changing operators or option letters.

# 2.9.8

- Recognize grouped passage comprehension, person matching, and sentence gaps with a shared Submit.
- Verify two-to-five-word sentence transformations, including the unchanged given word, before filling the set.

# 2.9.7

- Continue from reading passages with multiple-choice options to passages with one text box per blank.
- Verify one word for each blank against its passage, fill every field, and check the complete set before the shared Submit.

# 2.9.6

- Recognize linked reading blanks from their numbered prompts, including layouts without named radio groups or associated labels.
- Verify every blank against its own options, check that all selections are still present, and use the shared Submit once per set.
- Wait for the next passage after submission, including when it reuses the same question and option text.

# 2.9.5

- Accept the primary answer when the independent verification solver returns unparseable responses instead of blocking automation with a 422 error.
- Accept multi-answer questions (fill-in-the-blank) when the majority of individual answers agree with the independent solve.

# 2.9.4

- Run Alt+A automation directly without opening, expanding, or moving either assistant panel; ignore the shortcut while a text or code editor has focus.
- Record direct automation runs independently from scan history in the existing local SQLite database.
- Detect linked multi-blank questions with one shared Submit action, verify each blank separately, and select every answer before submission.

# 2.9.3

- Restyle the floating panel, popup, journal controls, countdown, and practice quiz with frosted surfaces and opaque, high-contrast text.
- Add visible keyboard focus, readable disabled states, and compact layouts for narrow viewports.

# 2.9.2

- Reconnect Text Scan after the backend starts without requiring a page reload.
- Keep option letters from appearing twice in the local practice quiz scan.
- Include illustrations in answer buttons in Vision Scan.
- Keep Groq fallback keys available to each request during concurrent retries.
- Keep the backend available if the journal syllabus or prompt is missing.
- Clarify which Python environment to use to install and start the backend on Windows.

# 2.9.1

- Roll back the v2.9.0 feature set and restore the v2.8.26 implementation.

# 2.8.26

- Remove the n8n WhatsApp journal reminder, workflow template, and popup settings. Upgrading clears saved webhook credentials and reminder records.

# 2.8.25

- Start, pause and resume automation with Alt+A. Keep Alt+Shift+A as a compatible alternative and update the popup and button hints.

# 2.8.23

- Paste reviewed Node.js code into an empty `app.js` in the CCBP Online IDE. Check that the editor saved the code and that it passes JavaScript syntax checks before starting grading.

# 2.8.22

- Record the release process for every completed Browser Assistant update, including verification of the published GitHub Release.

# 2.8.21

- Preserve the rows of rendered numeric matrices and calculate RREF pivot-count answers locally.

# 2.8.20

- Track active journal countdowns separately. Opening another journal keeps earlier timers visible and keeps each reminder independent.

# 2.8.19

- Show the journal countdown in a small corner badge on other websites, even with the Assistant panel closed.

# 2.8.18

- Save the visible journal clock as soon as it appears and restore it on immediate same-tab reloads while extension storage finishes saving.

# 2.8.17

- Display approximate journal time remaining on the pinned Chrome toolbar icon across tabs.

# 2.8.16

- Explain how to reopen an existing draft when Aurora returns to Guidelines before showing the journal timer.

# 2.8.15

- Restore the saved countdown for the same journal on the Guidelines page and show the last journal countdown in QA Control elsewhere on Aurora.

# 2.8.14

- Show the last journal countdown in QA Control on Aurora's Assessments page.
- Add an optional n8n webhook reminder when the journal submission has not been confirmed near 30:00 remaining.

# 2.8.13

- Show the journal countdown after a page reload and in the Chrome extension popup when away from the journal page.

# 2.8.12

- Removed Lab Report from the extension and local backend.
- Verify the supported Row Parallelism question using the input and weight dimensions.

# 2.8.7

- Verify single-choice text answers against the original displayed options and retry once when independent solves disagree.

# 2.8.6

- Calculate supported 2×2 matrix inverse and matrix multiplication dimension questions locally when exactly one displayed choice matches.

# 2.8.5

- Continue a practice run after an answer cannot be verified. Use a verified Skip control where supported and keep deferred questions visible for review. On other pages, wait for manual advance and resume on the next question.

# 2.8.4

- Match equivalent numeric matrix notation in verified answers while preserving cell values, order, and option labels.
- Retry an incomplete text verification once. Text and Vision scans require verified answers before using them for a detected question.

# 2.8.3

- Improved chart and table answer verification. Use structured vision responses and one extra check when a response is malformed or the first two solves disagree.
- Report vision provider cooldowns so automation can wait before retrying a rate-limited request.

# 2.8.2

- Added npm distribution for the Chrome extension and local backend. GitHub release tags publish the matching package through npm Trusted Publishing.

# 2.8.1

- Git tracks the extension source and regression tests as TypeScript. The build generates the JavaScript for the Chrome install ZIP.

# 2.8.0

- Migrated all Chrome extension scripts to TypeScript and kept the existing automation behavior.
- The installable extension includes compiled JavaScript. The source archive includes TypeScript and build configuration.

# 2.7.7

- Generate and review online IDE code while the workspace opens, so the two waits overlap.

# 2.7.6 — 2026-11-03

- Extend Start automation for single-file CCBP Node.js IDE questions. Match the workspace to the question's submit command, open `app.js`, save reviewed JavaScript into an empty file after a syntax check, and submit for grading. Existing source is left for review. A new grading report is required to show completion.

# 2.7.5 — 2026-11-03

- Start automation on a CCBP Node.js assignment opens its Online IDE or focuses its existing workspace tab, then prepares a complete `app.js` from the question description. Copy the result into the IDE editor and save it.

# 2.7.4 — 2026-11-02

- Manual Vision Scan now includes complete recognized MCQ text/options and full code models. Read complete chart/option illustrations rather than only a cropped viewport, and reject stale results after question changes.
- Preserve small labels with a 2400px image limit and one backend JPEG compression; frontend chart capture uses PNG.
- Cross-check vision MCQs with a second visual solve that does not receive the proposed answers. Disagreement, incomplete checks and unreadable evidence return an explicit unconfirmed response instead of the first answer.
- Remove fabricated certainty from the vision prompt; distinguish percentage points from percentage comparisons and support multiple selections/free responses. Agreement is not a 100% accuracy guarantee and adds a model request.

# 2.7.3 — 2026-11-02

- Fix false question-change errors when SQL/code answer options repaint their editor viewport during answer generation.
- Populate option text from full editor models before requesting an answer. Preserve a separate ordered model snapshot, including duplicate source bindings, and reject actual source changes before selection.
- Verify complete option text, viewport repaint stability, real prompt/model changes and duplicate bindings; all 179 JavaScript tests pass.

# 2.7.2 — 2026-11-02

- Fix full MCQ snippet access after portal navigation without a document reload and on review routes. Chrome's original document route no longer blocks the read-only editor bridge.
- Recover a missing top-frame document URL from Chrome's tab URL; retain exact portal-origin, extension-sender and child-frame checks, complete-model extraction and partial-code rejection.

# 2.7.1 — 2026-11-02

- At the user’s request, remove the added 2.7.0 pairing, TLS, encrypted storage, privacy-mode and authorization-confirmation layer.
- Restore the tested 2.6.76 feature set, including five-image batching and existing shortcuts, with no pairing/setup requirement.
- Preserve history and settings. Baseline loopback binding, Host/Origin checks and safe rendering remain.

# Changelog

## 2.6.76 — maintenance candidate, 2 November 2026

- Preserved the five-image feature through three-image evidence batches, complete
  context synthesis, duplicate mapping, bounded retries and strict raster checks.
- Fixed provider key exhaustion, authentication fallback, malformed results,
  database connection cleanup and meaningful API status/error handling.
- Bound screenshot capture to its requesting tab/window; validated extension
  messages and added request-scoped MV3 keepalive cleanup.
- Corrected stationary badge opening, long Text Scan extraction, hidden executable
  text leakage, blocked-storage Stop and inaccurate shortcut help.
- Added local origin/Host protection and provider-secret redaction.
- Corrected Docker build context, full hashed dependency locking, complete-source
  packaging and release test coverage. Security-fixed Pillow 13 requires Python 3.11+.
- See the repair report for executed checks and remaining deployment limitations;
  this entry does not claim a published release or verified cloud credentials.

## Unreleased

- Reworked onboarding, configuration, API and architecture documentation from source.
- Added contributor checks, explicit release packaging, roadmap, and launch checklist.
- Made CI execute existing tests with failures enforced and read-only PR permissions.
- Fixed duplicate Compose environment mapping and included the practice page in Docker.
- Strengthened exclusions for credentials, history, and private local artifacts.

The original publication preparation identified itself as 2.6.6. No earlier public
release history was substantiated; these local maintenance versions do not imply
that tags or public releases have been created.
