import socket
import ssl
import threading
import json
import time
import os
import sys
import sqlite3

# Ensure directory is in sys.path to reliably import RSA module
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import RSA

SERVER_IP = '127.0.0.1'
SERVER_PORT = 7567
USE_TLS = (SERVER_PORT in (443, 8443, 10000))

# Optional override via server_config.json if present (supports PyInstaller bundle via _MEIPASS)
CONFIG_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(CONFIG_DIR, "server_config.json")
if os.path.exists(CONFIG_PATH):
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            _cfg = json.load(f)
            SERVER_IP = _cfg.get("host", SERVER_IP)
            SERVER_PORT = int(_cfg.get("port", SERVER_PORT))
            USE_TLS = _cfg.get("use_tls", SERVER_PORT in (443, 8443, 10000))
    except Exception:
        pass

DATA_DIR_OVERRIDE = None
MAX_FRAME_BYTES = 16 * 1024 * 1024
REKEY_COOLDOWN_SECONDS = 3.0

def create_connection(): # Creates and returns a connected socket to SERVER_IP:SERVER_PORT (with optional env overrides and TLS).
    host = os.environ.get("CHAFF_SERVER_HOST", SERVER_IP)
    port = int(os.environ.get("CHAFF_SERVER_PORT", SERVER_PORT))
    env_tls = os.environ.get("CHAFF_USE_TLS")
    use_tls = USE_TLS if env_tls is None else (env_tls.strip().lower() in ("1", "true", "yes"))

    raw_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if use_tls:
        context = ssl.create_default_context()
        sock = context.wrap_socket(raw_sock, server_hostname=host)
        sock.connect((host, port))
        return sock
    else:
        raw_sock.connect((host, port))
        return raw_sock

VALID_INVITE_CODES = None # When set to None, any invite code is valid. Otherwise, only the codes in this list are valid.

DEFAULT_STYLES ={
    "font": "TkDefaultFont",
    "own_msg_color": "Blue",
    "other_msg_color": "Black",
    "own_username_color": "Black",
    "other_username_color": "Black",
    "text_size": "12",
    "theme": '["Purple", 0]',
    "bgp": "True",
}

state = {
    "uid": None,
    "sessionkey": None,
    "latest_created_uid": None,
    "private_key": None,
    "public_key": None,
    "chat_keys": {},
    "chat_key_meta": {},
    "public_keys": {},
    "last_rekey_req": {}
}

client_socket = None
client_rfile = None
is_running = False
recv_thread = None
send_lock = threading.Lock()

ui_callbacks = {
    "get_active_uid": lambda: None,
    "on_message": lambda msg: None,
    "on_new_chat": lambda: None
}

def register_ui_callbacks(get_active_uid=None, on_message=None, on_new_chat=None): # Registers UI callback functions for the client to call when certain events occur. These callbacks are used to update the user interface in response to incoming messages or new chats.
    if get_active_uid:
        ui_callbacks["get_active_uid"] = get_active_uid
    if on_message:
        ui_callbacks["on_message"] = on_message
    if on_new_chat:
        ui_callbacks["on_new_chat"] = on_new_chat

def get_data_dir(): # Returns the per-user Chaff data directory (or test override) and ensures it exists.
    if DATA_DIR_OVERRIDE:
        data_dir = os.path.abspath(DATA_DIR_OVERRIDE)
    elif os.environ.get("CHAFF_DATA_DIR"):
        data_dir = os.path.abspath(os.environ["CHAFF_DATA_DIR"])
    else:
        base_dir = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        data_dir = os.path.join(base_dir, "Chaff")
    os.makedirs(data_dir, exist_ok=True)
    return data_dir

def get_db_path(own_uid): # Returns the full path to the local SQLite database file for this user inside the Chaff data directory.
    return os.path.join(get_data_dir(), f"client_{own_uid}.db")

def get_session_path(): # Returns the full path to the persistent session.json file inside the Chaff data directory.
    return os.path.join(get_data_dir(), "session.json")

def send_json_frame(sock, payload, lock=None): # Serializes a dict as compact NDJSON and sends all bytes, optionally synchronized by a lock.
    raw = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
    if lock is not None:
        with lock:
            sock.sendall(raw)
    else:
        sock.sendall(raw)

def recv_json_frame(rfile): # Reads and parses one NDJSON frame from a buffered binary stream, returning None on EOF.
    while True:
        line = rfile.readline(MAX_FRAME_BYTES + 1)
        if not line:
            return None
        if len(line) > MAX_FRAME_BYTES:
            raise ValueError("Frame exceeds maximum size")
        stripped = line.rstrip(b"\r\n")
        if not stripped:
            continue
        return json.loads(stripped.decode("utf-8"))

def init_local_db(own_uid): # Initializes the SQLite tables for this user and migrates chat_keys metadata columns if needed.
    with sqlite3.connect(get_db_path(own_uid), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS local_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_uid TEXT NOT NULL,
                sender_uid TEXT NOT NULL,
                msg_content TEXT NOT NULL,
                timestamp REAL NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_chat 
            ON local_messages (chat_uid, timestamp)
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS contacts (
                uid TEXT PRIMARY KEY,
                nickname TEXT NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_keys (
                key_name TEXT PRIMARY KEY,
                key_value TEXT NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS public_keys (
                uid TEXT PRIMARY KEY,
                public_key_pem TEXT NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS chat_keys (
                chat_uid TEXT PRIMARY KEY,
                fernet_key TEXT NOT NULL,
                key_epoch INTEGER NOT NULL DEFAULT 0,
                key_owner_uid INTEGER NOT NULL DEFAULT 0
            )
        ''')
        # Idempotent schema migration for pre-existing local databases
        cursor.execute('PRAGMA table_info(chat_keys)')
        existing_cols = {row[1] for row in cursor.fetchall()}
        if 'key_epoch' not in existing_cols:
            cursor.execute('ALTER TABLE chat_keys ADD COLUMN key_epoch INTEGER NOT NULL DEFAULT 0')
        if 'key_owner_uid' not in existing_cols:
            cursor.execute('ALTER TABLE chat_keys ADD COLUMN key_owner_uid INTEGER NOT NULL DEFAULT 0')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pending_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipient_uid TEXT NOT NULL,
                msg_content TEXT NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_styles (
                style_type TEXT PRIMARY KEY,
                style_value TEXT NOT NULL
            )
        ''')
        cursor.executemany(
            'INSERT OR IGNORE INTO user_styles (style_type, style_value) VALUES (?, ?)',
            DEFAULT_STYLES.items()
        )
        conn.commit()

def init_keys(own_uid): # Initializes user's RSA keys and loads contacts' public keys and chat fernet keys with epoch metadata.
    with sqlite3.connect(get_db_path(own_uid), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT key_name, key_value FROM user_keys')
        keys = dict(cursor.fetchall())
        if 'private_key' not in keys or 'public_key' not in keys:
            priv_pem, pub_pem = RSA.generate_rsa_keypair()
            cursor.execute('INSERT OR REPLACE INTO user_keys (key_name, key_value) VALUES (?, ?)', ('private_key', priv_pem))
            cursor.execute('INSERT OR REPLACE INTO user_keys (key_name, key_value) VALUES (?, ?)', ('public_key', pub_pem))
            conn.commit()
            state["private_key"] = priv_pem
            state["public_key"] = pub_pem
        else:
            state["private_key"] = keys['private_key']
            state["public_key"] = keys['public_key']

        cursor.execute('SELECT uid, public_key_pem FROM public_keys')
        state["public_keys"] = {str(row[0]): row[1] for row in cursor.fetchall()}

        cursor.execute('SELECT chat_uid, fernet_key, key_epoch, key_owner_uid FROM chat_keys')
        state["chat_keys"] = {}
        state["chat_key_meta"] = {}
        for chat_uid, fernet_key, key_epoch, key_owner_uid in cursor.fetchall():
            c_uid = str(chat_uid)
            state["chat_keys"][c_uid] = fernet_key
            state["chat_key_meta"][c_uid] = (int(key_epoch or 0), int(key_owner_uid or 0))

    state["last_rekey_req"] = {}

def save_contact_public_key(own_uid, contact_uid, pubkey_pem): # Saves a contact's RSA Public Key (PEM) to the local SQLite database and in-memory state.
    contact_uid_str = str(contact_uid)
    state["public_keys"][contact_uid_str] = pubkey_pem
    with sqlite3.connect(get_db_path(own_uid), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute('INSERT OR REPLACE INTO public_keys (uid, public_key_pem) VALUES (?, ?)',
                       (contact_uid_str, pubkey_pem))
        conn.commit()

def save_chat_fernet_key(own_uid, chat_uid, fernet_key, key_epoch=0, key_owner_uid=0): # Saves a chat's Fernet key and ordering metadata to SQLite and in-memory state.
    chat_uid_str = str(chat_uid)
    epoch_int = int(key_epoch or 0)
    owner_int = int(key_owner_uid or 0)
    state["chat_keys"][chat_uid_str] = fernet_key
    state["chat_key_meta"][chat_uid_str] = (epoch_int, owner_int)
    with sqlite3.connect(get_db_path(own_uid), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute(
            'INSERT OR REPLACE INTO chat_keys (chat_uid, fernet_key, key_epoch, key_owner_uid) VALUES (?, ?, ?, ?)',
            (chat_uid_str, fernet_key, epoch_int, owner_int)
        )
        conn.commit()

def delete_chat_fernet_key(own_uid, chat_uid): # Removes a stale Fernet key for chat_uid from memory and SQLite.
    chat_uid_str = str(chat_uid)
    state["chat_keys"].pop(chat_uid_str, None)
    state["chat_key_meta"].pop(chat_uid_str, None)
    with sqlite3.connect(get_db_path(own_uid), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM chat_keys WHERE chat_uid = ?', (chat_uid_str,))
        conn.commit()

def next_key_epoch(chat_uid, min_epoch=0): # Computes a strictly advancing millisecond epoch for issuing a new Fernet key.
    cur_epoch = state["chat_key_meta"].get(str(chat_uid), (0, 0))[0]
    return max(int(time.time() * 1000), cur_epoch + 1, int(min_epoch or 0))

def issue_new_fernet_key(own_uid, peer_uid, pubkey_pem, min_epoch=0): # Generates, persists, and sends a new RSA-encrypted Fernet key to peer_uid.
    peer_uid_str = str(peer_uid)
    f_key = RSA.generate_fernet_key()
    enc_f_key = RSA.encrypt_fernet_key(pubkey_pem, f_key)
    epoch = next_key_epoch(peer_uid_str, min_epoch=min_epoch)
    save_chat_fernet_key(own_uid, peer_uid_str, f_key, key_epoch=epoch, key_owner_uid=int(own_uid))
    fernet_msg = json.dumps({
        "type": "fernet_key",
        "payload": enc_f_key,
        "from_uid": int(own_uid),
        "key_epoch": epoch
    })
    send_raw_payload(peer_uid_str, fernet_msg)
    return f_key

def request_rekey(peer_uid, force_rekey=True): # Sends a rate-limited key_req (including own public key) to recover from missing or stale keys.
    peer_uid_str = str(peer_uid)
    now_mono = time.monotonic()
    last_ts = state["last_rekey_req"].get(peer_uid_str, -9999.0)
    if now_mono - last_ts < REKEY_COOLDOWN_SECONDS:
        return False
    state["last_rekey_req"][peer_uid_str] = now_mono
    cur_epoch = state["chat_key_meta"].get(peer_uid_str, (0, 0))[0]
    req_payload = {
        "type": "key_req",
        "rekey": bool(force_rekey),
        "pubkey": state.get("public_key"),
        "min_epoch": cur_epoch + 1
    }
    return send_raw_payload(peer_uid_str, json.dumps(req_payload))

def save_pending_message(own_uid, recipient_uid, msg_content): # Saves a pending message to the local SQLite database for later sending when the recipient's key is available.
    with sqlite3.connect(get_db_path(own_uid), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute('INSERT INTO pending_messages (recipient_uid, msg_content) VALUES (?, ?)',
                       (str(recipient_uid), str(msg_content)))
        conn.commit()

def get_and_clear_pending_messages(own_uid, recipient_uid): # Retrieves and clears pending messages for a specific recipient from the local SQLite database. Returns a list of message contents.
    with sqlite3.connect(get_db_path(own_uid), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id, msg_content FROM pending_messages WHERE recipient_uid = ? ORDER BY id ASC',
                       (str(recipient_uid),))
        rows = cursor.fetchall()
        if rows:
            cursor.execute('DELETE FROM pending_messages WHERE recipient_uid = ?', (str(recipient_uid),))
            conn.commit()
    return [row[1] for row in rows]

def send_raw_payload(recipient_id, content_str): # Sends a framed msg_type 200 JSON payload to the server for a specific recipient.
    global client_socket
    if not client_socket or not state["uid"] or not state["sessionkey"]:
        return False
    try:
        payload = {
            "msg_type": 200,
            "receipient_id": int(str(recipient_id).strip()),
            "uid": int(state["uid"]),
            "msg_content": content_str,
            "timestamp": int(time.time()),
            "sessionkey": int(state["sessionkey"])
        }
        send_json_frame(client_socket, payload, lock=send_lock)
        return True
    except Exception as e:
        print(f"Error sending payload to {recipient_id}: {e}")
        return False

def send_unread_ack(ack_ids): # Sends msg_type 201 to acknowledge processed offline messages so the server can delete them.
    global client_socket
    if not ack_ids or not client_socket or not state["uid"] or not state["sessionkey"]:
        return False
    try:
        payload = {
            "msg_type": 201,
            "receipient_id": 0,
            "uid": int(state["uid"]),
            "msg_content": "",
            "timestamp": int(time.time()),
            "sessionkey": int(state["sessionkey"]),
            "ack_ids": ack_ids
        }
        send_json_frame(client_socket, payload, lock=send_lock)
        return True
    except Exception as e:
        print(f"Error sending unread ack: {e}")
        return False

def flush_pending_messages(recipient_uid): # Encrypts and sends any queued SQLite pending messages for recipient_uid once a Fernet key is available.
    recipient_uid = str(recipient_uid)
    f_key = state["chat_keys"].get(recipient_uid)
    if not f_key or not state.get("uid"):
        return
    pending = get_and_clear_pending_messages(state["uid"], recipient_uid)
    for msg_text in pending:
        try:
            cipher = RSA.fernet_encrypt(f_key, msg_text)
            payload_str = json.dumps({"type": "chat_msg", "payload": cipher})
            send_raw_payload(recipient_uid, payload_str)
        except Exception as e:
            print(f"Error sending flushed message to {recipient_uid}: {e}")

def _ensure_contact_and_notify(own_uid, contact_uid): # Adds a contact if missing and invokes the on_new_chat UI callback when created.
    if ensure_contact_exists(own_uid, contact_uid):
        if ui_callbacks["on_new_chat"]:
            ui_callbacks["on_new_chat"]()

def handle_incoming_payload(sender_uid, content, timestamp=None): # Processes an incoming protocol or chat payload, performing self-healing key exchange and UI updates.
    if timestamp is None:
        timestamp = time.time()
    sender_uid = str(sender_uid).strip()
    if not state.get("uid"):
        return

    # Try parsing as protocol JSON
    is_protocol_msg = False
    data = None
    if isinstance(content, str) and content.startswith('{') and content.endswith('}'):
        try:
            data = json.loads(content)
            if isinstance(data, dict) and "type" in data:
                is_protocol_msg = True
        except Exception:
            is_protocol_msg = False

    if is_protocol_msg:
        msg_type = data.get("type")

        if msg_type == "key_req":
            # Sender requests our RSA Public Key and optionally asks for a fresh Fernet key
            _ensure_contact_and_notify(state["uid"], sender_uid)
            peer_pubkey = data.get("pubkey")
            if peer_pubkey:
                prev_pubkey = state["public_keys"].get(sender_uid)
                save_contact_public_key(state["uid"], sender_uid, peer_pubkey)
                if prev_pubkey is not None and prev_pubkey != peer_pubkey:
                    delete_chat_fernet_key(state["uid"], sender_uid)

            if state.get("public_key"):
                reply_payload = json.dumps({"type": "pubkey", "payload": state["public_key"]})
                send_raw_payload(sender_uid, reply_payload)

            if data.get("rekey"):
                cached_pubkey = state["public_keys"].get(sender_uid)
                if cached_pubkey:
                    try:
                        issue_new_fernet_key(
                            state["uid"],
                            sender_uid,
                            cached_pubkey,
                            min_epoch=int(data.get("min_epoch") or 0)
                        )
                        flush_pending_messages(sender_uid)
                    except Exception as e:
                        print(f"Error re-keying for {sender_uid}: {e}")
            return

        elif msg_type == "pubkey":
            # Sender sent their RSA Public Key (PEM)
            pubkey_pem = data.get("payload")
            if pubkey_pem:
                _ensure_contact_and_notify(state["uid"], sender_uid)
                prev_pubkey = state["public_keys"].get(sender_uid)
                save_contact_public_key(state["uid"], sender_uid, pubkey_pem)

                # If peer's identity changed (e.g. reinstall), invalidate stale chat key before issuing a new one
                if prev_pubkey is not None and prev_pubkey != pubkey_pem:
                    delete_chat_fernet_key(state["uid"], sender_uid)

                if sender_uid not in state["chat_keys"]:
                    try:
                        issue_new_fernet_key(state["uid"], sender_uid, pubkey_pem)
                    except Exception as e:
                        print(f"Error encrypting Fernet key for {sender_uid}: {e}")

                flush_pending_messages(sender_uid)
            return

        elif msg_type == "fernet_key":
            # Sender sent Encrypted Fernet Key
            enc_f_key = data.get("payload")
            from_uid = int(data.get("from_uid", int(sender_uid)))
            incoming_epoch = int(data.get("key_epoch") or 0)
            if enc_f_key and state.get("private_key"):
                _ensure_contact_and_notify(state["uid"], sender_uid)
                try:
                    decrypted_f_key = RSA.decrypt_fernet_key(state["private_key"], enc_f_key)
                except Exception as e:
                    # Peer likely encrypted with an outdated RSA public key; send ours and request re-key
                    print(f"Error decrypting Fernet key from {sender_uid}: {e}")
                    request_rekey(sender_uid, force_rekey=True)
                    return

                if sender_uid not in state["chat_keys"]:
                    should_save = True
                else:
                    cur_epoch, cur_owner = state["chat_key_meta"].get(sender_uid, (0, 0))
                    should_save = (incoming_epoch, from_uid) >= (cur_epoch, cur_owner)

                if should_save:
                    save_chat_fernet_key(
                        state["uid"],
                        sender_uid,
                        decrypted_f_key,
                        key_epoch=incoming_epoch,
                        key_owner_uid=from_uid
                    )

                flush_pending_messages(sender_uid)
            return

        elif msg_type == "chat_msg":
            # Encrypted chat message (Fernet)
            ciphertext = data.get("payload")
            f_key = state["chat_keys"].get(sender_uid)
            if not f_key or not ciphertext:
                print(f"Missing Fernet key for chat_msg from {sender_uid}; requesting re-key")
                _ensure_contact_and_notify(state["uid"], sender_uid)
                request_rekey(sender_uid, force_rekey=True)
                return

            try:
                plaintext = RSA.fernet_decrypt(f_key, ciphertext)
            except Exception as e:
                print(f"Error decrypting chat message from {sender_uid}: {e}")
                _ensure_contact_and_notify(state["uid"], sender_uid)
                request_rekey(sender_uid, force_rekey=True)
                return

            _ensure_contact_and_notify(state["uid"], sender_uid)
            msg_tuple = save_local_message(state["uid"], sender_uid, sender_uid, plaintext, timestamp)

            active_uid = ui_callbacks["get_active_uid"]()
            if active_uid and str(active_uid) == str(sender_uid):
                if ui_callbacks["on_message"]:
                    ui_callbacks["on_message"](msg_tuple)
            return

    # Fallback: Plaintext message (backward compatibility)
    _ensure_contact_and_notify(state["uid"], sender_uid)

    msg_tuple = save_local_message(state["uid"], sender_uid, sender_uid, content, timestamp)
    active_uid = ui_callbacks["get_active_uid"]()
    if active_uid and str(active_uid) == str(sender_uid):
        if ui_callbacks["on_message"]:
            ui_callbacks["on_message"](msg_tuple)

def save_local_message(own_uid, chat_uid, sender_uid, msg_content, timestamp=None): # Saves a message to the local SQLite database for this user. Returns a tuple of (msg_content, sender_uid, timestamp).
    if timestamp is None:
        timestamp = time.time()
    with sqlite3.connect(get_db_path(own_uid), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO local_messages (chat_uid, sender_uid, msg_content, timestamp)
            VALUES (?, ?, ?, ?)
        ''', (str(chat_uid), str(sender_uid), str(msg_content), float(timestamp)))
        conn.commit()
    return (str(msg_content), str(sender_uid), float(timestamp))

def ensure_contact_exists(own_uid, contact_uid, default_nickname=None): # Automatically adds a contact if we receive a message from someone new.
    if not default_nickname:
        default_nickname = f"User {contact_uid}"
    with sqlite3.connect(get_db_path(own_uid), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT uid FROM contacts WHERE uid = ?', (str(contact_uid),))
        if not cursor.fetchone():
            cursor.execute('INSERT INTO contacts (uid, nickname) VALUES (?, ?)',
                           (str(contact_uid), default_nickname))
            conn.commit()
            return True
    return False

def save_session(uid, password): # Saves the current session to session.json in the Chaff data directory for auto-login.
    try:
        with open(get_session_path(), "w", encoding="utf-8") as f:
            json.dump({"uid": str(uid), "password": str(password)}, f)
    except Exception:
        pass

def clear_session(): # Deletes the persistent session file to log out the user.
    session_path = get_session_path()
    if os.path.exists(session_path):
        try:
            os.remove(session_path)
        except Exception:
            pass

def is_loggedin(): # Called by Interface.py on startup. Returns (1, uid, pwd) or (0, '', '').
    session_path = get_session_path()
    if os.path.exists(session_path):
        try:
            with open(session_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                uid = data.get("uid", "")
                pwd = data.get("password", "")
                if uid and pwd:
                    return (1, str(uid), str(pwd))
        except Exception:
            pass
    return (0, "", "")

def receive_loop(sock, rfile): # Runs in a background thread to read framed NDJSON server messages for the active socket.
    global is_running, client_socket
    try:
        while is_running and client_socket is sock:
            frame = recv_json_frame(rfile)
            if frame is None:
                break
            if not isinstance(frame, dict):
                continue

            frame_type = frame.get("type")
            if frame_type == "closed":
                break
            elif frame_type == "message":
                sender_uid = frame.get("sender_id")
                content = frame.get("msg_content", "")
                ts = frame.get("timestamp")
                handle_incoming_payload(sender_uid, content, ts if ts is not None else time.time())
            elif frame_type == "error":
                print(f"Server error: {frame.get('message')}")
    except (OSError, ConnectionResetError, ValueError, json.JSONDecodeError):
        pass
    except Exception as e:
        print(f"Error in receive_loop: {e}")
    finally:
        if client_socket is sock:
            is_running = False

def disconnect(): # Closes any active socket/reader and resets in-memory session state without deleting session.json.
    global client_socket, client_rfile, is_running
    is_running = False

    sock = client_socket
    rfile = client_rfile
    client_socket = None
    client_rfile = None

    if sock:
        try:
            if state["uid"] and state["sessionkey"]:
                close_payload = {
                    "msg_type": 100,
                    "receipient_id": 0,
                    "uid": int(state["uid"]),
                    "msg_content": "close",
                    "timestamp": int(time.time()),
                    "sessionkey": int(state["sessionkey"])
                }
                send_json_frame(sock, close_payload, lock=send_lock)
        except Exception:
            pass
    if rfile:
        try:
            rfile.close()
        except Exception:
            pass
    if sock:
        try:
            sock.close()
        except Exception:
            pass

    state["uid"] = None
    state["sessionkey"] = None
    state["private_key"] = None
    state["public_key"] = None
    state["chat_keys"] = {}
    state["chat_key_meta"] = {}
    state["public_keys"] = {}
    state["last_rekey_req"] = {}

def check_login(own_uid, own_password): # Authenticates over NDJSON, loads local DB/keys, acknowledges unread backlog, and starts receive_loop. Returns 1 on success, 0 on failure.
    global client_socket, client_rfile, is_running, recv_thread

    try:
        uid_int = int(str(own_uid).strip())
    except ValueError:
        return 0

    disconnect() # Clean up any leftover connection without clearing saved session.json

    sock = None
    rfile = None
    try:
        sock = create_connection()
        rfile = sock.makefile("rb")

        auth_payload = {
            "msg_type": 0,
            "receipient_id": 0,
            "uid": uid_int,
            "msg_content": own_password,
            "timestamp": int(time.time()),
            "sessionkey": 0
        }
        send_json_frame(sock, auth_payload)
        resp = recv_json_frame(rfile)
        if not isinstance(resp, dict) or resp.get("type") != "login_result":
            rfile.close()
            sock.close()
            return 0

        sessionkey = int(resp.get("sessionkey") or 0)
        if sessionkey == 0:
            rfile.close()
            sock.close()
            return 0

        unread_messages = resp.get("unread") or []

        # Login Succeeded
        client_socket = sock
        client_rfile = rfile
        state["uid"] = str(uid_int)
        state["sessionkey"] = sessionkey

        # Prepare local database and crypto keys
        init_local_db(state["uid"])
        init_keys(state["uid"])

        # Process offline backlog and acknowledge only successfully processed message IDs
        ack_ids = []
        for item in unread_messages:
            if not isinstance(item, dict):
                continue
            try:
                msg_id = item.get("id")
                s_uid = str(item.get("sender_id"))
                msg_content = item.get("msg_content", "")
                timestamp = item.get("timestamp")
                handle_incoming_payload(s_uid, msg_content, timestamp)
                if isinstance(msg_id, int) and not isinstance(msg_id, bool) and msg_id > 0:
                    ack_ids.append(msg_id)
            except Exception as e:
                print(f"Error processing unread item: {e}")

        if ack_ids:
            send_unread_ack(ack_ids)

        save_session(state["uid"], own_password)

        # Start independent background receiver thread reusing the same buffered rfile
        is_running = True
        recv_thread = threading.Thread(target=receive_loop, args=(sock, rfile), daemon=True)
        recv_thread.start()

        # Request missing keys for contacts if needed
        for _, c_uid in get_open_chats():
            if c_uid not in state["chat_keys"]:
                req_msg = json.dumps({"type": "key_req", "pubkey": state.get("public_key")})
                send_raw_payload(c_uid, req_msg)

        return 1

    except Exception as e:
        print(f"Login connection error: {e}")
        if rfile:
            try:
                rfile.close()
            except Exception:
                pass
        if sock:
            try:
                sock.close()
            except Exception:
                pass
        return 0

def sign_up(new_password, invite_code): # Called by Interface.sign_up_if(new_password, invite_code). Returns 1 on success, 2 on invalid invite code.
    if VALID_INVITE_CODES is not None:
        if invite_code not in VALID_INVITE_CODES:
            return 2

    temp_sock = None
    rfile = None
    try:
        temp_sock = create_connection()
        rfile = temp_sock.makefile("rb")

        signup_payload = {
            "msg_type": 0,
            "receipient_id": 0,
            "uid": 0,
            "msg_content": new_password,
            "timestamp": int(time.time()),
            "sessionkey": 0
        }
        send_json_frame(temp_sock, signup_payload)
        resp = recv_json_frame(rfile)
        rfile.close()
        temp_sock.close()

        if isinstance(resp, dict) and resp.get("type") == "signup_result":
            uid_val = int(resp.get("uid") or 0)
            if uid_val > 0:
                state["latest_created_uid"] = uid_val
                return 1
        return 2

    except Exception as e:
        print(f"Sign up error: {e}")
        if rfile:
            try:
                rfile.close()
            except Exception:
                pass
        if temp_sock:
            try:
                temp_sock.close()
            except Exception:
                pass
        return 2

def get_last_created_uid(): # Helper for Interface.py to retrieve the newly generated UID.
    return state.get("latest_created_uid")

def logout(): # Called by Interface.logout_if(). Disconnects and clears persistent session.json.
    disconnect()
    clear_session()

def get_open_chats(): # Called by Interface.build_chats(). Returns list of (nickname, uid) tuples.
    if not state["uid"]:
        return []
    with sqlite3.connect(get_db_path(state["uid"]), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT nickname, uid FROM contacts ORDER BY nickname ASC')
        rows = cursor.fetchall()
    return [(row[0], str(row[1])) for row in rows]

def get_chats_if(): # Called by Interface.get_chats_if(). Returns list of (nickname, uid) tuples.
    return get_open_chats()

def total_messages(chat_uid): # Called by Interface.load_messages_if(chat_uid, page). Returns total number of stored messages for chat_uid.
    if not state["uid"] or not chat_uid:
        return 0
    with sqlite3.connect(get_db_path(state["uid"]), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute(
            'SELECT COUNT(*) FROM local_messages WHERE chat_uid = ?',
            (str(chat_uid),)
        )
        row = cursor.fetchone()
    return int(row[0]) if row else 0

def load_messages(chat_uid, first_msg, last_msg): # Called by Interface.load_messages_if(chat_uid, page). Returns list of (text, sender_uid, timestamp) tuples for the 1-based inclusive range [first_msg, last_msg].
    if not state["uid"] or not chat_uid:
        return []
    start = max(1, int(first_msg))
    end = int(last_msg)
    if end < start:
        return []
    offset = start - 1
    limit = end - start + 1
    with sqlite3.connect(get_db_path(state["uid"]), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT msg_content, sender_uid, timestamp 
            FROM local_messages 
            WHERE chat_uid = ? 
            ORDER BY timestamp ASC, id ASC
            LIMIT ? OFFSET ?
        ''', (str(chat_uid), limit, offset))
        rows = cursor.fetchall()
    return [(row[0], str(row[1]), row[2]) for row in rows]

def send_message(outgoing_message, recipient): # Called by Interface.send_message_if(outgoing_message, recipient). Encrypts and sends or queues the message, saves locally, and updates UI.
    global client_socket
    if not recipient or not outgoing_message or not state["uid"] or not client_socket:
        return None

    recipient_str = str(recipient).strip()
    now = time.time()

    # 1. Check if we already have the Fernet key ready
    f_key = state["chat_keys"].get(recipient_str)
    if f_key:
        try:
            cipher = RSA.fernet_encrypt(f_key, outgoing_message)
            payload_str = json.dumps({"type": "chat_msg", "payload": cipher})
            send_raw_payload(recipient_str, payload_str)
        except Exception as e:
            print(f"Error encrypting message: {e}")
            return None
    else:
        # 2. Check if we have recipient's RSA Public Key
        pubkey_pem = state["public_keys"].get(recipient_str)
        if pubkey_pem:
            try:
                new_f_key = issue_new_fernet_key(state["uid"], recipient_str, pubkey_pem)
                cipher = RSA.fernet_encrypt(new_f_key, outgoing_message)
                payload_str = json.dumps({"type": "chat_msg", "payload": cipher})
                send_raw_payload(recipient_str, payload_str)
            except Exception as e:
                print(f"Error performing key setup: {e}")
                return None
        else:
            # 3. Queue message in SQLite only (single source of truth) and request recipient's Public Key
            save_pending_message(state["uid"], recipient_str, outgoing_message)

            if state.get("public_key"):
                pub_msg = json.dumps({"type": "pubkey", "payload": state["public_key"]})
                send_raw_payload(recipient_str, pub_msg)
            req_msg = json.dumps({"type": "key_req", "pubkey": state.get("public_key")})
            send_raw_payload(recipient_str, req_msg)

    # Save to local SQLite database (plain text for local display)
    msg_tuple = save_local_message(state["uid"], recipient_str, state["uid"], outgoing_message, now)

    # Immediately push to UI so the sender sees their message right away
    if ui_callbacks["on_message"]:
        ui_callbacks["on_message"](msg_tuple)

    return msg_tuple

def add_contact(uid, nickname): # Called by Interface.add_contact_if(uid, nickname). Returns 1 on success, 2 if already exists, 3 if UID invalid.
    uid_str = str(uid).strip()
    nickname_str = str(nickname).strip()

    if not uid_str.isdigit():
        return 3

    if state["uid"] and uid_str == str(state["uid"]):
        return 2

    if not state["uid"]:
        return 3

    with sqlite3.connect(get_db_path(state["uid"]), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT uid FROM contacts WHERE uid = ?', (uid_str,))
        if cursor.fetchone():
            return 2  # Already exists

        cursor.execute('INSERT INTO contacts (uid, nickname) VALUES (?, ?)', (uid_str, nickname_str))
        conn.commit()

    # Initiate key exchange: send our Public Key (PEM) and request theirs
    if client_socket and state.get("public_key"):
        pub_msg = json.dumps({"type": "pubkey", "payload": state["public_key"]})
        send_raw_payload(uid_str, pub_msg)
        req_msg = json.dumps({"type": "key_req", "pubkey": state["public_key"]})
        send_raw_payload(uid_str, req_msg)

    return 1

def Username_Changes(Changes): # Updates contact nicknames in local SQLite DB from an iterable of (uid, new_username) pairs.
    if not state["uid"] or not Changes:
        return 0

    updated = 0
    with sqlite3.connect(get_db_path(state["uid"]), timeout=10.0) as conn:
        cursor = conn.cursor()
        for entry in Changes:
            if not isinstance(entry, (tuple, list)) or len(entry) != 2:
                continue
            uid_str = str(entry[0]).strip()
            nickname_str = str(entry[1]).strip()
            if not uid_str or not nickname_str:
                continue
            cursor.execute(
                'UPDATE contacts SET nickname = ? WHERE uid = ?',
                (nickname_str, uid_str)
            )
            updated += cursor.rowcount
        conn.commit()

    if updated > 0 and ui_callbacks["on_new_chat"]:
        ui_callbacks["on_new_chat"]()

    return updated

def save_pw(old_pw, new_pw):
    if not state["uid"] or not state["sessionkey"]:
        return False
    content = [old_pw, new_pw]
    try:
        sock = create_connection()
        rfile = sock.makefile("rb")
        payload = {
            "msg_type": 0,
            "receipient_id": 0,
            "uid": int(state["uid"]),
            "msg_content": content,
            "timestamp": int(time.time()),
            "sessionkey": int(state["sessionkey"])
        }
        send_json_frame(sock, payload)
        resp = recv_json_frame(rfile)
        result = resp.get('result', 0)
        if result == 0:
            save_session(state["uid"], new_pw)
        print(f"pw_save result: {result}")
        return result
    except Exception as e:
        print(e)

def get_style(style_type):
    key = str(style_type).strip()
    default_val = DEFAULT_STYLES.get(key, "")
    if key == "theme":
        default_val = json.loads(default_val)
        default_val = (default_val[0], default_val[1])
    if not state["uid"] or not key:
        return default_val

    with sqlite3.connect(get_db_path(state["uid"]), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute(
            'SELECT style_value FROM user_styles WHERE style_type = ?',
            (key,)
        ) 
        row = cursor.fetchone()

    if row and row[0] is not None:
        val = str(row[0]).strip()
        if key == "theme":
            val = json.loads(val)
            if not isinstance(val, list) or len(val) != 2:
                return default_val
            val = (val[0], val[1])
        if val:
            if key == "text_size":
                try:
                    if int(val) > 0:
                        return val
                except ValueError:
                    return default_val
                return default_val
            return val
    return default_val

def save_style(style_type, value):
    key = str(style_type).strip() if style_type is not None else ""
    if not state["uid"] or not key or value is None:
        return False

    if key == "theme":
        val = json.dumps(value)
    else:
        val = str(value).strip()
        if not val:
            return False
    if key == "text_size":
        try:
            if int(val) <= 0:
                return False
        except ValueError:
            return False

    with sqlite3.connect(get_db_path(state["uid"]), timeout=10.0) as conn:
        cursor = conn.cursor()
        cursor.execute(
            'INSERT OR REPLACE INTO user_styles (style_type, style_value) VALUES (?, ?)',
            (key, val)
        )
        conn.commit()
    return True
