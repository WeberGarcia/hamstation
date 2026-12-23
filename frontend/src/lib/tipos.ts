// SPDX-License-Identifier: GPL-3.0-or-later
// Tipos das mensagens do backend (espelham hamstation/core/eventos.py).

export type Natureza = "medido" | "previsto" | "simulado";

export interface Mensagem<D = Record<string, unknown>> {
  topico: string;
  fonte: string;
  natureza: Natureza;
  obtido_em: string;
  dados: D;
}

export interface StatusSistema {
  horario_utc: string;
  horario_local: string;
  fuso_horario: string;
  cpu_percent: number;
  memoria_percent: number;
  temperatura_cpu: number | null;
  ligado_desde: string;
  internet: { online: boolean; latencia_ms: number | null };
}

export interface EstadoModulos {
  modulos: Record<string, string>;
  erros: Record<string, string>;
}

/** Cadastro da estação. Numa instalação nova, tudo vazio até o assistente (R13). */
export interface CadastroEstacao {
  operador: string | null;
  indicativo: string | null;
  cidade: string | null;
  estado: string | null;
  pais: string;
  fuso_horario: string;
  grid_locator: string | null;
  dmr_id: number | null;
  classe_licenca: string | null;
}

export interface Estacao extends CadastroEstacao {
  /** False até a primeira configuração na tela da estação. */
  configurada: boolean;
}

/** Resultado da busca de cidade (Open-Meteo Geocoding). */
export interface Cidade {
  nome: string;
  estado: string | null;
  pais: string | null;
  latitude: number;
  longitude: number;
  fuso_horario: string | null;
  grid_locator: string;
}

export interface Saude {
  status: string;
  versao: string;
  demo: boolean;
  horario_utc: string;
  modulos: Record<string, string>;
}

export type EstadoFonte = "aguardando" | "ok" | "erro";

export interface Fonte {
  id: string;
  nome: string;
  modulo: string;
  descricao: string;
  endereco: string | null;
  intervalo_s: number | null;
  estado: EstadoFonte;
  ultima_atualizacao: string | null;
  ultimo_erro: string | null;
  ultimo_erro_em: string | null;
  falhas_seguidas: number;
  proxima_atualizacao: string | null;
}

export type NivelAlerta = "info" | "atencao" | "perigo";

export interface Alerta {
  id: number;
  criado_em: string;
  categoria: string;
  categoria_nome: string;
  seguranca: boolean;
  nivel: NivelAlerta;
  titulo: string;
  mensagem: string;
  chave: string | null;
  silencioso: boolean;
  natureza: Natureza;
  lido_em: string | null;
}

export interface CategoriaAlerta {
  id: string;
  nome: string;
  descricao: string;
  seguranca: boolean;
}

export interface PreferenciasAlertas {
  categorias_desativadas: string[];
  silencio: { ativo: boolean; inicio: string; fim: string };
  som: boolean;
}

export interface Tela {
  disponivel: boolean;
  dispositivo: string | null;
  brilho: number | null;
  motivo: string | null;
}

interface BaseIndicador {
  fonte: string;
  obtido_em: string;
  medido_em: string | null;
}

export interface IndicadoresSolares extends IndicadoresBandas {
  kp?: BaseIndicador & { kp: number; a: number | null; kp_max_24h: number };
  sfi?: BaseIndicador & { sfi: number };
  escalas?: BaseIndicador & {
    atual: Record<"R" | "S" | "G", number | null>;
    max_24h: Record<"R" | "S" | "G", number | null>;
    previsao_amanha: {
      r_menor_pct: number | null;
      r_maior_pct: number | null;
      s_pct: number | null;
      g: number | null;
    };
  };
  raiosx?: BaseIndicador & {
    classe: string | null;
    ultima_erupcao: {
      classe: string | null;
      pico_em: string | null;
      fim_em: string | null;
    };
  };
  vento?: BaseIndicador & {
    bt: number | null;
    bz: number | null;
    velocidade: number | null;
  };
  manchas?: BaseIndicador & { ssn: number };
}

export interface SerieHistorico {
  id: string;
  nome: string;
  unidade: string;
  modulo: string;
  fonte: string;
  agregacao: "max" | "min" | "media";
  retencao_dias: number;
  logaritmica: boolean;
  /** Pares [segundos desde 1970 em UTC, valor]. */
  pontos: [number, number][];
  ultimo_em: string | null;
}

export interface ConsultaHistorico {
  desde: string;
  ate: string;
  natureza: Natureza;
  series: Record<string, SerieHistorico>;
}

export type CondicaoBanda = "boa" | "regular" | "ruim" | null;

export interface IndicadoresBandas {
  drap?: BaseIndicador & {
    max_mhz: number;
    local_mhz: number | null;
    mensagem_raiosx: string | null;
    mensagem_protons: string | null;
    recuperacao: string | null;
  };
  bandas?: BaseIndicador & {
    bandas: { faixa: string; dia: CondicaoBanda; noite: CondicaoBanda }[];
    vhf: {
      fenomeno: string | null;
      local: string | null;
      estado: string;
      aberta: boolean;
    }[];
    ruido: string | null;
    campo_geomagnetico: string | null;
  };
}

export interface SpotDx {
  id?: number;
  hora: string;
  khz: number;
  indicativo: string;
  spotter: string;
  comentario: string;
  faixa: string | null;
  modo: string | null;
  modo_estimado: boolean;
  locator_spotter: string | null;
  pais?: string | null;
  continente?: string | null;
  zona_cq?: number | null;
  zona_itu?: number | null;
  continente_spotter?: string | null;
  skimmer?: boolean;
  snr_db?: number | null;
  wpm?: number | null;
  /** Centro aproximado da entidade DXCC (cty.dat). */
  lat?: number | null;
  lon?: number | null;
  origem?: string;
  natureza?: Natureza;
}

/** Indicativos e países procurados (alertas do DX Monitor). */
export interface ProcuradosDx {
  indicativos: string[];
  paises: string[];
  faixas: string[];
  incluir_skimmers: boolean;
  avisar_spotado: boolean;
  intervalo_min: number;
}

export interface EstadoDx {
  conectado: boolean;
  endereco: string;
  conectado_desde: string | null;
  ultimo_spot_em: string | null;
  erro: string | null;
  paises?: number | null;
  versao_cty?: string | null;
}

export interface AtividadeDx {
  inicio: string;
  passo_min: number;
  faixas: Record<string, number[]>;
}

/** Previsão do tempo (Open-Meteo), como o módulo clima publica. */
export interface TempoAtual {
  medido_em: string | null;
  temperatura: number | null;
  sensacao: number | null;
  umidade: number | null;
  pressao_hpa: number | null;
  nuvens: number | null;
  chuva_mm: number | null;
  codigo: number | null;
  descricao: string | null;
  dia: boolean;
  vento_kmh: number | null;
  vento_direcao: number | null;
  rajada_kmh: number | null;
}

export interface TempoHora {
  hora: string;
  temperatura: number | null;
  prob_chuva: number | null;
  chuva_mm: number | null;
  codigo: number | null;
  vento_kmh: number | null;
  rajada_kmh: number | null;
  cape: number | null;
}

export interface TempoDia {
  data: string;
  codigo: number | null;
  descricao: string | null;
  maxima: number | null;
  minima: number | null;
  chuva_mm: number | null;
  prob_chuva: number | null;
  vento_max_kmh: number | null;
  rajada_max_kmh: number | null;
  nascer: string | null;
  por: string | null;
}

export interface PrevisaoTempo {
  fonte: string;
  credito: string;
  obtido_em: string;
  local: {
    latitude: number | null;
    longitude: number | null;
    elevacao_m: number | null;
  };
  atual: TempoAtual;
  horas: TempoHora[];
  dias: TempoDia[];
  /** Risco de raios e de vento forte (5b), calculado sobre a previsão. */
  protecao?: RiscoEstacao;
}

export interface RiscoEstacao {
  nivel: "normal" | "atencao" | "perigo";
  raios: boolean;
  vento_forte: boolean;
  motivos: string[];
}

export interface AvisoInmet {
  id: number;
  codigo: string | null;
  evento: string;
  severidade: string;
  grau: number;
  cor: string;
  inicio: string | null;
  fim: string;
  em_vigor: boolean;
  riscos: string[];
  instrucoes: string[];
  link: string | null;
}

export interface AvisosInmet {
  fonte: string;
  credito: string;
  obtido_em: string;
  avisos: AvisoInmet[];
}

/** Satélite com elementos orbitais carregados (CelesTrak). */
export interface SateliteInfo {
  norad: number;
  nome: string;
  favorito: boolean;
  periodo_min: number;
  inclinacao: number;
  epoca: string;
  elementos_velhos: boolean;
  /** Resumo das frequências (SatNOGS): FM, SSB, APRS. */
  modos: string[];
}

/** Passagem sobre a estação (horários em UTC, ISO 8601). */
export interface PassagemSatelite {
  norad: number;
  nome: string;
  aos: string;
  tca: string;
  los: string;
  elevacao_max: number;
  azimute_aos: number;
  azimute_tca: number;
  azimute_los: number;
  em_andamento: boolean;
  duracao_s: number;
  favorito: boolean;
}

export interface PassagensSatelites {
  fonte: string;
  credito: string;
  credito_frequencias: string | null;
  obtido_em: string | null;
  calculado_em: string;
  elementos_mais_antigos: string | null;
  elevacao_minima: number;
  janela_h: number;
  satelites: SateliteInfo[];
  passagens: PassagemSatelite[];
}

export interface PosicaoSatelite {
  norad: number;
  azimute: number;
  elevacao: number;
  distancia_km: number;
  velocidade_radial_km_s: number;
  latitude: number;
  longitude: number;
  altitude_km: number;
}

export interface PosicoesSatelites {
  fonte: string;
  hora: string;
  satelites: PosicaoSatelite[];
}

export interface PontoTrajeto {
  hora: string;
  azimute: number;
  elevacao: number;
}

export interface PreferenciasSatelites {
  favoritos: number[];
  elevacao_minima: number;
  aviso_minutos: number;
}

/** Transmissor ativo de um satélite (SatNOGS DB), frequências em Hz. */
export interface Transmissor {
  descricao: string;
  tipo: "transponder" | "repetidora" | "baliza";
  subida_min: number | null;
  subida_max: number | null;
  descida_min: number;
  descida_max: number | null;
  modo: string | null;
  modo_subida: string | null;
  invertido: boolean;
  nao_confirmado: boolean;
  /** O SatNOGS marca "violação de frequência" (sem coordenação da IARU). */
  sem_coordenacao: boolean;
}

export interface PontoRastro {
  hora: string;
  latitude: number;
  longitude: number;
}

/** Chamada de voz numa rede digital (últimos ouvidos). */
export interface ChamadaRede {
  sessao: string;
  indicativo: string;
  nome: string;
  dmr_id: number;
  talkgroup: number;
  nome_talkgroup: string;
  grupo: boolean;
  inicio: string;
  fim: string | null;
  duracao_s: number | null;
  master: string;
  via: string;
  perda_pct: number | null;
}

export interface PreferenciasRedes {
  prefixos_id: string[];
  talkgroups: number[];
  indicativos: string[];
}

export interface AtividadeTalkgroup {
  talkgroup: number;
  nome: string;
  chamadas: number;
  segundos: number;
}

export interface UltimosOuvidos {
  fonte: string;
  credito: string;
  conectado: boolean;
  conectado_em: string | null;
  recebidas: number;
  filtro: PreferenciasRedes;
  no_ar: ChamadaRede[];
  ouvidos: ChamadaRede[];
  atividade: AtividadeTalkgroup[];
}

export interface ClimaAprs {
  temperatura_c?: number;
  umidade_pct?: number;
  pressao_hpa?: number;
  vento_kmh?: number;
  rajada_kmh?: number;
  vento_de_graus?: number;
}

export interface EstacaoAprs {
  chave: string;
  origem: string;
  nome: string;
  lat: number;
  lon: number;
  tabela: string;
  simbolo: string;
  comentario: string;
  tipo: "estacao" | "objeto" | "item";
  via: string;
  rumo: number | null;
  velocidade_kmh: number | null;
  altitude_m: number | null;
  clima: ClimaAprs | null;
  hora: string;
  pacotes: number;
  distancia_km: number | null;
  rumo_graus: number | null;
}

export interface PreferenciasAprs {
  raio_km: number;
  janela_min: number;
  objetos: boolean;
}

export interface EstacoesAprs {
  conectado: boolean;
  servidor: string | null;
  erro: string | null;
  local: { lat: number; lon: number } | null;
  raio_km: number;
  janela_min: number;
  recebidos: number;
  estacoes: EstacaoAprs[];
  atualizado_em: string;
  fonte: string;
  credito: string;
}

// Hotspot MMDVM (Fase 6, entrega 6a) ------------------------------------------

export type CanalMmdvm = "DMR1" | "DMR2" | "YSF" | "P25" | "NXDN" | "D-Star";

export interface TransmissaoMmdvm {
  id: number;
  canal: CanalMmdvm;
  modo: string;
  slot: number | null;
  origem: "rf" | "rede" | null;
  de: string | null;
  para: string | null;
  grupo: boolean;
  via: string | null;
  inicio: string;
  fim: string | null;
  duracao_s: number | null;
  ber_pct: number | null;
  perda_pct: number | null;
  rssi_dbm: number | null;
  resultado: "no_ar" | "ok" | "perdida" | "esgotado" | "sem_fim" | "rejeitado";
  qualidade: "bom" | "regular" | "ruim" | null;
}

export interface ConfiguracaoMmdvm {
  arquivo: string;
  indicativo: string | null;
  dmr_id: number | null;
  duplex: boolean | null;
  rx_hz: number | null;
  tx_hz: number | null;
  potencia: string | null;
  cor_dmr: number | null;
  porta_modem: string | null;
  display: string | null;
  modos: string[];
  redes: string[];
}

export interface DiaMmdvm {
  data: string;
  transmissoes: number;
  rf: number;
  rede: number;
  minutos: number;
  indicativos: number;
  ber_medio_rf: number | null;
}

export interface EstadoMmdvm {
  no_ar: Partial<Record<CanalMmdvm, TransmissaoMmdvm>>;
  ultimas: TransmissaoMmdvm[];
  dia: DiaMmdvm | null;
  firmware: string | null;
  versao_host: string | null;
  partida: string | null;
  parado_em: string | null;
  ultima_linha: string | null;
  offset?: OffsetMmdvm;
  leitura: "iniciando" | "lendo" | "sem_log" | "sem_mmdvmhost" | "demonstracao";
  leitura_texto: string;
  config: ConfiguracaoMmdvm | null;
  erro_config: string | null;
  arquivo_log: string | null;
  atualizado_em: string;
  fonte: string;
}

// Fase 6b/6c: acesso, liberação do TX e serviços do hotspot (seção 16).

export interface OffsetMmdvm {
  amostras: number;
  ber_medio: number | null;
  situacao: "poucas_amostras" | "ajustar" | "bom";
  texto: string;
}

export type Perfil = "visitante" | "operador" | "administrador";

export interface EstadoAcesso {
  existe_administrador: boolean;
  usuario: string | null;
  perfil: Perfil;
  csrf: string | null;
  rede_local: boolean;
  nesta_estacao: boolean;
}

export interface UsuarioEstacao {
  nome: string;
  perfil: Perfil;
  ativo: boolean;
  criado_em: string;
}

export interface ServicoHotspot {
  nome: string;
  estado: string;
  ativo: boolean;
  desde: string | null;
  pid: number | null;
}

export interface ServicosHotspot {
  disponivel: boolean;
  motivo: string | null;
  servicos: ServicoHotspot[];
  /** Só no tópico mmdvm.servicos. */
  hotspot_rodando?: boolean;
  tx?: { liberado: boolean; motivo: string | null };
  /** Frequências do arquivo do MMDVMHost diferentes das liberadas (texto), ou null. */
  divergencia?: string | null;
}

/** Canal do plano da Anatel (Ato 926/2024): simplex é IVG, duplex é repetidora. */
export interface CanalHotspot {
  modo: "simplex" | "duplex";
  faixa: string;
  n: number;
  rx_hz: number;
  tx_hz: number;
  /** Primeiro canal do plano ("434,025"), para distinguir os três planos de 2 m. */
  plano: string;
  fonte: string;
  nome: string;
}

/** Regras de repetidora no hotspot duplex (Ato 3448/2026, item 10.5). */
export interface RegrasRepetidora {
  aplica: boolean;
  motivo: string | null;
  modos: string[];
  regras: { regra: string; situacao: "ok" | "falta" | "conferir"; detalhe: string; referencia: string }[];
  faltando: number;
}

export interface ConfiguracaoTx {
  indicativo: string;
  classe: "A" | "B" | "C";
  rx_hz: number;
  tx_hz: number;
  liberado?: boolean;
  responsavel?: string;
  confirmado_em?: string;
  versao_faixas?: string;
}

export interface EstadoTransmissao {
  liberado: boolean;
  motivo: string | null;
  configuracao: ConfiguracaoTx | null;
  faixas: {
    versao: string;
    origem: string;
    descricao: string | null;
    referencias: string[];
    classes: string[];
    canais: CanalHotspot[];
    recusar: { nome: string; inicio_hz: number; fim_hz: number }[];
    validacao: { versao: string; validado_em: string; validado_por: string } | null;
  };
}

export interface PedidoTx {
  indicativo: string;
  classe: "A" | "B" | "C";
  rx_hz: number;
  tx_hz: number;
  responsavel: boolean;
}

export interface PreparacaoTx {
  codigo: string;
  expira_em: string;
  mudancas: { campo: string; antes: string | number | null; depois: string | number }[];
  avisos: string[];
  canal: CanalHotspot;
  pedido: Omit<PedidoTx, "responsavel">;
}

export interface ImportacaoMmdvm {
  arquivo: string;
  indicativo: string | null;
  dmr_id: number | null;
  rx_hz: number | null;
  tx_hz: number | null;
  duplex: boolean | null;
  cor_dmr: number | null;
  modos: string[];
  redes: string[];
  porta_modem: string | null;
  /** "Pi-Star 4.1.6", quando o Pi-Star está instalado. */
  sistema: string | null;
}

export interface ItemAuditoria {
  id: number;
  criado_em: string;
  usuario: string | null;
  origem: string | null;
  acao: string;
  resultado: string;
  motivo: string | null;
  detalhes: Record<string, unknown> | null;
}
