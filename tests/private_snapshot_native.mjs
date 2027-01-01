import pg from 'pg';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {performance} from 'node:perf_hooks';
const original=readFileSync('tests/private_snapshot_original_fixture.sql','utf8'), guarded=readFileSync('sql/private_snapshot_set_based.sql','utf8');
const {Pool}=pg;
const pool=new Pool({host:'127.0.0.1',port:5432,user:'postgres',password:'fixture_only_password',database:'broker_fixture',max:4,options:'-c statement_timeout=8000'});
const db={
 query:(...args)=>pool.query(...args),
 exec:(sql)=>pool.query(sql),
 transaction:async fn=>{const c=await pool.connect();try{await c.query('begin'); const result=await fn({query:(...args)=>c.query(...args),exec:(sql)=>c.query(sql)});await c.query('commit');return result}catch(e){await c.query('rollback');throw e}finally{c.release()}},
 close:()=>pool.end()
};
const setup=`
CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role;
CREATE SCHEMA private; CREATE SCHEMA auth;
CREATE TABLE private.opportunities(id text primary key, opportunity jsonb not null, updated_at timestamptz not null default now());
CREATE TABLE private.opportunity_archive(id text not null, opportunity jsonb not null, archived_at timestamptz not null, archive_reason text not null, primary key(id,archived_at));
CREATE TABLE private.introduction_requests(id integer primary key, user_id text, opportunity_id text not null, unique(user_id, opportunity_id));
ALTER TABLE private.opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.opportunity_archive ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.introduction_requests ENABLE ROW LEVEL SECURITY;
`;
await db.exec(setup+original+`
REVOKE ALL ON FUNCTION public.gb_replace_private_opportunities(jsonb) FROM public;
GRANT EXECUTE ON FUNCTION public.gb_replace_private_opportunities(jsonb) TO service_role;
SET statement_timeout='8s';
`);
const digest=await db.query("select md5(prosrc) as h, proacl::text as acl from pg_proc where oid='public.gb_replace_private_opportunities(jsonb)'::regprocedure");
assert.equal(digest.rows[0].h,'d0f342f3156ed9cca101005002a00a8e');
const make=(i,changed=false)=>({opportunity_id:'n'+i,metadata:Array.from({length:420},(_,j)=>createHash('sha256').update(i+':'+j).digest('hex')).join(''),revision:changed?2:1});
const rows=Array.from({length:270},(_,i)=>make(i));
const prior=rows.slice(0,184), next=rows.slice(20,214).map((r,i)=>i%10===0?{...r,revision:2}:r), large=rows.slice(10,270);
async function rpc(list,driver=db){return (await driver.query('select public.gb_replace_private_opportunities($1::jsonb) as v',[JSON.stringify(list)])).rows[0].v}
async function metrics(variant){
 await db.exec('truncate private.opportunities,private.opportunity_archive,private.introduction_requests');
 await rpc(prior); await db.exec("insert into private.introduction_requests values(1,'fixture','n3')");
 const start=performance.now(), result=await rpc(next), ms=performance.now()-start;
 assert.deepEqual(result,{ok:true,upserted:194,archived_stale:19,preserved_referenced:1,active_count:195});
 const state=(await db.query("select id,md5(opportunity::text) as hash from private.opportunities order by id")).rows;
 const ar=(await db.query("select id,md5(opportunity::text) as hash,archive_reason from private.opportunity_archive order by id")).rows;
 assert.ok(state.some(r=>r.id==='n3'));assert.ok(!ar.some(r=>r.id==='n3'));
 const nextStart=performance.now(), volume=await rpc(large), largeMs=performance.now()-nextStart;
 const size=(await db.query("select pg_total_relation_size('private.opportunities') as bytes")).rows[0].bytes;
 assert.equal(volume.upserted,260);console.log(variant,JSON.stringify({ms,largeMs,size,payloadBytes:JSON.stringify(next).length,largerBytes:JSON.stringify(large).length}));
 return {state,ar,result,volume};
}
const old=await metrics('original');
await db.exec(guarded); const after=await metrics('candidate');assert.deepEqual(after,old);
const perms=(await db.query("select has_function_privilege('anon','public.gb_replace_private_opportunities(jsonb)','execute') a, has_function_privilege('authenticated','public.gb_replace_private_opportunities(jsonb)','execute') b, has_function_privilege('service_role','public.gb_replace_private_opportunities(jsonb)','execute') c, has_table_privilege('anon','private.opportunities','select') d")).rows[0];assert.deepEqual(perms,{a:false,b:false,c:true,d:false});
const before=(await db.query("select count(*) c, (select count(*) from private.opportunity_archive) a from private.opportunities")).rows[0];
for(const [v,word] of [[null,'rows_must_be_array'],[{},'rows_must_be_array'],[[],'empty_snapshot_refused'],[[{id:'x'},{id:'x'}],'duplicate_opportunity_id'],[[{id:'x'.repeat(201)},{id:'x'.repeat(200)+'y'}],'duplicate_opportunity_id'],[[{opportunity_id:'',id:'fallback'}],'missing_opportunity_id']]){
 await assert.rejects(rpc(v),new RegExp(word));assert.deepEqual((await db.query("select count(*) c, (select count(*) from private.opportunity_archive) a from private.opportunities")).rows[0],before);
}
await assert.rejects(db.query("select public.gb_replace_private_opportunities(NULL)"),/rows_must_be_array/);
await assert.rejects(db.transaction(async tx=>{
 await tx.exec("insert into private.opportunity_archive select id,opportunity,now(),'collision' from private.opportunities where id='n3'");
 // n3 is referenced; choose another stale row to force primary key error.
 await tx.exec("insert into private.opportunity_archive select id,opportunity,now(),'collision' from private.opportunities where id='n10'");
 await rpc([{id:'only-new'}],tx);
}),/duplicate key/);
assert.deepEqual((await db.query("select count(*) c, (select count(*) from private.opportunity_archive) a from private.opportunities")).rows[0],before);
console.log('PASS exact baseline, equivalence 184→194 and 260, ACL, invalid input/truncation, archive conflict rollback');
// Native multi-session serialization and reference preservation at READ COMMITTED.
await db.exec('truncate private.opportunities,private.opportunity_archive,private.introduction_requests');
await rpc([{id:'first'}]);
const a=await pool.connect(), b=await pool.connect();
try {
 await a.query('begin'); await rpc([{id:'first'},{id:'a-only'}],a);
 await b.query('begin'); let done=false;
 const second=rpc([{id:'second'}],b).then(x=>{done=true;return x});
 let waiting=false;
 for(let i=0;i<40&&!waiting;i++){
   const result=await pool.query("select exists(select 1 from pg_locks where locktype='advisory' and not granted) as waiting");
   waiting=result.rows[0].waiting;
   if(!waiting)await new Promise(r=>setTimeout(r,50));
 }
 assert.equal(waiting,true);assert.equal(done,false);
 await pool.query("insert into private.introduction_requests values(1,'fixture','first')");
 await a.query('commit');
 const result=await second;await b.query('commit');
 assert.deepEqual(result,{ok:true,upserted:1,archived_stale:1,preserved_referenced:1,active_count:2});
 assert.deepEqual((await pool.query("select id from private.opportunities order by id")).rows.map(r=>r.id),['first','second']);
 assert.deepEqual((await pool.query("select id from private.opportunity_archive order by id")).rows.map(r=>r.id),['a-only']);
 console.log('PASS concurrent snapshots serialized; reference committed before deletion preserved');
}finally{await a.query('rollback');await b.query('rollback');a.release();b.release();await db.close()}

