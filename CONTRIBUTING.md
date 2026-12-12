# Asheville Soundcheck development and release

Codex and Gemini follow the same process. Start each task from the relevant repository's current main branch. Use a task branch and pull request so the other agent can resume from the branch and review the diff. In the PR, record the base commit, tests, preview URL when applicable, and any unverified behavior.

## Setup and tests

Collector, catalog publishing, and digest are in this repository. The Flask/Vercel web code lives in the private [asheville-soundcheck-web repository](https://github.com/kuroshhashemi/asheville-soundcheck-web). Clone it with an authorized GitHub account and use a topic branch there for frontend changes. Use the same PR and review process in both repositories. The private repo is connected to the existing Vercel project, and automatic branch previews have been verified. Production release automation has not been tested. Follow the approval steps below for production.

```sh
git clone https://github.com/kuroshhashemi/asheville-concerts.git
cd asheville-concerts
git switch -c work/short-description
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest test_price_collection test_price_refresh
```

For web changes use the same environment setup from the web project's root, using its own requirements.txt. Run `python build.py` after changing source components to regenerate tracked browser assets. Run `python -m unittest discover -s tests` and `python run_local.py` for the local browser preview. Review the intended diff and run `git diff --check` before handing it off. For collector changes outside pricing, run the matching test modules. Prefer fixtures and temporary databases for provider and digest tests. Keep local environment files, deployment metadata, secret values, and incidental test output out of PRs.

## Preview

- Collector: inspect test output and validate the proposed catalog on a disposable local copy. Use the Weekly new-show email workflow's explicit `preview` mode only when a hosted digest preview is needed. The Refresh concerts and Refresh web preview source workflows can publish to shared live storage. Treat them as production operations.
- Web: push the topic branch to the private web repo. Vercel builds the preview from that commit. For a manual preview, run `vercel deploy` from the web root linked to the existing Vercel project. Verify the preview URL, browse and filter the catalog, and exercise the changed feature. Confirm before testing workflows that write account data, refresh live sources, or send mail. Preview auth may require an approved OAuth callback and separately configured Preview environment variables. Record which paths were actually tested.

## Release

- Obtain approval for production changes. Record the approved Git SHA and the last known-good production deployment URL before release.
- Collector: merge the reviewed PR to `main`. To verify immediately, manually run **Refresh concerts** from `main`. The manual refresh skips the weekly digest. Check the collection, catalog publishing, and shared storage steps, then confirm the public app can read the fresh catalog. For provider changes report successful observations separately from HTTP refusals or other failures.
- Web: deploy the reviewed commit with `vercel deploy --prod` from the web root while linked to the existing Vercel project. Verify the production URL and affected functionality. Record the deployment URL and SHA in the PR or handoff. Check the Vercel production branch and auto-deploy settings before merging. A merge to the configured production branch can itself release the change, so obtain production approval before merging and verify the resulting deployment before considering a manual deploy.

## Rollback

- Collector: revert the faulty code commit through a new commit on `main`. Preserve the catalog, request ledger, and later unrelated commits. If live data needs correcting, run a verified manual refresh or restore a known-good snapshot using the existing catalog publish path after checking its contents and freshness. Verify the app reads the recovered snapshot. A Git revert alone does not roll back published data or sent mail.
- Web: use **Instant Rollback** in the existing Vercel project's dashboard, or run `vercel rollback <known-good-deployment-url>`. Check the production URL afterward and revert or fix the Git change so a future deployment contains the recovery. Vercel Hobby supports rollback to the previous production deployment. Confirm domain assignment when restoring normal releases.

[Vercel CLI deployment guide](https://vercel.com/docs/cli/deploy) · [Vercel rollback guide](https://vercel.com/docs/cli/rollback)
