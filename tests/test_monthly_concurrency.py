"""Local monthly writers serialize read/modify/write without lost updates."""
import multiprocessing
import os
from pathlib import Path
import queue
import select
import tempfile
import threading
import unittest
from unittest.mock import patch


def _writer(root, person, exercise, reached_read, release, result, hold):
    # Spawned processes import paths only after configuring their isolated root.
    os.environ["WORKOUT_TRACKER_ROOT"] = root
    from shared import monthly_csv_upsert

    read = monthly_csv_upsert._read_csv_rows

    def observe(path):
        rows = read(path)
        reached_read.put(exercise)
        if hold and not release.wait(10):
            raise RuntimeError("test did not release first writer")
        return rows

    row = {"date": "2026-05-04", "num": 1, "exercise": exercise,
           "set": 1, "reps": 8, "kg": 20}
    try:
        with patch.object(monthly_csv_upsert, "_read_csv_rows", observe):
            result.put((exercise, monthly_csv_upsert.upsert_rows(person, "2026.05", [row])))
    except BaseException as exc:
        result.put((exercise, repr(exc)))


def _hold_monthly_lock(root, ready, release):
    os.environ["WORKOUT_TRACKER_ROOT"] = root
    from shared.monthly_lock import monthly_directory_lock
    from shared.person_paths import monthly_dir
    with monthly_directory_lock(monthly_dir("Person"), create=True):
        ready.put("locked")
        if not release.wait(10):
            raise RuntimeError("test did not release lock")


def _monthly_operation(root, operation, ready, results):
    os.environ["WORKOUT_TRACKER_ROOT"] = root
    from shared.canonicalize_logs import main as clean_names
    from shared.maintain import fix_distance_units
    from shared.monthly_csv import (canonicalize_monthly_csv, upsert_monthly_cardio,
                                    upsert_monthly_strength_session, upsert_rows)
    calls = {
        "manual": lambda: upsert_rows("Person", "2026.05", [{
            "date": "2026-05-04", "num": 1, "exercise": "Barbell Row", "set": 1, "reps": 8, "kg": 20}]),
        "cardio": lambda: upsert_monthly_cardio("Person", [{
            "date": "2026-05-04", "exercise": "Running", "duration_min": 30}], allow_past_months=True),
        "strength_import": lambda: upsert_monthly_strength_session("Person", [{
            "date": "2026-05-04", "avg_hr": 110}], allow_past_months=True),
        "canonicalize": lambda: canonicalize_monthly_csv("Person", "2026.05"),
        "clean_names": lambda: clean_names("Person"),
        "fix_distance": lambda: fix_distance_units("Person"),
    }
    ready.put("started")
    try:
        calls[operation]()
        results.put("completed")
    except BaseException as exc:
        results.put(repr(exc))


class MonthlyConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ctx = multiprocessing.get_context("spawn")

    def _run_pair(self, second_person):
        read_events = self.ctx.Queue()
        results = self.ctx.Queue()
        release = self.ctx.Event()
        first = self.ctx.Process(target=_writer, args=(
            str(self.root), "Person", "Flat Barbell Bench Press", read_events, release, results, True))
        second = self.ctx.Process(target=_writer, args=(
            str(self.root), second_person, "Barbell Row", read_events, release, results, False))
        first.start()
        try:
            self.assertEqual(read_events.get(timeout=10), "Flat Barbell Bench Press")
            second.start()
            if second_person == "Person":
                # The first process has read but not written. A competing writer
                # must wait before reading; otherwise it writes a stale view.
                with self.assertRaises(queue.Empty):
                    read_events.get(timeout=0.5)
                release.set()
                self.assertEqual(read_events.get(timeout=10), "Barbell Row")
            else:
                # A different person's tracker is not blocked by this operation.
                self.assertEqual(read_events.get(timeout=10), "Barbell Row")
                release.set()
            outcomes = dict(results.get(timeout=10) for _ in range(2))
            self.assertEqual(outcomes["Flat Barbell Bench Press"]["added"], 1)
            self.assertEqual(outcomes["Barbell Row"]["added"], 1)
        finally:
            release.set()
            for process in (first, second):
                if process.pid is not None:
                    process.join(timeout=10)
                    if process.is_alive():
                        process.terminate()
                        process.join()
                    self.assertEqual(process.exitcode, 0)
            read_events.close()
            results.close()
        return self.root / "Person/data/monthly/2026.05.csv"

    def test_same_person_writers_do_not_lose_either_update(self):
        path = self._run_pair("Person")
        content = path.read_text()
        self.assertIn("Flat Barbell Bench Press", content)
        self.assertIn("Barbell Row", content)
        self.assertFalse(path.with_suffix(".csv.tmp").exists())

    def test_case_aliases_serialize_even_before_tracker_creation(self):
        # On case-insensitive APFS, different spellings name the same tracker;
        # applying this conservative normalization on all filesystems also
        # covers a not-yet-created directory consistently.
        from shared.monthly_lock import monthly_directory_lock
        first = self.root / "Person/data/monthly"
        alias = self.root / "PERSON/data/monthly"
        entered = threading.Event()

        def acquire_alias():
            with monthly_directory_lock(alias):
                entered.set()

        with monthly_directory_lock(first):
            thread = threading.Thread(target=acquire_alias)
            thread.start()
            self.assertFalse(entered.wait(0.3))
        thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertTrue(entered.is_set())

    def test_different_people_can_write_in_parallel(self):
        path = self._run_pair("OtherPerson")
        self.assertIn("Flat Barbell Bench Press", path.read_text())
        self.assertIn("Barbell Row", (self.root / "OtherPerson/data/monthly/2026.05.csv").read_text())

    def test_dry_run_does_not_create_a_tracker_and_exception_releases_lock(self):
        from shared.monthly_csv import upsert_rows
        row = {"date": "2026-05-04", "num": 1, "exercise": "Barbell Row",
               "set": 1, "reps": 8, "kg": 20}
        with patch("shared.person_paths.WORKOUT_TRACKER_ROOT", self.root):
            self.assertEqual(upsert_rows("Person", "2026.05", [row], dry_run=True)["added"], 1)
            self.assertFalse((self.root / "Person").exists())
            with self.assertRaises(ValueError):
                upsert_rows("Person", "2026.05", [{**row, "set_role": "invalid"}])
            self.assertEqual(upsert_rows("Person", "2026.05", [row])["added"], 1)

    def test_existing_only_noops_do_not_create_a_tracker(self):
        from datetime import date
        from shared.canonicalize_logs import main as clean_names
        from shared.maintain import fix_distance_units
        from shared.monthly_csv import (canonicalize_monthly_csv, upsert_monthly_cardio,
                                        upsert_monthly_strength_session)
        with patch("shared.person_paths.WORKOUT_TRACKER_ROOT", self.root):
            canonicalize_monthly_csv("Person", "2026.05")
            clean_names("Person")
            fix_distance_units("Person")
            upsert_monthly_strength_session("Person", [{"date": "2026-05-05", "avg_hr": 123}],
                                            allow_past_months=True)
            upsert_monthly_cardio("Person", [{"date": "1990-01-01", "exercise": "Running",
                                               "duration_min": 5}], today_d=date(2026, 1, 1))
            self.assertFalse((self.root / "Person").exists())

    @unittest.skipUnless(hasattr(os, "fork"), "requires POSIX fork")
    def test_child_of_lock_owner_waits_and_can_unwind_inherited_context(self):
        from shared.monthly_lock import monthly_directory_lock
        directory = self.root / "Person/data/monthly"
        read_fd, write_fd = os.pipe()
        child = None
        try:
            with monthly_directory_lock(directory):
                child = os.fork()
                if child == 0:
                    os.close(read_fd)
                    try:
                        with monthly_directory_lock(directory):
                            os.write(write_fd, b"A")
                    except BaseException:
                        os._exit(2)
                else:
                    os.close(write_fd)
                    self.assertFalse(select.select([read_fd], [], [], 0.4)[0])
            if child == 0:
                # Exiting the parent's inherited context must not unlock the
                # parent or fail on the descriptor closed by at-fork cleanup.
                os.write(write_fd, b"B")
                os._exit(0)
            self.assertTrue(select.select([read_fd], [], [], 5)[0])
            received = os.read(read_fd, 1)
            self.assertTrue(select.select([read_fd], [], [], 5)[0])
            received += os.read(read_fd, 1)
            self.assertEqual(received, b"AB")
            _, status = os.waitpid(child, 0)
            child = None
            self.assertEqual(os.waitstatus_to_exitcode(status), 0)
        finally:
            if child:
                os.kill(child, 9)
                os.waitpid(child, 0)
            os.close(read_fd)

    @unittest.skipUnless(hasattr(os, "fork"), "requires POSIX fork")
    def test_child_does_not_inherit_vanished_thread_lock(self):
        from shared.monthly_lock import monthly_directory_lock
        directory = self.root / "Person/data/monthly"
        acquired, release = threading.Event(), threading.Event()

        def holder():
            with monthly_directory_lock(directory):
                acquired.set()
                release.wait(10)

        thread = threading.Thread(target=holder)
        thread.start()
        self.assertTrue(acquired.wait(5))
        read_fd, write_fd = os.pipe()
        child = os.fork()
        if child == 0:
            os.close(read_fd)
            try:
                with monthly_directory_lock(directory):
                    os.write(write_fd, b"A")
                os._exit(0)
            except BaseException:
                os._exit(2)
        os.close(write_fd)
        try:
            self.assertFalse(select.select([read_fd], [], [], 0.4)[0])
            release.set()
            thread.join(5)
            self.assertFalse(thread.is_alive())
            self.assertTrue(select.select([read_fd], [], [], 5)[0])
            self.assertEqual(os.read(read_fd, 1), b"A")
            _, status = os.waitpid(child, 0)
            child = None
            self.assertEqual(os.waitstatus_to_exitcode(status), 0)
        finally:
            release.set()
            thread.join(5)
            if child:
                os.kill(child, 9)
                os.waitpid(child, 0)
            os.close(read_fd)

    def test_imports_and_maintenance_share_the_writer_lock(self):
        for operation in ("manual", "cardio", "strength_import", "canonicalize", "clean_names", "fix_distance"):
            with self.subTest(operation=operation):
                ready, results = self.ctx.Queue(), self.ctx.Queue()
                release = self.ctx.Event()
                holder = self.ctx.Process(target=_hold_monthly_lock, args=(str(self.root), ready, release))
                writer = self.ctx.Process(target=_monthly_operation, args=(str(self.root), operation, ready, results))
                holder.start()
                try:
                    self.assertEqual(ready.get(timeout=10), "locked")
                    writer.start()
                    self.assertEqual(ready.get(timeout=10), "started")
                    with self.assertRaises(queue.Empty):
                        results.get(timeout=0.25)
                    release.set()
                    self.assertEqual(results.get(timeout=10), "completed")
                finally:
                    release.set()
                    for process in (holder, writer):
                        if process.pid is not None:
                            process.join(timeout=10)
                            if process.is_alive():
                                process.terminate()
                                process.join()
                            self.assertEqual(process.exitcode, 0)
                    ready.close()
                    results.close()


if __name__ == "__main__":
    unittest.main()
