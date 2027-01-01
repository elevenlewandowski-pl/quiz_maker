import hmac
import hashlib
import html
import ipaddress
import json
import os
import re
import secrets
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
import unicodedata
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import (
    Flask,
    Response,
    abort,
    jsonify,
    redirect,
    render_template_string,
    request,
    send_from_directory,
    session,
    stream_with_context,
    url_for,
)

app = Flask(__name__)
app.secret_key = os.environ.get("QUIZ_SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_SECURE"] = True
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
QUIZZES_FILE = Path(__file__).with_name("quizzes.json")
GROUPS_FILE = Path(__file__).with_name("groups.json")
LEADERBOARD_FILE = Path(__file__).with_name("leaderboard.json")
CHAT_FILE = Path(__file__).with_name("chat_messages.json")
USERS_FILE = Path(__file__).with_name("users.json")
Multiplayer_GROUPS_FILE = Path(__file__).with_name("Multiplayer_groups.json")
Multiplayer_ROOMS_FILE = Path(__file__).with_name("Multiplayer_rooms.json")
Multiplayer_LEADERBOARD_FILE = Path(__file__).with_name("Multiplayer_leaderboard.json")
ACHIEVEMENT_REMOVALS_FILE = Path(__file__).with_name("achievement_removals.json")
ECONOMY_FILE = Path(__file__).with_name("economy.json")
SITE_UI_FILE = Path(__file__).with_name("site_ui.json")
QUIZ_SETTINGS_FILE = Path(__file__).with_name("quiz_settings.json")
CHANGE_LOG_FILE = Path(__file__).with_name("change_log.json")
ANNOUNCEMENTS_FILE = Path(__file__).with_name("announcements.json")
BACKUP_DIRECTORY = Path(__file__).with_name("backups")
ONLINE_TIMEOUT_SECONDS = 25
CHAT_LOCK = threading.Lock()
Multiplayer_LOCK = threading.RLock()
ECONOMY_LOCK = threading.RLock()
ANNOUNCEMENT_LOCK = threading.RLock()
ONLINE_CLIENTS = {}
ROLE_RANK = {
    "student": 0,
    "quiz_creator": 0,
    "group_manager": 0,
    "teacher": 1,
    "admin": 2,
    "owner": 3,
}
QUIZ_CREATOR_ROLES = {"quiz_creator", "teacher", "admin", "owner"}
GROUP_MANAGER_ROLES = {"group_manager", "teacher", "admin", "owner"}
ICON_CHOICES = (
    "🎯", "📚", "🧠", "🎮", "🔬", "🌍", "🎨", "⚽",
    "🎵", "🪐", "🐾", "🍀", "🏆", "⭐", "💡", "＋",
    "▦", "★", "🪙", "B", "⌂", "●", "▣", "Q",
)
PHONE_ICON_LABELS = {
    "quizzes": "Quiz list",
    "create": "Create quiz",
    "groups": "Quiz groups",
    "multiplayer": "Multiplayer",
    "leaderboard": "Leaderboard",
    "shop": "Coin shop",
    "bots": "Bot controls",
    "home": "Home navigation",
    "account": "Account navigation",
    "desktop": "PC navigation",
}
DEFAULT_SITE_UI = {
    "brand_icon": "🎯",
    "icons": {
        "quizzes": "📚",
        "create": "＋",
        "groups": "▦",
        "multiplayer": "🎮",
        "leaderboard": "★",
        "shop": "🪙",
        "bots": "B",
        "home": "⌂",
        "account": "●",
        "desktop": "▣",
    },
}
DEFAULT_QUIZ_LIMITS = {"max_questions": 20, "max_answers": 6}
MAX_QUESTION_LIMIT = 100
MAX_ANSWER_LIMIT = 20
DEFAULT_CHANGE_LOG_ENTRIES = [
    {
        "id": "quiz-groups-and-limits",
        "date": "2026-12-21",
        "title": "Nested groups and quiz size controls",
        "details": "Create groups inside groups with unlimited nesting.\nAdmins can set quiz limits up to 100 questions and 20 answers per question.\nExisting larger quizzes remain editable without growing beyond their current size.",
        "created_at": "2026-12-21T00:00:00+00:00",
    },
    {
        "id": "earlier-app-updates",
        "date": "Earlier updates",
        "title": "Phone, Multiplayer, and account improvements",
        "details": "Use the phone-friendly app and join Multiplayer games from a phone.\nChoose built-in quiz and app icons in Admin.\nCreate quizzes or manage groups with the dedicated account roles.",
        "created_at": "2026-12-20T00:00:00+00:00",
    },
]
PASSWORD_ITERATIONS = 600_000
TLS_DIRECTORY = Path.home() / ".quiz-maker" / "tls"
UI_TRANSLATIONS = {
    "en": {
        "nav_quizzes": "Quizzes", "nav_groups": "Groups", "nav_create": "Create",
        "nav_multiplayer": "Multiplayer", "nav_join": "Join game",
        "nav_leaderboard": "Leaderboard", "nav_multi_leaderboard": "Multiplayer leaderboard",
        "nav_achievements": "Achievements", "nav_rules": "Rules", "nav_changelog": "Change Log", "nav_options": "Options",
        "nav_admin": "Admin", "nav_afk": "AFK Bot", "nav_phone": "Phone App",
        "nav_login": "Log in", "nav_shop": "Shop · {coins} coins", "nav_sign_out": "Sign out",
        "options_title": "Options", "options_saved": "These preferences are saved in this browser on this device.",
        "language_label": "Language", "language_note": "Choose the language for navigation, options, and quiz instructions.",
        "name_label": "Display name", "name_placeholder": "Enter your name",
        "name_note": "This name is shared by chat messages and leaderboard scores.",
        "appearance": "Appearance", "light": "Light", "dark": "Dark", "website_colors": "Website colors",
        "colors_note": "These colors apply across the website, including while you play quizzes.",
        "main_color": "Main color", "button_color": "Button color", "page_background": "Page background",
        "cards_panels": "Cards and panels", "save_options": "Save options", "reset_colors": "Reset colors",
        "clear_name": "Clear saved name", "options_saved_status": "Options and colors saved on this device.",
        "name_cleared": "Saved name cleared from this device.", "colors_previewed": "Default colors previewed. Save options to keep them.",
        "home_title": "Quizzes for learning and fun", "home_intro": "Choose a quiz and play right away. Sign in only if you want to earn coins or save results to your account.",
        "groups_title": "Quiz groups", "groups_intro": "Browse groups and find quizzes. Sign in with a Group Manager or Teacher account to create a group.",
        "play": "Play →", "open_group": "Open group →", "all_groups": "← All groups",
        "quiz": "QUIZ", "question": "Question {current} of {total}",
        "pick_one": "Select only one answer.", "pick_few": "Pick a few answers.",
        "check_answers": "Check answers", "next_question": "Next question", "see_results": "See results",
        "select_required": "Select an answer before continuing.", "correct": "Correct!",
        "incorrect": "Not quite. The correct answers are highlighted.", "time_up": "Time's up!",
        "find_checkpoint": "Find checkpoint {current} of {total}.",
        "maze_answer": "Answer correctly to reveal the next section of the maze.",
        "maze_wrong": "That answer did not open the path. Try again!",
        "maze_next": "Find next checkpoint", "great_job": "Great job! 🎉",
        "all_correct": "All answers are correct!", "try_again": "Try again to improve your score.",
        "leaderboard_name": "Your name for the leaderboard", "enter_name": "Enter your name",
        "save_score": "Save my score", "saving_score": "Saving score...",
        "score_saved": "Score saved to the leaderboard!", "play_again": "Play again",
        "back_quizzes": "Back to quizzes", "seconds": "{count} seconds",
        "correct_coin_hint": "Save your result to earn 1 coin per correct answer plus 4 coins for finishing.",
        "anonymous_saved": "Score saved! Sign in to earn coins and account achievements.",
        "coins_earned": "You earned {coins} coins. Balance: {balance}.",
        "attempt_replayed": "This attempt was already saved. No extra coins were added.",
        "practice_not_saved": "Practice mode results are not saved to the leaderboard.",
        "maze_controls": "Use the arrow keys or buttons to move through the maze."
    },
    "pl": {
        "nav_quizzes": "Quizy", "nav_groups": "Grupy", "nav_create": "Utwórz",
        "nav_multiplayer": "Wieloosobowy", "nav_join": "Dołącz do gry",
        "nav_leaderboard": "Ranking", "nav_multi_leaderboard": "Ranking wieloosobowy",
        "nav_achievements": "Osiągnięcia", "nav_rules": "Zasady", "nav_changelog": "Historia zmian", "nav_options": "Opcje",
        "nav_admin": "Admin", "nav_afk": "Bot AFK", "nav_phone": "Aplikacja mobilna",
        "nav_login": "Zaloguj się", "nav_shop": "Sklep · {coins} monet", "nav_sign_out": "Wyloguj",
        "options_title": "Opcje", "options_saved": "Te ustawienia są zapisane w tej przeglądarce na tym urządzeniu.",
        "language_label": "Język", "language_note": "Wybierz język nawigacji, opcji i instrukcji quizu.",
        "name_label": "Nazwa wyświetlana", "name_placeholder": "Wpisz swoje imię",
        "name_note": "Ta nazwa jest używana w czacie i wynikach rankingu.",
        "appearance": "Wygląd", "light": "Jasny", "dark": "Ciemny", "website_colors": "Kolory strony",
        "colors_note": "Te kolory są używane w całej witrynie, również podczas quizów.",
        "main_color": "Kolor główny", "button_color": "Kolor przycisków", "page_background": "Tło strony",
        "cards_panels": "Karty i panele", "save_options": "Zapisz opcje", "reset_colors": "Resetuj kolory",
        "clear_name": "Usuń zapisaną nazwę", "options_saved_status": "Opcje i kolory zapisano na tym urządzeniu.",
        "name_cleared": "Usunięto zapisaną nazwę z tego urządzenia.", "colors_previewed": "Podgląd domyślnych kolorów. Zapisz opcje, aby je zachować.",
        "home_title": "Quizy do nauki i zabawy", "home_intro": "Wybierz quiz i zacznij od razu. Zaloguj się tylko, jeśli chcesz zdobywać monety lub zapisywać wyniki na koncie.",
        "groups_title": "Grupy quizów", "groups_intro": "Przeglądaj grupy i znajdź quizy. Zaloguj się jako kierownik grup lub nauczyciel, aby utworzyć grupę.",
        "play": "Graj →", "open_group": "Otwórz grupę →", "all_groups": "← Wszystkie grupy",
        "quiz": "QUIZ", "question": "Pytanie {current} z {total}",
        "pick_one": "Wybierz tylko jedną odpowiedź.", "pick_few": "Wybierz kilka odpowiedzi.",
        "check_answers": "Sprawdź odpowiedzi", "next_question": "Następne pytanie", "see_results": "Zobacz wyniki",
        "select_required": "Wybierz odpowiedź, aby kontynuować.", "correct": "Dobrze!",
        "incorrect": "Nie tym razem. Poprawne odpowiedzi są zaznaczone.", "time_up": "Koniec czasu!",
        "find_checkpoint": "Znajdź punkt kontrolny {current} z {total}.",
        "maze_answer": "Odpowiedz poprawnie, aby odkryć dalszą część labiryntu.",
        "maze_wrong": "Ta odpowiedź nie otworzyła przejścia. Spróbuj ponownie!",
        "maze_next": "Znajdź następny punkt", "great_job": "Świetna robota! 🎉",
        "all_correct": "Wszystkie odpowiedzi są poprawne!", "try_again": "Spróbuj ponownie, aby poprawić wynik.",
        "leaderboard_name": "Twoja nazwa w rankingu", "enter_name": "Wpisz swoje imię",
        "save_score": "Zapisz wynik", "saving_score": "Zapisywanie wyniku...",
        "score_saved": "Wynik zapisano w rankingu!", "play_again": "Zagraj ponownie",
        "back_quizzes": "Wróć do quizów", "seconds": "{count} sekund",
        "correct_coin_hint": "Zapisz wynik, aby otrzymać 1 monetę za każdą poprawną odpowiedź i 4 monety za ukończenie.",
        "anonymous_saved": "Wynik zapisano! Zaloguj się, aby zdobywać monety i osiągnięcia konta.",
        "coins_earned": "Zdobyto {coins} monet. Saldo: {balance}.",
        "attempt_replayed": "Ta próba została już zapisana. Nie dodano kolejnych monet.",
        "practice_not_saved": "Wyniki trybu ćwiczeń nie są zapisywane w rankingu.",
        "maze_controls": "Użyj strzałek lub przycisków, aby poruszać się po labiryncie."
    },
    "ja": {
        "nav_quizzes": "クイズ", "nav_groups": "グループ", "nav_create": "作成",
        "nav_multiplayer": "マルチプレイ", "nav_join": "ゲームに参加",
        "nav_leaderboard": "ランキング", "nav_multi_leaderboard": "マルチプレイランキング",
        "nav_achievements": "実績", "nav_rules": "ルール", "nav_changelog": "変更履歴", "nav_options": "設定",
        "nav_admin": "管理", "nav_afk": "AFKボット", "nav_phone": "スマホアプリ",
        "nav_login": "ログイン", "nav_shop": "ショップ · {coins}コイン", "nav_sign_out": "ログアウト",
        "options_title": "設定", "options_saved": "設定はこの端末のブラウザーに保存されます。",
        "language_label": "言語", "language_note": "ナビゲーション、設定、クイズの説明に使う言語を選択します。",
        "name_label": "表示名", "name_placeholder": "名前を入力",
        "name_note": "この名前はチャットとランキングに表示されます。",
        "appearance": "外観", "light": "ライト", "dark": "ダーク", "website_colors": "サイトの色",
        "colors_note": "クイズ中を含むサイト全体に適用されます。",
        "main_color": "メインカラー", "button_color": "ボタンの色", "page_background": "ページの背景",
        "cards_panels": "カードとパネル", "save_options": "設定を保存", "reset_colors": "色をリセット",
        "clear_name": "保存した名前を削除", "options_saved_status": "設定と色をこの端末に保存しました。",
        "name_cleared": "保存した名前をこの端末から削除しました。", "colors_previewed": "初期色をプレビュー中です。保存すると適用されます。",
        "home_title": "学びと楽しみのクイズ", "home_intro": "クイズを選んですぐに遊べます。コインを獲得したり結果をアカウントに保存する場合のみログインしてください。",
        "groups_title": "クイズグループ", "groups_intro": "グループを見てクイズを探せます。グループ作成にはグループ管理者または教師でログインしてください。",
        "play": "プレイ →", "open_group": "グループを開く →", "all_groups": "← すべてのグループ",
        "quiz": "クイズ", "question": "問題 {current} / {total}",
        "pick_one": "答えを1つだけ選んでください。", "pick_few": "答えをいくつか選んでください。",
        "check_answers": "答えを確認", "next_question": "次の問題", "see_results": "結果を見る",
        "select_required": "続けるには答えを選んでください。", "correct": "正解！",
        "incorrect": "残念。正解を表示しました。", "time_up": "時間切れです！",
        "find_checkpoint": "チェックポイント {current} / {total} を探してください。",
        "maze_answer": "正解すると迷路の次の場所が開きます。",
        "maze_wrong": "道が開きませんでした。もう一度試してください。",
        "maze_next": "次のチェックポイントへ", "great_job": "よくできました！🎉",
        "all_correct": "全問正解です！", "try_again": "もう一度挑戦してスコアを上げましょう。",
        "leaderboard_name": "ランキングに表示する名前", "enter_name": "名前を入力",
        "save_score": "スコアを保存", "saving_score": "スコアを保存中…",
        "score_saved": "ランキングにスコアを保存しました！", "play_again": "もう一度プレイ",
        "back_quizzes": "クイズ一覧へ", "seconds": "{count}秒",
        "correct_coin_hint": "結果を保存すると、正解1つにつき1コイン、完了ボーナス4コインを獲得できます。",
        "anonymous_saved": "スコアを保存しました。コインやアカウント実績を得るにはログインしてください。",
        "coins_earned": "{coins}コイン獲得。残高: {balance}。",
        "attempt_replayed": "この挑戦は保存済みです。追加のコインはありません。",
        "practice_not_saved": "練習モードの結果はランキングに保存されません。",
        "maze_controls": "矢印キーまたはボタンで迷路を移動してください。"
    },
    "de": {
        "nav_quizzes": "Quizze", "nav_groups": "Gruppen", "nav_create": "Erstellen",
        "nav_multiplayer": "Mehrspieler", "nav_join": "Spiel beitreten",
        "nav_leaderboard": "Bestenliste", "nav_multi_leaderboard": "Mehrspieler-Bestenliste",
        "nav_achievements": "Erfolge", "nav_rules": "Regeln", "nav_changelog": "Änderungsprotokoll", "nav_options": "Optionen",
        "nav_admin": "Admin", "nav_afk": "AFK-Bot", "nav_phone": "Handy-App",
        "nav_login": "Anmelden", "nav_shop": "Shop · {coins} Münzen", "nav_sign_out": "Abmelden",
        "options_title": "Optionen", "options_saved": "Diese Einstellungen werden in diesem Browser auf diesem Gerät gespeichert.",
        "language_label": "Sprache", "language_note": "Sprache für Navigation, Optionen und Quizanweisungen auswählen.",
        "name_label": "Anzeigename", "name_placeholder": "Namen eingeben",
        "name_note": "Dieser Name wird im Chat und in der Bestenliste verwendet.",
        "appearance": "Darstellung", "light": "Hell", "dark": "Dunkel", "website_colors": "Website-Farben",
        "colors_note": "Diese Farben gelten auf der gesamten Website, auch während Quizzen.",
        "main_color": "Hauptfarbe", "button_color": "Schaltflächenfarbe", "page_background": "Seitenhintergrund",
        "cards_panels": "Karten und Bereiche", "save_options": "Optionen speichern", "reset_colors": "Farben zurücksetzen",
        "clear_name": "Gespeicherten Namen löschen", "options_saved_status": "Optionen und Farben auf diesem Gerät gespeichert.",
        "name_cleared": "Gespeicherten Namen von diesem Gerät entfernt.", "colors_previewed": "Standardfarben angezeigt. Zum Behalten Optionen speichern.",
        "home_title": "Quizze zum Lernen und Spaß", "home_intro": "Quiz auswählen und sofort spielen. Nur anmelden, wenn du Münzen verdienen oder Ergebnisse im Konto speichern möchtest.",
        "groups_title": "Quizgruppen", "groups_intro": "Gruppen durchsuchen und Quizze finden. Zum Erstellen einer Gruppe mit einem Gruppenmanager- oder Lehrerkonto anmelden.",
        "play": "Spielen →", "open_group": "Gruppe öffnen →", "all_groups": "← Alle Gruppen",
        "quiz": "QUIZ", "question": "Frage {current} von {total}",
        "pick_one": "Wähle nur eine Antwort.", "pick_few": "Wähle mehrere Antworten.",
        "check_answers": "Antworten prüfen", "next_question": "Nächste Frage", "see_results": "Ergebnisse ansehen",
        "select_required": "Wähle eine Antwort, um fortzufahren.", "correct": "Richtig!",
        "incorrect": "Nicht ganz. Die richtigen Antworten sind markiert.", "time_up": "Die Zeit ist abgelaufen!",
        "find_checkpoint": "Finde Kontrollpunkt {current} von {total}.",
        "maze_answer": "Richtig antworten, um den nächsten Labyrinthabschnitt freizuschalten.",
        "maze_wrong": "Damit wurde der Weg nicht geöffnet. Versuch es erneut!",
        "maze_next": "Nächsten Kontrollpunkt finden", "great_job": "Gut gemacht! 🎉",
        "all_correct": "Alle Antworten sind richtig!", "try_again": "Versuche es erneut, um dein Ergebnis zu verbessern.",
        "leaderboard_name": "Dein Name für die Bestenliste", "enter_name": "Namen eingeben",
        "save_score": "Ergebnis speichern", "saving_score": "Ergebnis wird gespeichert...",
        "score_saved": "Ergebnis in der Bestenliste gespeichert!", "play_again": "Erneut spielen",
        "back_quizzes": "Zurück zu den Quizzen", "seconds": "{count} Sekunden",
        "correct_coin_hint": "Ergebnis speichern und 1 Münze pro richtiger Antwort plus 4 Abschlussmünzen verdienen.",
        "anonymous_saved": "Ergebnis gespeichert! Melde dich an, um Münzen und Konto-Erfolge zu verdienen.",
        "coins_earned": "{coins} Münzen verdient. Guthaben: {balance}.",
        "attempt_replayed": "Dieser Versuch wurde bereits gespeichert. Keine zusätzlichen Münzen.",
        "practice_not_saved": "Ergebnisse im Übungsmodus werden nicht in der Bestenliste gespeichert.",
        "maze_controls": "Verwende die Pfeiltasten oder Schaltflächen, um dich durch das Labyrinth zu bewegen."
    },
    "es": {
        "nav_quizzes": "Cuestionarios", "nav_groups": "Grupos", "nav_create": "Crear",
        "nav_multiplayer": "Multijugador", "nav_join": "Unirse al juego",
        "nav_leaderboard": "Clasificación", "nav_multi_leaderboard": "Clasificación multijugador",
        "nav_achievements": "Logros", "nav_rules": "Reglas", "nav_changelog": "Registro de cambios", "nav_options": "Opciones",
        "nav_admin": "Admin", "nav_afk": "Bot AFK", "nav_phone": "App móvil",
        "nav_login": "Iniciar sesión", "nav_shop": "Tienda · {coins} monedas", "nav_sign_out": "Cerrar sesión",
        "options_title": "Opciones", "options_saved": "Estas preferencias se guardan en este navegador y dispositivo.",
        "language_label": "Idioma", "language_note": "Elige el idioma de la navegación, las opciones y las instrucciones del cuestionario.",
        "name_label": "Nombre visible", "name_placeholder": "Escribe tu nombre",
        "name_note": "Este nombre aparece en el chat y en la clasificación.",
        "appearance": "Apariencia", "light": "Claro", "dark": "Oscuro", "website_colors": "Colores del sitio",
        "colors_note": "Estos colores se aplican en todo el sitio, también durante los cuestionarios.",
        "main_color": "Color principal", "button_color": "Color de botones", "page_background": "Fondo de página",
        "cards_panels": "Tarjetas y paneles", "save_options": "Guardar opciones", "reset_colors": "Restablecer colores",
        "clear_name": "Borrar nombre guardado", "options_saved_status": "Opciones y colores guardados en este dispositivo.",
        "name_cleared": "Nombre guardado eliminado de este dispositivo.", "colors_previewed": "Colores predeterminados en vista previa. Guarda las opciones para conservarlos.",
        "home_title": "Cuestionarios para aprender y divertirse", "home_intro": "Elige un cuestionario y juega. Inicia sesión solo si quieres ganar monedas o guardar resultados en tu cuenta.",
        "groups_title": "Grupos de cuestionarios", "groups_intro": "Explora grupos y encuentra cuestionarios. Inicia sesión como gestor de grupos o docente para crear un grupo.",
        "play": "Jugar →", "open_group": "Abrir grupo →", "all_groups": "← Todos los grupos",
        "quiz": "CUESTIONARIO", "question": "Pregunta {current} de {total}",
        "pick_one": "Selecciona solo una respuesta.", "pick_few": "Selecciona varias respuestas.",
        "check_answers": "Comprobar respuestas", "next_question": "Siguiente pregunta", "see_results": "Ver resultados",
        "select_required": "Selecciona una respuesta para continuar.", "correct": "¡Correcto!",
        "incorrect": "No exactamente. Las respuestas correctas están resaltadas.", "time_up": "¡Se acabó el tiempo!",
        "find_checkpoint": "Encuentra el punto de control {current} de {total}.",
        "maze_answer": "Responde correctamente para revelar la siguiente parte del laberinto.",
        "maze_wrong": "Esa respuesta no abrió el camino. ¡Inténtalo de nuevo!",
        "maze_next": "Buscar el siguiente punto", "great_job": "¡Buen trabajo! 🎉",
        "all_correct": "¡Todas las respuestas son correctas!", "try_again": "Inténtalo de nuevo para mejorar tu puntuación.",
        "leaderboard_name": "Tu nombre para la clasificación", "enter_name": "Escribe tu nombre",
        "save_score": "Guardar puntuación", "saving_score": "Guardando puntuación...",
        "score_saved": "¡Puntuación guardada en la clasificación!", "play_again": "Jugar de nuevo",
        "back_quizzes": "Volver a cuestionarios", "seconds": "{count} segundos",
        "correct_coin_hint": "Guarda el resultado para ganar 1 moneda por respuesta correcta y 4 por terminar.",
        "anonymous_saved": "¡Resultado guardado! Inicia sesión para ganar monedas y logros de cuenta.",
        "coins_earned": "Has ganado {coins} monedas. Saldo: {balance}.",
        "attempt_replayed": "Este intento ya se guardó. No se añadieron monedas extra.",
        "practice_not_saved": "Los resultados del modo práctica no se guardan en la clasificación.",
        "maze_controls": "Usa las flechas o los botones para moverte por el laberinto."
    },
    "fr": {
        "nav_quizzes": "Quiz", "nav_groups": "Groupes", "nav_create": "Créer",
        "nav_multiplayer": "Multijoueur", "nav_join": "Rejoindre la partie",
        "nav_leaderboard": "Classement", "nav_multi_leaderboard": "Classement multijoueur",
        "nav_achievements": "Succès", "nav_rules": "Règles", "nav_changelog": "Journal des modifications", "nav_options": "Options",
        "nav_admin": "Admin", "nav_afk": "Bot AFK", "nav_phone": "Appli mobile",
        "nav_login": "Connexion", "nav_shop": "Boutique · {coins} pièces", "nav_sign_out": "Déconnexion",
        "options_title": "Options", "options_saved": "Ces préférences sont enregistrées dans ce navigateur sur cet appareil.",
        "language_label": "Langue", "language_note": "Choisissez la langue de navigation, des options et des consignes du quiz.",
        "name_label": "Nom affiché", "name_placeholder": "Saisissez votre nom",
        "name_note": "Ce nom apparaît dans le chat et le classement.",
        "appearance": "Apparence", "light": "Clair", "dark": "Sombre", "website_colors": "Couleurs du site",
        "colors_note": "Ces couleurs s'appliquent partout, y compris pendant les quiz.",
        "main_color": "Couleur principale", "button_color": "Couleur des boutons", "page_background": "Arrière-plan",
        "cards_panels": "Cartes et panneaux", "save_options": "Enregistrer les options", "reset_colors": "Réinitialiser les couleurs",
        "clear_name": "Effacer le nom enregistré", "options_saved_status": "Options et couleurs enregistrées sur cet appareil.",
        "name_cleared": "Nom enregistré effacé de cet appareil.", "colors_previewed": "Couleurs par défaut affichées. Enregistrez pour les conserver.",
        "home_title": "Des quiz pour apprendre et s'amuser", "home_intro": "Choisissez un quiz et jouez tout de suite. Connectez-vous seulement pour gagner des pièces ou enregistrer vos résultats sur votre compte.",
        "groups_title": "Groupes de quiz", "groups_intro": "Parcourez les groupes et trouvez des quiz. Connectez-vous avec un compte gestionnaire de groupes ou enseignant pour créer un groupe.",
        "play": "Jouer →", "open_group": "Ouvrir le groupe →", "all_groups": "← Tous les groupes",
        "quiz": "QUIZ", "question": "Question {current} sur {total}",
        "pick_one": "Sélectionnez une seule réponse.", "pick_few": "Sélectionnez plusieurs réponses.",
        "check_answers": "Vérifier les réponses", "next_question": "Question suivante", "see_results": "Voir les résultats",
        "select_required": "Sélectionnez une réponse pour continuer.", "correct": "Correct !",
        "incorrect": "Pas tout à fait. Les bonnes réponses sont indiquées.", "time_up": "Temps écoulé !",
        "find_checkpoint": "Trouvez le point de contrôle {current} sur {total}.",
        "maze_answer": "Répondez correctement pour révéler la suite du labyrinthe.",
        "maze_wrong": "Cette réponse n'a pas ouvert le passage. Réessayez !",
        "maze_next": "Trouver le prochain point", "great_job": "Bravo ! 🎉",
        "all_correct": "Toutes les réponses sont correctes !", "try_again": "Réessayez pour améliorer votre score.",
        "leaderboard_name": "Votre nom pour le classement", "enter_name": "Saisissez votre nom",
        "save_score": "Enregistrer mon score", "saving_score": "Enregistrement du score...",
        "score_saved": "Score enregistré dans le classement !", "play_again": "Rejouer",
        "back_quizzes": "Retour aux quiz", "seconds": "{count} secondes",
        "correct_coin_hint": "Enregistrez le résultat pour gagner 1 pièce par bonne réponse et 4 pièces de fin.",
        "anonymous_saved": "Résultat enregistré ! Connectez-vous pour gagner des pièces et des succès de compte.",
        "coins_earned": "Vous avez gagné {coins} pièces. Solde : {balance}.",
        "attempt_replayed": "Cette tentative est déjà enregistrée. Aucune pièce supplémentaire.",
        "practice_not_saved": "Les résultats du mode entraînement ne sont pas enregistrés au classement.",
        "maze_controls": "Utilisez les flèches ou les boutons pour vous déplacer dans le labyrinthe."
    },
}
SITE_PAGE_TRANSLATIONS = {
    "en": {
        "home_all_quizzes": "All quizzes", "home_play_hint": "Open a quiz page to start playing.",
        "home_no_quizzes": "There are no quizzes yet. Create the first one!",
        "group_new_name": "New group name", "group_parent_optional": "Parent group (optional)",
        "group_top_level": "Top-level group", "group_create": "Create group",
        "group_created": "Created groups", "group_subgroups": "Subgroups",
        "group_browse_subgroups": "Open this subgroup to browse its quizzes and subgroups.",
        "group_quizzes": "Quizzes in this group", "group_no_quizzes": "There are no quizzes in this group yet.",
        "group_no_groups": "No groups yet. Create the first group above.",
        "group_create_subgroup": "Create a subgroup", "group_subgroup_name": "Subgroup name",
        "group_open_subgroup": "Open subgroup →",
        "change_log_title": "Change Log", "change_log_intro": "See what is new in Quiz Maker.",
        "change_log_empty": "No changes have been announced yet.",
        "mode_classic": "CLASSIC", "mode_timed": "TIMED", "mode_practice": "PRACTICE",
        "mode_maze": "MAZE", "quiz_created_by": "Created by",
        "home_sign_in_create": "Sign in to create a quiz", "home_role_prompt": "Ask the owner for a Quiz Creator or Teacher account to create quizzes.",
        "home_question_count": "QUESTIONS",
        "group_quiz_count": "QUIZZES", "group_subgroup_count": "{count} subgroups · Browse quizzes and subgroups.",
        "group_name_placeholder": "For example: English vocabulary",
        "group_parent_hint": "Choose a parent to create a subgroup. Subgroups can contain more subgroups.",
        "group_login_hint": "Sign in with a group manager or teacher account to create a group.",
        "group_permission_hint": "A Group Manager or Teacher account is needed to create quiz groups."
    },
    "pl": {
        "home_all_quizzes": "Wszystkie quizy", "home_play_hint": "Otwórz quiz, aby rozpocząć grę.",
        "home_no_quizzes": "Nie ma jeszcze quizów. Utwórz pierwszy!",
        "group_new_name": "Nazwa nowej grupy", "group_parent_optional": "Grupa nadrzędna (opcjonalnie)",
        "group_top_level": "Grupa główna", "group_create": "Utwórz grupę",
        "group_created": "Utworzone grupy", "group_subgroups": "Podgrupy",
        "group_browse_subgroups": "Otwórz podgrupę, aby przeglądać jej quizy i podgrupy.",
        "group_quizzes": "Quizy w tej grupie", "group_no_quizzes": "W tej grupie nie ma jeszcze quizów.",
        "group_no_groups": "Nie ma jeszcze grup. Utwórz pierwszą powyżej.",
        "group_create_subgroup": "Utwórz podgrupę", "group_subgroup_name": "Nazwa podgrupy",
        "group_open_subgroup": "Otwórz podgrupę →",
        "change_log_title": "Historia zmian", "change_log_intro": "Sprawdź, co nowego w Quiz Maker.",
        "change_log_empty": "Nie opublikowano jeszcze żadnych zmian.",
        "mode_classic": "KLASYCZNY", "mode_timed": "NA CZAS", "mode_practice": "ĆWICZENIA",
        "mode_maze": "LABIRYNT", "quiz_created_by": "Autor quizu:",
        "home_sign_in_create": "Zaloguj się, aby utworzyć quiz", "home_role_prompt": "Poproś właściciela o konto Twórcy quizów lub Nauczyciela.",
        "group_quiz_count": "QUIZY", "group_subgroup_count": "Podgrupy: {count} · Przeglądaj quizy i podgrupy.",
        "group_name_placeholder": "Na przykład: Słownictwo angielskie",
        "group_parent_hint": "Wybierz grupę nadrzędną, aby utworzyć podgrupę. Podgrupy mogą zawierać kolejne podgrupy.",
        "group_login_hint": "z kontem kierownika grup lub nauczyciela, aby utworzyć grupę.",
        "home_question_count": "PYTANIA",
        "group_permission_hint": "Do tworzenia grup quizów potrzebne jest konto Kierownika grup lub Nauczyciela."
    },
    "ja": {
        "home_all_quizzes": "すべてのクイズ", "home_play_hint": "クイズを開いてプレイを開始します。",
        "home_no_quizzes": "まだクイズがありません。最初のクイズを作成しましょう！",
        "group_new_name": "新しいグループ名", "group_parent_optional": "親グループ（任意）",
        "group_top_level": "トップレベルのグループ", "group_create": "グループを作成",
        "group_created": "作成済みグループ", "group_subgroups": "サブグループ",
        "group_browse_subgroups": "サブグループを開いてクイズと下位グループを表示します。",
        "group_quizzes": "このグループのクイズ", "group_no_quizzes": "このグループにはまだクイズがありません。",
        "group_no_groups": "グループはまだありません。上から最初のグループを作成してください。",
        "group_create_subgroup": "サブグループを作成", "group_subgroup_name": "サブグループ名",
        "group_open_subgroup": "サブグループを開く →",
        "change_log_title": "変更履歴", "change_log_intro": "Quiz Maker の最新情報を確認できます。",
        "change_log_empty": "まだ変更はありません。",
        "mode_classic": "クラシック", "mode_timed": "タイムアタック", "mode_practice": "練習",
        "mode_maze": "迷路", "quiz_created_by": "作成者:",
        "home_sign_in_create": "ログインしてクイズを作成", "home_role_prompt": "クイズ作成者または教師アカウントについてオーナーに問い合わせてください。",
        "group_quiz_count": "クイズ", "group_subgroup_count": "サブグループ: {count} · クイズとサブグループを表示",
        "group_name_placeholder": "例: 英単語",
        "group_parent_hint": "親グループを選ぶとサブグループを作成できます。さらに下位のグループも作成できます。",
        "group_login_hint": "してから、グループ管理者または教師アカウントを利用してください。",
        "home_question_count": "問題",
        "group_permission_hint": "クイズグループの作成にはグループ管理者または教師アカウントが必要です。"
    },
    "de": {
        "home_all_quizzes": "Alle Quizze", "home_play_hint": "Öffne ein Quiz, um zu spielen.",
        "home_no_quizzes": "Es gibt noch keine Quizze. Erstelle das erste!",
        "group_new_name": "Name der neuen Gruppe", "group_parent_optional": "Übergeordnete Gruppe (optional)",
        "group_top_level": "Oberste Gruppe", "group_create": "Gruppe erstellen",
        "group_created": "Erstellte Gruppen", "group_subgroups": "Untergruppen",
        "group_browse_subgroups": "Öffne diese Untergruppe, um Quizze und weitere Untergruppen zu sehen.",
        "group_quizzes": "Quizze in dieser Gruppe", "group_no_quizzes": "In dieser Gruppe gibt es noch keine Quizze.",
        "group_no_groups": "Noch keine Gruppen. Erstelle oben die erste Gruppe.",
        "group_create_subgroup": "Untergruppe erstellen", "group_subgroup_name": "Name der Untergruppe",
        "group_open_subgroup": "Untergruppe öffnen →",
        "change_log_title": "Änderungsprotokoll", "change_log_intro": "Hier siehst du Neuigkeiten zu Quiz Maker.",
        "change_log_empty": "Es wurden noch keine Änderungen veröffentlicht.",
        "mode_classic": "KLASSISCH", "mode_timed": "ZEITMODUS", "mode_practice": "ÜBUNG",
        "mode_maze": "LABYRINTH", "quiz_created_by": "Erstellt von",
        "home_sign_in_create": "Zum Erstellen eines Quiz anmelden", "home_role_prompt": "Bitte den Inhaber um ein Quiz-Creator- oder Lehrerkonto.",
        "group_quiz_count": "QUIZZE", "group_subgroup_count": "{count} Untergruppen · Quizze und Untergruppen durchsuchen.",
        "group_name_placeholder": "Zum Beispiel: Englischer Wortschatz",
        "group_parent_hint": "Wähle eine übergeordnete Gruppe, um eine Untergruppe zu erstellen. Untergruppen können weitere Untergruppen enthalten.",
        "group_login_hint": "mit einem Gruppenmanager- oder Lehrerkonto, um eine Gruppe zu erstellen.",
        "home_question_count": "FRAGEN",
        "group_permission_hint": "Zum Erstellen von Quizgruppen ist ein Gruppenmanager- oder Lehrerkonto erforderlich."
    },
    "es": {
        "home_all_quizzes": "Todos los cuestionarios", "home_play_hint": "Abre un cuestionario para empezar a jugar.",
        "home_no_quizzes": "Todavía no hay cuestionarios. ¡Crea el primero!",
        "group_new_name": "Nombre del grupo nuevo", "group_parent_optional": "Grupo principal (opcional)",
        "group_top_level": "Grupo de nivel superior", "group_create": "Crear grupo",
        "group_created": "Grupos creados", "group_subgroups": "Subgrupos",
        "group_browse_subgroups": "Abre este subgrupo para ver sus cuestionarios y subgrupos.",
        "group_quizzes": "Cuestionarios de este grupo", "group_no_quizzes": "Este grupo todavía no tiene cuestionarios.",
        "group_no_groups": "Todavía no hay grupos. Crea el primero arriba.",
        "group_create_subgroup": "Crear subgrupo", "group_subgroup_name": "Nombre del subgrupo",
        "group_open_subgroup": "Abrir subgrupo →",
        "change_log_title": "Registro de cambios", "change_log_intro": "Mira las novedades de Quiz Maker.",
        "change_log_empty": "Todavía no se han publicado cambios.",
        "mode_classic": "CLÁSICO", "mode_timed": "CON TIEMPO", "mode_practice": "PRÁCTICA",
        "mode_maze": "LABERINTO", "quiz_created_by": "Creado por",
        "home_sign_in_create": "Inicia sesión para crear un cuestionario", "home_role_prompt": "Pide al propietario una cuenta de creador de cuestionarios o docente.",
        "group_quiz_count": "CUESTIONARIOS", "group_subgroup_count": "{count} subgrupos · Explora cuestionarios y subgrupos.",
        "group_name_placeholder": "Por ejemplo: vocabulario en inglés",
        "group_parent_hint": "Elige un grupo principal para crear un subgrupo. Los subgrupos pueden contener otros subgrupos.",
        "group_login_hint": "con una cuenta de gestor de grupos o docente para crear un grupo.",
        "home_question_count": "PREGUNTAS",
        "group_permission_hint": "Necesitas una cuenta de gestor de grupos o docente para crear grupos."
    },
    "fr": {
        "home_all_quizzes": "Tous les quiz", "home_play_hint": "Ouvrez un quiz pour commencer à jouer.",
        "home_no_quizzes": "Aucun quiz pour le moment. Créez le premier !",
        "group_new_name": "Nom du nouveau groupe", "group_parent_optional": "Groupe parent (facultatif)",
        "group_top_level": "Groupe de premier niveau", "group_create": "Créer le groupe",
        "group_created": "Groupes créés", "group_subgroups": "Sous-groupes",
        "group_browse_subgroups": "Ouvrez ce sous-groupe pour parcourir ses quiz et sous-groupes.",
        "group_quizzes": "Quiz de ce groupe", "group_no_quizzes": "Ce groupe ne contient pas encore de quiz.",
        "group_no_groups": "Aucun groupe pour le moment. Créez le premier ci-dessus.",
        "group_create_subgroup": "Créer un sous-groupe", "group_subgroup_name": "Nom du sous-groupe",
        "group_open_subgroup": "Ouvrir le sous-groupe →",
        "change_log_title": "Journal des modifications", "change_log_intro": "Découvrez les nouveautés de Quiz Maker.",
        "change_log_empty": "Aucune modification n'a encore été publiée.",
        "mode_classic": "CLASSIQUE", "mode_timed": "CHRONOMÉTRÉ", "mode_practice": "ENTRAÎNEMENT",
        "mode_maze": "LABYRINTHE", "quiz_created_by": "Créé par",
        "home_sign_in_create": "Connectez-vous pour créer un quiz", "home_role_prompt": "Demandez au propriétaire un compte créateur de quiz ou enseignant.",
        "group_quiz_count": "QUIZ", "group_subgroup_count": "{count} sous-groupes · Parcourir les quiz et sous-groupes.",
        "group_name_placeholder": "Par exemple : vocabulaire anglais",
        "group_parent_hint": "Choisissez un groupe parent pour créer un sous-groupe. Les sous-groupes peuvent contenir d’autres sous-groupes.",
        "group_login_hint": "avec un compte gestionnaire de groupes ou enseignant pour créer un groupe.",
        "home_question_count": "QUESTIONS",
        "group_permission_hint": "Un compte gestionnaire de groupes ou enseignant est nécessaire pour créer des groupes."
    },
}
for language, page_translations in SITE_PAGE_TRANSLATIONS.items():
    UI_TRANSLATIONS[language].update(page_translations)

PHONE_APP_TRANSLATIONS = {
    "en": {
        "phone_app_label": "PHONE APP", "phone_install": "Install app",
        "phone_device_check": "DEVICE CHECK", "phone_checking_device": "Checking this device…",
        "phone_preparing": "Preparing the phone experience.", "phone_app_link": "Phone app link",
        "phone_copy_link": "Copy link", "phone_control_center": "YOUR CONTROL CENTER",
        "phone_greeting": "Hi,", "phone_home_intro": "Explore quizzes, create something new, and manage your account from one phone-friendly home.",
        "phone_account_info": "ACCOUNT INFO", "phone_account_suffix": "account",
        "phone_coin_balance": "COIN BALANCE",
        "phone_preferences": "Preferences", "phone_browse_quizzes": "Browse and play quizzes",
        "phone_open_full_quiz": "Open the full Quiz Maker in this app", "phone_multiplayer": "Multiplayer",
        "phone_multiplayer_intro": "Join a live quiz or host one for your group",
        "phone_create_quiz": "Create a quiz", "phone_complete_editor": "Use the complete quiz editor",
        "phone_groups": "Quiz groups", "phone_browse_groups": "Browse quizzes by group",
        "phone_leaderboard": "Leaderboard", "phone_saved_scores": "See saved quiz results",
        "phone_bot_controls": "Admin bot controls", "phone_manage_bots": "Manage profiles and server connections",
        "phone_coin_shop": "Coin Shop", "phone_theme_avatar_shop": "coins · themes and avatars",
        "phone_main_bot": "MAIN BOT", "phone_connection_status": "Connection status",
        "phone_refresh": "Refresh", "phone_checking": "Checking…", "phone_loading_server": "Loading server",
        "phone_main_bot_note": "The main bot uses the settings saved on the host PC. Open the full bot panel to edit settings before starting it.",
        "phone_recent_activity": "RECENT ACTIVITY", "phone_bot_log": "Bot log",
        "phone_connect_pc": "Connect to your PC", "phone_full_pc_control": "FULL PC CONTROL",
        "phone_rustdesk_note": "For your whole PC screen, mouse, and keyboard, use RustDesk on your PC and phone. Keep it set to ask for approval on the PC each session; don’t enable unattended access.",
        "phone_get_rustdesk": "Get RustDesk from its official site", "phone_install_heading": "Install this app on your phone",
        "phone_android_steps": "Android: open this page in Chrome and choose Install app from the menu.",
        "phone_iphone_steps": "iPhone: open this page in Safari, tap Share, then Add to Home Screen.",
        "phone_host_note": "The host PC must stay on and connected to the internet for remote bot controls. You must sign in to Quiz Maker first.",
        "phone_home": "Home", "phone_updates": "Updates", "phone_settings": "Settings", "phone_my_pc": "My PC",
        "phone_bots_title": "AFK Bots", "phone_capacity_loading": "Loading…",
        "phone_profiles_intro": "Profiles are shared with the host PC. Bots only connect after you tap Start. Up to 15 bots can run at once, including the main bot.",
        "phone_add_profile": "Add a bot profile", "phone_bot_username": "Bot username",
        "phone_server_address": "Server address", "phone_auth_password": "AuthMe password",
        "phone_optional": "optional", "phone_walking_mode": "Walking mode",
        "phone_walking_off": "Off", "phone_walking_micro": "Occasional short steps",
        "phone_walking_circle": "Circle walk", "phone_circle_radius": "Circle radius (blocks)",
        "phone_step_interval": "Step interval (seconds)", "phone_save_offline": "Save offline profile",
        "phone_password_note": "Passwords are stored on the host PC. Only add profiles for servers you’re allowed to use.",
        "phone_saved_profiles": "SAVED PROFILES", "phone_your_bots": "Your bots",
        "phone_loading_profiles": "Loading profiles…", "phone_no_profiles": "No extra bot profiles yet.",
        "phone_connecting": "Connecting", "phone_disconnected": "Disconnected",
        "phone_server_not_configured": "Server not configured", "phone_bot_name": "Bot username:",
        "phone_start_bot": "Start bot", "phone_stop_bot": "Stop bot", "phone_remove": "Remove",
        "phone_command_placeholder": "Chat or server command", "phone_send": "Send",
        "phone_safety_admin": "This app includes Quiz Maker and Admin-only bot controls—not Windows desktop control.",
        "phone_safety_player": "Use the full Quiz Maker here. Bot controls are available only to Admin and Owner accounts.",
        "phone_connected": "Connected", "phone_circle_radius_short": "radius",
        "phone_walking_summary": "Walking: {walking} | {players} players",
        "phone_command_for": "Chat or command for {username}",
        "phone_active_bots": "{active}/{maximum} active",
        "phone_installed": "App installed on this device", "phone_detected": "Phone detected",
        "phone_desktop_detected": "Desktop or tablet detected",
        "phone_installed_message": "You’re using the home-screen app.",
        "phone_detected_message": "Install Quiz Maker for quick access to quizzes and account tools.",
        "phone_desktop_message": "Open this secure link on your phone to use Quiz Maker in phone mode."
    },
    "pl": {
        "phone_app_label": "APLIKACJA MOBILNA", "phone_install": "Zainstaluj aplikację",
        "phone_device_check": "SPRAWDZANIE URZĄDZENIA", "phone_checking_device": "Sprawdzanie urządzenia…",
        "phone_preparing": "Przygotowywanie widoku mobilnego.", "phone_app_link": "Link do aplikacji",
        "phone_copy_link": "Kopiuj link", "phone_control_center": "TWOJE CENTRUM",
        "phone_greeting": "Cześć,", "phone_home_intro": "Przeglądaj quizy, twórz nowe i zarządzaj kontem z telefonu.",
        "phone_account_info": "INFORMACJE O KONCIE", "phone_account_suffix": "konto",
        "phone_coin_balance": "SALDO MONET",
        "phone_preferences": "Ustawienia", "phone_browse_quizzes": "Przeglądaj i rozwiązuj quizy",
        "phone_open_full_quiz": "Otwórz pełny Quiz Maker w tej aplikacji", "phone_multiplayer": "Wieloosobowy",
        "phone_multiplayer_intro": "Dołącz do quizu na żywo lub poprowadź grę dla grupy",
        "phone_create_quiz": "Utwórz quiz", "phone_complete_editor": "Użyj pełnego edytora quizów",
        "phone_groups": "Grupy quizów", "phone_browse_groups": "Przeglądaj quizy według grup",
        "phone_leaderboard": "Ranking", "phone_saved_scores": "Zobacz zapisane wyniki quizów",
        "phone_bot_controls": "Sterowanie botami (Admin)", "phone_manage_bots": "Zarządzaj profilami i połączeniami z serwerem",
        "phone_coin_shop": "Sklep z monetami", "phone_theme_avatar_shop": "monet · motywy i awatary",
        "phone_main_bot": "GŁÓWNY BOT", "phone_connection_status": "Stan połączenia",
        "phone_refresh": "Odśwież", "phone_checking": "Sprawdzanie…", "phone_loading_server": "Ładowanie serwera",
        "phone_main_bot_note": "Główny bot korzysta z ustawień zapisanych na komputerze hosta. Otwórz panel botów, aby zmienić ustawienia przed uruchomieniem.",
        "phone_recent_activity": "OSTATNIA AKTYWNOŚĆ", "phone_bot_log": "Dziennik bota",
        "phone_connect_pc": "Połącz z komputerem", "phone_full_pc_control": "PEŁNA KONTROLA KOMPUTERA",
        "phone_rustdesk_note": "Do obsługi ekranu, myszy i klawiatury użyj RustDesk na komputerze i telefonie. Wymagaj każdorazowej zgody na komputerze; nie włączaj dostępu bez nadzoru.",
        "phone_get_rustdesk": "Pobierz RustDesk z oficjalnej strony", "phone_install_heading": "Zainstaluj aplikację na telefonie",
        "phone_android_steps": "Android: otwórz stronę w Chrome i wybierz Zainstaluj aplikację z menu.",
        "phone_iphone_steps": "iPhone: otwórz stronę w Safari, wybierz Udostępnij, a następnie Dodaj do ekranu początkowego.",
        "phone_host_note": "Komputer hosta musi być włączony i połączony z internetem. Najpierw zaloguj się do Quiz Maker.",
        "phone_home": "Start", "phone_updates": "Aktualizacje", "phone_settings": "Ustawienia", "phone_my_pc": "Mój komputer",
        "phone_bots_title": "Boty AFK", "phone_capacity_loading": "Ładowanie…",
        "phone_profiles_intro": "Profile są współdzielone z komputerem hosta. Boty łączą się dopiero po naciśnięciu Start. Jednocześnie może działać do 15 botów, łącznie z głównym.",
        "phone_add_profile": "Dodaj profil bota", "phone_bot_username": "Nazwa bota",
        "phone_server_address": "Adres serwera", "phone_auth_password": "Hasło AuthMe",
        "phone_optional": "opcjonalnie", "phone_walking_mode": "Tryb chodzenia",
        "phone_walking_off": "Wyłączony", "phone_walking_micro": "Sporadyczne krótkie kroki",
        "phone_walking_circle": "Chodzenie po okręgu", "phone_circle_radius": "Promień okręgu (bloki)",
        "phone_step_interval": "Odstęp między krokami (sekundy)", "phone_save_offline": "Zapisz profil offline",
        "phone_password_note": "Hasła są przechowywane na komputerze hosta. Dodawaj profile tylko dla serwerów, z których możesz korzystać.",
        "phone_saved_profiles": "ZAPISANE PROFILE", "phone_your_bots": "Twoje boty",
        "phone_loading_profiles": "Ładowanie profili…", "phone_no_profiles": "Brak dodatkowych profili botów.",
        "phone_connecting": "Łączenie", "phone_disconnected": "Rozłączono",
        "phone_server_not_configured": "Serwer nie został skonfigurowany", "phone_bot_name": "Nazwa bota:",
        "phone_start_bot": "Uruchom bota", "phone_stop_bot": "Zatrzymaj bota", "phone_remove": "Usuń",
        "phone_command_placeholder": "Wiadomość lub komenda serwera", "phone_send": "Wyślij",
        "phone_safety_admin": "Aplikacja zawiera Quiz Maker i sterowanie botami tylko dla administratorów — nie steruje komputerem z systemem Windows.",
        "phone_safety_player": "Korzystaj tutaj z Quiz Maker. Sterowanie botami jest dostępne tylko dla administratorów i właściciela.",
        "phone_connected": "Połączono", "phone_circle_radius_short": "promień",
        "phone_walking_summary": "Chodzenie: {walking} | graczy: {players}",
        "phone_command_for": "Czat lub komenda dla {username}",
        "phone_active_bots": "Aktywne boty: {active}/{maximum}",
        "phone_installed": "Aplikacja zainstalowana na tym urządzeniu", "phone_detected": "Wykryto telefon",
        "phone_desktop_detected": "Wykryto komputer lub tablet",
        "phone_installed_message": "Korzystasz z aplikacji dodanej do ekranu głównego.",
        "phone_detected_message": "Zainstaluj Quiz Maker, aby szybko otwierać quizy i narzędzia konta.",
        "phone_desktop_message": "Otwórz ten bezpieczny link na telefonie, aby korzystać z Quiz Maker."
    },
    "ja": {
        "phone_app_label": "スマホアプリ", "phone_install": "アプリをインストール",
        "phone_device_check": "端末を確認", "phone_checking_device": "端末を確認中…",
        "phone_preparing": "スマホ表示を準備しています。", "phone_app_link": "アプリのリンク",
        "phone_copy_link": "リンクをコピー", "phone_control_center": "コントロールセンター",
        "phone_greeting": "こんにちは、", "phone_home_intro": "スマホからクイズの閲覧や作成、アカウント管理ができます。",
        "phone_account_info": "アカウント情報", "phone_account_suffix": "アカウント",
        "phone_coin_balance": "コイン残高",
        "phone_preferences": "設定", "phone_browse_quizzes": "クイズを探してプレイ",
        "phone_open_full_quiz": "このアプリで Quiz Maker を開く", "phone_multiplayer": "マルチプレイ",
        "phone_multiplayer_intro": "ライブクイズに参加、またはグループで開催",
        "phone_create_quiz": "クイズを作成", "phone_complete_editor": "すべての編集機能を使う",
        "phone_groups": "クイズグループ", "phone_browse_groups": "グループ別にクイズを表示",
        "phone_leaderboard": "ランキング", "phone_saved_scores": "保存したクイズ結果を見る",
        "phone_bot_controls": "管理者ボット操作", "phone_manage_bots": "プロファイルとサーバー接続を管理",
        "phone_coin_shop": "コインショップ", "phone_theme_avatar_shop": "コイン · テーマとアバター",
        "phone_main_bot": "メインボット", "phone_connection_status": "接続状態",
        "phone_refresh": "更新", "phone_checking": "確認中…", "phone_loading_server": "サーバーを読み込み中",
        "phone_main_bot_note": "メインボットはホストPCに保存された設定を使用します。起動前にボットパネルで設定を変更してください。",
        "phone_recent_activity": "最近のアクティビティ", "phone_bot_log": "ボットログ",
        "phone_connect_pc": "PCに接続", "phone_full_pc_control": "PC全体の操作",
        "phone_rustdesk_note": "PC画面、マウス、キーボードの操作にはRustDeskを使用してください。毎回PC側で接続を承認し、無人アクセスは有効にしないでください。",
        "phone_get_rustdesk": "公式サイトからRustDeskを入手", "phone_install_heading": "スマホにアプリを追加",
        "phone_android_steps": "Android: Chromeでこのページを開き、メニューからアプリをインストールします。",
        "phone_iphone_steps": "iPhone: Safariで開き、共有からホーム画面に追加します。",
        "phone_host_note": "ボット操作にはホストPCの電源とインターネット接続が必要です。先にQuiz Makerへサインインしてください。",
        "phone_home": "ホーム", "phone_updates": "更新", "phone_settings": "設定", "phone_my_pc": "PC",
        "phone_bots_title": "AFKボット", "phone_capacity_loading": "読み込み中…",
        "phone_profiles_intro": "プロファイルはホストPCと共有されます。開始を押すまでボットは接続しません。メインを含め最大15体を同時に実行できます。",
        "phone_add_profile": "ボットプロファイルを追加", "phone_bot_username": "ボット名",
        "phone_server_address": "サーバーアドレス", "phone_auth_password": "AuthMeパスワード",
        "phone_optional": "任意", "phone_walking_mode": "歩行モード",
        "phone_walking_off": "オフ", "phone_walking_micro": "ときどき短く移動",
        "phone_walking_circle": "円を描いて歩く", "phone_circle_radius": "円の半径（ブロック）",
        "phone_step_interval": "歩行間隔（秒）", "phone_save_offline": "オフラインプロファイルを保存",
        "phone_password_note": "パスワードはホストPCに保存されます。利用許可のあるサーバーだけ登録してください。",
        "phone_saved_profiles": "保存済みプロファイル", "phone_your_bots": "ボット一覧",
        "phone_loading_profiles": "プロファイルを読み込み中…", "phone_no_profiles": "追加プロファイルはありません。",
        "phone_connecting": "接続中", "phone_disconnected": "未接続",
        "phone_server_not_configured": "サーバー未設定", "phone_bot_name": "ボット名:",
        "phone_start_bot": "ボットを開始", "phone_stop_bot": "ボットを停止", "phone_remove": "削除",
        "phone_command_placeholder": "チャットまたはサーバーコマンド", "phone_send": "送信",
        "phone_safety_admin": "このアプリにはQuiz Makerと管理者専用のボット操作が含まれます。Windowsデスクトップは操作できません。",
        "phone_safety_player": "Quiz Makerを利用できます。ボット操作は管理者とオーナーのみ使用できます。",
        "phone_connected": "接続済み", "phone_circle_radius_short": "半径",
        "phone_walking_summary": "歩行: {walking} | プレイヤー数: {players}",
        "phone_command_for": "{username}へのチャットまたはコマンド",
        "phone_active_bots": "稼働中: {active}/{maximum}",
        "phone_installed": "この端末にアプリをインストール済み", "phone_detected": "スマホを検出",
        "phone_desktop_detected": "PCまたはタブレットを検出",
        "phone_installed_message": "ホーム画面アプリを使用中です。",
        "phone_detected_message": "クイズやアカウントにすぐアクセスするにはQuiz Makerをインストールしてください。",
        "phone_desktop_message": "スマホでこの安全なリンクを開くとモバイル表示を利用できます。"
    },
    "de": {
        "phone_app_label": "HANDY-APP", "phone_install": "App installieren",
        "phone_device_check": "GERÄTEPRÜFUNG", "phone_checking_device": "Gerät wird geprüft…",
        "phone_preparing": "Handyansicht wird vorbereitet.", "phone_app_link": "App-Link",
        "phone_copy_link": "Link kopieren", "phone_control_center": "DEINE ZENTRALE",
        "phone_greeting": "Hallo,", "phone_home_intro": "Quizze entdecken, eigene Quizze erstellen und dein Konto bequem vom Handy verwalten.",
        "phone_account_info": "KONTOINFO", "phone_account_suffix": "Konto",
        "phone_coin_balance": "MÜNZSTAND",
        "phone_preferences": "Einstellungen", "phone_browse_quizzes": "Quizze ansehen und spielen",
        "phone_open_full_quiz": "Quiz Maker vollständig in dieser App öffnen", "phone_multiplayer": "Mehrspieler",
        "phone_multiplayer_intro": "Live-Quiz beitreten oder für deine Gruppe veranstalten",
        "phone_create_quiz": "Quiz erstellen", "phone_complete_editor": "Den vollständigen Quiz-Editor verwenden",
        "phone_groups": "Quizgruppen", "phone_browse_groups": "Quizze nach Gruppe durchsuchen",
        "phone_leaderboard": "Bestenliste", "phone_saved_scores": "Gespeicherte Ergebnisse ansehen",
        "phone_bot_controls": "Admin-Botsteuerung", "phone_manage_bots": "Profile und Serververbindungen verwalten",
        "phone_coin_shop": "Münz-Shop", "phone_theme_avatar_shop": "Münzen · Designs und Avatare",
        "phone_main_bot": "HAUPTBOT", "phone_connection_status": "Verbindungsstatus",
        "phone_refresh": "Aktualisieren", "phone_checking": "Wird geprüft…", "phone_loading_server": "Server wird geladen",
        "phone_main_bot_note": "Der Hauptbot verwendet die Einstellungen auf dem Host-PC. Öffne vor dem Start das Bot-Panel, um sie zu bearbeiten.",
        "phone_recent_activity": "LETZTE AKTIVITÄT", "phone_bot_log": "Bot-Protokoll",
        "phone_connect_pc": "Mit deinem PC verbinden", "phone_full_pc_control": "VOLLER PC-ZUGRIFF",
        "phone_rustdesk_note": "Für Bildschirm, Maus und Tastatur deines PCs verwende RustDesk auf PC und Handy. Verlange jedes Mal eine Bestätigung am PC und aktiviere keinen unbeaufsichtigten Zugriff.",
        "phone_get_rustdesk": "RustDesk von der offiziellen Website laden", "phone_install_heading": "App auf dem Handy installieren",
        "phone_android_steps": "Android: Seite in Chrome öffnen und im Menü App installieren wählen.",
        "phone_iphone_steps": "iPhone: Seite in Safari öffnen, Teilen antippen und Zum Home-Bildschirm wählen.",
        "phone_host_note": "Der Host-PC muss eingeschaltet und online sein. Melde dich zuerst bei Quiz Maker an.",
        "phone_home": "Start", "phone_updates": "Neuigkeiten", "phone_settings": "Einstellungen", "phone_my_pc": "Mein PC",
        "phone_bots_title": "AFK-Bots", "phone_capacity_loading": "Wird geladen…",
        "phone_profiles_intro": "Profile werden mit dem Host-PC geteilt. Bots verbinden sich erst nach Start. Einschließlich Hauptbot können bis zu 15 Bots laufen.",
        "phone_add_profile": "Botprofil hinzufügen", "phone_bot_username": "Bot-Benutzername",
        "phone_server_address": "Serveradresse", "phone_auth_password": "AuthMe-Passwort",
        "phone_optional": "optional", "phone_walking_mode": "Laufmodus",
        "phone_walking_off": "Aus", "phone_walking_micro": "Gelegentliche kurze Schritte",
        "phone_walking_circle": "Im Kreis laufen", "phone_circle_radius": "Kreisradius (Blöcke)",
        "phone_step_interval": "Schrittintervall (Sekunden)", "phone_save_offline": "Offline-Profil speichern",
        "phone_password_note": "Passwörter werden auf dem Host-PC gespeichert. Füge nur Server hinzu, die du verwenden darfst.",
        "phone_saved_profiles": "GESPEICHERTE PROFILE", "phone_your_bots": "Deine Bots",
        "phone_loading_profiles": "Profile werden geladen…", "phone_no_profiles": "Noch keine zusätzlichen Botprofile.",
        "phone_connecting": "Verbindet", "phone_disconnected": "Getrennt",
        "phone_server_not_configured": "Server nicht eingerichtet", "phone_bot_name": "Botname:",
        "phone_start_bot": "Bot starten", "phone_stop_bot": "Bot stoppen", "phone_remove": "Entfernen",
        "phone_command_placeholder": "Chat- oder Serverbefehl", "phone_send": "Senden",
        "phone_safety_admin": "Diese App enthält Quiz Maker und Admin-Botsteuerung, aber keine Windows-Desktopsteuerung.",
        "phone_safety_player": "Nutze hier Quiz Maker. Botsteuerung ist nur für Admin- und Owner-Konten verfügbar.",
        "phone_connected": "Verbunden", "phone_circle_radius_short": "Radius",
        "phone_walking_summary": "Laufen: {walking} | {players} Spieler",
        "phone_command_for": "Chat oder Befehl für {username}",
        "phone_active_bots": "{active}/{maximum} aktiv",
        "phone_installed": "App auf diesem Gerät installiert", "phone_detected": "Handy erkannt",
        "phone_desktop_detected": "Desktop oder Tablet erkannt",
        "phone_installed_message": "Du verwendest die Startbildschirm-App.",
        "phone_detected_message": "Installiere Quiz Maker für schnellen Zugriff auf Quizze und Kontofunktionen.",
        "phone_desktop_message": "Öffne diesen sicheren Link auf deinem Handy für die mobile Ansicht."
    },
    "es": {
        "phone_app_label": "APP MÓVIL", "phone_install": "Instalar aplicación",
        "phone_device_check": "COMPROBACIÓN DEL DISPOSITIVO", "phone_checking_device": "Comprobando este dispositivo…",
        "phone_preparing": "Preparando la experiencia móvil.", "phone_app_link": "Enlace de la app",
        "phone_copy_link": "Copiar enlace", "phone_control_center": "TU CENTRO DE CONTROL",
        "phone_greeting": "Hola,", "phone_home_intro": "Explora cuestionarios, crea nuevos y administra tu cuenta desde el móvil.",
        "phone_account_info": "INFORMACIÓN DE LA CUENTA", "phone_account_suffix": "cuenta",
        "phone_coin_balance": "SALDO DE MONEDAS",
        "phone_preferences": "Preferencias", "phone_browse_quizzes": "Explorar y jugar cuestionarios",
        "phone_open_full_quiz": "Abrir Quiz Maker completo en esta app", "phone_multiplayer": "Multijugador",
        "phone_multiplayer_intro": "Únete a un cuestionario en directo o aloja uno para tu grupo",
        "phone_create_quiz": "Crear un cuestionario", "phone_complete_editor": "Usar el editor completo",
        "phone_groups": "Grupos de cuestionarios", "phone_browse_groups": "Explorar cuestionarios por grupo",
        "phone_leaderboard": "Clasificación", "phone_saved_scores": "Ver resultados guardados",
        "phone_bot_controls": "Control de bots para Admin", "phone_manage_bots": "Administrar perfiles y conexiones",
        "phone_coin_shop": "Tienda de monedas", "phone_theme_avatar_shop": "monedas · temas y avatares",
        "phone_main_bot": "BOT PRINCIPAL", "phone_connection_status": "Estado de conexión",
        "phone_refresh": "Actualizar", "phone_checking": "Comprobando…", "phone_loading_server": "Cargando servidor",
        "phone_main_bot_note": "El bot principal usa la configuración del PC anfitrión. Abre el panel de bots para cambiarla antes de iniciarlo.",
        "phone_recent_activity": "ACTIVIDAD RECIENTE", "phone_bot_log": "Registro del bot",
        "phone_connect_pc": "Conectar con tu PC", "phone_full_pc_control": "CONTROL TOTAL DEL PC",
        "phone_rustdesk_note": "Para controlar la pantalla, el ratón y el teclado del PC, usa RustDesk en ambos dispositivos. Pide aprobación en el PC en cada sesión y no habilites el acceso desatendido.",
        "phone_get_rustdesk": "Obtener RustDesk del sitio oficial", "phone_install_heading": "Instalar la app en el móvil",
        "phone_android_steps": "Android: abre esta página en Chrome y elige Instalar aplicación en el menú.",
        "phone_iphone_steps": "iPhone: abre la página en Safari, toca Compartir y luego Añadir a pantalla de inicio.",
        "phone_host_note": "El PC anfitrión debe estar encendido y conectado. Inicia sesión en Quiz Maker primero.",
        "phone_home": "Inicio", "phone_updates": "Novedades", "phone_settings": "Ajustes", "phone_my_pc": "Mi PC",
        "phone_bots_title": "Bots AFK", "phone_capacity_loading": "Cargando…",
        "phone_profiles_intro": "Los perfiles se comparten con el PC anfitrión. Los bots solo se conectan al pulsar Iniciar. Pueden funcionar hasta 15, incluido el principal.",
        "phone_add_profile": "Añadir perfil de bot", "phone_bot_username": "Nombre del bot",
        "phone_server_address": "Dirección del servidor", "phone_auth_password": "Contraseña de AuthMe",
        "phone_optional": "opcional", "phone_walking_mode": "Modo de movimiento",
        "phone_walking_off": "Desactivado", "phone_walking_micro": "Pasos cortos ocasionales",
        "phone_walking_circle": "Caminar en círculo", "phone_circle_radius": "Radio del círculo (bloques)",
        "phone_step_interval": "Intervalo de pasos (segundos)", "phone_save_offline": "Guardar perfil sin conexión",
        "phone_password_note": "Las contraseñas se guardan en el PC anfitrión. Añade solo servidores que tengas permiso para usar.",
        "phone_saved_profiles": "PERFILES GUARDADOS", "phone_your_bots": "Tus bots",
        "phone_loading_profiles": "Cargando perfiles…", "phone_no_profiles": "Todavía no hay perfiles de bots adicionales.",
        "phone_connecting": "Conectando", "phone_disconnected": "Desconectado",
        "phone_server_not_configured": "Servidor sin configurar", "phone_bot_name": "Nombre del bot:",
        "phone_start_bot": "Iniciar bot", "phone_stop_bot": "Detener bot", "phone_remove": "Eliminar",
        "phone_command_placeholder": "Chat o comando del servidor", "phone_send": "Enviar",
        "phone_safety_admin": "Esta app incluye Quiz Maker y controles de bots solo para administradores, no el control del escritorio de Windows.",
        "phone_safety_player": "Usa Quiz Maker aquí. Los controles de bots solo están disponibles para Admin y Owner.",
        "phone_connected": "Conectado", "phone_circle_radius_short": "radio",
        "phone_walking_summary": "Movimiento: {walking} | {players} jugadores",
        "phone_command_for": "Chat o comando para {username}",
        "phone_active_bots": "{active}/{maximum} activos",
        "phone_installed": "App instalada en este dispositivo", "phone_detected": "Teléfono detectado",
        "phone_desktop_detected": "Ordenador o tableta detectado",
        "phone_installed_message": "Estás usando la app de la pantalla de inicio.",
        "phone_detected_message": "Instala Quiz Maker para acceder rápidamente a cuestionarios y herramientas de cuenta.",
        "phone_desktop_message": "Abre este enlace seguro en tu móvil para usar Quiz Maker en modo móvil."
    },
    "fr": {
        "phone_app_label": "APPLICATION MOBILE", "phone_install": "Installer l’application",
        "phone_device_check": "VÉRIFICATION DE L’APPAREIL", "phone_checking_device": "Vérification de cet appareil…",
        "phone_preparing": "Préparation de l’expérience mobile.", "phone_app_link": "Lien de l’application",
        "phone_copy_link": "Copier le lien", "phone_control_center": "VOTRE CENTRE DE CONTRÔLE",
        "phone_greeting": "Bonjour,", "phone_home_intro": "Parcourez des quiz, créez-en et gérez votre compte depuis votre téléphone.",
        "phone_account_info": "INFORMATIONS DU COMPTE", "phone_account_suffix": "compte",
        "phone_coin_balance": "SOLDE DE PIÈCES",
        "phone_preferences": "Préférences", "phone_browse_quizzes": "Parcourir et jouer aux quiz",
        "phone_open_full_quiz": "Ouvrir Quiz Maker complet dans cette appli", "phone_multiplayer": "Multijoueur",
        "phone_multiplayer_intro": "Rejoindre un quiz en direct ou en organiser un pour votre groupe",
        "phone_create_quiz": "Créer un quiz", "phone_complete_editor": "Utiliser l’éditeur complet",
        "phone_groups": "Groupes de quiz", "phone_browse_groups": "Parcourir les quiz par groupe",
        "phone_leaderboard": "Classement", "phone_saved_scores": "Voir les résultats enregistrés",
        "phone_bot_controls": "Contrôle des bots Admin", "phone_manage_bots": "Gérer les profils et les connexions",
        "phone_coin_shop": "Boutique de pièces", "phone_theme_avatar_shop": "pièces · thèmes et avatars",
        "phone_main_bot": "BOT PRINCIPAL", "phone_connection_status": "État de la connexion",
        "phone_refresh": "Actualiser", "phone_checking": "Vérification…", "phone_loading_server": "Chargement du serveur",
        "phone_main_bot_note": "Le bot principal utilise les réglages enregistrés sur le PC hôte. Ouvrez le panneau des bots pour les modifier avant le démarrage.",
        "phone_recent_activity": "ACTIVITÉ RÉCENTE", "phone_bot_log": "Journal du bot",
        "phone_connect_pc": "Se connecter à votre PC", "phone_full_pc_control": "CONTRÔLE COMPLET DU PC",
        "phone_rustdesk_note": "Pour contrôler l’écran, la souris et le clavier du PC, utilisez RustDesk sur les deux appareils. Demandez une approbation sur le PC à chaque session et n’activez pas l’accès sans surveillance.",
        "phone_get_rustdesk": "Télécharger RustDesk sur le site officiel", "phone_install_heading": "Installer l’appli sur votre téléphone",
        "phone_android_steps": "Android : ouvrez cette page dans Chrome et choisissez Installer l’application dans le menu.",
        "phone_iphone_steps": "iPhone : ouvrez cette page dans Safari, touchez Partager, puis Sur l’écran d’accueil.",
        "phone_host_note": "Le PC hôte doit rester allumé et connecté à Internet. Connectez-vous d’abord à Quiz Maker.",
        "phone_home": "Accueil", "phone_updates": "Nouveautés", "phone_settings": "Paramètres", "phone_my_pc": "Mon PC",
        "phone_bots_title": "Bots AFK", "phone_capacity_loading": "Chargement…",
        "phone_profiles_intro": "Les profils sont partagés avec le PC hôte. Les bots ne se connectent qu’après avoir appuyé sur Démarrer. Jusqu’à 15 bots peuvent fonctionner, bot principal inclus.",
        "phone_add_profile": "Ajouter un profil de bot", "phone_bot_username": "Nom du bot",
        "phone_server_address": "Adresse du serveur", "phone_auth_password": "Mot de passe AuthMe",
        "phone_optional": "facultatif", "phone_walking_mode": "Mode de déplacement",
        "phone_walking_off": "Désactivé", "phone_walking_micro": "Petits pas occasionnels",
        "phone_walking_circle": "Marcher en cercle", "phone_circle_radius": "Rayon du cercle (blocs)",
        "phone_step_interval": "Intervalle des pas (secondes)", "phone_save_offline": "Enregistrer le profil hors ligne",
        "phone_password_note": "Les mots de passe sont stockés sur le PC hôte. N’ajoutez que des serveurs que vous êtes autorisé à utiliser.",
        "phone_saved_profiles": "PROFILS ENREGISTRÉS", "phone_your_bots": "Vos bots",
        "phone_loading_profiles": "Chargement des profils…", "phone_no_profiles": "Aucun profil de bot supplémentaire.",
        "phone_connecting": "Connexion", "phone_disconnected": "Déconnecté",
        "phone_server_not_configured": "Serveur non configuré", "phone_bot_name": "Nom du bot :",
        "phone_start_bot": "Démarrer le bot", "phone_stop_bot": "Arrêter le bot", "phone_remove": "Supprimer",
        "phone_command_placeholder": "Chat ou commande serveur", "phone_send": "Envoyer",
        "phone_safety_admin": "Cette appli inclut Quiz Maker et les commandes de bots réservées aux administrateurs, pas le contrôle du bureau Windows.",
        "phone_safety_player": "Utilisez Quiz Maker ici. Les commandes de bots sont réservées aux comptes Admin et Owner.",
        "phone_connected": "Connecté", "phone_circle_radius_short": "rayon",
        "phone_walking_summary": "Déplacement : {walking} | {players} joueurs",
        "phone_command_for": "Chat ou commande pour {username}",
        "phone_active_bots": "{active}/{maximum} actifs",
        "phone_installed": "Application installée sur cet appareil", "phone_detected": "Téléphone détecté",
        "phone_desktop_detected": "Ordinateur ou tablette détecté",
        "phone_installed_message": "Vous utilisez l’application de l’écran d’accueil.",
        "phone_detected_message": "Installez Quiz Maker pour accéder rapidement aux quiz et aux outils du compte.",
        "phone_desktop_message": "Ouvrez ce lien sécurisé sur votre téléphone pour utiliser Quiz Maker en mode mobile."
    },
}
COINS_PER_CORRECT_ANSWER = 1
QUIZ_COMPLETION_BONUS = 4
SHOP_CATALOG = {
    "ocean-theme": {
        "name": "Ocean Theme",
        "description": "A calm blue look across Quiz Maker.",
        "category": "theme",
        "price": 20,
        "icon": "🌊",
        "primary": "#147a9c",
        "accent": "#55c8d8",
        "background": "#edf8fb",
    },
    "sunset-theme": {
        "name": "Sunset Theme",
        "description": "Warm coral colors for your pages.",
        "category": "theme",
        "price": 20,
        "icon": "🌅",
        "primary": "#c34b62",
        "accent": "#ffbd69",
        "background": "#fff4ea",
    },
    "forest-theme": {
        "name": "Forest Theme",
        "description": "Fresh green colors for the site.",
        "category": "theme",
        "price": 20,
        "icon": "🌿",
        "primary": "#25805a",
        "accent": "#a8d879",
        "background": "#edf8f1",
    },
    "fox-avatar": {
        "name": "Fox Avatar",
        "description": "Show a fox beside your account name.",
        "category": "avatar",
        "price": 10,
        "icon": "🦊",
    },
    "rocket-avatar": {
        "name": "Rocket Avatar",
        "description": "Show a rocket beside your account name.",
        "category": "avatar",
        "price": 10,
        "icon": "🚀",
    },
    "cat-avatar": {
        "name": "Cat Avatar",
        "description": "Show a cat beside your account name.",
        "category": "avatar",
        "price": 10,
        "icon": "🐱",
    },
}
AFK_BOT_BASE_URL = "http://127.0.0.1:4173"
AFK_BOT_PROXY_METHODS = {
    "control/": {"GET"},
    "control/app.js": {"GET"},
    "control/styles.css": {"GET"},
    "api/status": {"GET"},
    "api/bots": {"GET", "POST"},
    "api/events": {"GET"},
    "api/start": {"POST"},
    "api/stop": {"POST"},
    "api/reconnect": {"POST"},
    "api/settings": {"POST"},
    "api/command": {"POST"},
    "api/schedule": {"POST", "DELETE"},
}
ACHIEVEMENTS = {
    "first_quiz": ("First Finish", "Complete your first quiz."),
    "five_quizzes": ("Getting Started", "Complete 5 quizzes."),
    "ten_quizzes": ("Regular Player", "Complete 10 quizzes."),
    "twenty_five_quizzes": ("Quiz Fan", "Complete 25 quizzes."),
    "fifty_quizzes": ("Quiz Expert", "Complete 50 quizzes."),
    "one_hundred_quizzes": ("Quiz Legend", "Complete 100 quizzes."),
    "perfect_score": ("Perfect Score", "Get every question right in a quiz."),
    "five_perfect_scores": ("Perfectionist", "Get a perfect score 5 times."),
    "ten_perfect_scores": ("Flawless Player", "Get a perfect score 10 times."),
    "twenty_five_perfect_scores": ("Master of Perfection", "Get a perfect score 25 times."),
    "quick_thinker": ("Quick Thinker", "Finish a quiz in under 30 seconds."),
    "ten_quick_scores": ("Speed Runner", "Finish 10 quizzes in under 30 seconds."),
    "twenty_five_quick_scores": ("Lightning Fast", "Finish 25 quizzes in under 30 seconds."),
    "two_quizzes": ("Double Feature", "Complete 2 quizzes."),
    "three_quizzes": ("On a Roll", "Complete 3 quizzes."),
    "three_unique_quizzes": ("Curious Mind", "Complete 3 different quizzes."),
    "five_unique_quizzes": ("Quiz Explorer", "Complete 5 different quizzes."),
    "score_ace": ("Score Ace", "Earn at least 80% on a quiz."),
    "triple_perfect": ("Triple Crown", "Get 3 perfect quiz scores in a row."),
    "timed_finish": ("Against the Clock", "Complete a timed quiz."),
    "maze_navigator": ("Maze Navigator", "Complete every question in a maze quiz correctly."),
}
DEFAULT_QUIZ_THEME = {
    "primary_color": "#5423a5",
    "accent_color": "#ffd447",
    "background_color": "#ffffff",
    "background_style": "solid",
    "button_style": "rounded",
    "font_style": "system",
}

STYLES = """
<style>
    [hidden] { display: none !important; }
    :root {
        color-scheme: light;
        --purple: #5423a5;
        --purple-dark: #35116f;
        --yellow: #ffd447;
        --ink: #20243a;
        --muted: #65708b;
        --surface: #ffffff;
        --background: #f3f4fb;
        --border: #e3e5ef;
    }
    * { box-sizing: border-box; }
    body {
        margin: 0;
        background: var(--app-page-background, var(--background));
        color: var(--ink);
        font-family: "Segoe UI", Arial, sans-serif;
    }
    a { color: inherit; }
    .topbar {
        background: var(--app-primary, var(--purple));
        color: white;
        padding: 14px 22px;
    }
    .topbar-inner {
        max-width: 1040px;
        margin: 0 auto;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 18px;
    }
    .brand {
        color: white;
        text-decoration: none;
        font-size: 21px;
        font-weight: 800;
        letter-spacing: .2px;
    }
    .nav-links { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 18px; }
    .nav-links a { color: white; text-decoration: none; font-weight: 650; }
    .nav-links a:hover { text-decoration: underline; }
    .nav-logout { margin: 0; }
    .nav-logout button {
        padding: 0; border: 0; background: transparent; color: white;
        font: inherit; font-weight: 650; cursor: pointer;
    }
    .page { width: min(940px, calc(100% - 32px)); margin: 36px auto 70px; }
    .hero {
        background: linear-gradient(125deg, var(--app-primary, var(--purple)), #8252d6);
        color: white;
        padding: clamp(26px, 6vw, 56px);
        border-radius: 24px;
        box-shadow: 0 14px 32px #35116f26;
    }
    .hero h1 { font-size: clamp(32px, 6vw, 52px); margin: 0 0 12px; }
    .hero p { max-width: 610px; margin: 0 0 24px; font-size: 18px; line-height: 1.55; }
    .button {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        border: 0;
        border-radius: 12px;
        background: var(--app-accent, var(--yellow));
        color: #2c2051;
        padding: 13px 20px;
        font: inherit;
        font-weight: 800;
        text-decoration: none;
        cursor: pointer;
        transition: transform .16s ease, box-shadow .16s ease, filter .16s ease;
    }
    .button:hover { filter: brightness(.96); transform: translateY(-1px); box-shadow: 0 7px 18px #24173d20; }
    .button.secondary {
        background: var(--secondary-surface, #ede7fb);
        color: var(--secondary-ink, var(--purple-dark));
    }
    .section-heading {
        margin: 34px 0 16px;
        display: flex;
        align-items: end;
        justify-content: space-between;
        gap: 16px;
    }
    .section-heading h2 { margin: 0; font-size: 26px; }
    .section-heading p { margin: 0; color: var(--muted); }
    .quiz-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 16px; }
    .quiz-card {
        display: flex;
        min-height: 200px;
        flex-direction: column;
        align-items: flex-start;
        padding: 22px;
        background: var(--app-surface, var(--surface));
        border: 1px solid var(--border);
        border-radius: 18px;
        box-shadow: 0 5px 16px #22243a0a;
        transition: transform .18s ease, box-shadow .18s ease;
    }
    .quiz-card:hover { transform: translateY(-3px); box-shadow: 0 14px 30px #22243a16; }
    .quiz-card h3 { margin: 0 0 8px; font-size: 21px; }
    .quiz-card p { color: var(--muted); margin: 0 0 20px; line-height: 1.5; }
    .quiz-icon { display: inline-grid; width: 48px; height: 48px; place-items: center; margin-bottom: 12px; border-radius: 14px; background: color-mix(in srgb, var(--app-primary, var(--purple)) 10%, var(--app-surface, var(--surface))); font-size: 27px; }
    .admin-icon-form { display: grid; gap: 8px; margin: 10px 0; }
    .quiz-card-actions { display: flex; flex-wrap: wrap; gap: 9px; margin-top: auto; }
    .danger-button {
        border: 1px solid #f1c5c2;
        border-radius: 12px;
        background: #fff1f0;
        color: #a3211b;
        padding: 12px 16px;
        font: inherit;
        font-weight: 750;
        cursor: pointer;
    }
    .danger-button:hover { background: #ffe4e2; }
    .tag { color: var(--app-primary, var(--purple)); font-weight: 750; font-size: 13px; margin-bottom: 12px; }
    .panel {
        padding: clamp(20px, 5vw, 38px);
        background: var(--app-surface, var(--surface));
        border: 1px solid var(--border);
        border-radius: 22px;
        box-shadow: 0 8px 26px #22243a0c;
    }
    .panel h1 { margin: 0 0 8px; font-size: clamp(27px, 5vw, 38px); }
    .muted { color: var(--muted); line-height: 1.55; }
    .creator-banner {
        position: relative;
        overflow: hidden;
        margin: 0 0 24px;
        padding: 22px 24px;
        border: 1px solid #ffffff50;
        border-radius: 18px;
        background: linear-gradient(120deg, #35116f, #7542c4 58%, #a879e9);
        color: white;
        box-shadow: 0 12px 26px #35116f30;
    }
    .creator-banner::after {
        position: absolute;
        top: -55px;
        right: -24px;
        width: 170px;
        height: 170px;
        border: 1px solid #ffffff35;
        border-radius: 50%;
        box-shadow: 0 0 0 18px #ffffff12, 0 0 0 38px #ffffff0a;
        content: "";
        pointer-events: none;
    }
    .creator-kicker {
        margin: 0 0 5px;
        color: #eadcff;
        font-size: 11px;
        font-weight: 850;
        letter-spacing: .18em;
        text-transform: uppercase;
    }
    .creator-name {
        margin: 0;
        font-size: clamp(23px, 4vw, 30px);
        font-weight: 850;
        letter-spacing: -.025em;
    }
    .creator-caption { margin: 5px 0 0; color: #f0e9ff; font-size: 14px; }
    .quiz-customization {
        margin: 20px 0;
        padding: 18px;
        border: 1px solid var(--border);
        border-radius: 14px;
        background: var(--app-surface, #fbfaff);
    }
    .quiz-customization summary { cursor: pointer; font-weight: 800; }
    .customization-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
    input[type="color"] {
        display: block;
        width: 100%;
        height: 44px;
        border: 1px solid #cdd1e0;
        border-radius: 9px;
        background: var(--app-surface, var(--surface));
        cursor: pointer;
    }
    .game-panel {
        border-color: var(--app-primary, var(--quiz-primary, var(--purple)));
        background: var(--app-surface, var(--quiz-background, var(--surface)));
        font-family: var(--quiz-font, inherit);
    }
    .game-panel .tag, .game-panel .game-question { color: var(--app-primary, var(--quiz-primary, var(--purple))); }
    .game-panel .game-progress span { background: var(--app-primary, var(--quiz-primary, var(--purple))); }
    .game-panel .button:not(.secondary) {
        background: var(--app-accent, var(--quiz-accent, var(--yellow)));
        border-radius: var(--quiz-button-radius, 12px);
    }
    .game-panel .answer-button { border-radius: var(--quiz-button-radius, 14px); }
    .game-panel .answer-button:hover:not(:disabled),
    .game-panel .answer-button.selected {
        border-color: var(--app-primary, var(--quiz-primary, var(--purple)));
    }
    .quiz-credit { margin: 12px 0 0; text-align: center; }
    label { display: block; font-weight: 700; margin: 14px 0 7px; }
    input[type="text"], textarea, select {
        width: 100%;
        border: 1px solid #cdd1e0;
        border-radius: 10px;
        padding: 12px 13px;
        font: inherit;
        color: var(--ink);
        background: var(--app-surface, var(--surface));
    }
    textarea { min-height: 74px; resize: vertical; }
    input:focus, textarea:focus { outline: 3px solid #5423a52c; border-color: var(--purple); }
    .question-card {
        margin: 22px 0;
        padding: 18px;
        border: 1px solid var(--border);
        border-radius: 15px;
        background: var(--app-surface, #fbfaff);
    }
    .question-card h3 { margin: 0 0 8px; }
    .answer-row { display: grid; grid-template-columns: 24px 1fr 38px; gap: 9px; align-items: center; margin: 8px 0; }
    .answer-row input[type="radio"] { accent-color: var(--purple); width: 18px; height: 18px; }
    .answer-row input[type="checkbox"] { accent-color: var(--purple); width: 18px; height: 18px; }
    .answer-row input[type="text"] { padding: 10px; }
    .question-image-preview, .answer-image-preview {
        display: block; max-width: min(100%, 360px); max-height: 220px;
        object-fit: contain; margin: 10px 0; border-radius: 12px;
    }
    .answer-image-preview { max-width: 180px; max-height: 120px; }
    .answer-row { grid-template-columns: 24px minmax(0, 1fr) 38px; }
    .answer-content { min-width: 0; }
    .quiz-question-image { display: block; max-width: min(100%, 640px); max-height: 360px; object-fit: contain; margin: 16px auto; border-radius: 14px; }
    .answer-button img { display: block; max-width: 100%; max-height: 180px; object-fit: contain; margin: 0 auto 8px; border-radius: 10px; }
    .quiz-mode-timer { font-size: 20px; font-weight: 800; color: var(--app-primary, var(--purple)); }
    .small-button {
        border: 1px solid var(--border);
        border-radius: 9px;
        padding: 8px 11px;
        background: var(--app-surface, var(--surface));
        color: var(--ink);
        font: inherit;
        cursor: pointer;
    }
    .small-button:disabled { opacity: .55; cursor: not-allowed; }
    .small-button.delete-question { border-color: #b42318; color: #b42318; }
    .form-actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 20px; }
    .error { color: #b42318; min-height: 24px; font-weight: 650; }
    .game-panel { text-align: center; }
    .game-progress { height: 9px; overflow: hidden; background: #e8e4f2; border-radius: 8px; margin: 20px 0 28px; }
    .game-progress span { display: block; width: 0; height: 100%; background: var(--app-primary, var(--purple)); transition: width .25s; }
    .question-counter { color: var(--muted); font-weight: 700; }
    .game-question { margin: 12px 0 24px; font-size: clamp(22px, 4vw, 30px); }
    .game-answers { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    .answer-button {
        min-height: 62px;
        border: 2px solid #e1d9f1;
        border-radius: 14px;
        padding: 14px;
        background: var(--app-surface, var(--surface));
        color: var(--ink);
        font: inherit;
        font-weight: 750;
        cursor: pointer;
    }
    .answer-button:hover:not(:disabled), .answer-button.selected { border-color: var(--app-primary, var(--purple)); background: #f1eaff; }
    .answer-button.correct { border-color: #16834b; background: #e5f7ed; }
    .answer-button.wrong { border-color: #c83434; background: #fff0ef; }
    .game-feedback { min-height: 28px; margin: 15px 0; font-weight: 750; }
    .badge-list { display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; margin: 20px 0; }
    .achievement-badge {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 10px 14px;
        border: 1px solid #e8d68e;
        border-radius: 999px;
        background: #fff8dc;
        color: #594512;
        font-weight: 750;
    }
    .achievement-card {
        padding: 18px;
        background: var(--app-surface, var(--surface));
        border: 1px solid var(--border);
        border-radius: 14px;
    }
    .achievement-card h3 { margin: 0 0 6px; }
    .achievement-card p { margin: 0; color: var(--muted); }
    .achievement-card.locked { opacity: .55; }
    .leaderboard-table { width: 100%; border-collapse: collapse; margin-top: 20px; }
    .leaderboard-table th, .leaderboard-table td { padding: 12px 10px; text-align: left; border-bottom: 1px solid var(--border); }
    .leaderboard-table th { color: var(--muted); font-size: 13px; }
    .table-wrap { overflow-x: auto; }
    .chat-launcher {
        position: fixed; right: 20px; bottom: 18px; z-index: 20;
        border: 0; border-radius: 999px; padding: 13px 18px;
        background: var(--app-primary, var(--purple)); color: white; font: inherit; font-weight: 800;
        box-shadow: 0 5px 18px #24104440; cursor: pointer;
    }
    .chat-widget {
        position: fixed; right: 20px; bottom: 78px; z-index: 20;
        display: flex; width: min(360px, calc(100vw - 32px));
        height: min(470px, calc(100vh - 110px)); flex-direction: column;
        overflow: hidden; border: 1px solid var(--border); border-radius: 18px;
        background: var(--app-surface, var(--surface)); box-shadow: 0 12px 36px #16132a36;
    }
    .chat-widget[hidden] { display: none; }
    .announcement-stack {
        position: fixed; top: 16px; right: 16px; z-index: 60;
        display: grid; width: min(420px, calc(100vw - 32px)); gap: 10px;
    }
    .announcement-toast {
        padding: 16px 18px; border: 2px solid var(--app-accent, #ffd447);
        border-radius: 16px; background: var(--app-primary, var(--purple));
        color: white; font-weight: 750; box-shadow: 0 12px 32px #16132a55;
        overflow-wrap: anywhere;
    }
    .moderation-flash-overlay {
        position: fixed; inset: 0; z-index: 1000; display: grid; place-items: center;
        padding: 24px; background: #ff3158; color: #201527;
        animation: moderation-flash .28s steps(2, end) 4;
    }
    .moderation-flash-overlay[hidden] { display: none; }
    .moderation-flash-card {
        width: min(520px, 100%); padding: 30px; border-radius: 20px;
        background: white; box-shadow: 0 16px 50px #31123d55;
    }
    .moderation-flash-card h2 { margin-top: 0; }
    @keyframes moderation-flash {
        0%, 100% { background: white; }
        50% { background: #ff3158; }
    }
    .chat-header {
        display: flex; justify-content: space-between; align-items: center;
        padding: 14px; background: var(--app-primary, var(--purple)); color: white; font-weight: 800;
    }
    .chat-header button { border: 0; background: transparent; color: white; font-size: 22px; cursor: pointer; }
    .chat-profile-hint { margin: 10px 12px 0; color: var(--muted); font-size: 12px; }
    .chat-profile-hint a { color: var(--app-primary, var(--purple)); font-weight: 750; }
    .chat-messages { display: flex; flex: 1; flex-direction: column; gap: 9px; overflow-y: auto; padding: 12px; }
    .chat-message { overflow-wrap: anywhere; font-size: 14px; }
    .chat-message strong { color: var(--app-primary, var(--purple)); }
    .chat-message time { color: var(--muted); font-size: 11px; margin-left: 5px; }
    .chat-compose { display: flex; gap: 8px; padding: 10px 12px 12px; }
    .chat-compose input { min-width: 0; flex: 1; }
    .chat-compose button {
        border: 0; border-radius: 9px; padding: 0 12px;
        background: var(--app-primary, var(--purple)); color: white; font: inherit; font-weight: 750; cursor: pointer;
    }
    .chat-error { min-height: 18px; margin: 0 12px; color: #b42318; font-size: 12px; }
    .admin-actions { display: flex; flex-wrap: wrap; gap: 8px; }
    .admin-actions form { margin: 0; }
    .game-end { padding: 20px 0; }
    .game-end .big-score { color: var(--app-primary, var(--purple)); font-size: 48px; font-weight: 850; margin: 10px; }
    .empty-state { padding: 25px; background: var(--app-surface, var(--surface)); border-radius: 16px; color: var(--muted); }
    .auth-page { width: min(940px, calc(100% - 32px)); margin: 56px auto 80px; }
    .auth-shell {
        display: grid; grid-template-columns: minmax(0, 1fr) minmax(300px, .85fr);
        overflow: hidden; border: 1px solid var(--border); border-radius: 26px;
        background: var(--app-surface, var(--surface)); box-shadow: 0 24px 70px #17112518;
    }
    .auth-form-panel { padding: clamp(28px, 6vw, 58px); }
    .auth-brand-mark {
        display: grid; place-items: center; width: 52px; height: 52px;
        border-radius: 17px; color: white; font-size: 25px;
        background: linear-gradient(135deg, #5423a5, #9a72ed);
    }
    .auth-form-panel h1 { margin: 22px 0 8px; font-size: clamp(27px, 4vw, 36px); }
    .auth-side-panel {
        display: flex; flex-direction: column; justify-content: center;
        padding: clamp(28px, 5vw, 48px); color: white;
        background: radial-gradient(circle at 85% 20%, #a180f0, transparent 34%),
                    linear-gradient(145deg, #35116f, #6f43bf);
    }
    .auth-side-panel h2 { font-size: 30px; margin: 0 0 12px; }
    .auth-side-panel p { line-height: 1.65; color: #eee8ff; }
    .auth-side-panel a { color: white; font-weight: 750; }
    .auth-form-panel .button { width: 100%; margin-top: 20px; }
    .auth-forgot { display: block; margin-top: 18px; color: var(--app-primary, var(--purple)); font-weight: 700; }
    .rules-list { padding-left: 22px; line-height: 1.8; }
    .player-stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 8px; margin: 12px 0; }
    .maze-shell { display: grid; justify-items: center; gap: 12px; margin: 20px auto; }
    .maze-grid { display: grid; gap: 3px; padding: 8px; border-radius: 14px; background: #231b35; }
    .maze-cell { width: 24px; height: 24px; border-radius: 5px; background: #fff; }
    .maze-cell.wall { background: #302748; }
    .maze-cell.player { background: #ffd447; box-shadow: 0 0 0 3px #ffd44766; }
    .maze-cell.checkpoint { background: #a78bfa; }
    .maze-cell.exit { background: #34d399; }
    .maze-cell.start { background: #60a5fa; }
    .maze-controls { display: grid; grid-template-columns: repeat(3, 48px); gap: 5px; justify-content: center; }
    .maze-controls button { min-height: 42px; }
    body[data-theme="dark"] .auth-shell { border-color: var(--border); }
    .room-controls, .room-players { margin-top: 20px; }
    .room-code { display: inline-block; padding: 8px 14px; border-radius: 10px; background: var(--app-surface, var(--surface)); font-size: 24px; font-weight: 850; letter-spacing: .16em; }
    .room-answer { width: 100%; margin: 7px 0; }
    #host-controls:not([hidden]) { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; align-items: end; }
    #host-controls[hidden] { display: none; }
    #host-controls label, #timer-set, #room-start, #room-next { grid-column: 1 / -1; }
    #host-controls .button, #timer-set { width: 100%; min-height: 48px; margin: 0; }
    .room-answer { min-height: 60px; margin: 0; touch-action: manipulation; }
    .podium { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin: 20px 0; }
    .podium-card { padding: 18px; text-align: center; border: 1px solid var(--border); border-radius: 16px; background: var(--app-surface, var(--surface)); }
    .podium-card strong { display: block; font-size: 20px; }
    body[data-theme="dark"] {
        color-scheme: dark;
        --ink: #f3f1fa;
        --muted: #bbb5ce;
        --surface: #211d2b;
        --background: #15121d;
        --border: #393346;
        --secondary-surface: #373044;
        --secondary-ink: #f3f1fa;
    }
    body[data-theme="light"] { --secondary-surface: #ede7fb; --secondary-ink: #35116f; }
    body[data-theme="dark"] .button.secondary { background: var(--secondary-surface); color: var(--secondary-ink); }
    body[data-theme="dark"] .question-card,
    body[data-theme="dark"] .quiz-customization { background: var(--app-surface, #292436); }
    body[data-theme="dark"] input[type="text"],
    body[data-theme="dark"] input[type="password"],
    body[data-theme="dark"] textarea,
    body[data-theme="dark"] select,
    body[data-theme="dark"] .small-button,
    body[data-theme="dark"] .answer-button { background: var(--app-surface, #2b2638); color: var(--ink); }
    body[data-theme="dark"] .empty-state,
    body[data-theme="dark"] .achievement-card,
    body[data-theme="dark"] .panel,
    body[data-theme="dark"] .quiz-card { background: var(--app-surface, var(--surface)); }
    body[data-theme="dark"] .chat-widget { background: var(--app-surface, var(--surface)); }
    body[data-theme="dark"] input[type="color"] { background: var(--app-surface, var(--surface)); }

    :root {
        --purple: #5836d9;
        --purple-dark: #30206f;
        --yellow: #f9cb5b;
        --ink: #1c2340;
        --muted: #6b7390;
        --surface: #ffffff;
        --background: #f5f6fc;
        --border: #e5e8f2;
        --ui-shadow: 0 18px 48px #29305c12;
        --ui-shadow-hover: 0 22px 54px #29305c1d;
    }
    body {
        min-height: 100vh;
        background:
            radial-gradient(ellipse at 12% 0%, #7356e510, transparent 34rem),
            var(--app-page-background, var(--background));
        font-family: Inter, "Segoe UI", Arial, sans-serif;
        line-height: 1.55;
    }
    .topbar {
        position: sticky;
        top: 0;
        z-index: 15;
        padding: 11px 24px;
        background: color-mix(in srgb, var(--app-primary, #30206f) 92%, #111329);
        box-shadow: 0 8px 26px #14172e20;
        backdrop-filter: blur(16px);
    }
    .topbar-inner { max-width: 1240px; gap: 24px; }
    .brand {
        display: inline-flex;
        flex: 0 0 auto;
        align-items: center;
        gap: 10px;
        font-size: 19px;
        letter-spacing: -.035em;
    }
    .brand-mark {
        display: grid;
        width: 38px;
        height: 38px;
        place-items: center;
        border: 1px solid #ffffff38;
        border-radius: 13px;
        background: #ffffff20;
        font-size: 20px;
    }
    .nav-links {
        align-items: center;
        gap: 4px;
        scrollbar-width: thin;
    }
    .nav-links a {
        padding: 8px 10px;
        border-radius: 10px;
        color: #ffffffd9;
        font-size: 13px;
        font-weight: 650;
        white-space: nowrap;
        transition: background .16s ease, color .16s ease;
    }
    .nav-links a:hover,
    .nav-links a[aria-current="page"] {
        background: #ffffff1c;
        color: white;
        text-decoration: none;
    }
    .nav-logout { flex: 0 0 auto; }
    .nav-logout button {
        padding: 8px 11px;
        border: 1px solid #ffffff38;
        border-radius: 10px;
        background: #ffffff12;
        color: white;
        font-size: 12px;
        white-space: nowrap;
    }
    .nav-logout button:hover { background: #ffffff22; }
    .page {
        width: min(1120px, calc(100% - 40px));
        margin: 42px auto 80px;
    }
    .page > section + section { margin-top: 24px; }
    .page > h1,
    .page h1 { letter-spacing: -.045em; }
    .page > .hero + .section-heading { margin-top: 38px; }
    .hero {
        position: relative;
        isolation: isolate;
        overflow: hidden;
        min-height: 250px;
        padding: clamp(30px, 6vw, 64px);
        border: 1px solid #ffffff38;
        border-radius: 30px;
        background:
            radial-gradient(circle at 86% 16%, #ffffff38, transparent 18rem),
            linear-gradient(128deg, var(--app-primary, #30206f), #7958e8 72%, #9c7af0);
        box-shadow: 0 24px 60px #392a842d;
    }
    .hero::after {
        position: absolute;
        z-index: -1;
        right: 7%;
        bottom: -180px;
        width: 330px;
        height: 330px;
        border: 1px solid #ffffff35;
        border-radius: 50%;
        box-shadow: 0 0 0 24px #ffffff0c, 0 0 0 52px #ffffff0a;
        content: "";
        pointer-events: none;
    }
    .hero h1 { max-width: 700px; font-size: clamp(34px, 5vw, 58px); letter-spacing: -.055em; }
    .hero p { color: #f4f0ff; font-size: 17px; }
    .hero .button { box-shadow: 0 8px 20px #21154b30; }
    .section-heading { margin: 38px 0 18px; }
    .section-heading h2 { font-size: 25px; letter-spacing: -.035em; }
    .section-heading p { margin-top: 4px; }
    .panel,
    .auth-shell {
        border-color: var(--border);
        border-radius: 24px;
        background: var(--app-surface, var(--surface));
        box-shadow: var(--ui-shadow);
    }
    .panel { padding: clamp(22px, 4vw, 40px); }
    .panel > h1:first-child { margin-bottom: 10px; }
    .panel h2 { letter-spacing: -.03em; }
    .quiz-grid { grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr)); gap: 18px; }
    .quiz-card,
    .achievement-card,
    .podium-card {
        border-color: var(--border);
        border-radius: 20px;
        background: var(--app-surface, var(--surface));
        box-shadow: 0 6px 22px #29305c0b;
    }
    .quiz-card { min-height: 220px; padding: 24px; }
    .quiz-card:hover {
        transform: translateY(-4px);
        border-color: color-mix(in srgb, var(--app-primary, var(--purple)) 28%, var(--border));
        box-shadow: var(--ui-shadow-hover);
    }
    .quiz-card h3,
    .achievement-card h3 { letter-spacing: -.025em; }
    .tag {
        padding: 5px 9px;
        border-radius: 999px;
        background: color-mix(in srgb, var(--app-primary, var(--purple)) 9%, transparent);
        font-size: 11px;
        letter-spacing: .045em;
    }
    .button,
    .danger-button,
    .small-button,
    .chat-compose button {
        transition: transform .16s ease, box-shadow .16s ease, filter .16s ease, background .16s ease;
    }
    .button {
        min-height: 44px;
        padding: 11px 18px;
        border-radius: 13px;
        box-shadow: 0 4px 12px #24204412;
    }
    .button.secondary {
        border: 1px solid var(--border);
        background: var(--app-surface, var(--secondary-surface, #f3f1fa));
        color: var(--secondary-ink, var(--ink));
        box-shadow: none;
    }
    .button.secondary:hover { border-color: var(--app-primary, var(--purple)); }
    .danger-button {
        border-radius: 12px;
        font-size: 14px;
    }
    .small-button { min-height: 40px; }
    .panel button:not(.button):not(.danger-button):not(.small-button):not(.answer-button) {
        min-height: 42px;
        padding: 9px 14px;
        border: 1px solid var(--border);
        border-radius: 12px;
        background: var(--app-surface, var(--surface));
        color: var(--ink);
        font: inherit;
        font-weight: 700;
        cursor: pointer;
    }
    .panel button:not(.button):not(.danger-button):not(.small-button):not(.answer-button):hover {
        border-color: var(--app-primary, var(--purple));
    }
    input[type="text"], input[type="password"], input[type="number"], textarea, select {
        min-height: 46px;
        border-color: var(--border);
        border-radius: 12px;
        background: var(--app-surface, var(--surface));
        box-shadow: inset 0 1px 2px #20204408;
        transition: border-color .16s ease, box-shadow .16s ease;
    }
    input:focus, textarea:focus, select:focus {
        outline: 0;
        border-color: var(--app-primary, var(--purple));
        box-shadow: 0 0 0 4px color-mix(in srgb, var(--app-primary, var(--purple)) 15%, transparent);
    }
    label { margin-top: 17px; font-size: 14px; }
    .question-card {
        border-color: var(--border);
        border-radius: 18px;
        background: color-mix(in srgb, var(--app-surface, var(--surface)) 90%, var(--app-primary, #5836d9));
    }
    .answer-button {
        border-width: 1.5px;
        border-color: var(--border);
        border-radius: 16px;
        background: var(--app-surface, var(--surface));
        box-shadow: 0 5px 16px #22243a08;
        transition: transform .16s ease, border-color .16s ease, box-shadow .16s ease, background .16s ease;
    }
    .answer-button:hover:not(:disabled) {
        transform: translateY(-2px);
        background: color-mix(in srgb, var(--app-primary, var(--purple)) 6%, var(--app-surface, var(--surface)));
        box-shadow: 0 9px 20px #22243a12;
    }
    .game-panel {
        padding: clamp(22px, 5vw, 52px);
        border-radius: 28px;
    }
    .game-panel .game-progress { height: 10px; border-radius: 99px; }
    .game-question { letter-spacing: -.035em; }
    .leaderboard-table th {
        padding-top: 15px;
        padding-bottom: 15px;
        background: color-mix(in srgb, var(--app-primary, var(--purple)) 5%, var(--app-surface, var(--surface)));
        color: var(--muted);
        font-size: 12px;
        letter-spacing: .06em;
        text-transform: uppercase;
    }
    .leaderboard-table th:first-child { border-radius: 10px 0 0 10px; }
    .leaderboard-table th:last-child { border-radius: 0 10px 10px 0; }
    .leaderboard-table td { padding-top: 14px; padding-bottom: 14px; }
    .leaderboard-table tbody tr:hover { background: color-mix(in srgb, var(--app-primary, var(--purple)) 4%, transparent); }
    .empty-state {
        border: 1px dashed var(--border);
        background: color-mix(in srgb, var(--app-surface, var(--surface)) 80%, var(--app-primary, var(--purple)));
    }
    .creator-banner { border-radius: 20px; }
    .chat-launcher {
        right: 24px;
        bottom: 22px;
        padding: 14px 19px;
        border: 1px solid #ffffff3d;
        box-shadow: 0 12px 30px #24104440;
    }
    .chat-widget {
        border-radius: 22px;
        box-shadow: 0 24px 64px #16132a40;
    }
    .auth-page { width: min(1040px, calc(100% - 36px)); margin-top: 54px; }
    .auth-shell { overflow: hidden; }
    .auth-form-panel { padding: clamp(28px, 6vw, 64px); }
    .auth-side-panel {
        position: relative;
        overflow: hidden;
        background:
            radial-gradient(circle at 86% 14%, #ffffff38, transparent 17rem),
            linear-gradient(145deg, #30206f, #7453df);
    }
    .auth-side-panel::after {
        position: absolute;
        right: -120px;
        bottom: -145px;
        width: 310px;
        height: 310px;
        border: 1px solid #ffffff35;
        border-radius: 50%;
        box-shadow: 0 0 0 22px #ffffff0c, 0 0 0 48px #ffffff09;
        content: "";
        pointer-events: none;
    }
    .badge-list { gap: 12px; }
    .achievement-badge { border-radius: 14px; }
    .room-code { border: 1px solid var(--border); border-radius: 14px; }
    .maze-grid { padding: 12px; border: 1px solid #ffffff30; border-radius: 18px; box-shadow: 0 14px 32px #16132a25; }
    .maze-cell { border-radius: 6px; }
    .shop-balance {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        border: 1px solid color-mix(in srgb, var(--app-primary, var(--purple)) 20%, var(--border));
        border-radius: 999px;
        padding: 9px 14px;
        background: color-mix(in srgb, var(--app-primary, var(--purple)) 7%, var(--app-surface, var(--surface)));
        color: var(--app-primary, var(--purple));
        font-weight: 800;
    }
    .shop-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 14px; margin-top: 20px; }
    .shop-item {
        display: grid;
        grid-template-columns: 48px minmax(0, 1fr);
        align-items: start;
        gap: 12px;
        padding: 18px;
        border: 1px solid var(--border);
        border-radius: 18px;
        background: var(--app-surface, var(--surface));
        box-shadow: 0 5px 16px #22243a0a;
    }
    .shop-item-icon { display: grid; width: 46px; height: 46px; place-items: center; border-radius: 14px; background: color-mix(in srgb, var(--app-primary, var(--purple)) 10%, var(--app-surface, var(--surface))); font-size: 25px; }
    .shop-item h3 { margin: 0 0 5px; font-size: 17px; }
    .shop-item p { min-height: 36px; margin: 0 0 12px; color: var(--muted); font-size: 13px; line-height: 1.4; }
    .shop-item-price { color: var(--app-primary, var(--purple)); font-size: 13px; font-weight: 800; }
    .shop-item-actions { grid-column: 1 / -1; display: flex; justify-content: flex-end; gap: 8px; }
    .shop-item-actions .button { min-width: 100px; padding: 10px 14px; text-align: center; }
    .shop-feedback { min-height: 24px; margin: 12px 0 0; color: var(--app-primary, var(--purple)); font-weight: 700; }
    .shop-help { margin-top: 22px; padding: 16px 18px; border-radius: 15px; background: color-mix(in srgb, var(--app-primary, var(--purple)) 6%, var(--app-surface, var(--surface))); }
    .shop-help p { margin: 0; color: var(--muted); line-height: 1.5; }
    body[data-theme="dark"] {
        --ui-shadow: 0 18px 48px #00000028;
        --ui-shadow-hover: 0 22px 54px #00000040;
    }
    body[data-theme="dark"] .hero {
        background:
            radial-gradient(circle at 86% 16%, #ffffff25, transparent 18rem),
            linear-gradient(128deg, var(--app-primary, #49328e), #52399b 72%, #704fb7);
    }
    body[data-theme="dark"] .panel button:not(.button):not(.danger-button):not(.small-button):not(.answer-button) {
        background: var(--app-surface, var(--surface));
        color: var(--ink);
    }
    body[data-theme="dark"] .answer-button:hover:not(:disabled) {
        background: color-mix(in srgb, var(--app-primary, var(--purple)) 20%, var(--app-surface, var(--surface)));
    }
    @media (max-width: 580px) {
        .topbar { padding: 10px 14px; }
        .topbar-inner { align-items: stretch; flex-direction: column; gap: 7px; }
        .nav-links {
            width: 100%;
            flex-wrap: nowrap;
            justify-content: flex-start;
            gap: 3px;
            overflow-x: auto;
            padding: 0 0 3px;
        }
        .nav-links a { padding: 7px 9px; font-size: 12px; }
        .nav-logout button { padding: 7px 9px; }
        .page { width: min(100% - 24px, 1120px); margin: 24px auto 64px; }
        .hero { min-height: 0; border-radius: 23px; }
        .panel { border-radius: 20px; }
        .quiz-card { min-height: 0; }
        .quiz-card-actions { width: 100%; }
        .quiz-card-actions .button, .quiz-card-actions form { flex: 1 1 auto; }
        .quiz-card-actions form .danger-button { width: 100%; }
        .section-heading { align-items: flex-start; flex-direction: column; }
        .game-answers { grid-template-columns: 1fr; }
        .chat-widget { right: 12px; bottom: 72px; }
        .chat-launcher { right: 12px; bottom: 12px; }
        .auth-shell { grid-template-columns: 1fr; }
        .auth-side-panel { min-height: 210px; }
        .maze-cell { width: 20px; height: 20px; }
        .table-wrap { margin-right: -6px; }
        .leaderboard-table { min-width: 560px; }
        .answer-row { grid-template-columns: 22px minmax(0, 1fr) 36px; }
    }
</style>
"""

BASE_START = """
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{{ page_title }} — Quiz Maker</title>
    {{ styles|safe }}
    <script>window.QUIZ_UI_TRANSLATIONS = {{ ui_translations|tojson }};</script>
</head>
<body style="--app-primary: {{ shop_theme.primary }}; --purple: {{ shop_theme.primary }}; --app-accent: {{ shop_theme.accent }}; --app-page-background: {{ shop_theme.background }};">
    <header class="topbar">
        <div class="topbar-inner">
            <a class="brand" href="{{ url_for('home') }}"><span class="brand-mark">{{ site_ui.brand_icon }}</span><span>Quiz Maker</span></a>
            <nav class="nav-links" aria-label="Main navigation">
                <a data-i18n="nav_quizzes" href="{{ url_for('home') }}" {% if request.endpoint == 'home' %}aria-current="page"{% endif %}>Quizzes</a>
                <a data-i18n="nav_groups" href="{{ url_for('groups_page') }}" {% if request.endpoint in ['groups_page', 'view_group'] %}aria-current="page"{% endif %}>Groups</a>
                <a data-i18n="nav_create" href="{{ url_for('create_quiz_page') }}" {% if request.endpoint in ['create_quiz_page', 'edit_quiz_page'] %}aria-current="page"{% endif %}>Create</a>
                <a data-i18n="nav_multiplayer" href="{{ url_for('Multiplayer_page') }}" {% if request.endpoint in ['Multiplayer_page', 'Multiplayer_room'] %}aria-current="page"{% endif %}>Multiplayer</a>
                <a data-i18n="nav_join" href="{{ url_for('join_game_page') }}" {% if request.endpoint == 'join_game_page' %}aria-current="page"{% endif %}>Join game</a>
                <a data-i18n="nav_leaderboard" href="{{ url_for('leaderboard') }}" {% if request.endpoint == 'leaderboard' %}aria-current="page"{% endif %}>Leaderboard</a>
                <a data-i18n="nav_multi_leaderboard" href="{{ url_for('Multiplayer_leaderboard') }}" {% if request.endpoint == 'Multiplayer_leaderboard' %}aria-current="page"{% endif %}>Multiplayer leaderboard</a>
                <a data-i18n="nav_achievements" href="{{ url_for('achievements_page') }}" {% if request.endpoint == 'achievements_page' %}aria-current="page"{% endif %}>Achievements</a>
                <a data-i18n="nav_rules" href="{{ url_for('rules_page') }}" {% if request.endpoint == 'rules_page' %}aria-current="page"{% endif %}>Rules</a>
                <a data-i18n="nav_changelog" href="{{ url_for('change_log_page') }}" {% if request.endpoint == 'change_log_page' %}aria-current="page"{% endif %}>Change Log</a>
                <a data-i18n="nav_options" href="{{ url_for('options_page') }}" {% if request.endpoint == 'options_page' %}aria-current="page"{% endif %}>Options</a>
                {% if session.get('user_id') %}
                {% if session.get('role') in ['admin', 'owner'] %}
                <a data-i18n="nav_admin" href="{{ url_for('admin_panel') }}" {% if request.endpoint == 'admin_panel' %}aria-current="page"{% endif %}>Admin</a>
                <a data-i18n="nav_afk" href="{{ url_for('afk_bot_page') }}" {% if request.endpoint == 'afk_bot_page' %}aria-current="page"{% endif %}>AFK Bot</a>
                {% endif %}
                <a data-i18n="nav_phone" href="{{ url_for('phone_app_page') }}" {% if request.endpoint == 'phone_app_page' %}aria-current="page"{% endif %}>Phone App</a>
                <form method="POST" action="{{ url_for('logout') }}" class="nav-logout">
                    <input type="hidden" name="csrf_token" value="{{ session.get('admin_csrf_token', '') }}">
                    <button type="submit">{{ profile_avatar }} {{ session.get('username') }} · {{ session.get('role') }} · Sign out</button>
                </form>
                {% else %}
                <a data-i18n="nav_login" href="{{ url_for('login') }}">Log in</a>
                {% endif %}
                {% if session.get('user_id') %}
                <a data-i18n="nav_shop" data-wallet-coins="{{ wallet_coins }}" href="{{ url_for('shop_page') }}" {% if request.endpoint == 'shop_page' %}aria-current="page"{% endif %}>Shop · {{ wallet_coins }} coins</a>
                {% endif %}
            </nav>
        </div>
    </header>
    <div id="announcement-stack" class="announcement-stack" aria-live="polite"></div>
    <div id="moderation-flash-overlay" class="moderation-flash-overlay"
         role="alert" aria-live="assertive" hidden>
        <section class="moderation-flash-card">
            <h2 id="moderation-flash-message"></h2>
            <p id="moderation-flash-reason"></p>
            <p>You will be taken to the sign-in page shortly.</p>
        </section>
    </div>
    <aside id="chat-widget" class="chat-widget" aria-label="Online chat" hidden>
        <div class="chat-header">
            <span>Online chat · <span id="online-count">0</span> online</span>
            <button type="button" id="close-chat" aria-label="Close chat">×</button>
        </div>
        <p class="chat-profile-hint">Sign in to chat. Your display name comes from <a href="{{ url_for('options_page') }}">Options</a>.</p>
        <div id="chat-messages" class="chat-messages" aria-live="polite"></div>
        <p id="chat-error" class="chat-error" role="alert"></p>
        <form id="chat-form" class="chat-compose">
            <input id="chat-message-input" type="text" maxlength="500"
                   placeholder="Write a message..." autocomplete="off" required>
            <button type="submit">Send</button>
        </form>
    </aside>
    <button id="open-chat" class="chat-launcher" type="button">
        💬 Chat · <span id="online-count-launcher">0</span> online
    </button>
"""

CHAT_SCRIPT = """
<script>
(() => {
    const isAuthenticated = {{ (session.get('user_id') is not none)|tojson }};
    const widget = document.getElementById('chat-widget');
    const messagesElement = document.getElementById('chat-messages');
    const errorElement = document.getElementById('chat-error');
    const announcementStack = document.getElementById('announcement-stack');
    const shownAnnouncements = new Set();
    let moderationRedirecting = false;
    const getDisplayName = () => (
        localStorage.getItem('quiz-player-name')
        || localStorage.getItem('quiz-chat-name')
        || ''
    ).trim().slice(0, 40);
    let clientId = localStorage.getItem('quiz-chat-client-id');
    if (!clientId) {
        clientId = crypto.randomUUID
            ? crypto.randomUUID()
            : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
        localStorage.setItem('quiz-chat-client-id', clientId);
    }
    let lastMessages = '';

    document.getElementById('open-chat').addEventListener('click', () => {
        widget.hidden = false;
        document.getElementById('chat-message-input').focus();
    });
    document.getElementById('close-chat').addEventListener('click', () => {
        widget.hidden = true;
    });
    function renderMessages(messages) {
        const messageKey = JSON.stringify(messages);
        if (messageKey === lastMessages) return;
        lastMessages = messageKey;
        messagesElement.replaceChildren();
        messages.forEach(message => {
            const row = document.createElement('div');
            row.className = 'chat-message';
            const author = document.createElement('strong');
            author.textContent = message.name;
            const text = document.createElement('span');
            text.textContent = `: ${message.text}`;
            const time = document.createElement('time');
            time.textContent = new Date(message.created_at).toLocaleTimeString([], {
                hour: '2-digit',
                minute: '2-digit'
            });
            row.append(author, text, time);
            messagesElement.appendChild(row);
        });
        messagesElement.scrollTop = messagesElement.scrollHeight;
    }

    function showModerationFlash(notice) {
        if (moderationRedirecting) return;
        moderationRedirecting = true;
        document.getElementById('moderation-flash-message').textContent = notice.message;
        document.getElementById('moderation-flash-reason').textContent =
            `Reason: ${notice.reason}`;
        document.getElementById('moderation-flash-overlay').hidden = false;
        window.setTimeout(() => window.location.replace('/login'), 1800);
    }

    function showAnnouncements(announcements) {
        announcements.forEach(announcement => {
            if (shownAnnouncements.has(announcement.id)) return;
            shownAnnouncements.add(announcement.id);
            const toast = document.createElement('div');
            toast.className = 'announcement-toast';
            toast.setAttribute('role', 'status');
            toast.textContent = announcement.message;
            announcementStack.appendChild(toast);
            const remaining = Math.max(0, announcement.expires_at * 1000 - Date.now());
            window.setTimeout(() => toast.remove(), remaining);
        });
    }

    async function refreshChat() {
        try {
            const response = await fetch('/api/presence', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    client_id: clientId,
                    name: getDisplayName() || 'Guest'
                })
            });
            const data = await response.json();
            if (data.moderation_flash) {
                showModerationFlash(data.moderation_flash);
                return;
            }
            if (!response.ok) throw new Error(data.error || 'Chat connection failed.');
            document.getElementById('online-count').textContent = data.online_count;
            document.getElementById('online-count-launcher').textContent = data.online_count;
            renderMessages(data.messages);
            showAnnouncements(data.announcements || []);
            errorElement.textContent = '';
        } catch (error) {
            errorElement.textContent = error.message;
        }
    }

    document.getElementById('chat-form').addEventListener('submit', async event => {
        event.preventDefault();
        const messageInput = document.getElementById('chat-message-input');
        const name = getDisplayName();
        const text = messageInput.value.trim();
        if (!name) {
            errorElement.textContent = 'Set your display name in Options before sending a message.';
            return;
        }
        if (!text) return;
        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ client_id: clientId, name, text })
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Could not send message.');
            messageInput.value = '';
            await refreshChat();
        } catch (error) {
            errorElement.textContent = error.message;
        }
    });

    if (!isAuthenticated) {
        errorElement.textContent = 'Sign in to use the chat. ';
        const signInLink = document.createElement('a');
        signInLink.href = '/login';
        signInLink.textContent = 'Sign in';
        errorElement.appendChild(signInLink);
        return;
    }

    refreshChat();
    window.setInterval(refreshChat, 5000);
})();
</script>
"""

OPTIONS_SCRIPT = """
<script>
(() => {
    const savedTheme = localStorage.getItem('quiz-theme') === 'dark' ? 'dark' : 'light';
    document.body.dataset.theme = savedTheme;
    const paletteDefaults = {
        light: {
            primary: '#5423a5',
            accent: '#ffd447',
            page: '#f3f4fb',
            surface: '#ffffff'
        },
        dark: {
            primary: '#8b5cf6',
            accent: '#ffd447',
            page: '#15121d',
            surface: '#211d2b'
        }
    };
    const paletteKeys = {
        primary: 'quiz-color-primary',
        accent: 'quiz-color-accent',
        page: 'quiz-color-page',
        surface: 'quiz-color-surface'
    };
    const colorInputs = {
        primary: document.getElementById('color-primary'),
        accent: document.getElementById('color-accent'),
        page: document.getElementById('color-page'),
        surface: document.getElementById('color-surface')
    };
    function paletteKey(name, theme) {
        return `${paletteKeys[name]}-${theme}`;
    }
    function validColor(value) {
        return typeof value === 'string' && /^#[0-9a-f]{6}$/i.test(value);
    }
    function loadPalette(theme) {
        return Object.fromEntries(Object.keys(paletteKeys).map(name => {
            const storedColor = localStorage.getItem(paletteKey(name, theme))
                || (theme === 'light' ? localStorage.getItem(paletteKeys[name]) : null);
            return [name, validColor(storedColor)
                ? storedColor
                : paletteDefaults[theme][name]];
        }));
    }
    function applyPalette(palette) {
        const cssVariables = {
            primary: '--app-primary',
            accent: '--app-accent',
            page: '--app-page-background',
            surface: '--app-surface'
        };
        Object.entries(cssVariables).forEach(([name, variable]) => {
            document.documentElement.style.setProperty(variable, palette[name]);
        });
    }
    let activePalette = loadPalette(savedTheme);
    applyPalette(activePalette);
    Object.entries(colorInputs).forEach(([name, input]) => {
        if (input) input.value = activePalette[name];
    });
    const profileName = localStorage.getItem('quiz-player-name')
        || localStorage.getItem('quiz-chat-name')
        || '';
    const profileInput = document.getElementById('profile-name');
    const themeInput = document.getElementById('theme-mode');
    const status = document.getElementById('options-status');
    if (profileInput) profileInput.value = profileName;
    if (themeInput) themeInput.value = savedTheme;

    const form = document.getElementById('options-form');
    if (form) {
        Object.entries(colorInputs).forEach(([name, input]) => {
            input.addEventListener('input', () => {
                activePalette = {
                    ...activePalette,
                    [name]: input.value
                };
                applyPalette(activePalette);
            });
        });
        document.getElementById('reset-colors').addEventListener('click', () => {
            activePalette = paletteDefaults[themeInput.value];
            Object.entries(colorInputs).forEach(([name, input]) => {
                input.value = activePalette[name];
            });
            applyPalette(activePalette);
            status.textContent = window.quizTranslate('colors_previewed');
        });
        themeInput.addEventListener('change', () => {
            activePalette = loadPalette(themeInput.value);
            Object.entries(colorInputs).forEach(([name, input]) => {
                input.value = activePalette[name];
            });
            applyPalette(activePalette);
        });
        form.addEventListener('submit', event => {
            event.preventDefault();
            const name = profileInput.value.trim().slice(0, 40);
            localStorage.setItem('quiz-player-name', name);
            localStorage.setItem('quiz-chat-name', name);
            localStorage.setItem('quiz-theme', themeInput.value);
            Object.keys(paletteKeys).forEach(name => {
                localStorage.setItem(paletteKey(name, themeInput.value), activePalette[name]);
            });
            applyPalette(activePalette);
            document.body.dataset.theme = themeInput.value;
            status.textContent = window.quizTranslate('options_saved_status');
        });
        document.getElementById('clear-profile').addEventListener('click', () => {
            localStorage.removeItem('quiz-player-name');
            localStorage.removeItem('quiz-chat-name');
            profileInput.value = '';
            status.textContent = window.quizTranslate('name_cleared');
        });
    }
})();
</script>
"""

LANGUAGE_SCRIPT = """
<script>
(() => {
    const translations = {{ ui_translations|tojson }};
    const languages = {
        en: 'English',
        pl: 'Polski',
        ja: '日本語',
        de: 'Deutsch',
        es: 'Español',
        fr: 'Français'
    };
    const languageStorageKey = 'quiz-language';
    const languageInput = document.getElementById('language-mode');
    let activeLanguage = localStorage.getItem(languageStorageKey) || 'en';

    function translate(key, values = {}) {
        const language = translations[activeLanguage] || translations.en;
        let text = language[key] || translations.en[key] || key;
        Object.entries(values).forEach(([name, value]) => {
            text = text.replaceAll(`{${name}}`, String(value));
        });
        return text;
    }

    function applyLanguage(language) {
        activeLanguage = Object.prototype.hasOwnProperty.call(languages, language)
            ? language
            : 'en';
        localStorage.setItem(languageStorageKey, activeLanguage);
        document.documentElement.lang = activeLanguage;
        document.querySelectorAll('[data-i18n]').forEach(element => {
            const key = element.dataset.i18n;
            const values = element.dataset.i18nValues
                ? JSON.parse(element.dataset.i18nValues)
                : {};
            if (key === 'nav_shop') {
                element.textContent = translate(key, {coins: element.dataset.walletCoins || 0});
            } else {
                element.textContent = translate(key, values);
            }
        });
        document.querySelectorAll('[data-i18n-placeholder]').forEach(element => {
            element.placeholder = translate(element.dataset.i18nPlaceholder);
        });
        document.querySelectorAll('[data-i18n-aria-label]').forEach(element => {
            element.setAttribute('aria-label', translate(element.dataset.i18nAriaLabel));
        });
        if (languageInput) languageInput.value = activeLanguage;
        document.dispatchEvent(new CustomEvent('quiz-language-changed', {
            detail: {language: activeLanguage}
        }));
    }

    window.quizTranslate = translate;
    if (languageInput) {
        Object.entries(languages).forEach(([code, name]) => {
            if (![...languageInput.options].some(option => option.value === code)) {
                languageInput.add(new Option(name, code));
            }
        });
        languageInput.addEventListener('change', () => applyLanguage(languageInput.value));
    }
    window.addEventListener('pageshow', () => {
        applyLanguage(localStorage.getItem(languageStorageKey) || activeLanguage);
    });
    window.addEventListener('storage', event => {
        if (event.key === languageStorageKey) applyLanguage(event.newValue || 'en');
    });
    applyLanguage(activeLanguage);
})();
</script>
"""


def load_quizzes():
    if not QUIZZES_FILE.exists():
        return []

    with QUIZZES_FILE.open("r", encoding="utf-8") as quizzes_file:
        quizzes = json.load(quizzes_file)
    if not isinstance(quizzes, list):
        raise ValueError("The quiz file must contain a list.")
    return quizzes


def save_quizzes(quizzes):
    with QUIZZES_FILE.open("w", encoding="utf-8") as quizzes_file:
        json.dump(quizzes, quizzes_file, ensure_ascii=False, indent=2)


def load_groups():
    if not GROUPS_FILE.exists():
        return []
    with GROUPS_FILE.open("r", encoding="utf-8") as groups_file:
        groups = json.load(groups_file)
    if not isinstance(groups, list):
        raise ValueError("The groups file must contain a list.")
    return groups


def group_parent_slug(group, groups):
    parent_slug = group.get("parent_slug", "")
    if not isinstance(parent_slug, str) or parent_slug == group.get("slug"):
        return ""
    if any(item.get("slug") == parent_slug for item in groups):
        return parent_slug
    return ""


def group_path(group, groups):
    groups_by_slug = {item.get("slug"): item for item in groups}
    path = []
    seen = set()
    current = group
    while current and current.get("slug") not in seen:
        slug = current.get("slug")
        seen.add(slug)
        path.append(current.get("name", ""))
        parent_slug = current.get("parent_slug", "")
        current = groups_by_slug.get(parent_slug) if parent_slug else None
    return " / ".join(reversed([name for name in path if name]))


def group_ancestors(group, groups):
    groups_by_slug = {item.get("slug"): item for item in groups}
    ancestors = []
    seen = {group.get("slug")}
    parent_slug = group_parent_slug(group, groups)
    while parent_slug and parent_slug not in seen:
        parent = groups_by_slug.get(parent_slug)
        if parent is None:
            break
        ancestors.append(parent)
        seen.add(parent_slug)
        parent_slug = group_parent_slug(parent, groups)
    return list(reversed(ancestors))


def load_quiz_limits():
    if not QUIZ_SETTINGS_FILE.exists():
        return dict(DEFAULT_QUIZ_LIMITS)
    with QUIZ_SETTINGS_FILE.open("r", encoding="utf-8") as settings_file:
        settings = json.load(settings_file)
    if not isinstance(settings, dict):
        raise ValueError("The quiz settings file must contain an object.")
    limits = {}
    for key, minimum, maximum in (
        ("max_questions", 1, MAX_QUESTION_LIMIT),
        ("max_answers", 2, MAX_ANSWER_LIMIT),
    ):
        value = settings.get(key, DEFAULT_QUIZ_LIMITS[key])
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"The {key} setting must be an integer.")
        if not minimum <= value <= maximum:
            raise ValueError(f"The {key} setting is outside the supported range.")
        limits[key] = value
    return limits


def save_quiz_limits(limits):
    temporary_file = QUIZ_SETTINGS_FILE.with_name(
        f"{QUIZ_SETTINGS_FILE.name}.tmp"
    )
    temporary_file.write_text(
        json.dumps(limits, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_file.replace(QUIZ_SETTINGS_FILE)


def load_change_log_entries():
    if not CHANGE_LOG_FILE.exists():
        return [dict(entry) for entry in DEFAULT_CHANGE_LOG_ENTRIES]
    with CHANGE_LOG_FILE.open("r", encoding="utf-8") as change_log_file:
        entries = json.load(change_log_file)
    if not isinstance(entries, list) or any(
        not isinstance(entry, dict)
        or not all(
            isinstance(entry.get(key), str)
            for key in ("id", "date", "title", "details", "created_at")
        )
        for entry in entries
    ):
        raise ValueError("The change log file must contain valid entries.")
    return entries


def save_change_log_entries(entries):
    temporary_file = CHANGE_LOG_FILE.with_name(f"{CHANGE_LOG_FILE.name}.tmp")
    temporary_file.write_text(
        json.dumps(entries, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_file.replace(CHANGE_LOG_FILE)


def load_announcements():
    if not ANNOUNCEMENTS_FILE.exists():
        return []
    with ANNOUNCEMENTS_FILE.open("r", encoding="utf-8") as announcements_file:
        announcements = json.load(announcements_file)
    if not isinstance(announcements, list) or any(
        not isinstance(item, dict)
        or not isinstance(item.get("id"), str)
        or not isinstance(item.get("message"), str)
        or not isinstance(item.get("expires_at"), (int, float))
        or not isinstance(item.get("recipient_user_ids"), list)
        for item in announcements
    ):
        raise ValueError("The announcements file must contain valid entries.")
    return announcements


def save_announcements(announcements):
    temporary_file = ANNOUNCEMENTS_FILE.with_name(
        f"{ANNOUNCEMENTS_FILE.name}.tmp"
    )
    temporary_file.write_text(
        json.dumps(announcements, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_file.replace(ANNOUNCEMENTS_FILE)


def active_announcements_for_user(user_id):
    current_time = time.time()
    with ANNOUNCEMENT_LOCK:
        return [
            {
                "id": item["id"],
                "message": item["message"],
                "expires_at": item["expires_at"],
            }
            for item in load_announcements()
            if item["expires_at"] > current_time
            and user_id in item["recipient_user_ids"]
        ]


def create_quiz_data_backup():
    files = (
        QUIZZES_FILE,
        GROUPS_FILE,
        Multiplayer_ROOMS_FILE,
        LEADERBOARD_FILE,
        Multiplayer_LEADERBOARD_FILE,
    )
    existing_files = [path for path in files if path.exists()]
    if not existing_files:
        raise FileNotFoundError("No quiz data files were found to back up.")

    BACKUP_DIRECTORY.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_path = BACKUP_DIRECTORY / f"quiz-maker-nuke-{timestamp}.zip"
    temporary_path = backup_path.with_suffix(".zip.tmp")
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "included_files": [path.name for path in existing_files],
        "missing_files": [
            path.name for path in files if not path.exists()
        ],
    }
    try:
        with zipfile.ZipFile(
            temporary_path,
            mode="w",
            compression=zipfile.ZIP_DEFLATED,
        ) as backup:
            for path in existing_files:
                backup.write(path, arcname=path.name)
            backup.writestr(
                "backup_manifest.json",
                json.dumps(manifest, ensure_ascii=False, indent=2),
            )
        temporary_path.replace(backup_path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()
    return backup_path


def save_groups(groups):
    with GROUPS_FILE.open("w", encoding="utf-8") as groups_file:
        json.dump(groups, groups_file, ensure_ascii=False, indent=2)


def load_leaderboard():
    if not LEADERBOARD_FILE.exists():
        return []
    with LEADERBOARD_FILE.open("r", encoding="utf-8") as leaderboard_file:
        entries = json.load(leaderboard_file)
    if not isinstance(entries, list):
        raise ValueError("The leaderboard file must contain a list.")
    return entries


def save_leaderboard(entries):
    with LEADERBOARD_FILE.open("w", encoding="utf-8") as leaderboard_file:
        json.dump(entries, leaderboard_file, ensure_ascii=False, indent=2)


def load_chat_messages():
    if not CHAT_FILE.exists():
        return []
    with CHAT_FILE.open("r", encoding="utf-8") as chat_file:
        messages = json.load(chat_file)
    if not isinstance(messages, list):
        raise ValueError("The chat file must contain a list.")
    return messages


def save_chat_messages(messages):
    with CHAT_FILE.open("w", encoding="utf-8") as chat_file:
        json.dump(messages, chat_file, ensure_ascii=False, indent=2)


def load_users():
    if not USERS_FILE.exists():
        return []
    with USERS_FILE.open("r", encoding="utf-8") as users_file:
        users = json.load(users_file)
    if not isinstance(users, list):
        raise ValueError("The users file must contain a list.")
    return users


def save_users(users):
    with USERS_FILE.open("w", encoding="utf-8") as users_file:
        json.dump(users, users_file, ensure_ascii=False, indent=2)


def load_json_list(path, description):
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as data_file:
        data = json.load(data_file)
    if not isinstance(data, list):
        raise ValueError(f"The {description} file must contain a list.")
    return data


def save_json_list(path, values):
    with path.open("w", encoding="utf-8") as data_file:
        json.dump(values, data_file, ensure_ascii=False, indent=2)


def load_site_ui():
    if not SITE_UI_FILE.exists():
        return {
            "brand_icon": DEFAULT_SITE_UI["brand_icon"],
            "icons": dict(DEFAULT_SITE_UI["icons"]),
        }
    with SITE_UI_FILE.open("r", encoding="utf-8") as settings_file:
        settings = json.load(settings_file)
    if not isinstance(settings, dict):
        raise ValueError("The site UI settings file must contain an object.")
    icons = settings.get("icons", {})
    if not isinstance(icons, dict):
        raise ValueError("The site UI icon settings must contain an object.")
    brand_icon = settings.get("brand_icon", DEFAULT_SITE_UI["brand_icon"])
    if brand_icon not in ICON_CHOICES:
        raise ValueError("The saved site brand icon is not supported.")
    resolved_icons = dict(DEFAULT_SITE_UI["icons"])
    for key in PHONE_ICON_LABELS:
        icon = icons.get(key, resolved_icons[key])
        if icon not in ICON_CHOICES:
            raise ValueError(f"The saved {key} icon is not supported.")
        resolved_icons[key] = icon
    return {"brand_icon": brand_icon, "icons": resolved_icons}


def save_site_ui(settings):
    temporary_file = SITE_UI_FILE.with_name(f"{SITE_UI_FILE.name}.tmp")
    temporary_file.write_text(
        json.dumps(settings, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_file.replace(SITE_UI_FILE)


def hash_password(password, salt=None):
    salt_bytes = salt or secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt_bytes, PASSWORD_ITERATIONS
    )
    return f"{salt_bytes.hex()}${password_hash.hex()}"


def verify_password(password, stored_hash):
    try:
        salt_hex, expected_hash = stored_hash.split("$", 1)
        salt_bytes = bytes.fromhex(salt_hex)
    except (AttributeError, ValueError):
        return False
    actual_hash = hash_password(password, salt_bytes).split("$", 1)[1]
    return hmac.compare_digest(actual_hash, expected_hash)


def ensure_owner_account():
    users = load_users()
    if any(user.get("role") == "owner" for user in users):
        return True
    password = os.environ.get("QUIZ_OWNER_PASSWORD", "")
    if len(password) < 10:
        return False
    username = os.environ.get("QUIZ_OWNER_USERNAME", "owner").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username):
        raise ValueError("QUIZ_OWNER_USERNAME must be 3-32 letters, numbers, dots, _ or -.")
    if any(user.get("username", "").casefold() == username.casefold() for user in users):
        raise ValueError("The configured owner username is already used by another account.")
    users.append(
        {
            "id": secrets.token_hex(16),
            "username": username,
            "password_hash": hash_password(password),
            "role": "owner",
            "session_version": 0,
            "banned": None,
        }
    )
    save_users(users)
    return True


def local_certificate_names():
    names = {socket.gethostname(), "localhost"}
    addresses = {"127.0.0.1"}
    try:
        host_records = socket.getaddrinfo(
            socket.gethostname(), None, family=socket.AF_INET
        )
    except socket.gaierror as error:
        print(f"Could not discover this computer's LAN addresses: {error}")
        host_records = []
    for record in host_records:
        address = record[4][0]
        if ipaddress.ip_address(address).is_private:
            addresses.add(address)
    return names, addresses


def create_local_tls_certificates():
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    TLS_DIRECTORY.mkdir(parents=True, exist_ok=True)
    ca_key_path = TLS_DIRECTORY / "quiz-maker-ca-key.pem"
    ca_cert_path = TLS_DIRECTORY / "quiz-maker-ca.pem"
    server_key_path = TLS_DIRECTORY / "quiz-maker-server-key.pem"
    server_cert_path = TLS_DIRECTORY / "quiz-maker-server.pem"
    now = datetime.now(timezone.utc)

    ca_key = None
    ca_certificate = None
    if ca_key_path.exists() and ca_cert_path.exists():
        ca_key = serialization.load_pem_private_key(
            ca_key_path.read_bytes(), password=None
        )
        ca_certificate = x509.load_pem_x509_certificate(ca_cert_path.read_bytes())

    renew_ca = (
        ca_key is None
        or ca_certificate is None
        or ca_certificate.not_valid_after_utc <= now + timedelta(days=30)
    )
    if renew_ca:
        ca_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        ca_subject = x509.Name(
            [x509.NameAttribute(NameOID.COMMON_NAME, "Quiz Maker Local HTTPS CA")]
        )
        ca_certificate = (
            x509.CertificateBuilder()
            .subject_name(ca_subject)
            .issuer_name(ca_subject)
            .public_key(ca_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(
                x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
                critical=False,
            )
            .add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
                critical=False,
            )
            .add_extension(
                x509.KeyUsage(
                    digital_signature=False,
                    content_commitment=False,
                    key_encipherment=False,
                    data_encipherment=False,
                    key_agreement=False,
                    key_cert_sign=True,
                    crl_sign=True,
                    encipher_only=None,
                    decipher_only=None,
                ),
                critical=True,
            )
            .sign(ca_key, hashes.SHA256())
        )
        ca_key_path.write_bytes(
            ca_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        os.chmod(ca_key_path, 0o600)
        ca_cert_path.write_bytes(ca_certificate.public_bytes(serialization.Encoding.PEM))

    names, addresses = local_certificate_names()
    renew_server = renew_ca or not server_key_path.exists() or not server_cert_path.exists()
    if not renew_server:
        server_certificate = x509.load_pem_x509_certificate(server_cert_path.read_bytes())
        renew_server = server_certificate.not_valid_after_utc <= now + timedelta(days=30)
        if not renew_server:
            existing_names = server_certificate.extensions.get_extension_for_class(
                x509.SubjectAlternativeName
            ).value
            existing_dns = set(existing_names.get_values_for_type(x509.DNSName))
            existing_ips = {
                str(address) for address in existing_names.get_values_for_type(x509.IPAddress)
            }
            renew_server = existing_dns != names or existing_ips != addresses

    if renew_server:
        server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        server_subject = x509.Name(
            [x509.NameAttribute(NameOID.COMMON_NAME, socket.gethostname())]
        )
        subject_alt_names = [
            x509.DNSName(name) for name in sorted(names)
        ] + [
            x509.IPAddress(ipaddress.ip_address(address))
            for address in sorted(addresses)
        ]
        server_certificate = (
            x509.CertificateBuilder()
            .subject_name(server_subject)
            .issuer_name(ca_certificate.subject)
            .public_key(server_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(days=397))
            .add_extension(
                x509.SubjectAlternativeName(subject_alt_names), critical=False
            )
            .add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
                critical=False,
            )
            .add_extension(
                x509.SubjectKeyIdentifier.from_public_key(server_key.public_key()),
                critical=False,
            )
            .add_extension(
                x509.BasicConstraints(ca=False, path_length=None), critical=True
            )
            .add_extension(
                x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),
                critical=False,
            )
            .sign(ca_key, hashes.SHA256())
        )
        server_key_path.write_bytes(
            server_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        os.chmod(server_key_path, 0o600)
        server_cert_path.write_bytes(
            server_certificate.public_bytes(serialization.Encoding.PEM)
        )
    return str(server_cert_path), str(server_key_path), str(ca_cert_path)


def create_tls_context():
    cert_path = os.environ.get("QUIZ_TLS_CERT")
    key_path = os.environ.get("QUIZ_TLS_KEY")
    if bool(cert_path) != bool(key_path):
        raise RuntimeError("Set both QUIZ_TLS_CERT and QUIZ_TLS_KEY, or neither.")
    if cert_path and key_path:
        if not Path(cert_path).is_file() or not Path(key_path).is_file():
            raise FileNotFoundError("The configured QUIZ_TLS_CERT or QUIZ_TLS_KEY file does not exist.")
        ca_path = None
    else:
        cert_path, key_path, ca_path = create_local_tls_certificates()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile=cert_path, keyfile=key_path)
    return context, ca_path


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return next((user for user in load_users() if user.get("id") == user_id), None)


def moderation_flash_response(notice):
    action = notice["action"]
    reason = notice["reason"]
    message = (
        "You have been banned from Quiz Maker."
        if action == "ban"
        else "Your Quiz Maker session has been ended."
    )
    session.clear()
    session["auth_notice"] = f"{message} Reason: {reason}"
    flash_data = {"action": action, "reason": reason, "message": message}
    if request.path.startswith("/api/"):
        return jsonify(error=message, moderation_flash=flash_data), 401
    return render_template_string(
        """
        <!doctype html>
        <html lang="en">
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <title>Quiz Maker — Session ended</title>
            <style>
                * { box-sizing: border-box; }
                body { min-height: 100vh; display: grid; place-items: center; margin: 0;
                       padding: 24px; color: #201527; font: 16px system-ui, sans-serif;
                       animation: moderation-flash .28s steps(2, end) 4; }
                main { max-width: 520px; padding: 30px; border-radius: 20px;
                       background: white; box-shadow: 0 16px 50px #31123d55; }
                h1 { margin-top: 0; }
                @keyframes moderation-flash {
                    0%, 100% { background: #fff; }
                    50% { background: #ff3158; }
                }
            </style>
        </head>
        <body>
            <main role="alert">
                <h1>{{ message }}</h1>
                <p>Reason: {{ reason }}</p>
                <p>You will be taken to the sign-in page shortly.</p>
            </main>
            <script>window.setTimeout(() => window.location.replace("/login"), 1800);</script>
        </body>
        </html>
        """,
        message=message,
        reason=reason,
    )


def user_has_role(minimum_role):
    user = current_user()
    return bool(
        user
        and user.get("role") in ROLE_RANK
        and ROLE_RANK[user["role"]] >= ROLE_RANK[minimum_role]
    )


def user_can_create_quizzes():
    user = current_user()
    return bool(user and user.get("role") in QUIZ_CREATOR_ROLES)


def user_can_manage_groups():
    user = current_user()
    return bool(user and user.get("role") in GROUP_MANAGER_ROLES)


def can_edit_quiz(quiz):
    user = current_user()
    return bool(
        user
        and (
            user.get("role") in {"admin", "owner"}
            or quiz.get("creator_user_id") == user.get("id")
        )
    )


def require_login():
    if current_user():
        return None
    return redirect(url_for("login", next=request.full_path.rstrip("?")))


def require_role(minimum_role):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    if not user_has_role(minimum_role):
        abort(403, description=f"This action requires the {minimum_role} role or higher.")
    return None


def require_quiz_creator():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    if not user_can_create_quizzes():
        abort(403, description="Quiz Creator access is required to create quizzes.")
    return None


@app.before_request
def validate_user_session():
    user_id = session.get("user_id")
    if not user_id:
        return
    user = next((item for item in load_users() if item.get("id") == user_id), None)
    if user is None:
        session.clear()
        return
    banned = user.get("banned")
    session_invalid = session.get("session_version") != user.get("session_version", 0)
    if banned or session_invalid:
        notice = user.get("moderation_notice")
        if (
            isinstance(notice, dict)
            and notice.get("action") in {"kick", "ban"}
            and notice.get("version") == user.get("session_version", 0)
        ):
            return moderation_flash_response(notice)
        if banned:
            reason = banned.get("reason", "No reason provided.")
        else:
            reason = "Your session was ended by an owner."
        session.clear()
        session["auth_notice"] = (
            f"This account is banned: {reason}" if banned else reason
        )
        return
    session["username"] = user["username"]
    session["role"] = user["role"]
    ensure_admin_csrf_token()


@app.before_request
def require_login_for_application():
    if request.endpoint in {
        "login",
        "rules_page",
        "forgot_password_page",
        "static",
        "home",
        "groups_page",
        "view_group",
        "play_quiz",
        "submit_quiz_result",
        "quiz_reward_token",
        "leaderboard",
    }:
        return None
    if current_user():
        return None
    if request.path.startswith("/api/"):
        return jsonify(error="Please log in to continue."), 401
    return redirect(url_for("login", next=request.full_path.rstrip("?")))


def load_Multiplayer_groups():
    return load_json_list(Multiplayer_GROUPS_FILE, "Multiplayer groups")


def save_Multiplayer_groups(groups):
    save_json_list(Multiplayer_GROUPS_FILE, groups)


def load_Multiplayer_rooms():
    return load_json_list(Multiplayer_ROOMS_FILE, "Multiplayer rooms")


def save_Multiplayer_rooms(rooms):
    save_json_list(Multiplayer_ROOMS_FILE, rooms)


def load_Multiplayer_leaderboard():
    return load_json_list(Multiplayer_LEADERBOARD_FILE, "Multiplayer leaderboard")


def load_achievement_removals():
    return load_json_list(ACHIEVEMENT_REMOVALS_FILE, "achievement removals")


def save_achievement_removals(removals):
    save_json_list(ACHIEVEMENT_REMOVALS_FILE, removals)


def save_Multiplayer_leaderboard(entries):
    save_json_list(Multiplayer_LEADERBOARD_FILE, entries)


def find_room_by_code(rooms, code):
    normalized_code = code.strip().upper()
    return next(
        (room for room in rooms if room.get("code") == normalized_code),
        None,
    )


def room_host_allowed(room):
    user = current_user()
    return bool(
        user
        and (
            user.get("id") == room.get("host_user_id")
            or user_has_role("admin")
        )
    )


def room_ranking(room):
    return sorted(
        room.get("players", {}).values(),
        key=lambda player: (
            -player.get("points", 0),
            -player.get("correct", 0),
            player.get("joined_at", 0),
        ),
    )


def finish_Multiplayer_room(room):
    room["status"] = "completed"
    room["phase"] = "completed"
    if room.get("results_saved"):
        return
    entries = load_Multiplayer_leaderboard()
    group = next(
        (item for item in load_Multiplayer_groups()
         if item.get("id") == room.get("group_id")),
        {},
    )
    for rank, player in enumerate(room_ranking(room), start=1):
        entries.append(
            {
                "room_id": room["id"],
                "room_code": room["code"],
                "group_name": group.get("name", "Multiplayer"),
                "quiz_title": room["quiz_title"],
                "username": player["username"],
                "points": player.get("points", 0),
                "correct": player.get("correct", 0),
                "rank": rank,
                "completed_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    save_Multiplayer_leaderboard(entries)
    room["results_saved"] = True


def room_status_payload(room, user):
    quiz = next(
        (item for item in load_quizzes() if item.get("slug") == room["quiz_slug"]),
        None,
    )
    if not quiz:
        return {"error": "The quiz for this room no longer exists."}, 404
    phase = room.get("phase", "lobby")
    question = None
    if room.get("status") == "running":
        question = quiz["questions"][room["question_index"]]
    own_player = room.get("players", {}).get(user["id"], {}) if user else {}
    players = room_ranking(room)
    return {
        "status": room["status"],
        "phase": phase,
        "quiz_title": room["quiz_title"],
        "quiz_icon": quiz.get("icon", "📚"),
        "question_index": room.get("question_index", 0),
        "question_count": len(quiz["questions"]),
        "question": (
            {
                "text": question["question"],
                "image": question.get("image", ""),
                "answers": question["answers"],
                "answer_images": question.get("answer_images", []),
                "correct_indices": (
                    get_correct_indices(question)
                    if phase in {"results", "completed"}
                    else []
                ),
            }
            if question
            else None
        ),
        "remaining_seconds": max(
            0, int(room.get("deadline", 0) - time.time())
        ) if phase == "question" else 0,
        "timer_seconds": room.get("timer_seconds", 20),
        "players": [
            {
                "username": player["username"],
                "points": player.get("points", 0),
                "correct": player.get("correct", 0),
                "answered": player.get("answered_question") == room.get("question_index"),
            }
            for player in players
        ],
        "joined": bool(
            user and user["id"] in room.get("players", {})
        ),
        "answered": own_player.get("answered_question") == room.get("question_index"),
        "is_host": room_host_allowed(room),
        "code": room["code"],
    }, 200


def valid_request_csrf():
    token = request.headers.get("X-CSRF-Token", "")
    if not token:
        token = request.form.get("csrf_token", "")
    saved_token = session.get("admin_csrf_token", "")
    return bool(saved_token) and hmac.compare_digest(token, saved_token)


def get_online_count():
    current_time = time.monotonic()
    with CHAT_LOCK:
        expired_clients = [
            client_id
            for client_id, client in ONLINE_CLIENTS.items()
            if current_time - client["last_seen"] > ONLINE_TIMEOUT_SECONDS
        ]
        for client_id in expired_clients:
            del ONLINE_CLIENTS[client_id]
        return len(ONLINE_CLIENTS)


def get_correct_indices(question):
    indices = question.get("correct_indices")
    if indices is None:
        legacy_index = question.get("correct_index")
        indices = [legacy_index] if isinstance(legacy_index, int) else []
    return indices


def unlocked_achievement_keys(entries, player_name, user_id=None):
    player_entries = [
        entry
        for entry in entries
        if (
            entry.get("user_id") == user_id
            if user_id
            else entry.get("player_name", "").casefold() == player_name.casefold()
        )
    ]
    quiz_count = len(player_entries)
    perfect_count = sum(
        entry.get("score") == entry.get("total_questions")
        for entry in player_entries
    )
    quick_count = sum(
        entry.get("elapsed_seconds", 86401) < 30
        for entry in player_entries
    )
    unique_quiz_count = len(
        {entry.get("quiz_slug") for entry in player_entries if entry.get("quiz_slug")}
    )
    perfect_streak = 0
    has_triple_perfect = False
    for entry in player_entries:
        if entry.get("score") == entry.get("total_questions"):
            perfect_streak += 1
            has_triple_perfect = has_triple_perfect or perfect_streak >= 3
        else:
            perfect_streak = 0

    unlocked = set()
    if quiz_count >= 1:
        unlocked.add("first_quiz")
    if quiz_count >= 5:
        unlocked.add("five_quizzes")
    if quiz_count >= 10:
        unlocked.add("ten_quizzes")
    if quiz_count >= 25:
        unlocked.add("twenty_five_quizzes")
    if quiz_count >= 50:
        unlocked.add("fifty_quizzes")
    if quiz_count >= 100:
        unlocked.add("one_hundred_quizzes")
    if perfect_count >= 1:
        unlocked.add("perfect_score")
    if perfect_count >= 5:
        unlocked.add("five_perfect_scores")
    if perfect_count >= 10:
        unlocked.add("ten_perfect_scores")
    if perfect_count >= 25:
        unlocked.add("twenty_five_perfect_scores")
    if quick_count >= 1:
        unlocked.add("quick_thinker")
    if quick_count >= 10:
        unlocked.add("ten_quick_scores")
    if quick_count >= 25:
        unlocked.add("twenty_five_quick_scores")
    if quiz_count >= 2:
        unlocked.add("two_quizzes")
    if quiz_count >= 3:
        unlocked.add("three_quizzes")
    if unique_quiz_count >= 3:
        unlocked.add("three_unique_quizzes")
    if unique_quiz_count >= 5:
        unlocked.add("five_unique_quizzes")
    if any(
        entry.get("total_questions", 0) > 0
        and entry.get("score", 0) / entry["total_questions"] >= 0.8
        for entry in player_entries
    ):
        unlocked.add("score_ace")
    if has_triple_perfect:
        unlocked.add("triple_perfect")
    if any(entry.get("mode") == "timed" for entry in player_entries):
        unlocked.add("timed_finish")
    if any(
        entry.get("mode") == "maze"
        and entry.get("score") == entry.get("total_questions")
        for entry in player_entries
    ):
        unlocked.add("maze_navigator")
    return unlocked


def removed_achievement_keys(player_name):
    if not isinstance(player_name, str):
        return set()
    normalized_name = player_name.casefold()
    return {
        removal["achievement_key"]
        for removal in load_achievement_removals()
        if isinstance(removal.get("player_name"), str)
        and removal["player_name"].casefold() == normalized_name
    }


def validate_quiz_theme(theme):
    if theme is None:
        return DEFAULT_QUIZ_THEME.copy()
    if not isinstance(theme, dict):
        return None

    validated_theme = {}
    for key in ("primary_color", "accent_color", "background_color"):
        color = theme.get(key, DEFAULT_QUIZ_THEME[key])
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            return None
        validated_theme[key] = color.lower()

    for key, allowed_values in (
        ("background_style", {"solid", "gradient"}),
        ("button_style", {"rounded", "square"}),
        ("font_style", {"system", "serif", "mono"}),
    ):
        value = theme.get(key, DEFAULT_QUIZ_THEME[key])
        if not isinstance(value, str) or value not in allowed_values:
            return None
        validated_theme[key] = value
    return validated_theme


def valid_image_data(value):
    return (
        isinstance(value, str)
        and len(value) <= 1_500_000
        and re.fullmatch(
            r"data:image/(?:png|jpeg|webp|gif);base64,[A-Za-z0-9+/]+={0,2}",
            value,
        )
        is not None
    )


def make_slug(title):
    normalized_title = unicodedata.normalize("NFKD", title)
    ascii_title = normalized_title.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")
    return slug or "quiz"


def load_economy_data():
    if not ECONOMY_FILE.exists():
        return {"users": {}}
    with ECONOMY_FILE.open("r", encoding="utf-8") as economy_file:
        data = json.load(economy_file)
    if not isinstance(data, dict) or not isinstance(data.get("users", {}), dict):
        raise ValueError("The economy file must contain a users object.")
    if "users" not in data:
        data["users"] = {}
    return data


def save_economy_data(data):
    temporary_file = ECONOMY_FILE.with_name(f"{ECONOMY_FILE.name}.tmp")
    temporary_file.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_file.replace(ECONOMY_FILE)


def get_wallet_record(data, user_id, create=False):
    record = data["users"].get(user_id)
    if record is None:
        if not create:
            return {"coins": 0, "owned_items": [], "equipped_theme": "default", "equipped_avatar": "default", "rewarded_attempts": []}
        record = {
            "coins": 0,
            "owned_items": [],
            "equipped_theme": "default",
            "equipped_avatar": "default",
            "rewarded_attempts": [],
        }
        data["users"][user_id] = record
    if (
        not isinstance(record, dict)
        or isinstance(record.get("coins"), bool)
        or not isinstance(record.get("coins"), int)
        or record["coins"] < 0
        or not isinstance(record.get("owned_items"), list)
        or not isinstance(record.get("rewarded_attempts"), list)
    ):
        raise ValueError("A user's economy record is invalid.")
    return record


def user_shop_profile(user_id):
    if not user_id:
        return {
            "coins": 0,
            "theme": {"primary": "#5423a5", "accent": "#ffd447", "background": "#f3f4fb"},
            "avatar": "",
        }
    with ECONOMY_LOCK:
        data = load_economy_data()
        wallet = get_wallet_record(data, user_id)
        theme_id = wallet.get("equipped_theme", "default")
        avatar_id = wallet.get("equipped_avatar", "default")
        theme = SHOP_CATALOG.get(theme_id, {})
        avatar = SHOP_CATALOG.get(avatar_id, {})
        return {
            "coins": wallet["coins"],
            "theme": {
                "primary": theme.get("primary", "#5423a5"),
                "accent": theme.get("accent", "#ffd447"),
                "background": theme.get("background", "#f3f4fb"),
            },
            "avatar": avatar.get("icon", ""),
        }


def create_quiz_reward_token(user_id, quiz_slug):
    nonce = secrets.token_urlsafe(24)
    message = f"{user_id}:{quiz_slug}:{nonce}".encode("utf-8")
    secret = app.secret_key.encode("utf-8") if isinstance(app.secret_key, str) else app.secret_key
    signature = hmac.new(secret, message, hashlib.sha256).hexdigest()
    return f"{nonce}.{signature}"


def quiz_reward_subject(user):
    if user:
        return user["id"]
    anonymous_id = session.get("anonymous_quiz_id")
    if not isinstance(anonymous_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{20,64}", anonymous_id):
        anonymous_id = secrets.token_urlsafe(24)
        session["anonymous_quiz_id"] = anonymous_id
    return f"anonymous:{anonymous_id}"


def valid_quiz_reward_token(user_id, quiz_slug, token):
    if not isinstance(token, str) or len(token) > 160 or "." not in token:
        return False
    nonce, signature = token.split(".", 1)
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,64}", nonce):
        return False
    message = f"{user_id}:{quiz_slug}:{nonce}".encode("utf-8")
    secret = app.secret_key.encode("utf-8") if isinstance(app.secret_key, str) else app.secret_key
    expected = hmac.new(secret, message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)


def render_page(template, page_title, **context):
    shop_profile = user_shop_profile(session.get("user_id"))
    context.setdefault("wallet_coins", shop_profile["coins"])
    context.setdefault("shop_theme", shop_profile["theme"])
    context.setdefault("profile_avatar", shop_profile["avatar"])
    context.setdefault("site_ui", load_site_ui())
    return render_template_string(
        BASE_START + template + CHAT_SCRIPT + OPTIONS_SCRIPT + LANGUAGE_SCRIPT + "</body></html>",
        page_title=page_title,
        styles=STYLES,
        ui_translations=UI_TRANSLATIONS,
        **context,
    )


@app.route("/shop")
def shop_page():
    user = current_user()
    if not user:
        return redirect(url_for("login", next=request.full_path.rstrip("?")))
    with ECONOMY_LOCK:
        data = load_economy_data()
        wallet = get_wallet_record(data, user["id"])
        owned_items = set(wallet["owned_items"])
        equipped_theme = wallet.get("equipped_theme", "default")
        equipped_avatar = wallet.get("equipped_avatar", "default")
        items = []
        for item_id, item in SHOP_CATALOG.items():
            items.append({
                "id": item_id,
                **item,
                "owned": item_id in owned_items,
                "equipped": item_id in {equipped_theme, equipped_avatar},
            })
        coins = wallet["coins"]
    template = """
    <main class="page">
        <section class="panel">
            <div class="section-heading" style="margin-top:0">
                <div><span class="tag">QUIZ REWARDS</span><h1>Coin Shop</h1></div>
                <span class="shop-balance">🪙 <span id="shop-balance">{{ coins }}</span> coins</span>
            </div>
            <p class="muted">Earn 1 coin for each correct answer and 4 bonus coins when you finish a quiz. Practice quizzes do not award coins.</p>
            <p id="shop-feedback" class="shop-feedback" role="status" aria-live="polite"></p>
            <div class="shop-grid">
                {% for item in items %}
                <article class="shop-item">
                    <span class="shop-item-icon" aria-hidden="true">{{ item.icon }}</span>
                    <div>
                        <h3>{{ item.name }}</h3>
                        <p>{{ item.description }}</p>
                        <span class="shop-item-price">{% if item.owned %}Owned{% else %}🪙 {{ item.price }} coins{% endif %}</span>
                    </div>
                    <div class="shop-item-actions">
                        {% if item.owned %}
                            {% if item.equipped %}
                            <button class="button secondary" type="button" disabled>Equipped</button>
                            {% else %}
                            <button class="button secondary" type="button" data-shop-action="equip" data-item-id="{{ item.id }}">Equip</button>
                            {% endif %}
                        {% else %}
                        <button class="button" type="button" data-shop-action="buy" data-item-id="{{ item.id }}">Buy</button>
                        {% endif %}
                    </div>
                </article>
                {% endfor %}
            </div>
            <aside class="shop-help">
                <p>Items are saved to your Quiz Maker account. Themes change your site colors; avatars appear beside your name. You can equip owned items again any time.</p>
            </aside>
        </section>
    </main>
    <script>
        const shopCsrfToken = {{ csrf_token|tojson }};
        document.querySelectorAll('[data-shop-action]').forEach(button => {
            button.addEventListener('click', async () => {
                button.disabled = true;
                const action = button.dataset.shopAction;
                const itemId = button.dataset.itemId;
                const feedback = document.getElementById('shop-feedback');
                feedback.textContent = action === 'buy' ? 'Buying item…' : 'Equipping item…';
                try {
                    const response = await fetch(`/api/shop/${encodeURIComponent(itemId)}/${action}`, {
                        method: 'POST',
                        headers: { 'X-CSRF-Token': shopCsrfToken }
                    });
                    const result = await response.json();
                    if (!response.ok) throw new Error(result.error || 'Shop action failed.');
                    feedback.textContent = action === 'buy'
                        ? `Purchased ${result.item_name}!`
                        : `Equipped ${result.item_name}!`;
                    window.location.reload();
                } catch (error) {
                    feedback.textContent = error.message;
                    button.disabled = false;
                }
            });
        });
    </script>
    """
    return render_page(
        template,
        "Coin Shop",
        items=items,
        coins=coins,
        csrf_token=ensure_admin_csrf_token(),
    )


@app.route("/api/shop/<item_id>/<action>", methods=["POST"])
def shop_item_action(item_id, action):
    user = current_user()
    if not user:
        return jsonify(error="Sign in to use the Coin Shop."), 401
    if not valid_request_csrf():
        return jsonify(error="Invalid security token."), 400
    item = SHOP_CATALOG.get(item_id)
    if item is None or action not in {"buy", "equip"}:
        return jsonify(error="Shop item or action not found."), 404

    with ECONOMY_LOCK:
        data = load_economy_data()
        wallet = get_wallet_record(data, user["id"], create=True)
        if action == "buy":
            if item_id in wallet["owned_items"]:
                return jsonify(error="You already own this item."), 409
            if wallet["coins"] < item["price"]:
                return jsonify(
                    error=f"You need {item['price']} coins to buy this item.",
                    coins=wallet["coins"],
                ), 409
            wallet["coins"] -= item["price"]
            wallet["owned_items"].append(item_id)
        else:
            if item_id not in wallet["owned_items"]:
                return jsonify(error="Buy this item before equipping it."), 409
            if item["category"] == "theme":
                wallet["equipped_theme"] = item_id
            else:
                wallet["equipped_avatar"] = item_id
        save_economy_data(data)
        coins = wallet["coins"]
    return jsonify(
        success=True,
        action=action,
        item_name=item["name"],
        coins=coins,
        owned_items=wallet["owned_items"],
        equipped_theme=wallet.get("equipped_theme", "default"),
        equipped_avatar=wallet.get("equipped_avatar", "default"),
    )


@app.route("/afk-bot")
def afk_bot_page():
    role_redirect = require_role("admin")
    if role_redirect:
        return role_redirect

    template = """
    <main class="page">
        <section class="panel">
            <h1>AFK Bot Control</h1>
            <p class="muted">Manage the Minecraft bot from the Quiz Maker dashboard.</p>
            <p><a class="button secondary" href="{{ url_for('phone_app_page') }}">Open phone app</a></p>
            <iframe
                title="AFK Bot Control"
                src="{{ bot_panel_url }}"
                style="display:block;width:100%;height:calc(100vh - 260px);min-height:720px;border:0;border-radius:14px;background:#0d1112"
                loading="lazy"
            ></iframe>
        </section>
    </main>
    """
    bot_panel_path = url_for("afk_bot_proxy", proxy_path="control/")
    csrf_token = ensure_admin_csrf_token()
    return render_page(
        template,
        "AFK Bot Control",
        bot_panel_url=f"{bot_panel_path}?csrf_token={csrf_token}",
    )


@app.route("/phone-app")
@app.route("/phone-app/")
def phone_app_page():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    user = current_user()
    app_template = Path(__file__).with_name("phone_app.html").read_text(encoding="utf-8")
    response = app.make_response(
        render_template_string(
            app_template,
            csrf_token=ensure_admin_csrf_token(),
            account_username=user["username"],
            account_role=user["role"],
            wallet_coins=user_shop_profile(user["id"])["coins"],
            is_admin=user.get("role") in {"admin", "owner"},
            can_create_quizzes=user_can_create_quizzes(),
            site_ui=load_site_ui(),
            ui_translations=UI_TRANSLATIONS,
            phone_app_translations=PHONE_APP_TRANSLATIONS,
        )
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/phone-app/manifest.webmanifest")
def phone_app_manifest():
    manifest = {
        "name": "Quiz Maker",
        "short_name": "Quiz Maker",
        "description": "Play quizzes solo or multiplayer, manage your account, and administer AFK bots.",
        "id": "/phone-app/",
        "start_url": "/phone-app/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#f3f4fb",
        "theme_color": "#17172b",
        "icons": [
            {
                "src": url_for("phone_app_brand_icon"),
                "sizes": "any",
                "type": "image/svg+xml",
                "purpose": "any maskable",
            }
        ],
    }
    return Response(
        json.dumps(manifest),
        mimetype="application/manifest+json",
        headers={"Cache-Control": "no-cache"},
    )


@app.route("/phone-app/brand-icon.svg")
def phone_app_brand_icon():
    icon = html.escape(load_site_ui()["brand_icon"])
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
      <rect width="128" height="128" rx="28" fill="#5423a5"/>
      <text x="64" y="86" text-anchor="middle" font-size="70"
            font-family="system-ui,sans-serif" fill="#fff">{icon}</text>
    </svg>"""
    return Response(
        svg,
        mimetype="image/svg+xml",
        headers={"Cache-Control": "no-cache"},
    )


@app.route("/phone-app/service-worker.js")
def phone_app_service_worker():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    script = """
    const CACHE_NAME = "quiz-phone-assets-v3";
    const STATIC_ASSETS = [
      "/phone-app/assets/phone_app.css",
      "/phone-app/assets/phone_app.js",
      "/phone-app/brand-icon.svg",
      "/phone-app/manifest.webmanifest"
    ];
    const OFFLINE_PAGE = `<!doctype html>
      <html lang="en"><meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <meta name="theme-color" content="#17172b">
      <title>Quiz Maker is offline</title>
      <style>
        body{margin:0;padding:24px;min-height:100vh;display:grid;place-items:center;
          box-sizing:border-box;background:#f3f4fb;color:#20243a;
          font:16px/1.6 system-ui,sans-serif}
        main{max-width:440px;padding:28px;border:1px solid #e3e5ef;border-radius:20px;
          background:white;box-shadow:0 12px 30px #20243a18}
        h1{margin-top:0;color:#5423a5}button{min-height:44px;padding:0 16px;
          border:0;border-radius:12px;background:#5423a5;color:white;font:inherit}
      </style><main><h1>You’re offline</h1>
      <p>Reconnect to the internet to use Quiz Maker and control the bot.</p>
      <button onclick="location.reload()">Try again</button></main></html>`;

    self.addEventListener("install", (event) => {
      event.waitUntil(
        caches.open(CACHE_NAME)
          .then((cache) => cache.addAll(STATIC_ASSETS))
          .then(() => self.skipWaiting())
      );
    });
    self.addEventListener("activate", (event) => {
      event.waitUntil(
        caches.keys()
          .then((names) => Promise.all(names
            .filter((name) => name.startsWith("quiz-phone-assets-") && name !== CACHE_NAME)
            .map((name) => caches.delete(name))))
          .then(() => self.clients.claim())
      );
    });
    self.addEventListener("fetch", (event) => {
      const request = event.request;
      const url = new URL(request.url);
      if (url.origin !== self.location.origin || request.method !== "GET") return;
      const isStaticAsset = STATIC_ASSETS.includes(url.pathname);
      if (isStaticAsset) {
        event.respondWith(
          caches.match(request).then(async (cached) => {
            try {
              const response = await fetch(request);
              if (response.ok) {
                const cache = await caches.open(CACHE_NAME);
                cache.put(request, response.clone());
              }
              return response;
            } catch (error) {
              if (cached) return cached;
              throw error;
            }
          })
        );
        return;
      }
      if (request.mode === "navigate") {
        event.respondWith(fetch(request).catch(() => new Response(OFFLINE_PAGE, {
          headers: {"Content-Type": "text/html; charset=utf-8"}
        })));
      }
    });
    """
    return Response(
        script,
        mimetype="application/javascript",
        headers={
            "Cache-Control": "no-cache",
            "Service-Worker-Allowed": "/",
        },
    )


@app.route("/phone-app/assets/<path:filename>")
def phone_app_asset(filename):
    if filename not in {"phone_app.css", "phone_app.js", "phone_app.svg"}:
        abort(404)
    return send_from_directory(str(Path(__file__).parent), filename)


@app.route(
    "/afk-bot/<path:proxy_path>",
    methods=["GET", "POST", "DELETE"],
)
def afk_bot_proxy(proxy_path):
    if not user_has_role("admin"):
        abort(403)

    method = request.method
    allowed_methods = AFK_BOT_PROXY_METHODS.get(proxy_path, set())
    if re.fullmatch(r"api/bots/[a-f0-9]{16}/(start|stop|command)", proxy_path):
        allowed_methods = {"POST"}
    elif re.fullmatch(r"api/bots/[a-f0-9]{16}", proxy_path):
        allowed_methods = {"DELETE"}
    if method not in allowed_methods:
        abort(404)
    if method in {"POST", "DELETE"} and not valid_request_csrf():
        abort(400, description="A valid CSRF token is required.")

    upstream_request = urllib.request.Request(
        f"{AFK_BOT_BASE_URL}/{proxy_path}",
        data=request.get_data(cache=False) if method == "POST" else None,
        headers={
            key: value
            for key, value in {
                "Accept": request.headers.get("Accept"),
                "Content-Type": request.headers.get("Content-Type"),
            }.items()
            if value
        },
        method=method,
    )
    timeout = 45 if proxy_path == "api/events" else 15
    try:
        upstream = urllib.request.urlopen(upstream_request, timeout=timeout)
    except urllib.error.HTTPError as error:
        return Response(
            error.read(),
            status=error.code,
            content_type=error.headers.get("Content-Type", "application/json"),
        )
    except urllib.error.URLError:
        return jsonify(error="AFK Bot is unavailable. Start it with bot\\start.bat first."), 503

    content_type = upstream.headers.get("Content-Type", "application/octet-stream")
    if proxy_path == "api/events":
        def stream_events():
            try:
                for chunk in upstream:
                    yield chunk
            finally:
                upstream.close()

        return Response(
            stream_with_context(stream_events()),
            status=upstream.status,
            headers={
                "Content-Type": content_type,
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    try:
        body = upstream.read()
        return Response(body, status=upstream.status, content_type=content_type)
    finally:
        upstream.close()


@app.route("/api/presence", methods=["POST"])
def update_presence():
    user = current_user()
    if not user:
        return jsonify(error="Sign in to use the chat."), 401
    if not request.is_json:
        return jsonify(error="Send presence data as JSON."), 400
    payload = request.get_json()
    if not isinstance(payload, dict):
        return jsonify(error="Invalid presence data."), 400
    client_id = payload.get("client_id")
    name = payload.get("name", "Guest")
    if (
        not isinstance(client_id, str)
        or not 1 <= len(client_id) <= 80
        or not re.fullmatch(r"[A-Za-z0-9_-]+", client_id)
    ):
        return jsonify(error="Invalid chat client ID."), 400
    if not isinstance(name, str):
        return jsonify(error="Invalid display name."), 400

    with CHAT_LOCK:
        ONLINE_CLIENTS[client_id] = {
            "name": name.strip()[:40] or "Guest",
            "user_id": user["id"],
            "last_seen": time.monotonic(),
            "last_message": ONLINE_CLIENTS.get(client_id, {}).get("last_message", 0),
        }
        current_time = time.monotonic()
        expired_clients = [
            existing_id
            for existing_id, client in ONLINE_CLIENTS.items()
            if current_time - client["last_seen"] > ONLINE_TIMEOUT_SECONDS
        ]
        for expired_id in expired_clients:
            del ONLINE_CLIENTS[expired_id]
        online_count = len(ONLINE_CLIENTS)

    with CHAT_LOCK:
        messages = load_chat_messages()[-60:]
    return jsonify(
        online_count=online_count,
        messages=messages,
        announcements=active_announcements_for_user(user["id"]),
    )


@app.route("/api/chat", methods=["POST"])
def send_chat_message():
    if not current_user():
        return jsonify(error="Sign in to send chat messages."), 401
    if not request.is_json:
        return jsonify(error="Send chat messages as JSON."), 400
    payload = request.get_json()
    if not isinstance(payload, dict):
        return jsonify(error="Invalid chat message."), 400
    client_id = payload.get("client_id")
    name = payload.get("name")
    text = payload.get("text")
    if (
        not isinstance(client_id, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", client_id)
    ):
        return jsonify(error="Invalid chat client ID."), 400
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 40:
        return jsonify(error="Enter a display name between 1 and 40 characters."), 400
    if not isinstance(text, str) or not text.strip() or len(text.strip()) > 500:
        return jsonify(error="Messages must be between 1 and 500 characters."), 400

    current_time = time.monotonic()
    with CHAT_LOCK:
        client = ONLINE_CLIENTS.get(client_id)
        if client is None or current_time - client["last_seen"] > ONLINE_TIMEOUT_SECONDS:
            return jsonify(error="Reconnect to the chat and try again."), 400
        if current_time - client["last_message"] < 1:
            return jsonify(error="Please wait a moment before sending another message."), 429
        client["name"] = name.strip()
        client["last_message"] = current_time
        messages = load_chat_messages()
        messages.append(
            {
                "id": secrets.token_hex(8),
                "name": name.strip(),
                "text": text.strip(),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        save_chat_messages(messages[-200:])
    return jsonify(success=True)


def ensure_admin_csrf_token():
    if "admin_csrf_token" not in session:
        session["admin_csrf_token"] = secrets.token_urlsafe(24)
    return session["admin_csrf_token"]


def valid_admin_csrf():
    token = request.form.get("csrf_token", "")
    saved_token = session.get("admin_csrf_token", "")
    return bool(saved_token) and hmac.compare_digest(token, saved_token)


def require_admin():
    return require_role("admin")


@app.route("/")
def home():
    quizzes = load_quizzes()
    template = """
    <main class="page">
        <section class="hero">
            <h1 data-i18n="home_title">Quizzes for learning and fun</h1>
            <p data-i18n="home_intro">Choose a quiz and play right away. Sign in only if you want to earn coins or save results to your account.</p>
            {% if can_create_quizzes %}
            <a class="button" data-i18n="nav_create" href="{{ url_for('create_quiz_page') }}">＋ Create</a>
            {% elif not session.get('user_id') %}
            <a class="button" data-i18n="home_sign_in_create" href="{{ url_for('login') }}">Sign in to create a quiz</a>
            {% else %}
            <p class="muted" data-i18n="home_role_prompt">Ask the owner for a Quiz Creator or Teacher account to create quizzes.</p>
            {% endif %}
        </section>
        <div class="section-heading">
            <div>
                <h2 data-i18n="home_all_quizzes">All quizzes</h2>
                <p data-i18n="home_play_hint">Open a quiz page to start playing.</p>
            </div>
        </div>
        {% if quizzes %}
        <section class="quiz-grid" aria-label="Quiz list">
            {% for quiz in quizzes %}
            <article class="quiz-card">
                <span class="quiz-icon" aria-hidden="true">{{ quiz.get('icon', '📚') }}</span>
                <span class="tag">{{ group_names.get(quiz.group_id, 'UNGROUPED') }} · {{ quiz.questions|length }} <span data-i18n="home_question_count">QUESTIONS</span></span>
                <h3>{{ quiz.title }}</h3>
                <p>{{ quiz.description }}</p>
                <div class="quiz-card-actions">
                    <a class="button secondary" data-i18n="play" href="{{ url_for('play_quiz', slug=quiz.slug) }}">Play →</a>
                    {% if session.get('role') in ['admin', 'owner'] or quiz.creator_user_id == session.get('user_id') %}
                    <a class="button secondary" href="{{ url_for('edit_quiz_page', slug=quiz.slug) }}">Edit</a>
                    {% endif %}
                    {% if session.get('role') in ['admin', 'owner'] %}
                    <form method="POST" action="{{ url_for('delete_quiz', slug=quiz.slug) }}"
                          onsubmit="return confirm('Delete this quiz permanently?');">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                        <button class="danger-button" type="submit">Remove quiz</button>
                    </form>
                    {% endif %}
                </div>
            </article>
            {% endfor %}
        </section>
        {% else %}
        <div class="empty-state" data-i18n="home_no_quizzes">There are no quizzes yet. Create the first one!</div>
        {% endif %}
    </main>
    """
    csrf_token = ensure_admin_csrf_token() if user_has_role("admin") else ""
    group_names = {group["slug"]: group["name"] for group in load_groups()}
    return render_page(
        template,
        "Home",
        quizzes=quizzes,
        csrf_token=csrf_token,
        group_names=group_names,
        can_create_quizzes=user_can_create_quizzes(),
    )


@app.route("/quiz/<slug>/delete", methods=["POST"])
def delete_quiz(slug):
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    with Multiplayer_LOCK:
        quizzes = load_quizzes()
        remaining_quizzes = [quiz for quiz in quizzes if quiz.get("slug") != slug]
        if len(remaining_quizzes) == len(quizzes):
            abort(404)
        save_quizzes(remaining_quizzes)
        rooms = load_Multiplayer_rooms()
        remaining_rooms = [
            room for room in rooms if room.get("quiz_slug") != slug
        ]
        if len(remaining_rooms) != len(rooms):
            save_Multiplayer_rooms(remaining_rooms)
    return redirect(url_for("admin_panel"))


@app.route("/groups", methods=["GET", "POST"])
def groups_page():
    error = ""
    groups = load_groups()
    if request.method == "POST":
        if not current_user():
            return require_login()
        if not valid_admin_csrf():
            abort(400, description="Invalid security token.")
        if not user_can_manage_groups():
            abort(403, description="Group Manager access is required to create groups.")
        name = request.form.get("name", "").strip()
        parent_slug = request.form.get("parent_slug", "").strip()
        if not name or len(name) > 60:
            error = "Group names must be between 1 and 60 characters."
        elif parent_slug and not any(
            group.get("slug") == parent_slug for group in groups
        ):
            error = "Choose an existing parent group."
        else:
            if any(group["name"].casefold() == name.casefold() for group in groups):
                error = "A group with that name already exists."
            else:
                slug_base = make_slug(name)
                existing_slugs = {group["slug"] for group in groups}
                slug = slug_base
                suffix = 2
                while slug in existing_slugs:
                    slug = f"{slug_base}-{suffix}"
                    suffix += 1
                new_group = {"slug": slug, "name": name}
                if parent_slug:
                    new_group["parent_slug"] = parent_slug
                groups.append(new_group)
                save_groups(groups)
                return redirect(
                    url_for(
                        "view_group",
                        slug=parent_slug or slug,
                    )
                )

    quizzes = load_quizzes()
    group_items = [
        {
            **group,
            "quiz_count": sum(
                quiz.get("group_id") == group["slug"] for quiz in quizzes
            ),
            "subgroup_count": sum(
                group_parent_slug(child, groups) == group["slug"]
                for child in groups
            ),
        }
        for group in groups
        if not group_parent_slug(group, groups)
    ]
    group_choices = sorted(groups, key=lambda group: group_path(group, groups).casefold())
    template = """
    <main class="page">
        <section class="panel">
            <h1 data-i18n="groups_title">Quiz groups</h1>
            <p class="muted" data-i18n="groups_intro">Browse groups and find quizzes. Sign in with a group manager or teacher account to create a group.</p>
            {% if can_manage_groups %}
            <form method="POST" action="{{ url_for('groups_page') }}">
                <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                <label for="group-name" data-i18n="group_new_name">New group name</label>
                <input id="group-name" name="name" type="text" maxlength="60"
                       placeholder="For example: English vocabulary" data-i18n-placeholder="group_name_placeholder" required>
                <label for="parent-group" data-i18n="group_parent_optional">Parent group (optional)</label>
                <select id="parent-group" name="parent_slug">
                    <option value="" data-i18n="group_top_level">Top-level group</option>
                    {% for group in group_choices %}
                    <option value="{{ group.slug }}" {% if request.form.get('parent_slug') == group.slug %}selected{% endif %}>{{ group_paths[group.slug] }}</option>
                    {% endfor %}
                </select>
                <p class="muted" data-i18n="group_parent_hint">Choose a parent to create a subgroup. Subgroups can contain more subgroups.</p>
                {% if error %}<p class="error" role="alert">{{ error }}</p>{% endif %}
                <div class="form-actions">
                    <button class="button" type="submit" data-i18n="group_create">Create group</button>
                </div>
            </form>
            {% elif not session.get('user_id') %}
            <p class="muted"><a href="{{ url_for('login') }}" data-i18n="nav_login">Log in</a> <span data-i18n="group_login_hint">with a group manager or teacher account to create a group.</span></p>
            {% else %}
            <p class="muted" data-i18n="group_permission_hint">A Group Manager or Teacher account is needed to create quiz groups.</p>
            {% endif %}
            <div class="section-heading"><h2 data-i18n="group_created">Created groups</h2></div>
            {% if groups %}
            <section class="quiz-grid">
                {% for group in groups %}
                <article class="quiz-card">
                    <span class="tag">{{ group.quiz_count }} <span data-i18n="group_quiz_count">QUIZZES</span></span>
                    <h3>{{ group.name }}</h3>
                    <p data-i18n="group_subgroup_count" data-i18n-values='{{ {"count": group.subgroup_count}|tojson }}'>{{ group.subgroup_count }} subgroups · Browse quizzes and subgroups.</p>
                    <a class="button secondary" data-i18n="open_group" href="{{ url_for('view_group', slug=group.slug) }}">Open group →</a>
                </article>
                {% endfor %}
            </section>
            {% else %}
            <div class="empty-state" data-i18n="group_no_groups">No groups yet. Create the first group above.</div>
            {% endif %}
        </section>
    </main>
    """
    return render_page(
        template,
        "Quiz groups",
        groups=group_items,
        group_choices=group_choices,
        group_paths={
            group["slug"]: group_path(group, groups) for group in groups
        },
        error=error,
        can_manage_groups=user_can_manage_groups(),
        csrf_token=ensure_admin_csrf_token(),
    )


@app.route("/groups/<slug>")
def view_group(slug):
    all_groups = load_groups()
    group = next((item for item in all_groups if item["slug"] == slug), None)
    if group is None:
        abort(404)
    all_quizzes = load_quizzes()
    subgroups = [
        {
            **item,
            "quiz_count": sum(
                quiz.get("group_id") == item["slug"] for quiz in all_quizzes
            ),
        }
        for item in all_groups
        if group_parent_slug(item, all_groups) == group["slug"]
    ]
    quizzes = [
        quiz
        for quiz in all_quizzes
        if quiz.get("group_id") == group["slug"]
    ]
    ancestors = group_ancestors(group, all_groups)
    template = """
    <main class="page">
        <section class="panel">
            <nav aria-label="Group path">
                <a class="muted" data-i18n="all_groups" href="{{ url_for('groups_page') }}">← All groups</a>
                {% for ancestor in ancestors %}
                <span aria-hidden="true"> / </span><a href="{{ url_for('view_group', slug=ancestor.slug) }}">{{ ancestor.name }}</a>
                {% endfor %}
            </nav>
            <h1>{{ group.name }}</h1>
            {% if can_manage_groups %}
            <details class="quiz-customization">
                <summary data-i18n="group_create_subgroup">Create a subgroup</summary>
                <form method="POST" action="{{ url_for('groups_page') }}">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                    <input type="hidden" name="parent_slug" value="{{ group.slug }}">
                    <label for="subgroup-name" data-i18n="group_subgroup_name">Subgroup name</label>
                    <input id="subgroup-name" name="name" type="text" maxlength="60"
                           placeholder="For example: English vocabulary" data-i18n-placeholder="group_name_placeholder" required>
                    <button class="button" type="submit" data-i18n="group_create_subgroup">Create subgroup</button>
                </form>
            </details>
            {% endif %}
            {% if subgroups %}
            <h2 data-i18n="group_subgroups">Subgroups</h2>
            <section class="quiz-grid">
                {% for subgroup in subgroups %}
                <article class="quiz-card">
                    <span class="tag">{{ subgroup.quiz_count }} <span data-i18n="group_quiz_count">QUIZZES</span></span>
                    <h3>{{ subgroup.name }}</h3>
                    <p data-i18n="group_browse_subgroups">Open this subgroup to browse its quizzes and subgroups.</p>
                    <a class="button secondary" data-i18n="group_open_subgroup" href="{{ url_for('view_group', slug=subgroup.slug) }}">Open subgroup →</a>
                </article>
                {% endfor %}
            </section>
            {% endif %}
            <h2 data-i18n="group_quizzes">Quizzes in this group</h2>
            {% if quizzes %}
            <section class="quiz-grid">
                {% for quiz in quizzes %}
                <article class="quiz-card">
                    <span class="quiz-icon" aria-hidden="true">{{ quiz.get('icon', '📚') }}</span>
                    <span class="tag">{{ quiz.questions|length }} <span data-i18n="home_question_count">QUESTIONS</span></span>
                    <h3>{{ quiz.title }}</h3>
                    <p>{{ quiz.description }}</p>
                    {% if session.get('role') in ['admin', 'owner'] or quiz.creator_user_id == session.get('user_id') %}
                    <a class="button secondary" href="{{ url_for('edit_quiz_page', slug=quiz.slug) }}">Edit</a>
                    {% endif %}
                    <a class="button secondary" data-i18n="play" href="{{ url_for('play_quiz', slug=quiz.slug) }}">Play →</a>
                </article>
                {% endfor %}
            </section>
            {% else %}
            <div class="empty-state" data-i18n="group_no_quizzes">There are no quizzes in this group yet.</div>
            {% endif %}
        </section>
    </main>
    """
    return render_page(
        template,
        group["name"],
        group=group,
        ancestors=ancestors,
        subgroups=subgroups,
        quizzes=quizzes,
        can_manage_groups=user_can_manage_groups(),
        csrf_token=ensure_admin_csrf_token(),
    )


@app.route("/options")
def options_page():
    template = """
    <main class="page">
        <section class="panel" style="max-width:680px;margin:auto">
            <header class="creator-banner" aria-label="Quiz Maker creator">
                <p class="creator-kicker">Made with care by</p>
                <p class="creator-name">✦ Kamil Zapaśnik</p>
                <p class="creator-caption">The creator of Quiz Maker</p>
            </header>
            <h1 data-i18n="options_title">⚙️ Options</h1>
            <p class="muted" data-i18n="options_saved">These preferences are saved in this browser on this device.</p>
            <form id="options-form">
                <label for="language-mode" data-i18n="language_label">Language</label>
                <select id="language-mode" name="language">
                    <option value="en">English</option>
                    <option value="pl">Polski</option>
                    <option value="ja">日本語</option>
                    <option value="de">Deutsch</option>
                    <option value="es">Español</option>
                    <option value="fr">Français</option>
                </select>
                <p class="muted" data-i18n="language_note">Choose the language for navigation, options, and quiz instructions.</p>
                <label for="profile-name" data-i18n="name_label">Display name</label>
                <input id="profile-name" type="text" maxlength="40"
                       placeholder="Enter your name" data-i18n-placeholder="name_placeholder">
                <p class="muted" data-i18n="name_note">This name is shared by chat messages and leaderboard scores.</p>
                <label for="theme-mode" data-i18n="appearance">Appearance</label>
                <select id="theme-mode">
                    <option value="light" data-i18n="light">Light</option>
                    <option value="dark" data-i18n="dark">Dark</option>
                </select>
                <h2 data-i18n="website_colors">Website colors</h2>
                <p class="muted" data-i18n="colors_note">These colors apply across the website, including while you play quizzes.</p>
                <div class="customization-grid">
                    <div>
                        <label for="color-primary" data-i18n="main_color">Main color</label>
                        <input id="color-primary" type="color" value="#5423a5">
                    </div>
                    <div>
                        <label for="color-accent" data-i18n="button_color">Button color</label>
                        <input id="color-accent" type="color" value="#ffd447">
                    </div>
                    <div>
                        <label for="color-page" data-i18n="page_background">Page background</label>
                        <input id="color-page" type="color" value="#f3f4fb">
                    </div>
                    <div>
                        <label for="color-surface" data-i18n="cards_panels">Cards and panels</label>
                        <input id="color-surface" type="color" value="#ffffff">
                    </div>
                </div>
                <div class="form-actions">
                    <button class="button" type="submit" data-i18n="save_options">Save options</button>
                    <button class="button secondary" id="reset-colors" type="button" data-i18n="reset_colors">Reset colors</button>
                    <button class="button secondary" id="clear-profile" type="button" data-i18n="clear_name">Clear saved name</button>
                </div>
                <p id="options-status" class="muted" role="status" aria-live="polite"></p>
            </form>
        </section>
    </main>
    """
    return render_page(template, "Options")


@app.route("/admin")
def admin_panel():
    if not user_has_role("admin"):
        csrf_token = ensure_admin_csrf_token()
        template = """
        <main class="page">
            <section class="panel" style="max-width:520px;margin:auto">
                <h1>🔐 Admin panel</h1>
                <p class="muted">Sign in with an admin or owner account to open the admin panel.</p>
                <a class="button" href="{{ url_for('login', next='/admin') }}">Sign in</a>
            </section>
        </main>
        """
        return render_page(template, "Admin sign in", csrf_token=csrf_token)

    quizzes = load_quizzes()
    admin_groups = load_groups()
    csrf_token = ensure_admin_csrf_token()
    users = load_users()
    owner_mode = user_has_role("owner")
    leaderboard_entries = load_leaderboard()
    admin_notice = session.pop("admin_notice", "")
    change_log_entries = sorted(
        load_change_log_entries(),
        key=lambda entry: entry["created_at"],
        reverse=True,
    )
    player_stats = {}
    for account in users:
        account_entries = [
            entry
            for entry in leaderboard_entries
            if entry.get("user_id") == account["id"]
            or (
                not entry.get("user_id")
                and isinstance(entry.get("player_name"), str)
                and entry.get("player_name", "").casefold()
                == account.get("username", "").casefold()
            )
        ]
        total_questions = sum(entry.get("total_questions", 0) for entry in account_entries)
        total_correct = sum(entry.get("score", 0) for entry in account_entries)
        player_stats[account["id"]] = {
            "quiz_count": len(account_entries),
            "perfect_count": sum(
                entry.get("score") == entry.get("total_questions")
                for entry in account_entries
            ),
            "average_percent": (
                round(total_correct / total_questions * 100)
                if total_questions else 0
            ),
            "recent_quiz": (
                account_entries[-1].get("quiz_title", "Quiz")
                if account_entries else "No quizzes completed yet"
            ),
        }
    achievement_players = {}
    for entry in leaderboard_entries:
        player_name = entry.get("player_name", "")
        if not isinstance(player_name, str) or not player_name.strip():
            continue
        player_key = player_name.casefold()
        player = achievement_players.setdefault(
            player_key, {"name": player_name, "achievements": {}}
        )
        for achievement in entry.get("achievements", []):
            key = achievement.get("key")
            if key in ACHIEVEMENTS and key not in removed_achievement_keys(player_name):
                player["achievements"][key] = ACHIEVEMENTS[key][0]
    achievement_players = [
        {
            "name": player["name"],
            "achievements": [
                {"key": key, "title": title}
                for key, title in sorted(player["achievements"].items())
            ],
        }
        for player in achievement_players.values()
        if player["achievements"]
    ]
    template = """
    <main class="page">
        <section class="panel">
            <div class="section-heading">
                <div>
                    <h1>Admin panel</h1>
                    <p class="muted">Manage shared quizzes, chat messages and leaderboard data.</p>
                    {% if admin_notice %}<p class="muted" role="status">{{ admin_notice }}</p>{% endif %}
                </div>
                <form method="POST" action="{{ url_for('logout') }}">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                    <button class="button secondary" type="submit">Sign out</button>
                </form>
            </div>
            <div class="quiz-grid">
                <article class="achievement-card">
                    <h3>{{ quizzes|length }} quizzes</h3>
                    <p>Shared with everyone using this Quiz Maker server.</p>
                </article>
                <article class="achievement-card">
                    <h3>{{ online_count }} online now</h3>
                    <p>Visitors active in the last {{ online_timeout }} seconds.</p>
                </article>
                <article class="achievement-card">
                    <h3>{{ leaderboard_count }} leaderboard scores</h3>
                    <p>Saved quiz results.</p>
                </article>
                <article class="achievement-card">
                    <h3>{{ chat_count }} chat messages</h3>
                    <p>Messages saved on this server.</p>
                </article>
            </div>
            <section class="panel" style="margin-top:24px">
                <h2>Phone app icons</h2>
                <p class="muted">Choose built-in icons for the app logo and phone navigation. Changes apply to everyone using this server.</p>
                <form method="POST" action="{{ url_for('admin_update_site_icons') }}">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                    <label for="brand-icon">App logo</label>
                    <select id="brand-icon" name="brand_icon">
                        {% for icon in icon_choices %}
                        <option value="{{ icon }}" {% if site_ui.brand_icon == icon %}selected{% endif %}>{{ icon }}</option>
                        {% endfor %}
                    </select>
                    <div class="customization-grid">
                        {% for key, label in phone_icon_labels.items() %}
                        <div>
                            <label for="phone-icon-{{ key }}">{{ label }}</label>
                            <select id="phone-icon-{{ key }}" name="icon_{{ key }}">
                                {% for icon in icon_choices %}
                                <option value="{{ icon }}" {% if site_ui.icons[key] == icon %}selected{% endif %}>{{ icon }}</option>
                                {% endfor %}
                            </select>
                        </div>
                        {% endfor %}
                    </div>
                    <button class="button" type="submit">Save app icons</button>
                </form>
            </section>
            <section class="panel" style="margin-top:24px">
                <h2>Quiz size limits</h2>
                <p class="muted">Set the maximum number of questions per quiz and answers per question. Existing larger quizzes can still be edited without adding more than their current size.</p>
                <form method="POST" action="{{ url_for('admin_update_quiz_limits') }}">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                    <label for="max-questions">Maximum questions per quiz (1–{{ max_question_limit }})</label>
                    <input id="max-questions" name="max_questions" type="number"
                           min="1" max="{{ max_question_limit }}" value="{{ quiz_limits.max_questions }}" required>
                    <label for="max-answers">Maximum answers per question (2–{{ max_answer_limit }})</label>
                    <input id="max-answers" name="max_answers" type="number"
                           min="2" max="{{ max_answer_limit }}" value="{{ quiz_limits.max_answers }}" required>
                    <button class="button" type="submit">Save quiz limits</button>
                </form>
            </section>
            <section class="panel" id="change-log-management" style="margin-top:24px">
                <h2>Change log</h2>
                <p class="muted">Add an update to the public Change Log. Entries are saved in change_log.json.</p>
                <form method="POST" action="{{ url_for('admin_add_change_log_entry') }}">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                    <label for="change-log-date">Date</label>
                    <input id="change-log-date" name="date" type="date" value="{{ today }}" required>
                    <label for="change-log-title">Title</label>
                    <input id="change-log-title" name="title" type="text" maxlength="100" required>
                    <label for="change-log-details">Details</label>
                    <textarea id="change-log-details" name="details" maxlength="2000"
                              rows="5" required></textarea>
                    <button class="button" type="submit">Add change</button>
                </form>
                {% if change_log_entries %}
                <h3>Published updates</h3>
                {% for entry in change_log_entries %}
                <article class="achievement-card">
                    <p class="tag">{{ entry.date }}</p>
                    <h4>{{ entry.title }}</h4>
                    <form method="POST" action="{{ url_for('admin_delete_change_log_entry', entry_id=entry.id) }}"
                          onsubmit="return confirm('Remove this change log entry?');">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                        <button class="danger-button" type="submit">Remove entry</button>
                    </form>
                </article>
                {% endfor %}
                {% endif %}
            </section>
            <section class="panel" style="margin-top:24px">
                <h2>Announcement</h2>
                <p class="muted">Send a message to players online now. It appears for 30 seconds; offline players will not receive it later.</p>
                <form method="POST" action="{{ url_for('admin_send_announcement') }}">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                    <label for="announcement-message">Message</label>
                    <textarea id="announcement-message" name="message" maxlength="300"
                              rows="3" required></textarea>
                    <button class="button" type="submit">Send announcement</button>
                </form>
            </section>
            <h2>Manage quizzes</h2>
            <div id="manage-quizzes"></div>
            {% if quizzes %}
            <div class="quiz-grid">
                {% for quiz in quizzes %}
                <article class="achievement-card">
                    <span class="quiz-icon" aria-hidden="true">{{ quiz.get('icon', '📚') }}</span>
                    <h3>{{ quiz.title }}</h3>
                    <p>{{ quiz.questions|length }} questions · {{ quiz.slug }}</p>
                    <form class="admin-icon-form" method="POST"
                          action="{{ url_for('admin_update_quiz_icon', slug=quiz.slug) }}">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                        <label for="quiz-icon-{{ quiz.slug }}">Quiz icon</label>
                        <select id="quiz-icon-{{ quiz.slug }}" name="icon">
                            {% for icon in icon_choices %}
                            <option value="{{ icon }}" {% if quiz.get('icon', '📚') == icon %}selected{% endif %}>{{ icon }}</option>
                            {% endfor %}
                        </select>
                        <button class="button secondary" type="submit">Save icon</button>
                    </form>
                    <div class="admin-actions">
                        <a class="button secondary" href="{{ url_for('play_quiz', slug=quiz.slug) }}">Open</a>
                        <a class="button secondary" href="{{ url_for('edit_quiz_page', slug=quiz.slug) }}">Edit</a>
                        <form method="POST" action="{{ url_for('delete_quiz', slug=quiz.slug) }}"
                              onsubmit="return confirm('Remove this quiz permanently? Active rooms using it will also be closed.');">
                            <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                            <button class="danger-button" type="submit">Remove quiz</button>
                        </form>
                    </div>
                </article>
                {% endfor %}
            </div>
            {% else %}
            <p class="empty-state">No quizzes have been created yet.</p>
            {% endif %}
            <h2>Manage groups</h2>
            {% if groups %}
            <div class="quiz-grid">
                {% for group in groups %}
                <article class="achievement-card">
                    <h3>{{ group.name }}</h3>
                    <p>{{ group.group_path }} · {{ group.quiz_count }} quizzes. Deleting a group moves its quizzes and direct subgroups to its parent.</p>
                    <form method="POST" action="{{ url_for('admin_delete_group', slug=group.slug) }}"
                          onsubmit="return confirm('Delete this group? Its quizzes and subgroups will move to its parent.');">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                        <button class="danger-button" type="submit">Delete group</button>
                    </form>
                </article>
                {% endfor %}
            </div>
            {% else %}
            <p class="empty-state">No groups have been created yet.</p>
            {% endif %}
            <h2>Remove an achievement</h2>
            <p class="muted">Removal is saved and prevents the achievement from being awarded again to that player.</p>
            {% if achievement_players %}
            {% for player in achievement_players %}
            <article class="achievement-card">
                <h3>{{ player.name }}</h3>
                {% for achievement in player.achievements %}
                <form method="POST" action="{{ url_for('admin_remove_achievement') }}" class="admin-actions">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                    <input type="hidden" name="player_name" value="{{ player.name }}">
                    <input type="hidden" name="achievement_key" value="{{ achievement.key }}">
                    <span>{{ achievement.title }}</span>
                    <button class="danger-button" type="submit">Remove</button>
                </form>
                {% endfor %}
            </article>
            {% endfor %}
            {% else %}
            <p class="empty-state">No saved achievements to remove.</p>
            {% endif %}
            <h2>Achievement testing</h2>
            <p class="muted">Create or refresh one clearly marked test score with every achievement. Repeated clicks replace the previous test profile.</p>
            <form method="POST" action="{{ url_for('admin_create_test_profile') }}">
                <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                <label for="test-profile-name">Test profile name</label>
                <input id="test-profile-name" name="player_name" type="text" maxlength="40"
                       value="Admin Test" required>
                <div class="form-actions">
                    <button class="button" type="submit">Create/refresh achievement test profile</button>
                </div>
            </form>
            <h2>Data management</h2>
            {% if owner_mode %}
            <section class="panel" style="margin-top:16px">
                <h3>Nuke quiz data</h3>
                <p class="muted">Creates a timestamped backup in {{ backup_directory }} first, then clears quizzes, groups, Multiplayer rooms, and both leaderboards. Accounts, coins, chat, and settings are kept.</p>
                <form method="POST" action="{{ url_for('admin_nuke_quiz_data') }}"
                      onsubmit="return confirm('This will clear quiz content and both leaderboards after creating a backup. Continue?');">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                    <label><input type="checkbox" name="confirm_nuke" value="yes" required>
                        I understand this clears quizzes, groups, rooms, and scores</label>
                    <button class="danger-button" type="submit">Nuke quiz data</button>
                </form>
            </section>
            {% endif %}
            <div class="admin-actions">
                <form method="POST" action="{{ url_for('admin_clear_leaderboard') }}"
                      onsubmit="return confirm('Delete all leaderboard scores?');">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                    <button class="danger-button" type="submit">Clear leaderboard</button>
                </form>
                <form method="POST" action="{{ url_for('admin_clear_chat') }}"
                      onsubmit="return confirm('Delete all chat messages?');">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                    <button class="danger-button" type="submit">Clear chat</button>
                </form>
            </div>
            <h2>Accounts and roles</h2>
            <p class="muted">Students play quizzes; Quiz Creators create quizzes; Group Managers create groups; Teachers create quizzes/groups and host games; Admins manage the panel; Owners have full control.</p>
            {% if owner_mode %}
            <form method="POST" action="{{ url_for('admin_create_user') }}" class="panel">
                <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                <label for="new-username">Username</label>
                <input id="new-username" name="username" type="text" minlength="3" maxlength="32"
                       pattern="[A-Za-z0-9_.-]+" required>
                <label for="new-password">Temporary password (at least 10 characters)</label>
                <input id="new-password" name="password" type="password" minlength="10" required>
                <label for="new-role">Role</label>
                <select id="new-role" name="role" required>
                    <option value="student">Student</option>
                    <option value="quiz_creator">Quiz Creator</option>
                    <option value="group_manager">Group Manager</option>
                    <option value="teacher">Teacher</option>
                    {% if owner_mode %}<option value="admin">Admin</option>{% endif %}
                </select>
                <div class="form-actions"><button class="button" type="submit">Create account</button></div>
            </form>
            {% endif %}
            {% if not owner_mode %}
            <p class="muted">Only the owner can create accounts or change account roles.</p>
            {% endif %}
            <div class="quiz-grid">
                {% for account in users %}
                <article class="achievement-card">
                    <h3>{{ account.username }} · {{ account.role }}</h3>
                    <div class="player-stat-grid">
                        <span>{{ player_stats[account.id].quiz_count }} quizzes</span>
                        <span>{{ player_stats[account.id].perfect_count }} perfect</span>
                        <span>{{ player_stats[account.id].average_percent }}% average</span>
                    </div>
                    <p class="muted">Last quiz: {{ player_stats[account.id].recent_quiz }}</p>
                    {% if account.banned %}
                    <p class="error">Banned: {{ account.banned.reason }}</p>
                    {% else %}
                    <p>Account is active.</p>
                    {% endif %}
                    {% if account.moderation_history %}
                    <p>Last moderation: {{ account.moderation_history[-1].action }} — {{ account.moderation_history[-1].reason }}</p>
                    {% endif %}
                    {% if account.role != 'owner' and owner_mode %}
                    <form method="POST" action="{{ url_for('admin_update_user', user_id=account.id) }}">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                        <label for="role-{{ account.id }}">Role</label>
                        <select id="role-{{ account.id }}" name="role">
                            <option value="student" {% if account.role == 'student' %}selected{% endif %}>Student</option>
                            <option value="quiz_creator" {% if account.role == 'quiz_creator' %}selected{% endif %}>Quiz Creator</option>
                            <option value="group_manager" {% if account.role == 'group_manager' %}selected{% endif %}>Group Manager</option>
                            <option value="teacher" {% if account.role == 'teacher' %}selected{% endif %}>Teacher</option>
                            <option value="admin" {% if account.role == 'admin' %}selected{% endif %}>Admin</option>
                        </select>
                        <label for="password-{{ account.id }}">Set new password (optional)</label>
                        <input id="password-{{ account.id }}" name="password" type="password" minlength="10">
                        <button class="button secondary" type="submit">Update account</button>
                    </form>
                    {% endif %}
                    {% if owner_mode and account.role != 'owner' %}
                    <form method="POST" action="{{ url_for('admin_moderate_user', user_id=account.id) }}">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                        <label for="moderation-{{ account.id }}">Moderation action</label>
                        <select id="moderation-{{ account.id }}" name="action">
                            <option value="kick">Kick out (end sessions)</option>
                            <option value="ban">Ban</option>
                            {% if account.banned %}<option value="unban">Unban</option>{% endif %}
                        </select>
                        <label for="reason-{{ account.id }}">Reason (required for kick/ban)</label>
                        <input id="reason-{{ account.id }}" name="reason" type="text" maxlength="240">
                        <button class="danger-button" type="submit">Apply moderation</button>
                    </form>
                    {% endif %}
                </article>
                {% endfor %}
            </div>
            <h2>Change your admin password</h2>
            <form method="POST" action="{{ url_for('change_admin_password') }}" class="panel">
                <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                <label for="current-admin-password">Current password</label>
                <input id="current-admin-password" name="current_password" type="password"
                       autocomplete="current-password" required>
                <label for="new-admin-password">New password (at least 10 characters)</label>
                <input id="new-admin-password" name="new_password" type="password"
                       minlength="10" autocomplete="new-password" required>
                <button class="button" type="submit">Change password</button>
            </form>
        </section>
    </main>
    """
    return render_page(
        template,
        "Admin panel",
        quizzes=quizzes,
        groups=[
            {
                **group,
                "quiz_count": sum(
                    quiz.get("group_id") == group["slug"] for quiz in quizzes
                ),
                "group_path": group_path(group, admin_groups),
            }
            for group in admin_groups
        ],
        online_count=get_online_count(),
        online_timeout=ONLINE_TIMEOUT_SECONDS,
        leaderboard_count=len(load_leaderboard()),
        chat_count=len(load_chat_messages()),
        csrf_token=csrf_token,
        users=users,
        owner_mode=owner_mode,
        achievement_players=achievement_players,
        player_stats=player_stats,
        icon_choices=ICON_CHOICES,
        phone_icon_labels=PHONE_ICON_LABELS,
        quiz_limits=load_quiz_limits(),
        max_question_limit=MAX_QUESTION_LIMIT,
        max_answer_limit=MAX_ANSWER_LIMIT,
        change_log_entries=change_log_entries,
        today=datetime.now(timezone.utc).date().isoformat(),
        backup_directory=str(BACKUP_DIRECTORY),
        admin_notice=admin_notice,
    )


@app.route("/admin/ui/icons", methods=["POST"])
def admin_update_site_icons():
    role_redirect = require_role("admin")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    brand_icon = request.form.get("brand_icon", "")
    icons = {
        key: request.form.get(f"icon_{key}", "")
        for key in PHONE_ICON_LABELS
    }
    if brand_icon not in ICON_CHOICES or any(
        icon not in ICON_CHOICES for icon in icons.values()
    ):
        abort(400, description="Choose one of the available icons for each app item.")
    save_site_ui({"brand_icon": brand_icon, "icons": icons})
    return redirect(url_for("admin_panel"))


@app.route("/admin/quiz-limits", methods=["POST"])
def admin_update_quiz_limits():
    role_redirect = require_role("admin")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    try:
        max_questions = int(request.form.get("max_questions", ""))
        max_answers = int(request.form.get("max_answers", ""))
    except ValueError:
        abort(400, description="Enter whole-number quiz limits.")
    if not 1 <= max_questions <= MAX_QUESTION_LIMIT:
        abort(
            400,
            description=f"Maximum questions must be between 1 and {MAX_QUESTION_LIMIT}.",
        )
    if not 2 <= max_answers <= MAX_ANSWER_LIMIT:
        abort(
            400,
            description=f"Maximum answers must be between 2 and {MAX_ANSWER_LIMIT}.",
        )
    save_quiz_limits(
        {"max_questions": max_questions, "max_answers": max_answers}
    )
    return redirect(url_for("admin_panel"))


@app.route("/admin/change-log", methods=["POST"])
def admin_add_change_log_entry():
    role_redirect = require_role("admin")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    entry_date = request.form.get("date", "").strip()
    title = request.form.get("title", "").strip()
    details = request.form.get("details", "").strip()
    try:
        datetime.strptime(entry_date, "%Y-%m-%d")
    except ValueError:
        abort(400, description="Choose a valid change log date.")
    if not title or len(title) > 100:
        abort(400, description="Change log titles must contain 1-100 characters.")
    if not details or len(details) > 2000:
        abort(400, description="Change log details must contain 1-2000 characters.")
    entries = load_change_log_entries()
    entries.append(
        {
            "id": secrets.token_hex(12),
            "date": entry_date,
            "title": title,
            "details": details,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    save_change_log_entries(entries)
    return redirect(url_for("admin_panel") + "#change-log-management")


@app.route("/admin/change-log/<entry_id>/delete", methods=["POST"])
def admin_delete_change_log_entry(entry_id):
    role_redirect = require_role("admin")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    entries = load_change_log_entries()
    remaining = [entry for entry in entries if entry["id"] != entry_id]
    if len(remaining) == len(entries):
        abort(404)
    save_change_log_entries(remaining)
    return redirect(url_for("admin_panel") + "#change-log-management")


@app.route("/admin/announcements", methods=["POST"])
def admin_send_announcement():
    role_redirect = require_role("admin")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    message = request.form.get("message", "").strip()
    if not message or len(message) > 300:
        abort(400, description="Announcement messages must contain 1-300 characters.")

    monotonic_now = time.monotonic()
    with CHAT_LOCK:
        expired_clients = [
            client_id
            for client_id, client in ONLINE_CLIENTS.items()
            if monotonic_now - client["last_seen"] > ONLINE_TIMEOUT_SECONDS
        ]
        for client_id in expired_clients:
            del ONLINE_CLIENTS[client_id]
        recipient_user_ids = sorted(
            {
                client.get("user_id")
                for client in ONLINE_CLIENTS.values()
                if isinstance(client.get("user_id"), str)
            }
        )
    if not recipient_user_ids:
        abort(400, description="No signed-in players are online to receive this announcement.")

    created_at = time.time()
    announcement = {
        "id": secrets.token_hex(12),
        "message": message,
        "created_at": created_at,
        "expires_at": created_at + 30,
        "recipient_user_ids": recipient_user_ids,
    }
    with ANNOUNCEMENT_LOCK:
        active = [
            item
            for item in load_announcements()
            if item["expires_at"] > created_at
        ]
        active.append(announcement)
        save_announcements(active[-100:])
    session["admin_notice"] = (
        f"Announcement sent to {len(recipient_user_ids)} online account(s) for 30 seconds."
    )
    return redirect(url_for("admin_panel"))


@app.route("/admin/nuke", methods=["POST"])
def admin_nuke_quiz_data():
    role_redirect = require_role("owner")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    if request.form.get("confirm_nuke") != "yes":
        abort(400, description="Confirm the Nuke action before continuing.")

    with Multiplayer_LOCK:
        backup_path = create_quiz_data_backup()
        for path in (
            QUIZZES_FILE,
            GROUPS_FILE,
            Multiplayer_ROOMS_FILE,
            LEADERBOARD_FILE,
            Multiplayer_LEADERBOARD_FILE,
        ):
            path.write_text("[]\n", encoding="utf-8")
    session["admin_notice"] = (
        "Quiz data and scores were cleared. Recovery backup: "
        f"{backup_path.relative_to(BACKUP_DIRECTORY.parent)}"
    )
    return redirect(url_for("admin_panel"))


@app.route("/admin/quizzes/<slug>/icon", methods=["POST"])
def admin_update_quiz_icon(slug):
    role_redirect = require_role("admin")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    icon = request.form.get("icon", "")
    if icon not in ICON_CHOICES:
        abort(400, description="Choose one of the available quiz icons.")
    quizzes = load_quizzes()
    quiz = next((item for item in quizzes if item.get("slug") == slug), None)
    if quiz is None:
        abort(404)
    quiz["icon"] = icon
    save_quizzes(quizzes)
    return redirect(url_for("admin_panel") + "#manage-quizzes")


@app.route("/login", methods=["GET", "POST"])
@app.route("/admin/login", methods=["GET", "POST"])
def login():
    owner_ready = ensure_owner_account()
    csrf_token = ensure_admin_csrf_token()
    error = ""
    notice = session.pop("auth_notice", "")
    next_page = request.values.get("next", "")
    if (
        not next_page.startswith("/")
        or next_page.startswith("//")
        or "\\" in next_page
    ):
        next_page = url_for("home")
    if request.method == "POST":
        if not valid_admin_csrf():
            abort(400, description="Invalid security token.")
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = next(
            (account for account in load_users()
             if account.get("username", "").casefold() == username.casefold()),
            None,
        )
        if user and verify_password(password, user.get("password_hash", "")):
            if user.get("banned"):
                error = f"This account is banned: {user['banned'].get('reason', 'No reason provided.')}"
            else:
                session.clear()
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["role"] = user["role"]
                session["session_version"] = user.get("session_version", 0)
                ensure_admin_csrf_token()
                return redirect(next_page)
        else:
            error = "Username or password is incorrect."
    template = """
    <main class="auth-page">
        <section class="auth-shell">
            <div class="auth-form-panel">
                <a class="brand" style="color:var(--app-primary, #5423a5)" href="{{ url_for('login') }}">🎯 Quiz Maker</a>
                <h1>Welcome back</h1>
                <p class="muted">Log in to continue to your quizzes.</p>
                {% if notice %}<p class="error" role="alert">{{ notice }}</p>{% endif %}
                {% if error %}<p class="error" role="alert">{{ error }}</p>{% endif %}
                {% if not owner_ready %}
                <p class="error">Owner setup needed: set QUIZ_OWNER_PASSWORD (at least 10 characters) and restart the server.</p>
                {% endif %}
                <form method="POST" action="{{ url_for('login') }}">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                    <input type="hidden" name="next" value="{{ next_page }}">
                    <label for="username">Username</label>
                    <input id="username" name="username" type="text" autocomplete="username" required autofocus>
                    <label for="password">Password</label>
                    <input id="password" name="password" type="password" autocomplete="current-password" required>
                    <a class="auth-forgot" href="{{ url_for('forgot_password_page') }}">Forgot password?</a>
                    <button class="button" type="submit">Log in</button>
                </form>
                <p class="muted">Accounts are created by the owner. <a href="{{ url_for('rules_page') }}">Read the rules</a>.</p>
            </div>
            <aside class="auth-side-panel">
                <p class="tag" style="color:#e6dcff">YOUR NEXT CHALLENGE STARTS HERE</p>
                <h2>Play. Learn. Level up.</h2>
                <p>Join live games, explore new quiz modes, and track your progress from one account.</p>
                <p>New here? Ask the owner to create your account.</p>
            </aside>
        </section>
    </main>
    """
    return render_page(
        template, "Log in", csrf_token=csrf_token, owner_ready=owner_ready,
        error=error, notice=notice, next_page=next_page,
    )


@app.route("/forgot-password")
def forgot_password_page():
    template = """
    <main class="auth-page">
        <section class="panel" style="max-width:580px;margin:auto;padding:clamp(28px,6vw,52px)">
            <span class="auth-brand-mark">🔑</span>
            <h1>Need a password reset?</h1>
            <p>Ask the Quiz Maker owner for your password reset link. This local app cannot email a reset link automatically.</p>
            <ol class="rules-list">
                <li>Contact the owner and ask them to provide a password reset link or reset your account.</li>
                <li>The owner can set a temporary password in Admin → Accounts and roles.</li>
                <li>Log in with the temporary password and ask the owner to provide it to you privately.</li>
            </ol>
            <a class="button" href="{{ url_for('login') }}">Back to log in</a>
        </section>
    </main>
    """
    return render_page(template, "Password help")


@app.route("/rules")
def rules_page():
    template = """
    <main class="page">
        <section class="panel">
            <h1>Quiz Maker community rules</h1>
            <p class="muted">Keep the quizzes, chat, and live games safe and welcoming for everyone.</p>
            <ol class="rules-list">
                <li>Be respectful. No harassment, threats, hate, or sharing another person's private information.</li>
                <li>Use appropriate quiz questions, answers, and images. Only upload images you have permission to use.</li>
                <li>Do not spam chat, disrupt live games, or try to access another player's account.</li>
                <li>Keep your password private. Ask the owner for account or password help; there is no public sign-up or automatic email reset.</li>
                <li>Follow the host's directions in Multiplayer rooms and do not share room codes outside the intended group.</li>
                <li>The owner may remove content, end sessions, or suspend accounts when needed to enforce these rules.</li>
            </ol>
            <a class="button" href="{{ url_for('login') }}">Back to log in</a>
        </section>
    </main>
    """
    return render_page(template, "Rules")


@app.route("/change-log")
def change_log_page():
    entries = sorted(
        load_change_log_entries(),
        key=lambda entry: entry["created_at"],
        reverse=True,
    )
    template = """
    <main class="page">
        <section class="panel">
            <h1 data-i18n="change_log_title">Change Log</h1>
            <p class="muted" data-i18n="change_log_intro">See what is new in Quiz Maker.</p>
            {% for entry in entries %}
            <article class="achievement-card">
                <p class="tag">{{ entry.date }}</p>
                <h2>{{ entry.title }}</h2>
                <p style="white-space:pre-line">{{ entry.details }}</p>
            </article>
            {% else %}
            <p class="empty-state" data-i18n="change_log_empty">No changes have been announced yet.</p>
            {% endfor %}
        </section>
    </main>
    """
    return render_page(template, "Change Log", entries=entries)


@app.route("/logout", methods=["POST"])
def logout():
    if not current_user():
        return redirect(url_for("login"))
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    session.clear()
    return redirect(url_for("home"))


@app.route("/admin/users", methods=["POST"])
def admin_create_user():
    role_redirect = require_role("owner")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    role = request.form.get("role", "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username):
        abort(400, description="Usernames must be 3-32 letters, numbers, dots, _ or -.")
    if len(password) < 10:
        abort(400, description="Passwords must contain at least 10 characters.")
    if role not in {"student", "quiz_creator", "group_manager", "teacher", "admin"}:
        abort(400, description="Choose a valid account role.")
    if role == "admin" and not user_has_role("owner"):
        abort(403)
    users = load_users()
    if any(user.get("username", "").casefold() == username.casefold() for user in users):
        abort(409, description="That username is already in use.")
    users.append(
        {
            "id": secrets.token_hex(16),
            "username": username,
            "password_hash": hash_password(password),
            "role": role,
            "session_version": 0,
            "banned": None,
            "moderation_history": [],
        }
    )
    save_users(users)
    return redirect(url_for("admin_panel"))


@app.route("/admin/password", methods=["POST"])
def change_admin_password():
    role_redirect = require_role("admin")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    if len(new_password) < 10:
        abort(400, description="Passwords must contain at least 10 characters.")
    users = load_users()
    user = next((account for account in users if account.get("id") == session["user_id"]), None)
    if user is None or not verify_password(current_password, user.get("password_hash", "")):
        abort(400, description="The current password is incorrect.")
    user["password_hash"] = hash_password(new_password)
    user["session_version"] = user.get("session_version", 0) + 1
    session["session_version"] = user["session_version"]
    save_users(users)
    return redirect(url_for("admin_panel"))


@app.route("/admin/users/<user_id>/update", methods=["POST"])
def admin_update_user(user_id):
    role_redirect = require_role("owner")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    role = request.form.get("role", "")
    password = request.form.get("password", "")
    if role not in {"student", "quiz_creator", "group_manager", "teacher", "admin"}:
        abort(400, description="Choose a valid role.")
    users = load_users()
    user = next((account for account in users if account.get("id") == user_id), None)
    if user is None:
        abort(404)
    if user.get("role") == "owner":
        abort(403)
    if password and len(password) < 10:
        abort(400, description="Passwords must contain at least 10 characters.")
    user["role"] = role
    if password:
        user["password_hash"] = hash_password(password)
    user["session_version"] = user.get("session_version", 0) + 1
    save_users(users)
    return redirect(url_for("admin_panel"))


@app.route("/admin/users/<user_id>/moderate", methods=["POST"])
def admin_moderate_user(user_id):
    role_redirect = require_role("owner")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    action = request.form.get("action", "")
    reason = request.form.get("reason", "").strip()
    if action not in {"kick", "ban", "unban"}:
        abort(400, description="Choose a valid moderation action.")
    if action in {"kick", "ban"} and (not reason or len(reason) > 240):
        abort(400, description="Enter a reason of 1-240 characters.")
    users = load_users()
    user = next((account for account in users if account.get("id") == user_id), None)
    if user is None:
        abort(404)
    if user.get("role") == "owner":
        abort(403, description="An owner account cannot be moderated.")
    user.setdefault("moderation_history", []).append(
        {
            "action": action,
            "reason": reason or "Ban removed by owner.",
            "by": session.get("username", "owner"),
            "at": datetime.now(timezone.utc).isoformat(),
        }
    )
    if action == "ban":
        user["banned"] = {
            "reason": reason,
            "by": session.get("username", "owner"),
            "at": datetime.now(timezone.utc).isoformat(),
        }
    elif action == "unban":
        user["banned"] = None
    user["session_version"] = user.get("session_version", 0) + 1
    if action in {"kick", "ban"}:
        user["moderation_notice"] = {
            "action": action,
            "reason": reason,
            "version": user["session_version"],
        }
    save_users(users)
    if action in {"kick", "ban"}:
        with Multiplayer_LOCK:
            rooms = load_Multiplayer_rooms()
            changed = False
            for room in rooms:
                if room.get("status") != "completed" and user_id in room.get("players", {}):
                    del room["players"][user_id]
                    changed = True
            if changed:
                save_Multiplayer_rooms(rooms)
    return redirect(url_for("admin_panel"))


@app.route("/admin/leaderboard/clear", methods=["POST"])
def admin_clear_leaderboard():
    if not user_has_role("admin"):
        abort(403)
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    save_leaderboard([])
    return redirect(url_for("admin_panel"))


@app.route("/admin/achievements/remove", methods=["POST"])
def admin_remove_achievement():
    role_redirect = require_role("admin")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    player_name = request.form.get("player_name", "").strip()
    achievement_key = request.form.get("achievement_key", "")
    if not player_name or len(player_name) > 40 or achievement_key not in ACHIEVEMENTS:
        abort(400, description="Choose a valid player and achievement.")

    removals = load_achievement_removals()
    if not any(
        removal.get("player_name", "").casefold() == player_name.casefold()
        and removal.get("achievement_key") == achievement_key
        for removal in removals
    ):
        removals.append(
            {"player_name": player_name, "achievement_key": achievement_key}
        )
        save_achievement_removals(removals)

    entries = load_leaderboard()
    for entry in entries:
        if entry.get("player_name", "").casefold() == player_name.casefold():
            entry["achievements"] = [
                achievement
                for achievement in entry.get("achievements", [])
                if achievement.get("key") != achievement_key
            ]
    save_leaderboard(entries)
    return redirect(url_for("admin_panel"))


@app.route("/admin/leaderboard/test-profile", methods=["POST"])
def admin_create_test_profile():
    if not user_has_role("admin"):
        abort(403)
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")

    player_name = request.form.get("player_name", "").strip()
    if not player_name or len(player_name) > 40:
        abort(400, description="Enter a test profile name between 1 and 40 characters.")

    leaderboard_entries = [
        entry for entry in load_leaderboard()
        if entry.get("is_test_profile") is not True
    ]
    leaderboard_entries.append(
        {
            "player_name": player_name,
            "quiz_slug": "admin-test-profile",
            "quiz_title": "Achievement Test Profile",
            "score": 1,
            "total_questions": 1,
            "elapsed_seconds": 0,
            "achievements": [
                {"key": key, "title": title}
                for key, (title, _) in ACHIEVEMENTS.items()
            ],
            "is_test_profile": True,
        }
    )
    save_leaderboard(leaderboard_entries)
    return redirect(url_for("leaderboard"))


@app.route("/admin/groups/<slug>/delete", methods=["POST"])
def admin_delete_group(slug):
    if not user_has_role("admin"):
        abort(403)
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")

    groups = load_groups()
    group = next((item for item in groups if item.get("slug") == slug), None)
    if group is None:
        abort(404)
    parent_slug = group_parent_slug(group, groups)
    remaining_groups = [group for group in groups if group["slug"] != slug]
    for child in remaining_groups:
        if child.get("parent_slug") == slug:
            if parent_slug:
                child["parent_slug"] = parent_slug
            else:
                child.pop("parent_slug", None)

    quizzes = load_quizzes()
    for quiz in quizzes:
        if quiz.get("group_id") == slug:
            quiz["group_id"] = parent_slug
    save_quizzes(quizzes)
    save_groups(remaining_groups)
    return redirect(url_for("admin_panel"))


@app.route("/admin/chat/clear", methods=["POST"])
def admin_clear_chat():
    if not user_has_role("admin"):
        abort(403)
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    with CHAT_LOCK:
        save_chat_messages([])
    return redirect(url_for("admin_panel"))


@app.route("/Multiplayer", methods=["GET"])
def Multiplayer_page():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    quizzes = load_quizzes()
    groups = [
        {
            **group,
            "quizzes": [
                quiz for quiz in quizzes
                if quiz.get("Multiplayer_group_id", "") in {"", group["id"]}
            ],
        }
        for group in load_Multiplayer_groups()
    ]
    rooms = [
        room for room in load_Multiplayer_rooms()
        if room.get("status") != "completed"
    ]
    template = """
    <main class="page">
        <section class="hero">
            <h1>🎮 Multiplayer Multiplayer</h1>
            <p>Join a timed live quiz with a room code, or host one for your group.</p>
            <a class="button secondary" href="#join-game">Join a game</a>
        </section>
        {% if session.get('role') in ['admin', 'owner'] %}
        <section class="panel room-controls">
            <h2>Create a Multiplayer group</h2>
            <p class="muted">Only admins and the owner can create Multiplayer groups.</p>
            <form method="POST" action="{{ url_for('create_Multiplayer_group') }}">
                <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                <label for="Multiplayer-group-name">Group name</label>
                <input id="Multiplayer-group-name" name="name" type="text" maxlength="60" required>
                <button class="button" type="submit">Create Multiplayer group</button>
            </form>
        </section>
        {% endif %}
        <section class="panel room-controls" id="join-game">
            <h2>Join a game</h2>
            <form method="GET" action="{{ url_for('Multiplayer_room') }}">
                <label for="room-code">Room code</label>
                <input id="room-code" name="code" type="text" minlength="6" maxlength="6"
                           pattern="[A-Za-z0-9]{6}" required placeholder="6-character code">
                <button class="button" type="submit">Open room</button>
            </form>
        </section>
        <section class="panel room-controls">
            <h2>Multiplayer groups</h2>
            {% if groups %}
            <div class="quiz-grid">
                {% for group in groups %}
                <article class="achievement-card">
                    <h3>{{ group.name }}</h3>
                    <p>Created by {{ group.created_by }}</p>
                    {% if can_host and group.quizzes %}
                    <form method="POST" action="{{ url_for('create_Multiplayer_room') }}">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                        <input type="hidden" name="group_id" value="{{ group.id }}">
                        <label for="quiz-{{ group.id }}">Quiz</label>
                        <select id="quiz-{{ group.id }}" name="quiz_slug" required>
                            {% for quiz in group.quizzes %}
                            <option value="{{ quiz.slug }}">{{ quiz.title }}</option>
                            {% endfor %}
                        </select>
                        <label for="timer-{{ group.id }}">Seconds per question</label>
                        <input id="timer-{{ group.id }}" name="timer_seconds" type="number"
                               min="5" max="300" value="20" required>
                        <button class="button" type="submit">Create live room</button>
                    </form>
                    {% elif can_host %}
                    <p>Create a quiz and assign it to this group, or create an ungrouped quiz, before starting a live room.</p>
                    {% endif %}
                    {% if session.get('role') in ['admin', 'owner'] %}
                    <form method="POST" action="{{ url_for('delete_Multiplayer_group', group_id=group.id) }}"
                          onsubmit="return confirm('Delete this Multiplayer group?');">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                        <button class="danger-button" type="submit">Delete group</button>
                    </form>
                    {% endif %}
                </article>
                {% endfor %}
            </div>
            {% else %}
            <p class="empty-state">No Multiplayer groups have been created yet.</p>
            {% endif %}
        </section>
        <section class="panel room-controls">
            <h2>Open rooms</h2>
            {% if rooms %}
            <div class="quiz-grid">
                {% for room in rooms %}
                <article class="achievement-card">
                    <h3>{{ room.quiz_title }}</h3>
                    <p>{{ room.status|title }} · code <strong>{{ room.code }}</strong></p>
                    <a class="button secondary" href="{{ url_for('Multiplayer_room', code=room.code) }}">Open room</a>
                </article>
                {% endfor %}
            </div>
            {% else %}
            <p class="empty-state">No live rooms right now.</p>
            {% endif %}
        </section>
    </main>
    """
    return render_page(
        template, "Multiplayer", groups=groups, quizzes=quizzes, rooms=rooms,
        can_host=user_has_role("teacher"), csrf_token=ensure_admin_csrf_token(),
    )


@app.route("/join-game")
def join_game_page():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    return redirect(url_for("Multiplayer_page", _anchor="join-game"))


@app.route("/Multiplayer/groups/create", methods=["POST"])
def create_Multiplayer_group():
    role_redirect = require_role("admin")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    name = request.form.get("name", "").strip()
    if not name or len(name) > 60:
        abort(400, description="Group names must be between 1 and 60 characters.")
    groups = load_Multiplayer_groups()
    if any(group.get("name", "").casefold() == name.casefold() for group in groups):
        abort(409, description="A Multiplayer group with that name already exists.")
    groups.append(
        {
            "id": secrets.token_hex(8),
            "name": name,
            "created_by": session.get("username", ""),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    save_Multiplayer_groups(groups)
    return redirect(url_for("Multiplayer_page"))


@app.route("/Multiplayer/groups/<group_id>/delete", methods=["POST"])
def delete_Multiplayer_group(group_id):
    role_redirect = require_role("admin")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    groups = load_Multiplayer_groups()
    remaining = [group for group in groups if group.get("id") != group_id]
    if len(remaining) == len(groups):
        abort(404)
    quizzes = load_quizzes()
    for quiz in quizzes:
        if quiz.get("Multiplayer_group_id") == group_id:
            quiz["Multiplayer_group_id"] = ""
    save_quizzes(quizzes)
    save_Multiplayer_groups(remaining)
    return redirect(url_for("Multiplayer_page"))


@app.route("/Multiplayer/rooms/create", methods=["POST"])
def create_Multiplayer_room():
    role_redirect = require_role("teacher")
    if role_redirect:
        return role_redirect
    if not valid_admin_csrf():
        abort(400, description="Invalid security token.")
    group_id = request.form.get("group_id", "")
    quiz_slug = request.form.get("quiz_slug", "")
    try:
        timer_seconds = int(request.form.get("timer_seconds", "20"))
    except ValueError:
        abort(400, description="The timer must be a whole number of seconds.")
    if not 5 <= timer_seconds <= 300:
        abort(400, description="The timer must be between 5 and 300 seconds.")
    group = next(
        (item for item in load_Multiplayer_groups() if item.get("id") == group_id),
        None,
    )
    quiz = next(
        (item for item in load_quizzes() if item.get("slug") == quiz_slug),
        None,
    )
    if group is None or quiz is None:
        abort(400, description="Choose an existing Multiplayer group and quiz.")
    if quiz.get("Multiplayer_group_id", "") not in {"", group_id}:
        abort(400, description="This quiz is assigned to a different Multiplayer group.")
    with Multiplayer_LOCK:
        rooms = load_Multiplayer_rooms()
        code = secrets.token_hex(3).upper()
        while find_room_by_code(rooms, code):
            code = secrets.token_hex(3).upper()
        room = {
            "id": secrets.token_hex(12),
            "code": code,
            "group_id": group_id,
            "quiz_slug": quiz_slug,
            "quiz_title": quiz["title"],
            "host_user_id": session["user_id"],
            "host_username": session.get("username", ""),
            "status": "lobby",
            "phase": "lobby",
            "question_index": 0,
            "timer_seconds": timer_seconds,
            "deadline": 0,
            "players": {
                session["user_id"]: {
                    "user_id": session["user_id"],
                    "username": session.get("username", ""),
                    "points": 0,
                    "correct": 0,
                    "answered_question": -1,
                    "joined_at": time.time(),
                }
            },
            "results_saved": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        rooms.append(room)
        save_Multiplayer_rooms(rooms)
    return redirect(url_for("Multiplayer_room", code=code))


@app.route("/Multiplayer/room/<code>")
@app.route("/Multiplayer/room")
def Multiplayer_room(code=None):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    code = code or request.args.get("code", "")
    rooms = load_Multiplayer_rooms()
    room = find_room_by_code(rooms, code)
    if room is None:
        abort(404)
    template = """
    <main class="page">
        <section class="panel game-panel">
            <h1><span id="room-icon" aria-hidden="true">📚</span> <span id="room-title">Live quiz</span></h1>
            <p class="muted">Room code</p>
            <p class="room-code">{{ room.code }}</p>
            <p id="room-status" class="muted" aria-live="polite">Connecting to room…</p>
            <div id="room-lobby" hidden>
                <form id="join-room-form">
                    <button class="button" type="submit">Join this quiz</button>
                </form>
            </div>
            <div id="room-game" hidden>
                <div id="live-question" hidden>
                <p id="room-timer" class="big-score"></p>
                <p id="room-question-counter" class="question-counter"></p>
                <h2 id="room-question" class="game-question"></h2>
                <img id="room-question-image" class="quiz-question-image" alt="Question">
                <div id="room-answers" class="game-answers"></div>
                </div>
                <div id="host-controls" class="room-controls" hidden>
                    <button class="button" id="timer-minus" type="button">−10 sec</button>
                    <label for="timer-set">Set timer (5-300 seconds)</label>
                    <input id="timer-set" type="number" min="5" max="300" value="20">
                    <button class="button secondary" id="timer-apply" type="button">Set time</button>
                    <button class="button" id="timer-plus" type="button">+10 sec</button>
                    <button class="button secondary" id="room-start" type="button">Start quiz</button>
                    <button class="button secondary" id="room-next" type="button" hidden>Next question</button>
                </div>
            </div>
            <section id="room-podium" class="room-players" hidden>
                <h2>🏆 Final podium</h2>
                <div id="podium-cards" class="podium"></div>
                <a class="button secondary" href="{{ url_for('Multiplayer_leaderboard') }}">Multiplayer leaderboard</a>
            </section>
            <section class="room-players">
                <h2>Players</h2>
                <ol id="room-players"></ol>
            </section>
            <p id="room-error" class="error" role="alert"></p>
        </section>
    </main>
    <script>
        const csrfToken = {{ csrf_token|tojson }};
        const endpoints = {
            state: {{ url_for('Multiplayer_room_state', code=room.code)|tojson }},
            join: {{ url_for('Multiplayer_room_join', code=room.code)|tojson }},
            start: {{ url_for('Multiplayer_room_start', code=room.code)|tojson }},
            answer: {{ url_for('Multiplayer_room_answer', code=room.code)|tojson }},
            timer: {{ url_for('Multiplayer_room_timer', code=room.code)|tojson }},
            advance: {{ url_for('Multiplayer_room_advance', code=room.code)|tojson }}
        };
        let selectedAnswer = false;
        let renderedQuestionKey = '';
        let roomRefreshInFlight = false;
        const errorElement = document.getElementById('room-error');
        async function sendAction(url, data = {}) {
            const response = await fetch(url, {
                method: 'POST',
                headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken},
                body: JSON.stringify(data)
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'The action failed.');
            return result;
        }
        function renderState(state) {
            document.getElementById('room-title').textContent = state.quiz_title;
            document.getElementById('room-icon').textContent = state.quiz_icon;
            document.getElementById('room-status').textContent =
                state.status === 'lobby' ? 'Waiting for the host to start.'
                : state.status === 'completed' ? 'Quiz complete!'
                : state.phase === 'results' ? 'Time is up — review answers.'
                : state.answered ? 'Answer received — waiting for the others.'
                : `Question ${state.question_index + 1} is live.`;
            const lobby = document.getElementById('room-lobby');
            const game = document.getElementById('room-game');
            lobby.hidden = state.status !== 'lobby' || state.joined;
            game.hidden = state.status === 'completed' ||
                (state.status === 'lobby' && !state.is_host);
            const hostControls = document.getElementById('host-controls');
            hostControls.hidden = !state.is_host || state.status === 'completed';
            document.getElementById('live-question').hidden =
                state.status !== 'running' || !state.joined;
            document.getElementById('room-start').hidden = state.status !== 'lobby';
            document.getElementById('timer-minus').hidden = state.phase !== 'question';
            document.getElementById('timer-plus').hidden = state.phase !== 'question';
            document.getElementById('timer-apply').hidden = state.phase !== 'question';
            document.getElementById('timer-set').hidden = state.phase !== 'question';
            document.getElementById('room-next').hidden = state.phase !== 'results';

            const answers = document.getElementById('room-answers');
            const questionKey = state.status === 'running' && state.question && state.joined
                ? `${state.question_index}:${state.phase}`
                : '';
            if (questionKey && state.question && state.joined) {
                document.getElementById('room-question-counter').textContent =
                    `Question ${state.question_index + 1} of ${state.question_count}`;
                document.getElementById('room-question').textContent = state.question.text;
                const questionImage = document.getElementById('room-question-image');
                questionImage.hidden = !state.question.image;
                if (state.question.image) questionImage.src = state.question.image;
                document.getElementById('room-timer').textContent =
                    state.phase === 'question' ? `${state.remaining_seconds}s` : 'Results';
                const timerInput = document.getElementById('timer-set');
                if (document.activeElement !== timerInput) {
                    timerInput.value = state.timer_seconds;
                }
                if (questionKey !== renderedQuestionKey) {
                    answers.replaceChildren();
                    state.question.answers.forEach((text, index) => {
                        const button = document.createElement('button');
                        button.className = 'answer-button room-answer';
                        button.type = 'button';
                        const answerImage = state.question.answer_images?.[index];
                        if (answerImage) {
                            const image = document.createElement('img');
                            image.src = answerImage;
                            image.alt = text || `Answer ${index + 1}`;
                            button.appendChild(image);
                        }
                        if (text) {
                            const answerText = document.createElement('span');
                            answerText.textContent = text;
                            button.appendChild(answerText);
                        }
                        button.addEventListener('click', async () => {
                            if (selectedAnswer || state.phase !== 'question') return;
                            selectedAnswer = true;
                            button.disabled = true;
                            try {
                                await sendAction(endpoints.answer, {answer_index: index});
                                await refreshRoom();
                            } catch (error) {
                                errorElement.textContent = error.message;
                                selectedAnswer = false;
                                button.disabled = false;
                            }
                        });
                        answers.appendChild(button);
                    });
                    renderedQuestionKey = questionKey;
                }
                Array.from(answers.children).forEach((button, index) => {
                    button.disabled = state.phase !== 'question' || !state.joined ||
                        state.answered || selectedAnswer;
                    button.classList.toggle(
                        'correct',
                        state.phase === 'results' &&
                            state.question.correct_indices.includes(index)
                    );
                });
                if (state.phase !== 'question') selectedAnswer = false;
            } else {
                answers.replaceChildren();
                renderedQuestionKey = '';
                selectedAnswer = false;
            }
            const playerList = document.getElementById('room-players');
            playerList.replaceChildren();
            state.players.forEach((player, index) => {
                const item = document.createElement('li');
                item.textContent = `${index + 1}. ${player.username} — ${player.points} points`;
                playerList.appendChild(item);
            });
            const podium = document.getElementById('room-podium');
            podium.hidden = state.status !== 'completed';
            if (state.status === 'completed') {
                const cards = document.getElementById('podium-cards');
                cards.replaceChildren();
                const medals = ['🥇', '🥈', '🥉'];
                state.players.slice(0, 3).forEach((player, index) => {
                    const card = document.createElement('article');
                    card.className = 'podium-card';
                    const medal = document.createElement('strong');
                    medal.textContent = `${medals[index]} ${player.username}`;
                    const points = document.createElement('span');
                    points.textContent = `${player.points} points`;
                    card.append(medal, points);
                    cards.appendChild(card);
                });
            }
        }
        async function refreshRoom() {
            if (roomRefreshInFlight) return;
            roomRefreshInFlight = true;
            try {
                const response = await fetch(endpoints.state);
                const state = await response.json();
                if (!response.ok) throw new Error(state.error || 'Could not load room.');
                renderState(state);
                errorElement.textContent = '';
            } catch (error) {
                errorElement.textContent = error.message;
            } finally {
                roomRefreshInFlight = false;
            }
        }
        document.getElementById('join-room-form').addEventListener('submit', async event => {
            event.preventDefault();
            try { await sendAction(endpoints.join); await refreshRoom(); }
            catch (error) { errorElement.textContent = error.message; }
        });
        document.getElementById('room-start').addEventListener('click', async () => {
            try { await sendAction(endpoints.start); await refreshRoom(); }
            catch (error) { errorElement.textContent = error.message; }
        });
        document.getElementById('room-next').addEventListener('click', async () => {
            try { await sendAction(endpoints.advance); await refreshRoom(); }
            catch (error) { errorElement.textContent = error.message; }
        });
        document.getElementById('timer-minus').addEventListener('click', () =>
            adjustTimer('subtract'));
        document.getElementById('timer-plus').addEventListener('click', () =>
            adjustTimer('add'));
        document.getElementById('timer-apply').addEventListener('click', () =>
            adjustTimer('set', Number(document.getElementById('timer-set').value)));
        async function adjustTimer(action, seconds) {
            try { await sendAction(endpoints.timer, {action, seconds}); await refreshRoom(); }
            catch (error) { errorElement.textContent = error.message; }
        }
        refreshRoom();
        window.setInterval(refreshRoom, 1000);
    </script>
    """
    return render_page(
        template, f"Live quiz {room['code']}", room=room,
        csrf_token=ensure_admin_csrf_token(),
    )


@app.route("/api/Multiplayer/rooms/<code>")
def Multiplayer_room_state(code):
    login_redirect = require_login()
    if login_redirect:
        return jsonify(error="Sign in to view this room."), 401
    with Multiplayer_LOCK:
        rooms = load_Multiplayer_rooms()
        room = find_room_by_code(rooms, code)
        if room is None:
            return jsonify(error="Room not found."), 404
        if room.get("status") == "running" and room.get("phase") == "question":
            if time.time() >= room.get("deadline", 0):
                room["phase"] = "results"
                save_Multiplayer_rooms(rooms)
        payload, status = room_status_payload(room, current_user())
    return jsonify(payload), status


@app.route("/api/Multiplayer/rooms/<code>/join", methods=["POST"])
def Multiplayer_room_join(code):
    user = current_user()
    if not user:
        return jsonify(error="Sign in to join this room."), 401
    if not valid_request_csrf():
        return jsonify(error="Invalid security token."), 400
    with Multiplayer_LOCK:
        rooms = load_Multiplayer_rooms()
        room = find_room_by_code(rooms, code)
        if room is None:
            return jsonify(error="Room not found."), 404
        if room.get("status") != "lobby":
            return jsonify(error="This quiz has already started."), 409
        players = room.setdefault("players", {})
        players.setdefault(
            user["id"],
            {
                "user_id": user["id"],
                "username": user["username"],
                "points": 0,
                "correct": 0,
                "answered_question": -1,
                "joined_at": time.time(),
            },
        )
        save_Multiplayer_rooms(rooms)
    return jsonify(success=True)


@app.route("/api/Multiplayer/rooms/<code>/start", methods=["POST"])
def Multiplayer_room_start(code):
    if not current_user():
        return jsonify(error="Sign in to host this room."), 401
    if not valid_request_csrf():
        return jsonify(error="Invalid security token."), 400
    with Multiplayer_LOCK:
        rooms = load_Multiplayer_rooms()
        room = find_room_by_code(rooms, code)
        if room is None:
            return jsonify(error="Room not found."), 404
        if not room_host_allowed(room):
            return jsonify(error="Only the room host or an admin can start the quiz."), 403
        if room.get("status") != "lobby":
            return jsonify(error="This room has already started."), 409
        room["status"] = "running"
        room["phase"] = "question"
        room["question_index"] = 0
        room["deadline"] = time.time() + room["timer_seconds"]
        save_Multiplayer_rooms(rooms)
    return jsonify(success=True)


@app.route("/api/Multiplayer/rooms/<code>/answer", methods=["POST"])
def Multiplayer_room_answer(code):
    user = current_user()
    if not user:
        return jsonify(error="Sign in to answer."), 401
    if not valid_request_csrf():
        return jsonify(error="Invalid security token."), 400
    payload = request.get_json(silent=True)
    answer_index = payload.get("answer_index") if isinstance(payload, dict) else None
    if isinstance(answer_index, bool) or not isinstance(answer_index, int):
        return jsonify(error="Select one answer."), 400
    with Multiplayer_LOCK:
        rooms = load_Multiplayer_rooms()
        room = find_room_by_code(rooms, code)
        if room is None:
            return jsonify(error="Room not found."), 404
        player = room.get("players", {}).get(user["id"])
        if player is None:
            return jsonify(error="Join the room before answering."), 403
        if room.get("status") != "running" or room.get("phase") != "question":
            return jsonify(error="This question is not accepting answers."), 409
        if time.time() >= room.get("deadline", 0):
            room["phase"] = "results"
            save_Multiplayer_rooms(rooms)
            return jsonify(error="Time is up."), 409
        quiz = next(
            (item for item in load_quizzes()
             if item.get("slug") == room["quiz_slug"]),
            None,
        )
        if quiz is None:
            return jsonify(error="The quiz for this room no longer exists."), 404
        question = quiz["questions"][room["question_index"]]
        if not 0 <= answer_index < len(question["answers"]):
            return jsonify(error="That answer is out of range."), 400
        if player.get("answered_question") == room["question_index"]:
            return jsonify(error="You already answered this question."), 409
        correct = answer_index in get_correct_indices(question)
        if correct:
            remaining = max(0, room["deadline"] - time.time())
            duration = room.get("timer_seconds", 20)
            player["points"] += max(1, int(1000 * remaining / duration))
            player["correct"] += 1
        player["answered_question"] = room["question_index"]
        save_Multiplayer_rooms(rooms)
    return jsonify(success=True, correct=correct)


@app.route("/api/Multiplayer/rooms/<code>/timer", methods=["POST"])
def Multiplayer_room_timer(code):
    if not current_user():
        return jsonify(error="Sign in to control the timer."), 401
    if not valid_request_csrf():
        return jsonify(error="Invalid security token."), 400
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Invalid timer control."), 400
    action = payload.get("action")
    seconds = payload.get("seconds")
    if action not in {"add", "subtract", "set"}:
        return jsonify(error="Choose add, subtract, or set."), 400
    if action == "set" and (
        isinstance(seconds, bool) or not isinstance(seconds, int)
        or not 5 <= seconds <= 300
    ):
        return jsonify(error="Set the timer between 5 and 300 seconds."), 400
    with Multiplayer_LOCK:
        rooms = load_Multiplayer_rooms()
        room = find_room_by_code(rooms, code)
        if room is None:
            return jsonify(error="Room not found."), 404
        if not room_host_allowed(room):
            return jsonify(error="Only the room host or an admin can change the timer."), 403
        if room.get("status") != "running" or room.get("phase") != "question":
            return jsonify(error="The timer can only be changed during a question."), 409
        now = time.time()
        if action == "set":
            room["timer_seconds"] = seconds
            room["deadline"] = now + seconds
        else:
            adjustment = 10 if action == "add" else -10
            room["timer_seconds"] = min(
                300, max(5, room.get("timer_seconds", 20) + adjustment)
            )
            room["deadline"] = min(
                now + 300, max(now, room["deadline"] + adjustment)
            )
            if room["deadline"] <= now:
                room["phase"] = "results"
        save_Multiplayer_rooms(rooms)
    return jsonify(success=True)


@app.route("/api/Multiplayer/rooms/<code>/advance", methods=["POST"])
def Multiplayer_room_advance(code):
    if not current_user():
        return jsonify(error="Sign in to advance this quiz."), 401
    if not valid_request_csrf():
        return jsonify(error="Invalid security token."), 400
    with Multiplayer_LOCK:
        rooms = load_Multiplayer_rooms()
        room = find_room_by_code(rooms, code)
        if room is None:
            return jsonify(error="Room not found."), 404
        if not room_host_allowed(room):
            return jsonify(error="Only the room host or an admin can advance the quiz."), 403
        if room.get("status") != "running" or room.get("phase") != "results":
            return jsonify(error="Wait for the timer to end before advancing."), 409
        quiz = next(
            (item for item in load_quizzes() if item.get("slug") == room["quiz_slug"]),
            None,
        )
        if quiz is None:
            return jsonify(error="The quiz for this room no longer exists."), 404
        if room["question_index"] + 1 >= len(quiz["questions"]):
            finish_Multiplayer_room(room)
        else:
            room["question_index"] += 1
            room["phase"] = "question"
            room["deadline"] = time.time() + room["timer_seconds"]
        save_Multiplayer_rooms(rooms)
    return jsonify(success=True)


@app.route("/Multiplayer-leaderboard")
def Multiplayer_leaderboard():
    entries = sorted(
        load_Multiplayer_leaderboard(),
        key=lambda entry: (-entry.get("points", 0), -entry.get("correct", 0)),
    )[:100]
    template = """
    <main class="page">
        <section class="panel">
            <h1>🏆 Multiplayer leaderboard</h1>
            <p class="muted">Results from completed live Multiplayer quizzes.</p>
            {% if entries %}
            <div class="table-wrap">
                <table class="leaderboard-table">
                    <thead><tr><th>Place</th><th>Player</th><th>Quiz</th><th>Group</th><th>Points</th><th>Correct</th></tr></thead>
                    <tbody>
                    {% for entry in entries %}
                    <tr>
                        <td>{% if loop.index == 1 %}🥇{% elif loop.index == 2 %}🥈{% elif loop.index == 3 %}🥉{% else %}{{ loop.index }}{% endif %}</td>
                        <td>{{ entry.username }}</td><td>{{ entry.quiz_title }}</td>
                        <td>{{ entry.group_name }}</td><td>{{ entry.points }}</td><td>{{ entry.correct }}</td>
                    </tr>
                    {% endfor %}
                    </tbody>
                </table>
            </div>
            {% else %}<p class="empty-state">No Multiplayer results yet.</p>{% endif %}
        </section>
    </main>
    """
    return render_page(template, "Multiplayer leaderboard", entries=entries)


@app.route("/create")
@app.route("/quiz/<slug>/edit", endpoint="edit_quiz_page")
def create_quiz_page(slug=None):
    role_redirect = require_quiz_creator()
    if role_redirect:
        return role_redirect
    editing_quiz = None
    if slug is not None:
        editing_quiz = next(
            (quiz for quiz in load_quizzes() if quiz.get("slug") == slug),
            None,
        )
        if editing_quiz is None:
            abort(404)
        if not can_edit_quiz(editing_quiz):
            abort(403)
    template = """
    <main class="page">
        <section class="panel">
            <h1>{{ 'Edit quiz' if editing_quiz else 'Create' }}</h1>
            <p class="muted">Add a title and questions, optionally choose a group, then save your quiz.</p>
            <form id="quiz-form">
                <label for="quiz-title">Quiz title</label>
                <input id="quiz-title" name="title" type="text" maxlength="80" required placeholder="For example: Space mysteries" value="{{ editing_quiz.title if editing_quiz else '' }}">
                <label for="quiz-icon">Quiz icon</label>
                <select id="quiz-icon" name="icon">
                    {% for icon in icon_choices %}
                    <option value="{{ icon }}" {% if (editing_quiz.get('icon', '📚') if editing_quiz else '📚') == icon %}selected{% endif %}>{{ icon }}</option>
                    {% endfor %}
                </select>
                <label for="quiz-description">Short description</label>
                <textarea id="quiz-description" name="description" maxlength="240" placeholder="What is this quiz about?">{{ editing_quiz.description if editing_quiz else '' }}</textarea>
                <label for="quiz-creator">Created by</label>
                <input id="quiz-creator" name="creator" type="text" maxlength="60"
                       value="{{ editing_quiz.creator if editing_quiz else 'Kamil Zapaśnik' }}" placeholder="Your name">
                <label for="quiz-group">Group</label>
                <select id="quiz-group" name="group_id">
                    <option value="">No group</option>
                    {% for group in groups %}
                    <option value="{{ group.slug }}" {% if editing_quiz and editing_quiz.group_id == group.slug %}selected{% endif %}>{{ group_paths[group.slug] }}</option>
                    {% endfor %}
                </select>
                <p class="muted">Need a new group? <a href="{{ url_for('groups_page') }}">Create one here</a>, then return to this form.</p>
                <label for="quiz-Multiplayer-group">Multiplayer group</label>
                <select id="quiz-Multiplayer-group" name="Multiplayer_group_id">
                    <option value="">Available in any Multiplayer group</option>
                    {% for group in Multiplayer_groups %}
                    <option value="{{ group.id }}" {% if editing_quiz and editing_quiz.get('Multiplayer_group_id', '') == group.id %}selected{% endif %}>{{ group.name }}</option>
                    {% endfor %}
                </select>
                {% if not Multiplayer_groups %}
                <p class="muted">No Multiplayer groups yet. An admin or owner can create one from Multiplayer.</p>
                {% endif %}
                <label for="quiz-mode">Quiz mode</label>
                <select id="quiz-mode" name="quiz_mode">
                    <option value="classic" {% if not editing_quiz or editing_quiz.get('mode', 'classic') == 'classic' %}selected{% endif %}>Classic — self-paced</option>
                    <option value="timed" {% if editing_quiz and editing_quiz.get('mode') == 'timed' %}selected{% endif %}>Timed — 20 seconds per question</option>
                    <option value="practice" {% if editing_quiz and editing_quiz.get('mode') == 'practice' %}selected{% endif %}>Practice — no leaderboard score</option>
                    <option value="maze" {% if editing_quiz and editing_quiz.get('mode') == 'maze' %}selected{% endif %}>Maze — navigate checkpoints and answer to escape</option>
                </select>
                <details class="quiz-customization">
                    <summary>Customize quiz appearance</summary>
                    <div class="customization-grid">
                        <div>
                            <label for="theme-primary">Main color</label>
                            <input id="theme-primary" type="color" value="{{ editing_quiz.get('theme', {}).get('primary_color', '#5423a5') if editing_quiz else '#5423a5' }}">
                        </div>
                        <div>
                            <label for="theme-accent">Button color</label>
                            <input id="theme-accent" type="color" value="{{ editing_quiz.get('theme', {}).get('accent_color', '#ffd447') if editing_quiz else '#ffd447' }}">
                        </div>
                        <div>
                            <label for="theme-background">Quiz background</label>
                            <input id="theme-background" type="color" value="{{ editing_quiz.get('theme', {}).get('background_color', '#ffffff') if editing_quiz else '#ffffff' }}">
                        </div>
                        <div>
                            <label for="theme-background-style">Background style</label>
                            <select id="theme-background-style">
                                <option value="solid" {% if not editing_quiz or editing_quiz.get('theme', {}).get('background_style', 'solid') == 'solid' %}selected{% endif %}>Solid color</option>
                                <option value="gradient" {% if editing_quiz and editing_quiz.get('theme', {}).get('background_style') == 'gradient' %}selected{% endif %}>Soft gradient</option>
                            </select>
                        </div>
                        <div>
                            <label for="theme-button-style">Answer button shape</label>
                            <select id="theme-button-style">
                                <option value="rounded" {% if not editing_quiz or editing_quiz.get('theme', {}).get('button_style', 'rounded') == 'rounded' %}selected{% endif %}>Rounded</option>
                                <option value="square" {% if editing_quiz and editing_quiz.get('theme', {}).get('button_style') == 'square' %}selected{% endif %}>Square</option>
                            </select>
                        </div>
                        <div>
                            <label for="theme-font-style">Quiz font</label>
                            <select id="theme-font-style">
                                <option value="system" {% if not editing_quiz or editing_quiz.get('theme', {}).get('font_style', 'system') == 'system' %}selected{% endif %}>System</option>
                                <option value="serif" {% if editing_quiz and editing_quiz.get('theme', {}).get('font_style') == 'serif' %}selected{% endif %}>Serif</option>
                                <option value="mono" {% if editing_quiz and editing_quiz.get('theme', {}).get('font_style') == 'mono' %}selected{% endif %}>Monospace</option>
                            </select>
                        </div>
                    </div>
                </details>
                <div id="questions-list"></div>
                <p class="muted">Add 2 to {{ quiz_limits.max_answers }} answers to each question. Maximum {{ quiz_limits.max_questions }} questions per quiz.</p>
                <p id="form-error" class="error" role="alert"></p>
                <div class="form-actions">
                    <button class="button secondary" type="button" id="add-question">＋ Add a question</button>
                    <button class="button" type="submit">{{ 'Save changes' if editing_quiz else 'Save quiz' }}</button>
                </div>
            </form>
        </section>
    </main>
    <script>
        const questionsList = document.getElementById('questions-list');
        const editingQuiz = {{ editing_quiz|tojson }};
        const quizLimits = {{ quiz_limits|tojson }};
        const maxQuestions = Math.max(
            quizLimits.max_questions,
            editingQuiz ? editingQuiz.questions.length : 0
        );
        const existingMaxAnswers = editingQuiz
            ? Math.max(0, ...editingQuiz.questions.map(question => (question.answers || []).length))
            : 0;
        const maxAnswers = Math.max(quizLimits.max_answers, existingMaxAnswers);
        let nextQuestionId = 0;

        function setImageFromFile(file, preview) {
            if (!file) return;
            if (!['image/png', 'image/jpeg', 'image/webp', 'image/gif'].includes(file.type)) {
                document.getElementById('form-error').textContent =
                    'Choose a PNG, JPEG, WebP, or GIF image.';
                return;
            }
            if (file.size > 800000) {
                document.getElementById('form-error').textContent =
                    'Images must be smaller than 800 KB.';
                return;
            }
            const reader = new FileReader();
            reader.addEventListener('load', () => {
                preview.src = reader.result;
                preview.dataset.imageData = reader.result;
                preview.hidden = false;
                document.getElementById('form-error').textContent = '';
            });
            reader.addEventListener('error', () => {
                document.getElementById('form-error').textContent = 'Could not read that image.';
            });
            reader.readAsDataURL(file);
        }

        function addImageControls(container, previewClass, initialImage = '') {
            const picker = document.createElement('input');
            picker.type = 'file';
            picker.accept = 'image/png,image/jpeg,image/webp,image/gif';
            picker.setAttribute('aria-label', 'Choose an image');
            const preview = document.createElement('img');
            preview.className = previewClass;
            preview.alt = 'Selected image preview';
            preview.hidden = !initialImage;
            if (initialImage) {
                preview.src = initialImage;
                preview.dataset.imageData = initialImage;
            }
            const clearButton = document.createElement('button');
            clearButton.type = 'button';
            clearButton.className = 'small-button';
            clearButton.textContent = 'Remove image';
            clearButton.addEventListener('click', () => {
                preview.removeAttribute('src');
                delete preview.dataset.imageData;
                preview.hidden = true;
                picker.value = '';
            });
            picker.addEventListener('change', () => setImageFromFile(picker.files[0], preview));
            container.append(picker, preview, clearButton);
            return {picker, preview, clearButton};
        }

        function addAnswer(questionCard, questionId, answerText = '', answerImage = '') {
            const answersContainer = questionCard.querySelector('.answers-list');
            if (answersContainer.children.length >= maxAnswers) return;
            const answerIndex = answersContainer.children.length;
            const row = document.createElement('div');
            row.className = 'answer-row';
            const checkbox = document.createElement('input');
            checkbox.type = 'checkbox';
            checkbox.name = `correct-${questionId}`;
            checkbox.value = answerIndex;
            const input = document.createElement('input');
            input.type = 'text';
            input.className = 'answer-input';
            input.maxLength = 100;
            input.placeholder = `Answer ${answerIndex + 1}`;
            input.value = answerText;
            const content = document.createElement('div');
            content.className = 'answer-content';
            content.appendChild(input);
            const imageControls = addImageControls(content, 'answer-image-preview', answerImage);
            const removeButton = document.createElement('button');
            removeButton.type = 'button';
            removeButton.className = 'small-button';
            removeButton.textContent = '×';
            removeButton.setAttribute('aria-label', 'Remove answer');
            removeButton.addEventListener('click', () => {
                if (answersContainer.children.length <= 2) return;
                row.remove();
                refreshAnswers(questionCard, questionId);
            });
            row.append(checkbox, content, removeButton);
            answersContainer.appendChild(row);
            return imageControls;
        }

        function refreshAnswers(questionCard, questionId) {
            const rows = questionCard.querySelectorAll('.answer-row');
            rows.forEach((row, index) => {
                const checkbox = row.querySelector('input[type="checkbox"]');
                checkbox.value = index;
                checkbox.name = `correct-${questionId}`;
                row.querySelector('.answer-input').placeholder = `Answer ${index + 1}`;
            });
            questionCard.querySelector('.add-answer').disabled = rows.length >= maxAnswers;
        }

        function addQuestion(questionData = {}) {
            const questionId = nextQuestionId++;
            const card = document.createElement('section');
            card.className = 'question-card';
            const heading = document.createElement('h3');
            heading.textContent = `Question ${questionsList.children.length + 1}`;
            const label = document.createElement('label');
            label.textContent = 'Question';
            const questionInput = document.createElement('input');
            questionInput.type = 'text';
            questionInput.className = 'question-text';
            questionInput.maxLength = 240;
            questionInput.required = true;
            questionInput.placeholder = 'Enter a question';
            questionInput.value = questionData.question || '';
            const questionImageLabel = document.createElement('label');
            questionImageLabel.textContent = 'Question image (choose a file or paste an image here)';
            const questionImageControls = addImageControls(card, 'question-image-preview', questionData.image || '');
            const answersHeading = document.createElement('label');
            answersHeading.textContent = 'Answers (check all that are correct)';
            const answers = document.createElement('div');
            answers.className = 'answers-list';
            const actions = document.createElement('div');
            actions.className = 'form-actions';
            const addAnswerButton = document.createElement('button');
            addAnswerButton.type = 'button';
            addAnswerButton.className = 'small-button add-answer';
            addAnswerButton.textContent = '＋ Add an answer';
            addAnswerButton.addEventListener('click', () => addAnswer(card, questionId));
            const deleteQuestionButton = document.createElement('button');
            deleteQuestionButton.type = 'button';
            deleteQuestionButton.className = 'small-button delete-question';
            deleteQuestionButton.textContent = 'Delete question';
            deleteQuestionButton.addEventListener('click', () => {
                if (questionsList.children.length <= 1) return;
                card.remove();
                renumberQuestions();
                document.getElementById('form-error').textContent = '';
            });
            actions.append(addAnswerButton, deleteQuestionButton);
            card.append(
                heading, label, questionInput, questionImageLabel,
                questionImageControls.picker, questionImageControls.preview,
                questionImageControls.clearButton,
                answersHeading, answers, actions
            );
            questionsList.appendChild(card);
            card.addEventListener('paste', event => {
                const image = Array.from(event.clipboardData?.items || [])
                    .find(item => item.type.startsWith('image/'));
                if (!image) return;
                const file = image.getAsFile();
                if (!file) return;
                event.preventDefault();
                const answerRow = event.target.closest('.answer-row');
                const targetPreview = answerRow
                    ? answerRow.querySelector('.answer-image-preview')
                    : questionImageControls.preview;
                setImageFromFile(file, targetPreview);
            });
            const answerImages = questionData.answer_images || [];
            const existingAnswers = questionData.answers || [];
            if (existingAnswers.length) {
                existingAnswers.forEach((text, index) => {
                    addAnswer(card, questionId, text, answerImages[index] || '');
                    const correctIndices = questionData.correct_indices
                        || [questionData.correct_index];
                    if (correctIndices.includes(index)) {
                        answers.children[index].querySelector('input[type="checkbox"]').checked = true;
                    }
                });
            } else {
                addAnswer(card, questionId);
                addAnswer(card, questionId);
            }
            renumberQuestions();
        }

        function renumberQuestions() {
            questionsList.querySelectorAll('.question-card').forEach((card, index) => {
                const heading = card.querySelector('h3');
                heading.textContent = `Question ${index + 1}`;
                card.querySelector('.delete-question').disabled =
                    questionsList.children.length <= 1;
            });
        }

        document.getElementById('add-question').addEventListener('click', () => {
            if (questionsList.children.length >= maxQuestions) {
                document.getElementById('form-error').textContent =
                    `You can add up to ${maxQuestions} questions.`;
                return;
            }
            document.getElementById('form-error').textContent = '';
            addQuestion();
        });

        document.getElementById('quiz-form').addEventListener('submit', async event => {
            event.preventDefault();
            const errorElement = document.getElementById('form-error');
            errorElement.textContent = '';
            const questions = Array.from(questionsList.querySelectorAll('.question-card'), card => {
                const answerRows = Array.from(card.querySelectorAll('.answer-row'));
                const answers = answerRows.map(row => row.querySelector('.answer-input').value.trim());
                const answerImages = answerRows.map(row =>
                    row.querySelector('.answer-image-preview').dataset.imageData || ''
                );
                const correctIndices = Array.from(
                    card.querySelectorAll('input[type="checkbox"]:checked'),
                    checkbox => Number(checkbox.value)
                );
                return {
                    question: card.querySelector('.question-text').value.trim(),
                    answers,
                    answer_images: answerImages,
                    image: card.querySelector('.question-image-preview').dataset.imageData || '',
                    correct_indices: correctIndices
                };
            });
            const submitButton = document.querySelector('#quiz-form button[type="submit"]');
            submitButton.disabled = true;
            try {
                const response = await fetch('{{ url_for("create_quiz") }}', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        title: document.getElementById('quiz-title').value.trim(),
                        icon: document.getElementById('quiz-icon').value,
                        description: document.getElementById('quiz-description').value.trim(),
                        creator: document.getElementById('quiz-creator').value.trim(),
                        group_id: document.getElementById('quiz-group').value,
                        Multiplayer_group_id: document.getElementById('quiz-Multiplayer-group').value,
                        mode: document.getElementById('quiz-mode').value,
                        edit_slug: editingQuiz ? editingQuiz.slug : '',
                        theme: {
                            primary_color: document.getElementById('theme-primary').value,
                            accent_color: document.getElementById('theme-accent').value,
                            background_color: document.getElementById('theme-background').value,
                            background_style: document.getElementById('theme-background-style').value,
                            button_style: document.getElementById('theme-button-style').value,
                            font_style: document.getElementById('theme-font-style').value
                        },
                        questions
                    })
                });
                const result = await response.json();
                if (!response.ok) throw new Error(result.error || 'Could not save the quiz.');
                window.location.href = result.url;
            } catch (error) {
                errorElement.textContent = error.message;
                submitButton.disabled = false;
            }
        });

        if (editingQuiz) {
            editingQuiz.questions.forEach(question => addQuestion(question));
        } else {
            addQuestion();
        }
    </script>
    """
    groups = load_groups()
    group_paths = {
        group["slug"]: group_path(group, groups) for group in groups
    }
    return render_page(
        template,
        "Create",
        groups=sorted(groups, key=lambda group: group_paths[group["slug"]].casefold()),
        group_paths=group_paths,
        Multiplayer_groups=load_Multiplayer_groups(),
        editing_quiz=editing_quiz,
        icon_choices=ICON_CHOICES,
        quiz_limits=load_quiz_limits(),
    )


@app.route("/create/save", methods=["POST"])
def create_quiz():
    if not user_can_create_quizzes():
        return jsonify(error="Sign in with a Quiz Creator or Teacher account to create quizzes."), 403
    if not request.is_json:
        return jsonify(error="Submit the quiz as JSON data."), 400

    payload = request.get_json()
    if not isinstance(payload, dict):
        return jsonify(error="Invalid quiz data."), 400

    title = payload.get("title")
    icon = payload.get("icon", "📚")
    description = payload.get("description", "")
    creator = payload.get("creator", "Kamil Zapaśnik")
    group_id = payload.get("group_id", "")
    Multiplayer_group_id = payload.get("Multiplayer_group_id", "")
    mode = payload.get("mode", "classic")
    edit_slug = payload.get("edit_slug", "")
    theme = validate_quiz_theme(payload.get("theme"))
    questions = payload.get("questions")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 80:
        return jsonify(error="The title must be between 1 and 80 characters."), 400
    if icon not in ICON_CHOICES:
        return jsonify(error="Choose one of the available quiz icons."), 400
    if not isinstance(description, str) or len(description.strip()) > 240:
        return jsonify(error="The description cannot exceed 240 characters."), 400
    if not isinstance(creator, str) or len(creator.strip()) > 60:
        return jsonify(error="The creator name cannot exceed 60 characters."), 400
    if not isinstance(group_id, str):
        return jsonify(error="Select a valid group."), 400
    available_group_ids = {group["slug"] for group in load_groups()}
    if group_id and group_id not in available_group_ids:
        return jsonify(error="The selected group does not exist."), 400
    available_Multiplayer_group_ids = {
        group["id"] for group in load_Multiplayer_groups()
    }
    if (
        not isinstance(Multiplayer_group_id, str)
        or (
            Multiplayer_group_id
            and Multiplayer_group_id not in available_Multiplayer_group_ids
        )
    ):
        return jsonify(error="The selected Multiplayer group does not exist."), 400
    if not isinstance(mode, str) or mode not in {"classic", "timed", "practice", "maze"}:
        return jsonify(error="Choose a valid quiz mode."), 400
    if not isinstance(edit_slug, str):
        return jsonify(error="The quiz to edit is invalid."), 400
    existing_quiz = None
    if edit_slug:
        existing_quiz = next(
            (quiz for quiz in load_quizzes() if quiz.get("slug") == edit_slug),
            None,
        )
        if existing_quiz is None:
            return jsonify(error="The quiz to edit no longer exists."), 404
        if not can_edit_quiz(existing_quiz):
            return jsonify(error="You are not allowed to edit this quiz."), 403
    quiz_limits = load_quiz_limits()
    existing_questions = existing_quiz.get("questions", []) if existing_quiz else []
    max_questions = max(quiz_limits["max_questions"], len(existing_questions))
    max_answers = max(
        quiz_limits["max_answers"],
        max(
            (len(question.get("answers", [])) for question in existing_questions),
            default=0,
        ),
    )
    if theme is None:
        return jsonify(error="The quiz theme contains invalid customization settings."), 400
    if not isinstance(questions, list) or not 1 <= len(questions) <= max_questions:
        return jsonify(
            error=f"A quiz must contain between 1 and {max_questions} questions."
        ), 400

    cleaned_questions = []
    total_image_bytes = 0
    for question_number, question_data in enumerate(questions, start=1):
        if not isinstance(question_data, dict):
            return jsonify(error=f"Question {question_number} has an invalid format."), 400
        question_text = question_data.get("question")
        answers = question_data.get("answers")
        answer_images = question_data.get("answer_images", [])
        question_image = question_data.get("image", "")
        correct_indices = question_data.get("correct_indices")
        if not isinstance(question_image, str) or (
            question_image and not valid_image_data(question_image)
        ):
            return jsonify(error=f"Question {question_number} has an invalid or oversized image."), 400
        if correct_indices is None:
            legacy_index = question_data.get("correct_index")
            correct_indices = [legacy_index] if isinstance(legacy_index, int) else []
        if (
            not isinstance(question_text, str)
            or not question_text.strip()
            or len(question_text.strip()) > 240
        ):
            return jsonify(error=f"Enter question {question_number} (max. 240 characters)."), 400
        if not isinstance(answers, list) or not 2 <= len(answers) <= max_answers:
            return jsonify(
                error=(
                    f"Question {question_number} must have between 2 "
                    f"and {max_answers} answers."
                )
            ), 400
        if not isinstance(answer_images, list) or len(answer_images) not in {0, len(answers)}:
            return jsonify(error=f"Question {question_number} has invalid answer images."), 400
        if not answer_images:
            answer_images = [""] * len(answers)
        if any(
            not isinstance(answer, str)
            or len(answer.strip()) > 100
            or (not answer.strip() and not answer_images[index])
            for index, answer in enumerate(answers)
        ):
            return jsonify(error=f"Enter answer text or add an image in question {question_number} (max. 100 characters)."), 400
        if any(
            not isinstance(image, str) or (image and not valid_image_data(image))
            for image in answer_images
        ):
            return jsonify(error=f"Question {question_number} has an invalid or oversized answer image."), 400
        total_image_bytes += len(question_image) + sum(map(len, answer_images))
        if total_image_bytes > 12_000_000:
            return jsonify(error="Quiz images must total no more than 12 MB."), 400
        if (
            not isinstance(correct_indices, list)
            or not correct_indices
            or any(
                isinstance(index, bool)
                or not isinstance(index, int)
                or not 0 <= index < len(answers)
                for index in correct_indices
            )
            or len(set(correct_indices)) != len(correct_indices)
        ):
            return jsonify(error=f"Check at least one correct answer for question {question_number}."), 400
        cleaned_questions.append(
            {
                "question": question_text.strip(),
                "answers": [answer.strip() for answer in answers],
                "image": question_image,
                "answer_images": answer_images,
                "correct_indices": correct_indices,
            }
        )

    quizzes = load_quizzes()
    slug = existing_quiz["slug"] if existing_quiz else make_slug(title.strip())
    if existing_quiz is None:
        existing_slugs = {quiz.get("slug") for quiz in quizzes}
        slug_base = slug
        suffix = 2
        while slug in existing_slugs:
            slug = f"{slug_base}-{suffix}"
            suffix += 1
    quiz = {
        **(existing_quiz or {}),
        "slug": slug,
        "title": title.strip(),
        "icon": icon,
        "description": description.strip() or "Custom quiz",
        "creator": creator.strip() or "Kamil Zapaśnik",
        "group_id": group_id,
        "Multiplayer_group_id": Multiplayer_group_id,
        "mode": mode,
        "creator_user_id": (
            existing_quiz.get("creator_user_id", session["user_id"])
            if existing_quiz
            else session["user_id"]
        ),
        "theme": theme,
        "questions": cleaned_questions,
    }
    if existing_quiz:
        quizzes = [quiz if item.get("slug") == slug else item for item in quizzes]
    else:
        quizzes.append(quiz)
    save_quizzes(quizzes)
    return jsonify(url=url_for("play_quiz", slug=slug))


@app.route("/leaderboard")
def leaderboard():
    entries = load_leaderboard()
    ranked_entries = sorted(
        entries,
        key=lambda entry: (
            -(entry["score"] / entry["total_questions"]),
            entry["elapsed_seconds"],
        ),
    )[:50]
    template = """
    <main class="page">
        <section class="panel">
            <h1>🏆 Leaderboard</h1>
            <p class="muted">Top quiz results, ranked by percentage and then completion time.</p>
            {% if entries %}
            <div class="table-wrap">
                <table class="leaderboard-table">
                    <thead>
                        <tr><th>Rank</th><th>Player</th><th>Quiz</th><th>Score</th><th>Time</th><th>Achievements</th></tr>
                    </thead>
                    <tbody>
                        {% for entry in entries %}
                        <tr>
                            <td>{{ loop.index }}</td>
                            <td>{{ entry.player_name }}{% if entry.is_test_profile %} (TEST){% endif %}</td>
                            <td>{{ entry.quiz_title }}</td>
                            <td>{{ entry.score }} / {{ entry.total_questions }}</td>
                            <td>{{ entry.elapsed_seconds }} s</td>
                            <td>
                                {% for achievement in entry.achievements %}
                                    {{ achievement.title }}{% if not loop.last %}, {% endif %}
                                {% else %}
                                    —
                                {% endfor %}
                            </td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
            {% else %}
            <div class="empty-state">No scores yet. Play a quiz and save your result!</div>
            {% endif %}
        </section>
    </main>
    """
    return render_page(template, "Leaderboard", entries=ranked_entries)


@app.route("/achievements")
def achievements_page():
    leaderboard_entries = load_leaderboard()
    user = current_user()
    unlocked_keys = {
        achievement["key"]
        for entry in leaderboard_entries
        if entry.get("user_id") == user["id"]
        or (
            not entry.get("user_id")
            and isinstance(entry.get("player_name"), str)
            and entry["player_name"].casefold() == user["username"].casefold()
        )
        for achievement in entry.get("achievements", [])
        if achievement.get("key") not in removed_achievement_keys(
            entry.get("player_name", "")
        )
    }
    achievement_items = [
        {
            "key": key,
            "title": title,
            "description": description,
            "unlocked": key in unlocked_keys,
        }
        for key, (title, description) in ACHIEVEMENTS.items()
    ]
    template = """
    <main class="page">
        <section class="panel">
            <h1>🏅 Achievements</h1>
            <p class="muted">Complete quizzes to unlock badges. Your unlocked achievements are saved with your leaderboard results.</p>
            <div class="quiz-grid">
                {% for achievement in achievements %}
                <article class="achievement-card{% if not achievement.unlocked %} locked{% endif %}">
                    <h3>{% if achievement.unlocked %}🏅{% else %}🔒{% endif %} {{ achievement.title }}</h3>
                    <p>{{ achievement.description }}</p>
                    <p><strong>{% if achievement.unlocked %}Unlocked{% else %}Locked{% endif %}</strong></p>
                </article>
                {% endfor %}
            </div>
        </section>
    </main>
    """
    return render_page(template, "Achievements", achievements=achievement_items)


@app.route("/quiz/<slug>/submit", methods=["POST"])
def submit_quiz_result(slug):
    quiz = next((item for item in load_quizzes() if item.get("slug") == slug), None)
    if quiz is None:
        abort(404)
    if quiz.get("mode") == "practice":
        return jsonify(error="Practice mode results are not saved to the leaderboard."), 400
    player = current_user()
    if not request.is_json:
        return jsonify(error="Submit your result as JSON data."), 400

    payload = request.get_json()
    if not isinstance(payload, dict):
        return jsonify(error="Invalid result data."), 400
    reward_attempt_id = payload.get("reward_attempt_id")
    reward_subject = quiz_reward_subject(player)
    if not valid_quiz_reward_token(reward_subject, slug, reward_attempt_id):
        return jsonify(error="This quiz attempt is invalid or expired. Reload the quiz and try again."), 400
    player_name = payload.get("player_name")
    selected_answers = payload.get("selected_answers")
    elapsed_seconds = payload.get("elapsed_seconds")

    if not isinstance(player_name, str) or not player_name.strip() or len(player_name.strip()) > 40:
        return jsonify(error="Enter a name between 1 and 40 characters."), 400
    if (
        isinstance(elapsed_seconds, bool)
        or not isinstance(elapsed_seconds, int)
        or not 0 <= elapsed_seconds <= 86400
    ):
        return jsonify(error="The completion time is invalid."), 400
    questions = quiz.get("questions")
    if not isinstance(selected_answers, list) or len(selected_answers) != len(questions):
        return jsonify(error="The submitted answers do not match this quiz."), 400

    score = 0
    for question, selections in zip(questions, selected_answers):
        if not isinstance(selections, list):
            return jsonify(error="Invalid answer selection."), 400
        if any(
            isinstance(index, bool)
            or not isinstance(index, int)
            or not 0 <= index < len(question["answers"])
            for index in selections
        ):
            return jsonify(error="An answer selection is out of range."), 400
        if len(set(selections)) != len(selections):
            return jsonify(error="Duplicate answer selections are not allowed."), 400
        if set(selections) == set(get_correct_indices(question)):
            score += 1

    normalized_name = player_name.strip()
    with ECONOMY_LOCK:
        leaderboard_entries = load_leaderboard()
        new_result = next(
            (
                entry for entry in leaderboard_entries
                if entry.get("user_id") == (player["id"] if player else None)
                and entry.get("reward_attempt_id") == reward_attempt_id
            ),
            None,
        )
        achievement_keys = []
        is_new_result = new_result is None
        if is_new_result:
            removed_keys = removed_achievement_keys(normalized_name) if player else set()
            previously_unlocked = (
                unlocked_achievement_keys(
                    leaderboard_entries, normalized_name, player["id"]
                ) - removed_keys
                if player else set()
            )
            new_result = {
                "player_name": normalized_name,
                "user_id": player["id"] if player else None,
                "username": player["username"] if player else "",
                "quiz_slug": slug,
                "quiz_title": quiz["title"],
                "mode": quiz.get("mode", "classic"),
                "score": score,
                "total_questions": len(questions),
                "elapsed_seconds": elapsed_seconds,
                "achievements": [],
                "reward_attempt_id": reward_attempt_id,
                "coins_earned": (
                    score * COINS_PER_CORRECT_ANSWER + QUIZ_COMPLETION_BONUS
                    if player else 0
                ),
            }
            leaderboard_entries.append(new_result)
            if player:
                newly_unlocked = unlocked_achievement_keys(
                    leaderboard_entries, normalized_name, player["id"]
                )
                achievement_keys = sorted(newly_unlocked - previously_unlocked - removed_keys)
            new_result["achievements"] = [
                {"key": key, "title": ACHIEVEMENTS[key][0]}
                for key in achievement_keys
            ]
            save_leaderboard(leaderboard_entries)
        else:
            score = new_result.get("score", score)

        reward_already_claimed = not is_new_result
        if player:
            economy_data = load_economy_data()
            wallet = get_wallet_record(economy_data, player["id"], create=True)
        else:
            economy_data = None
            wallet = None
        if not player:
            coins_earned = 0
            coin_balance = 0
        elif reward_attempt_id in wallet["rewarded_attempts"]:
            coins_earned = 0
            reward_already_claimed = True
        else:
            coins_earned = new_result.get(
                "coins_earned",
                score * COINS_PER_CORRECT_ANSWER + QUIZ_COMPLETION_BONUS,
            )
            wallet["coins"] += coins_earned
            wallet["rewarded_attempts"].append(reward_attempt_id)
            save_economy_data(economy_data)
            reward_already_claimed = not is_new_result
        coin_balance = wallet["coins"] if player else 0

    return jsonify(
        score=score,
        total_questions=len(questions),
        achievements=[
            {
                "title": ACHIEVEMENTS[key][0],
                "description": ACHIEVEMENTS[key][1],
            }
            for key in achievement_keys
        ],
        coins_earned=coins_earned,
        coin_balance=coin_balance,
        reward_already_claimed=reward_already_claimed,
        signed_in=player is not None,
        leaderboard_url=url_for("leaderboard"),
    )


@app.route("/quiz/<slug>/reward-token")
def quiz_reward_token(slug):
    if not any(item.get("slug") == slug for item in load_quizzes()):
        abort(404)
    user = current_user()
    return jsonify(reward_attempt_id=create_quiz_reward_token(quiz_reward_subject(user), slug))


@app.route("/quiz/<slug>")
def play_quiz(slug):
    quiz = next((item for item in load_quizzes() if item.get("slug") == slug), None)
    if quiz is None:
        abort(404)
    theme = validate_quiz_theme(quiz.get("theme")) or DEFAULT_QUIZ_THEME
    background = theme["background_color"]
    if theme["background_style"] == "gradient":
        background = f"linear-gradient(135deg, {background}, #f3f4fb)"
    font_families = {
        "system": "system-ui, sans-serif",
        "serif": "Georgia, serif",
        "mono": "ui-monospace, monospace",
    }
    quiz_style = (
        f"--quiz-primary:{theme['primary_color']};"
        f"--quiz-accent:{theme['accent_color']};"
        f"--quiz-background:{background};"
        f"--quiz-button-radius:{14 if theme['button_style'] == 'rounded' else 3}px;"
        f"--quiz-font:{font_families[theme['font_style']]};"
    )

    template = """
    <main class="page">
        <section class="panel game-panel" style="{{ quiz_style|safe }}">
            <span class="tag" data-i18n="quiz">QUIZ</span>
            <span class="tag" data-i18n="mode_{{ quiz.get('mode', 'classic') if quiz.get('mode', 'classic') in ['classic', 'timed', 'practice', 'maze'] else 'classic' }}">{{ {'classic': 'CLASSIC', 'timed': 'TIMED', 'practice': 'PRACTICE', 'maze': 'MAZE'}.get(quiz.get('mode', 'classic'), 'CLASSIC') }}</span>
            <h1><span class="quiz-icon" aria-hidden="true">{{ quiz.get('icon', '📚') }}</span> {{ quiz.title }}</h1>
            <p class="muted">{{ quiz.description }}</p>
            <div id="game">
                <div class="game-progress"><span id="progress-bar"></span></div>
                <p id="quiz-mode-timer" class="quiz-mode-timer" hidden></p>
                <section id="maze-mode-container" class="maze-shell" hidden>
                    <p id="maze-instructions" class="muted" aria-live="polite"></p>
                    <div id="maze-grid" class="maze-grid" role="img" aria-label="Quiz maze"></div>
                    <div class="maze-controls" aria-label="Maze movement">
                        <span></span><button class="small-button" type="button" data-maze-move="up">↑</button><span></span>
                        <button class="small-button" type="button" data-maze-move="left">←</button>
                        <button class="small-button" type="button" data-maze-move="down">↓</button>
                        <button class="small-button" type="button" data-maze-move="right">→</button>
                    </div>
                    <p class="muted" data-i18n="maze_controls">Use the arrow keys or buttons to move through the maze.</p>
                </section>
                <section id="question-panel">
                    <div class="question-counter" id="question-counter"></div>
                    <h2 class="game-question" id="question-text"></h2>
                    <p class="muted" id="answer-instruction" aria-live="polite"></p>
                    <img id="quiz-question-image" class="quiz-question-image" alt="Question image" hidden>
                    <div class="game-answers" id="answers-container"></div>
                    <p class="game-feedback" id="feedback" aria-live="polite"></p>
                    <button class="button" id="check-answer" type="button" data-i18n="check_answers">Check answers</button>
                </section>
            </div>
            <div id="game-end" class="game-end" hidden>
                <h2 data-i18n="great_job">Great job! 🎉</h2>
                <p class="big-score" id="final-score"></p>
                <p id="result-message"></p>
                <p class="muted" id="coin-reward-hint" {% if quiz.get('mode') == 'practice' or not signed_in %}hidden{% endif %} data-i18n="correct_coin_hint">Save your result to earn 1 coin per correct answer plus 4 coins for finishing.</p>
                <div id="save-result-form" {% if quiz.get('mode') == 'practice' %}hidden{% endif %}>
                    <label for="player-name" data-i18n="leaderboard_name">Your name for the leaderboard</label>
                    <input id="player-name" type="text" maxlength="40" required placeholder="Enter your name" data-i18n-placeholder="enter_name">
                    <button class="button" id="save-result" type="button" data-i18n="save_score">Save my score</button>
                </div>
                <p id="save-feedback" class="game-feedback" aria-live="polite"></p>
                <div id="earned-achievements" class="badge-list"></div>
                <div class="form-actions" style="justify-content:center">
                    <button class="button" id="restart-button" type="button" data-i18n="play_again">Play again</button>
                    <a class="button secondary" href="{{ url_for('home') }}" data-i18n="back_quizzes">Back to quizzes</a>
                    <a class="button secondary" href="{{ url_for('leaderboard') }}" data-i18n="nav_leaderboard">Leaderboard</a>
                </div>
            </div>
        </section>
        <p class="muted quiz-credit"><span data-i18n="quiz_created_by">Created by</span> {{ quiz.get('creator', 'Kamil Zapaśnik') }}</p>
    </main>
    <script>
        const quizQuestions = {{ quiz.questions|tojson }};
        const quizMode = {{ quiz.get('mode', 'classic')|tojson }};
        let rewardAttemptId = {{ reward_attempt_id|tojson }};
        const playerNameInput = document.getElementById('player-name');
        if (playerNameInput) playerNameInput.value = localStorage.getItem('quiz-player-name')
            || localStorage.getItem('quiz-chat-name')
            || '';
        let currentQuestionIndex = 0;
        let score = 0;
        let answered = false;
        let selectedIndices = new Set();
        let submittedAnswers = [];
        let startedAt = performance.now();
        let timerInterval = null;
        let timeRemaining = 20;
        const mazeSize = 7;
        let mazeCells = [];
        let mazeRoute = [];
        let mazePlayer = {row: 0, col: 0};
        let mazeCheckpoints = [];
        let feedbackKey = '';

        function quizText(key, values = {}) {
            const language = localStorage.getItem('quiz-language') || 'en';
            const dictionary = window.QUIZ_UI_TRANSLATIONS[language]
                || window.QUIZ_UI_TRANSLATIONS.en;
            return (dictionary[key] || window.QUIZ_UI_TRANSLATIONS.en[key] || key)
                .replace(/\\{(\\w+)\\}/g, (match, name) =>
                    Object.prototype.hasOwnProperty.call(values, name)
                        ? String(values[name])
                        : match
                );
        }

        function setFeedback(key) {
            feedbackKey = key;
            document.getElementById('feedback').textContent = key ? quizText(key) : '';
        }

        function continueLabel() {
            if (!answered) return quizText('check_answers');
            if (currentQuestionIndex + 1 >= quizQuestions.length) return quizText('see_results');
            return quizText(quizMode === 'maze' ? 'maze_next' : 'next_question');
        }

        function refreshQuizLanguage() {
            const currentQuestion = quizQuestions[currentQuestionIndex];
            if (currentQuestion && !document.getElementById('game').hidden) {
                document.getElementById('question-counter').textContent =
                    quizText('question', {
                        current: currentQuestionIndex + 1,
                        total: quizQuestions.length
                    });
                document.getElementById('answer-instruction').textContent =
                    quizText(getCorrectIndices(currentQuestion).length > 1 ? 'pick_few' : 'pick_one');
                document.getElementById('check-answer').textContent = continueLabel();
                if (feedbackKey) setFeedback(feedbackKey);
                if (quizMode === 'maze') {
                    document.getElementById('maze-instructions').textContent =
                        document.getElementById('question-panel').hidden
                            ? quizText('find_checkpoint', {
                                current: currentQuestionIndex + 1,
                                total: quizQuestions.length
                            })
                            : quizText('maze_answer');
                }
            }
            if (!document.getElementById('game-end').hidden) {
                document.getElementById('result-message').textContent =
                    quizText(score === quizQuestions.length ? 'all_correct' : 'try_again');
            }
        }

        document.addEventListener('quiz-language-changed', refreshQuizLanguage);

        function createMaze() {
            const tileSize = mazeSize * 2 + 1;
            const tiles = Array.from({length: tileSize}, () => Array(tileSize).fill(false));
            const visited = Array.from({length: mazeSize}, () => Array(mazeSize).fill(false));
            const stack = [{row: 0, col: 0}];
            visited[0][0] = true;
            const directions = [[-1, 0], [1, 0], [0, -1], [0, 1]];
            while (stack.length) {
                const current = stack[stack.length - 1];
                const available = directions
                    .map(([dr, dc]) => ({row: current.row + dr, col: current.col + dc, dr, dc}))
                    .filter(next => next.row >= 0 && next.row < mazeSize
                        && next.col >= 0 && next.col < mazeSize
                        && !visited[next.row][next.col]);
                if (!available.length) {
                    stack.pop();
                    continue;
                }
                const next = available[Math.floor(Math.random() * available.length)];
                visited[next.row][next.col] = true;
                tiles[current.row * 2 + 1][current.col * 2 + 1] = true;
                tiles[current.row * 2 + 1 + next.dr][current.col * 2 + 1 + next.dc] = true;
                tiles[next.row * 2 + 1][next.col * 2 + 1] = true;
                stack.push(next);
            }
            const queue = [{row: 0, col: 0}];
            const previous = new Map([['0,0', null]]);
            for (let index = 0; index < queue.length; index++) {
                const current = queue[index];
                for (const [dr, dc] of directions) {
                    const row = current.row + dr;
                    const col = current.col + dc;
                    const key = `${row},${col}`;
                    if (row < 0 || row >= mazeSize || col < 0 || col >= mazeSize
                        || previous.has(key) || !tiles[current.row * 2 + 1 + dr][current.col * 2 + 1 + dc]) continue;
                    previous.set(key, `${current.row},${current.col}`);
                    queue.push({row, col});
                }
            }
            let point = `${mazeSize - 1},${mazeSize - 1}`;
            const route = [];
            while (point) {
                const [row, col] = point.split(',').map(Number);
                route.push({row, col});
                point = previous.get(point);
            }
            mazeCells = tiles;
            mazeRoute = route.reverse();
            mazePlayer = {...mazeRoute[0]};
            mazeCheckpoints = quizQuestions.map((_, index) => {
                const routeIndex = Math.min(
                    mazeRoute.length - 2,
                    Math.max(1, Math.floor((index + 1) * (mazeRoute.length - 1)
                        / (quizQuestions.length + 1)))
                );
                return mazeRoute[routeIndex];
            });
        }

        function drawMaze() {
            const maze = document.getElementById('maze-grid');
            maze.replaceChildren();
            maze.style.gridTemplateColumns = `repeat(${mazeCells.length}, 1fr)`;
            const checkpoint = mazeCheckpoints[currentQuestionIndex];
            mazeCells.forEach((row, rowIndex) => row.forEach((open, colIndex) => {
                const cell = document.createElement('span');
                cell.className = `maze-cell${open ? '' : ' wall'}`;
                const atPlayer = rowIndex === mazePlayer.row * 2 + 1
                    && colIndex === mazePlayer.col * 2 + 1;
                const atCheckpoint = checkpoint
                    && rowIndex === checkpoint.row * 2 + 1
                    && colIndex === checkpoint.col * 2 + 1;
                const atExit = rowIndex === (mazeSize - 1) * 2 + 1
                    && colIndex === (mazeSize - 1) * 2 + 1;
                if (atPlayer) cell.classList.add('player');
                else if (atCheckpoint) cell.classList.add('checkpoint');
                else if (atExit) cell.classList.add('exit');
                maze.appendChild(cell);
            }));
        }

        function moveMaze(direction) {
            if (quizMode !== 'maze') return;
            if (!document.getElementById('question-panel').hidden) return;
            const movement = {
                up: [-1, 0], down: [1, 0], left: [0, -1], right: [0, 1]
            }[direction];
            if (!movement) return;
            const [dr, dc] = movement;
            const corridorRow = mazePlayer.row * 2 + 1 + dr;
            const corridorCol = mazePlayer.col * 2 + 1 + dc;
            const nextRow = mazePlayer.row + dr;
            const nextCol = mazePlayer.col + dc;
            if (nextRow < 0 || nextRow >= mazeSize || nextCol < 0 || nextCol >= mazeSize
                || !mazeCells[corridorRow][corridorCol]) return;
            mazePlayer = {row: nextRow, col: nextCol};
            drawMaze();
            const checkpoint = mazeCheckpoints[currentQuestionIndex];
            if (mazePlayer.row === checkpoint.row && mazePlayer.col === checkpoint.col) {
                showQuestion();
            } else {
                document.getElementById('maze-instructions').textContent =
                    quizText('find_checkpoint', {
                        current: currentQuestionIndex + 1,
                        total: quizQuestions.length
                    });
            }
        }

        function showQuestion() {
            window.clearInterval(timerInterval);
            answered = false;
            selectedIndices = new Set();
            const mazeMode = quizMode === 'maze';
            const questionPanel = document.getElementById('question-panel');
            const mazePanel = document.getElementById('maze-mode-container');
            mazePanel.hidden = !mazeMode;
            questionPanel.hidden = mazeMode && (
                mazePlayer.row !== mazeCheckpoints[currentQuestionIndex].row
                || mazePlayer.col !== mazeCheckpoints[currentQuestionIndex].col
            );
            if (mazeMode) {
                drawMaze();
                document.getElementById('maze-instructions').textContent = questionPanel.hidden
                    ? quizText('find_checkpoint', {
                        current: currentQuestionIndex + 1,
                        total: quizQuestions.length
                    })
                    : quizText('maze_answer');
            }
            if (questionPanel.hidden) {
                document.getElementById('progress-bar').style.width =
                    `${(currentQuestionIndex / quizQuestions.length) * 100}%`;
                return;
            }
            const currentQuestion = quizQuestions[currentQuestionIndex];
            document.getElementById('question-counter').textContent =
                quizText('question', {
                    current: currentQuestionIndex + 1,
                    total: quizQuestions.length
                });
            document.getElementById('answer-instruction').textContent =
                quizText(getCorrectIndices(currentQuestion).length > 1 ? 'pick_few' : 'pick_one');
            document.getElementById('progress-bar').style.width =
                `${(currentQuestionIndex / quizQuestions.length) * 100}%`;
            document.getElementById('question-text').textContent = currentQuestion.question;
            const questionImage = document.getElementById('quiz-question-image');
            questionImage.hidden = !currentQuestion.image;
            if (currentQuestion.image) questionImage.src = currentQuestion.image;
            document.getElementById('feedback').textContent = '';
            feedbackKey = '';
            const timerElement = document.getElementById('quiz-mode-timer');
            timerElement.hidden = quizMode !== 'timed';
            if (quizMode === 'timed') {
                timeRemaining = 20;
                timerElement.textContent = quizText('seconds', {count: timeRemaining});
                timerInterval = window.setInterval(() => {
                    timeRemaining -= 1;
                    timerElement.textContent = quizText('seconds', {count: timeRemaining});
                    if (timeRemaining <= 0) {
                        window.clearInterval(timerInterval);
                        expireQuestion();
                    }
                }, 1000);
            }
            const checkButton = document.getElementById('check-answer');
            checkButton.textContent = quizText('check_answers');
            checkButton.onclick = checkCurrentAnswer;
            const answersContainer = document.getElementById('answers-container');
            answersContainer.replaceChildren();
            currentQuestion.answers.forEach((answer, answerIndex) => {
                const button = document.createElement('button');
                button.type = 'button';
                button.className = 'answer-button';
                const answerImage = currentQuestion.answer_images?.[answerIndex];
                if (answerImage) {
                    const image = document.createElement('img');
                    image.src = answerImage;
                    image.alt = answer || `Answer ${answerIndex + 1}`;
                    button.appendChild(image);
                }
                if (answer) {
                    const answerText = document.createElement('span');
                    answerText.textContent = answer;
                    button.appendChild(answerText);
                }
                button.addEventListener('click', () => {
                    if (answered) return;
                    if (selectedIndices.has(answerIndex)) {
                        selectedIndices.delete(answerIndex);
                        button.classList.remove('selected');
                    } else {
                        if (getCorrectIndices(currentQuestion).length === 1) {
                            selectedIndices.clear();
                            answersContainer.querySelectorAll('.answer-button').forEach(item => {
                                item.classList.remove('selected');
                                item.setAttribute('aria-pressed', 'false');
                            });
                        }
                        selectedIndices.add(answerIndex);
                        button.classList.add('selected');
                    }
                    button.setAttribute('aria-pressed', selectedIndices.has(answerIndex) ? 'true' : 'false');
                });
                button.setAttribute('aria-pressed', 'false');
                answersContainer.appendChild(button);
            });
        }

        function getCorrectIndices(question) {
            return question.correct_indices || [question.correct_index];
        }

        function checkCurrentAnswer() {
            if (answered) {
                advanceQuestion();
                return;
            }
            if (selectedIndices.size === 0) {
                setFeedback('select_required');
                return;
            }
            const currentQuestion = quizQuestions[currentQuestionIndex];
            const answerButtons = document.querySelectorAll('.answer-button');
            const correctIndices = getCorrectIndices(currentQuestion);
            const selectedAnswers = Array.from(selectedIndices).sort((a, b) => a - b);
            const sortedCorrectIndices = [...correctIndices].sort((a, b) => a - b);
            const isCorrect = selectedAnswers.length === sortedCorrectIndices.length
                && selectedAnswers.every((answerIndex, index) => answerIndex === sortedCorrectIndices[index]);
            if (quizMode === 'maze' && !isCorrect) {
                selectedIndices.clear();
                answerButtons.forEach(button => {
                    button.classList.remove('selected');
                    button.disabled = false;
                });
                setFeedback('maze_wrong');
                return;
            }
            answered = true;
            window.clearInterval(timerInterval);
            answerButtons.forEach(button => button.disabled = true);
            submittedAnswers.push(selectedAnswers);
            correctIndices.forEach(index => answerButtons[index].classList.add('correct'));
            selectedAnswers.forEach(index => {
                if (!correctIndices.includes(index)) answerButtons[index].classList.add('wrong');
            });
            if (isCorrect) {
                setFeedback('correct');
                score++;
            } else {
                setFeedback('incorrect');
            }

            const checkButton = document.getElementById('check-answer');
            checkButton.textContent = continueLabel();
        }

        function expireQuestion() {
            if (answered) return;
            answered = true;
            submittedAnswers.push([]);
            const currentQuestion = quizQuestions[currentQuestionIndex];
            const answerButtons = document.querySelectorAll('.answer-button');
            answerButtons.forEach(button => button.disabled = true);
            getCorrectIndices(currentQuestion).forEach(index =>
                answerButtons[index].classList.add('correct')
            );
            setFeedback('time_up');
            document.getElementById('check-answer').textContent = continueLabel();
        }

        function advanceQuestion() {
            currentQuestionIndex++;
            if (currentQuestionIndex < quizQuestions.length) {
                showQuestion();
            } else {
                finishGame();
            }
        }

        function finishGame() {
            window.clearInterval(timerInterval);
            document.getElementById('game').hidden = true;
            document.getElementById('game-end').hidden = false;
            document.getElementById('progress-bar').style.width = '100%';
            document.getElementById('final-score').textContent =
                `${score} / ${quizQuestions.length}`;
            document.getElementById('result-message').textContent =
                quizText(score === quizQuestions.length ? 'all_correct' : 'try_again');
            if (playerNameInput) playerNameInput.focus();
        }

        async function saveResult() {
            const playerNameInput = document.getElementById('player-name');
            const playerName = playerNameInput.value.trim();
            const feedback = document.getElementById('save-feedback');
            const saveButton = document.getElementById('save-result');
            if (!playerName) {
                feedback.textContent = quizText('enter_name');
                playerNameInput.focus();
                return;
            }

            saveButton.disabled = true;
            feedback.textContent = quizText('saving_score');
            try {
                const response = await fetch('{{ url_for("submit_quiz_result", slug=quiz.slug) }}', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        player_name: playerName,
                        selected_answers: submittedAnswers,
                        elapsed_seconds: Math.floor((performance.now() - startedAt) / 1000),
                        reward_attempt_id: rewardAttemptId
                    })
                });
                const result = await response.json();
                if (response.status === 401) {
                    feedback.textContent = `${result.error} `;
                    const signInLink = document.createElement('a');
                    signInLink.href = '{{ url_for("login") }}';
                    signInLink.textContent = quizText('nav_login');
                    feedback.appendChild(signInLink);
                    saveButton.disabled = false;
                    return;
                }
                if (!response.ok) throw new Error(result.error || 'Could not save your score.');
                localStorage.setItem('quiz-player-name', playerName);
                localStorage.setItem('quiz-chat-name', playerName);
                document.getElementById('final-score').textContent =
                    `${result.score} / ${result.total_questions}`;
                const achievementContainer = document.getElementById('earned-achievements');
                achievementContainer.replaceChildren();
                result.achievements.forEach(achievement => {
                    const badge = document.createElement('span');
                    badge.className = 'achievement-badge';
                    badge.textContent = `🏅 ${achievement.title}`;
                    badge.title = achievement.description;
                    achievementContainer.appendChild(badge);
                });
                document.getElementById('save-result-form').hidden = true;
                if (!result.signed_in) {
                    feedback.textContent = quizText('anonymous_saved');
                } else if (result.reward_already_claimed) {
                    feedback.textContent = quizText('attempt_replayed');
                } else {
                    feedback.textContent = `${quizText('score_saved')} ${quizText('coins_earned', {
                        coins: result.coins_earned,
                        balance: result.coin_balance
                    })}`;
                }
            } catch (error) {
                feedback.textContent = error.message;
                saveButton.disabled = false;
            }
        }

        document.getElementById('restart-button').addEventListener('click', async () => {
            const restartButton = document.getElementById('restart-button');
            restartButton.disabled = true;
            try {
                if (quizMode !== 'practice') {
                    const tokenResponse = await fetch('{{ url_for("quiz_reward_token", slug=quiz.slug) }}');
                    const tokenResult = await tokenResponse.json();
                    if (!tokenResponse.ok) throw new Error(tokenResult.error || 'Could not start another quiz attempt.');
                    rewardAttemptId = tokenResult.reward_attempt_id;
                }
            } catch (error) {
                document.getElementById('save-feedback').textContent = error.message;
                restartButton.disabled = false;
                return;
            }
            currentQuestionIndex = 0;
            score = 0;
            submittedAnswers = [];
            startedAt = performance.now();
            if (quizMode === 'maze') createMaze();
            document.getElementById('game').hidden = false;
            document.getElementById('game-end').hidden = true;
            document.getElementById('save-result-form').hidden = false;
            document.getElementById('save-result').disabled = false;
            document.getElementById('save-feedback').textContent = '';
            document.getElementById('earned-achievements').replaceChildren();
            feedbackKey = '';
            showQuestion();
            restartButton.disabled = false;
        });

        document.getElementById('save-result').addEventListener('click', saveResult);
        document.querySelectorAll('[data-maze-move]').forEach(button => {
            button.addEventListener('click', () => moveMaze(button.dataset.mazeMove));
        });
        document.addEventListener('keydown', event => {
            if (quizMode !== 'maze' || document.getElementById('game').hidden) return;
            const directions = {
                ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right'
            };
            const direction = directions[event.key];
            if (!direction) return;
            event.preventDefault();
            moveMaze(direction);
        });
        if (quizMode === 'maze') createMaze();
        showQuestion();
    </script>
    """
    user = current_user()
    reward_attempt_id = (
        create_quiz_reward_token(quiz_reward_subject(user), slug)
        if quiz.get("mode") != "practice"
        else ""
    )
    return render_page(
        template,
        quiz["title"],
        quiz=quiz,
        quiz_style=quiz_style,
        reward_attempt_id=reward_attempt_id,
        signed_in=user is not None,
    )


if __name__ == "__main__":
    if ensure_owner_account():
        print(f"Owner account ready: {os.environ.get('QUIZ_OWNER_USERNAME', 'owner')}")
    else:
        print("Set QUIZ_OWNER_PASSWORD to a password with at least 10 characters to create the owner account.")
    tls_context, local_ca_path = create_tls_context()
    print("Quiz Maker is available over HTTPS:")
    print("  https://localhost:5000")
    _, local_addresses = local_certificate_names()
    for address in sorted(local_addresses - {"127.0.0.1"}):
        print(f"  https://{address}:5000")
    if local_ca_path:
        print(f"Trust this local certificate authority on your devices: {local_ca_path}")
        print("Browsers will warn until the local CA certificate is trusted.")
        print(
            "On Windows PowerShell, trust it for the current user with: "
            f'Import-Certificate -FilePath "{local_ca_path}" '
            "-CertStoreLocation Cert:\\CurrentUser\\Root"
        )
        print("Never share the quiz-maker-ca-key.pem private key.")
    app.run(host="0.0.0.0", port=5000, debug=False, ssl_context=tls_context)