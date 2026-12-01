"""V2.1 locale coverage, grace rules and atomic player data regression tests."""
import asyncio
from copy import deepcopy
from collections import defaultdict
from functools import lru_cache
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock
import pytest
from utils.counting_numbers import (LANGUAGES,WORD_LIMIT,canonical_words,parse_number_word,word_numbers,normalized_word,entries, MATH_RESERVED, ambiguous_number_word, LEGACY, legacy_variants, LEGACY_EXTRA)
from utils.counting_store import CountingStore,initial,apply_count,apply_restore,ENCOUNTER_KEYS
from utils.math_evaluator import Evaluator


@lru_cache(maxsize=1)
def all_candidate_values():
    candidates=defaultdict(set)
    for lang in LANGUAGES:
        for key,n in entries(lang): candidates[key].add(n)
    return candidates


@lru_cache(maxsize=1)
def legacy_values():
    result={}
    for lang in LEGACY:
        for n in range(1000):
            for form in legacy_variants(lang,n): result[normalized_word(form)]=n
        for form,n in LEGACY_EXTRA.get(lang,{}).items(): result[normalized_word(form)]=n
    return result


@pytest.mark.parametrize('lang',list(LANGUAGES))
def test_every_canonical_word_is_recognized(lang):
    words=canonical_words(lang)
    assert len(words)==WORD_LIMIT+1==2001
    for n,word in enumerate(words):
        key=normalized_word(word)
        values=all_candidate_values()[key]
        expected=legacy_values().get(key,n if len(values)==1 and key not in MATH_RESERVED else None)
        assert parse_number_word(word)==expected,(lang,n,word,values)


@pytest.mark.parametrize('text,n',[
    ('じゅうご',15),('ジュウゴ',15),('juugo',15),('jūgo',15),('nijuugo',25),
    ('しち',7),('kyuu',9),('二千',2000),('一千零一',1001),
    ('èr shí wǔ',25),('er shi wu',25),('er4 shi2 wu3',25),
    ('yi1 qian1 ling2 yi1',1001),('两千',2000),('兩千',2000),
    ('이십오',25),('스물다섯',25),('스물 다섯',25),('isibo',25),('seumuldaseot',25),('on',10),('이천',2000),
    ('ek',1),('do',2),('pachis',25),('दो हजार',2000),('पस्तीस',35),('दोनशे',200),
    ('dua puluh satu',21),('dua',2),('dua ribu',2000),('dalawampu\'t isa',21),
    ('khamsa wa ishrun',25),('خَمْسَة وَعِشْرُون',25),('ألفان',2000),
    ('dvadtsat odin',21),('one thousand',1000),('two thousand',2000),('dos mil',2000),
    ('vingt et un',21),('दुई हजार',2000),
])
def test_community_inputs(text,n):
    assert parse_number_word(text)==n


@pytest.mark.parametrize('text',['ni','i','e','pi','shi','ja:two','ko:twenty-one','hi:do + do','zh:','xx:one',
    'two thousand one','one thousand bananas','one--thousand','`two thousand','hello there','hi:do!','hi:'+('a'*250)])
def test_ambiguous_or_out_of_range(text):
    assert parse_number_word(text) is None


def test_fast_path_never_spawns_worker(monkeypatch):
    async def run():
        monkeypatch.setattr(asyncio,'create_subprocess_exec',AsyncMock(side_effect=AssertionError('unexpected worker')))
        evaluator=Evaluator()
        for lang in LANGUAGES:
            for n in (0,1,25,999,1000,2000):
                word=canonical_words(lang)[n]
                if parse_number_word(word)==n:
                    assert (await evaluator.evaluate(word))['integer']==n
        for expr,n in [('2001',2001),('२००१',2001),('0b11111010000',2000)]:
            assert (await evaluator.evaluate(expr))['integer']==n
    asyncio.run(run())


def play(s,n,u,m,ms):
    return apply_count(s,n,u,m,100,sent_ms=ms)


@pytest.mark.parametrize('delta,action',[(0,'forgiven'),(500,'forgiven'),(1000,'forgiven'),(1001,'reset')])
def test_grace_exact_boundary(delta,action):
    _,s,_=play(initial(1,2),1,10,1,1000)
    a,new,_=play(s,1,20,2,1000+delta)
    assert a==action
    assert new['count']==(1 if action=='forgiven' else 0)
    if action=='forgiven':
        assert new['recent_accepted']==s['recent_accepted']
        assert new['last_user']==10 and new['last_message']==2
        assert play(new,1,20,2,1000+delta)[0]=='duplicate'


def test_grace_survives_next_count_but_not_repeated_extension():
    _,s,_=play(initial(1,2),1,10,1,1000)
    _,s,_=play(s,2,20,2,1200)
    a,s,_=play(s,1,30,3,1800); assert a=='forgiven' and s['count']==2
    a,s,_=play(s,1,40,4,2001); assert a=='reset'
    assert s['recent_accepted']==[]


def test_same_user_and_wrong_number_still_reset():
    _,s,_=play(initial(1,2),1,10,1,1000)
    assert play(s,1,10,2,1100)[0]=='reset'
    assert play(s,2,10,2,1100)[0]=='reset'
    assert play(s,3,20,2,1100)[0]=='reset'


def test_restore_clears_grace_and_preserves_record():
    _,s,_=play(initial(1,2),1,10,1,1000)
    _,s,_=play(s,2,20,2,1100)
    restored=apply_restore(s,1,99,'restore test',100)
    assert restored['recent_accepted']==[] and restored['record']==2
    assert play(restored,1,30,3,1200)[0]=='reset'


def test_existing_state_without_new_fields():
    s=initial(1,2); s.update(count=2000,record=2000,last_user=10,last_message=100)
    a,new,_=play(s,2001,20,101,3000)
    assert a=='accepted' and new['count']==2001 and new['record']==2001


class AtomicFake:
    """Models the update operators used by CountingStore, not a real MongoDB server."""
    def __init__(self): self.doc=initial(1,2); self.calls=[]
    async def find_one(self,query,projection):
        if query.get('_id')!=self.doc['_id']: return None
        if projection=={'players':0}: return {k:deepcopy(v) for k,v in self.doc.items() if k!='players'}
        if projection=={'version':1,'last_message':1}: return {k:self.doc[k] for k in ('version','last_message')}
        user=next(key.split('.')[1] for key in projection if key.startswith('players.'))
        return {'players':{user:deepcopy(self.doc.get('players',{}).get(user,{}))}}
    async def update_one(self,query,update):
        self.calls.append((deepcopy(query),deepcopy(update)))
        if query['_id']!=self.doc['_id'] or query['version']!=self.doc['version']:
            return NS(modified_count=0)
        for key,value in update['$set'].items(): self.doc[key]=deepcopy(value)
        for key,value in update.get('$addToSet',{}).items():
            if value not in self.doc.setdefault(key,[]): self.doc[key].append(value)
        for operator in ('$inc','$max'):
            for path,value in update.get(operator,{}).items():
                group,user,key=path.split('.')
                data=self.doc.setdefault(group,{}).setdefault(user,{})
                data[key]=(data.get(key,0)+value if operator=='$inc' else max(value,data.get(key,0)))
        return NS(modified_count=1)


def test_stats_encounters_atomic_and_persistent_after_restart():
    async def run():
        collection=AtomicFake(); store=CountingStore({'counting':collection})
        old=await store.read(1,2); _,new,_=play(old,1,10,1,1000)
        new['_player_event']={'user':10,'action':'accepted','number':1,'encounter':'mythical'}
        assert await store.commit(old,new)
        assert not await store.commit(old,new) # CAS replay cannot duplicate reward
        restarted=CountingStore({'counting':collection})
        assert await restarted.player(1,2,10)=={'correct':1,'highest':1,'mythical':1}
        old=await restarted.read(1,2); assert 'players' not in old
        a,new,_=play(old,1,20,2,1500); assert a=='forgiven'
        assert await restarted.commit(old,new)
        assert await restarted.player(1,2,20)=={}
        old=await restarted.read(1,2); a,new,_=play(old,2,20,3,1600); assert a=='accepted'
        new['_player_event']={'user':20,'action':'accepted','number':2,'encounter':None}
        assert await restarted.commit(old,new)
        old=await restarted.read(1,2); a,new,_=play(old,8,10,4,1700); assert a=='reset'
        new['_player_event']={'user':10,'action':'reset'}
        assert await restarted.commit(old,new)
        assert await restarted.player(1,2,10)=={'correct':1,'highest':1,'mythical':1,'resets':1}
        assert await restarted.player(1,2,20)=={'correct':1,'highest':2}
        assert '_player_event' not in collection.doc
        assert len(collection.calls)==5
    asyncio.run(run())


def test_all_encounter_tiers_saved_in_same_write():
    async def run():
        for tier in ENCOUNTER_KEYS:
            coll=AtomicFake(); store=CountingStore({'counting':coll})
            old=await store.read(1,2); _,new,_=play(old,1,10,1,1000)
            new['_player_event']={'user':10,'action':'accepted','number':1,'encounter':tier}
            assert await store.commit(old,new)
            assert len(coll.calls)==1 and coll.doc['players']['10'][tier]==1
    asyncio.run(run())


def test_leaderboard_bounded_and_sorted_in_database():
    async def run():
        cursor=NS(to_list=AsyncMock(return_value=[{'rows':[{'user_id':'10','correct':30}]}]))
        coll=NS(aggregate=Mock(return_value=cursor)); store=CountingStore({'counting':coll})
        assert (await store.leaderboard(1,2,2,user_id=10))['rows']==[{'user_id':'10','correct':30}]
        pipeline=coll.aggregate.call_args.args[0]
        assert pipeline[0]=={'$match':{'_id':'1:2'}}
        rows=pipeline[-1]['$facet']['rows']
        assert rows[:3]==[{'$sort':{'correct':-1,'user_id':1}},{'$skip':10},{'$limit':10}]
        assert coll.aggregate.call_args.kwargs['maxTimeMS']==1800
        cursor.to_list.assert_awaited_once_with(length=1)
    asyncio.run(run())


def test_privacy_erases_new_stats_and_grace_data():
    async def run():
        coll=NS(update_many=AsyncMock(return_value=NS(modified_count=1)))
        assert await CountingStore({'counting':coll}).erase_player_data(10)==1
        query,update=coll.update_many.call_args.args
        assert {next(iter(q)) for q in query['$or']}=={'players.10','recent_accepted.user','participants','last_user','last_ended.participants','last_ended.last_user','restores.moderator'}
        assert update[1]=={'$unset':'players.10'}
        fields=update[0]['$set']
        assert fields['version']=={'$add':[{'$ifNull':['$version',0]},1]}
        assert fields['last_user']=={'$cond':[{'$eq':['$last_user',10]},0,'$last_user']}
        assert fields['participants']['$filter']['cond']=={'$ne':['$$entry',10]}
        assert fields['recent_accepted']['$filter']['cond']=={'$ne':['$$entry.user',10]}
        assert fields['restores']['$filter']['cond']=={'$ne':['$$entry.moderator',10]}
    asyncio.run(run())


def test_cross_language_conflict_without_prefix():
    for word in ('ni','shi','ba','set'):
        assert parse_number_word(word) is None
        assert ambiguous_number_word(word)
    for word in ('ja:ni','nb:ni','es:once','hi:do','ja:nijuugo'):
        assert parse_number_word(word) is None
    assert parse_number_word('one')==1
    assert parse_number_word('once')==11
    assert parse_number_word('tres')==3 # preserve pre-V2.1 Spanish
    assert parse_number_word('do')==2
    assert parse_number_word('i') is None # calculator imaginary unit


@pytest.mark.parametrize('doc,expected',[(None,{'count':0,'record':0}),({'count':25,'record':100},{'count':25,'record':100})])
def test_current_store_read_only(doc,expected):
    async def run():
        coll=NS(find_one=AsyncMock(return_value=doc),update_one=AsyncMock())
        store=CountingStore({'counting':coll})
        assert await store.current(1,2)==expected
        coll.find_one.assert_awaited_once_with({'_id':'1:2'},{'_id':0,'count':1,'record':1})
        coll.update_one.assert_not_awaited()
    asyncio.run(run())


@pytest.mark.parametrize('word,n',[('اکیس',21),('একুশ',21),('ਇੱਕੀ',21),('એકવીસ',21),('ఇరవై ఒకటి',21),('ಇಪ್ಪತ್ತೊಂದು',21),('ഇരുപത്തി ഒന്ന്',21),('ოცდაერთი',21),('enindvajset',21),('dve hiljade',2000),('две хиљаде',2000),('yigirma bir',21),('хорин нэг',21),('hogeita bat',21),('vinte e un',21)])
def test_new_language_examples(word,n):
    from utils.counting_numbers import parse_number_word
    assert parse_number_word(word)==n
