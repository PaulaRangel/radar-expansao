-- 32_gold_leitura.sql — a gold (dados públicos do IBGE/BCB) é lida pelo Streamlit via Supabase Data API
-- com a chave publicável. Bronze e silver NÃO são expostas.
grant usage on schema gold to anon, authenticated;
grant select on gold.indicadores_municipio, gold.ranking_expansao, gold.contexto_macro,
                gold.parametros_ranking, gold.sinal_timing, gold.revisar_manualmente to anon, authenticated;

do $$
declare t text;
begin
  foreach t in array array['indicadores_municipio','ranking_expansao','contexto_macro','parametros_ranking'] loop
    execute format('drop policy if exists leitura_publica on gold.%I', t);
    execute format('create policy leitura_publica on gold.%I for select to anon, authenticated using (true)', t);
  end loop;
end $$;

-- expõe só o schema gold na Data API (além dos padrões)
alter role authenticator set pgrst.db_schemas = 'public, graphql_public, gold';
notify pgrst, 'reload config';
notify pgrst, 'reload schema';
