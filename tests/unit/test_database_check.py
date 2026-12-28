from group_support_bot.adapters.db.session import create_engine, is_database_reachable


async def test_unreachable_database_is_reported_as_down() -> None:
    engine = create_engine("postgresql+asyncpg://nobody:wrong@127.0.0.1:1/none", pool_size=1)
    try:
        assert not await is_database_reachable(engine)
    finally:
        await engine.dispose()
