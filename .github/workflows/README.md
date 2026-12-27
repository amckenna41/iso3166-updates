# Workflows used in iso3166-updates ⚙️

* `build_test.yml` - build and test the iso3166-updates application, running all unit tests.
* `deploy_test_pypi.yml` - after a successful test workflow run of a push to `main` (not a pull request), deploy the tested commit to test pypi server.
* `deploy_pypi.yml` - after the automatic deployment to test pypi server is successful (or a manual run with `confirm` set to `release`), deploy to pypi server, tag the release `vX.Y.Z` and redeploy the Vercel API.
* `auto_update_iso3166_updates.yml` - workflow run on a CRON schedule every 3 months (Jan, Apr, Jul, Oct) to export the latest ISO 3166 updates via the export pipeline, compare the output against the existing JSON, and automatically open a pull request if changes are detected.