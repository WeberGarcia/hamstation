// SPDX-License-Identifier: GPL-3.0-or-later
// Testes de ponta a ponta: o backend real serve o build do frontend.
// Antes de rodar: `npm run build` e o backend instalado (pip install -e .).
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

import { defineConfig } from '@playwright/test';

const python = process.env.HAMSTATION_PYTHON ?? 'python';
const dist = resolve(import.meta.dirname, 'dist');
const dadosNoaa = resolve(import.meta.dirname, '..', 'tests', 'backend', 'dados', 'noaa');
const dadosHamqsl = resolve(import.meta.dirname, '..', 'tests', 'backend', 'dados', 'hamqsl');
const PORTA_NOAA = 8767;
const PORTA_HAMQSL = 8768;
const PORTA_CLUSTER = 8769;
const PORTA_CTY = 8770;
const dadosCty = resolve(import.meta.dirname, '..', 'tests', 'backend', 'dados', 'cty');
const PORTA_OPENMETEO = 8772;
const previsaoOpenMeteo = resolve(
  import.meta.dirname,
  '..',
  'tests',
  'backend',
  'dados',
  'openmeteo',
  'previsao.json',
);
const orbitasCelestrak = resolve(
  import.meta.dirname,
  '..',
  'tests',
  'backend',
  'dados',
  'celestrak',
  'amateur.csv',
);
const transmissoresSatnogs = resolve(
  import.meta.dirname,
  '..',
  'tests',
  'backend',
  'dados',
  'satnogs',
  'transmitters.json',
);
const PORTA_BRANDMEISTER = 8773;
const dadosBrandmeister = resolve(import.meta.dirname, '..', 'tests', 'backend', 'dados', 'brandmeister');
const PORTA_APRS = 8774;
const dadosAprs = resolve(import.meta.dirname, '..', 'tests', 'backend', 'dados', 'aprs', 'is.txt');
const dadosMmdvm = resolve(import.meta.dirname, '..', 'tests', 'backend', 'dados', 'mmdvm');
const avisosInmet = resolve(import.meta.dirname, '..', 'tests', 'backend', 'dados', 'inmet', 'ativos.json');

// Imita o servidor do NOAA SWPC para os testes não dependerem da internet,
// com os horários adiantados para perto de agora (gráficos do histórico).
const noaaFalso = {
  command: `${python} "${resolve(import.meta.dirname, 'e2e', 'noaa_falso.py')}" ${PORTA_NOAA} "${dadosNoaa}"`,
  url: `http://127.0.0.1:${PORTA_NOAA}/products/noaa-scales.json`,
  reuseExistingServer: false,
  timeout: 30_000,
};

// Imita o hamqsl.com (N0NBH) com o XML de exemplo da condição das bandas.
const hamqslFalso = {
  command: `${python} "${resolve(import.meta.dirname, 'e2e', 'noaa_falso.py')}" ${PORTA_HAMQSL} "${dadosHamqsl}"`,
  url: `http://127.0.0.1:${PORTA_HAMQSL}/solarxml.php`,
  reuseExistingServer: false,
  timeout: 30_000,
};

// Imita um DX Cluster por telnet, com spots novos a cada 3 s.
const clusterFalso = {
  command: `${python} "${resolve(import.meta.dirname, 'e2e', 'cluster_falso.py')}" ${PORTA_CLUSTER}`,
  port: PORTA_CLUSTER,
  reuseExistingServer: false,
  timeout: 30_000,
};

// Imita o country-files.com com um cty.dat pequeno, feito para os testes.
const ctyFalso = {
  command: `${python} "${resolve(import.meta.dirname, 'e2e', 'noaa_falso.py')}" ${PORTA_CTY} "${dadosCty}"`,
  url: `http://127.0.0.1:${PORTA_CTY}/cty.dat`,
  reuseExistingServer: false,
  timeout: 30_000,
};

// Imita o Open-Meteo, o INMET, o CelesTrak e o SatNOGS com respostas reais guardadas, adiantadas até hoje.
const openMeteoFalso = {
  command: `${python} "${resolve(import.meta.dirname, 'e2e', 'openmeteo_falso.py')}" ${PORTA_OPENMETEO} "${previsaoOpenMeteo}" "${avisosInmet}" "${orbitasCelestrak}" "${transmissoresSatnogs}"`,
  url: `http://127.0.0.1:${PORTA_OPENMETEO}/v1/forecast`,
  reuseExistingServer: false,
  timeout: 30_000,
};

// Imita a BrandMeister: últimos ouvidos por Socket.IO e nomes dos talkgroups.
const brandmeisterFalso = {
  command: `${python} "${resolve(import.meta.dirname, 'e2e', 'brandmeister_falso.py')}" ${PORTA_BRANDMEISTER} "${dadosBrandmeister}"`,
  url: `http://127.0.0.1:${PORTA_BRANDMEISTER}/v2/talkgroup`,
  reuseExistingServer: false,
  timeout: 30_000,
};

// Imita o APRS-IS: login somente recepção e pacotes com indicativos fictícios.
const aprsFalso = {
  command: `${python} "${resolve(import.meta.dirname, 'e2e', 'aprs_falso.py')}" ${PORTA_APRS} "${dadosAprs}"`,
  port: PORTA_APRS,
  reuseExistingServer: false,
  timeout: 30_000,
};

/**
 * Log do MMDVMHost de exemplo trazido para hoje (UTC), uma hora atrás, numa
 * pasta própria: a estação com grid lê como se fosse o log do Pi-Star.
 */
function logMmdvm(): string {
  const pasta = mkdtempSync(join(tmpdir(), 'hamstation-e2e-mmdvm-'));
  const agora = new Date();
  const dia = agora.toISOString().slice(0, 10);
  const hora = String(Math.max(0, agora.getUTCHours() - 1)).padStart(2, '0');
  const texto = readFileSync(join(dadosMmdvm, 'MMDVM-2026-12-21.log'), 'utf8')
    .replaceAll('2026-12-21 14:', `${dia} ${hora}:`)
    .replaceAll('2026-12-21 15:', `${dia} ${hora}:`);
  writeFileSync(join(pasta, `MMDVM-${dia}.log`), texto);
  return pasta;
}

/**
 * Servidor da estação, já configurada com dados de teste. Com `grid`, o cadastro
 * tem grid locator (tempo local). Com `nova`, é uma instalação nova, sem cadastro:
 * aparece o assistente de primeira configuração (R13).
 */
function servidor(porta: number, demo: boolean, grid?: string, nova = false) {
  const dados = mkdtempSync(join(tmpdir(), 'hamstation-e2e-'));
  if (!nova) {
    writeFileSync(
      join(dados, 'estacao.json'),
      JSON.stringify({
        operador: 'Operador de Teste',
        indicativo: 'PY2TESTE',
        cidade: 'Rio de Janeiro',
        grid_locator: grid ?? null,
      }),
    );
  }
  return {
    command: `${python} -m hamstation.main`,
    url: `http://127.0.0.1:${porta}/api/v1/health`,
    reuseExistingServer: false,
    timeout: 60_000,
    env: {
      HAMSTATION_PORT: String(porta),
      HAMSTATION_DEMO: String(demo),
      HAMSTATION_FRONTEND_DIR: dist,
      HAMSTATION_DATA_DIR: dados,
      HAMSTATION_LOG_DIR: mkdtempSync(join(tmpdir(), 'hamstation-e2e-logs-')),
      // Arquivos de exemplo nos mesmos caminhos do NOAA, servidos localmente.
      HAMSTATION_NOAA_URL: `http://127.0.0.1:${PORTA_NOAA}`,
      HAMSTATION_HAMQSL_URL: `http://127.0.0.1:${PORTA_HAMQSL}`,
      HAMSTATION_DXCLUSTER_HOST: '127.0.0.1',
      HAMSTATION_DXCLUSTER_PORTA: String(PORTA_CLUSTER),
      HAMSTATION_CTY_URL: `http://127.0.0.1:${PORTA_CTY}/cty.dat`,
      HAMSTATION_OPENMETEO_URL: `http://127.0.0.1:${PORTA_OPENMETEO}`,
      HAMSTATION_GEOCODIFICACAO_URL: `http://127.0.0.1:${PORTA_OPENMETEO}`,
      HAMSTATION_INMET_URL: `http://127.0.0.1:${PORTA_OPENMETEO}`,
      HAMSTATION_CELESTRAK_URL: `http://127.0.0.1:${PORTA_OPENMETEO}`,
      HAMSTATION_SATNOGS_URL: `http://127.0.0.1:${PORTA_OPENMETEO}`,
      HAMSTATION_BRANDMEISTER_LH_URL: `ws://127.0.0.1:${PORTA_BRANDMEISTER}/lh/socket.io/?EIO=4&transport=websocket`,
      HAMSTATION_BRANDMEISTER_API_URL: `http://127.0.0.1:${PORTA_BRANDMEISTER}`,
      HAMSTATION_APRS_HOST: '127.0.0.1',
      HAMSTATION_APRS_PORTA: String(PORTA_APRS),
      // Só a estação com grid lê um log do MMDVMHost; as outras não acham o hotspot.
      HAMSTATION_MMDVM_INI: grid ? join(dadosMmdvm, 'mmdvmhost') : join(dados, 'sem-mmdvmhost'),
      HAMSTATION_MMDVM_LOG_DIR: grid ? logMmdvm() : join(dados, 'sem-log'),
    },
  };
}

export default defineConfig({
  testDir: 'e2e',
  outputDir: 'e2e/resultados',
  retries: 0,
  use: {
    // Tela principal da estação: Waveshare DSI 7" (seção 18).
    viewport: { width: 1024, height: 600 },
    trace: 'off',
    launchOptions: process.env.PW_CHROMIUM_PATH
      ? { executablePath: process.env.PW_CHROMIUM_PATH }
      : {},
  },
  webServer: [
    noaaFalso,
    hamqslFalso,
    clusterFalso,
    ctyFalso,
    openMeteoFalso,
    brandmeisterFalso,
    aprsFalso,
    servidor(8765, false),
    servidor(8766, true),
    // Estação com grid locator: tempo local (Fase 5).
    servidor(8771, false, 'GG87jc'),
    // Só para o fluxo de liberação do TX (Fase 6b/6c): demonstração com o
    // adaptador simulado do MMDVM e o arquivo do MMDVMHost para importar.
    servidor(8775, true, 'GG87jc'),
    // Instalação nova: assistente de primeira configuração (R13).
    servidor(8776, false, undefined, true),
  ],
});
