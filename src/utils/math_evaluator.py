"""Async interface shared by /test and the counting channel."""
import asyncio
import json
import os
from pathlib import Path
import re
import sys
import time
from utils.math_worker import Parser, MathError
from utils.math_fast import evaluate_tree, SymbolicRequired
from utils.counting_numbers import bare, decimal_digits, parse_number_word

MAX_COUNT=10**12
SYMBOLIC_COOLDOWN=3.0
COUNTING_WALL_TIMEOUT=3.0
WORKER=Path(__file__).with_name('math_worker.py').resolve()

def worker_limit():
    # Preserve the VPS's existing one-worker restriction by default.
    try: return max(1,min(2,int(os.getenv('APBOT_MATH_MAX_WORKERS','1'))))
    except ValueError: return 1


class Evaluator:
    def __init__(self):
        self.active=0
        self.max_workers=worker_limit()
        self.last_expensive={}
        self.next_expensive=0.0
        self.counting_pending=lambda: False
        self.max_user_history=2048

    async def evaluate(self, expression, *, user_id=None, counting=False, word_checked=False):
        text=expression.strip()
        if not text or len(text)>250:
            return {'ok':False,'error':'Use 1–250 characters.'}
        # Whole number words only; keep arbitrary sentences out of the calculator.
        word = None if word_checked else parse_number_word(text)
        if word is not None:
            return {'ok':True,'result':str(word),'integer':word,'approximation':None}
        text=decimal_digits(text)
        # Exact integer fast path; same bound as symbolic evaluation.
        literal=bare(text)
        if re.fullmatch(r'[0-9]{1,20}',literal) or re.fullmatch(r'0[bB][01]{1,64}',literal):
            n=int(literal,2) if literal.startswith(('0b','0B')) else int(literal)
            return {'ok':True,'result':str(n),'integer':n if n<=MAX_COUNT else None,'approximation':None}
        # Syntax validation and cheap arithmetic run in-process, with strict
        # grammar, token/depth, integer and intermediate-size limits.
        try:
            left,right=Parser(text).parse()
            return evaluate_tree(left,right)
        except MathError as exc:
            return {'ok':False,'error':str(exc)}
        except SymbolicRequired:
            pass
        if self.active>=self.max_workers or (not counting and user_id is not None and self.counting_pending()):
            return {'ok':False,'error':'Calculator busy. Try again shortly.','unavailable':True}
        # Only isolated symbolic work is metered. Direct tests/internal calls
        # without a Discord user ID can exercise the evaluator without cooldowns.
        if user_id is not None:
            now=time.monotonic()
            if now<self.next_expensive or now-self.last_expensive.get(user_id,float('-inf'))<8:
                return {'ok':False,'error':'Advanced calculator is cooling down. Try digits or simple arithmetic.','unavailable':True}
            if len(self.last_expensive)>=self.max_user_history:
                self.last_expensive.clear()  # global throttle still applies
            self.last_expensive[user_id]=now
            self.next_expensive=now+SYMBOLIC_COOLDOWN
        self.active+=1
        proc=None
        try:
            # Do not pass bot tokens or database credentials from the environment.
            env={k:os.environ[k] for k in ('SYSTEMROOT','WINDIR','LANG','LC_ALL') if k in os.environ}
            env.update({'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'})
            proc=await asyncio.create_subprocess_exec(sys.executable,'-I','-B',str(WORKER),*(['--counting'] if counting else []),stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL,env=env,cwd=str(WORKER.parent))
            out,_=await asyncio.wait_for(proc.communicate(text.encode('utf-8')),timeout=COUNTING_WALL_TIMEOUT if counting else 6)
            if proc.returncode!=0 or len(out)>4096:
                return {'ok':False,'error':'Expression exceeded the evaluation limit or worker unavailable.','unavailable':True}
            result=json.loads(out)
            if not isinstance(result,dict) or 'ok' not in result: raise ValueError('Invalid worker response')
            return result
        except asyncio.TimeoutError:
            return {'ok':False,'error':'Expression took too long to evaluate.','unavailable':True}
        except (OSError,ValueError,NotImplementedError):
            return {'ok':False,'error':'Calculator unavailable. Try again later.','unavailable':True}
        finally:
            try:
                if proc is not None and proc.returncode is None:
                    try: proc.kill()
                    except ProcessLookupError: pass
                    await proc.wait()
            finally:
                self.active-=1
                if user_id is not None:
                    # Cool down after completion, not just the start, so repeated
                    # timeouts cannot keep the single CPU continuously occupied.
                    self.next_expensive=max(self.next_expensive,time.monotonic()+SYMBOLIC_COOLDOWN)
