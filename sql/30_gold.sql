-- 30_gold.sql — silver → gold. Cada tabela responde a perguntas do prd.md (§3).
-- Regras de cálculo em spec.md §5.2. Pesos e filtros vivem em gold.parametros_ranking.

-- ------------------------------------------------------------------ parâmetros (PRD §4)
create table if not exists gold.parametros_ranking (
    versao            text primary key,
    peso_renda        numeric not null,
    peso_crescimento  numeric not null,
    peso_mercado      numeric not null,
    peso_dinamismo    numeric not null,
    pop_min           integer not null,
    pop_max           integer not null,
    excluir_capitais  boolean not null,
    ativo             boolean not null default false,
    criado_em         timestamptz not null default now(),
    check (round(peso_renda + peso_crescimento + peso_mercado + peso_dinamismo, 6) = 1)
);
create unique index if not exists ux_parametros_ativo on gold.parametros_ranking (ativo) where ativo;

insert into gold.parametros_ranking
    (versao, peso_renda, peso_crescimento, peso_mercado, peso_dinamismo, pop_min, pop_max, excluir_capitais, ativo)
values ('v1', 0.35, 0.30, 0.20, 0.15, 30000, 500000, true, true)
on conflict (versao) do nothing;

-- v2 (decisão de 13/12/2026): municípios com PIB per capita atípico saem do ranking principal
alter table gold.parametros_ranking add column if not exists excluir_pib_atipico boolean not null default false;
update gold.parametros_ranking set ativo = false where versao = 'v1';
insert into gold.parametros_ranking
    (versao, peso_renda, peso_crescimento, peso_mercado, peso_dinamismo, pop_min, pop_max, excluir_capitais, excluir_pib_atipico, ativo)
values ('v2', 0.35, 0.30, 0.20, 0.15, 30000, 500000, true, true, true)
on conflict (versao) do update set ativo = true, excluir_pib_atipico = true;

-- ------------------------------------------------------------------ tabelas
-- P3, P4 + base do ranking
create table if not exists gold.indicadores_municipio (
    cod_municipio            integer primary key,
    municipio                text not null,
    uf                       char(2) not null,
    regiao                   text not null,
    eh_capital               boolean not null,
    ano_pop_recente          smallint,
    pop_recente              integer,
    pop_censo_2022           integer,
    cresc_pop_aa             numeric(8,3),     -- % a.a., Censo 2022 → estimativa recente
    ano_pib                  smallint,
    pib_mil_reais            numeric,
    pop_ano_pib              integer,
    pop_ano_pib_interpolada  boolean,
    pib_per_capita           numeric(14,2),    -- R$
    pib_per_capita_uf        numeric(14,2),    -- R$, PIB da UF / população da UF
    acima_media_uf           boolean,
    cresc_pib_real_pct       numeric(8,3),     -- % no período de 2 anos, deflacionado pelo IPCA
    alerta_pib_atipico       boolean,          -- PIB per capita acima do p99 nacional
    bronze_ids               bigint[],         -- rastreabilidade até a bronze
    atualizado_em            timestamptz not null default now()
);

-- P1, P2
create table if not exists gold.ranking_expansao (
    cod_municipio     integer primary key,
    municipio         text not null,
    uf                char(2) not null,
    regiao            text not null,
    pop_recente       integer,
    pib_per_capita    numeric(14,2),
    cresc_pop_aa      numeric(8,3),
    cresc_pib_real_pct numeric(8,3),
    nota_renda        numeric(5,1),
    nota_crescimento  numeric(5,1),
    nota_mercado      numeric(5,1),
    nota_dinamismo    numeric(5,1),
    nota_final        numeric(5,1),
    posicao_brasil    integer,
    posicao_uf        integer,
    alerta_pib_atipico boolean,
    versao_parametros text not null,
    atualizado_em     timestamptz not null default now()
);

-- P5
create table if not exists gold.contexto_macro (
    ano_mes             date primary key,
    selic_meta_fim_mes  numeric(6,2),
    dolar_medio_mes     numeric(8,4),
    ipca_mes            numeric(6,2),
    ipca_12m            numeric(6,2),
    selic_var_12m_pp    numeric(6,2),
    dolar_var_12m_pct   numeric(6,2),
    atualizado_em       timestamptz not null default now()
);

do $$
declare t text;
begin
  foreach t in array array['parametros_ranking','indicadores_municipio','ranking_expansao','contexto_macro'] loop
    execute format('alter table gold.%I enable row level security', t);
  end loop;
end $$;

-- ------------------------------------------------------------------ refresh
create or replace function gold.refresh() returns jsonb
language plpgsql set search_path = '' as $$
declare
    v_inicio  timestamptz := clock_timestamp();
    v_ano_pop smallint;
    v_ano_pib smallint;
    p         gold.parametros_ranking;
    v_res     jsonb;
begin
    select * into p from gold.parametros_ranking where ativo;
    select max(ano) into v_ano_pop from silver.fato_indicador_municipal
     where indicador = 'populacao_estimada' and valor is not null;
    select max(ano) into v_ano_pib from silver.fato_indicador_municipal
     where indicador = 'pib_mil_reais' and valor is not null;

    truncate gold.indicadores_municipio, gold.ranking_expansao, gold.contexto_macro;

    -- ============ indicadores_municipio
    with pop as (  -- série de população: estimativas + censo (censo prevalece no ano dele)
        select cod_municipio, ano, valor, bronze_id from silver.fato_indicador_municipal
         where indicador = 'populacao_censo' and valor is not null
        union all
        select cod_municipio, ano, valor, bronze_id from silver.fato_indicador_municipal
         where indicador = 'populacao_estimada' and valor is not null
           and ano <> 2022   -- no ano do censo vale o censo
    ),
    pop_viz as (  -- para cada município: valor no ano do PIB e vizinhos antes/depois (uma passada só)
        select cod_municipio,
               max(valor) filter (where ano = v_ano_pib) as pop_pib_direta,
               (array_agg(ano   order by ano desc) filter (where ano < v_ano_pib))[1] as a_ano,
               (array_agg(valor order by ano desc) filter (where ano < v_ano_pib))[1] as a_val,
               (array_agg(ano   order by ano asc)  filter (where ano > v_ano_pib))[1] as d_ano,
               (array_agg(valor order by ano asc)  filter (where ano > v_ano_pib))[1] as d_val
        from pop group by cod_municipio
    ),
    interp as (
        select m.cod_municipio, m.nome as municipio, u.sigla as uf, r.nome as regiao, m.eh_capital,
               pr.valor as pop_recente, pr.bronze_id as bid_pop,
               pc.valor as pop_censo,  pc.bronze_id as bid_censo,
               pb.valor as pib,        pb.bronze_id as bid_pib,
               pb2.valor as pib_ant,   pb2.bronze_id as bid_pib_ant,
               pv.pop_pib_direta, pv.a_ano, pv.a_val, pv.d_ano, pv.d_val
        from silver.dim_municipio m
        join silver.dim_uf u using (cod_uf)
        join silver.dim_regiao r using (cod_regiao)
        left join pop_viz pv on pv.cod_municipio = m.cod_municipio
        left join silver.fato_indicador_municipal pr on pr.cod_municipio = m.cod_municipio
              and pr.indicador = 'populacao_estimada' and pr.ano = v_ano_pop
        left join silver.fato_indicador_municipal pc on pc.cod_municipio = m.cod_municipio
              and pc.indicador = 'populacao_censo' and pc.ano = 2022
        left join silver.fato_indicador_municipal pb on pb.cod_municipio = m.cod_municipio
              and pb.indicador = 'pib_mil_reais' and pb.ano = v_ano_pib
        left join silver.fato_indicador_municipal pb2 on pb2.cod_municipio = m.cod_municipio
              and pb2.indicador = 'pib_mil_reais' and pb2.ano = v_ano_pib - 2
    ),
    pop_pib as (
        select i.*,
               case when pop_pib_direta is not null then pop_pib_direta
                    when a_val is not null and d_val is not null
                         then a_val * power(d_val / a_val, (v_ano_pib - a_ano)::numeric / (d_ano - a_ano))
                    else coalesce(a_val, d_val) end as pop_ano_pib,
               pop_pib_direta is null as interpolada
        from interp i
    ),
    deflator as (  -- IPCA acumulado nos 24 meses de jan/(ano_pib-1) a dez/ano_pib
        select exp(sum(ln(1 + valor / 100))) as fator, count(*) as meses
        from silver.fato_macro_mensal
        where serie = 'ipca_mensal'
          and ano_mes between make_date(v_ano_pib - 1, 1, 1) and make_date(v_ano_pib, 12, 1)
    ),
    calc as (
        select pp.*,
               pp.pib * 1000 / nullif(pp.pop_ano_pib, 0) as pib_pc,
               case when pp.pop_censo > 0 and v_ano_pop > 2022
                    then (power(pp.pop_recente / pp.pop_censo, 1.0 / (v_ano_pop - 2022)) - 1) * 100 end as cresc_pop,
               case when pp.pib_ant > 0 and d.meses = 24
                    then ((pp.pib / pp.pib_ant) / d.fator - 1) * 100 end as cresc_pib_real
        from pop_pib pp cross join deflator d
    ),
    uf as (
        select uf, sum(pib) * 1000 / nullif(sum(pop_ano_pib), 0) as pib_pc_uf
        from calc where pib is not null and pop_ano_pib is not null group by uf
    ),
    p99 as (
        select percentile_cont(0.99) within group (order by pib_pc) as v from calc where pib_pc is not null
    )
    insert into gold.indicadores_municipio
    select c.cod_municipio, c.municipio, c.uf, c.regiao, c.eh_capital,
           v_ano_pop, c.pop_recente, c.pop_censo, c.cresc_pop,
           v_ano_pib, c.pib, round(c.pop_ano_pib), c.interpolada,
           c.pib_pc, uf.pib_pc_uf, c.pib_pc > uf.pib_pc_uf,
           c.cresc_pib_real, c.pib_pc > p99.v,
           array_remove(array[c.bid_pop, c.bid_censo, c.bid_pib, c.bid_pib_ant], null),
           now()
    from calc c left join uf using (uf) cross join p99;

    -- ============ ranking_expansao
    with elegiveis as (
        select * from gold.indicadores_municipio
        where pop_recente between p.pop_min and p.pop_max
          and (not p.excluir_capitais or not eh_capital)
          and pib_per_capita is not null and cresc_pop_aa is not null and cresc_pib_real_pct is not null
          and (not p.excluir_pib_atipico or not coalesce(alerta_pib_atipico, false))
    ),
    notas as (
        select e.*,
               100 * percent_rank() over (order by pib_per_capita)     as n_renda,
               100 * percent_rank() over (order by cresc_pop_aa)       as n_cresc,
               100 * percent_rank() over (order by ln(pop_recente))    as n_mercado,
               100 * percent_rank() over (order by cresc_pib_real_pct) as n_dinam
        from elegiveis e
    ),
    final as (
        select n.*, n_renda * p.peso_renda + n_cresc * p.peso_crescimento
                  + n_mercado * p.peso_mercado + n_dinam * p.peso_dinamismo as n_final
        from notas n
    )
    insert into gold.ranking_expansao
    select cod_municipio, municipio, uf, regiao, pop_recente, pib_per_capita, cresc_pop_aa, cresc_pib_real_pct,
           round(n_renda::numeric, 1), round(n_cresc::numeric, 1), round(n_mercado::numeric, 1), round(n_dinam::numeric, 1), round(n_final::numeric, 1),
           rank() over (order by n_final desc),
           rank() over (partition by uf order by n_final desc),
           alerta_pib_atipico, p.versao, now()
    from final;

    -- ============ contexto_macro
    with selic as (
        select date_trunc('month', data)::date as ano_mes,
               (array_agg(valor order by data desc))[1] as selic_fim
        from silver.fato_macro_diario
        where serie = 'selic_meta' and data <= current_date
        group by 1
    ),
    dolar as (
        select date_trunc('month', data)::date as ano_mes, avg(valor) as dolar_medio
        from silver.fato_macro_diario where serie = 'dolar_compra' group by 1
    ),
    ipca as (
        select ano_mes, valor as ipca_mes,
               case when count(valor) over w = 12
                    then (exp(sum(ln(1 + valor / 100)) over w) - 1) * 100 end as ipca_12m
        from silver.fato_macro_mensal where serie = 'ipca_mensal'
        window w as (order by ano_mes rows between 11 preceding and current row)
    ),
    juntos as (
        select coalesce(s.ano_mes, d.ano_mes) as ano_mes, s.selic_fim, d.dolar_medio, i.ipca_mes, i.ipca_12m
        from selic s full join dolar d using (ano_mes) left join ipca i using (ano_mes)
    )
    insert into gold.contexto_macro
    select ano_mes, selic_fim, dolar_medio, ipca_mes, ipca_12m,
           selic_fim - lag(selic_fim, 12) over (order by ano_mes),
           (dolar_medio / lag(dolar_medio, 12) over (order by ano_mes) - 1) * 100,
           now()
    from juntos
    where ano_mes <= date_trunc('month', current_date);

    select jsonb_build_object(
        'ano_pop', v_ano_pop, 'ano_pib', v_ano_pib, 'versao_parametros', p.versao,
        'indicadores_municipio', (select count(*) from gold.indicadores_municipio),
        'pop_interpolada', (select count(*) from gold.indicadores_municipio where pop_ano_pib_interpolada),
        'ranking_expansao', (select count(*) from gold.ranking_expansao),
        'contexto_macro', (select count(*) from gold.contexto_macro)
    ) into v_res;

    insert into silver.log_execucao (etapa, inicio, fim, detalhes)
    values ('gold.refresh', v_inicio, clock_timestamp(), v_res);
    return v_res;
end $$;

-- ------------------------------------------------------------------ sinal de timing (PRD §4.3)
create or replace view gold.sinal_timing with (security_invoker = true) as
with ultimo as (
    select
        (select ano_mes from gold.contexto_macro where selic_var_12m_pp is not null order by ano_mes desc limit 1) as mes_selic,
        (select ano_mes from gold.contexto_macro where ipca_12m is not null order by ano_mes desc limit 1) as mes_ipca,
        (select ano_mes from gold.contexto_macro where dolar_var_12m_pct is not null order by ano_mes desc limit 1) as mes_dolar
),
valores as (
    select u.*,
           s.selic_meta_fim_mes, s.selic_var_12m_pp,
           i.ipca_12m, (select ipca_12m from gold.contexto_macro where ano_mes = u.mes_ipca - interval '3 months') as ipca_12m_3m_antes,
           d.dolar_medio_mes, d.dolar_var_12m_pct
    from ultimo u
    join gold.contexto_macro s on s.ano_mes = u.mes_selic
    join gold.contexto_macro i on i.ano_mes = u.mes_ipca
    join gold.contexto_macro d on d.ano_mes = u.mes_dolar
),
leitura as (
    select v.*,
           case when selic_var_12m_pp <= 0 then 1 else -1 end as s_selic,
           case when ipca_12m <= 4.5 and ipca_12m <= ipca_12m_3m_antes then 1
                when ipca_12m > 4.5 and ipca_12m > ipca_12m_3m_antes then -1 else 0 end as s_ipca,
           case when dolar_var_12m_pct <= 3 then 1 when dolar_var_12m_pct > 10 then -1 else 0 end as s_dolar
    from valores v
)
select mes_selic, selic_meta_fim_mes, selic_var_12m_pp,
       case s_selic when 1 then 'favoravel' else 'desfavoravel' end as leitura_selic,
       mes_ipca, ipca_12m, ipca_12m_3m_antes,
       case s_ipca when 1 then 'favoravel' when -1 then 'desfavoravel' else 'neutro' end as leitura_ipca,
       mes_dolar, dolar_medio_mes, dolar_var_12m_pct,
       case s_dolar when 1 then 'favoravel' when -1 then 'desfavoravel' else 'neutro' end as leitura_dolar,
       s_selic + s_ipca + s_dolar as placar,
       case when s_selic + s_ipca + s_dolar >= 1 then 'favoravel'
            when s_selic + s_ipca + s_dolar <= -1 then 'desfavoravel' else 'neutro' end as resumo
from leitura;

-- ------------------------------------------------------------------ lista para revisão manual (v2)
create or replace view gold.revisar_manualmente with (security_invoker = true) as
select i.cod_municipio, i.municipio, i.uf, i.regiao, i.pop_recente, i.pib_per_capita, i.pib_per_capita_uf,
       i.cresc_pop_aa, i.cresc_pib_real_pct,
       'PIB per capita acima do p99 nacional: provável efeito de royalties, refinaria ou grande indústria; não reflete a renda das famílias' as motivo
from gold.indicadores_municipio i
join gold.parametros_ranking p on p.ativo
where i.alerta_pib_atipico
  and i.pop_recente between p.pop_min and p.pop_max
  and (not p.excluir_capitais or not i.eh_capital)
order by i.pib_per_capita desc;
