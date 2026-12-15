from app.utils.snowflake import next_id


def test_snowflake_ids_are_unique() -> None:
    ids = {next_id() for _ in range(1000)}
    assert len(ids) == 1000
    assert all(item > 0 for item in ids)
