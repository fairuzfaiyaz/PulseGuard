# Dataset

Empty on purpose. Real recordings are created by the dashboard's **Data collection** page and saved under `raw/<participant_id>/<recording_id>/` (`meta.json`, `windows.jsonl`, `ecg.csv`, `ppg.csv`, `imu.csv`, `windows.csv`). The notebook writes feature tables to `processed/`.

- Follow [docs/dataset_protocol.md](../../docs/dataset_protocol.md) (consent, protocols M1/M2, discard rules).
- Use participant codes like `P01`, never names. Keep the consent sheets on paper, not in this repository.
- `raw/*` and `processed/*` are git-ignored. Do not force-add them.
- Synthetic data from `tools/synthetic.py` is for testing code only and is never a result.
