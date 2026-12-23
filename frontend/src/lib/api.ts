// SPDX-License-Identifier: GPL-3.0-or-later
import type {
  Alerta,
  CategoriaAlerta,
  ConsultaHistorico,
  Estacao,
  Fonte,
  PreferenciasAlertas,
  Saude,
  SpotDx,
  AtividadeDx,
  ProcuradosDx,
  Tela,
  PontoRastro,
  PreferenciasAprs,
  PreferenciasRedes,
  PontoTrajeto,
  PreferenciasSatelites,
  Transmissor,
  EstadoAcesso,
  EstadoTransmissao,
  ImportacaoMmdvm,
  ItemAuditoria,
  PedidoTx,
  PreparacaoTx,
  RegrasRepetidora,
  CadastroEstacao,
  Cidade,
  ServicosHotspot,
  UsuarioEstacao,
} from './tipos';

/** Código CSRF da sessão de login (seção 16.2): vai em todo pedido que muda algo. */
let csrf: string | null = null;

export function definirCsrf(codigo: string | null) {
  csrf = codigo;
}

async function pedir<T>(
  caminho: string,
  metodo = 'GET',
  corpo?: unknown,
  extras: Record<string, string> = {},
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
    'Content-Type': 'application/json',
    ...extras,
  };
  if (metodo !== 'GET') {
    // Na tela da estação, os ajustes valem sem login: o cabeçalho prova que o
    // pedido veio desta interface, e não de um formulário de outro site.
    headers['X-Estacao'] = '1';
    if (csrf) headers['X-CSRF-Token'] = csrf;
  }
  const resposta = await fetch(caminho, {
    method: metodo,
    headers,
    credentials: 'same-origin',
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  });
  if (!resposta.ok) {
    let detalhe = `HTTP ${resposta.status}`;
    try {
      const erro = await resposta.json();
      if (typeof erro.detail === 'string') detalhe = erro.detail;
      else if (Array.isArray(erro.detail)) detalhe = erro.detail.map((d: { msg: string }) => d.msg).join('; ');
    } catch {
      /* resposta sem JSON */
    }
    throw new Error(detalhe);
  }
  if (resposta.status === 204) return undefined as T;
  return resposta.json() as Promise<T>;
}

const obter = <T>(caminho: string) => pedir<T>(caminho);

export const api = {
  saude: () => obter<Saude>('/api/v1/health'),
  estacao: () => obter<Estacao>('/api/v1/config'),
  fontes: () => obter<Fonte[]>('/api/v1/fontes'),
  alertas: () => obter<Alerta[]>('/api/v1/alertas?limite=200'),
  categoriasAlerta: () => obter<CategoriaAlerta[]>('/api/v1/alertas/categorias'),
  preferenciasAlerta: () => obter<PreferenciasAlertas>('/api/v1/alertas/preferencias'),
  salvarPreferenciasAlerta: (p: PreferenciasAlertas) =>
    pedir<PreferenciasAlertas>('/api/v1/alertas/preferencias', 'PUT', p),
  marcarLidos: (ids?: number[]) =>
    pedir<{ marcados: number }>('/api/v1/alertas/lidos', 'POST', { ids: ids ?? null }),
  tela: () => obter<Tela>('/api/v1/tela'),
  definirBrilho: (brilho: number) => pedir<Tela>('/api/v1/tela/brilho', 'PUT', { brilho }),
  historico: (series: string[], horas: number, pontos = 600) =>
    obter<ConsultaHistorico>(
      `/api/v1/historico?series=${series.join(',')}&horas=${horas}&pontos=${pontos}`,
    ),
  ouvido: (horas = 24) => obter<SpotDx[]>(`/api/v1/dx/ouvido?horas=${horas}`),
  atividade: (horas = 6, passoMin = 15) =>
    obter<AtividadeDx>(`/api/v1/dx/atividade?horas=${horas}&passo_min=${passoMin}`),
  spots: (limite = 200) => obter<SpotDx[]>(`/api/v1/dx/spots?limite=${limite}`),
  procurados: () => obter<ProcuradosDx>('/api/v1/dx/procurados'),
  salvarProcurados: (p: ProcuradosDx) => pedir<ProcuradosDx>('/api/v1/dx/procurados', 'PUT', p),
  preferenciasSatelites: () => obter<PreferenciasSatelites>('/api/v1/satelites/preferencias'),
  salvarPreferenciasSatelites: (p: PreferenciasSatelites) =>
    pedir<PreferenciasSatelites>('/api/v1/satelites/preferencias', 'PUT', p),
  preferenciasRedes: () => obter<PreferenciasRedes>('/api/v1/redes/preferencias'),
  salvarPreferenciasRedes: (p: PreferenciasRedes) =>
    pedir<PreferenciasRedes>('/api/v1/redes/preferencias', 'PUT', p),
  preferenciasAprs: () => obter<PreferenciasAprs>('/api/v1/aprs/preferencias'),
  salvarPreferenciasAprs: (p: PreferenciasAprs) =>
    pedir<PreferenciasAprs>('/api/v1/aprs/preferencias', 'PUT', p),
  transmissores: (norad: number) =>
    obter<Transmissor[]>(`/api/v1/satelites/${norad}/transmissores`),
  rastro: (norad: number, minutos = 100) =>
    obter<PontoRastro[]>(`/api/v1/satelites/${norad}/rastro?minutos=${minutos}`),
  trajeto: (norad: number, aos: string, los: string) =>
    obter<PontoTrajeto[]>(
      `/api/v1/satelites/${norad}/trajeto?aos=${encodeURIComponent(aos)}&los=${encodeURIComponent(los)}`,
    ),
  paisesDx: () => obter<string[]>('/api/v1/dx/paises'),
  alertaTeste: () => pedir<Alerta>('/api/v1/alertas/teste', 'POST'),

  // Cadastro da estação: primeira configuração e edição (R13, R5)
  primeiraConfiguracao: (
    estacao: CadastroEstacao,
    administrador: { nome: string; senha: string } | null,
  ) =>
    pedir<{ estacao: CadastroEstacao; acesso: EstadoAcesso | null }>(
      '/api/v1/estacao/primeira-configuracao',
      'POST',
      { estacao, administrador },
    ),
  editarEstacao: (estacao: CadastroEstacao) =>
    pedir<{ estacao: CadastroEstacao }>('/api/v1/estacao', 'PUT', estacao),
  buscarCidades: (nome: string) =>
    obter<Cidade[]>(`/api/v1/estacao/cidades?nome=${encodeURIComponent(nome)}`),

  // Acesso e auditoria (seção 16.2 e 16.3)
  acesso: () => obter<EstadoAcesso>('/api/v1/acesso/estado'),
  entrar: (nome: string, senha: string) =>
    pedir<EstadoAcesso>('/api/v1/acesso/entrar', 'POST', { nome, senha }),
  primeiroAdministrador: (nome: string, senha: string) =>
    pedir<EstadoAcesso>('/api/v1/acesso/primeiro-administrador', 'POST', { nome, senha }),
  sair: () => pedir<void>('/api/v1/acesso/sair', 'POST'),
  usuarios: () => obter<UsuarioEstacao[]>('/api/v1/acesso/usuarios'),
  criarUsuario: (nome: string, senha: string, perfil: 'operador' | 'administrador') =>
    pedir<{ nome: string }>('/api/v1/acesso/usuarios', 'POST', { nome, senha, perfil }),
  desativarUsuario: (nome: string) =>
    pedir<{ nome: string }>(`/api/v1/acesso/usuarios/${encodeURIComponent(nome)}/desativar`, 'POST'),
  auditoria: (limite = 200) => obter<ItemAuditoria[]>(`/api/v1/acesso/auditoria?limite=${limite}`),

  // Transmissão e serviços do hotspot (seção 16.1)
  transmissao: () => obter<EstadoTransmissao>('/api/v1/hotspot/transmissao'),
  repetidora: () => obter<RegrasRepetidora>('/api/v1/hotspot/repetidora'),
  validarFaixas: () => pedir<unknown>('/api/v1/hotspot/faixas/validar', 'POST'),
  prepararTx: (p: PedidoTx) => pedir<PreparacaoTx>('/api/v1/hotspot/transmissao/preparar', 'POST', p),
  confirmarTx: (codigo: string) =>
    pedir<EstadoTransmissao>('/api/v1/hotspot/transmissao/confirmar', 'POST', { codigo }),
  bloquearTx: () => pedir<EstadoTransmissao>('/api/v1/hotspot/transmissao/bloquear', 'POST'),
  servicosHotspot: () => obter<ServicosHotspot>('/api/v1/hotspot/servicos'),
  /** Parada rápida: na tela da estação funciona sem login (o cabeçalho prova que não é outro site). */
  pararHotspot: () =>
    pedir<ServicosHotspot>('/api/v1/hotspot/parar', 'POST', undefined, { 'X-Parada-Rapida': '1' }),
  iniciarHotspot: () => pedir<ServicosHotspot>('/api/v1/hotspot/iniciar', 'POST', { confirmo: true }),
  importarMmdvm: () => obter<ImportacaoMmdvm>('/api/v1/hotspot/importar'),
};
