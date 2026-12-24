# Maintaining the Ichinose fork

This fork follows upstream stable releases while keeping project sponsorship and
donation surfaces disabled and installation/update URLs pointed at
`Ichinose520122/3x-ui`.

## Upstream sync policy

The v3.13.0 integration includes the Xray v26.12.22 outbound migrations
and JSON subscription changes. The v3.12.4 backports through upstream
`642e6d0b` are recorded in the merge history.

- Keep the fork's existing certificate flow. Omit the upstream IP certificate
  lifecycle and its installation helpers.
- Keep the existing Ookla speed test and omit LibreSpeed.
- Keep the chocolate4u Iran rule sources consistent in the server, installer
  menu, Docker and release packages. Preserve the bundled IR and RU databases.
- Check shared traffic and numbering against raw, JSON and Clash subscriptions
  after any changes to the subscription renderer. Confirm that the OpenAPI
  output excludes the sponsors route.

## Sponsor sources

`internal/web/service/panel/sponsor.go` and its upstream test file are retained
with the `upstream_sponsors` Go build constraint. Normal builds exclude both
files, so the sponsor fetcher is not compiled into released binaries. Keeping
the original source below that constraint allows upstream edits to merge without
repeated modify/delete conflicts.

Do not pass `-tags upstream_sponsors` or add that tag to `GOFLAGS`. The Linux and
Windows release builds reject inclusion of the sponsor backend.

Sponsor frontend components, navigation, HTTP routes, translations, generated API
entries, donation links and funding metadata remain removed. Retaining the
backend source does not restore those surfaces. MTProto users' own ad-tag setting
is protocol functionality and remains available.

## Fork regression checks

- Verify the published tag and its Linux archives in this repository before
  changing the pinned installation example in all eight READMEs. Keep the
  default README identical to the Simplified Chinese version.
- Preserve `finalmask.quicParams.udpHop.manageServerPorts` across the frontend
  schema, form and backend. Check the inbound conflict validator, the background
  reconciliation job, the Docker nftables package and the Compose capabilities.
  The switch defaults to off. See the [inbound guide](content/docs/en/config/inbounds.mdx).
- Run `go test ./internal/sub ./internal/hy2hop` after merging. Verify one
  client on two inbounds in raw, JSON and Clash. The first link per inbound
  can show the shared usage. The subscription header counts the quota once.
  An unnamed second inbound inherits the first visible label with `#2` appended
  before the usage fields. Numbers follow the client's visible inbound order.
  Repeated hosts, distinct credentials sharing a subscription ID and the
  dedicated information node retain their own display rules.
- The Fork regression tests workflow checks the nftables lifecycle in isolated
  Debian 12, Debian 13 and Ubuntu 24.04 containers on the runner kernel. Run the
  tagged test only in a disposable network namespace.
- Docs CI continues to validate the documentation. Pages deployment is manual.
  Before dispatching it, enable GitHub Pages with GitHub Actions as the source
  and set `NEXT_PUBLIC_SITE_URL` to the site's public origin.

## Updating

1. Fetch the upstream stable tag into a separate ref, such as
   `refs/tags/upstream-v3.13.0`, and merge that ref into this fork's `main`.
2. Preserve the build constraints above, removed sponsor/donation surfaces, and
   this fork's download URLs and stable release workflow when resolving conflicts.
   Check new upstream files and routes for new sponsorship integrations.
3. Run frontend type checking, lint, affected tests, and the production build.
   Regenerate schemas/OpenAPI if their sources changed.
4. Push the tested release commit to this fork's `main` with the stable version
   in `internal/config/version`. Check that the remote tip is the intended commit.
5. From the repository root, run `python3 scripts/ensure_release.py --create-tag vX.Y.Z`
   with the matching version, Python 3.10+ and an authenticated GitHub CLI.
   This creates the tag on the remote main commit and checks both build queues
   even when GitHub delivers no automatic events. It never moves existing tags.
   Publication waits for backend tests, all eight platform builds and checksums.

## Missing release runs

Tag pushes normally trigger `release.yml` and `docker.yml`. The separate
`Check stable release triggers` workflow checks tag creation and runs every
six hours when scheduled workflows are available. It only considers the current
main commit, a matching version tag and a commit age of at most 48 hours.
After a grace period it rechecks the refs and queues only missing workflows.
Failed or cancelled runs require review. A dev build on main does not count.

Run `python3 scripts/ensure_release.py` for a read-only check. Pass `--dispatch`
to recover missing builds of a recent tagged main commit from a maintainer
machine if GitHub's automatic events are unavailable. The script targets
`Ichinose520122/3x-ui` and does not change repository permissions.

Existing script installations can use this fork's `update.sh` in place after the
new stable release is published. Upstream changes are not synchronized
automatically.
