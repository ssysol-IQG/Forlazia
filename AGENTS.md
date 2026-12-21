# Forlazia release workflow

GitHub is authoritative. Confirm the remote is `ssysol-IQG/Forlazia`, inspect
local changes and remote branches, preserve local work and submit feature
branches through pull requests into `main`. Keep this lore site separate
from the Iron Quill Games website and the playtesting Worker.

## Review

Run `python3 tools/check_site.py` with Python 3 and Node installed. It runs
`node --check` for the site scripts. Add each new public file explicitly to
`.assetsignore`. Review any new routing files, including a root `_redirects`,
and preserve them during staging. Keep tools, documentation, credentials,
hidden files and repository metadata private except for the public
`.well-known/security.txt`.

Cloudflare Workers Builds runs `python3 tools/check_site.py` on main.
Branch builds run `npx wrangler versions upload` for preview only. Confirm
those commands before merging, especially after Cloudflare setup changes.
Avoid merging the older autoconfiguration PR that would reset these commands.

## Production

Only an explicit release request authorizes production. A push, merge or
successful preview alone never authorizes promotion.

1. Fetch GitHub main, record its full SHA and create an isolated checkout.
   Use a new temporary directory and keep the working copy untouched.

   ```sh
   git fetch origin main
   sha=$(git rev-parse FETCH_HEAD)
   dir=$(mktemp -d)
   git worktree add --detach "$dir/site" "$sha"
   cd "$dir/site"
   git status --porcelain
   python3 tools/check_site.py
   npx wrangler deploy --dry-run
   ```

2. Stop on any failure or dirty checkout. Confirm the connected build
   commands, active deployment and version with the dashboard and
   `npx wrangler deployments list`. Record the previous version for rollback.
   Check the diff from the last released SHA and reconcile unexplained
   production changes through GitHub unless a rollback was requested.
   Preserve the existing static Worker `forlazia`, its runtime settings,
   forlazia.com and www.forlazia.com. Use the checked-in Wrangler config.
3. Upload once with `npx wrangler versions upload --message "GitHub $sha"`.
   Record its version ID and preview URL. Verify all allowlisted files,
   private path exclusions, legacy gameplay and heroes redirects, desktop
   and mobile navigation, game links, newsletter anchors and the real
   MailerLite popup. Do not submit forms. Resolve failures before promotion.
4. Recheck `git ls-remote origin refs/heads/main` and the active deployment.
   Reassess if either changed. Set `version` to the exact tested version ID.
   Promote with `npx wrangler versions deploy "${version}@100%" --message "GitHub $sha"`.
5. Verify both production hosts and the active version. Report the SHA,
   deployed and previous version IDs, checks and any failures. For an
   authorized rollback, promote the recorded previous version at 100% and
   repeat verification. Remove the temporary worktree from the original
   repository with `git worktree remove "$dir/site"` once finished.

## Initial production baseline

GitHub's Workers Builds check maps commit
`c4a5133e6ceb4a05504bd9351fc88f9d21babeb0` to Cloudflare version
`fbb9171f-7e42-4390-b56a-7b0825125be5`. All 35 public files matched
the apex site after excluding Cloudflare-injected markup on 2026-12-20.
Recheck the live version for every release.
