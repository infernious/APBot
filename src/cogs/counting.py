"""AP Students mathematical counting game. Only acts in the configured channel."""
import asyncio
from collections import deque
import logging
import re
import time

import nextcord
from nextcord import Embed, Interaction, SlashOption, slash_command
from nextcord.ext import commands
from app_config import get_command_guild_ids, load_optional_config
from utils.math_evaluator import Evaluator, MAX_COUNT
from utils.math_worker import FUNCTIONS, CONSTANTS
from utils.counting_store import CountingStore, apply_count, apply_restore, ENCOUNTER_KEYS, LEADERBOARD_MAX_PAGE, LeaderboardBusy
from utils.counting_numbers import word_numbers, LANGUAGES, bare, conversational_number_word, classify_number_word
from utils.counting_easter_eggs import contextual_count, milestone_reply, roll_encounter, encounter_description, ENCOUNTERS

log=logging.getLogger(__name__)
GUILD_IDS=get_command_guild_ids(load_optional_config())
MOD_ROLES={'Trial Chat Moderator','Chat Moderator','Lead Moderator','Moderator','Admin'}
NO_MENTIONS=nextcord.AllowedMentions.none()
MAX_PENDING_COUNTS=32
REACTION_TTL=5.0
ENCOUNTER_TIER_BY_TITLE={title:key for key,(_,title,_) in zip(ENCOUNTER_KEYS,ENCOUNTERS)}
LEADERBOARD_TIMEOUT=2.0
BARE_TERMIAL=re.compile(r"\d+\s*\?+")
REACTION_QUEUE_SIZE=128
ANNOUNCEMENT_QUEUE_SIZE=64
LANGUAGE_LIST = ', '.join(sorted(LANGUAGES.values(), key=str.casefold))

HELP = '''**How to Play**
Start at **1** and take turns. Send the next number or an equal expression.
✅ Correct count • ❌ Wrong integer or counting twice in a row resets the streak • ⚠️ Invalid expressions or non-integer results are not counted.
Use `/test` to privately check an expression without affecting the game. Near-simultaneous duplicate counts by different users (within 1 second) are ignored.

**Basic Operations**
`a+b` addition, `a-b` subtraction, `a*b` multiplication, `a/b` division
`a^b` or `a**b` exponentiation; `n!` or `factorial(n)` factorial
`n!!` or `factorial2(n)` double factorial: `6!!/2` → 24
`n?` or `termial(n)` triangular number: `6?` → 21. A bare `n?` only counts when valid; use `termial(n)` for an explicit attempt.
`a % b`, `a mod b`, or `mod(a,b)` integer remainder: `17 mod 5` → 2. Use spaces around infix mod. Divisor cannot be zero.
`0b1010` binary → 10. Use the 0b prefix (up to 64 bits); plain digits are decimal.
`a=b` verifies that both sides are exactly equal.
Examples: `2^3` → 8; `5!` → 120; `1+1=2` → 2.

**Languages and Number Formats**
Unicode decimal digits: `٢١`, `۲۱`, `२१`, `２１` → 21; also in expressions.
Whole number words (0–2,000) in 75 languages: English `twenty-one`, Spanish `veintiuno`, French `vingt et un`, German `einundzwanzig`, Arabic `واحد وعشرون`, Hindi `इक्कीस`, Chinese/Japanese `二十一` → 21. Use `/count current` for the last and next number. Conflicting spellings are ignored; chat-like words count only when correct. Words must be the entire input.

**Constants and Formatting**
`pi` or `π`: pi; `e` or `ℯ`: Euler's number; `i` or `ⅈ`: imaginary unit (i² = -1).
Explicit and implicit multiplication work: `2*3`, `2(3+4)`, `2π`, `3x`, `2sin(π/2)`.
Unicode ×, ÷, −, √(...) and superscript digits are supported. Spaces between tokens are optional. Wrap an expression in one pair of backticks to prevent Discord italic formatting. Use parentheses to avoid ambiguous fractions: `1/(2(4))` → 1/8.

**Common Functions**
`sqrt(x)` square root: `sqrt(81)` → 9
`abs(x)` absolute value: `abs(-5)` → 5
`floor(x)` round down: `floor(3.8)` → 3
`ceil(x)` round up: `ceil(3.2)` → 4
`log(x,b)` logarithm of x in base b: `log(8,2)` → 3
`ln(x)` or `log(x)` natural logarithm: `ln(e^4)` → 4
`exp(x)` e raised to x: `exp(0)` → 1
`binomial(n,k)` choose k items from n: `binomial(10,3)` → 120

**Trigonometry**
`sin(x)`, `cos(x)`, `tan(x)`: sine, cosine, tangent.
`asin(x)`, `acos(x)`, `atan(x)`: inverse trig functions.
All angles use radians. `sin(π/2)` → 1.

**Summations (Σ)**
`sum(expression, variable, start, end)`
Integer bounds are inclusive.
`sum(k²,k,1,3)` → 1² + 2² + 3² = 14

**Products (Π)**
`prod(expression, variable, start, end)`
Same inputs as summation, but multiplies the terms.
`prod(k,k,1,4)` → 1 × 2 × 3 × 4 = 24

**Definite Integrals (∫)**
`integral(expression, variable, lower, upper)` or `int(...)`
Bounds must be finite and real.
`integral(2x,x,0,3)` → 9

**Derivatives**
`diff(expression, variable, point)`
Evaluates the first derivative at the given point.
`diff(3x²,x,2)` → 12

**FAQ and Limits**
• Does APBot round? No. A correct count must be an exact positive integer equal to the next number (up to 1 trillion). `2π` is not a valid count, but `2π/π` → 2. Zero and negative integers are wrong counts and can reset the game.
• Can I use variables? Yes, if bound inside sum, prod, integral or diff. `3x` alone is invalid.
• Can I undo a count by editing or deleting? No.
• Up to 250 characters; sums/products up to 200 terms with integer bounds between -10000 and 10000; factorial/double factorial up to 200; termial up to 1 trillion; binomial arguments up to 500; numeric exponent magnitude up to 100. Advanced calculations are rate-limited and may time out.
• Check answers with `/test`.'''



def duration(seconds):
    days,seconds=divmod(seconds,86400); hours,seconds=divmod(seconds,3600); minutes,seconds=divmod(seconds,60)
    return f'{days}d {hours}h {minutes}m' if days else f'{hours}h {minutes}m {seconds}s' if hours else f'{minutes}m {seconds}s'


def looks_like_math(text, classification=None):
    # Only delete obvious non-math conversation, not malformed math attempts.
    # Recognize math inside Discord inline code before sending it to the parser.
    text=bare(text)
    word,ambiguous=classify_number_word(text) if classification is None else classification
    if word is not None or ambiguous or text.isdecimal(): return True
    text=text.lstrip().lstrip('`').lstrip()
    # Common punctuation-only messages, ordinals and prose with trailing punctuation.
    if re.fullmatch(r'[.\-?!…]+|\d+(?:st|nd|rd|th|%)',text,re.I): return False
    if re.fullmatch(r'\([A-Za-z]{2,}\)',text) and text[1:-1].casefold() not in FUNCTIONS|CONSTANTS: return False
    if re.fullmatch(r'[A-Za-z]+(?:[ -][A-Za-z]+)+[!?.,]*',text):
        words=re.findall(r'[A-Za-z]+',text)
        if any(len(w)>1 and w.casefold() not in FUNCTIONS|CONSTANTS for w in words): return False
    # Obvious prose such as '5 bucks' and 'i love this' is chat, not a
    # malformed expression. Retain warnings for explicit math syntax.
    if not re.search(r'[+*/%^()=−×÷√!\-]',text):
        words=re.findall(r'(?:^|\s)([A-Za-z]{2,})(?=\s|$)',text.rstrip('?'))
        if any(w.casefold() not in FUNCTIONS and w.casefold() not in CONSTANTS for w in words): return False
    if text and text[0].isdecimal(): return True
    return bool(re.match(r'\s*(?:[\d.(+\-−π√ℯⅈ]|(?:pi|e|i|sqrt|abs|sin|cos|tan|asin|acos|atan|log|ln|exp|floor|ceil|factorial|factorial2|termial|binomial|sum|prod|integral|int|diff|mod)\b)',text,re.I))


class FeedbackLane:
    """Bounded FIFO for best-effort Discord I/O, never awaited under the game lock."""
    def __init__(self,name,limit):
        self.name=name
        self.limit=limit
        self.items=deque()
        self.worker=None
        self.closed=False
        self.last_warning=float('-inf')

    def submit(self,callback,*args,priority=0,ttl=None,**kwargs):
        # Critical reset/invalid feedback can evict an optional stale success.
        # Existing FIFO order within each priority class is preserved.
        if self.closed: return None
        if len(self.items)>=self.limit:
            if priority or ttl is not None:
                index=next((i for i,item in enumerate(self.items) if item[5]<priority or (priority==0 and item[5]==0 and item[6] is not None)),None)
                if index is not None:
                    dropped=self.items[index]; del self.items[index]
                    if not dropped[3].done(): dropped[3].set_result(False)
                    log.debug('Counting %s feedback evicted at depth %d',self.name,len(self.items))
                else: return self._overflow()
            else: return self._overflow()
        done=asyncio.get_running_loop().create_future()
        item=(callback,args,kwargs,done,time.monotonic(),priority,ttl)
        if priority:
            index=next((i for i,queued in enumerate(self.items) if queued[5]<priority),len(self.items))
            self.items.insert(index,item)
        else: self.items.append(item)
        if self.worker is None or self.worker.done(): self.worker=asyncio.create_task(self.drain())
        return done

    def _overflow(self):
        now=time.monotonic()
        if now-self.last_warning>=10:
            log.warning('Counting %s feedback full (depth=%d); notification skipped',self.name,len(self.items))
            self.last_warning=now
        return None

    async def drain(self):
        while self.items:
            callback,args,kwargs,done,queued_at,priority,ttl=self.items.popleft()
            started=time.monotonic()
            success=False
            try:
                if ttl is not None and started-queued_at>ttl:
                    log.debug('Counting %s stale feedback skipped (depth=%d)',self.name,len(self.items))
                else:
                    result=await callback(*args,**kwargs)
                    success=result is not False
            except Exception:
                log.exception('Counting %s feedback failed',self.name)
            finally:
                if not done.done(): done.set_result(success)
                log.debug('Counting %s feedback: queue=%.3fs delivery=%.3fs depth=%d',
                          self.name,started-queued_at,time.monotonic()-started,len(self.items))

    def clear_pending(self):
        while self.items:
            _,_,_,done,_,_,_=self.items.popleft()
            if not done.done(): done.set_result(False)

    def close(self):
        self.closed=True
        self.clear_pending()
        if self.worker is not None and not self.worker.done(): self.worker.cancel()


class Counting(commands.Cog):
    def __init__(self,bot):
        self.bot=bot
        self.evaluator=Evaluator()
        word_numbers()  # Warm the shared table before the first count.
        # Share lock and store per bot instance; Mongo CAS protects against stale writes.
        if not hasattr(bot,'_counting_lock'): bot._counting_lock=asyncio.Lock()
        self.lock=bot._counting_lock
        self.store=CountingStore(bot.db.base_db.database)
        self.pending=0
        self.evaluator.counting_pending=lambda: self.pending>0 or self.lock.locked()
        self.last_confirmation=None
        self.test_times={}
        self.leaderboard_times={}
        self.reactions=FeedbackLane('reaction',REACTION_QUEUE_SIZE)
        self.announcements=FeedbackLane('announcement',ANNOUNCEMENT_QUEUE_SIZE)
        self.last_overload_warning=float('-inf')

    def cog_unload(self):
        self.reactions.close()
        self.announcements.close()

    def guild_allowed(self,guild):
        return guild is not None and str(guild.id)==str(self.bot.config.get('guild_id'))

    def channel_id(self):
        try: return int(self.bot.config.get('counting_channel_id',0) or 0)
        except (ValueError,TypeError): return 0

    def is_channel(self,message):
        return self.guild_allowed(message.guild) and self.channel_id()!=0 and message.channel.id==self.channel_id()

    def can_restore(self,member):
        configured=self.bot.config.get('counting_moderator_role_ids',[]) or []
        roles={str(x) for x in configured}
        if getattr(getattr(member,'guild_permissions',None),'administrator',False): return True
        return any(str(r.id) in roles or (not roles and r.name in MOD_ROLES) for r in getattr(member,'roles',[]))

    async def react(self,message,emoji):
        try: await message.add_reaction(emoji)
        except nextcord.HTTPException:
            log.warning('Counting reaction failed for %s',message.id)
            return False
        return True

    async def notice(self,message,text):
        try: await message.channel.send(text,allowed_mentions=NO_MENTIONS,delete_after=12)
        except nextcord.HTTPException: log.warning('Counting notice failed')

    async def celebrate(self,message,milestone,encounter):
        # Rewards are rolled once per accepted candidate, committed with the count,
        # and announced only after successful CAS.
        if milestone:
            try:
                await message.reply(milestone,mention_author=False,allowed_mentions=NO_MENTIONS)
            except nextcord.HTTPException:
                log.warning('Counting milestone reply failed for %s',message.id)
        if encounter:
            title,color=encounter
            embed=Embed(title=title,description=encounter_description(title,message.author.mention),color=color)
            try:
                await message.reply(embed=embed,mention_author=False,allowed_mentions=NO_MENTIONS)
            except nextcord.HTTPException:
                log.warning('Counting encounter reply failed for %s',message.id)

    def queue_feedback(self,lane,callback,*args,**kwargs):
        future=lane.submit(callback,*args,**kwargs)
        return [future] if future is not None else []

    async def evaluate_expression(self,text,classification=None,*,user_id=None,counting=False):
        word,ambiguous=classify_number_word(text) if classification is None else classification
        if word is not None:
            return {'ok':True,'integer':word,'result':str(word),'approximation':None}
        if ambiguous:
            return {'ok':False,'error':'Ambiguous number word. Use another spelling or digits.'}
        if ':' in bare(text):
            return {'ok':False,'error':'Use a number word directly or a valid mathematical expression.'}
        return await self.evaluator.evaluate(text,user_id=user_id,counting=counting,word_checked=True)

    async def process_count(self,message,text,classification):
        """Called under the shared lock. Only evaluation and DB I/O may block it."""
        started=time.monotonic()
        word,_=classification
        bare_termial=BARE_TERMIAL.fullmatch(bare(text)) is not None
        result=await self.evaluate_expression(text,classification,user_id=message.author.id,counting=True)
        evaluated=time.monotonic()
        if not result['ok'] or result.get('integer') is None:
            if bare_termial: return None
            return (self.queue_feedback(self.reactions,self.react,message,'⚠️',priority=True)+
                    self.queue_feedback(self.announcements,self.notice,message,
                        'Not counted. '+result.get('error','Use an exact integer within the supported range.')+' Try `/test`.'))
        number=result['integer']
        rolled=False; encounter=None
        for _ in range(3):
            old=await self.store.read(message.guild.id,message.channel.id,include_history=False)
            accepted_number=contextual_count(text,number,old['count']+1)
            # A same-member retry after missing/pending feedback is not a new
            # count. Preserve ordinary same-member reset behavior otherwise.
            receipt=self.last_confirmation
            if (receipt and old['count']>0 and old['last_message']==receipt[0]
                    and old['last_user']==message.author.id and accepted_number==old['count']
                    and message.id>old['last_message']
                    and (receipt[1] is None or not receipt[1].done() or receipt[1].cancelled() or not receipt[1].result())):
                return self.queue_feedback(self.reactions,self.react,message,'↩️',priority=True)
            sent_ms=(message.id >> 22)  # Discord snowflake milliseconds; epoch cancels out.
            action,new,stats=apply_count(old,accepted_number,message.author.id,message.id,time.time(),sent_ms=sent_ms)
            if action=='duplicate':
                log.debug('Counting ignored stale/duplicate message %s (last=%s)',message.id,old['last_message'])
                return []
            # Chat-like foreign words remain valid when correct; wrong ones are chat.
            if action=='reset' and (bare_termial or (word is not None and conversational_number_word(text))):
                return None  # Delete outside the lock, independently of announcements.
            if action=='accepted':
                if not rolled:
                    encounter=roll_encounter(); rolled=True
                tier=ENCOUNTER_TIER_BY_TITLE.get(encounter[0]) if encounter else None
                new['_player_event']={'user':message.author.id,'action':action,'number':accepted_number,'encounter':tier}
            elif action=='reset':
                new['_player_event']={'user':message.author.id,'action':action}
            if await self.store.commit(old,new): break
        else:
            return self.queue_feedback(self.announcements,self.notice,message,
                'Count not recorded because the game changed concurrently. Try again.')
        log.debug('Counting state: evaluation=%.3fs database=%.3fs',
                  evaluated-started,time.monotonic()-evaluated)
        if action=='forgiven':
            return self.queue_feedback(self.reactions,self.react,message,'↩️',priority=1)
        if action=='accepted':
            feedback=self.queue_feedback(self.reactions,self.react,message,'✅',ttl=REACTION_TTL)
            self.last_confirmation=(message.id,feedback[0] if feedback else None)
            milestone=milestone_reply(new['count'],text)
            if milestone or encounter:
                feedback+=self.queue_feedback(self.announcements,self.celebrate,message,milestone,encounter)
            if stats['record']:
                feedback+=self.queue_feedback(self.announcements,message.channel.send,
                    f"New all-time counting record: **{new['count']:,}**!",allowed_mentions=NO_MENTIONS)
            return feedback
        self.last_confirmation=None
        description=('The same member counted twice in a row.' if stats['reason']=='same_user' else f"Expected **{stats['expected']:,}**, but received **{stats['received']:,}**.")
        embed=Embed(title='Count ruined!' if stats['count'] else 'Incorrect count',description=description,color=0xED4245)
        embed.add_field(name='Final count',value=f"{stats['count']:,}")
        embed.add_field(name='All-time record',value=f"{stats['record']:,}")
        embed.add_field(name='Participants',value=str(stats['participants']))
        embed.add_field(name='Streak duration',value=duration(stats['duration']))
        embed.set_footer(text='Restart from 1! Use /count help to explore supported math functions.')
        return (self.queue_feedback(self.reactions,self.react,message,'❌',priority=2)+
                self.queue_feedback(self.announcements,message.channel.send,embed=embed,allowed_mentions=NO_MENTIONS,priority=2))

    async def delete_chat(self,message):
        try: await message.delete()
        except nextcord.HTTPException: log.warning('Could not remove non-counting message %s',message.id)

    @commands.Cog.listener()
    async def on_message(self,message):
        if not self.is_channel(message) or message.author.bot or getattr(message,'webhook_id',None): return
        if message.type not in (nextcord.MessageType.default,nextcord.MessageType.reply): return
        text=message.content.strip()
        classification=classify_number_word(text)
        if not looks_like_math(text,classification):
            await self.delete_chat(message)
            return
        if self.pending>=MAX_PENDING_COUNTS:
            now=time.monotonic()
            if now-self.last_overload_warning>=10:
                log.warning('Counting state queue full; count skipped')
                self.last_overload_warning=now
            feedback=self.queue_feedback(self.reactions,self.react,message,'⚠️',priority=True)
            if feedback: await asyncio.gather(*feedback)
            return
        self.pending+=1
        queued_at=time.monotonic()
        feedback=[]
        try:
            async with self.lock:
                log.debug('Counting lock wait=%.3fs',time.monotonic()-queued_at)
                feedback=await self.process_count(message,text,classification)
        except Exception:
            log.exception('Counting message processing failed')
            feedback=self.queue_feedback(self.announcements,self.notice,message,
                'Counting could not finish processing this message. Ask a moderator if the state looks wrong.')
        finally:
            # Discord I/O does not consume a slot in the state-processing backlog.
            self.pending-=1
        if feedback is None: await self.delete_chat(message)
        elif feedback: await asyncio.gather(*feedback)

    @slash_command(name='test',description='Privately evaluate a mathematical expression',guild_ids=GUILD_IDS)
    async def math_test(self,inter:Interaction,expression:str=SlashOption(description='Mathematical expression',required=True)):
        await inter.response.defer(ephemeral=True)
        if not self.guild_allowed(inter.guild):
            return await inter.followup.send('This command is available in AP Students only.',ephemeral=True)
        now=time.monotonic()
        # Prune expired entries and limit requests without storing expressions or user histories.
        self.test_times={k:v for k,v in self.test_times.items() if now-v<3}
        if inter.user.id in self.test_times:
            return await inter.followup.send('Please wait 3 seconds between tests.',ephemeral=True)
        if len(self.test_times)>=2048:
            return await inter.followup.send('Calculator busy. Try again shortly.',ephemeral=True)
        self.test_times[inter.user.id]=now
        try:
            result=await self.evaluate_expression(expression,user_id=inter.user.id)
            if not result['ok']:
                return await inter.followup.send('Unable to evaluate: '+result['error'],ephemeral=True,allowed_mentions=NO_MENTIONS)
            n=result.get('integer')
            embed=Embed(title='Expression Evaluator',color=0x57F287 if n is not None and n>0 else 0xF0B232)
            embed.add_field(name='Result',value=result['result'],inline=False)
            if result.get('approximation') and result['approximation']!=result['result']:
                embed.add_field(name='Approximation',value=result['approximation'],inline=False)
            embed.set_footer(text=('Valid counting expression' if n is not None and n>0 else 'Not a supported positive integer')+' • Count unchanged')
            await inter.followup.send(embed=embed,ephemeral=True,allowed_mentions=NO_MENTIONS)
        except Exception:
            # Do not log private expression content or send a public error.
            await inter.followup.send('Calculator unavailable. Try again later.',ephemeral=True)

    @slash_command(name='count',description='Mathematical counting game',guild_ids=GUILD_IDS)
    async def count(self,inter:Interaction):
        pass

    @count.subcommand(name='help',description='Counting rules and mathematical syntax')
    async def count_help(self,inter:Interaction):
        embed=Embed(title='Counting Help',description=HELP,color=0x5865F2)
        embed.add_field(name=f'Supported languages ({len(LANGUAGES)})',value=LANGUAGE_LIST,inline=False)
        await inter.response.send_message(embed=embed,ephemeral=True)

    @count.subcommand(name='current',description='Privately check the last accepted count and the next number')
    async def count_current(self,inter:Interaction):
        if not self.guild_allowed(inter.guild) or not self.channel_id():
            return await inter.response.send_message('Counting is not configured here.',ephemeral=True)
        await inter.response.defer(ephemeral=True)
        try:
            state=await self.store.current(inter.guild.id,self.channel_id())
            current=state['count']
            next_text=f'{current+1:,}' if current<MAX_COUNT else 'Maximum reached'
            description=(f'**Current count (last accepted):** {current:,}\n'
                         f'**Next expected number:** {next_text}')
            await inter.followup.send(embed=Embed(title='Current counting progress',description=description,color=0x5865F2),ephemeral=True,allowed_mentions=NO_MENTIONS)
        except Exception:
            log.exception('Counting current state unavailable')
            await inter.followup.send('Counting progress unavailable. Try again later.',ephemeral=True)

    @count.subcommand(name='leaderboard',description='Public leaderboard of correct counting contributions')
    async def count_leaderboard(self,inter:Interaction,page:int=SlashOption(description='Page (10 players per page)',required=False,default=1,min_value=1,max_value=LEADERBOARD_MAX_PAGE)):
        if not self.guild_allowed(inter.guild) or not self.channel_id():
            return await inter.response.send_message('Counting is not configured here.',ephemeral=True)
        now=time.monotonic()
        self.leaderboard_times={k:v for k,v in self.leaderboard_times.items() if now-v<3}
        if inter.user.id in self.leaderboard_times:
            return await inter.response.send_message('Please wait 3 seconds between leaderboard requests.',ephemeral=True)
        if len(self.leaderboard_times)>=2048:
            return await inter.response.send_message('Leaderboard busy; retry shortly.',ephemeral=True)
        self.leaderboard_times[inter.user.id]=now
        # Decide visibility before the initial response. Bound the query to
        # leave time within Discord's three-second interaction deadline.
        try:
            result=await asyncio.wait_for(self.store.leaderboard(inter.guild.id,self.channel_id(),page,user_id=inter.user.id),LEADERBOARD_TIMEOUT)
            rows=result['rows']; personal=result['personal']; total=result['total']
            def accuracy(row):
                correct=row['correct']; attempts=correct+row.get('resets',0)
                return f'{100*correct/attempts:.1f}%' if attempts else '—'
            embed=Embed(title='🏆 Counting Leaderboard',description=None if rows else 'No players on this page yet.',color=0x5865F2)
            if rows:
                players=[]; counts=[]; accuracies=[]
                for i,row in enumerate(rows,1):
                    rank=(page-1)*10+i
                    marker=('🥇','🥈','🥉')[rank-1] if rank<=3 else f'**{rank}.**'
                    players.append(f"{marker} <@{row['user_id']}>")
                    counts.append(f"**{row['correct']:,}**")
                    accuracies.append(accuracy(row))
                for label,values in [('Player',players),('Counts',counts),('Accuracy',accuracies)]:
                    embed.add_field(name=label,value='\n'.join(values),inline=True)
            if personal:
                count_label='count' if personal['correct']==1 else 'counts'
                your_rank=(f"**#{personal['rank']:,}** | **{personal['correct']:,}** {count_label} | {accuracy(personal)} accuracy")
            else:
                your_rank='Unranked'
            embed.add_field(name='Your Rank',value=your_rank,inline=False)
            pages=max(1,(total+9)//10)
            embed.set_footer(text=f'Page {page} / {pages:,}')
        except (LeaderboardBusy, asyncio.TimeoutError):
            return await inter.response.send_message('Leaderboard busy. Try again shortly.',ephemeral=True)
        except Exception:
            log.exception('Counting leaderboard unavailable')
            return await inter.response.send_message('Leaderboard unavailable. Try again later.',ephemeral=True)
        await inter.response.send_message(embed=embed,ephemeral=False,allowed_mentions=NO_MENTIONS)

    @count.subcommand(name='stats',description='View your counting statistics')
    async def count_stats(self,inter:Interaction):
        await inter.response.defer(ephemeral=True)
        if not self.guild_allowed(inter.guild) or not self.channel_id():
            return await inter.followup.send('Counting is not configured here.',ephemeral=True)
        try:
            player=await self.store.player(inter.guild.id,self.channel_id(),inter.user.id)
            correct=player.get('correct',0); resets=player.get('resets',0)
            accuracy=f'{100*correct/(correct+resets):.1f}%' if correct+resets else '—'
            embed=Embed(title='Your counting statistics',color=0x5865F2)
            for label,value in [('Correct counts',correct),('Resets / incorrect attempts',resets),('Accuracy',accuracy),('Highest correct number',player.get('highest',0)),('Encounters',sum(player.get(k,0) for k in ENCOUNTER_KEYS))]:
                embed.add_field(name=label,value=str(value),inline=True)
            await inter.followup.send(embed=embed,ephemeral=True,allowed_mentions=NO_MENTIONS)
        except Exception:
            log.exception('Counting stats unavailable')
            await inter.followup.send('Statistics unavailable. Try again later.',ephemeral=True)

    @count.subcommand(name='restore',description='Restore a count (moderators only)')
    async def restore(self,inter:Interaction,number:int=SlashOption(description='Last correct number to restore',required=True,min_value=0,max_value=MAX_COUNT),reason:str=SlashOption(description='Reason for restoring',required=True)):
        await inter.response.defer(ephemeral=True)
        if not self.guild_allowed(inter.guild) or not self.can_restore(inter.user):
            return await inter.followup.send('Only authorized moderators can restore a count.',ephemeral=True)
        if not self.channel_id() or inter.channel_id!=self.channel_id():
            return await inter.followup.send('Run this in the configured counting channel.',ephemeral=True)
        try:
            async with self.lock:
                old=await self.store.read(inter.guild.id,inter.channel_id)
                new=apply_restore(old,number,inter.user.id,reason,time.time())
                committed=await self.store.commit(old,new)
                announcement=None
                if committed:
                    self.last_confirmation=None
                    embed=Embed(title='Count Restored',description=f"Previous count: **{old['count']:,}**\nRestored count: **{number:,}**\nNext number: **{number+1:,}**",color=0x57F287)
                    embed.add_field(name='Reason',value=reason,inline=False)
                    embed.add_field(name='Restored by',value=inter.user.mention)
                    announcement=self.announcements.submit(inter.channel.send,embed=embed,allowed_mentions=NO_MENTIONS,priority=2)
            if not committed:
                return await inter.followup.send('Count changed concurrently. Retry the command.',ephemeral=True)
            if announcement is None or not await announcement:
                return await inter.followup.send('Count restored in MongoDB, but the public announcement failed.',ephemeral=True)
            await inter.followup.send('Count restored.',ephemeral=True)
        except ValueError as error:
            await inter.followup.send(str(error),ephemeral=True)
        except Exception:
            log.exception('Count restore failed')
            await inter.followup.send('Could not confirm restoration. Check the game state before retrying.',ephemeral=True)


def setup(bot):
    bot.add_cog(Counting(bot))
