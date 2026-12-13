-- 10_bronze.sql — tabela única de ingestão bruta (idempotente)
create table if not exists bronze.api_raw (
    bronze_id     bigint generated always as identity primary key,
    fonte         text        not null check (fonte in ('IBGE','BCB')),
    recurso       text        not null,
    endpoint      text        not null,
    parametros    jsonb       not null,
    http_status   smallint    not null,
    payload       jsonb       not null,
    payload_hash  text        not null,
    ingerido_em   timestamptz not null default now(),
    constraint uq_api_raw_versao unique (recurso, parametros, payload_hash)
);

create index if not exists ix_api_raw_recurso_params
    on bronze.api_raw (recurso, parametros, ingerido_em desc);

comment on table  bronze.api_raw              is 'Respostas brutas das APIs IBGE e BCB. Nunca sofre UPDATE/DELETE.';
comment on column bronze.api_raw.recurso      is 'Ex.: agregado_6579, localidades_municipios, sgs_432';
comment on column bronze.api_raw.parametros   is 'Parâmetros da chamada, ex.: {"periodo":"2024","variavel":"9324","uf":"33"}';
comment on column bronze.api_raw.payload      is 'JSON original, sem transformação';
comment on column bronze.api_raw.payload_hash is 'sha256 do payload; garante idempotência';

alter table bronze.api_raw enable row level security;

-- Proteção do append-only: bloqueia UPDATE e DELETE por trigger
create or replace function bronze.bloqueia_alteracao() returns trigger
language plpgsql set search_path = '' as $$
begin
    raise exception 'bronze.api_raw é append-only: % não permitido', tg_op;
end $$;

drop trigger if exists tg_api_raw_append_only on bronze.api_raw;
create trigger tg_api_raw_append_only
    before update or delete on bronze.api_raw
    for each row execute function bronze.bloqueia_alteracao();
