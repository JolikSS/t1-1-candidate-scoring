"""Reconstruct the pooled English JD-Fit development benchmark."""
import csv
import json
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
BASE = "https://huggingface.co/datasets/cnamuangtoun/resume-job-description-fit/resolve/main/"
HASHES = {
    "train.csv": "b86fa488a21258015de1750633a9ac410f701ff96bf533f68978dbe3adec6d40",
    "test.csv": "f3c48f4cc3559bf192ebb9c241a30c601b5b8b3eee6f1656dd4d26dfd4b0887a",
}
TARGET = ROOT / "datasets" / "benchmark.fit-en.json"


def prepare(folder):
    folder.mkdir(exist_ok=True, parents=True)
    pairs, jobs, resumes = {}, {}, {}
    for name, digest in HASHES.items():
        path = folder / name
        if not path.exists():
            print("Downloading", name, flush=True)
            with urlopen(BASE + name, timeout=120) as response:
                data = response.read()
            if sha256(data).hexdigest() != digest:
                raise ValueError(f"Incorrect checksum for {name}")
            path.write_bytes(data)
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected CSV version: {path}")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                label = row["label"].strip()
                if label == "Potential Fit":
                    continue
                job = row["job_description_text"].strip()
                resume = row["resume_text"].strip()
                if not job or not resume or label not in ("Good Fit", "No Fit"):
                    raise ValueError("Invalid row")
                vid = jobs.setdefault(job, f"v{len(jobs)+1:04}")
                rid = resumes.setdefault(resume, f"r{len(resumes)+1:04}")
                pairs.setdefault((vid, rid), set()).add(int(label == "Good Fit"))
    judgments = [dict(vacancy_id=v, resume_id=r, label=next(iter(labels)), split="test")
                 for (v, r), labels in pairs.items() if len(labels) == 1]
    result = dict(schema_version="candidate-benchmark-v1", source="real",
                  vacancies=[dict(id=v, domain="JD-Fit", title=t[:150].strip(), description=t)
                             for t, v in jobs.items()],
                  resumes=[dict(resume_id=r, anonymized_text=t) for t, r in resumes.items()],
                  judgments=judgments)
    print(len(jobs), len(resumes), len(judgments), sum(j['label'] for j in judgments))
    TARGET.parent.mkdir(exist_ok=True)
    TARGET.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    prepare(TARGET.parent)
