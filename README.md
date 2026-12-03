# Two hospitals, one data model

This project maps and loads problem-list data from two hospitals into a shared OMOP CDM. The main analysis measures how including Hospital B's broader “T2DM, diet controlled” mapping changes pooled type 2 diabetes prevalence: **13.41% exact-only vs 15.28% including the broader match**.

## Reproduce

From the repository root, with Docker Desktop running:

```bash
docker compose up -d --build
docker compose exec -w /work jupyter bash run_pipeline.sh
```

For a fresh clone, run these commands to rebuild the CDM, run data-quality and sensitivity checks, and reproduce all results. `run_pipeline.sh` calls `analysis/run_all.py` itself, so you do not need to run `run_all.py` separately. Outputs are written to `outputs/` and logs to `reports/logs/`; the main result is `outputs/mapping_comparison.csv`.

If you later change only an analysis SQL query and the combined CDM is already up to date, rerun only the SQL analysis:

```bash
docker compose exec -w /work jupyter python analysis/run_all.py
```

Run the focused tests with:

```bash
docker compose exec -w /work jupyter python -m unittest discover -s tests -v
```