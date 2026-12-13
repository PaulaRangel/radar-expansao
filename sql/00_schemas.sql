-- 00_schemas.sql — camadas do Lakehouse (idempotente)
create schema if not exists bronze;
create schema if not exists silver;
create schema if not exists gold;

comment on schema bronze is 'Dado bruto: resposta das APIs exatamente como veio. Append-only.';
comment on schema silver is 'Dado tratado: modelo estrela (dimensões + fatos), tipado e deduplicado.';
comment on schema gold   is 'Dado pronto para consumo: tabelas que respondem às perguntas do prd.md.';
