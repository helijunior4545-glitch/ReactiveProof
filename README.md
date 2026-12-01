# ReactiveProof

Independent visual event-driven automation tooling for Reactive Omni. New product prototype, not affiliated with Reactive Network.

The landing links to one unified workbench at /studio/: templates, visual rule previews, session drafts, operator event discovery, cross-chain receipt correlation and deployment readiness. The public evidence section remains empty until a real receipt snapshot is published. No live transaction is claimed. The new Solidity core is in [omni/](omni/README.md). Imported RealmProof components remain in the repository for provenance and potential dependency reuse, but the former public Gno product routes are not exposed by the new URL configuration. See [provenance](docs/REACTIVEPROOF_PROVENANCE.md).

## Local preview

Install requirements in a virtual environment, then run:

```sh
python manage.py runserver --settings=realmproof.settings_local
```

Open http://127.0.0.1:8000/. The preview runs locally in the browser. Tests: `python manage.py test studio.test_reactive_ui --settings=realmproof.settings_local`. Solidity tests: `cd omni && forge test`.

See [activation guide](docs/ACTIVATION_GUIDE.md) and [public execution evidence](docs/PUBLIC_EXECUTION.md). CI tests exercise local contracts and mocked RPCs; funded deployment, actual callbacks and eligibility clarification remain pending. MIT license.
