"""Counting v2: number formats, exact probabilities and mocked Discord listener."""
import asyncio
from collections import Counter
from copy import deepcopy
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock
import ast
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from utils.counting_easter_eggs import (MILESTONES, ENCOUNTERS, ROLL_SIZE,
    contextual_count, milestone_reply, encounter_for_roll, encounter_description)
from utils.counting_numbers import (parse_number_word, word_numbers,
    english, spanish, french, german, arabic, hindi, cjk)
from utils.math_evaluator import Evaluator
from utils.math_worker import calculate
from utils.counting_store import initial

@pytest.mark.parametrize('text,number', [
    ('twenty-one',21),('TWENTY ONE',21),('`twenty-one`',21),
    ('one hundred and forty-four',144),('nine hundred ninety-nine',999),
    ('veintiuno',21),('veintidós',22),('veintidos',22),('cien',100),('quinientos doce',512),
    ('vingt et un',21),('quatre-vingts',80),('quatre-vingt-onze',91),('deux cents',200),
    ('einundzwanzig',21),('einhundertvierundvierzig',144),
    ('واحد وعشرون',21),('مائة',100),('مئة وواحد',101),('اثنين',2),
    ('इक्कीस',21),('एक सौ इक्कीस',121),('निन्यानवे',99),
    ('二十一',21),('一百零一',101),('一百一十',110),('百十',110),('九百九十九',999),('〇',0),('ゼロ',0),
])
def test_words(text,number):
    assert parse_number_word(text)==number

@pytest.mark.parametrize('text', ['hello','I have two','two + two','one hundred bananas',
    'one thousand bananas','one-','twenty--one','twenty - one','one!','one two','`one','one`',
    '0b101','9+10','one hundred and','one'*100,'二十一個','un deux','cent cents'])
def test_not_words(text):
    assert parse_number_word(text) is None

@pytest.mark.parametrize('formatter',[english,spanish,french,german,arabic,hindi,cjk,lambda n:cjk(n,True)])
def test_all_generated_words_roundtrip(formatter):
    for n in range(1000):
        assert parse_number_word(formatter(n))==n

def test_no_language_collision():
    assert None not in word_numbers().values()

@pytest.mark.parametrize('expr,expected',[('٢١',21),('۲۱',21),('२१',21),('２１',21),
    ('٢+٣',5),('५ mod ३',2),('２^３',8),('٢³',8),('٠b١٠١',5)])
def test_unicode_digits(expr,expected):
    assert calculate(expr)['integer']==expected

def test_words_and_digits_fast_path(monkeypatch):
    async def run():
        async def forbidden(*args,**kwargs):
            raise AssertionError('standalone numbers must not spawn a worker')
        monkeypatch.setattr(asyncio,'create_subprocess_exec',forbidden)
        e=Evaluator()
        for text in ('twenty-one','veintiuno','vingt et un','einundzwanzig','واحد وعشرون',
                     'इक्कीस','二十一','٢١','۲۱','२१','２１','0b10101','`٢١`','`0b10101`'):
            assert (await e.evaluate(text))['integer']==21
        assert e.active==0
    asyncio.run(run())

def test_real_worker_unicode_and_meme():
    async def run():
        e=Evaluator()
        assert (await e.evaluate('٢+٣'))['integer']==5
        assert (await e.evaluate('9 + 10'))['integer']==19
        assert not (await e.evaluate('9+10=21'))['ok']
        assert e.active==0
    asyncio.run(run())

@pytest.mark.parametrize('text,number,expected,result',[
    ('9+10',19,19,19),('9 + 10',19,21,21),('`9 + 10`',19,21,21),
    ('9+10',19,22,19),('10+9',19,21,19),('(9+10)',19,21,19),
    ('9+10=19',19,21,19),('19',19,21,19),('٩+١٠',19,21,19),('9+10',20,21,20)])
def test_contextual_exception(text,number,expected,result):
    assert contextual_count(text,number,expected)==result

def test_milestones():
    assert set(MILESTONES)=={21,42,67,69,100,144,256,314,404,420,512,1000,1024,1234,1337,1600,1729,2048,31337,100000}
    assert milestone_reply(21,'9+10')=='21. 😭'
    assert milestone_reply(21,'21')=="what's 9 + 10?"
    assert milestone_reply(19,'9+10') is None
    assert milestone_reply(404,'0b110010100')=='Number not found.'

def test_exact_disjoint_odds():
    counts=Counter(encounter_for_roll(i) for i in range(ROLL_SIZE))
    assert [counts[(title,color)] for _,title,color in ENCOUNTERS]==[3,30,50,75,150]
    assert counts[None]==3442
    assert len(counts)==6
    assert [ROLL_SIZE//weight for weight,_,_ in ENCOUNTERS]==[1250,125,75,50,25]
    for _,title,_ in ENCOUNTERS:
        desc=encounter_description(title,'<@123>')
        assert desc.startswith('Congratulations, <@123>!')
        assert ('Pirate Token' in desc)==(title==ENCOUNTERS[0][1])
        assert 'Odds' not in desc

def test_help_public_scope():
    tree=ast.parse((ROOT/'src/cogs/counting.py').read_text(encoding='utf-8'))
    help_text=next(n.value.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='HELP' for t in n.targets))
    for word in ('0b1010','mod(a,b)','Spanish','Arabic','Hindi','Chinese/Japanese','0–2,000'):
        assert word in help_text
    for secret in ('easter','milestone','encounter','pirate','mythical','9 + 10'):
        assert secret not in help_text.casefold()
    assert len(help_text.encode('utf-16-le'))//2 <=4096

@pytest.fixture
def cog_module(monkeypatch):
    nc=ModuleType('nextcord'); ext=ModuleType('nextcord.ext'); cfg=ModuleType('app_config')
    class HTTPException(Exception): pass
    class Embed:
        def __init__(self,**kw): self.__dict__.update(kw)
        def add_field(self,**kw): pass
        def set_footer(self,**kw): pass
    def decorator(*args,**kwargs):
        def register(fn):
            fn.subcommand=decorator
            return fn
        return register
    nc.Embed=Embed; nc.Interaction=object; nc.SlashOption=lambda **kw:None
    nc.slash_command=decorator; nc.AllowedMentions=NS(none=lambda:object())
    nc.HTTPException=HTTPException; nc.MessageType=NS(default=0,reply=1)
    ext.commands=NS(Cog=type('Cog',(),{'listener':staticmethod(decorator)}))
    cfg.get_command_guild_ids=lambda c:[]; cfg.load_optional_config=lambda:{}
    for name,module in [('nextcord',nc),('nextcord.ext',ext),('app_config',cfg)]:
        monkeypatch.setitem(sys.modules,name,module)
    spec=importlib.util.spec_from_file_location('_counting_v2_test_cog',ROOT/'src/cogs/counting.py')
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module

def make_game(mod, count, last_user=10):
    state=initial(1,2); state.update(count=count,record=count,last_user=last_user,last_message=100,started_at=1)
    bot=NS(config={'guild_id':1,'counting_channel_id':2},db=NS(base_db=NS(database={'counting':None})))
    cog=mod.Counting(bot)
    class Store:
        def __init__(self): self.state=state; self.commits=0
        async def read(self,*args,**kwargs): return deepcopy(self.state)
        async def commit(self,old,new): self.state=deepcopy(new); self.commits+=1; return True
    cog.store=Store()
    return cog

def make_message(content,mid=101,user=20):
    return NS(id=mid,content=content,guild=NS(id=1),channel=NS(id=2,send=AsyncMock()),
              author=NS(id=user,bot=False,mention=f'<@{user}>'),webhook_id=None,type=0,
              reply=AsyncMock(),add_reaction=AsyncMock(),delete=AsyncMock())

@pytest.mark.parametrize('text,integer',[('21',21),('二十一',21),('`twenty-one`',21),('٢١',21),('0b10101',21),('17+4',21),('9+10',19)])
def test_listener_accepts_all_formats_and_one_encounter(cog_module,monkeypatch,text,integer):
    mod=cog_module
    async def run():
        cog=make_game(mod,20); message=make_message(text)
        cog.evaluator.evaluate=AsyncMock(return_value={'ok':True,'integer':integer})
        roll=Mock(return_value=encounter_for_roll(0)); monkeypatch.setattr(mod,'roll_encounter',roll)
        await cog.on_message(message)
        assert cog.store.state['count']==21 and cog.store.commits==1
        message.add_reaction.assert_awaited_once_with('✅')
        assert message.reply.await_count==2 and roll.call_count==1
        assert message.reply.await_args_list[0].args==(('21. 😭' if text=='9+10' else "what's 9 + 10?"),)
        embed=message.reply.await_args_list[1].kwargs['embed']
        assert 'Pirate Token' in embed.description and '<@20>' in embed.description
        for call in message.reply.await_args_list:
            assert call.kwargs['mention_author'] is False
        await cog.on_message(message)
        assert message.reply.await_count==2 and roll.call_count==1 and cog.store.commits==1
    asyncio.run(run())

@pytest.mark.parametrize('text,integer,user,expected',[('9+10',19,20,19),('9+10',19,10,0),('19',19,20,0),('99',99,20,0),('sqrt(2)',None,20,20)])
def test_listener_no_invalid_rewards(cog_module,monkeypatch,text,integer,user,expected):
    mod=cog_module
    async def run():
        initial_count=18 if expected==19 else 20
        cog=make_game(mod,initial_count); message=make_message(text,user=user)
        cog.evaluator.evaluate=AsyncMock(return_value={'ok':True,'integer':integer})
        roll=Mock(return_value=None); monkeypatch.setattr(mod,'roll_encounter',roll)
        await cog.on_message(message)
        assert cog.store.state['count']==expected
        assert roll.call_count==(1 if expected==19 else 0)
        assert not message.reply.await_count
    asyncio.run(run())

def test_cas_retry_recomputes_context(cog_module,monkeypatch):
    mod=cog_module
    async def run():
        cog=make_game(mod,18); message=make_message('9+10')
        cog.evaluator.evaluate=AsyncMock(return_value={'ok':True,'integer':19})
        roll=Mock(return_value=None); monkeypatch.setattr(mod,'roll_encounter',roll)
        commit=cog.store.commit
        async def conflict(old,new):
            cog.store.state.update(count=20,record=20,last_user=30,last_message=100)
            cog.store.commit=commit
            return False
        cog.store.commit=conflict
        await cog.on_message(message)
        assert cog.store.state['count']==21 and roll.call_count==1
    asyncio.run(run())

def test_discord_reply_failure_does_not_undo_count(cog_module,monkeypatch):
    mod=cog_module
    async def run():
        cog=make_game(mod,20); message=make_message('21')
        message.reply.side_effect=mod.nextcord.HTTPException('reply unavailable')
        monkeypatch.setattr(mod,'roll_encounter',lambda:encounter_for_roll(0))
        await cog.on_message(message)
        assert cog.store.state['count']==21 and cog.store.commits==1
        assert message.reply.await_count==2
        assert cog.store.state['_player_event']['encounter']=='mythical'
    asyncio.run(run())


def test_slow_reaction_does_not_block_state_or_rewards(cog_module,monkeypatch):
    mod=cog_module
    async def run():
        cog=make_game(mod,20)
        first=make_message('21',101,20)
        second=make_message('22',102,10)
        entered=asyncio.Event(); release=asyncio.Event(); second_saved=asyncio.Event()
        async def slow_reaction(*args):
            entered.set(); await release.wait()
        first.add_reaction.side_effect=slow_reaction
        commit=cog.store.commit
        async def observe_commit(old,new):
            result=await commit(old,new)
            if new['count']==22: second_saved.set()
            return result
        cog.store.commit=observe_commit
        roll=Mock(return_value=encounter_for_roll(0)); monkeypatch.setattr(mod,'roll_encounter',roll)
        a=asyncio.create_task(cog.on_message(first))
        await asyncio.wait_for(entered.wait(),1)
        b=asyncio.create_task(cog.on_message(second))
        try:
            await asyncio.wait_for(second_saved.wait(),1)
            assert cog.store.state['count']==22 and cog.pending==0
            assert not cog.lock.locked()
            first.add_reaction.assert_awaited_once_with('✅')
            # The second reaction stays ordered behind the first, but rewards don't.
            second.add_reaction.assert_not_awaited()
            for _ in range(10):
                if second.reply.await_count: break
                await asyncio.sleep(0)
            assert second.reply.await_count==1
            assert roll.call_count==2
        finally:
            release.set(); await asyncio.wait_for(asyncio.gather(a,b),1)
        second.add_reaction.assert_awaited_once_with('✅')
    asyncio.run(run())


def test_slow_reward_does_not_block_next_count_or_reaction(cog_module,monkeypatch):
    mod=cog_module
    async def run():
        cog=make_game(mod,20)
        first=make_message('21',101,20); second=make_message('22',102,10)
        entered=asyncio.Event(); release=asyncio.Event(); reacted=asyncio.Event()
        async def slow_reply(*args,**kwargs):
            entered.set(); await release.wait()
        async def mark_reaction(*args): reacted.set()
        first.reply.side_effect=slow_reply; second.add_reaction.side_effect=mark_reaction
        monkeypatch.setattr(mod,'roll_encounter',lambda:encounter_for_roll(0))
        a=asyncio.create_task(cog.on_message(first))
        await asyncio.wait_for(entered.wait(),1)
        b=asyncio.create_task(cog.on_message(second))
        try:
            await asyncio.wait_for(reacted.wait(),1)
            assert cog.store.state['count']==22 and cog.pending==0
            second.reply.assert_not_awaited()
        finally:
            release.set(); await asyncio.wait_for(asyncio.gather(a,b),1)
        assert second.reply.await_count==1
    asyncio.run(run())


def test_feedback_lane_is_bounded_fifo_and_recovers_from_failure(cog_module):
    async def run():
        lane=cog_module.FeedbackLane('test',2)
        entered=asyncio.Event(); release=asyncio.Event(); order=[]
        async def deliver(n):
            order.append(n)
            if n==1:
                entered.set(); await release.wait()
                raise RuntimeError('mock Discord failure')
        a=lane.submit(deliver,1)
        await asyncio.wait_for(entered.wait(),1)
        b=lane.submit(deliver,2); c=lane.submit(deliver,3)
        assert lane.submit(deliver,4) is None
        release.set()
        assert await asyncio.wait_for(asyncio.gather(a,b,c),1)==[False,True,True]
        assert order==[1,2,3]
        d=lane.submit(deliver,5)
        assert await asyncio.wait_for(d,1) is True
        assert order==[1,2,3,5]
    asyncio.run(run())


def test_feedback_lane_unload_releases_waiters(cog_module):
    async def run():
        lane=cog_module.FeedbackLane('test',2)
        entered=asyncio.Event()
        async def blocked():
            entered.set(); await asyncio.Event().wait()
        a=lane.submit(blocked)
        await asyncio.wait_for(entered.wait(),1)
        b=lane.submit(blocked)
        lane.close()
        assert await asyncio.wait_for(asyncio.gather(a,b),1)==[False,False]
        assert lane.submit(blocked) is None
        assert not lane.items
    asyncio.run(run())


def test_restore_does_not_hold_lock_during_announcement(cog_module,monkeypatch):
    mod=cog_module
    async def run():
        cog=make_game(mod,0)
        cog.store.state['record']=20
        entered=asyncio.Event(); release=asyncio.Event(); reacted=asyncio.Event()
        async def slow_send(*args,**kwargs):
            entered.set(); await release.wait()
        async def mark_reaction(*args): reacted.set()
        inter=NS(guild=NS(id=1),channel_id=2,channel=NS(send=AsyncMock(side_effect=slow_send)),
                 user=NS(id=99,mention='<@99>',guild_permissions=NS(administrator=True)),
                 response=NS(defer=AsyncMock()),followup=NS(send=AsyncMock()))
        monkeypatch.setattr(mod,'roll_encounter',lambda:None)
        a=asyncio.create_task(cog.restore(inter,10,'test'))
        await asyncio.wait_for(entered.wait(),1)
        m=make_message('11',101,20); m.add_reaction.side_effect=mark_reaction
        b=asyncio.create_task(cog.on_message(m))
        try:
            await asyncio.wait_for(reacted.wait(),1)
            assert cog.store.state['count']==11
        finally:
            release.set(); await asyncio.wait_for(asyncio.gather(a,b),1)
        inter.followup.send.assert_awaited_once_with('Count restored.',ephemeral=True)
    asyncio.run(run())


def test_forgiven_duplicate_gets_no_roll_or_stats(cog_module,monkeypatch):
    async def run():
        mod=cog_module; cog=make_game(mod,20)
        roll=Mock(return_value=encounter_for_roll(0)); monkeypatch.setattr(mod,'roll_encounter',roll)
        first=make_message('21',(1000<<22)+1,20)
        duplicate=make_message('twenty-one',(1500<<22)+1,30)
        next_count=make_message('22',(1600<<22)+1,30)
        # Use real digit and number-word fast paths; no subprocess is needed.
        await cog.on_message(first)
        assert cog.store.state['_player_event']['encounter']=='mythical'
        await cog.on_message(duplicate)
        assert cog.store.state['count']==21 and '_player_event' not in cog.store.state
        duplicate.add_reaction.assert_awaited_once_with('↩️')
        duplicate.reply.assert_not_awaited()
        assert roll.call_count==1
        await cog.on_message(next_count)
        assert cog.store.state['count']==22 and roll.call_count==2
    asyncio.run(run())


def test_ambiguous_number_avoids_math_worker_and_reset(cog_module):
    async def run():
        cog=make_game(cog_module,20)
        cog.evaluator.evaluate=AsyncMock(side_effect=AssertionError('should not spawn'))
        for text in ('ni','shi','ja:two','ja:nijuugo'):
            invalid=await cog.evaluate_expression(text)
            assert not invalid['ok']
        msg=make_message('ni')
        await cog.on_message(msg)
        assert cog.store.state['count']==20 and cog.store.commits==0
        msg.add_reaction.assert_awaited_once_with('⚠️')
        cog.evaluator.evaluate.assert_not_awaited()
    asyncio.run(run())


def test_removed_count_commands(cog_module):
    cog=make_game(cog_module,1)
    for command in ('count_language','count_languages','count_collection','count_encounters'):
        assert not hasattr(cog,command)


@pytest.mark.parametrize('page,rows,personal,total,expected',[
    (1,[{'user_id':str(i*10),'correct':4000-i*100,'resets':100} for i in range(1,11)],
     {'rank':1,'correct':3900,'resets':100},24,'**#1** | **3,900** counts | 97.5% accuracy'),
    (2,[{'user_id':'20','correct':3,'resets':1}],
     {'rank':24,'correct':1,'resets':0},24,'**#24** | **1** count | 100.0% accuracy'),
    (3,[],None,12,'Unranked'),
    (1,[],None,0,'Unranked'),
])
def test_public_count_leaderboard_accuracy(cog_module,monkeypatch,page,rows,personal,total,expected):
    async def run():
        cog=make_game(cog_module,1)
        cog.store.leaderboard=AsyncMock(return_value={'rows':rows,'personal':personal,'total':total})
        footer=Mock(); field=Mock()
        monkeypatch.setattr(cog_module.Embed,'set_footer',footer)
        monkeypatch.setattr(cog_module.Embed,'add_field',field)
        inter=NS(guild=NS(id=1),user=NS(id=10),response=NS(send_message=AsyncMock()))
        await cog.count_leaderboard(inter,page)
        inter.response.send_message.assert_awaited_once()
        cog.store.leaderboard.assert_awaited_once_with(1,2,page,user_id=10)
        data=inter.response.send_message.await_args.kwargs
        assert data['ephemeral'] is False and data['allowed_mentions'] is cog_module.NO_MENTIONS
        assert data['embed'].title=='🏆 Counting Leaderboard'
        fields=[c.kwargs for c in field.call_args_list]
        assert fields[-1]=={'name':'Your Rank','value':expected,'inline':False}
        if rows:
            assert [f['name'] for f in fields]==['Player','Counts','Accuracy','Your Rank']
            assert all(len(f['value'].splitlines())==len(rows) and f['inline'] for f in fields[:3])
            if page==1:
                assert fields[0]['value'].splitlines()[:3]==['🥇 <@10>','🥈 <@20>','🥉 <@30>']
                assert fields[0]['value'].splitlines()[-1]=='**10.** <@100>'
            else:
                assert fields[0]['value']=='**11.** <@20>'
                assert fields[2]['value']=='75.0%'
        else:
            assert data['embed'].description=='No players on this page yet.'
        footer.assert_called_once_with(text=f'Page {page} / {max(1,(total+9)//10):,}')
    asyncio.run(run())


def test_language_documentation_in_help(cog_module,monkeypatch):
    async def run():
        cog=make_game(cog_module,1)
        field=Mock()
        monkeypatch.setattr(cog_module.Embed,'add_field',field)
        inter=NS(response=NS(send_message=AsyncMock()))
        await cog.count_help(inter)
        help_embed=inter.response.send_message.await_args.kwargs['embed']
        language_field=field.call_args.kwargs
        assert language_field['name']==f'Supported languages ({len(cog_module.LANGUAGES)})'
        assert set(language_field['value'].split(', '))==set(cog_module.LANGUAGES.values())
        assert len(language_field['value'].encode('utf-16-le'))//2<=1024
        assert len(help_embed.description.encode('utf-16-le'))//2<=4096
        assert len((help_embed.title+help_embed.description+language_field['name']+language_field['value']).encode('utf-16-le'))//2<=6000
        assert '/count language' not in help_embed.description
        assert '/count collection' not in help_embed.description
    asyncio.run(run())


@pytest.mark.parametrize('current,expected',[(0,'1'),(25,'26'),(14641,'14,642'),(10**12,'Maximum reached')])
def test_current_count_private_read_only(cog_module,current,expected):
    async def run():
        cog=make_game(cog_module,current)
        cog.store.current=AsyncMock(return_value={'count':current,'record':current})
        inter=NS(guild=NS(id=1),response=NS(defer=AsyncMock()),followup=NS(send=AsyncMock()))
        await cog.count_current(inter)
        cog.store.current.assert_awaited_once_with(1,2)
        inter.response.defer.assert_awaited_once_with(ephemeral=True)
        data=inter.followup.send.await_args.kwargs
        assert data['ephemeral'] is True
        assert f'**Current count (last accepted):** {current:,}' in data['embed'].description
        assert f'**Next expected number:** {expected}' in data['embed'].description
        assert data['embed'].description==f'**Current count (last accepted):** {current:,}\n**Next expected number:** {expected}'
        assert cog.store.commits==0
    asyncio.run(run())


def test_current_count_unconfigured(cog_module):
    async def run():
        cog=make_game(cog_module,1)
        cog.store.current=AsyncMock()
        inter=NS(guild=NS(id=999),response=NS(send_message=AsyncMock()))
        await cog.count_current(inter)
        cog.store.current.assert_not_awaited()
        assert inter.response.send_message.await_args.kwargs['ephemeral'] is True
    asyncio.run(run())
