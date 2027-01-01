"""Source-tree convenience import for the packaged GenosX pipeline."""
from module1_world_engine.pipeline import main, ordered_modules, run_pipeline

_ordered_modules = ordered_modules

if __name__ == "__main__":
    raise SystemExit(main())
