# Contributing

Thanks for helping Deskprint remember desktops.

1. Fork, branch, make your change.
2. Engine changes: keep it stdlib-only, allowlist + secret-scrub any
   new capture source, add a test in `tests/`.
3. App changes: frontend talks to the Rust bridge allowlist only;
   run `npm run typecheck`.
4. Run `python3 -m unittest discover -s tests` before opening a PR.
5. Describe what you verified, not just what you changed.
