"""Pure counting transitions and a MongoDB compare-and-swap store."""
from copy import deepcopy
import asyncio
import logging
import time
from collections import OrderedDict

log=logging.getLogger(__name__)

MAX_COUNT=10**12
LEADERBOARD_MAX_PAGE=10000
DUPLICATE_WINDOW_MS=1000
RECENT_ACCEPTED_LIMIT=64
ENCOUNTER_KEYS=('mythical','legendary','epic','rare','uncommon')


class LeaderboardBusy(RuntimeError):
    """A request was throttled or invalidated; retry later."""


def initial(guild_id,channel_id):
    return {'_id':f'{guild_id}:{channel_id}','guild_id':guild_id,'channel_id':channel_id,
            'version':0,'count':0,'record':0,'last_user':None,'last_message':0,
            'participants':[],'started_at':None,'record_at_start':0,'announced_record':False,
            'last_ended':None,'restores':[]}


def apply_count(state,number,user_id,message_id,now,sent_ms=None):
    if message_id<=state['last_message']:
        return 'duplicate',state,{}
    new=state.copy()  # copy-on-write: unchanged arrays/snapshots are read-only
    new.pop('_player_event',None)
    new['last_message']=message_id
    # Discord snowflake time, not handler execution time. Retain a bounded history
    # so a duplicate can be forgiven even if another valid count has advanced it.
    recent=state.get('recent_accepted',[])
    if sent_ms is not None:
        for entry in reversed(recent):
            if (entry['number']==number and entry['user']!=user_id
                    and 0<=sent_ms-entry['ms']<=DUPLICATE_WINDOW_MS):
                return 'forgiven',new,{}
    expected=state['count']+1
    if number!=expected or state['last_user']==user_id:
        reason='same_user' if number==expected else 'wrong_number'
        stats={'count':state['count'],'record':state['record'],'participants':len(state['participants']),
               'duration':max(0,int(now-state['started_at'])) if state['started_at'] is not None else 0,
               'expected':expected,'received':number,'reason':reason}
        if state['count']>0:
            new['last_ended']={k:deepcopy(state[k]) for k in ('count','last_user','participants','started_at','record_at_start','announced_record')}
        new.update(count=0,last_user=None,participants=[],started_at=None,record_at_start=state['record'],announced_record=False,recent_accepted=[])
        return 'reset',new,stats
    if state['count']==0:
        new.update(started_at=now,record_at_start=state['record'],announced_record=False)
    new['count']=number
    new['last_user']=user_id
    if sent_ms is not None:
        new['recent_accepted']=([e for e in recent if 0<=sent_ms-e['ms']<=DUPLICATE_WINDOW_MS]+[{'number':number,'user':user_id,'ms':sent_ms}])[-RECENT_ACCEPTED_LIMIT:]
    if user_id not in new['participants']:
        new['participants']=[*new['participants'],user_id]
    new['record']=max(state['record'],number)
    record=new['record_at_start']>0 and number>new['record_at_start'] and not new['announced_record']
    if record: new['announced_record']=True
    return 'accepted',new,{'record':record}


def apply_restore(state,number,moderator,reason,now):
    if not 0<=number<=state['record'] or number>MAX_COUNT:
        raise ValueError('Restore must be between 0 and the existing all-time record.')
    if not reason.strip() or len(reason)>300:
        raise ValueError('Provide a reason of 1–300 characters.')
    new=deepcopy(state)
    snapshot=state.get('last_ended')
    if number==state['count']:
        raise ValueError('The count is already at that number.')
    if number>0 and snapshot and snapshot['count']==number:
        new.update(deepcopy(snapshot))
    else:
        new.update(count=number,last_user=None,participants=[],started_at=now if number else None,
                   record_at_start=state['record'],announced_record=False)
    new.pop('_player_event',None)
    new['recent_accepted']=[]  # A restore must never revive the grace window.
    new['restores']=(state.get('restores',[])+[{'moderator':moderator,'from':state['count'],'to':number,'reason':reason,'at':now}])[-100:]
    return new


class CountingStore:
    _privacy_generation=0
    def __init__(self,database):
        self.collection=database['counting']
        self._leaderboard_cache=OrderedDict()
        self._leaderboard_lock=asyncio.Lock()
        self._leaderboard_next=0.0
        self._cache_generation=CountingStore._privacy_generation

    async def read(self,guild_id,channel_id,*,include_history=True):
        key=f'{guild_id}:{channel_id}'
        projection={'players':0} if include_history else {'players':0,'restores':0,'last_ended':0}
        state=await self.collection.find_one({'_id':key},projection)
        if state is not None: return state
        # Initialize only a missing game. Existing games need one read, not an upsert plus a read.
        from pymongo.errors import DuplicateKeyError
        default=initial(guild_id,channel_id)
        try:
            await self.collection.update_one({'_id':default['_id']},{'$setOnInsert':default},upsert=True)
        except DuplicateKeyError:
            pass
        state=await self.collection.find_one({'_id':default['_id']},projection)
        if state is None: raise RuntimeError('Counting state unavailable.')
        return state

    async def commit(self,old,new):
        # One CAS update atomically commits game state and the player's counters.
        # Never fetch or replace the potentially large player map in the hot path.
        fields={k:v for k,v in new.items() if k not in {'_id','version','players','_player_event'} and (k not in old or v!=old[k])}
        fields['version']=old['version']+1
        update={'$set':fields}
        # One new participant can be appended server-side rather than sending
        # the complete participant array. Keep full replacement for resets and
        # moderator restores. No other writer can change state without CAS.
        previous=old.get('participants',[])
        participants=fields.get('participants')
        if (new.get('_player_event',{}).get('action')=='accepted' and participants is not None
                and len(participants)==len(previous)+1 and participants[:-1]==previous):
            update['$addToSet']={'participants':participants[-1]}
            del fields['participants']
        event=new.get('_player_event')
        if event:
            prefix='players.'+str(int(event['user']))+'.'
            if event['action']=='accepted':
                update['$inc']={prefix+'correct':1}
                update['$max']={prefix+'highest':event['number']}
                if event.get('encounter') in ENCOUNTER_KEYS:
                    update['$inc'][prefix+event['encounter']]=1
            elif event['action']=='reset':
                update['$inc']={prefix+'resets':1}
        try:
            result=await self.collection.update_one({'_id':old['_id'],'version':old['version']},update)
            return result.modified_count==1
        except Exception:
            # A network failure can happen after Mongo applied the write.
            # Never blindly retry a possibly-applied $inc/reward. Confirm a
            # count only if the exact message ID and next version are visible.
            mid=new.get('last_message')
            if mid is None or mid==old.get('last_message'): raise
            actual=await self.collection.find_one({'_id':old['_id']},{'version':1,'last_message':1})
            if actual and actual.get('last_message')==mid and actual.get('version',0)>=old['version']+1:
                log.warning('Counting write acknowledgement recovered for message %s',mid)
                return True
            raise

    async def erase_player_data(self,user_id):
        # Remove structured user identifiers from all game state and history.
        # Single pipeline update per document also bumps CAS version. Audit
        # reasons are free text; discard the erased moderator's entries.
        uid=int(user_id); path='players.'+str(uid)
        query={'$or':[{path:{'$exists':True}},{'recent_accepted.user':uid},
                       {'participants':uid},{'last_user':uid},
                       {'last_ended.participants':uid},{'last_ended.last_user':uid},
                       {'restores.moderator':uid}]}
        def without(field,condition):
            return {'$filter':{'input':{'$ifNull':[field,[]]},'as':'entry','cond':condition}}
        def anonymize(field):
            return {'$cond':[{'$eq':[field,uid]},0,field]}
        pipeline=[{'$set':{
            'participants':without('$participants',{'$ne':['$$entry',uid]}),
            'last_user':anonymize('$last_user'),
            'last_ended':{'$cond':[{'$ne':[{'$ifNull':['$last_ended',None]},None]},
                {'$mergeObjects':['$last_ended',{
                    'participants':without('$last_ended.participants',{'$ne':['$$entry',uid]}),
                    'last_user':anonymize('$last_ended.last_user')}]},None]},
            'recent_accepted':without('$recent_accepted',{'$ne':['$$entry.user',uid]}),
            'restores':without('$restores',{'$ne':['$$entry.moderator',uid]}),
            'version':{'$add':[{'$ifNull':['$version',0]},1]},
        }},{'$unset':path}]
        result=await self.collection.update_many(query,pipeline)
        CountingStore._privacy_generation+=1
        self._leaderboard_cache.clear()
        return result.modified_count

    async def current(self,guild_id,channel_id):
        # Read-only snapshot; do not initialize a game or fetch player data.
        doc=await self.collection.find_one({'_id':f'{guild_id}:{channel_id}'},{'_id':0,'count':1,'record':1})
        return doc if doc is not None else {'count':0,'record':0}

    async def player(self,guild_id,channel_id,user_id):
        key=str(int(user_id))
        doc=await self.collection.find_one({'_id':f'{guild_id}:{channel_id}'},{'players.'+key:1,'_id':0})
        return (doc or {}).get('players',{}).get(key,{})

    async def leaderboard(self,guild_id,channel_id,page=1,size=10,*,user_id):
        # A bounded TTL cache and single-flight admission limit expensive
        # aggregation requests. No leaderboard operation is on the count path.
        page=max(1,min(int(page),LEADERBOARD_MAX_PAGE)); size=max(1,min(int(size),20))
        key=(guild_id,channel_id,page,size,int(user_id))
        if self._cache_generation!=CountingStore._privacy_generation:
            self._leaderboard_cache.clear()
            self._cache_generation=CountingStore._privacy_generation
        now=time.monotonic()
        cached=self._leaderboard_cache.get(key)
        if cached and now-cached[0]<15:
            self._leaderboard_cache.move_to_end(key)
            return cached[1]
        if self._leaderboard_lock.locked() or now<self._leaderboard_next:
            raise LeaderboardBusy('Leaderboard busy; retry shortly.')
        async with self._leaderboard_lock:
            generation=CountingStore._privacy_generation
            try:
                rows=await self._query_leaderboard(guild_id,channel_id,page,size,user_id=user_id)
                # Do not publish a cached result from before privacy deletion.
                if generation!=CountingStore._privacy_generation:
                    raise LeaderboardBusy('Leaderboard changed; retry shortly.')
                self._leaderboard_cache[key]=(time.monotonic(),rows)
                self._leaderboard_cache.move_to_end(key)
                while len(self._leaderboard_cache)>32: self._leaderboard_cache.popitem(last=False)
                return rows
            finally:
                self._leaderboard_next=time.monotonic()+1

    async def _query_leaderboard(self,guild_id,channel_id,page,size,*,user_id):
        # One aggregation gives the page and exact caller rank from the same
        # player map. Only the page branch sorts; the rank branch counts peers
        # ahead of the caller using the identical correct-count / ID ordering.
        uid=str(int(user_id))
        own=f'$players.{uid}'
        pipeline=[
            {'$match':{'_id':f'{guild_id}:{channel_id}'}},
            {'$project':{'players':{'$objectToArray':{'$ifNull':['$players',{}]}},
                         'own_correct':{'$ifNull':[own+'.correct',0]},
                         'own_resets':{'$ifNull':[own+'.resets',0]}}},
            {'$unwind':'$players'},
            {'$match':{'players.v.correct':{'$gt':0}}},
            {'$project':{'_id':0,'user_id':'$players.k','correct':'$players.v.correct',
                         'resets':{'$ifNull':['$players.v.resets',0]},
                         'own_correct':1,'own_resets':1}},
            {'$facet':{
                'rows':[{'$sort':{'correct':-1,'user_id':1}},
                        {'$skip':(page-1)*size},{'$limit':size},
                        {'$project':{'own_correct':0,'own_resets':0}}],
                'personal':[{'$match':{'own_correct':{'$gt':0}}},
                            {'$group':{'_id':None,'correct':{'$first':'$own_correct'},
                                       'resets':{'$first':'$own_resets'},
                                       'rank':{'$sum':{'$cond':[{'$or':[
                                           {'$gt':['$correct','$own_correct']},
                                           {'$and':[{'$eq':['$correct','$own_correct']},
                                                    {'$lt':['$user_id',uid]}]}]},1,0]}}}},
                            {'$project':{'_id':0,'correct':1,'resets':1,
                                         'rank':{'$add':['$rank',1]}}}],
                'total':[{'$count':'players'}]}}]
        try:
            result=await self.collection.aggregate(pipeline,maxTimeMS=1800).to_list(length=1)
        except Exception as exc:
            # MongoDB error 50 is MaxTimeMSExpired (an expected query limit).
            if getattr(exc,'code',None)==50:
                raise LeaderboardBusy('Leaderboard query timed out; retry shortly.') from exc
            raise
        doc=result[0] if result else {}
        return {'rows':doc.get('rows',[]),'personal':next(iter(doc.get('personal',[])),None),
                'total':next(iter(doc.get('total',[])),{}).get('players',0)}
