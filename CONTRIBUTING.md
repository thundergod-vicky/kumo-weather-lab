# Contributing to Kumo

Thanks for your interest in improving **Kumo**! Here is how to contribute cleanly:

1. **Fork & Clone** the repository.
2. **Create a branch**: `git checkout -b feat/your-feature-name`
3. **Follow local-first principles**:
   - No external AI APIs or external weather APIs.
   - No mandatory external database requirements.
   - Keep time-series train/test splits strictly chronological (no future leakage).
4. **Test your changes** with both clean and dirty CSV edge cases (missing columns, invalid dates, duplicates, alternate units).
5. **Open a Pull Request** with a clear summary of what changed and why.
