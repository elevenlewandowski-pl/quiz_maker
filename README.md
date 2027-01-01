# Quiz Maker and AFK Bot transfer

The Quiz Maker and bot can be moved together to another Windows computer without relying on the original Windows profile path.

## Copy the app

Keep the two folders beside each other:

```text
YourFolder\
  Quiz Python\
  bot\
```

Copy the contents of both folders, including the Quiz Maker JSON data files and the bot's `settings.json`, `bot-profiles.json`, and `bot-profiles` folder if present. Those files hold the shared quizzes, accounts, and bot profiles. Keep the folders private because bot authentication passwords are stored locally.

Do not rely on the old `.venv` or `node_modules` folders when moving to another computer; they are machine-specific. The launcher creates or repairs the Python environment and installs missing bot dependencies. Install Python 3 and Node.js LTS on the new computer first.

## Start it

- Run `Quiz Python\start.bat` to start both apps locally.
- Run `Quiz Python\start-public-access.bat` to also create a temporary public URL for other computers. Keep the host computer and launcher window running; the URL changes each time. Cloudflared must be installed for this option.
- Sign in and open `/phone-app/` to install the responsive Quiz Maker PWA. It detects phone browsers, shows account details, and links to quizzes, groups, leaderboards, Multiplayer, and (for Quiz Creator, Teacher, Admin, or Owner accounts) the complete quiz editor. Multiplayer rooms can be joined and hosted from a phone; hosting requires a Teacher, Admin, or Owner account. Its install scope covers the whole Quiz Maker, so those pages stay in the installed app. Admin and Owner accounts also get bot controls; other roles cannot see or call the bot controls.
- The PWA can share/copy its current URL. Open that same reachable HTTPS URL on your phone; `localhost` on the phone points to the phone itself. On Android, install it from Chrome. On iPhone, use Safari's **Share → Add to Home Screen**. The app shell and static assets have an offline fallback, but quiz, account, and bot features need an internet connection.
- The phone app manages quizzes, bot status, shared bot profiles, and bot chat/commands. It does **not** control the Windows desktop. For full desktop control, use RustDesk from its official site and leave the PC set to approve each connection; do not enable unattended access.
- Signed-in players earn 1 coin per correct answer and a 4-coin bonus for a saved non-practice quiz result. The Shop sells account-bound themes and avatars. Economy data is saved in `economy.json`; back it up with the other Quiz Maker JSON data.
- Quizzes, group listings, group pages, and leaderboards are public. Anyone can play without signing in and save a named score to the leaderboard; guest scores do not earn coins or account achievements. Quiz Creator accounts can create and edit their own quizzes; Group Manager accounts can create groups. Teachers can do both, while Admins and Owners retain their existing permissions. Bot controls remain Admin/Owner-only.
- Groups can contain subgroups with unlimited nesting. Group Managers and Teachers can create subgroups from a group's page; Admins can remove a group, which moves its quizzes and direct subgroups to its parent. Admins can also set quiz limits in the Admin panel: defaults are 20 questions and 6 answers per question, configurable up to 100 questions and 20 answers. These settings are stored in `quiz_settings.json`; back it up with the other Quiz Maker JSON data. Existing larger quizzes remain editable without adding more questions or answers than they already have.
- Admins can add or remove public Change Log entries and send announcements to signed-in players currently online. Announcements disappear after 30 seconds and are not delivered to players who were offline when sent. Kicks and bans show a brief flashing notice before the player is sent to sign-in. The phone app includes tabs for quizzes, groups, updates, and settings; bot controls are restricted to Admin and Owner accounts.
- The Owner-only **Nuke quiz data** control first creates a timestamped ZIP in the app's `backups` folder, then clears quizzes, groups, Multiplayer rooms, and both leaderboards. It preserves accounts, coins, chat, and settings. Do not move backups into Windows system folders such as System32.
- The Options page lets each browser choose English (default), Polish, Japanese, German, Spanish, or French. The selected language is stored on that device and also applies to the phone app, quiz groups, Change Log, and quiz mode labels.
- Admins can choose built-in icons for quizzes and the phone app in the Admin panel. Quiz icons also appear in the quiz editor. App icon choices are shared with everyone on that server and saved in `site_ui.json`; the installed Android APK's launcher icon itself remains part of the APK.
- Open **Change Log** from the main navigation or the phone app's **Updates** tab to see recent Quiz Maker changes. Admins can publish or remove entries in the Admin panel; entries are saved in `change_log.json`.

The bot folder is found relative to the launcher. If you store it elsewhere, set the Windows environment variable `AFK_BOT_DIR` to that folder before launching.

Copying the folders makes a snapshot; later changes on the old computer do not automatically sync to the new one. To have multiple computers use one shared live copy, run the public-access launcher on the host computer and share its URL instead of running separate copies.

## Android APK

The installable Android app is `QuizMaker.apk` in the Quiz Python folder. It opens the complete phone app in a secure WebView and asks for the current Quiz Maker HTTPS address the first time it starts. The address is saved on that phone and can be changed with **Server**; temporary tunnel URLs may change when the tunnel restarts. The Quiz Maker server must be running and reachable over HTTPS.

On Android, transfer `QuizMaker.apk` to the phone, open it, and approve installation from that source if prompted. This is a sideloaded debug build, not a Play Store release.

To rebuild on Windows, install Java 17 and Android SDK Platform 35 plus Build-Tools 35.0.0. Set `JAVA_HOME` and `ANDROID_SDK_ROOT`, then run `android-app\build-apk.bat`. The included Gradle wrapper downloads the pinned Gradle version on its first build and copies the resulting APK to `QuizMaker.apk`.
"# quiz_maker" 
"# quiz_maker" 
