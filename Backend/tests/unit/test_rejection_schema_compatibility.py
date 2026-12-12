from sqlalchemy import create_engine, text

from app.database.session import reconcile_rejection_decision


def test_legacy_rejection_field_is_preserved_as_decision_not_actuation(tmp_path):
    database = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{database}")
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE inspection_logs (id INTEGER PRIMARY KEY, rejection_actuated BOOLEAN NOT NULL)"
        ))
        connection.execute(text("INSERT INTO inspection_logs (rejection_actuated) VALUES (TRUE)"))
        reconcile_rejection_decision(connection)
        result = connection.execute(text(
            "SELECT rejection_decision, rejection_actuated FROM inspection_logs"
        )).one()
        assert bool(result.rejection_decision) is True
        assert bool(result.rejection_actuated) is False
    engine.dispose()
