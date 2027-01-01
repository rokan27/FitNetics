# FitNetics Changelog

All notable changes across immutable versioned releases.

## [5.2.0] - 2027-01-01 (Build 21)
### Security & Correctness (Phase 1)
- Removed password-reset and email-verification token exposure from all HTTP responses (`/api/auth/request-reset`, `/api/auth/verify-email/request`, `/api/admin/users/<id>/reset-password`). Added optional SMTP delivery (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM`, `SMTP_USE_TLS`); returns HTTP `503` when SMTP is not configured and identical responses whether or not an account exists.
- Replaced UTC `toISOString().slice(0, 10)` local-day logic in `app.js` and `local-api-shim.js` with local calendar dates (`localDateIso()` / `todayIso()`), sent `X-Client-Date` on requests, fixed `copy_yesterday_meals()` to accept `log_date`, and added `/api/food-logs/copy-yesterday` to the offline shim.
- Removed silent first-user / guest-upgrade promotion to `super_admin` when `AURAFIT_ADMIN_EMAIL` is unset.
- Added production `AURAFIT_SECRET` startup check (`configure_app_secret()`) and hardened `UPDATE`/`SELECT` ownership scoping.
- Added `pytest` suites (`tests/test_phase1_security.py`, `tests/test_phase4_polish.py`).

### Declutter & Information Architecture (Phase 2)
- Simplified mobile navigation to 4 tabs (**Today**, **Food**, **Workouts**, **Progress**) plus profile icon for **Settings**.
- Cut **Today** mobile scroll height from `3967px` down to a focused daily view (date switcher, one calorie summary, three macro bars, water, four meal sections with **+ Add**).
- Added the **Add Food** bottom sheet with autofocus search, favourites/frequent/recents first, barcode scanner, custom food, **Copy yesterday**, 1-tap logging, and **Undo** toast.
- Reorganized **Settings** into compact grouped sub-pages (**Profile and goals**, **Appearance**, **Account and security**, **Data**, and **More** for challenges, grocery planner, and Bluetooth heart rate). Removed All Tools grid, vibe strip, layout toggles, 4-palette/logo pickers, Simulate Watch Sync, LAN URL on web, and test notification button.
- Added real `has_weight_log` detection and single-line empty states for charts with no data.

### Visual Design & Smoothness (Phase 3)
- Unified Light (`#F8F9F8` / `#FFFFFF` / `#0D7A5F`) and Dark (`#0C0F0E` / `#151A18` / `#2ED3A2`) palette with WCAG AA/AAA contrast, `44px` minimum touch targets, `16px` inputs, `44px` calorie hero, visible `:focus-visible` outlines, and safe-area padding.
- Replaced card-heavy Today stacking with flat hairline dividers; removed decorative gradients and jargon (`Standard`, `On (authenticator app)`, `Activity saved`).
- Removed seeded fake challenge competitors (`Rohan Verma`, `Priya Nair`, `Kabir Mehta`).
- Added shared `150–220 ms` ease-out motion tokens, GPU `scaleX` macro bars, meal row enter/collapse animations, swipe-down bottom sheet dismissal, back-button overlay closing, slim offline strip, inline error Retry box, and optimistic UI with rollback on save errors.

### Feature Polish (Phase 4)
- Fixed onboarding detection for new guest/registered accounts, suppressed stacked update popups on first launch, and routed onboarding completion/skip straight into opening the Add Food sheet.
- Added `roti` (`35g`) alongside `katori` (`150g`), `glass` (`250ml`), and `piece` across backend, web, and offline shim with smart Indian dish defaults.
- Replaced the bulky guest banner with a slim single-line dismissible reminder with verified full data carryover on account upgrade.

## [5.1.0] - 2026-12-25 (Build 20)
### Added & Improved
- **Selectable Dual-Mode Brand Logos (4 Styles × Light/Dark/Auto):** Users can switch between `Sage`, `Paper`, `Cream`, and `OLED` FitNetics emblems in Light, Dark, or Auto brightness inside both **Themes & Hub** and **Settings -> Appearance** (syncing live across header, sidebar, `/admin`, and browser favicon).
- **Dynamic Animations & Interactive Sparkline:** Smooth tab view slide-ins, spring modal transitions, animated SVG Calorie Ring sweep, smooth numeric count-ups on calorie metrics, and interactive 7-Day Sparkline point hover readouts + click-to-jump.
- **Android Adaptive & Density Launcher Icons:** Updated Android vector `ic_launcher_fg.xml` / `ic_launcher_bg.xml` and `mipmap-*` PNGs to the FitNetics Sage Monogram.

## [5.0.1] - 2026-12-25 (Build 19)
### Added & Changed
- **Minimal Food Search Bar:** Removed cluttered cuisine/category/sort dropdowns, regional filter pills, and partial-keystroke recent search chips for a cleaner DayMark food search experience.
- **Optional FatSecret OAuth 2.0 Backend Integration:** Added server-side FatSecret Platform API (`FATSECRET_CLIENT_ID` / `FATSECRET_CLIENT_SECRET` via `.env`) alongside Curated DB, USDA, and Open Food Facts.

## [5.0.0] - 2026-12-25 (Build 18)
### Added & Changed
- **Rebranded App to FitNetics:** Updated consumer UI, standalone `/admin` console, `/privacy` page, desktop launcher, PWA manifest/icons, Android launcher label (`FitNetics`), and release artifacts (`FitNetics-PlayStore.aab`, `FitNetics-*.apk`).
- **DayMark Editorial Redesign & 4 Themes (`Paper`, `Cream`, `OLED`, `Sage`):** Added `Newsreader` serif display headings paired with `Inter`, twin dark/tinted Hero Focus cards, Today's Vibe mood selector synced per date, 7-day interactive weekday sparkline trend card, All Tools square tile launcher, and tactile Palette Hub sheet.
- **Weekly Wrapped & Share Today's Card:** Added 4-slide Weekly Wrapped recap modal powered by live SQLite metrics and a Story PNG snapshot generator.

## [4.0.0] - 2026-12-20 (Build 17)
### Added
- **Standalone Protected Admin Console (`/admin`):** Real-time application KPIs, 14-day DAU/Registration Chart.js analytics, User Directory & Detailed Inspector (sessions, login events, food/workout stats — zero password/hash exposure), Suspend/Reactivate, Admin-initiated Password Reset token workflow, Role Management (`super_admin`, `admin`, `support`, `user`), Release Manager, Announcements Composer, System Settings, and immutable Audit Log.
- **Account Security & Privacy Hub:** TOTP Two-Factor Authentication (`setup`, `enable`, `disable`, login verification), Email Verification flow, Password Reset tokens with session revocation, Brute-force login lockout (5 failed attempts), GDPR Self-Service Account Deletion (`DELETE /api/auth/account`), safe PNG/JPEG/WebP avatar uploads, and `/privacy` page.
- **Personalization & User Experience:** Welcome hero summary card with meal quick-add actions, dietary preference (`omnivore`, `vegetarian`, `vegan`, etc.) & declared allergy warnings across food searches, In-App Notification Center drawer (`#notif-bell-btn`) + Maintenance Banner, and mandatory/optional App Update modal (`#update-modal`).
- **Android Play Store & Direct APK Flavor Split:** Separate `playStore` flavor (`AuraFit-PlayStore.aab`, targetSdk 35, R8/ProGuard enabled, `AppUpdateManager`, no `REQUEST_INSTALL_PACKAGES`) and `direct` flavor (SHA-256 + package cert verified self-updater, multi-ABI APKs).
- **Security & Compliance Docs:** Added `SECURITY_AUDIT.md`, `PRIVACY_POLICY.md`, and `PLAY_STORE_CHECKLIST.md`.

### Removed
- Removed hardcoded demo account credentials and `seed_demo_account` logic completely.

## [3.0.0] - 2026-12-19 (Build 16)
- Complete UI/UX redesign (Linear/Apple Health layout, fixed sidebar stretch, Settings page with persistent toggles & metric/imperial support).
- Global + Regional Indian food search engine (fuzzy matching, Hindi/regional transliteration, USDA + Open Food Facts verification badges).
- Rebuilt real Ingredient Recipe Builder with unit conversion (grams, ml, pieces, cups, katori, glass) and dynamic serving math.
- Removed OpenRouter integration completely.

## [2.0.0] - 2026-12-18
- Initial multi-ABI Android APK build pipeline, onboarding BMI wizard, barcode scanner, and wearable sync.
