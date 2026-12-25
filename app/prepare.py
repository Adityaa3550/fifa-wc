"""Work out the slow results once, so a small server only has to load them.

Run with `python -m app.prepare`. Not needed on a normal computer. After the data
changes, the saved results no longer match and the app ignores them.
"""
import joblib

from app import core


def main() -> None:
    core.READY.mkdir(parents=True, exist_ok=True)
    for name, make in {"live": core.make_live, "frozen": core.make_frozen, "matches": core.make_matches,
                       "elo_history": core.make_elo_history, "importance": core.make_importance}.items():
        joblib.dump({"for": core.fingerprint(), "value": make()}, core.READY / f"{name}.joblib")
        print("prepared", name)


if __name__ == "__main__":
    main()
