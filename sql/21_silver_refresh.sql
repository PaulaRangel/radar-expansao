-- 21_silver_refresh.sql — bronze → silver. Reconstrói a silver inteira a partir da bronze
-- (a bronze é a fonte da verdade; reconstruir é barato e evita lixo de versões antigas).
-- Em cada grão do fato vale o registro de ingestão mais recente (versão vigente).

-- Converte o texto da API em número; ausentes ('-', '...', '..', 'X', '') viram nulo.
create or replace function silver.para_numero(p text) returns numeric
language sql immutable set search_path = '' as $$
    select case when p ~ '^-?[0-9]+(\.[0-9]+)?$' then p::numeric end
$$;

create or replace function silver.refresh() returns jsonb
language plpgsql set search_path = '' as $$
declare
    v_inicio timestamptz := clock_timestamp();
    v_res    jsonb;
begin
    truncate silver.fato_indicador_municipal, silver.fato_macro_diario, silver.fato_macro_mensal,
             silver.dim_municipio, silver.dim_uf, silver.dim_regiao, silver.dim_calendario;

    -- ---------- dimensões (versão mais recente de cada recurso de localidades)
    insert into silver.dim_regiao (cod_regiao, sigla, nome)
    select (e->>'id')::smallint, e->>'sigla', e->>'nome'
    from (select payload from bronze.api_raw where recurso = 'localidades_regioes'
          order by ingerido_em desc limit 1) b, jsonb_array_elements(b.payload) e;

    insert into silver.dim_uf (cod_uf, sigla, nome, cod_regiao)
    select (e->>'id')::smallint, e->>'sigla', e->>'nome', (e->'regiao'->>'id')::smallint
    from (select payload from bronze.api_raw where recurso = 'localidades_estados'
          order by ingerido_em desc limit 1) b, jsonb_array_elements(b.payload) e;

    -- cod_uf vem dos 2 primeiros dígitos (alguns municípios chegam com microrregiao nula)
    insert into silver.dim_municipio (cod_municipio, nome, cod_uf, eh_capital)
    select (e->>'id')::int, e->>'nome', left(e->>'id', 2)::smallint,
           exists (select 1 from silver.seed_capital c where c.cod_municipio = (e->>'id')::int)
    from (select payload from bronze.api_raw where recurso = 'localidades_municipios'
          order by ingerido_em desc limit 1) b, jsonb_array_elements(b.payload) e;

    insert into silver.dim_calendario (data, ano, mes, trimestre, ano_mes)
    select d::date, extract(year from d), extract(month from d), extract(quarter from d),
           date_trunc('month', d)::date
    from generate_series(date '2017-01-01',
                         (date_trunc('year', current_date) + interval '2 years - 1 day')::date,
                         interval '1 day') d;

    -- ---------- fatos IBGE: achata payload → resultados → series → serie{periodo: valor}
    with achatado as (
        select a.bronze_id, a.ingerido_em, a.recurso,
               v->>'unidade'          as unidade,
               (s->'localidade'->>'id') as localidade,
               kv.key                 as periodo,
               kv.value               as valor_txt
        from bronze.api_raw a,
             jsonb_array_elements(a.payload) v,
             jsonb_array_elements(v->'resultados') r,
             jsonb_array_elements(r->'series') s,
             jsonb_each_text(s->'serie') kv
        where a.fonte = 'IBGE' and a.recurso like 'agregado_%'
    ),
    municipal as (
        select distinct on (localidade, periodo, recurso)
               localidade::int as cod_municipio, periodo::smallint as ano,
               case recurso when 'agregado_6579' then 'populacao_estimada'
                            when 'agregado_4709' then 'populacao_censo'
                            when 'agregado_5938' then 'pib_mil_reais' end as indicador,
               silver.para_numero(valor_txt) as valor, unidade, bronze_id
        from achatado
        where recurso in ('agregado_6579','agregado_4709','agregado_5938')
        order by localidade, periodo, recurso, ingerido_em desc, bronze_id desc
    )
    insert into silver.fato_indicador_municipal (cod_municipio, ano, indicador, valor, unidade, bronze_id)
    select m.* from municipal m
    join silver.dim_municipio d using (cod_municipio);   -- descarta códigos fora da dimensão

    with achatado as (
        select a.bronze_id, a.ingerido_em, kv.key as periodo, kv.value as valor_txt
        from bronze.api_raw a,
             jsonb_array_elements(a.payload) v,
             jsonb_array_elements(v->'resultados') r,
             jsonb_array_elements(r->'series') s,
             jsonb_each_text(s->'serie') kv
        where a.recurso = 'agregado_7060'
    )
    insert into silver.fato_macro_mensal (ano_mes, serie, valor, bronze_id)
    select distinct on (periodo) to_date(periodo, 'YYYYMM'), 'ipca_mensal',
           silver.para_numero(valor_txt), bronze_id
    from achatado
    order by periodo, ingerido_em desc, bronze_id desc;

    -- ---------- fatos BCB: [{data:'dd/MM/aaaa', valor:'13.75'}]; janelas se sobrepõem → versão mais recente
    insert into silver.fato_macro_diario (data, serie, valor, bronze_id)
    select distinct on (to_date(e->>'data','DD/MM/YYYY'), a.recurso)
           to_date(e->>'data','DD/MM/YYYY'),
           case a.recurso when 'sgs_432' then 'selic_meta' when 'sgs_10813' then 'dolar_compra' end,
           silver.para_numero(e->>'valor'), a.bronze_id
    from bronze.api_raw a, jsonb_array_elements(a.payload) e
    where a.fonte = 'BCB' and silver.para_numero(e->>'valor') is not null
    order by to_date(e->>'data','DD/MM/YYYY'), a.recurso, a.ingerido_em desc, a.bronze_id desc;

    select jsonb_build_object(
        'dim_regiao',     (select count(*) from silver.dim_regiao),
        'dim_uf',         (select count(*) from silver.dim_uf),
        'dim_municipio',  (select count(*) from silver.dim_municipio),
        'capitais',       (select count(*) from silver.dim_municipio where eh_capital),
        'fato_indicador_municipal', (select count(*) from silver.fato_indicador_municipal),
        'fato_indicador_nulos',     (select count(*) from silver.fato_indicador_municipal where valor is null),
        'fato_macro_diario',  (select count(*) from silver.fato_macro_diario),
        'fato_macro_mensal',  (select count(*) from silver.fato_macro_mensal)
    ) into v_res;

    insert into silver.log_execucao (etapa, inicio, fim, detalhes)
    values ('silver.refresh', v_inicio, clock_timestamp(), v_res);
    return v_res;
end $$;
