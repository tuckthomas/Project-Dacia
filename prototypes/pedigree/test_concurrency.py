"""Exercise sealing and concurrent writes using separate psql connections to a disposable trial DB."""
import subprocess
import sys
import time
import uuid
from contextlib import ExitStack


def main():
    # Extra arguments can identify a containerized psql (see README).
    psql = (sys.argv[1:] or ["psql"]) + ["-X", "-qAt", "-v", "ON_ERROR_STOP=1"]

    def execute(sql):
        result = subprocess.run(psql, input=sql, text=True, capture_output=True, timeout=15, check=True)
        return result.stdout.strip()

    def send(session, sql):
        session.stdin.write(sql + "\n")
        session.stdin.flush()

    def uid():
        return f"'{uuid.uuid4()}'"

    workspace, source, citation = uid(), uid(), uid()
    first, second, valid, repeatable, serializable = snapshots = [uid() for _ in range(5)]
    people = [uid() for _ in range(4)]
    snapshot_rows = ','.join(f"({workspace}, {snapshot}, {uid()}, 1)" for snapshot in snapshots)
    search_path = "SET search_path = pedigree_draft, pg_catalog; SET statement_timeout = '10s';"

    def link(snapshot, parent):
        return f"""INSERT INTO relationships
            (workspace_id, snapshot_id, relationship_id, parent_id, child_id, kind, status, citation_id)
            VALUES ({workspace}, {snapshot}, gen_random_uuid(), {parent}, {people[-1]},
                    'biological', 'accepted', {citation});"""

    execute(f"""{search_path}
        BEGIN;
        INSERT INTO workspaces VALUES ({workspace});
        INSERT INTO sources VALUES ({workspace}, {source}, 'Fictional concurrency source');
        INSERT INTO citations VALUES ({workspace}, {citation}, {source}, 'Generated');
        INSERT INTO persons SELECT {workspace}, id FROM unnest(ARRAY[{','.join(people)}]::uuid[]) AS id;
        INSERT INTO person_versions (workspace_id, person_id, revision, display_name, living_status)
            SELECT workspace_id, person_id, 1, 'Fictional', 'unknown' FROM persons WHERE workspace_id = {workspace};
        INSERT INTO pedigree_snapshots (workspace_id, snapshot_id, hypothesis_id, revision)
            VALUES {snapshot_rows};
        INSERT INTO snapshot_persons SELECT p.workspace_id, s.snapshot_id, p.person_id, p.revision
            FROM person_versions p JOIN pedigree_snapshots s USING (workspace_id)
            WHERE p.workspace_id = {workspace};
        {link(second, people[0])}
        {link(second, people[1])}
        COMMIT;""")

    def try_race(first_write, waiting_write, expected_error=None, isolation='READ COMMITTED'):
        with ExitStack() as sessions:
            def connection():
                process = sessions.enter_context(subprocess.Popen(
                    psql, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
                ))
                # Roll back any open transaction if an assertion fails.
                sessions.callback(process.terminate)
                return process

            holder, waiter = connection(), connection()
            send(holder, search_path + " BEGIN ISOLATION LEVEL READ COMMITTED;" + first_write + "SELECT 'held';")
            if holder.stdout.readline().strip() != "held":
                raise RuntimeError("First connection could not acquire the expected lock")
            send(waiter, search_path + f" BEGIN ISOLATION LEVEL {isolation}; SELECT pg_backend_pid();")
            waiter_pid = int(waiter.stdout.readline())
            send(waiter, r'\set VERBOSITY verbose')
            send(waiter, waiting_write + ' COMMIT;')
            # Observe an actual lock wait before letting the first transaction commit.
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                if execute(f"SELECT wait_event_type FROM pg_stat_activity WHERE pid = {waiter_pid};") == "Lock":
                    break
                time.sleep(0.05)
            else:
                raise RuntimeError("The second writer did not wait for the first writer")
            send(holder, "COMMIT; SELECT 'committed';")
            if holder.stdout.readline().strip() != "committed":
                raise RuntimeError("The first write did not commit")
            _, error = waiter.communicate(timeout=10)
            if expected_error is None:
                if waiter.returncode != 0:
                    raise RuntimeError(f"The valid concurrent write did not commit: {error}")
            elif waiter.returncode != 3 or expected_error not in error:
                raise RuntimeError(f"Unexpected result from the blocked writer: {error}")

    def seal(snapshot):
        return f"UPDATE pedigree_snapshots SET sealed = true WHERE workspace_id = {workspace} AND snapshot_id = {snapshot};"

    try_race(seal(first), link(first, people[0]), "an accessible open snapshot is required")
    try_race(link(second, people[2]), seal(second), "more than two selected biological parents")
    try_race(link(valid, people[0]), seal(valid))
    try_race(link(repeatable, people[0]), seal(repeatable), '40001', isolation='REPEATABLE READ')
    try_race(link(serializable, people[0]), seal(serializable), '40001', isolation='SERIALIZABLE')
    result = execute(f"""{search_path}
        SELECT
            (SELECT sealed FROM pedigree_snapshots WHERE workspace_id = {workspace} AND snapshot_id = {first})
            AND NOT (SELECT sealed FROM pedigree_snapshots WHERE workspace_id = {workspace} AND snapshot_id = {second})
            AND NOT EXISTS (SELECT FROM selected_parents WHERE workspace_id = {workspace} AND snapshot_id <> {valid})
            AND (SELECT count(*) FROM selected_parents WHERE workspace_id = {workspace} AND snapshot_id = {valid}
                  AND parent_id = {people[0]} AND child_id = {people[-1]}) = 1
            AND (SELECT count(*) FROM relationships WHERE workspace_id = {workspace}) = 6;""")
    if result != "t":
        raise RuntimeError("Unexpected committed graph after concurrent writes")
    result = execute(f"""{search_path}
        BEGIN;
        DELETE FROM relationships WHERE workspace_id = {workspace} AND snapshot_id = {second}
            AND parent_id = {people[2]};
        {seal(second)}
        COMMIT;
        SELECT count(*) FROM selected_parents WHERE workspace_id = {workspace} AND snapshot_id = {second};""")
    if result != "2":
        raise RuntimeError("Repairing the committed overfull draft failed")
    print("Passed five write/seal races and committed draft repair")


if __name__ == "__main__":
    main()
