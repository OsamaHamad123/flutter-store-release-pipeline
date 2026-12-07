# Flutter Store Release Pipeline

[![CI](https://github.com/OsamaHamad123/flutter-store-release-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/OsamaHamad123/flutter-store-release-pipeline/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Ship a Flutter app to the **App Store** and **Google Play** from one place, with
**Codemagic** doing the build and signing and **Fastlane** talking to the stores.

This is the setup I use to release client apps that are live on both stores,
cleaned up into a template you can copy. A tiny example app is included so every
file here is real and builds, not pseudo-config.

What you get:

- **One click per store.** Start `ios-release` or `android-release` in Codemagic and
  the build ends up in TestFlight or on a Google Play track.
- **Build numbers come from the stores**, not from a counter. The pipeline asks App
  Store Connect and Google Play for the highest build already uploaded and adds one,
  so "build number already used" never happens after a 40 minute build.
- **No signing files in the repo or on anyone's laptop.** The iOS certificate and
  profile are fetched with an App Store Connect API key; the Android keystore lives
  encrypted in a Codemagic environment group.
- **Release notes in git** (`release_notes/en-US.txt`), sent to TestFlight
  ("What to Test") and to Google Play.
- **Checks before money is spent.** Analyze and tests run first; the iOS lane fails
  in the first minute if the version is not above the one already live.
- **GitHub Actions CI** that validates all of this on every push, without any store
  secrets.

## How it works

```mermaid
flowchart LR
    dev["Developer<br/>bump version + release notes<br/>git push"] --> gh["GitHub<br/>CI: analyze, test,<br/>validate release config"]
    dev -- "start workflow<br/>(manual)" --> cm{{Codemagic}}

    subgraph ios ["ios-release (Mac)"]
        i1["analyze + test"] --> i2["fastlane: next build number<br/>from App Store Connect"]
        i2 --> i3["fetch cert + profile<br/>(ASC API key)"]
        i3 --> i4["flutter build ipa"]
        i4 --> i5["fastlane: upload_testflight"]
    end

    subgraph android ["android-release (Linux)"]
        a1["analyze + test"] --> a2["restore keystore<br/>from env group"]
        a2 --> a3["fastlane: next build number<br/>from all Play tracks"]
        a3 --> a4["flutter build appbundle"]
        a4 --> a5["fastlane: upload_play"]
    end

    cm --> i1
    cm --> a1
    i5 --> tf["TestFlight"] --> as["App Store<br/>(submit for review)"]
    a5 --> pi["Play internal track"] --> pp["Production<br/>(promote in Play Console)"]
```

## What's in the repo

| Path | What it does |
|---|---|
| [`codemagic.yaml`](codemagic.yaml) | `ios-release`, `android-release` and a cheap `ios-sanity` (unsigned build). Toolchain pinned. All manual. |
| [`ios/fastlane/Fastfile`](ios/fastlane/Fastfile) | `next_build_number` (latest TestFlight build + 1, refuses a version that is not above the live one) and `upload_testflight`. |
| [`android/fastlane/Fastfile`](android/fastlane/Fastfile) | `next_build_number` (highest versionCode across all tracks + 1) and `upload_play` with release notes. |
| `ios/fastlane/Appfile`, `android/fastlane/Appfile` | Bundle ID / package name, placeholders read from env. |
| [`scripts/bump_version.sh`](scripts/bump_version.sh) | `patch`, `minor`, `major`, `build` or `set X.Y.Z` in `pubspec.yaml`. |
| [`scripts/check_release_config.py`](scripts/check_release_config.py) | Validates `codemagic.yaml`, checks the bundle ID is the same in all 5 places, scans for committed secrets, checks release-note length. |
| [`release_notes/en-US.txt`](release_notes/en-US.txt) | Notes for this release (max 500 characters for Play). |
| `android/app/build.gradle.kts` | Release signing from `android/key.properties` (written by CI, gitignored). |
| `lib/`, `test/` | A minimal Flutter app and its tests. Replace with yours. |
| [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | `dart format`, `flutter analyze`, `flutter test`, release-config checks, Ruby syntax, ShellCheck. |

## Setup

You need this once per app. Plan an afternoon the first time; most of it is waiting
for Apple and Google.

### 0. Accounts

- **Apple Developer Program** (99 USD/year). An organization account needs a D-U-N-S
  number, which can take days. The **Account Holder** must accept the latest
  agreements in [App Store Connect](https://appstoreconnect.apple.com) > Business,
  or uploads fail.
- **Google Play Console** (25 USD once). New *personal* accounts must run a
  **closed test with at least 12 testers for 14 days** before they can publish to
  production. Organization accounts don't have this rule.
- **Codemagic** account, with this repo connected.

### 1. Use your own identifiers

Replace `com.example.app` everywhere (CI checks they all match):

- `codemagic.yaml`: `BUNDLE_ID` and `PACKAGE_NAME`
- `ios/fastlane/Appfile` and `android/fastlane/Appfile`
- `ios/Runner.xcodeproj/project.pbxproj`: `PRODUCT_BUNDLE_IDENTIFIER`
- `android/app/build.gradle.kts`: `applicationId`

Then run `python scripts/check_release_config.py`.

> The Android package name can never change after the first upload. Pick it carefully.

### 2. Create the apps in the stores

- **App Store Connect**: register the bundle ID in
  [Certificates, Identifiers & Profiles](https://developer.apple.com/account/resources/identifiers/list),
  then *Apps > + > New App* with that bundle ID.
- **Play Console**: *Create app*. Turn on **Play App Signing** (the default): Google
  keeps the app signing key, you only hold the *upload* key.

### 3. iOS secrets (Codemagic group `app_store`)

1. App Store Connect > *Users and Access* > *Integrations* > *App Store Connect API*
   > generate a key with **App Manager** access (Admin if it must create certificates).
   Download the `.p8` (you can only download it once).
2. Create a private key for the distribution certificate:
   `ssh-keygen -t rsa -b 2048 -m PEM -f cert_key -q -N ""`
   (If you already have an Apple Distribution certificate, export its private key
   instead. Apple allows only a few distribution certificates per team.)
3. In Codemagic > *Team settings* > *Global variables and secrets*, create the group
   **`app_store`** with these variables, all marked *Secret*:

| Variable | Value |
|---|---|
| `APP_STORE_CONNECT_ISSUER_ID` | Issuer ID shown above the keys list |
| `APP_STORE_CONNECT_KEY_IDENTIFIER` | Key ID of the key you created |
| `APP_STORE_CONNECT_PRIVATE_KEY` | Full contents of the `.p8` file |
| `CERTIFICATE_PRIVATE_KEY` | Full contents of `cert_key` |

### 4. Android secrets (groups `android_signing` and `google_play`)

1. Create an upload keystore (keep a backup in a password manager; losing it means
   asking Google for an upload key reset):

   ```bash
   keytool -genkey -v -keystore upload-keystore.jks -keyalg RSA -keysize 2048 \
     -validity 10000 -alias upload
   ```

2. Group **`android_signing`**:

| Variable | Value |
|---|---|
| `KEYSTORE_BASE64` | `base64 -w0 upload-keystore.jks` (macOS: `base64 -i upload-keystore.jks`) |
| `KEYSTORE_PASSWORD` | keystore password |
| `KEY_ALIAS` | `upload` |
| `KEY_PASSWORD` | key password |

3. Service account for the Play API: in Google Cloud, create a service account and a
   JSON key. In Play Console > *Users and permissions*, invite the service account's
   email and give it release permissions **for this app only**. Group
   **`google_play`**: `GOOGLE_PLAY_SERVICE_ACCOUNT_JSON` = the whole JSON file.

   Tip: give it permission to release to *testing tracks* only. Then a mistake in CI
   can never reach production; a person promotes the release.

### 5. First upload (Google Play needs one by hand)

The Play API cannot create the very first release of an app. Build a signed bundle
once and upload it in Play Console > *Testing* > *Internal testing*:

```bash
cp android/key.properties.example android/key.properties   # fill in real values
flutter build appbundle --release
# upload build/app/outputs/bundle/release/app-release.aab
```

Until the app is published, Play treats it as a *draft app* and accepts only draft
releases. Set `PLAY_RELEASE_STATUS=draft` in the `android-release` workflow vars
until then.

iOS has no such step: the first build can come straight from `ios-release`.

### 6. Run it

1. Start **`ios-sanity`** once. No signing needed; it proves the app compiles on a Mac.
2. Start **`ios-release`**. The build appears in TestFlight after Apple processes it.
3. Start **`android-release`**. The bundle appears on the internal track.

## Releasing a new version

```bash
scripts/bump_version.sh patch      # 1.4.2+17 -> 1.4.3+18
$EDITOR release_notes/en-US.txt    # what changed, max 500 characters
git commit -am "Release 1.4.3" && git push
```

Then start `ios-release` and `android-release` in Codemagic. When testers are happy:

- **iOS**: App Store Connect > your app > new version > pick the build > *Submit for Review*.
- **Android**: Play Console > *Internal testing* > *Promote release* > Production.

The build number in `pubspec.yaml` is only a floor. The pipeline uses
`max(pubspec build, highest build in the store + 1)`, so you never have to keep it in
sync by hand.

## Common store rejections and how to fix them

General issues I have run into or helped with when getting Flutter apps through review.

### App Store

| Rejection | Fix |
|---|---|
| **ITMS-90683: Missing purpose string** (camera, photos, location, microphone...) | Add the matching `NS...UsageDescription` to `ios/Runner/Info.plist`, written as a real reason ("to scan a receipt"), not "needed". A plugin can require a key even for a feature you don't use. |
| **ITMS-91053: Missing API declaration / privacy manifest** | Add `ios/Runner/PrivacyInfo.xcprivacy` with the required-reason APIs your app and plugins use, and update plugins to versions that ship their own manifest. |
| **Guideline 2.1: App Completeness** (reviewer could not log in, crash, empty screens) | Put a working demo account in *App Review Information*. Make sure the backend the review build talks to is up and has data. |
| **Guideline 5.1.1(v): Account deletion** | If users can create an account, they must be able to delete it from inside the app, not only by email. |
| **Guideline 4.8: Login services** | If you offer Google/Facebook sign-in, also offer Sign in with Apple (or another login that meets the guideline). |
| **Guideline 3.1.1: In-app purchase** | Digital content and subscriptions must use Apple's in-app purchase. Physical goods and services may use a normal payment gateway. |
| **Guideline 2.3: Accurate metadata** | Screenshots must show the real app, on the right device sizes; no placeholder text or "beta". |
| **Build number already used / version train closed** | Handled by this pipeline: the build number comes from App Store Connect, and the lane refuses a version that is not above the live one. Run `scripts/bump_version.sh patch`. |
| **Upload fails with an agreement error** | The Account Holder must accept the updated Apple Developer Program License Agreement. Nobody else can. |

### Google Play

| Rejection | Fix |
|---|---|
| **Target API level too low** | Play requires a recent `targetSdk` for new apps and updates. Upgrade Flutter (it sets `flutter.targetSdkVersion`) or set it in `build.gradle.kts`. |
| **Version code already used** | Handled by this pipeline: it reads the highest versionCode across *all* tracks. |
| **Wrong signing key** | The bundle must be signed with the *upload* key registered in Play Console. If it is lost, request an upload key reset in *App integrity*. |
| **Data safety form does not match the app** | Declare what every SDK collects (analytics, crash reporting, ads, location), not only your own code. |
| **Sensitive permissions** (background location, `QUERY_ALL_PACKAGES`, SMS, call log, all-files access, full media access) | Remove them if not core to the app (check the merged manifest, plugins add them), or fill in the permission declaration form with a video. |
| **Missing privacy policy** | Required for nearly every app. Host it on a public URL and add it in *App content* and inside the app. |
| **Production access blocked on a new personal account** | Run a closed test with 12+ testers for 14 days, then apply for production access. |
| **"Only releases with status draft may be created on draft app"** | The app was never published. Set `PLAY_RELEASE_STATUS=draft` until the first release is live. |

## Run the lanes locally (optional)

Everything Codemagic does can be run from a Mac (iOS) or any machine (Android) with
Ruby and Bundler, using the same environment variables:

```bash
cd android && bundle install
export PLAY_JSON_KEY_PATH=/path/to/service-account.json   # default: /tmp/play_service_account.json
bundle exec fastlane android next_build_number
```

## CI

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull
request: `dart format`, `flutter analyze`, `flutter test`, the release-config check,
Ruby syntax of the Fastfiles, ShellCheck and a test of the version-bump script. It has
no store credentials and never uploads anything.

## Need help?

I do this as a service: getting a Flutter app signed, through review and live on both
stores, and setting up this pipeline so the next release takes minutes.
Find me on GitHub: [github.com/OsamaHamad123](https://github.com/OsamaHamad123).

## License

[MIT](LICENSE)
