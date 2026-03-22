#!/usr/bin/env python3

from collections import deque
from datetime import datetime
import os

QUEUE_FILE = "job_queue.txt"
COMPLETED_FILE = "completed_jobs.txt"
LOG_FILE = "scheduler_log.txt"
TIME_QUANTUM = 5


def timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ensure_files():
    for file_name in [QUEUE_FILE, COMPLETED_FILE, LOG_FILE]:
        if not os.path.exists(file_name):
            with open(file_name, "w", encoding="utf-8"):
                pass


def log_event(student_id, job_name, scheduling_type, result):
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(
            f"{timestamp()} | StudentID={student_id} | "
            f"Job={job_name} | Type={scheduling_type} | Result={result}\n"
        )


def safe_int(value):
    try:
        return int(value)
    except ValueError:
        return None


def load_jobs():
    jobs = []
    if not os.path.exists(QUEUE_FILE):
        return jobs

    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            parts = line.split("|")
            if len(parts) != 7:
                continue

            job = {
                "job_id": parts[0],
                "student_id": parts[1],
                "job_name": parts[2],
                "estimated_time": int(parts[3]),
                "remaining_time": int(parts[4]),
                "priority": int(parts[5]),
                "submitted_at": parts[6],
            }
            jobs.append(job)

    return jobs


def save_jobs(jobs):
    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(
                f"{job['job_id']}|{job['student_id']}|{job['job_name']}|"
                f"{job['estimated_time']}|{job['remaining_time']}|"
                f"{job['priority']}|{job['submitted_at']}\n"
            )


def append_completed_job(job, scheduling_type):
    with open(COMPLETED_FILE, "a", encoding="utf-8") as f:
        f.write(
            f"{job['job_id']}|{job['student_id']}|{job['job_name']}|"
            f"{job['estimated_time']}|{job['priority']}|"
            f"{scheduling_type}|{timestamp()}|Completed\n"
        )


def next_job_id():
    max_id = 0

    for file_name in [QUEUE_FILE, COMPLETED_FILE]:
        if not os.path.exists(file_name):
            continue

        with open(file_name, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue

                job_id = line.split("|")[0]
                if job_id.startswith("J"):
                    numeric = safe_int(job_id[1:])
                    if numeric is not None and numeric > max_id:
                        max_id = numeric

    return f"J{max_id + 1:03d}"


def pause():
    input("\nPress Enter to continue...")


def view_pending_jobs():
    jobs = load_jobs()

    print("\n========== PENDING FOOTBALL DATA JOBS ==========")
    if not jobs:
        print("No pending jobs in the queue.")
        return

    print(
        f"{'JOB ID':<8} {'STUDENT ID':<15} {'JOB NAME':<28} "
        f"{'EST(s)':<8} {'REM(s)':<8} {'PRIORITY':<8}"
    )
    print("-" * 85)

    for job in jobs:
        print(
            f"{job['job_id']:<8} {job['student_id']:<15} "
            f"{job['job_name']:<28} {job['estimated_time']:<8} "
            f"{job['remaining_time']:<8} {job['priority']:<8}"
        )


def submit_job():
    print("\n========== SUBMIT A FOOTBALL DATA JOB ==========")
    print("Examples: fetch_live_scores, update_match_stats, send_goal_alert")
    print("          refresh_league_table, generate_match_summary")

    student_id = input("Enter student ID: ").strip()
    if not student_id:
        print("Student ID cannot be empty.")
        return

    job_name = input("Enter job name: ").strip()
    if not job_name:
        print("Job name cannot be empty.")
        return

    estimated_time = safe_int(input("Enter estimated execution time (seconds): ").strip())
    if estimated_time is None or estimated_time <= 0:
        print("Estimated execution time must be a positive integer.")
        return

    priority = safe_int(input("Enter priority (1 to 10, where 10 is highest): ").strip())
    if priority is None or priority < 1 or priority > 10:
        print("Priority must be an integer between 1 and 10.")
        return

    job = {
        "job_id": next_job_id(),
        "student_id": student_id,
        "job_name": job_name,
        "estimated_time": estimated_time,
        "remaining_time": estimated_time,
        "priority": priority,
        "submitted_at": timestamp(),
    }

    jobs = load_jobs()
    jobs.append(job)
    save_jobs(jobs)

    print(f"\nJob submitted successfully: {job['job_id']} - {job['job_name']}")
    log_event(student_id, job_name, "SUBMISSION", "Job added to queue")


def rr_execution():
    jobs = load_jobs()

    print("\n========== ROUND ROBIN EXECUTION ==========")
    if not jobs:
        print("No pending jobs to process.")
        return

    queue = deque(jobs)
    execution_step = 1

    print(f"Time quantum: {TIME_QUANTUM} seconds\n")

    while queue:
        job = queue.popleft()
        slice_time = min(TIME_QUANTUM, job["remaining_time"])

        print(
            f"Step {execution_step}: Executing {job['job_id']} | "
            f"{job['job_name']} | Student {job['student_id']} | "
            f"Priority {job['priority']} | Slice = {slice_time}s"
        )

        job["remaining_time"] -= slice_time

        if job["remaining_time"] > 0:
            print(f"   Remaining time: {job['remaining_time']}s -> returned to queue")
            log_event(
                job["student_id"],
                job["job_name"],
                "ROUND ROBIN",
                f"Executed {slice_time}s slice; remaining {job['remaining_time']}s",
            )
            queue.append(job)
            save_jobs(list(queue))
        else:
            print("   Job completed")
            log_event(
                job["student_id"],
                job["job_name"],
                "ROUND ROBIN",
                "Execution completed",
            )
            append_completed_job(job, "ROUND ROBIN")
            save_jobs(list(queue))

        execution_step += 1

    print("\nAll jobs processed using Round Robin.")


def priority_execution():
    jobs = load_jobs()

    print("\n========== PRIORITY SCHEDULING EXECUTION ==========")
    if not jobs:
        print("No pending jobs to process.")
        return

    # Highest priority first. If equal priority, keep older job first.
    jobs.sort(
        key=lambda job: (
            -job["priority"],
            int(job["job_id"][1:]) if job["job_id"][1:].isdigit() else 999999
        )
    )

    execution_step = 1

    while jobs:
        job = jobs.pop(0)

        print(
            f"Step {execution_step}: Executing {job['job_id']} | "
            f"{job['job_name']} | Student {job['student_id']} | "
            f"Priority {job['priority']} | Time = {job['remaining_time']}s"
        )

        log_event(
            job["student_id"],
            job["job_name"],
            "PRIORITY",
            "Execution completed",
        )
        append_completed_job(job, "PRIORITY")
        save_jobs(jobs)

        execution_step += 1

    print("\nAll jobs processed using Priority Scheduling.")


def view_completed_jobs():
    print("\n========== COMPLETED JOBS ==========")

    if not os.path.exists(COMPLETED_FILE) or os.path.getsize(COMPLETED_FILE) == 0:
        print("No completed jobs recorded yet.")
        return

    print(
        f"{'JOB ID':<8} {'STUDENT ID':<15} {'JOB NAME':<28} "
        f"{'EST(s)':<8} {'PRIORITY':<8} {'TYPE':<14} {'STATUS':<10}"
    )
    print("-" * 105)

    with open(COMPLETED_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            parts = line.split("|")
            if len(parts) != 8:
                continue

            job_id, student_id, job_name, est_time, priority, sched_type, completed_at, status = parts

            print(
                f"{job_id:<8} {student_id:<15} {job_name:<28} "
                f"{est_time:<8} {priority:<8} {sched_type:<14} {status:<10}"
            )


def exit_system():
    answer = input("Are you sure you want to exit? (Y/N): ").strip().upper()

    if answer == "Y":
        print("Bye.")
        return True
    if answer == "N":
        print("Exit cancelled.")
        return False

    print("Invalid input. Please enter Y or N.")
    return False


def main():
    ensure_files()

    while True:
        print("\n======================================================")
        print(" REAL-TIME FOOTBALL DATA HPC JOB SCHEDULER ")
        print("======================================================")
        print("1. View pending jobs")
        print("2. Submit a job request")
        print("3. Process queue using Round Robin")
        print("4. Process queue using Priority Scheduling")
        print("5. View completed jobs")
        print("6. Bye")
        print("======================================================")

        choice = input("Choose an option: ").strip()

        if choice == "1":
            view_pending_jobs()
            pause()
        elif choice == "2":
            submit_job()
            pause()
        elif choice == "3":
            rr_execution()
            pause()
        elif choice == "4":
            priority_execution()
            pause()
        elif choice == "5":
            view_completed_jobs()
            pause()
        elif choice == "6" or choice.lower() == "bye":
            if exit_system():
                break
        else:
            print("Invalid option. Please try again.")
            pause()


if __name__ == "__main__":
    main()
