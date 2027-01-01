import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import quiz_maker


class MultiplayerPhoneTests(unittest.TestCase):
    def setUp(self):
        self.originals = {}
        self.temp_directory = tempfile.TemporaryDirectory()
        self.accounts = [
            {
                "id": role,
                "username": role,
                "role": role,
                "session_version": 0,
                "banned": None,
                "moderation_history": [],
            }
            for role in ("student", "quiz_creator", "teacher", "admin", "owner")
        ]
        self.quizzes = [
            {
                "slug": "phone-multiplayer-test",
                "title": "Phone multiplayer test",
                "icon": "🎮",
                "description": "A test quiz",
                "creator_user_id": "teacher",
                "group_id": "",
                "Multiplayer_group_id": "",
                "mode": "classic",
                "theme": {},
                "questions": [
                    {
                        "question": "Pick the first answer.",
                        "answers": ["First", "Second"],
                        "correct_indices": [0],
                    },
                    {
                        "question": "Pick the second answer.",
                        "answers": ["First", "Second"],
                        "correct_indices": [1],
                    },
                ],
            }
        ]
        self.groups = [{"id": "test-group", "name": "Test group"}]
        self.quiz_groups = [{"slug": "parent-group", "name": "Parent group"}]
        self.rooms = []
        self.multiplayer_scores = []
        self.ui_path = Path(self.temp_directory.name) / "site_ui.json"
        self.settings_path = Path(self.temp_directory.name) / "quiz_settings.json"
        self.change_log_path = Path(self.temp_directory.name) / "change_log.json"
        self.announcements_path = Path(self.temp_directory.name) / "announcements.json"
        self.backup_directory = Path(self.temp_directory.name) / "backups"
        self.data_paths = {
            "QUIZZES_FILE": Path(self.temp_directory.name) / "quizzes.json",
            "GROUPS_FILE": Path(self.temp_directory.name) / "groups.json",
            "Multiplayer_ROOMS_FILE": Path(self.temp_directory.name) / "rooms.json",
            "LEADERBOARD_FILE": Path(self.temp_directory.name) / "leaderboard.json",
            "Multiplayer_LEADERBOARD_FILE": Path(self.temp_directory.name) / "Multiplayer_leaderboard.json",
        }

        self._replace("load_users", lambda: self.accounts)
        self._replace("load_quizzes", lambda: self.quizzes)
        self._replace("save_quizzes", self._save_quizzes)
        self._replace("load_groups", lambda: self.quiz_groups)
        self._replace("save_groups", self._save_groups)
        self._replace("load_leaderboard", lambda: [])
        self._replace("load_chat_messages", lambda: [])
        self._replace("get_online_count", lambda: 0)
        self._replace(
            "user_shop_profile",
            lambda _user_id: {
                "coins": 0,
                "theme": {
                    "primary": "#5423a5",
                    "accent": "#ffd447",
                    "background": "#f3f4fb",
                },
                "avatar": "",
            },
        )
        self._replace("load_Multiplayer_groups", lambda: self.groups)
        self._replace("load_Multiplayer_rooms", lambda: self.rooms)
        self._replace("save_Multiplayer_rooms", self._save_rooms)
        self._replace(
            "load_Multiplayer_leaderboard",
            lambda: self.multiplayer_scores,
        )
        self._replace(
            "save_Multiplayer_leaderboard",
            self._save_multiplayer_scores,
        )
        self._replace("SITE_UI_FILE", self.ui_path)
        self._replace("QUIZ_SETTINGS_FILE", self.settings_path)
        self._replace("CHANGE_LOG_FILE", self.change_log_path)
        self._replace("ANNOUNCEMENTS_FILE", self.announcements_path)
        self._replace("BACKUP_DIRECTORY", self.backup_directory)
        self._replace("ONLINE_CLIENTS", {})
        for name, path in self.data_paths.items():
            self._replace(name, path)
        self.original_testing = quiz_maker.app.config["TESTING"]
        quiz_maker.app.config["TESTING"] = True

    def tearDown(self):
        for name, value in self.originals.items():
            setattr(quiz_maker, name, value)
        quiz_maker.app.config["TESTING"] = self.original_testing
        self.temp_directory.cleanup()

    def _replace(self, name, value):
        self.originals[name] = getattr(quiz_maker, name)
        setattr(quiz_maker, name, value)

    def _save_quizzes(self, quizzes):
        self.quizzes[:] = quizzes

    def _save_groups(self, groups):
        self.quiz_groups[:] = groups

    def _save_rooms(self, rooms):
        self.rooms[:] = rooms

    def _save_multiplayer_scores(self, scores):
        self.multiplayer_scores[:] = scores

    def _client(self, role):
        client = quiz_maker.app.test_client()
        with client.session_transaction() as state:
            state["user_id"] = role
            state["session_version"] = 0
            state["admin_csrf_token"] = "test-csrf-token"
        return client

    def _post_json(self, client, path, body=None):
        return client.post(
            path,
            json=body or {},
            headers={"X-CSRF-Token": "test-csrf-token"},
        )

    def test_phone_entry_exposes_responsive_multiplayer_flow(self):
        client = self._client("student")
        phone_page = client.get("/phone-app/")
        multiplayer_page = client.get("/Multiplayer")
        service_worker = client.get("/phone-app/service-worker.js")

        self.assertEqual(phone_page.status_code, 200)
        self.assertIn(b'href="/Multiplayer"', phone_page.data)
        self.assertIn(b"Join a live quiz or host one for your group", phone_page.data)
        self.assertIn(b'href="/groups"', phone_page.data)
        self.assertIn(b'href="/options"', phone_page.data)
        self.assertNotIn(b'data-page="botsPage"', phone_page.data)
        admin_phone_page = self._client("admin").get("/phone-app/")
        self.assertIn(b'data-page="botsPage"', admin_phone_page.data)
        self.assertIn(b"quiz-phone-assets-v3", service_worker.data)
        self.assertEqual(multiplayer_page.status_code, 200)
        self.assertIn(b"viewport", multiplayer_page.data)
        self.assertIn(b"@media (max-width: 580px)", multiplayer_page.data)
        self.assertIn(b"room-answer", multiplayer_page.data)

    def test_phone_and_public_page_translations_are_complete_and_rendered(self):
        project_directory = Path(quiz_maker.__file__).parent
        phone_template = (project_directory / "phone_app.html").read_text(
            encoding="utf-8"
        )
        phone_script = (project_directory / "phone_app.js").read_text(
            encoding="utf-8"
        )
        phone_keys = set(
            re.findall(r'data-i18n="(phone_[a-z0-9_]+)"', phone_template)
        )
        phone_keys.update(
            re.findall(r'translate\("(phone_[a-z0-9_]+)"', phone_script)
        )
        for language, translations in quiz_maker.PHONE_APP_TRANSLATIONS.items():
            with self.subTest(language=language):
                self.assertFalse(phone_keys - translations.keys())

        page_keys = set(quiz_maker.SITE_PAGE_TRANSLATIONS["en"])
        for language, translations in quiz_maker.UI_TRANSLATIONS.items():
            with self.subTest(site_language=language):
                self.assertFalse(page_keys - translations.keys())

        client = self._client("student")
        phone_page = client.get("/phone-app/")
        home_page = client.get("/")
        groups_page = self._client("teacher").get("/groups")
        change_log_page = client.get("/change-log")
        quiz_page = client.get("/quiz/phone-multiplayer-test")

        self.assertEqual(phone_page.status_code, 200)
        self.assertEqual(home_page.status_code, 200)
        self.assertEqual(groups_page.status_code, 200)
        self.assertEqual(change_log_page.status_code, 200)
        self.assertEqual(quiz_page.status_code, 200)
        self.assertIn(b'"phone_walking_summary"', phone_page.data)
        self.assertIn(b'data-i18n="home_all_quizzes"', home_page.data)
        self.assertIn(
            b'data-i18n-placeholder="group_name_placeholder"', groups_page.data
        )
        self.assertIn(b"""data-i18n-values='{"count":""", groups_page.data)
        self.assertIn(b'data-i18n="change_log_title"', change_log_page.data)
        self.assertIn(b'data-i18n="mode_classic"', quiz_page.data)

    def test_change_log_is_linked_from_site_and_phone_navigation(self):
        client = self._client("student")
        page = client.get("/change-log")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Nested groups and quiz size controls", page.data)
        self.assertIn(b"2026-12-21", page.data)
        self.assertIn(b'href="/change-log" aria-current="page"', page.data)
        phone_page = client.get("/phone-app/")
        self.assertIn(b'href="/change-log"', phone_page.data)
        self.assertIn(b"Updates", phone_page.data)
        self.assertIn(b'"nav_changelog": "Historia zmian"', page.data)

    def test_admin_can_add_and_remove_change_log_entries(self):
        admin = self._client("admin")
        self.assertIn(b'name="details"', admin.get("/admin").data)
        added = admin.post(
            "/admin/change-log",
            data={
                "csrf_token": "test-csrf-token",
                "date": "2026-12-21",
                "title": "Admin update test",
                "details": "A new update.\nSecond line.",
            },
        )
        self.assertEqual(added.status_code, 302)
        page = admin.get("/change-log")
        self.assertIn(b"Admin update test", page.data)
        self.assertIn(b"Second line.", page.data)
        self.assertEqual(
            self._client("student").post(
                "/admin/change-log",
                data={
                    "csrf_token": "test-csrf-token",
                    "date": "2026-12-21",
                    "title": "Unauthorized",
                    "details": "No.",
                },
            ).status_code,
            403,
        )
        entry = next(
            item
            for item in quiz_maker.load_change_log_entries()
            if item["title"] == "Admin update test"
        )
        deleted = admin.post(
            f"/admin/change-log/{entry['id']}/delete",
            data={"csrf_token": "test-csrf-token"},
        )
        self.assertEqual(deleted.status_code, 302)
        self.assertNotIn(b"Admin update test", admin.get("/change-log").data)

    def test_announcement_only_reaches_online_players_for_thirty_seconds(self):
        admin = self._client("admin")
        quiz_maker.ONLINE_CLIENTS["student-browser"] = {
            "user_id": "student",
            "name": "student",
            "last_seen": time.monotonic(),
            "last_message": 0,
        }
        sent = admin.post(
            "/admin/announcements",
            data={
                "csrf_token": "test-csrf-token",
                "message": "Game starts soon!",
            },
        )
        self.assertEqual(sent.status_code, 302)

        student = self._client("student")
        student_presence = student.post(
            "/api/presence",
            json={"client_id": "student-phone", "name": "student"},
        )
        self.assertEqual(student_presence.status_code, 200)
        announcement = student_presence.json["announcements"][0]
        self.assertEqual(announcement["message"], "Game starts soon!")
        self.assertGreaterEqual(announcement["expires_at"], time.time() + 29)

        teacher_presence = self._client("teacher").post(
            "/api/presence",
            json={"client_id": "teacher-phone", "name": "teacher"},
        )
        self.assertEqual(teacher_presence.status_code, 200)
        self.assertEqual(teacher_presence.json["announcements"], [])

        quiz_maker.ONLINE_CLIENTS.clear()
        no_recipients = admin.post(
            "/admin/announcements",
            data={
                "csrf_token": "test-csrf-token",
                "message": "Nobody should receive this.",
            },
        )
        self.assertEqual(no_recipients.status_code, 400)

    def test_nuke_creates_backup_before_clearing_quiz_content_and_scores(self):
        admin = self._client("admin")
        self.assertEqual(
            admin.post(
                "/admin/nuke",
                data={"csrf_token": "test-csrf-token", "confirm_nuke": "yes"},
            ).status_code,
            403,
        )
        owner = self._client("owner")
        self.assertIn(b"Nuke quiz data", owner.get("/admin").data)
        incomplete = owner.post(
            "/admin/nuke",
            data={"csrf_token": "test-csrf-token"},
        )
        self.assertEqual(incomplete.status_code, 400)
        self.assertFalse(self.backup_directory.exists())
        for path in self.data_paths.values():
            path.write_text('[{"preserve":"in backup"}]', encoding="utf-8")

        response = owner.post(
            "/admin/nuke",
            data={"csrf_token": "test-csrf-token", "confirm_nuke": "yes"},
        )
        self.assertEqual(response.status_code, 302)
        backups = list(self.backup_directory.glob("quiz-maker-nuke-*.zip"))
        self.assertEqual(len(backups), 1)
        with zipfile.ZipFile(backups[0]) as backup:
            for path in self.data_paths.values():
                self.assertEqual(
                    backup.read(path.name).decode("utf-8"),
                    '[{"preserve":"in backup"}]',
                )
            manifest = json.loads(backup.read("backup_manifest.json"))
            self.assertCountEqual(
                manifest["included_files"],
                [path.name for path in self.data_paths.values()],
            )
        for path in self.data_paths.values():
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), [])
        self.assertEqual(len(self.accounts), 5)

    def test_kick_and_ban_flash_before_invalidating_the_player_session(self):
        owner = self._client("owner")
        for role, action in (("student", "kick"), ("teacher", "ban")):
            target = self._client(role)
            moderated = owner.post(
                f"/admin/users/{role}/moderate",
                data={
                    "csrf_token": "test-csrf-token",
                    "action": action,
                    "reason": "Moderation test",
                },
            )
            self.assertEqual(moderated.status_code, 302)
            if action == "kick":
                response = target.post(
                    "/api/presence",
                    json={"client_id": f"{role}-browser", "name": role},
                )
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json["moderation_flash"]["action"], action)
            else:
                response = target.get("/")
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"@keyframes moderation-flash", response.data)
            self.assertIn(b"Moderation test", response.data)
            with target.session_transaction() as state:
                self.assertNotIn("user_id", state)

    def test_two_players_can_complete_a_room_and_save_results(self):
        host = self._client("teacher")
        player = self._client("student")
        create = host.post(
            "/Multiplayer/rooms/create",
            data={
                "csrf_token": "test-csrf-token",
                "group_id": "test-group",
                "quiz_slug": "phone-multiplayer-test",
                "timer_seconds": "5",
            },
        )
        self.assertEqual(create.status_code, 302)
        room_url = create.headers["Location"]
        code = room_url.rsplit("/", 1)[-1]

        host_room = host.get(room_url)
        self.assertEqual(host_room.status_code, 200)
        self.assertIn(b"room-answer", host_room.data)
        room_html = host_room.get_data(as_text=True)
        self.assertIn("#host-controls:not([hidden])", room_html)
        node = shutil.which("node")
        if node:
            scripts = re.findall(
                r"<script(?:\s[^>]*)?>(.*?)</script>",
                room_html,
                flags=re.DOTALL,
            )
            room_script = next(
                script for script in scripts if "renderedQuestionKey" in script
            )
            script_path = Path(self.temp_directory.name) / "room.js"
            script_path.write_text(room_script, encoding="utf-8")
            checked = subprocess.run(
                [node, "--check", str(script_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertEqual(player.get(f"/Multiplayer/room/{code}").status_code, 200)

        guest_state = player.get(f"/api/Multiplayer/rooms/{code}")
        self.assertEqual(guest_state.status_code, 200)
        self.assertFalse(guest_state.json["joined"])
        join = self._post_json(player, f"/api/Multiplayer/rooms/{code}/join")
        self.assertEqual(join.status_code, 200)
        self.assertTrue(player.get(f"/api/Multiplayer/rooms/{code}").json["joined"])

        blocked_start = self._post_json(player, f"/api/Multiplayer/rooms/{code}/start")
        self.assertEqual(blocked_start.status_code, 403)
        self.assertEqual(
            self._post_json(
                host,
                f"/api/Multiplayer/rooms/{code}/start",
            ).status_code,
            200,
        )
        first_question = player.get(f"/api/Multiplayer/rooms/{code}").json
        self.assertEqual(first_question["question"]["text"], "Pick the first answer.")
        self.assertEqual(
            self._post_json(
                player,
                f"/api/Multiplayer/rooms/{code}/answer",
                {"answer_index": 0},
            ).json["correct"],
            True,
        )
        duplicate = self._post_json(
            player,
            f"/api/Multiplayer/rooms/{code}/answer",
            {"answer_index": 0},
        )
        self.assertEqual(duplicate.status_code, 409)

        self.rooms[0]["deadline"] = time.time() - 1
        results = host.get(f"/api/Multiplayer/rooms/{code}").json
        self.assertEqual(results["phase"], "results")
        self.assertEqual(results["question"]["correct_indices"], [0])
        self.assertEqual(
            self._post_json(
                host,
                f"/api/Multiplayer/rooms/{code}/advance",
            ).status_code,
            200,
        )

        next_question = player.get(f"/api/Multiplayer/rooms/{code}").json
        self.assertEqual(next_question["question_index"], 1)
        self.assertEqual(next_question["question"]["text"], "Pick the second answer.")
        self.assertTrue(
            self._post_json(
                player,
                f"/api/Multiplayer/rooms/{code}/answer",
                {"answer_index": 1},
            ).json["correct"]
        )
        self.rooms[0]["deadline"] = time.time() - 1
        self.assertEqual(
            host.get(f"/api/Multiplayer/rooms/{code}").json["phase"],
            "results",
        )
        self.assertEqual(
            self._post_json(
                host,
                f"/api/Multiplayer/rooms/{code}/advance",
            ).status_code,
            200,
        )

        completed = player.get(f"/api/Multiplayer/rooms/{code}").json
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(len(self.multiplayer_scores), 2)
        self.assertTrue(self.rooms[0]["results_saved"])

    def test_quiz_creator_can_select_a_quiz_icon(self):
        creator = self._client("quiz_creator")
        editor = creator.get("/create")
        self.assertEqual(editor.status_code, 200)
        self.assertIn(b'id="quiz-icon"', editor.data)
        response = creator.post(
            "/create/save",
            json={
                "title": "Icon picker test",
                "icon": "🪐",
                "questions": [
                    {
                        "question": "Question?",
                        "answers": ["Yes", "No"],
                        "correct_indices": [0],
                    }
                ],
            },
        )

        self.assertEqual(response.status_code, 200)
        saved = next(
            quiz for quiz in self.quizzes if quiz["slug"] == "icon-picker-test"
        )
        self.assertEqual(saved["icon"], "🪐")

    def test_group_pages_support_nested_subgroups_and_parent_promotion(self):
        manager = self._client("teacher")
        self.assertIn(b'name="csrf_token"', manager.get("/groups").data)
        invalid_parent = manager.post(
            "/groups",
            data={
                "csrf_token": "test-csrf-token",
                "name": "Orphan group",
                "parent_slug": "missing-parent",
            },
        )
        self.assertIn(b"Choose an existing parent group", invalid_parent.data)
        self.assertFalse(any(group["name"] == "Orphan group" for group in self.quiz_groups))
        invalid_csrf = manager.post(
            "/groups",
            data={"name": "CSRF group", "parent_slug": "parent-group"},
        )
        self.assertEqual(invalid_csrf.status_code, 400)

        child_response = manager.post(
            "/groups",
            data={
                "csrf_token": "test-csrf-token",
                "name": "Child group",
                "parent_slug": "parent-group",
            },
        )
        self.assertEqual(child_response.status_code, 302)
        self.assertEqual(child_response.headers["Location"], "/groups/parent-group")
        child = next(group for group in self.quiz_groups if group["name"] == "Child group")
        self.assertEqual(child["parent_slug"], "parent-group")

        grandchild_response = manager.post(
            "/groups",
            data={
                "csrf_token": "test-csrf-token",
                "name": "Grandchild group",
                "parent_slug": child["slug"],
            },
        )
        self.assertEqual(grandchild_response.status_code, 302)
        grandchild = next(
            group for group in self.quiz_groups if group["name"] == "Grandchild group"
        )
        child_page = manager.get(f"/groups/{child['slug']}")
        self.assertEqual(child_page.status_code, 200)
        self.assertIn(b"Grandchild group", child_page.data)
        editor_page = manager.get("/create")
        self.assertIn(
            f"Parent group / Child group / Grandchild group".encode(),
            editor_page.data,
        )

        self.quizzes[0]["group_id"] = child["slug"]
        admin = self._client("admin")
        deleted = admin.post(
            f"/admin/groups/{child['slug']}/delete",
            data={"csrf_token": "test-csrf-token"},
        )
        self.assertEqual(deleted.status_code, 302)
        self.assertNotIn(child, self.quiz_groups)
        self.assertEqual(grandchild["parent_slug"], "parent-group")
        self.assertEqual(self.quizzes[0]["group_id"], "parent-group")

    def test_admin_can_save_limits_and_server_enforces_them(self):
        admin = self._client("admin")
        panel = admin.get("/admin")
        self.assertIn(b"Quiz size limits", panel.data)
        self.assertIn(b'name="max_questions"', panel.data)
        self.assertIn(b'name="max_answers"', panel.data)
        for question_limit, answer_limit in (("0", "4"), ("101", "4"), ("3", "1"), ("3", "21")):
            response = admin.post(
                "/admin/quiz-limits",
                data={
                    "csrf_token": "test-csrf-token",
                    "max_questions": question_limit,
                    "max_answers": answer_limit,
                },
            )
            self.assertEqual(response.status_code, 400)

        saved = admin.post(
            "/admin/quiz-limits",
            data={
                "csrf_token": "test-csrf-token",
                "max_questions": "3",
                "max_answers": "4",
            },
        )
        self.assertEqual(saved.status_code, 302)
        self.assertEqual(
            quiz_maker.load_quiz_limits(),
            {"max_questions": 3, "max_answers": 4},
        )

        creator = self._client("quiz_creator")
        question = {
            "question": "Question?",
            "answers": ["A", "B"],
            "correct_indices": [0],
        }
        too_many_questions = creator.post(
            "/create/save",
            json={"title": "Too many questions", "questions": [question] * 4},
        )
        self.assertEqual(too_many_questions.status_code, 400)
        too_many_answers = creator.post(
            "/create/save",
            json={
                "title": "Too many answers",
                "questions": [
                    {
                        "question": "Question?",
                        "answers": ["A", "B", "C", "D", "E"],
                        "correct_indices": [0],
                    }
                ],
            },
        )
        self.assertEqual(too_many_answers.status_code, 400)
        allowed = creator.post(
            "/create/save",
            json={
                "title": "Within limits",
                "questions": [
                    {
                        "question": "Question?",
                        "answers": ["A", "B", "C", "D"],
                        "correct_indices": [0],
                    }
                ],
            },
        )
        self.assertEqual(allowed.status_code, 200)

    def test_existing_larger_quiz_can_still_be_saved_after_limits_are_lowered(self):
        quiz_maker.save_quiz_limits({"max_questions": 1, "max_answers": 2})
        existing = self.quizzes[0]
        existing["questions"] = [
            {
                "question": f"Question {index}?",
                "answers": ["A", "B", "C", "D", "E", "F"],
                "correct_indices": [0],
            }
            for index in range(3)
        ]
        teacher = self._client("teacher")
        response = teacher.post(
            "/create/save",
            json={
                "title": existing["title"],
                "icon": existing["icon"],
                "edit_slug": existing["slug"],
                "questions": existing["questions"],
            },
        )

        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(len(existing["questions"]), 3)
        self.assertEqual(len(existing["questions"][0]["answers"]), 6)

    def test_admin_can_change_icons_and_remove_quiz_rooms(self):
        admin = self._client("admin")
        admin_page = admin.get("/admin")
        self.assertEqual(admin_page.status_code, 200)
        self.assertIn(b"Remove quiz", admin_page.data)
        self.assertIn(b"Save app icons", admin_page.data)
        self.assertIn(b"Save icon", admin_page.data)

        updated_icon = admin.post(
            "/admin/quizzes/phone-multiplayer-test/icon",
            data={
                "csrf_token": "test-csrf-token",
                "icon": "⭐",
            },
        )
        self.assertEqual(updated_icon.status_code, 302)
        self.assertEqual(self.quizzes[0]["icon"], "⭐")
        forbidden = self._client("student").post(
            "/admin/quizzes/phone-multiplayer-test/icon",
            data={"csrf_token": "test-csrf-token", "icon": "🪐"},
        )
        self.assertEqual(forbidden.status_code, 403)

        form = {
            "csrf_token": "test-csrf-token",
            "brand_icon": "⭐",
        }
        form.update(
            {f"icon_{key}": "🎯" for key in quiz_maker.PHONE_ICON_LABELS}
        )
        saved_icons = admin.post("/admin/ui/icons", data=form)
        self.assertEqual(saved_icons.status_code, 302)
        self.assertEqual(quiz_maker.load_site_ui()["brand_icon"], "⭐")
        self.assertIn("⭐", admin.get("/phone-app/brand-icon.svg").get_data(as_text=True))

        self.rooms.append(
            {
                "code": "ABC123",
                "quiz_slug": "phone-multiplayer-test",
                "status": "lobby",
            }
        )
        forbidden_remove = self._client("student").post(
            "/quiz/phone-multiplayer-test/delete",
            data={"csrf_token": "test-csrf-token"},
        )
        self.assertEqual(forbidden_remove.status_code, 403)
        self.assertEqual(len(self.quizzes), 1)

        removed = admin.post(
            "/quiz/phone-multiplayer-test/delete",
            data={"csrf_token": "test-csrf-token"},
        )
        self.assertEqual(removed.status_code, 302)
        self.assertEqual(self.quizzes, [])
        self.assertEqual(self.rooms, [])


if __name__ == "__main__":
    unittest.main()
