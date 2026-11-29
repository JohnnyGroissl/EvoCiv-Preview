"""Read-only JSON snapshot for the EvoCiv desktop app."""
from contextlib import closing
import json
import sqlite3

import lab
from installed_setup import demo_ready, model_ready


def snapshot():
    data = {
        "base_model": lab.MODEL,
        "initialized": lab.DB.is_file(),
        "demo_ready": demo_ready(),
        "model_ready": model_ready(),
        "proposal_counts": {},
        "experiment_count": 0,
        "release_count": 0,
        "proposals": [],
        "experiments": [],
        "evaluations": [],
        "releases": [],
    }
    if not data["initialized"]:
        return data

    with closing(sqlite3.connect(lab.DB.as_uri() + "?mode=ro", uri=True)) as cx:
        cx.row_factory = sqlite3.Row
        # Use a single read transaction for counts and recent records.
        cx.execute("BEGIN")
        data["proposal_counts"] = dict(cx.execute("SELECT status, COUNT(*) FROM proposals GROUP BY status"))
        data["experiment_count"] = cx.execute("SELECT COUNT(*) FROM experiments").fetchone()[0]
        data["release_count"] = cx.execute("SELECT COUNT(*) FROM checkpoints").fetchone()[0]
        for key, query in (
            ("proposals", "SELECT id, role, content, status, created FROM proposals ORDER BY created DESC, id DESC LIMIT 100"),
            ("experiments", """SELECT id, status, created, elapsed_s, error FROM experiments
                                ORDER BY created DESC, id DESC LIMIT 50"""),
            ("evaluations", """SELECT id, experiment_id, created, scores_json FROM evaluations
                                ORDER BY created DESC, id DESC LIMIT 50"""),
            ("releases", """SELECT version, experiment_id, created, adapter_sha256, notes FROM checkpoints
                             ORDER BY created DESC, version DESC LIMIT 50"""),
        ):
            data[key] = [dict(row) for row in cx.execute(query)]
        for evaluation in data["evaluations"]:
            evaluation["scores"] = json.loads(evaluation.pop("scores_json"))
    return data


if __name__ == "__main__":
    print(json.dumps(snapshot()))
