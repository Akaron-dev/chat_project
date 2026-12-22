import sqlite3
import bcrypt
import random

DB_PATH = 'data.db'

def create_account(password): # Creates a new user account with a random UID and bcrypt password hash, returning the new UID.
    uid = random.randint(1, 999999999)
    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

    with sqlite3.connect(DB_PATH, timeout=10.0) as connection:
        cursor = connection.cursor()
        cursor.execute("INSERT INTO users VALUES (?, ?, NULL)", (uid, password_hash.decode('utf-8')))
        connection.commit()
    return uid

def login(uid, password): # Verifies credentials and issues a new random sessionkey on success, or 0 on failure.
    with sqlite3.connect(DB_PATH, timeout=10.0) as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT password_hash FROM users WHERE uid = ?", (uid,))
        user_data = cursor.fetchone()

        if user_data and bcrypt.checkpw(password.encode('utf-8'), user_data[0].encode('utf-8')):
            sessionkey = random.randint(1, 999999999)
            cursor.execute("UPDATE users SET sessionkey = ? WHERE uid = ?", (sessionkey, uid))
            connection.commit()
            return sessionkey
    return 0

def sessionkey_verification(uid, sessionkey): # Checks whether the supplied sessionkey matches the stored sessionkey for uid.
    with sqlite3.connect(DB_PATH, timeout=10.0) as connection:
        cursor = connection.cursor()
        cursor.execute('SELECT sessionkey FROM users WHERE uid = ?', (uid,))
        user_data = cursor.fetchone()
        return bool(user_data and user_data[0] == sessionkey)

def set_new_pw(uid, old_pw, new_pw):
    with sqlite3.connect(DB_PATH, timeout=10.0) as connection:
            cursor = connection.cursor()
            cursor.execute("SELECT password_hash FROM users WHERE uid = ?", (uid,))
            user_data = cursor.fetchone()

            if user_data and bcrypt.checkpw(old_pw.encode('utf-8'), user_data[0].encode('utf-8')):
                password_hash = bcrypt.hashpw(new_pw.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                cursor.execute(
                    "UPDATE users SET password_hash = ? WHERE uid = ?", 
                    (password_hash, uid)
                )
                connection.commit()
                return 0
            else:
                return 1