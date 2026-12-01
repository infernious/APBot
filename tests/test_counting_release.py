"""Release regressions for chat handling, interaction responses and worker budgets."""
import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import pytest
from utils.counting_store import LeaderboardBusy
from utils.math_evaluator import Evaluator
from test_counting_v2 import cog_module, make_game, make_message


@pytest.mark.parametrize('text',['21?','45?','7?','69?','100?','21??','`21?`','２１?','1000000000001?'])
def test_bare_termial_does_not_reset(cog_module, text):
    async def run():
        cog=make_game(cog_module,20)
        cog.evaluator=Evaluator()
        msg=make_message(text)
        await cog.on_message(msg)
        assert cog.store.state['count']==20 and cog.store.commits==0
        msg.delete.assert_awaited_once()
        msg.add_reaction.assert_not_awaited()
        cog.cog_unload()
    asyncio.run(run())


@pytest.mark.parametrize('text,expected',[('6?',21),('`6?`',21),('６?',21),('termial(7)',0),('7?+0',0),('6!!',0)])
def test_termial_explicit_and_correct_attempts(cog_module,monkeypatch,text,expected):
    async def run():
        cog=make_game(cog_module,20)
        cog.evaluator=Evaluator()
        monkeypatch.setattr(cog_module,'roll_encounter',lambda:None)
        msg=make_message(text)
        await cog.on_message(msg)
        assert cog.store.state['count']==expected and cog.store.commits==1
        msg.add_reaction.assert_awaited_once_with('✅' if expected else '❌')
        msg.delete.assert_not_awaited()
        cog.cog_unload()
    asyncio.run(run())


@pytest.mark.parametrize('text',['i love this!','e-mail me','1st','21st','-','...','.','(lol)','100%'])
def test_chat_punctuation_does_not_warn(cog_module,text):
    async def run():
        cog=make_game(cog_module,20)
        cog.evaluator.evaluate=AsyncMock(side_effect=AssertionError('chat evaluated'))
        msg=make_message(text)
        await cog.on_message(msg)
        msg.delete.assert_awaited_once()
        msg.add_reaction.assert_not_awaited()
        assert cog.store.commits==0
        cog.evaluator.evaluate.assert_not_awaited()
        cog.cog_unload()
    asyncio.run(run())


def test_chat_deletion_does_not_use_announcement_queue(cog_module):
    async def run():
        cog=make_game(cog_module,20)
        cog.announcements.close()
        for text in ('ok','21?'):
            cog.evaluator=Evaluator()
            msg=make_message(text)
            async def delete():
                assert not cog.lock.locked()
            msg.delete=AsyncMock(side_effect=delete)
            await cog.on_message(msg)
            msg.delete.assert_awaited_once()
        assert cog.store.commits==0
        cog.cog_unload()
    asyncio.run(run())


@pytest.mark.parametrize('failure',[LeaderboardBusy('busy'),asyncio.TimeoutError(),RuntimeError('db failed')])
def test_leaderboard_failure_is_private(cog_module,caplog,failure):
    async def run():
        cog=make_game(cog_module,20)
        cog.store.leaderboard=AsyncMock(side_effect=failure)
        inter=NS(guild=NS(id=1),user=NS(id=10),response=NS(send_message=AsyncMock()))
        await cog.count_leaderboard(inter,1)
        assert inter.response.send_message.await_count==1
        assert inter.response.send_message.await_args.kwargs['ephemeral'] is True
        if isinstance(failure,(LeaderboardBusy,asyncio.TimeoutError)):
            assert 'busy' in inter.response.send_message.await_args.args[0]
            assert not caplog.records
        cog.cog_unload()
    asyncio.run(run())


def test_leaderboard_query_timeout(cog_module,monkeypatch):
    async def run():
        cog=make_game(cog_module,20)
        monkeypatch.setattr(cog_module,'LEADERBOARD_TIMEOUT',0.01)
        cancelled=asyncio.Event()
        async def slow(*args,**kwargs):
            try: await asyncio.sleep(60)
            finally: cancelled.set()
        cog.store.leaderboard=slow
        inter=NS(guild=NS(id=1),user=NS(id=10),response=NS(send_message=AsyncMock()))
        await cog.count_leaderboard(inter,1)
        assert cancelled.is_set()
        assert inter.response.send_message.await_args.kwargs['ephemeral'] is True
        cog.cog_unload()
    asyncio.run(run())


def test_counting_worker_budget_and_cooldown(monkeypatch):
    async def run():
        proc=NS(returncode=0,communicate=AsyncMock(return_value=(b'{"ok":true,"integer":1}',b'')))
        create=AsyncMock(return_value=proc)
        monkeypatch.setattr(asyncio,'create_subprocess_exec',create)
        ev=Evaluator()
        assert (await ev.evaluate('sin(pi/2)',user_id=1,counting=True))['ok']
        assert '--counting' in create.await_args.args
        from utils import math_evaluator
        assert ev.next_expensive-math_evaluator.time.monotonic()>2.8
        assert (await ev.evaluate('2+2',user_id=2,counting=True))['integer']==4
        assert (await ev.evaluate('sin(pi/2)',user_id=2,counting=True))['unavailable']
        assert create.await_count==1
    asyncio.run(run())


def test_mongo_query_budget_releases_admission_gate():
    from utils.counting_store import CountingStore
    class MongoTimeout(Exception):
        code=50
    cursor=NS(to_list=AsyncMock(side_effect=MongoTimeout()))
    from unittest.mock import Mock
    store=CountingStore({'counting':NS(aggregate=Mock(return_value=cursor))})
    async def run():
        with pytest.raises(LeaderboardBusy):
            await store.leaderboard(1,2,user_id=10)
        assert not store._leaderboard_lock.locked()
        with pytest.raises(LeaderboardBusy):
            await store.leaderboard(1,2,user_id=20)
        assert cursor.to_list.await_count==1
    asyncio.run(run())
