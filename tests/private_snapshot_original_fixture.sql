CREATE OR REPLACE FUNCTION public.gb_replace_private_opportunities(p_rows jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public', 'private', 'auth'
AS $function$
declare
  item jsonb;
  oid text;
  incoming_ids text[] := '{}'::text[];
  upserted integer := 0;
  archived integer := 0;
  preserved integer := 0;
begin
  if jsonb_typeof(p_rows) <> 'array' then raise exception 'rows_must_be_array'; end if;
  if jsonb_array_length(p_rows) = 0 then raise exception 'empty_snapshot_refused'; end if;

  for item in select value from jsonb_array_elements(p_rows) loop
    oid := left(coalesce(item->>'opportunity_id', item->>'id',''),200);
    if oid = '' then raise exception 'missing_opportunity_id'; end if;
    if oid = any(incoming_ids) then raise exception 'duplicate_opportunity_id'; end if;
    incoming_ids := array_append(incoming_ids, oid);
    insert into private.opportunities(id,opportunity,updated_at)
    values(oid,item,now())
    on conflict(id) do update set opportunity=excluded.opportunity,updated_at=now();
    upserted := upserted + 1;
  end loop;

  insert into private.opportunity_archive(id,opportunity,archived_at,archive_reason)
  select p.id,p.opportunity,now(),'stale_snapshot'
  from private.opportunities p
  where not (p.id = any(incoming_ids))
    and not exists (
      select 1 from private.introduction_requests r
      where r.opportunity_id=p.id
    );
  get diagnostics archived = row_count;

  delete from private.opportunities p
  where not (p.id = any(incoming_ids))
    and not exists (
      select 1 from private.introduction_requests r
      where r.opportunity_id=p.id
    );

  select count(*) into preserved
  from private.opportunities p
  where not (p.id = any(incoming_ids));

  return jsonb_build_object(
    'ok',true,
    'upserted',upserted,
    'archived_stale',archived,
    'preserved_referenced',preserved,
    'active_count',(select count(*) from private.opportunities)
  );
end;
$function$

;
