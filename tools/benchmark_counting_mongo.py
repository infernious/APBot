"""Real MongoDB integration/latency check; only a disposable collection in ap-test.
Run from repo root: python tools/benchmark_counting_mongo.py --run
Reads APBOT_DATABASE_CONNECT_URL from the environment or src/.env.
No Discord connection. Never accesses the actual counting collection.
"""
import argparse
import asyncio
import os
from pathlib import Path
import statistics
import sys
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from utils.counting_store import CountingStore, initial, apply_count


def p95(values):
    return sorted(values)[max(0,(len(values)*95+99)//100-1)]


async def run(uri,iterations):
    from motor.motor_asyncio import AsyncIOMotorClient
    from bson import BSON
    client=AsyncIOMotorClient(uri,serverSelectionTimeoutMS=5000)
    db=client['ap-test']
    name='counting_review_bench_'+uuid.uuid4().hex
    collection=db[name]
    store=CountingStore({'counting':collection})
    print('Database: ap-test; disposable collection:',name,flush=True)
    try:
        await client.admin.command('ping')
        for participants in (1000,10000,50000):
            ids=[100000000000000000+i for i in range(participants)]
            state=initial(1,2)
            state.update(count=participants,record=participants,last_user=ids[-1],last_message=100,
                participants=ids,started_at=time.time(),players={str(uid):{'correct':i%100+1,'highest':i+1,'resets':0,'mythical':0} for i,uid in enumerate(ids)},
                restores=[{'moderator':ids[0],'from':0,'to':1,'reason':'synthetic audit'*15,'at':0} for _ in range(100)])
            state['last_ended']={'count':participants,'last_user':ids[0],'participants':ids,'started_at':0,'record_at_start':0,'announced_record':False}
            print(f'\n{participants:,} synthetic players; BSON {len(BSON.encode(state))/1048576:.2f} MiB',flush=True)
            await collection.replace_one({'_id':state['_id']},state,upsert=True)
            reads=[]; writes=[]; totals=[]
            for i in range(iterations):
                t=time.perf_counter(); old=await store.read(1,2,include_history=False); r=time.perf_counter()
                uid=ids[i%2]; action,new,_=apply_count(old,old['count']+1,uid,old['last_message']+1,time.time())
                assert action=='accepted'
                new['_player_event']={'user':uid,'action':action,'number':new['count'],'encounter':None}
                assert await store.commit(old,new); end=time.perf_counter()
                reads.append((r-t)*1000); writes.append((end-r)*1000); totals.append((end-t)*1000)
            t=time.perf_counter(); ranked=await store._query_leaderboard(1,2,1,10,user_id=ids[0]); elapsed=(time.perf_counter()-t)*1000
            assert len(ranked['rows'])==10 and ranked['total']==participants
            # Compare with the exact independently sorted persisted player map.
            persisted=await collection.find_one({'_id':'1:2'},{'players':1})
            ordered=sorted(persisted['players'].items(),key=lambda item:(-item[1]['correct'],item[0]))
            expected_rank=next(i for i,(uid,_) in enumerate(ordered,1) if uid==str(ids[0]))
            assert ranked['personal']['rank']==expected_rank
            assert [r['user_id'] for r in ranked['rows']]==[uid for uid,_ in ordered[:10]]
            if participants==1000:
                other=await store._query_leaderboard(1,2,2,10,user_id=ids[0])
                assert other['personal']==ranked['personal']
                assert [r['user_id'] for r in other['rows']]==[uid for uid,_ in ordered[10:20]]
                unranked=await store._query_leaderboard(1,2,1,10,user_id=ids[-1]+1)
                assert unranked['personal'] is None and unranked['total']==participants
            for label,values in [('read',reads),('transition+write',writes),('total',totals)]:
                print(f'{label}: median {statistics.median(values):.2f} ms; p95 {p95(values):.2f} ms',flush=True)
            print(f'leaderboard + personal rank: {elapsed:.2f} ms; exact rank: PASS',flush=True)
            # Exercise the actual Mongo aggregation-pipeline privacy update.
            await store.erase_player_data(ids[0]); doc=await collection.find_one({'_id':'1:2'})
            assert str(ids[0]) not in doc['players'] and ids[0] not in doc['participants']
            assert ids[0] not in doc['last_ended']['participants'] and doc['last_ended']['last_user']==0
            assert all(x['moderator']!=ids[0] for x in doc['restores'])
            assert doc['count']==participants+iterations
            print('Privacy deletion and count preservation: PASS',flush=True)
    finally:
        try: await collection.drop()
        finally: client.close()
        print('Disposable benchmark collection removed.',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true',help='Explicitly allow writes to a disposable ap-test collection')
    parser.add_argument('--iterations',type=int,default=30,choices=range(5,101),metavar='5–100')
    args=parser.parse_args()
    if not args.run: parser.exit(0,'Dry run: pass --run to run against a disposable ap-test collection.\n')
    uri=os.getenv('APBOT_DATABASE_CONNECT_URL')
    if not uri:
        from dotenv import dotenv_values
        uri=dotenv_values(ROOT/'src/.env').get('APBOT_DATABASE_CONNECT_URL')
    if not uri: parser.exit(1,'Missing APBOT_DATABASE_CONNECT_URL (no connection made).\n')
    try: asyncio.run(run(uri,args.iterations))
    except Exception as exc:
        # Never print a connection string, token, or credential-bearing exception.
        parser.exit(1,f'Benchmark failed ({type(exc).__name__}); inspect the isolated test setup.\n')

if __name__=='__main__': main()
