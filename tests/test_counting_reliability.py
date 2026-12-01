"""Counting reliability and bounded arithmetic regressions."""
import asyncio
from copy import deepcopy
import random
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock
import pytest
from utils.math_evaluator import Evaluator, worker_limit
from utils.math_worker import calculate
from utils.counting_numbers import parse_number_word
from utils.counting_store import CountingStore, initial, apply_count
from test_counting_v2 import cog_module, make_game, make_message
from test_counting_v21 import AtomicFake


@pytest.mark.parametrize('word',['ok','go','to','do','on','um','try','once','teen','hat','net','sex','fire','hello','lol','5 bucks','i love this','pi day'])
def test_chat_cannot_reset_or_spawn(cog_module,monkeypatch,word):
    async def run():
        cog=make_game(cog_module,20)
        cog.evaluator.evaluate=AsyncMock(side_effect=AssertionError('chat launched calculator'))
        roll=Mock(); monkeypatch.setattr(cog_module,'roll_encounter',roll)
        msg=make_message(word)
        await cog.on_message(msg)
        assert cog.store.state['count']==20 and cog.store.commits==0
        msg.delete.assert_awaited_once()
        roll.assert_not_called()
        cog.evaluator.evaluate.assert_not_awaited()
        cog.cog_unload()
    asyncio.run(run())


@pytest.mark.parametrize('word,expected',[('do',2),('ok',8),('on',10),('once',11),('go',5)])
def test_chatlike_word_can_be_intended_count(cog_module,monkeypatch,word,expected):
    async def run():
        cog=make_game(cog_module,expected-1)
        monkeypatch.setattr(cog_module,'roll_encounter',lambda:None)
        msg=make_message(word)
        await cog.on_message(msg)
        assert cog.store.state['count']==expected and cog.store.commits==1
        msg.add_reaction.assert_awaited_once_with('✅')
        msg.delete.assert_not_awaited()
        cog.cog_unload()
    asyncio.run(run())


def test_non_chat_wrong_integer_still_resets(cog_module,monkeypatch):
    async def run():
        cog=make_game(cog_module,20)
        msg=make_message('99')
        await cog.on_message(msg)
        assert cog.store.state['count']==0
        msg.add_reaction.assert_awaited_once_with('❌')
        cog.cog_unload()
    asyncio.run(run())


def test_failed_confirmation_retry_is_harmless(cog_module,monkeypatch):
    async def run():
        cog=make_game(cog_module,20)
        roll=Mock(return_value=None); monkeypatch.setattr(cog_module,'roll_encounter',roll)
        msg=make_message('21',101,20)
        msg.add_reaction.side_effect=cog_module.nextcord.HTTPException()
        await cog.on_message(msg)
        retry=make_message('21',102,20)
        await cog.on_message(retry)
        assert cog.store.state['count']==21 and cog.store.commits==1
        retry.add_reaction.assert_awaited_once_with('↩️')
        assert roll.call_count==1
        # A same-user attempt to advance is still a reset.
        advance=make_message('22',103,20)
        await cog.on_message(advance)
        assert cog.store.state['count']==0
        cog.cog_unload()
    asyncio.run(run())


def test_successful_confirmation_does_not_change_same_user_rule(cog_module,monkeypatch):
    async def run():
        cog=make_game(cog_module,20)
        monkeypatch.setattr(cog_module,'roll_encounter',lambda:None)
        await cog.on_message(make_message('21',101,20))
        await cog.on_message(make_message('21',102,20))
        assert cog.store.state['count']==0
        cog.cog_unload()
    asyncio.run(run())


def test_priority_reactions_evict_stale_successes(cog_module):
    async def run():
        lane=cog_module.FeedbackLane('reaction',2)
        entered=asyncio.Event(); release=asyncio.Event(); order=[]
        async def deliver(value):
            order.append(value)
            if value=='active': entered.set(); await release.wait()
        active=lane.submit(deliver,'active')
        await entered.wait()
        a=lane.submit(deliver,'old success',ttl=5)
        b=lane.submit(deliver,'new success',ttl=5)
        critical=lane.submit(deliver,'reset',priority=True)
        assert await a is False
        release.set()
        assert await asyncio.gather(active,b,critical)==[True,True,True]
        assert order==['active','reset','new success']
        lane.close()
    asyncio.run(run())


def test_stale_success_not_sent(cog_module,monkeypatch):
    async def run():
        lane=cog_module.FeedbackLane('reaction',2)
        now=[100.0]; monkeypatch.setattr(cog_module.time,'monotonic',lambda:now[0])
        deliver=AsyncMock()
        job=lane.submit(deliver,ttl=5)
        now[0]=106.0
        assert await job is False
        deliver.assert_not_awaited()
        lane.close()
    asyncio.run(run())


@pytest.mark.parametrize('expr,expected', [('17+4',21),('0.1+0.2+0.7',1),('100!%7',0),('2^-2=0.25',None),('mod(-5,3)',1),('floor(-3.1)',-4),('ceil(-3.1)',-3),('sqrt(81)',9),('binomial(10,3)',120),('0b101+٢',7),('2(3+4)',14),('2^3^2',512)])
def test_bounded_fast_path_uses_no_process(monkeypatch,expr,expected):
    async def run():
        monkeypatch.setattr(asyncio,'create_subprocess_exec',AsyncMock(side_effect=AssertionError('unexpected process')))
        result=await Evaluator().evaluate(expr,user_id=1,counting=True)
        assert result['ok'] and result['integer']==expected
        asyncio.create_subprocess_exec.assert_not_awaited()
    asyncio.run(run())


@pytest.mark.parametrize('expr',['5 bucks','i love this','pi day','(lol)','2x','sum(k,e,1,4)','mod(1,2,3)','1/0','2^101','(2^100)^100','1000!','1+1=3','0^-1','1 2','2unknown(3)'])
def test_bad_input_rejected_without_worker(monkeypatch,expr):
    async def run():
        monkeypatch.setattr(asyncio,'create_subprocess_exec',AsyncMock(side_effect=AssertionError('unexpected process')))
        result=await Evaluator().evaluate(expr,user_id=1,counting=True)
        assert not result['ok']
        asyncio.create_subprocess_exec.assert_not_awaited()
    asyncio.run(run())


def test_differential_exact_arithmetic():
    async def run():
        rng=random.Random(49); evaluator=Evaluator()
        for _ in range(160):
            a,b,c=(rng.randint(-30,30) for _ in range(3))
            op=rng.choice(['+','-','*','/','%','^'])
            if op=='^': b=rng.randint(-5,5)
            if op in ('/','%') and b==0: b=1
            if op=='^' and a==0 and b<0: a=1
            expression=f'(({a}){op}({b}))+({c})'
            expected=calculate(expression)
            result=await evaluator.evaluate(expression)
            assert result['ok'] and result['integer']==expected['integer'] and result['result']==expected['result'],expression
    asyncio.run(run())


def test_worker_budget_and_counting_priority(monkeypatch):
    async def run():
        ev=Evaluator()
        assert ev.max_workers in (1,2)
        proc=NS(returncode=0,communicate=AsyncMock(return_value=(b'{"ok":true,"integer":1,"result":"1","approximation":null}',b'')))
        create=AsyncMock(return_value=proc)
        monkeypatch.setattr(asyncio,'create_subprocess_exec',create)
        ev.counting_pending=lambda:True
        assert (await ev.evaluate('sin(pi/2)',user_id=1))['unavailable']
        create.assert_not_awaited()
        assert (await ev.evaluate('sin(pi/2)',user_id=2,counting=True))['ok']
        assert (await ev.evaluate('cos(0)',user_id=3,counting=True))['unavailable']
        assert (await ev.evaluate('sin(pi/2)',user_id=2,counting=True))['unavailable']
        assert (await ev.evaluate('2+3',user_id=2,counting=True))['integer']==5
        assert create.await_count==1 and ev.active==0
    asyncio.run(run())


@pytest.mark.parametrize('setting,expected',[(None,1),('2',2),('0',1),('-1',1),('bad',1),('10000',2)])
def test_worker_limit(monkeypatch,setting,expected):
    if setting is None: monkeypatch.delenv('APBOT_MATH_MAX_WORKERS',raising=False)
    else: monkeypatch.setenv('APBOT_MATH_MAX_WORKERS',setting)
    assert worker_limit()==expected


@pytest.mark.parametrize('word,n',[('ALTI',6),('KIRK',40),('YİRMİ BİR',21),('dort',4),('kirk',40),('hundert',100),('tausend',1000),('одна',1),('тысяча',1000),('тисяча',1000),('אחד',1),('שניים',2),('שלושה',3),('ένας',1),('μία',1),('τρεις',3),('ثلاث',3),('واحد وعشرين',21),('tjueen',21),('tjugoen',21),('dezasseis',16),('dezassete',17),('septante',70),('nonante',90),('huitante',80),('một ngàn',1000),('veintiún',21)])
def test_linguistic_variants(word,n):
    assert parse_number_word(word)==n


def test_ambiguous_commit_recovers_without_second_write():
    async def run():
        collection=AtomicFake(); store=CountingStore({'counting':collection})
        old=await store.read(1,2); _,new,_=apply_count(old,1,10,101,100,1000)
        new['_player_event']={'user':10,'action':'accepted','number':1,'encounter':'mythical'}
        write=collection.update_one
        async def applied_then_timeout(*args):
            await write(*args)
            raise TimeoutError('acknowledgement lost')
        collection.update_one=applied_then_timeout
        assert await store.commit(old,new)
        assert collection.doc['players']['10']=={'correct':1,'highest':1,'mythical':1}
        assert len(collection.calls)==1
        assert collection.doc['participants']==[10]
        assert collection.calls[0][1]['$addToSet']=={'participants':10}
    asyncio.run(run())


def test_timeout_before_write_is_not_reported_as_success():
    async def run():
        coll=AtomicFake(); store=CountingStore({'counting':coll})
        old=await store.read(1,2); _,new,_=apply_count(old,1,10,101,100,1000)
        coll.update_one=AsyncMock(side_effect=TimeoutError())
        with pytest.raises(TimeoutError): await store.commit(old,new)
        assert coll.doc['count']==0
    asyncio.run(run())


def test_diff_update_omits_unchanged_history():
    async def run():
        coll=AtomicFake(); coll.doc.update(count=2,record=2,last_user=20,last_message=101,participants=[10,20],restores=[{'moderator':99,'reason':'audit'}])
        store=CountingStore({'counting':coll}); old=await store.read(1,2)
        _,new,_=apply_count(old,3,10,102,100,1500)
        new['_player_event']={'user':10,'action':'accepted','number':3,'encounter':None}
        assert await store.commit(old,new)
        fields=coll.calls[-1][1]['$set']
        assert 'restores' not in fields and 'participants' not in fields and 'last_ended' not in fields
        assert fields['count']==3
        assert coll.doc['restores']==[{'moderator':99,'reason':'audit'}]
        assert old['count']==2 and old['participants']==[10,20]
    asyncio.run(run())


def test_hot_read_omits_player_and_restore_history():
    async def run():
        coll=NS(find_one=AsyncMock(return_value=initial(1,2)))
        store=CountingStore({'counting':coll})
        await store.read(1,2,include_history=False)
        coll.find_one.assert_awaited_once_with({'_id':'1:2'},{'players':0,'restores':0,'last_ended':0})
    asyncio.run(run())


def test_leaderboard_cache_bounded_and_invalidated_by_privacy():
    async def run():
        raw=[{'rows':[{'user_id':'10','correct':5}], 'personal':[{'rank':1,'correct':5}], 'total':[{'players':1}]}]
        cursor=NS(to_list=AsyncMock(return_value=raw))
        coll=NS(aggregate=Mock(return_value=cursor),update_many=AsyncMock(return_value=NS(modified_count=1)))
        store=CountingStore({'counting':coll})
        first=await store.leaderboard(1,2,user_id=10)
        assert first['rows']==raw[0]['rows']
        assert await store.leaderboard(1,2,user_id=10)==first
        assert coll.aggregate.call_count==1
        with pytest.raises(RuntimeError): await store.leaderboard(1,2,2,user_id=10)
        await CountingStore({'counting':coll}).erase_player_data(10)
        store._leaderboard_next=0
        cursor.to_list.return_value=[]
        assert await store.leaderboard(1,2,user_id=10)=={'rows':[],'personal':None,'total':0}
        assert coll.aggregate.call_count==2
    asyncio.run(run())


def test_reset_can_evict_warning_when_lane_full(cog_module):
    async def run():
        lane=cog_module.FeedbackLane('reaction',1)
        entered=asyncio.Event(); release=asyncio.Event(); order=[]
        async def deliver(value):
            order.append(value)
            if value=='active': entered.set(); await release.wait()
        active=lane.submit(deliver,'active')
        await entered.wait()
        warning=lane.submit(deliver,'warning',priority=1)
        reset=lane.submit(deliver,'reset',priority=2)
        assert await warning is False
        release.set()
        assert await asyncio.gather(active,reset)==[True,True]
        assert order==['active','reset']
        lane.close()
    asyncio.run(run())


@pytest.mark.parametrize('result,expected',[
    ([{'rows':[{'user_id':'20','correct':10,'resets':0}],
       'personal':[{'rank':11,'correct':3,'resets':1}], 'total':[{'players':24}]}],
     {'rows':[{'user_id':'20','correct':10,'resets':0}], 'personal':{'rank':11,'correct':3,'resets':1},'total':24}),
    ([],{'rows':[],'personal':None,'total':0}),
    ([{'rows':[],'personal':[],'total':[{'players':10}]}],{'rows':[],'personal':None,'total':10}),
])
def test_ranked_leaderboard_one_aggregate(result,expected):
    async def run():
        cursor=NS(to_list=AsyncMock(return_value=result))
        coll=NS(aggregate=Mock(return_value=cursor)); store=CountingStore({'counting':coll})
        assert await store.leaderboard(1,2,2,user_id=10)==expected
        assert await store.leaderboard(1,2,2,user_id=10)==expected
        assert coll.aggregate.call_count==1
        cursor.to_list.assert_awaited_once_with(length=1)
        pipeline=coll.aggregate.call_args.args[0]
        assert pipeline[1]['$project']['own_correct']=={'$ifNull':['$players.10.correct',0]}
        facet=pipeline[-1]['$facet']
        assert facet['rows'][:3]==[{'$sort':{'correct':-1,'user_id':1}},{'$skip':10},{'$limit':10}]
        assert facet['personal'][0]=={'$match':{'own_correct':{'$gt':0}}}
        assert facet['personal'][1]['$group']['rank']['$sum']['$cond'][0]['$or'][1]['$and'][1]=={'$lt':['$user_id','10']}
        assert facet['personal'][-1]['$project']['rank']=={'$add':['$rank',1]}
    asyncio.run(run())


def test_ranked_leaderboard_cache_is_requester_specific():
    async def run():
        cursor=NS(to_list=AsyncMock(return_value=[{'personal':[{'rank':1,'correct':10,'resets':0}]}]))
        coll=NS(aggregate=Mock(return_value=cursor)); store=CountingStore({'counting':coll})
        assert (await store.leaderboard(1,2,user_id=10))['personal']['rank']==1
        store._leaderboard_next=0
        cursor.to_list.return_value=[{'personal':[{'rank':2,'correct':5,'resets':0}]}]
        assert (await store.leaderboard(1,2,user_id=20))['personal']['rank']==2
        assert (await store.leaderboard(1,2,user_id=10))['personal']['rank']==1
        assert coll.aggregate.call_count==2
    asyncio.run(run())
