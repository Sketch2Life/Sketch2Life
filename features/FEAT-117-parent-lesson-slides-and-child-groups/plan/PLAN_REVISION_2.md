# FEAT-117 plan revision 2

## Owner request (2026-12-08)

"hiện bấm chọn giáo án ở đó xong thì nó ko chuyển qua session luôn mà phải bấm tay vào, fix lại cái đó, bấm vào thì
vào session luôn chứ ko phải bấm thêm nút, ngoài ra làm onl cái google đăng nhập ở mobile đi, có cấu hình firebase sẵn r mà"

## Root causes

- D. In the lesson library, "Dùng bài học này" only calls `setLesson`. It does not pick the child, set the topic or
  subject, or open the learning flow, so the parent has to press "Bắt đầu" and choose "Theo bài giảng" again. Once a
  lesson was chosen, the button was also disabled ("Bài học đã được chọn").
- E. Google sign-in shows "Google chưa được cấu hình" because `SKETCH2LIFE_GOOGLE_WEB_CLIENT_ID` and
  `SKETCH2LIFE_GOOGLE_ANDROID_CLIENT_ID` are empty. Firebase does have the Google provider enabled: `createAuthUri`
  with the public API key returns the provider's web client ID. The button uses the browser flow of
  `expo-auth-session`. That flow needs an Android OAuth client with a custom-scheme redirect, and Google no longer
  allows that by default.

## Changes

- D. Library "Dùng bài học này" starts the session with the lesson:
  - With a child selected, it runs the same checks as "Bắt đầu" (active run, child allowed), then opens the idea step
    with the lesson's topic and subject filled in.
  - With no child selected, it keeps the lesson pending, opens the child list, and the session starts with that
    lesson once a child is chosen.
  - The button is not disabled in the library.
- E. Google sign-in uses the native `@react-native-google-signin/google-signin` (13.x) with the Firebase web client ID
  (`SKETCH2LIFE_GOOGLE_WEB_CLIENT_ID`, kept only in the ignored workspace root `.env`, per the owner).
  - The Google ID token still goes through Firebase `accounts:signInWithIdp`, which is unchanged.
  - The button needs only the web client ID.
  - Android needs an Android OAuth client for package `com.sketch2life.parentexpo.dev` and the signing SHA-1 in the
    same Firebase project. If it is missing, Google returns DEVELOPER_ERROR, and the owner has to add the SHA-1 in
    the Firebase console.

## Acceptance

- D. In the library, tapping "Dùng bài học này" lands on the idea step of a session for the selected child, with no
  further tap.
- E. On the emulator, "Tiếp tục với Google" opens the Google account chooser, and a chosen account signs in as parent.
- Mobile tsc, vitest and the UI copy check pass. The security validator passes. No client ID is committed.
