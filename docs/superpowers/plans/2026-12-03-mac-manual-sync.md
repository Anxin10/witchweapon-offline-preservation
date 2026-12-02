# Mac play and manual save synchronization

**Goal:** Install a clickable Mac game and a manual two-way save tool for this user's existing iPhone LiveContainer game.
**Accepted design:** User selected shared progress with manual synchronization. Reuse the working Husk Mac runtime, original bundled APK and mouse-to-touch input. Transfer save data only. Keep game resources local on both devices. Back up destination data before replacing it. Require both games closed for normal synchronization; never kill the phone game or overwrite its active save.
**Files:** macos-port/host.m (window/input), launch.py (environment/lock), sync.py (validated backup/transfer), sync-ui.m (direction and results), build.py (local bundle installation), test_sync.py (save integrity/backup failure cases).

- [x] Build Mac window with mouse input, close/quit and sound, without periodic screenshots or test input.
- [x] Implement manual synchronization with backup, validation, busy checks and readback verification.
- [x] Install both apps in ~/Applications and links on Desktop; seed Mac from a consistent read-only phone snapshot, without modifying phone progress.
- [x] Verify build, targeted sync integrity tests, actual Mac launch and mouse input; document limits of phone upload verification.

Ruling: Existing user request to proceed without repeated planning questions applies. The accepted manual-sync choice is the design authorization. No new feature approval round is required.

Validation: final native build succeeded; 10 sync safety tests pass on /usr/bin/python3 (3.9.6). Mac game loaded the iPhone role and mouse input entered the main scene. Sync UI refused a transfer while Mac held the game lock. Phone save was not overwritten; live reverse transfer remains explicitly unverified. Fresh review findings on partial local saves, interrupted phone transfers and rollback verification were fixed with regression tests.
