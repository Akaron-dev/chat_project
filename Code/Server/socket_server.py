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
MAX_FRAME_BYTES = 16 * 1024 * 1024

active_clients = {}
active_clients_lock = threading.Lock()

class ClientConn: # Wraps a client socket with a buffered binary reader and a per-socket write lock.
    def __init__(self, sock): # Initializes the socket wrapper, buffered reader, and send lock.
        self.sock = sock
        self.rfile = sock.makefile("rb")
        self.lock = threading.Lock()

    def close(self): # Safely closes the buffered reader and underlying socket.
        try:
            self.rfile.close()
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass

def send_json_frame_unlocked(sock, payload): # Serializes a dict as compact NDJSON and sends all bytes without acquiring a lock.
    raw = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
    sock.sendall(raw)

def send_json_frame(conn, payload): # Sends an NDJSON frame safely under the connection's write lock.
    with conn.lock:
        send_json_frame_unlocked(conn.sock, payload)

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

def set_active_client(uid, conn): # Registers conn as the active session for uid and returns any superseded connection.
    with active_clients_lock:
        old_conn = active_clients.get(uid)
        active_clients[uid] = conn
    if old_conn is not conn:
        return old_conn
    return None

def get_active_client(uid): # Returns the active ClientConn for uid, or None if offline.
    with active_clients_lock:
        return active_clients.get(uid)

def remove_active_client(uid, conn): # Removes uid from active_clients only if it still points to conn.
    with active_clients_lock:
        if active_clients.get(uid) is conn:
            del active_clients[uid]

def close_superseded_conn(old_conn): # Shuts down and closes a replaced client socket outside all locks.
    if old_conn is None:
        return
    try:
        old_conn.sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        old_conn.sock.close()
    except OSError:
        pass

def init_db(db_dir=None): # Ensure the designated DB directory and schema exist, and align account_handling.DB_PATH.
    global DB_DIR, DB_PATH
    if db_dir is not None:
        DB_DIR = os.path.abspath(db_dir)
        DB_PATH = os.path.join(DB_DIR, "data.db")

    os.makedirs(DB_DIR, exist_ok=True)
    os.chdir(DB_DIR)
    account_handling.DB_PATH = DB_PATH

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

def run_server(host_ip='0.0.0.0', host_port=7567, db_dir=None): # Starts the blocking TCP server loop and spawns a thread per accepted client.
    init_db(db_dir=db_dir)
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

def start_server_background(host_ip='127.0.0.1', host_port=0, db_dir=None): # Starts the server in a daemon thread for testing and returns (server_sock, actual_port, stop_event, thread).
    init_db(db_dir=db_dir)
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((host_ip, host_port))
    server.listen()
    server.settimeout(0.2)
    actual_port = server.getsockname()[1]
    stop_event = threading.Event()

    def _accept_loop(): # Accepts incoming sockets until stop_event is set.
        try:
            while not stop_event.is_set():
                try:
                    client_socket, client_address = server.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                thread = threading.Thread(target=handle_client, args=(client_socket, client_address), daemon=True)
                thread.start()
        finally:
            try:
                server.close()
            except OSError:
                pass

    thread = threading.Thread(target=_accept_loop, daemon=True)
    thread.start()
    return server, actual_port, stop_event, thread

def handle_client(client_socket, client_address): # Processes framed NDJSON requests for one connected client until disconnect or close.
    conn = ClientConn(client_socket)
    current_uid = None
    try:
        while True:
            try:
                data = recv_json_frame(conn.rfile)
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
                break
            if data is None or not isinstance(data, dict):
                break

            msg_type = int(data.get('msg_type', -1))
            receipient_id = int(data.get('receipient_id', 0))
            uid = int(data.get('uid', 0))
            msg_content = data.get('msg_content', '')
            timestamp = int(data.get('timestamp', 0))
            sessionkey = int(data.get('sessionkey', 0))


            if msg_type != 0:
                safe_data = {
                    "msg_type": msg_type,
                    "receipient_id": receipient_id,
                    "uid": uid,
                    "msg_content": msg_content,
                    "timestamp": timestamp,
                    "sessionkey": "***",
                }
                print(safe_data)

            if msg_type == 0:
                if uid == 0:
                    new_uid = account_handling.create_account(msg_content)
                    send_json_frame(conn, {"type": "signup_result", "uid": new_uid})
                elif isinstance(msg_content, str):
                    sessionkey = account_handling.login(uid, msg_content)
                    if sessionkey == 0:
                        send_json_frame(conn, {"type": "login_result", "sessionkey": 0, "unread": []})
                    else:
                        current_uid = uid
                        old_conn = None
                        # Lock hierarchy: conn.lock wraps active_clients_lock so login_result precedes any live delivery
                        with conn.lock:
                            old_conn = set_active_client(uid, conn)
                            with sqlite3.connect(DB_PATH, timeout=10.0) as connection:
                                cursor = connection.cursor()
                                cursor.execute(
                                    'SELECT rowid, sender_id, msg_content, timestamp FROM messages WHERE receipient_id = ? ORDER BY rowid ASC',
                                    (uid,)
                                )
                                unread = cursor.fetchall()
                            unread_list = [
                                {"id": row[0], "sender_id": row[1], "msg_content": row[2], "timestamp": row[3]}
                                for row in unread
                            ]
                            send_json_frame_unlocked(conn.sock, {
                                "type": "login_result",
                                "sessionkey": sessionkey,
                                "unread": unread_list
                            })
                        if old_conn is not None:
                            close_superseded_conn(old_conn)
                elif uid != 0 and isinstance(msg_content, list):
                    result = account_handling.set_new_pw(uid, msg_content[0], msg_content[1])
                    send_json_frame(conn, {"result": result})

            elif msg_type == 100:
                if str(msg_content).lower() == 'close':
                    send_json_frame(conn, {"type": "closed"})
                    break
                else:
                    send_json_frame(conn, {"type": "error", "message": "Invalid request"})

            elif msg_type == 200:
                if account_handling.sessionkey_verification(uid, sessionkey):
                    current_uid = uid
                    if get_active_client(uid) is not conn:
                        old_conn = set_active_client(uid, conn)
                        if old_conn is not None:
                            close_superseded_conn(old_conn)

                    delivered_live = False
                    recipient_conn = get_active_client(receipient_id)
                    if recipient_conn is not None:
                        try:
                            send_json_frame(recipient_conn, {
                                "type": "message",
                                "sender_id": uid,
                                "msg_content": msg_content,
                                "timestamp": timestamp
                            })
                            delivered_live = True
                        except Exception:
                            remove_active_client(receipient_id, recipient_conn)
                            delivered_live = False

                    if not delivered_live:
                        with sqlite3.connect(DB_PATH, timeout=10.0) as connection:
                            cursor = connection.cursor()
                            cursor.execute(
                                'INSERT INTO messages (msg_type, receipient_id, sender_id, msg_content, timestamp) VALUES (?, ?, ?, ?, ?)',
                                (msg_type, receipient_id, uid, msg_content, timestamp)
                            )
                            connection.commit()

                    send_json_frame(conn, {
                        "type": "ack",
                        "status": "ok",
                        "receipient_id": receipient_id,
                        "delivered": "live" if delivered_live else "queued"
                    })
                else:
                    send_json_frame(conn, {"type": "error", "message": "Not authorized, login required"})

            elif msg_type == 201:
                if account_handling.sessionkey_verification(uid, sessionkey):
                    raw_ids = data.get("ack_ids", [])
                    ack_ids = []
                    if isinstance(raw_ids, list):
                        for item in raw_ids:
                            if isinstance(item, int) and not isinstance(item, bool) and item > 0:
                                ack_ids.append(item)
                    if ack_ids:
                        with sqlite3.connect(DB_PATH, timeout=10.0) as connection:
                            cursor = connection.cursor()
                            for i in range(0, len(ack_ids), 500):
                                chunk = ack_ids[i:i + 500]
                                placeholders = ",".join("?" for _ in chunk)
                                cursor.execute(
                                    f'DELETE FROM messages WHERE receipient_id = ? AND rowid IN ({placeholders})',
                                    [uid] + chunk
                                )
                            connection.commit()
                    send_json_frame(conn, {"type": "ack", "status": "ok", "acked": len(ack_ids)})
                else:
                    send_json_frame(conn, {"type": "error", "message": "Not authorized, login required"})

            else:
                send_json_frame(conn, {"type": "error", "message": "Invalid request type"})

    except (ConnectionResetError, BrokenPipeError, OSError):
        pass
    except Exception as e:
        print(f'Error when handling {e}')
    finally:
        if current_uid is not None:
            remove_active_client(current_uid, conn)
        conn.close()

if __name__ == '__main__':
    run_server()