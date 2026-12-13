-- 11_bronze_api.sql — ingestão via HTTPS (Supabase Data API), protegida por chave de ingestão.
-- A chave em si nunca fica no repositório: só o sha256 dela vai para bronze.chave_ingestao,
-- cadastrado manualmente pela responsável pelo projeto.
create extension if not exists pgcrypto with schema extensions;

create table if not exists bronze.chave_ingestao (
    chave_hash text primary key,
    descricao  text,
    criada_em  timestamptz not null default now()
);
alter table bronze.chave_ingestao enable row level security;

create or replace function bronze.valida_chave(p_token text) returns void
language plpgsql security definer set search_path = '' as $$
begin
    if not exists (select 1 from bronze.chave_ingestao
                   where chave_hash = encode(extensions.digest(p_token, 'sha256'), 'hex')) then
        raise exception 'chave de ingestão inválida' using errcode = '28000';
    end if;
end $$;
revoke all on function bronze.valida_chave(text) from public, anon, authenticated;

-- public.ingerir_bronze(...) e public.consultar_bronze(...): ver migration aplicada no Supabase
-- (mesmo corpo do src/ingestao/bronze.py, modo BronzePostgres). Só inserem/consultam; nunca alteram.
