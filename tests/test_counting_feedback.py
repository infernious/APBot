"""Regression coverage for simple counting confirmations without custom digits."""
import asyncio
from unittest.mock import AsyncMock
import pytest
from test_counting_v2 import cog_module, make_game, make_message


@pytest.mark.parametrize('text', ['21', '二十一', '٢١', '0b10101', '17+4'])
def test_accepted_formats_only_receive_checkmark(cog_module, monkeypatch, text):
    async def run():
        cog = make_game(cog_module, 20)
        monkeypatch.setattr(cog_module, 'roll_encounter', lambda: None)
        msg = make_message(text)
        await cog.on_message(msg)
        assert cog.store.state['count'] == 21
        assert cog.store.commits == 1
        msg.add_reaction.assert_awaited_once_with('✅')
        assert not hasattr(cog, 'digits')
        cog.cog_unload()
    asyncio.run(run())


def test_slow_confirmation_does_not_hold_game_lock(cog_module, monkeypatch):
    async def run():
        cog = make_game(cog_module, 20)
        monkeypatch.setattr(cog_module, 'roll_encounter', lambda: None)
        entered, release, committed = asyncio.Event(), asyncio.Event(), asyncio.Event()
        first, second = make_message('二十一', 101, 20), make_message('22', 102, 30)
        original_commit = cog.store.commit
        async def commit(old, new):
            result = await original_commit(old, new)
            if new['count'] == 22:
                committed.set()
            return result
        cog.store.commit = commit
        async def slow_reaction(emoji):
            assert emoji == '✅'
            entered.set()
            await release.wait()
        first.add_reaction = AsyncMock(side_effect=slow_reaction)
        a = asyncio.create_task(cog.on_message(first))
        b = None
        try:
            await asyncio.wait_for(entered.wait(), 2)
            b = asyncio.create_task(cog.on_message(second))
            await asyncio.wait_for(committed.wait(), 2)
            assert cog.store.state['count'] == 22
            assert not cog.lock.locked()
        finally:
            release.set()
            await asyncio.gather(a, *([b] if b is not None else []))
            cog.cog_unload()
        first.add_reaction.assert_awaited_once_with('✅')
        second.add_reaction.assert_awaited_once_with('✅')
    asyncio.run(run())
