import { workflow, node, trigger, ifElse, expr } from '@n8n/workflow-sdk';

const CRED = { postgres: { id: 'EhwjPQGE0k0qkyUU', name: 'Supabase · Radar de Expansão' } };

const agenda = trigger({
  type: 'n8n-nodes-base.scheduleTrigger',
  version: 1.4,
  config: {
    name: 'Toda segunda às 07:00',
    parameters: { rule: { interval: [{ field: 'weeks', weeksInterval: 1, triggerAtDay: [1], triggerAtHour: 7, triggerAtMinute: 0 }] } }
  }
});

const estado = node({
  type: 'n8n-nodes-base.postgres',
  version: 2.9,
  config: {
    name: 'Estado da bronze',
    credentials: CRED,
    parameters: {
      operation: 'executeQuery',
      query: `select now() as inicio, json_build_object(
  'pop_completos', coalesce((select json_agg(p) from (select parametros->>'periodo' p from bronze.api_raw
      where recurso = 'agregado_6579' group by 1 having count(distinct parametros->>'uf') >= 27) x), '[]'::json),
  'pib_completos', coalesce((select json_agg(p) from (select parametros->>'periodo' p from bronze.api_raw
      where recurso = 'agregado_5938' group by 1 having count(distinct parametros->>'uf') >= 27) x), '[]'::json),
  'ipca_meses', coalesce((select json_agg(distinct k) from bronze.api_raw a,
      jsonb_array_elements(a.payload) e, jsonb_array_elements(e->'resultados') r,
      jsonb_array_elements(r->'series') s, jsonb_object_keys(s->'serie') k
      where a.recurso = 'agregado_7060'), '[]'::json),
  'selic_ultima', (select max(to_date(e->>'data','DD/MM/YYYY')) from bronze.api_raw a, jsonb_array_elements(a.payload) e where a.recurso = 'sgs_432'),
  'dolar_ultima', (select max(to_date(e->>'data','DD/MM/YYYY')) from bronze.api_raw a, jsonb_array_elements(a.payload) e where a.recurso = 'sgs_10813')
) as estado;`
    }
  }
});

const periodosPop = node({
  type: 'n8n-nodes-base.httpRequest',
  version: 4.5,
  config: {
    name: 'Períodos população (IBGE)',
    executeOnce: true,
    retryOnFail: true,
    maxTries: 3,
    waitBetweenTries: 3000,
    parameters: { method: 'GET', url: 'https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos', options: { timeout: 30000 } }
  }
});

const periodosPib = node({
  type: 'n8n-nodes-base.httpRequest',
  version: 4.5,
  config: {
    name: 'Períodos PIB (IBGE)',
    executeOnce: true,
    retryOnFail: true,
    maxTries: 3,
    waitBetweenTries: 3000,
    parameters: { method: 'GET', url: 'https://servicodados.ibge.gov.br/api/v3/agregados/5938/periodos', options: { timeout: 30000 } }
  }
});

const periodosIpca = node({
  type: 'n8n-nodes-base.httpRequest',
  version: 4.5,
  config: {
    name: 'Períodos IPCA (IBGE)',
    executeOnce: true,
    retryOnFail: true,
    maxTries: 3,
    waitBetweenTries: 3000,
    parameters: { method: 'GET', url: 'https://servicodados.ibge.gov.br/api/v3/agregados/7060/periodos', options: { timeout: 30000 } }
  }
});

const planejar = node({
  type: 'n8n-nodes-base.code',
  version: 2,
  config: {
    name: 'Planejar chamadas',
    parameters: {
      mode: 'runOnceForAllItems',
      language: 'javaScript',
      jsCode: `// Compara os períodos que as APIs oferecem com o que já está na bronze e lista só as chamadas novas.
// Mesmas regras do src/ingestao/carga.py (spec.md §3 e §6).
const IBGE = 'https://servicodados.ibge.gov.br';
const BCB = 'https://api.bcb.gov.br';
const UFS = [11,12,13,14,15,16,17,21,22,23,24,25,26,27,28,29,31,32,33,35,41,42,43,50,51,52,53];
const est = $('Estado da bronze').first().json.estado;
const ids = (no) => $(no).all().map((i) => String(i.json.id));
const plano = [];

// Agregados municipais: 1 período x 1 UF por chamada
const municipais = [
  { ag: 6579, v: 9324, min: 2011, no: 'Períodos população (IBGE)', feitos: est.pop_completos || [] },
  { ag: 5938, v: 37, min: 2017, no: 'Períodos PIB (IBGE)', feitos: est.pib_completos || [] },
];
for (const m of municipais) {
  const novos = ids(m.no).filter((p) => Number(p) >= m.min && !m.feitos.includes(p));
  for (const p of novos) {
    for (const uf of UFS) {
      plano.push({
        fonte: 'IBGE', recurso: 'agregado_' + m.ag,
        url: IBGE + '/api/v3/agregados/' + m.ag + '/periodos/' + p + '/variaveis/' + m.v,
        qs: { localidades: 'N6[N3[' + uf + ']]' },
        parametros: { periodo: p, variavel: String(m.v), uf: String(uf) },
      });
    }
  }
}

// IPCA: meses novos agrupados por ano; recarrega o ano inteiro (nova versão na bronze)
const mesesIpca = ids('Períodos IPCA (IBGE)').filter((p) => Number(p) >= 202001);
const feitosIpca = est.ipca_meses || [];
const anos = [...new Set(mesesIpca.filter((p) => !feitosIpca.includes(p)).map((p) => p.slice(0, 4)))].sort();
for (const ano of anos) {
  const periodos = mesesIpca.filter((p) => p.startsWith(ano)).sort().join('|');
  plano.push({
    fonte: 'IBGE', recurso: 'agregado_7060',
    url: IBGE + '/api/v3/agregados/7060/periodos/' + periodos + '/variaveis/63',
    qs: { localidades: 'N1[all]' },
    parametros: { ano: ano, periodos: periodos, variavel: '63' },
  });
}

// BCB: relê os últimos 45 dias (a Meta Selic publica datas futuras que podem mudar), janelas de 2 anos
const hoje = $now.setZone('America/Sao_Paulo').startOf('day');
const fmt = (d) => d.toFormat('dd/MM/yyyy');
const series = [[432, est.selic_ultima], [10813, est.dolar_ultima]];
for (const [cod, ultima] of series) {
  let ini = ultima ? DateTime.min(DateTime.fromISO(ultima), hoje).minus({ days: 45 }) : DateTime.fromISO('2017-01-01');
  while (ini <= hoje) {
    const fim = DateTime.min(ini.plus({ days: 730 }), hoje);
    plano.push({
      fonte: 'BCB', recurso: 'sgs_' + cod,
      url: BCB + '/dados/serie/bcdata.sgs.' + cod + '/dados',
      qs: { formato: 'json', dataInicial: fmt(ini), dataFinal: fmt(fim) },
      parametros: { codigo: String(cod), dataInicial: fmt(ini), dataFinal: fmt(fim) },
    });
    ini = fim.plus({ days: 1 });
  }
}

return plano.map((p) => ({ json: p }));`
    }
  }
});

const chamarApi = node({
  type: 'n8n-nodes-base.httpRequest',
  version: 4.5,
  config: {
    name: 'Chamar API (IBGE ou BCB)',
    retryOnFail: true,
    maxTries: 3,
    waitBetweenTries: 3000,
    onError: 'continueRegularOutput',
    parameters: {
      method: 'GET',
      url: expr('{{ $json.url }}'),
      sendQuery: true,
      specifyQuery: 'json',
      jsonQuery: expr('{{ JSON.stringify($json.qs) }}'),
      options: {
        batching: { batch: { batchSize: 1, batchInterval: 300 } },
        timeout: 60000,
        response: { response: { fullResponse: true, neverError: true, responseFormat: 'json' } }
      }
    }
  }
});

const preparar = node({
  type: 'n8n-nodes-base.code',
  version: 2,
  config: {
    name: 'Preparar registros da bronze',
    parameters: {
      mode: 'runOnceForAllItems',
      language: 'javaScript',
      jsCode: `// Junta cada resposta com a chamada que a gerou. A bronze guarda o JSON exatamente como veio.
// payload_txt é o JSON canônico (chaves ordenadas, sem espaços), igual ao hash do script Python.
const plano = $('Planejar chamadas').all();
const canon = (v) => Array.isArray(v) ? '[' + v.map(canon).join(',') + ']'
  : (v !== null && typeof v === 'object') ? '{' + Object.keys(v).sort().map((k) => JSON.stringify(k) + ':' + canon(v[k])).join(',') + '}'
  : JSON.stringify(v);
const saida = [];
$input.all().forEach((r, i) => {
  const p = plano[i].json;
  const status = r.json.statusCode;
  const body = r.json.body;
  const vazio = body === undefined || body === null || (Array.isArray(body) && body.length === 0);
  if (status !== 200 || vazio) return; // 404 do SGS = sem dados no intervalo; erros ficam no histórico do nó anterior
  saida.push({ json: {
    fonte: p.fonte, recurso: p.recurso, endpoint: p.url,
    parametros: JSON.stringify(p.parametros), http_status: status, payload_txt: canon(body),
  } });
});
return saida;`
    }
  }
});

const gravar = node({
  type: 'n8n-nodes-base.postgres',
  version: 2.9,
  config: {
    name: 'Gravar na bronze',
    credentials: CRED,
    alwaysOutputData: true,
    parameters: {
      operation: 'executeQuery',
      query: `insert into bronze.api_raw (fonte, recurso, endpoint, parametros, http_status, payload, payload_hash)
values ($1, $2, $3, $4::jsonb, $5::smallint, $6::jsonb,
        encode(extensions.digest(convert_to($6::text, 'UTF8'), 'sha256'), 'hex'))
on conflict on constraint uq_api_raw_versao do nothing
returning bronze_id;`,
      options: {
        queryReplacement: expr('{{ $json.fonte }},{{ $json.recurso }},{{ $json.endpoint }},{{ $json.parametros }},{{ $json.http_status }},{{ $json.payload_txt }}')
      }
    }
  }
});

const resumo = node({
  type: 'n8n-nodes-base.code',
  version: 2,
  config: {
    name: 'Resumo da ingestão',
    parameters: {
      mode: 'runOnceForAllItems',
      language: 'javaScript',
      jsCode: `const chamadas = $('Planejar chamadas').all();
const porRecurso = {};
chamadas.forEach((c) => { porRecurso[c.json.recurso] = (porRecurso[c.json.recurso] || 0) + 1; });
return [{ json: {
  chamadas: chamadas.length,
  chamadas_por_recurso: porRecurso,
  respostas_validas: $('Preparar registros da bronze').all().length,
  registros_novos: $input.all().filter((i) => i.json.bronze_id).length,
} }];`
    }
  }
});

const temNovos = ifElse({
  version: 2.2,
  config: {
    name: 'Chegou dado novo?',
    parameters: {
      conditions: {
        options: { caseSensitive: true, leftValue: '', typeValidation: 'loose' },
        conditions: [{ leftValue: expr('{{ $json.registros_novos }}'), operator: { type: 'number', operation: 'gt' }, rightValue: 0 }],
        combinator: 'and'
      }
    }
  }
});

const atualizar = node({
  type: 'n8n-nodes-base.postgres',
  version: 2.9,
  config: {
    name: 'Atualizar silver e gold',
    credentials: CRED,
    executeOnce: true,
    parameters: { operation: 'executeQuery', query: 'select silver.refresh() as silver, gold.refresh() as gold;' }
  }
});

const registrarAtualizacao = node({
  type: 'n8n-nodes-base.postgres',
  version: 2.9,
  config: {
    name: 'Registrar execução',
    credentials: CRED,
    executeOnce: true,
    parameters: {
      operation: 'executeQuery',
      query: "insert into silver.log_execucao (etapa, inicio, fim, detalhes) values ('n8n.atualizacao_semanal', $1::timestamptz, now(), $2::jsonb) returning id;",
      options: {
        queryReplacement: expr("{{ $('Estado da bronze').first().json.inicio }},{{ JSON.stringify(Object.assign({}, $('Resumo da ingestão').first().json, { silver: $json.silver || null, gold: $json.gold || null })) }}")
      }
    }
  }
});

const registrarSemNovidade = node({
  type: 'n8n-nodes-base.postgres',
  version: 2.9,
  config: {
    name: 'Registrar execução sem novidade',
    credentials: CRED,
    executeOnce: true,
    parameters: {
      operation: 'executeQuery',
      query: "insert into silver.log_execucao (etapa, inicio, fim, detalhes) values ('n8n.atualizacao_semanal', $1::timestamptz, now(), $2::jsonb) returning id;",
      options: {
        queryReplacement: expr("{{ $('Estado da bronze').first().json.inicio }},{{ JSON.stringify($('Resumo da ingestão').first().json) }}")
      }
    }
  }
});

export default workflow('radar-expansao', 'Radar de Expansão · Atualização semanal', {
  settings: { timezone: 'America/Sao_Paulo', executionTimeout: 1800, executionOrder: 'v1' }
})
  .add(agenda)
  .to(estado)
  .to(periodosPop)
  .to(periodosPib)
  .to(periodosIpca)
  .to(planejar)
  .to(chamarApi)
  .to(preparar)
  .to(gravar)
  .to(resumo)
  .to(temNovos
    .onTrue(atualizar.to(registrarAtualizacao))
    .onFalse(registrarSemNovidade))
  .group('Verificar o que é novo', [estado, periodosPop, periodosPib, periodosIpca, planejar], {
    description: 'Compara os períodos publicados pelo IBGE e BCB com o que já está na bronze'
  })
  .group('Ingestão na bronze', [chamarApi, preparar, gravar, resumo], {
    description: 'Chama só o que é novo e grava o JSON exatamente como veio (append-only)'
  });
