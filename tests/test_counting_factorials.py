"""Double factorial and termial agree across the rational and symbolic paths."""
import asyncio
import pytest
from utils.math_evaluator import Evaluator
from utils.math_worker import calculate, MathError
from test_counting_v2 import cog_module, make_game, make_message

@pytest.mark.parametrize('text,expected',[
    ('6!!/2',24),('7!!',105),('0!!',1),('1!!',1),('2!!',2),
    ('factorial2(6)',48),('(3!)!',720),('6?',21),('termial(6)',21),
    ('0?',0),('1?',1),('2(6?)',42),('3!!2',6),('6?2',42),
    ('6!!=48',48),('٦؟',None),('6?=21',21),('2^3?',64),
    ('(2+3)?',15),('1000000000000?',None),('200!!',None),
])
def test_fast_and_symbolic(text,expected,monkeypatch):
    # ASCII '?' is the termial operator; Arabic punctuation remains unsupported.
    if text=='٦؟':
        with pytest.raises(MathError): calculate(text)
        assert not asyncio.run(Evaluator().evaluate(text))['ok']
        return
    async def forbidden(*args,**kwargs):
        raise AssertionError('ordinary exact arithmetic must not spawn a worker')
    monkeypatch.setattr(asyncio,'create_subprocess_exec',forbidden)
    actual=asyncio.run(Evaluator().evaluate(text))
    symbolic=calculate(text)
    assert actual['ok'] and actual['integer']==expected
    assert symbolic['integer']==expected
    assert actual['result']==symbolic['result']

@pytest.mark.parametrize('text',['6!!!','201!!','factorial2(-1)','(-2)?','2.5?',
                                'factorial2(2,3)','termial()','1000000000001?',
                                'termial(2.5)','6?=20'])
def test_reject(text,monkeypatch):
    async def forbidden(*args,**kwargs): raise AssertionError('invalid arithmetic spawned worker')
    monkeypatch.setattr(asyncio,'create_subprocess_exec',forbidden)
    assert not asyncio.run(Evaluator().evaluate(text))['ok']
    with pytest.raises(MathError): calculate(text)

@pytest.mark.parametrize('text,expected',[('6!!/2',24),('6?',21),('termial(6)',21),('factorial2(6)',48)])
def test_live_listener_uses_actual_evaluator(cog_module,monkeypatch,text,expected):
    async def run():
        cog=make_game(cog_module,expected-1)
        cog.evaluator=Evaluator()
        monkeypatch.setattr(cog_module,'roll_encounter',lambda:None)
        msg=make_message(text)
        await cog.on_message(msg)
        assert cog.store.state['count']==expected
        msg.add_reaction.assert_awaited_once_with('✅')
        cog.cog_unload()
    asyncio.run(run())


def test_symbolic_combinations():
    assert calculate('6!!+sin(pi/2)')['integer']==49
    assert calculate('termial(6)+sin(pi/2)')['integer']==22

def test_question_mark_in_chat_is_not_math(cog_module):
    assert not cog_module.looks_like_math('5 bucks?')
    assert not cog_module.looks_like_math('i love this?')
    assert cog_module.looks_like_math('6?')
