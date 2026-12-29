begin;

create or replace function public.get_comfyui_qa_schema()
returns jsonb
language sql
stable
security invoker
set search_path = pg_catalog, extensions
as $$
    select jsonb_build_object(
        'columns', coalesce((
            select jsonb_agg(jsonb_build_object(
                '欄位', a.attname,
                '資料型別', format_type(a.atttypid, a.atttypmod),
                '允許 NULL', not a.attnotnull,
                '預設值', pg_get_expr(d.adbin, d.adrelid),
                '註解', col_description(a.attrelid, a.attnum)
            ) order by a.attnum)
            from pg_attribute as a
            left join pg_attrdef as d
                on d.adrelid = a.attrelid and d.adnum = a.attnum
            where a.attrelid = t.oid and a.attnum > 0 and not a.attisdropped
        ), '[]'::jsonb),
        'constraints', coalesce((
            select jsonb_agg(jsonb_build_object(
                '名稱', c.conname,
                '定義', pg_get_constraintdef(c.oid)
            ) order by c.conname)
            from pg_constraint as c
            where c.conrelid = t.oid
        ), '[]'::jsonb),
        'indexes', coalesce((
            select jsonb_agg(jsonb_build_object(
                '名稱', i.indexname,
                '定義', i.indexdef
            ) order by i.indexname)
            from pg_indexes as i
            where i.schemaname = 'public' and i.tablename = 'comfyui_qa'
        ), '[]'::jsonb)
    )
    from pg_class as t
    where t.oid = to_regclass('public.comfyui_qa')
      and t.relkind in ('r', 'p');
$$;

revoke execute on function public.get_comfyui_qa_schema()
    from public, anon, authenticated;
grant execute on function public.get_comfyui_qa_schema()
    to service_role;

notify pgrst, 'reload schema';

commit;
