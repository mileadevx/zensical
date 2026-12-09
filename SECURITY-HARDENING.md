# Zensical security hardening patch

**Status:** source-level implementation, not production-validated. The earlier complete audit plan could not be recovered; this patch addresses the issues verified directly in the repository source, not a claimed reconstruction of every original plan item.

Upstream: https://github.com/zensical/zensical

Baseline: `2cd59ec47eed985c72fae67620c9ec3c372facbb` (master, 2026-12-05 UTC).

The original 12-file patch is applied on top of fork commit `2f2d4afdba3adf78b12667fc5fb05adf0907e42f` in the dedicated security branch. The default branch remains untouched. Patch SHA-256: `1228b9e1e60da70ba09f0f46c872e7191fdfd05c05e264ae6edba60cde1e6dfb`.

## Changes

| Area | Source evidence at baseline | Implementation |
|---|---|---|
| Download permission bypass | `crates/zensical/src/compat/mkdocs/plugin/privacy.rs:335-372`; `python/tests/integration/test_privacy.py:500-519` | Include patterns no longer override `assets_fetch=false`. Include-before-exclude behavior is retained when fetching is enabled. |
| Implicit downloads | `python/zensical/config.py:2280-2295`, `:1423-1429`; `python/zensical/extensions/include_markdown.py:42-52` | Privacy-plugin asset fetching and include-markdown URL downloads default to false. Explicit trusted project settings can enable them. |
| Cache and graph identity | `crates/zensical/src/compat/mkdocs/plugin/privacy/download.rs:108-159,205-241`; `privacy.rs:374-423,555-559` | Separate the legacy glob selector from the storage identity. SHA-256 of the entire fragment-free request URL prefixes the storage key. HTTP/HTTPS, query and normalized-path aliases no longer share cache/output identity merely because their legacy selectors match. Same-request fragments still deduplicate. |
| Protocol-relative requests, redirects and credentials | `privacy/download.rs:152-159,223-230`; `privacy.rs:133-137`; `social/font.rs:85-88,141-186` | Scheme-less remote URLs use HTTPS, URI userinfo is rejected, automatic redirects are disabled, non-2xx responses are rejected, and the Google Fonts client enforces HTTPS. Explicit HTTP assets remain supported for compatibility. |
| Logging exposure | `privacy.rs:344-369,403-410`; `privacy/download.rs:223-230` | Omit full remote URLs from normal download and warning messages. This does not guarantee complete redaction of all lower-level error strings. |
| Container runtime | `Dockerfile:84-107` | Runtime UID/GID 10001, writable owned default work directory and home. Container bind mount permission requirements change. |
| Generated GitHub Actions workflow | `python/zensical/bootstrap/.github/workflows/docs.yml:7-29`; `python/zensical/main.py:163-169` | Separate build/deploy jobs, grant write/OIDC permissions only to deploy, turn off checkout credential persistence, pin all five actions to commit SHAs, pin Python minor, render the installed Zensical version into the generated package requirement. |
| Regression tests | `python/tests/integration/test_privacy.py`, `python/tests/unit/test_privacy_config.py`, `python/tests/unit/extensions/test_include_markdown.py` | Report-only mode with matching and empty include lists, redirect prevention, HTTPS protocol-relative URLs, cache identity separation, explicit remote-include opt-in, updated relative CSS references, and a new generated-workflow permissions/pinning test. |

The legacy eight-character SHA-1 query suffix remains only in the compatibility selector and readable filename. It is not the storage/cache identity. Old cache entries will not be reused under the new layout.

The ureq 3.4.0 config API was checked against https://docs.rs/ureq/3.4.0/ureq/config/struct.ConfigBuilder.html. Setting max redirects to zero returns the original response instead of following the Location header; explicit non-2xx rejection is therefore necessary.

## Review on a clean checkout

```sh
git clone https://github.com/mileadevx/zensical.git
cd zensical
git switch security/zensical-hardening
git diff master...HEAD --stat
git diff master...HEAD --check
```

The fork head was seven commits ahead of the original audit baseline; none of those commits modified the patch's files. All original patch hunk contexts were checked against the fork head before creating the commit. Preserve unrelated work and use a separate worktree for validation.

## Required validation before merging

Run in an isolated development environment without production secrets. Use the repository-pinned Rust toolchain, committed lockfiles and approved dependency sources.

```sh
uv sync --locked --all-groups
cargo fmt --all
uv run --locked --no-sync ruff format \
  python/zensical/config.py python/zensical/main.py \
  python/zensical/extensions/include_markdown.py \
  python/tests/integration/test_privacy.py \
  python/tests/unit/test_privacy_config.py \
  python/tests/unit/extensions/test_include_markdown.py \
  python/tests/unit/test_bootstrap_security.py
cargo fmt --all --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace
uv run --locked --no-sync maturin develop --locked
uv run --locked --no-sync ruff check --no-fix-only .
uv run --locked --no-sync ty check .
uv run --locked --no-sync pytest \
  python/tests/integration/test_privacy.py \
  python/tests/unit/test_privacy_config.py \
  python/tests/unit/extensions/test_include_markdown.py \
  python/tests/integration/test_include_markdown.py \
  python/tests/integration/test_social.py \
  python/tests/unit/test_bootstrap_security.py
uv run --locked --no-sync pytest
```

Test the built image and generated workflow independently:

```sh
docker build -t zensical:hardening .
docker image inspect zensical:hardening --format '{{.Config.User}}'
docker run --rm --entrypoint id zensical:hardening
```

Expected image user: `10001:10001`; UID/GID must not be 0. Verify build/serve with a writable bind mount (or a deliberate UID/GID override with a writable HOME). Do not grant the container root or Docker socket access to solve permission problems. For preview on a development machine, publish only loopback, e.g. `-p 127.0.0.1:8000:8000`.

For the GitHub Pages scaffold, generate a disposable project with the locally built Zensical CLI. Check that the generated workflow contains no unresolved version placeholder, the version is available in the approved package source, all action references are immutable SHAs, build has no OIDC or Pages write access, and deploy depends on the build artifact. Test a deployment in an isolated test repository; do not use production Pages environments until verified.

## Migration and privacy semantics

- Privacy plugin is report-only by default. To localize external assets deliberately, set `assets_fetch: true` and a narrowly scoped `assets_include` allowlist. Report-only does not eliminate visitor-side network requests; original URLs remain in generated HTML. Use approved local assets and an explicit browser CSP for offline/private deployments.
- Include-markdown URL downloads are now opt-in. If native Snippets has an explicitly configured `url_download`, that setting can still enable downloads. Do not enable either remote inclusion feature for untrusted Markdown or configs.
- Protocol-relative asset URLs now use HTTPS. Automatic redirects are rejected by both patched Rust download clients. Existing assets served only through redirects must be updated to a reviewed direct URL. Social font downloads may fail if Google changes its endpoint behavior.
- Output/cache paths for downloaded assets change. Rebuild generated output and check links, CSS, JS and caches; retain a backup of any previous output required for rollback.
- Existing generated projects are not automatically rewritten. The patch affects new scaffolds. Existing workflows must be migrated explicitly.
- The package version pin is not a full hashed dependency lock. A development/pre-release version absent from the approved index will fail installation rather than silently install a different version.

## Verified in this environment

- GitHub connector read the exact commit and verified 45 replacement anchors against its source; one additional CSS-test hunk was checked against the baseline source lines, and one new test file was added.
- `git apply --stat` and `git apply --numstat` successfully parsed the complete 12-file patch.
- The new workflow YAML parsed and the intended job permissions, five immutable action references and checkout credential setting were structurally verified.
- The new Python regression test passed `ast.parse`.

## Unresolved / release blockers

The full original audit prompt was unavailable. The corrected fork `mileadevx/zensical` has write access. The original patch was applied using exact hunk context matching against the fork's current head through the GitHub API. The local environment could not resolve github.com and did not have cargo, so no complete local checkout, Rust compilation, full unit/integration run, Docker build, or artifact publication was performed. The patch is not production-ready until those gates pass.

Further hardening not covered by this patch:

- **SSRF and outbound egress:** direct fetches to arbitrary destinations remain possible with explicit download opt-in. A full fix requires destination policy for all network clients, DNS/IP validation at connect time, proxy policy, and OS/container-level egress enforcement. Automatic redirect prevention is not a complete SSRF solution.
- **Trusted config execution and file access:** the MkDocs-compatible YAML loader (`yaml.Loader`), dynamic Python imports, macros, extensions, local include and template behavior are not an untrusted-input sandbox. Review and constrain these features with a separately designed trusted-configuration mode. Build untrusted projects only in an isolated environment with no secrets and minimal filesystem access.
- **Browser-side telemetry and third-party assets:** the pinned `zensical-ui==0.0.44` package and its transitive/browser assets need a separate source, wheel and generated-site audit. Social font downloads still make an HTTPS request on an uncached family when that plugin is enabled. No assertion of zero telemetry, no malicious intent, or zero egress can be made from this review alone.
- **Supply chain:** review the committed Cargo/uv locks, git-pinned dependencies, built wheel contents, source-to-artifact provenance, dependency advisories and SBOM; replace or verify the Docker `curl https://sh.rustup.rs | sh` bootstrap via independently pinned installer artifacts/checksums. Generated-project transitive dependency lock/hash enforcement remains outstanding.
- **Privacy/logging:** validate that errors, debug traces, generated configuration, build artifacts and dependency tooling never expose secrets. The direct message redactions in this patch are not a system-wide redaction policy.

Do not deploy as a hardened production service based solely on this source patch. Require the complete original plan (if available) and the above verification gates before declaring completion.
