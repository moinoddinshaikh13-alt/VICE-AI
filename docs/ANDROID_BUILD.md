# Building the VICE Android companion

The Android source is a Kotlin/Jetpack Compose project under `android/`.

## Build prerequisites
- Android Studio (current stable release)
- Android SDK Platform 35
- JDK 17
- Gradle 8.9 (the Android Gradle Plugin is 8.7.3)

## Build
1. Open Android Studio.
2. Choose **Open** and select the `android` folder inside the extracted VICE project.
3. If Android Studio asks to use a Gradle wrapper, configure Gradle 8.9. This source snapshot does not include a generated Gradle wrapper JAR.
4. Allow Gradle sync to download the declared Android/Kotlin dependencies.
5. Choose **Build → Build Bundle(s) / APK(s) → Build APK(s)**.
6. The debug APK is normally created at `android/app/build/outputs/apk/debug/app-debug.apk`.

If you have Gradle 8.9 installed on PATH, you can generate a wrapper from a terminal:

```bat
cd android
gradle wrapper --gradle-version 8.9
gradlew.bat assembleDebug
```

## Physical-device test
- Install the debug APK on an Android phone.
- Keep the phone and Windows PC on the same trusted private Wi-Fi.
- Start `start_companion.bat` on Windows. It defaults to localhost-only; choose **Y** to explicitly enable LAN access for Android, then allow Private networks only in Windows Firewall. Never allow Public networks or router port forwarding.
- Enter the PC LAN HTTPS address, certificate SHA-256 fingerprint and one-time pairing code in the Android app.
- Test connection, load apps, request a launch and verify that nothing happens until **Approve & execute** is tapped.
- Choose a small test file, review the confirmation dialog, and transfer it. Verify the file in `Documents\ViceTransfers` on Windows.
- Test Companion Stop and Resume.
- Revoke the phone from the Windows CLI and verify that the app can no longer authenticate.

## Important
The Android source has not been compiled or tested on a physical device in this development environment. Treat the first APK as a test build, not a production release. The companion service should remain restricted to trusted Private networks; do not port-forward it to the internet.


## 0.8.0 companion features
- **PC-to-phone download:** Create `Documents\ViceShare` on the PC and place only files you intend to share there. In the Android app, refresh the list and download a file. Downloads go into VICE's private app storage, not the public Downloads folder. Maximum 25 MB and SHA-256 is checked.
- **Notification access:** In the Android app, open Notification access settings and explicitly enable VICE. Android may show a security warning because notification access can expose private message contents. Only enable it if you trust the app and understand that permission. VICE keeps a capped local list on the phone and provides View/Clear controls; this release does not send notification content to the PC.
- **Build validation:** These additions have not been compiled with Gradle in the development environment. Run Gradle sync and assemble a debug APK before installing. Treat the first build as experimental.

## Additional physical-device checks
- Download a file from `Documents\ViceShare`; verify hash success and confirm a duplicate filename is not overwritten.
- Enable notification access, generate a test notification, view it locally, clear the history, and verify no notification text is sent to the PC.
- Revoke the paired phone on Windows and verify that both file listing and download requests fail.
