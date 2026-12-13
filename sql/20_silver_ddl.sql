-- 20_silver_ddl.sql — modelo estrela da silver (idempotente). Regras em spec.md §4.2 e §5.1.

create table if not exists silver.dim_regiao (
    cod_regiao smallint primary key,
    sigla      text not null,
    nome       text not null
);

create table if not exists silver.dim_uf (
    cod_uf     smallint primary key,
    sigla      char(2) not null unique,
    nome       text not null,
    cod_regiao smallint not null references silver.dim_regiao
);

create table if not exists silver.dim_municipio (
    cod_municipio integer primary key,           -- 7 dígitos IBGE
    nome          text not null,
    cod_uf        smallint not null references silver.dim_uf,
    eh_capital    boolean not null default false
);
create index if not exists ix_dim_municipio_uf on silver.dim_municipio (cod_uf);

create table if not exists silver.dim_calendario (
    data      date primary key,
    ano       smallint not null,
    mes       smallint not null,
    trimestre smallint not null,
    ano_mes   date not null
);

create table if not exists silver.fato_indicador_municipal (
    cod_municipio integer  not null references silver.dim_municipio,
    ano           smallint not null,
    indicador     text     not null check (indicador in ('populacao_estimada','populacao_censo','pib_mil_reais')),
    valor         numeric,                       -- nulo quando a API devolveu '-', '...' etc.
    unidade       text,
    bronze_id     bigint   not null,
    primary key (cod_municipio, ano, indicador)
);

create table if not exists silver.fato_macro_diario (
    data      date    not null references silver.dim_calendario,
    serie     text    not null check (serie in ('selic_meta','dolar_compra')),
    valor     numeric not null,
    bronze_id bigint  not null,
    primary key (data, serie)
);

create table if not exists silver.fato_macro_mensal (
    ano_mes   date    not null,
    serie     text    not null check (serie in ('ipca_mensal')),
    valor     numeric,
    bronze_id bigint  not null,
    primary key (ano_mes, serie)
);

create table if not exists silver.log_execucao (
    id          bigint generated always as identity primary key,
    etapa       text not null,                   -- 'silver.refresh' | 'gold.refresh' | 'ingestao'
    inicio      timestamptz not null,
    fim         timestamptz,
    detalhes    jsonb
);

-- Capitais (códigos IBGE) — seed fixo, usado em eh_capital
create table if not exists silver.seed_capital (cod_municipio integer primary key);
insert into silver.seed_capital values
 (1100205),(1200401),(1302603),(1400100),(1501402),(1600303),(1721000),
 (2111300),(2211001),(2304400),(2408102),(2507507),(2611606),(2704302),(2800308),(2927408),
 (3106200),(3205309),(3304557),(3550308),
 (4106902),(4205407),(4314902),
 (5002704),(5103403),(5208707),(5300108)
on conflict do nothing;

do $$
declare t text;
begin
  foreach t in array array['dim_regiao','dim_uf','dim_municipio','dim_calendario','fato_indicador_municipal',
                           'fato_macro_diario','fato_macro_mensal','log_execucao','seed_capital'] loop
    execute format('alter table silver.%I enable row level security', t);
  end loop;
end $$;
