#!/usr/bin/env python3

import os
import shutil
import hashlib
import json
import time
from datetime import datetime

SUBMISSIONS_DIR = "Submissions"
LOG_FILE = "submission_log.txt"
DB_FILE = "submissions_db.txt"
STATE_FILE = "account_state.json"

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = {".pdf", ".docx"}

# Credenciales de prueba para la simulación de login
# Puedes cambiarlas por las que quieras usar en tus capturas
VALID_USERS = {
    "s12345": "goal123",
    "s23456": "match456",
    "s34567": "league789"
}


def timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ensure_environment():
    os.makedirs(SUBMISSIONS_DIR, exist_ok=True)

    for file_name in [LOG_FILE, DB_FILE]:
        if not os.path.exists(file_name):
            with open(file_name, "w", encoding="utf-8"):
                pass

    if not os.path.exists(STATE_FILE):
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f)


def log_event(student_id, filename, status):
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(
            f"{timestamp()} | StudentID={student_id} | "
            f"Filename={filename} | Status={status}\n"
        )


def pause():
    input("\nPress Enter to continue...")


def load_submissions():
    submissions = []

    if not os.path.exists(DB_FILE):
        return submissions

    with open(DB_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            parts = line.split("|")
            if len(parts) != 6:
                continue

            submissions.append({
                "student_id": parts[0],
                "original_filename": parts[1],
                "stored_filename": parts[2],
                "sha256": parts[3],
                "size": int(parts[4]),
                "submitted_at": parts[5]
            })

    return submissions


def append_submission(record):
    with open(DB_FILE, "a", encoding="utf-8") as f:
        f.write(
            f"{record['student_id']}|{record['original_filename']}|"
            f"{record['stored_filename']}|{record['sha256']}|"
            f"{record['size']}|{record['submitted_at']}\n"
        )


def load_account_state():
    if not os.path.exists(STATE_FILE):
        return {}

    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def save_account_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def sha256_file(file_path):
    hasher = hashlib.sha256()

    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)

    return hasher.hexdigest()


def get_extension(file_path):
    return os.path.splitext(file_path)[1].lower()


def validate_file(file_path):
    if not os.path.isfile(file_path):
        return False, "File does not exist."

    ext = get_extension(file_path)
    if ext not in ALLOWED_EXTENSIONS:
        return False, "Invalid file format. Only .pdf and .docx are allowed."

    size = os.path.getsize(file_path)
    if size > MAX_FILE_SIZE:
        return False, "File is larger than 5MB."

    return True, "Valid file."


def has_duplicate_filename(filename, submissions):
    filename = filename.lower()
    for submission in submissions:
        if submission["original_filename"].lower() == filename:
            return True
    return False


def has_duplicate_content(file_hash, submissions):
    for submission in submissions:
        if submission["sha256"] == file_hash:
            return True
    return False


def submit_assignment():
    print("\n========== SUBMIT ASSIGNMENT ==========")

    student_id = input("Enter student ID: ").strip()
    if not student_id:
        print("Student ID cannot be empty.")
        log_event("UNKNOWN", "-", "Submission rejected: empty student ID")
        return

    file_path = input("Enter full file path: ").strip()
    if not file_path:
        print("File path cannot be empty.")
        log_event(student_id, "-", "Submission rejected: empty file path")
        return

    is_valid, message = validate_file(file_path)
    filename = os.path.basename(file_path) if file_path else "-"

    if not is_valid:
        print(message)
        log_event(student_id, filename, f"Submission rejected: {message}")
        return

    submissions = load_submissions()
    file_hash = sha256_file(file_path)
    file_size = os.path.getsize(file_path)

    if has_duplicate_filename(filename, submissions):
        print("Duplicate filename detected. Submission rejected.")
        log_event(student_id, filename, "Submission rejected: duplicate filename")
        return

    if has_duplicate_content(file_hash, submissions):
        print("Identical file content already submitted. Submission rejected.")
        log_event(student_id, filename, "Submission rejected: duplicate content")
        return

    stored_filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
    destination = os.path.join(SUBMISSIONS_DIR, stored_filename)

    try:
        shutil.copy2(file_path, destination)
    except OSError as e:
        print(f"Error while copying file: {e}")
        log_event(student_id, filename, f"Submission failed: copy error")
        return

    record = {
        "student_id": student_id,
        "original_filename": filename,
        "stored_filename": stored_filename,
        "sha256": file_hash,
        "size": file_size,
        "submitted_at": timestamp()
    }

    append_submission(record)
    print("Submission accepted successfully.")
    log_event(student_id, filename, "Submission accepted")


def check_if_already_submitted():
    print("\n========== CHECK SUBMISSION ==========")
    query = input("Enter filename or full file path: ").strip()

    if not query:
        print("Input cannot be empty.")
        return

    submissions = load_submissions()

    if os.path.isfile(query):
        filename = os.path.basename(query)
        file_hash = sha256_file(query)

        found_name = any(
            s["original_filename"].lower() == filename.lower()
            for s in submissions
        )
        found_hash = any(
            s["sha256"] == file_hash
            for s in submissions
        )

        if found_name and found_hash:
            print("Yes. This exact file has already been submitted.")
        elif found_name:
            print("A file with the same filename has already been submitted.")
        elif found_hash:
            print("A file with identical content has already been submitted.")
        else:
            print("No matching submission found.")
    else:
        filename = os.path.basename(query)
        found = any(
            s["original_filename"].lower() == filename.lower()
            for s in submissions
        )

        if found:
            print("Yes. A submission with that filename exists.")
        else:
            print("No submission found with that filename.")


def list_submitted_assignments():
    print("\n========== LIST OF SUBMITTED ASSIGNMENTS ==========")
    submissions = load_submissions()

    if not submissions:
        print("No submissions recorded yet.")
        return

    print(
        f"{'STUDENT ID':<12} {'FILENAME':<30} {'SIZE(B)':<10} {'SUBMITTED AT':<20}"
    )
    print("-" * 78)

    for submission in submissions:
        print(
            f"{submission['student_id']:<12} "
            f"{submission['original_filename']:<30} "
            f"{submission['size']:<10} "
            f"{submission['submitted_at']:<20}"
        )


def get_user_state(state, student_id):
    if student_id not in state:
        state[student_id] = {
            "failed_attempts": 0,
            "locked": False,
            "recent_attempts": []
        }
    return state[student_id]


def prune_old_attempts(attempts):
    now = time.time()
    return [t for t in attempts if now - t <= 60]


def simulate_login_attempt():
    print("\n========== SIMULATE LOGIN ATTEMPT ==========")
    print("Demo users:")
    print("  s12345 / goal123")
    print("  s23456 / match456")
    print("  s34567 / league789")

    student_id = input("Enter student ID: ").strip()
    password = input("Enter password: ").strip()

    if not student_id:
        print("Student ID cannot be empty.")
        log_event("UNKNOWN", "-", "Login rejected: empty student ID")
        return

    state = load_account_state()
    user_state = get_user_state(state, student_id)

    user_state["recent_attempts"] = prune_old_attempts(user_state["recent_attempts"])
    repeated_within_60 = len(user_state["recent_attempts"]) >= 1

    # Registrar este intento en la ventana de 60 segundos
    user_state["recent_attempts"].append(time.time())

    if user_state["locked"]:
        print("This account is locked.")
        status = "Login blocked: account locked"
        if repeated_within_60:
            status += " + suspicious repeated attempts within 60 seconds"
            print("Warning: repeated login attempts detected within 60 seconds.")
        log_event(student_id, "-", status)
        save_account_state(state)
        return

    if repeated_within_60:
        print("Warning: repeated login attempts detected within 60 seconds.")
        log_event(student_id, "-", "Suspicious activity: repeated login attempts within 60 seconds")

    if student_id in VALID_USERS and VALID_USERS[student_id] == password:
        print("Login successful.")
        user_state["failed_attempts"] = 0
        log_event(student_id, "-", "Login successful")
    else:
        user_state["failed_attempts"] += 1

        if user_state["failed_attempts"] >= 3:
            user_state["locked"] = True
            print("Login failed. Account locked after three failed attempts.")
            log_event(student_id, "-", "Login failed: account locked after 3 failed attempts")
        else:
            print(
                f"Login failed. Failed attempts: {user_state['failed_attempts']}/3"
            )
            log_event(
                student_id,
                "-",
                f"Login failed: {user_state['failed_attempts']}/3"
            )

    save_account_state(state)


def exit_system():
    answer = input("Are you sure you want to exit? (Y/N): ").strip().upper()

    if answer == "Y":
        print("Bye.")
        return True
    elif answer == "N":
        print("Exit cancelled.")
        return False
    else:
        print("Invalid input. Please enter Y or N.")
        return False


def main():
    ensure_environment()

    while True:
        print("\n====================================================")
        print(" SECURE EXAM SUBMISSION AND ACCESS CONTROL SYSTEM ")
        print("====================================================")
        print("1. Submit an assignment")
        print("2. Check if a file has already been submitted")
        print("3. List all submitted assignments")
        print("4. Simulate login attempt")
        print("5. Bye")
        print("====================================================")

        choice = input("Choose an option: ").strip()

        if choice == "1":
            submit_assignment()
            pause()
        elif choice == "2":
            check_if_already_submitted()
            pause()
        elif choice == "3":
            list_submitted_assignments()
            pause()
        elif choice == "4":
            simulate_login_attempt()
            pause()
        elif choice == "5" or choice.lower() == "bye":
            if exit_system():
                break
        else:
            print("Invalid option. Please try again.")
            pause()


if __name__ == "__main__":
    main()
