import os
import socket
import threading
import json
import account_handling
import sqlite3

DB_DIR = os.path.abspath(
    os.environ.get(
        "CHAT_DB_DIR",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    )
)
DB_PATH = os.path.join(DB_DIR, "data.db")

active_clients = {}

def init_db(db_dir=None): # Ensure the designated DB directory and schema exist, and align CWD for account_handling.
    global DB_DIR, DB_PATH
    if db_dir is not None:
        DB_DIR = os.path.abspath(db_dir)
        DB_PATH = os.path.join(DB_DIR, "data.db")

    os.makedirs(DB_DIR, exist_ok=True)
    os.chdir(DB_DIR)

    if not os.path.exists(DB_PATH):
        print(f"Database not found at {DB_PATH}. Creating a new database...")
    else:
        print(f"Using existing database at {DB_PATH}")

    with sqlite3.connect(DB_PATH, timeout=10.0) as connection:
        cursor = connection.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                uid INTEGER PRIMARY KEY,
                password_hash TEXT,
                sessionkey INTEGER
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                msg_type INTEGER,
                receipient_id INTEGER,
                sender_id INTEGER,
                msg_content TEXT,
                timestamp INTEGER
            )
        ''')
        connection.commit()

    return DB_PATH

def run_server():
    init_db()
    host_ip = '0.0.0.0'
    host_port = 7567
    server = None
    try:
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((host_ip, host_port))
        server.listen()
        print(f"Server listening on {host_ip}:{host_port}")

        while True:
            client_socket, client_address = server.accept()
            thread = threading.Thread(target=handle_client, args=(client_socket, client_address), daemon=True)
            thread.start()
    except Exception as e:
        print(f'Error: {e}')
    finally:
        if server:
            server.close()

def handle_client(client_socket, client_address):
    current_uid = None
    try:
        while True:
            raw_bytes = client_socket.recv(4096)
            if not raw_bytes:
                break
            try:
                json_string = raw_bytes.decode('utf-8')
                data = json.loads(json_string)
            except (UnicodeDecodeError, json.JSONDecodeError):
                break
            if not isinstance(data, dict):
                break

            msg_type = int(data.get('msg_type'))
            receipient_id = int(data.get('receipient_id'))
            uid = int(data.get('uid'))
            msg_content = data.get('msg_content')
            timestamp = int(data.get('timestamp'))
            sessionkey = int(data.get('sessionkey'))
            if msg_type == 0:
                action = "signup" if uid == 0 else "login"
                print(f"[Auth] {action} request (timestamp={timestamp})")
            else:
                safe_data = {
                    "msg_type": msg_type,
                    "receipient_id": receipient_id,
                    "uid": uid,
                    "msg_content": msg_content,
                    "timestamp": timestamp,
                    "sessionkey": "***",
                }
                print(safe_data)

            response = "Invalid request type"

            if msg_type == 0:
                if uid == 0:
                    new_uid = account_handling.create_account(msg_content)
                    response = str(new_uid)
                else:
                    sessionkey = account_handling.login(uid, msg_content)
                    response = str(sessionkey)
                    if sessionkey != 0:
                        current_uid = uid
                        active_clients[uid] = client_socket

                        with sqlite3.connect(DB_PATH, timeout=10.0) as connection:
                            cursor = connection.cursor()
                            cursor.execute('SELECT sender_id, msg_content, timestamp FROM messages WHERE receipient_id = ?', (uid,))
                            unread = cursor.fetchall()
                            if unread:
                                response += f" | Unread messages: {unread}"
                                cursor.execute('DELETE FROM messages WHERE receipient_id = ?', (uid,))
                                connection.commit()

            elif msg_type == 100:
                if msg_content.lower() == 'close':
                    response = 'closed'
                    client_socket.send(response.encode('utf-8'))
                    break

            elif msg_type == 200:
                if account_handling.sessionkey_verification(uid, sessionkey):
                    current_uid = uid
                    active_clients[uid] = client_socket

                    with sqlite3.connect(DB_PATH, timeout=10.0) as connection:
                        cursor = connection.cursor()
                        cursor.execute('INSERT INTO messages VALUES (?, ?, ?, ?, ?)',
                                        (msg_type, receipient_id, uid, msg_content, timestamp)
                                       )
                        connection.commit()

                    if receipient_id in active_clients:
                        live_payload = f"\n[Message from {uid}]: {msg_content}\n"
                        try:
                            active_clients[receipient_id].send(live_payload.encode('utf-8'))
                        except Exception:
                            active_clients.pop(receipient_id, None)

                    response = f'Message to {receipient_id} sent successfully'
                else:
                    response = 'Not authorized, login required'

            client_socket.send(response.encode('utf-8'))
    except (ConnectionResetError, BrokenPipeError):
        pass
    except Exception as e:
        print(f'Error when handling {e}')
    finally:
        if current_uid and current_uid in active_clients:
            del active_clients[current_uid]
        client_socket.close()

if __name__ == '__main__':
    run_server()