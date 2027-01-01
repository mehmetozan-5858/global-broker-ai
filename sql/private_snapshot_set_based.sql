BEGIN;
-- Deploy only against the exact owner/body/ACL observed on production.
DO $guard$
begin
  if not exists (
    select 1 from pg_catalog.pg_proc p
    where p.oid='public.gb_replace_private_opportunities(jsonb)'::regprocedure
      and md5(p.prosrc)='d0f342f3156ed9cca101005002a00a8e'
      and pg_get_userbyid(p.proowner)='postgres'
      and p.proacl::text='{postgres=X/postgres,service_role=X/postgres}'
      and p.prosecdef and p.proconfig=array['search_path=public, private, auth']
  ) then raise exception 'unexpected_snapshot_rpc_baseline'; end if;
end;
$guard$;
CREATE OR REPLACE FUNCTION public.gb_replace_private_opportunities(p_rows jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public', 'private', 'auth'
AS $function$
declare
  invalid_reason text;
  incoming_ids text[];
  upserted integer := 0;
  archived integer := 0;
  preserved integer := 0;
begin
  if jsonb_typeof(p_rows) is distinct from 'array' then raise exception 'rows_must_be_array'; end if;
  if jsonb_array_length(p_rows) = 0 then raise exception 'empty_snapshot_refused'; end if;

  -- Same 200-character ID rules; report first invalid row in input order.
  with identities as (
    select left(coalesce(item->>'opportunity_id', item->>'id',''),200) as oid, ord
    from jsonb_array_elements(p_rows) with ordinality as x(item,ord)
  ), numbered as (
    select oid, ord, row_number() over(partition by oid order by ord) as occurrence
    from identities
  )
  select (array_agg(case when oid='' then 'missing_opportunity_id' else 'duplicate_opportunity_id' end
                   order by ord) filter (where oid='' or occurrence>1))[1],
         array_agg(oid order by ord)
    into invalid_reason, incoming_ids from numbered;
  if invalid_reason is not null then raise exception '%',invalid_reason; end if;

  -- Serialize only snapshot writers using a transaction-scoped advisory lock,
  -- not customer tables. The scan workflow already serializes normal runs.
  perform pg_catalog.pg_advisory_xact_lock(74812, 13094);

  -- Preserve every incoming row and updated_at refresh. Reuse stored TOAST
  -- value for equal JSONB to avoid writing its large unchanged payload twice.
  insert into private.opportunities as current_row(id,opportunity,updated_at)
  select left(coalesce(item->>'opportunity_id',item->>'id',''),200), item, now()
  from jsonb_array_elements(p_rows) x(item)
  order by 1
  on conflict(id) do update set
    opportunity=case when current_row.opportunity=excluded.opportunity then current_row.opportunity else excluded.opportunity end,
    updated_at=now();
  get diagnostics upserted = row_count;

  -- The archive receives exactly the rows deleted by this same statement.
  -- An archive error cancels the entire RPC, including upsert and delete.
  with stale_deleted as (
    delete from private.opportunities p
    where not (p.id = any(incoming_ids))
      and not exists (
        select 1 from private.introduction_requests r where r.opportunity_id=p.id
      )
    returning p.id,p.opportunity
  )
  insert into private.opportunity_archive(id,opportunity,archived_at,archive_reason)
  select id,opportunity,now(),'stale_snapshot' from stale_deleted;
  get diagnostics archived = row_count;

  select count(*) into preserved from private.opportunities p
  where not (p.id = any(incoming_ids));
  return jsonb_build_object(
    'ok',true,'upserted',upserted,'archived_stale',archived,
    'preserved_referenced',preserved,'active_count',(select count(*) from private.opportunities)
  );
end;
$function$;
DO $guard$
begin
  if not exists (
    select 1 from pg_catalog.pg_proc p
    where p.oid='public.gb_replace_private_opportunities(jsonb)'::regprocedure
      and pg_get_userbyid(p.proowner)='postgres'
      and p.proacl::text='{postgres=X/postgres,service_role=X/postgres}'
      and p.prosecdef and p.proconfig=array['search_path=public, private, auth']
  ) then raise exception 'unexpected_snapshot_rpc_permissions'; end if;
end;
$guard$;
COMMIT;
