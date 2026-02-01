import json
import os
import bcrypt
from flask import session

USERS_FILE = 'users.json'

# Загрузка пользователей
def load_users():
    if not os.path.exists(USERS_FILE):
        return []
    with open(USERS_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

# Сохранение пользователей
def save_users(users):
    with open(USERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

# Регистрация пользователя
def register_user(username, password):
    users = load_users()
    if any(u['username'] == username for u in users):
        return False, 'Пользователь уже существует'
    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    users.append({'username': username, 'password_hash': password_hash})
    save_users(users)
    return True, 'Пользователь зарегистрирован'

# Аутентификация пользователя
def authenticate_user(username, password):
    users = load_users()
    user = next((u for u in users if u['username'] == username), None)
    if not user:
        return False
    return bcrypt.checkpw(password.encode('utf-8'), user['password_hash'].encode('utf-8'))

# Получить текущего пользователя из сессии
def get_current_user():
    user = session.get('username')
    print(f"[DEBUG AUTH] get_current_user вызван, session: {session}, username: {user}")
    return user

# Войти (записать в сессию)
def login_user(username):
    session['username'] = username

# Выйти (удалить из сессии)
def logout_user():
    session.pop('username', None) 