# Bloco Importacao das bibliotecas usadas no sistema Flask
import re
import sqlite3
import unicodedata
from calendar import monthrange
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for

from models import Agendamento, Porto, User, db

# Bloco Criacao da aplicacao Flask
app = Flask(__name__)

# Bloco Configuracao do caminho do banco de dados SQLite
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "instance" / "usuarios.db"
DB_PATH.parent.mkdir(exist_ok=True)

# Bloco Configuracao geral da aplicacao
app.config["SECRET_KEY"] = "murilokunccb23"
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH.as_posix()}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=30)

# Bloco Inicializacao do banco pelo SQLAlchemy
db.init_app(app)


# Bloco Atualizacao leve do SQLite quando novos campos sao adicionados
def garantir_colunas_agendamento():
    colunas = {
        "tipo_navio": "VARCHAR(120)",
        "fcl_lcl": "VARCHAR(20)",
        "temperatura": "VARCHAR(80)",
        "capacidade_navio": "VARCHAR(120)",
        "plano_carga": "TEXT",
        "eta": "DATETIME",
        "etb": "DATETIME",
        "ets": "DATETIME",
        "nome_embarcacao": "VARCHAR(160)",
        "numero_viagem": "VARCHAR(80)",
        "armador": "VARCHAR(160)",
        "calado": "VARCHAR(80)",
        "gate_cutoff": "DATETIME",
        "cargo_doc_cutoff": "DATETIME",
        "portos_escala": "TEXT",
    }
    with sqlite3.connect(DB_PATH) as conn:
        existentes = {
            coluna[1]
            for coluna in conn.execute("PRAGMA table_info(agendamentos)").fetchall()
        }
        for nome, tipo in colunas.items():
            if nome not in existentes:
                conn.execute(f"ALTER TABLE agendamentos ADD COLUMN {nome} {tipo}")


# Bloco Criacao automatica das tabelas cadastradas nos models
with app.app_context():
    db.create_all()
    garantir_colunas_agendamento()


# Bloco Itens do menu lateral do sistema
NAV_ITEMS = [
    ("Home", "home"),
    ("Calendário", "calendario"),
    ("Chat", "chat_live"),
]

# Bloco Pontos reais usados no mapa logistico
MAPA_PONTOS = [
    {
        "nome": "Porto de Belém",
        "lat": -1.43300000,
        "lon": -48.49900000,
        "cidade": "Belém, PA",
        "hidrovia": "Baía do Guajará / Rio Pará",
        "fonte": "Wilhelmsen Port Services",
    },
    {
        "nome": "Porto de Santarém",
        "lat": -2.41580000,
        "lon": -54.72900000,
        "cidade": "Santarém, PA",
        "hidrovia": "Rio Tapajós / Rio Amazonas",
        "fonte": "Wilhelmsen Port Services",
    },
    {
        "nome": "Porto de Manaus",
        "lat": -3.14851100,
        "lon": -60.03247700,
        "cidade": "Manaus, AM",
        "hidrovia": "Rio Negro / Rio Amazonas",
        "fonte": "Wilhelmsen Port Services",
    },
    {
        "nome": "Porto de Itacoatiara",
        "lat": -3.13502100,
        "lon": -58.43854400,
        "cidade": "Itacoatiara, AM",
        "hidrovia": "Rio Amazonas",
        "fonte": "Wilhelmsen Port Services",
    },
    {
        "nome": "Porto de Santana",
        "lat": -0.05850000,
        "lon": -51.17050000,
        "cidade": "Santana, AP",
        "hidrovia": "Rio Amazonas",
        "fonte": "MarineLink Ports Directory",
    },
]

# Bloco Dados principais do porto usado como exemplo do sistema
NOSSO_PORTO = {
    "codigo": "BR123",
    "nome": "Porto de Manaus",
    "lat": -3.14851100,
    "lon": -60.03247700,
    "cidade": "Manaus, AM",
    "hidrovia": "Rio Negro / Rio Amazonas",
    "fonte": "Wilhelmsen Port Services",
}

# Bloco Fluxos fixos exibidos no resumo operacional da Home
FLUXOS_PORTUARIOS = [
    {
        "tipo": "saida",
        "titulo": "Devemos levar para o Porto de Santarém",
        "porto": "Porto de Santarém",
        "hidrovia": "Rio Tapajós / Rio Amazonas",
        "carga": "Medicamentos e insumos básicos",
        "prioridade": "Essencial",
        "previsao": "22/05/2026 às 13:00",
        "status": "Aguardando janela de embarque",
    },
    {
        "tipo": "entrada",
        "titulo": "Porto de Belém está mandando para cá",
        "porto": "Porto de Belém",
        "hidrovia": "Baía do Guajará / Rio Pará",
        "carga": "Alimentos não perecíveis",
        "prioridade": "Alta",
        "previsao": "23/05/2026 às 09:40",
        "status": "Em trânsito fluvial",
    },
    {
        "tipo": "saida",
        "titulo": "Devemos levar para o Porto de Itacoatiara",
        "porto": "Porto de Itacoatiara",
        "hidrovia": "Rio Amazonas",
        "carga": "Carga geral e equipamentos portuários",
        "prioridade": "Operacional",
        "previsao": "24/05/2026 às 16:15",
        "status": "Fila de atracação em organização",
    },
    {
        "tipo": "entrada",
        "titulo": "Porto de Santana está mandando para cá",
        "porto": "Porto de Santana",
        "hidrovia": "Rio Amazonas",
        "carga": "Insumos básicos",
        "prioridade": "Essencial",
        "previsao": "25/05/2026 às 11:30",
        "status": "Previsão confirmada",
    },
]

# Bloco Legenda de cores e tipos de eventos do calendario
CALENDARIO_CORES = {
    "atracacao": {
        "label": "Atracação",
        "descricao": "Chegada ou atracação de embarcações fluviais no porto.",
    },
    "frota": {
        "label": "Frota",
        "descricao": "Check-ins, disponibilidade e movimentações da frota.",
    },
    "inspecao": {
        "label": "Inspeção",
        "descricao": "Vistorias, conferências e inspeções operacionais.",
    },
    "saida": {
        "label": "Saída",
        "descricao": "Saídas confirmadas ou previstas de embarcações fluviais.",
    },
    "carga": {
        "label": "Carga",
        "descricao": "Operações de carga, descarga e movimentação.",
    },
    "embarque": {
        "label": "Embarque",
        "descricao": "Janelas e períodos reservados para embarque.",
    },
    "manutencao": {
        "label": "Manutenção",
        "descricao": "Manutenções de cais, pátios e estruturas operacionais.",
    },
}

# Bloco Legenda atual de cores por tipo de carga do calendario
CALENDARIO_CORES = {
    "conteinerizada": {
        "label": "Carga Conteinerizada",
        "descricao": "Mercadorias variadas embaladas e lacradas em contêineres padronizados.",
        "navio": "Porta-Contêineres",
    },
    "granel": {
        "label": "Carga a Granel",
        "descricao": "Produtos em massa, sem embalagem, incluindo granel sólido, líquido e gases.",
        "navio": "Graneleiros, Petroleiros, Navios-Tanque ou Gaseiros",
    },
    "geral": {
        "label": "Carga Geral",
        "descricao": "Mercadorias soltas, caixas, fardos, tambores, sacos ou cargas de projeto.",
        "navio": "Carga Geral ou Polivalentes",
    },
    "rolante": {
        "label": "Carga Rolante",
        "descricao": "Veiculos e cargas sob rodas que embarcam e desembarcam por rampas.",
        "navio": "Ro-Ro",
    },
    "frigorifica": {
        "label": "Carga Frigorífica",
        "descricao": "Produtos perecíveis que exigem controle rigoroso de temperatura.",
        "navio": "Frigoríficos ou contêineres Reefer",
    },
    "viva": {
        "label": "Carga Viva",
        "descricao": "Animais vivos que exigem ventilação, alimentação e espaço durante a viagem.",
        "navio": "Navios boiadeiros ou embarcações adaptadas para animais vivos",
    },
}

# Bloco Mapeamento dos meses para navegacao no calendario
MESES = {
    "Janeiro": 1,
    "Fevereiro": 2,
    "Março": 3,
    "Abril": 4,
    "Maio": 5,
    "Junho": 6,
    "Julho": 7,
    "Agosto": 8,
    "Setembro": 9,
    "Outubro": 10,
    "Novembro": 11,
    "Dezembro": 12,
}

# Bloco Padroes fracos bloqueados na validacao de senha
PADROES_BLOQUEADOS = ["123456", "654321", "abcdef", "qwerty", "asdfgh", "zxcvbn"]


# Bloco Validacao de forca da senha do usuario
def validar_senha(password):
    erros = []

    if len(password) < 8:
        erros.append("A senha deve ter pelo menos 8 caracteres.")
    if not re.search(r"[A-Z]", password):
        erros.append("A senha deve ter pelo menos 1 letra maiúscula.")
    if not re.search(r"[a-z]", password):
        erros.append("A senha deve ter pelo menos 1 letra minúscula.")
    if not re.search(r"\d", password):
        erros.append("A senha deve ter pelo menos 1 número.")
    if not re.search(r"[@#$%!]", password):
        erros.append("A senha deve ter pelo menos 1 caractere especial (@, #, $, %, !).")

    return erros


# Bloco Remocao de acentos para comparacoes de texto
def remover_acentos(valor):
    return "".join(
        caractere
        for caractere in unicodedata.normalize("NFKD", valor)
        if not unicodedata.combining(caractere)
    )


# Bloco Normalizacao de texto para validacoes
def normalizar_texto(valor):
    valor = remover_acentos(valor or "").lower()
    return re.sub(r"[^a-z0-9]", "", valor)


# Bloco Normalizacao do codigo portuario digitado
def normalizar_codigo_porto(valor):
    return re.sub(r"[^A-Za-z0-9]", "", valor or "").upper()[:5]


# Bloco Geracao de avisos sobre senhas inseguras
def avisos_senha(senha, usuario, nome_completo, nascimento):
    avisos = []
    senha_normalizada = normalizar_texto(senha)
    usuario_normalizado = normalizar_texto(usuario)

    if usuario_normalizado and len(usuario_normalizado) >= 3 and usuario_normalizado in senha_normalizada:
        avisos.append("Não é seguro usar seu nome de usuário, tem certeza desta senha?")

    nome_normalizado = normalizar_texto(nome_completo)
    partes_nome = [
        normalizar_texto(parte)
        for parte in (nome_completo or "").split()
        if len(normalizar_texto(parte)) >= 3
    ]
    if nome_normalizado and len(nome_normalizado) >= 4 and nome_normalizado in senha_normalizada:
        avisos.append("Não é seguro usar seu nome completo, tem certeza desta senha?")
    elif any(parte in senha_normalizada for parte in partes_nome):
        avisos.append("Não é seguro usar seu nome completo, tem certeza desta senha?")

    nascimento_digitos = re.sub(r"\D", "", nascimento or "")
    combinacoes_data = {nascimento_digitos, nascimento_digitos[:4], nascimento_digitos[-4:]}
    combinacoes_data.discard("")
    senha_digitos = re.sub(r"\D", "", senha or "")
    if any(combinacao in senha_digitos for combinacao in combinacoes_data):
        avisos.append("Não é seguro usar sua data de aniversário, certeza desta senha?")

    if any(padrao in senha_normalizada for padrao in PADROES_BLOQUEADOS):
        avisos.append("Não é seguro usar sequências simples como 123456, abcdef ou qwerty.")

    return list(dict.fromkeys(avisos))


# Bloco Leitura dos dados enviados por formulario ou JSON
def get_payload():
    if request.is_json:
        return request.get_json() or {}
    return request.form


# Bloco Verificacao se a resposta deve ser JSON
def wants_json():
    return request.is_json or request.path.startswith("/api/")


# Bloco Formatacao da data de nascimento para exibicao
def formatar_data(valor):
    if not valor:
        return ""
    try:
        return date.fromisoformat(valor).strftime("%d/%m/%Y")
    except ValueError:
        return valor

# Bloco Cadastro e validacao de funcionario
def cadastro_funcionario_payload(data):
    nome = (data.get("nome_completo") or "").strip()
    nascimento = formatar_data((data.get("data_nascimento") or "").strip())
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()
    codigo_porto = normalizar_codigo_porto(data.get("codigo_porto"))

    if not all([nome, nascimento, username, password, codigo_porto]):
        return {"error": "Preencha todos os campos"}, 400

    erros_senha = validar_senha(password)
    if erros_senha:
        return {"error": erros_senha[0], "errors": erros_senha}, 400

    if not Porto.query.filter_by(codigo_portuario=codigo_porto).first():
        return {"error": "Código portuário não cadastrado"}, 400

    if User.query.filter_by(username=username).first():
        return {"error": "Usuário já existe"}, 400

    novo = User(
        nome_completo=nome,
        data_nascimento=nascimento,
        username=username,
        password=password,
        codigo_porto=codigo_porto,
    )

    try:
        db.session.add(novo)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return {"error": "Erro ao salvar usuário"}, 500

    return {"msg": "Funcionário cadastrado com sucesso!"}, 201


# Bloco Cadastro e validacao de porto e administrador
def cadastro_porto_payload(data):
    nome_porto = (data.get("nome_porto") or "").strip()
    nome_rio = (data.get("nome_rio") or "").strip()
    codigo_portuario = normalizar_codigo_porto(data.get("codigo_portuario"))
    cidade = (data.get("cidade") or "").strip()
    estado = (data.get("estado") or "").strip()
    latitude = (data.get("latitude") or "").strip()
    longitude = (data.get("longitude") or "").strip()
    ponto_quilometrico = (data.get("ponto_quilometrico") or "").strip()
    margem = (data.get("margem") or "").strip()
    tipo_porto = (data.get("tipo_porto") or "").strip()
    admin_nome = (data.get("admin_nome_completo") or "").strip()
    admin_nascimento = formatar_data((data.get("admin_data_nascimento") or "").strip())
    admin_username = (data.get("admin_username") or "").strip()
    admin_password = (data.get("admin_password") or "").strip()

    campos = [
        nome_porto,
        nome_rio,
        codigo_portuario,
        cidade,
        estado,
        latitude,
        longitude,
        ponto_quilometrico,
        margem,
        tipo_porto,
        admin_nome,
        admin_nascimento,
        admin_username,
        admin_password,
    ]
    if not all(campos):
        return {"error": "Preencha todos os campos do porto e do administrador"}, 400

    erros_senha = validar_senha(admin_password)
    if erros_senha:
        return {"error": erros_senha[0], "errors": erros_senha}, 400

    if Porto.query.filter_by(codigo_portuario=codigo_portuario).first():
        return {"error": "Código portuário já cadastrado"}, 400

    if User.query.filter_by(username=admin_username).first():
        return {"error": "Usuário do administrador já existe"}, 400

    novo_admin = User(
        nome_completo=admin_nome,
        data_nascimento=admin_nascimento,
        username=admin_username,
        password=admin_password,
        codigo_porto=codigo_portuario,
    )

    try:
        db.session.add(novo_admin)
        db.session.flush()
        novo_porto = Porto(
            nome_porto=nome_porto,
            nome_rio=nome_rio,
            codigo_portuario=codigo_portuario,
            cidade=cidade,
            estado=estado,
            latitude=latitude,
            longitude=longitude,
            ponto_quilometrico=ponto_quilometrico,
            margem=margem,
            tipo_porto=tipo_porto,
            administrador_user_id=novo_admin.id,
            administrador_username=admin_username,
        )
        db.session.add(novo_porto)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return {"error": "Erro ao salvar porto"}, 500

    return {"msg": "Porto cadastrado com sucesso!"}, 201


# Bloco Protecao de paginas que exigem login
def login_required():
    if not session.get("logado"):
        flash("Acesso negado. Faça login para continuar.", "error")
        return redirect(url_for("login"))
    return None


# Bloco Verificacao se o usuario logado e administrador do porto
def usuario_e_administrador_portuario():
    username = session.get("usuario")
    codigo_porto = session.get("porto")
    if not username or not codigo_porto:
        return False
    return Porto.query.filter_by(
        codigo_portuario=codigo_porto,
        administrador_username=username,
    ).first() is not None


# Bloco Conversao do tipo de agendamento em classe visual do calendario
def tipo_para_classe(tipo_agendamento):
    tipo = normalizar_texto(tipo_agendamento)
    mapa = {
        "atracacao": "atracacao",
        "saida": "saida",
        "retirada": "saida",
        "carga": "carga",
        "embarque": "embarque",
        "inspecao": "inspecao",
        "manutencao": "manutencao",
    }
    return mapa.get(tipo, "carga")


# Bloco Conversao do tipo de carga em classe visual do calendario
def carga_para_classe(tipo_carga):
    tipo = normalizar_texto(tipo_carga)
    mapa = {
        "cargaconteinerizada": "conteinerizada",
        "conteinerizada": "conteinerizada",
        "conteineres": "conteinerizada",
        "containers": "conteinerizada",
        "cargaagranel": "granel",
        "granel": "granel",
        "granelsolido": "granel",
        "granelliquido": "granel",
        "gases": "granel",
        "cargageral": "geral",
        "breakbulk": "geral",
        "cargarolante": "rolante",
        "ro-ro": "rolante",
        "roro": "rolante",
        "cargafrigorifica": "frigorifica",
        "cargafrigorfica": "frigorifica",
        "frigorifica": "frigorifica",
        "frigorfica": "frigorifica",
        "reefer": "frigorifica",
        "cargaviva": "viva",
        "viva": "viva",
    }
    return mapa.get(tipo, "geral")


# Bloco Formatacao de datas operacionais opcionais
def formatar_data_hora(valor):
    if not valor:
        return ""
    return valor.strftime("%d/%m/%Y às %H:%M")


# Bloco Definicao do fluxo operacional conforme o tipo de agendamento
def fluxo_por_tipo_agendamento(tipo_agendamento):
    tipo = normalizar_texto(tipo_agendamento)
    if tipo in ["saida", "retirada", "embarque"]:
        return "Levada"
    if tipo in ["atracacao", "carga"]:
        return "Trazida"
    return "Operacional"


# Bloco Calculo do status automatico com base na previsao
def status_por_previsao(previsao):
    agora = datetime.now()
    if previsao < agora:
        return "Atrasado"
    if previsao.date() == agora.date():
        return "Previsto para hoje"
    return "Agendado"


# Bloco Transformacao de agendamento do banco para dados exibidos na tela
def serializar_agendamento(agendamento):
    labels = {
        "Atracacao": "Atracação",
        "Saida": "Saída",
        "Inspecao": "Inspeção",
        "Manutencao": "Manutenção",
    }
    tipo_label = labels.get(agendamento.tipo_agendamento, agendamento.tipo_agendamento)
    return {
        "id": agendamento.id,
        "texto": tipo_label,
        "tipo": tipo_para_classe(agendamento.tipo_agendamento),
        "tipo_agendamento": tipo_label,
        "tipo_fluxo": agendamento.tipo_fluxo,
        "tipo_carga": agendamento.tipo_carga,
        "status": agendamento.status,
        "previsao": agendamento.previsao.strftime("%d/%m/%Y às %H:%M"),
        "bandeira": agendamento.bandeira,
        "peso_bruto": agendamento.peso_bruto,
        "observacao": agendamento.observacao,
        "dimensoes": agendamento.dimensoes,
    }


# Bloco Transformacao atualizada de agendamento para calendario por tipo de carga
def serializar_agendamento(agendamento):
    tipo_classe = carga_para_classe(agendamento.tipo_carga)
    legenda = CALENDARIO_CORES.get(tipo_classe, CALENDARIO_CORES["geral"])
    eta = agendamento.eta or agendamento.previsao
    nome_embarcacao = agendamento.nome_embarcacao or "Embarcação não informada"
    embarcacao_informada = bool(agendamento.nome_embarcacao)
    return {
        "id": agendamento.id,
        "texto": nome_embarcacao,
        "embarcacao_informada": embarcacao_informada,
        "tipo": tipo_classe,
        "cor_label": legenda["label"],
        "navio_ideal": legenda["navio"],
        "tipo_agendamento": agendamento.tipo_agendamento,
        "tipo_fluxo": agendamento.tipo_fluxo,
        "tipo_carga": agendamento.tipo_carga,
        "status": agendamento.status,
        "previsao": formatar_data_hora(agendamento.previsao),
        "eta": formatar_data_hora(eta),
        "etb": formatar_data_hora(agendamento.etb),
        "ets": formatar_data_hora(agendamento.ets),
        "bandeira": agendamento.bandeira,
        "peso_bruto": agendamento.peso_bruto,
        "observacao": agendamento.observacao,
        "dimensoes": agendamento.dimensoes,
        "tipo_navio": agendamento.tipo_navio,
        "fcl_lcl": agendamento.fcl_lcl,
        "temperatura": agendamento.temperatura,
        "capacidade_navio": agendamento.capacidade_navio,
        "plano_carga": agendamento.plano_carga,
        "nome_embarcacao": agendamento.nome_embarcacao,
        "numero_viagem": agendamento.numero_viagem,
        "armador": agendamento.armador,
        "calado": agendamento.calado,
        "gate_cutoff": formatar_data_hora(agendamento.gate_cutoff),
        "cargo_doc_cutoff": formatar_data_hora(agendamento.cargo_doc_cutoff),
        "portos_escala": agendamento.portos_escala,
    }


# Bloco Carregamento dos eventos do calendario por mes e ano
def carregar_eventos_calendario(ano, mes):
    inicio = datetime(ano, mes, 1)
    fim = datetime(ano, mes, monthrange(ano, mes)[1], 23, 59, 59)
    eventos = {}
    agendamentos = (
        Agendamento.query.filter(
            Agendamento.codigo_porto == session.get("porto"),
            Agendamento.previsao >= inicio,
            Agendamento.previsao <= fim,
        )
        .order_by(Agendamento.previsao.asc())
        .all()
    )
    for agendamento in agendamentos:
        eventos.setdefault(agendamento.previsao.day, []).append(serializar_agendamento(agendamento))
    return eventos


# Bloco Criacao de um novo agendamento operacional
def criar_agendamento(data):
    campos = [
        "tipo_agendamento",
        "tipo_carga",
        "data_previsao",
        "hora_previsao",
        "bandeira",
        "peso_bruto",
        "observacao",
        "dimensoes",
    ]
    valores = {campo: (data.get(campo) or "").strip() for campo in campos}
    if not all(valores.values()):
        return "Preencha todos os campos do agendamento."

    try:
        previsao = datetime.fromisoformat(f"{valores['data_previsao']}T{valores['hora_previsao']}")
    except ValueError:
        return "Data e horário da previsão inválidos."

    tipo_agendamento = valores["tipo_agendamento"]
    agendamento = Agendamento(
        codigo_porto=session.get("porto"),
        tipo_agendamento=tipo_agendamento,
        tipo_fluxo=fluxo_por_tipo_agendamento(tipo_agendamento),
        tipo_carga=valores["tipo_carga"],
        status=status_por_previsao(previsao),
        previsao=previsao,
        bandeira=valores["bandeira"],
        peso_bruto=valores["peso_bruto"],
        observacao=valores["observacao"],
        dimensoes=valores["dimensoes"],
        criado_por=session.get("usuario"),
    )
    db.session.add(agendamento)
    db.session.commit()
    return None


# Bloco Conversao de campos datetime-local do formulario
def parse_data_operacional(valor, campo):
    try:
        return datetime.fromisoformat(valor)
    except ValueError:
        raise ValueError(f"{campo} inválido.")


# Bloco Criacao atualizada de agendamento com dados logisticos completos
def criar_agendamento(data):
    campos_obrigatorios = [
        "tipo_carga",
        "tipo_navio",
        "fcl_lcl",
        "capacidade_navio",
        "plano_carga",
        "eta",
        "etb",
        "ets",
        "nome_embarcacao",
        "numero_viagem",
        "armador",
        "calado",
        "gate_cutoff",
        "cargo_doc_cutoff",
        "bandeira",
        "peso_bruto",
        "dimensoes",
        "observacao",
    ]
    valores = {campo: (data.get(campo) or "").strip() for campo in campos_obrigatorios}
    temperatura = (data.get("temperatura") or "").strip()
    portos_escala = (data.get("portos_escala") or "").strip()

    if not all(valores.values()):
        return "Preencha todos os campos obrigatórios do agendamento."
    if carga_para_classe(valores["tipo_carga"]) == "frigorifica" and not temperatura:
        return "Informe a temperatura exigida para carga frigorifica."

    try:
        eta = parse_data_operacional(valores["eta"], "ETA")
        etb = parse_data_operacional(valores["etb"], "ETB")
        ets = parse_data_operacional(valores["ets"], "ETS")
        gate_cutoff = parse_data_operacional(valores["gate_cutoff"], "Gate Cut-off")
        cargo_doc_cutoff = parse_data_operacional(valores["cargo_doc_cutoff"], "Cargo/Doc Cut-off")
    except ValueError as error:
        return str(error)

    if not eta <= etb <= ets:
        return "Use a ordem correta dos horários: ETA deve vir antes de ETB, e ETB antes de ETS."

    tipo_agendamento = "Operação de carga"
    agendamento = Agendamento(
        codigo_porto=session.get("porto"),
        tipo_agendamento=tipo_agendamento,
        tipo_fluxo="Operacional",
        tipo_carga=valores["tipo_carga"],
        status=status_por_previsao(eta),
        previsao=eta,
        bandeira=valores["bandeira"],
        peso_bruto=valores["peso_bruto"],
        observacao=valores["observacao"],
        dimensoes=valores["dimensoes"],
        tipo_navio=valores["tipo_navio"],
        fcl_lcl=valores["fcl_lcl"],
        temperatura=temperatura,
        capacidade_navio=valores["capacidade_navio"],
        plano_carga=valores["plano_carga"],
        eta=eta,
        etb=etb,
        ets=ets,
        nome_embarcacao=valores["nome_embarcacao"],
        numero_viagem=valores["numero_viagem"],
        armador=valores["armador"],
        calado=valores["calado"],
        gate_cutoff=gate_cutoff,
        cargo_doc_cutoff=cargo_doc_cutoff,
        portos_escala=portos_escala,
        criado_por=session.get("usuario"),
    )
    db.session.add(agendamento)
    db.session.commit()
    return None


# Bloco Calculo do risco de seca com base na chuva prevista
def calcular_risco_seca(total_chuva_7d):
    if total_chuva_7d <= 5:
        return {
            "nivel": "Alto",
            "classe": "alta",
            "mensagem": "Pouca chuva prevista. Risco maior de restrição operacional por seca.",
        }
    if total_chuva_7d <= 15:
        return {
            "nivel": "Moderado",
            "classe": "moderada",
            "mensagem": "Chuva prevista abaixo do ideal. Acompanhe calado e janelas de atracação.",
        }
    return {
        "nivel": "Baixo",
        "classe": "baixa",
        "mensagem": "Previsão de chuva reduz o risco imediato de seca operacional.",
    }


# Bloco Calculo do alerta de chuva intensa nas proximas 24 horas
def calcular_alerta_chuva(chuva_24h):
    if chuva_24h >= 50:
        return {
            "nivel": "Critico",
            "classe": "critico",
            "mensagem": "Chuvas muito fortes previstas para as proximas 24h.",
        }
    if chuva_24h >= 30:
        return {
            "nivel": "Risco",
            "classe": "risco",
            "mensagem": "Chuvas fortes previstas para as proximas 24h.",
        }
    if chuva_24h >= 10:
        return {
            "nivel": "Atencao",
            "classe": "atencao",
            "mensagem": "Chuva moderada prevista. Acompanhe patio, amarracoes e cargas sensiveis.",
        }
    return {
        "nivel": "Normal",
        "classe": "normal",
        "mensagem": "Sem indicio de chuva intensa nas proximas 24h.",
    }


def classe_alerta_geral(chuva_classe, seca_classe):
    prioridades = {
        "critico": 4,
        "alta": 4,
        "risco": 3,
        "moderada": 2,
        "atencao": 2,
        "baixa": 1,
        "normal": 1,
        "indisponivel": 2,
    }
    classe = max([chuva_classe, seca_classe], key=lambda item: prioridades.get(item, 0))
    return {
        "critico": "Critico",
        "alta": "Critico",
        "risco": "Risco",
        "moderada": "Atencao",
        "atencao": "Atencao",
        "baixa": "Normal",
        "normal": "Normal",
        "indisponivel": "Atencao",
    }.get(classe, "Atencao")


# Bloco Consulta externa da previsao de chuva para o porto
def consultar_risco_seca(porto):
    params = urlencode(
        {
            "latitude": porto["lat"],
            "longitude": porto["lon"],
            "hourly": "precipitation",
            "daily": "precipitation_sum",
            "forecast_days": 7,
            "timezone": "America/Manaus",
        }
    )
    url = f"https://api.open-meteo.com/v1/forecast?{params}"
    with urlopen(url, timeout=8) as response:
        data = response.read().decode("utf-8")

    import json

    payload = json.loads(data)
    chuva_diaria = payload.get("daily", {}).get("precipitation_sum", [])
    chuva_horaria = payload.get("hourly", {}).get("precipitation", [])
    chuva_24h = round(sum(Number for Number in chuva_horaria[:24] if Number is not None), 1)
    total_chuva = round(sum(chuva_diaria), 1)
    risco = calcular_risco_seca(total_chuva)
    chuva = calcular_alerta_chuva(chuva_24h)
    alertas_ativos = sum(
        [
            risco["classe"] in ["moderada", "alta"],
            chuva["classe"] in ["risco", "critico"],
        ]
    )
    return {
        "porto": porto["nome"],
        "codigo": porto["codigo"],
        "hidrovia": porto["hidrovia"],
        "chuva_7d_mm": total_chuva,
        "chuva_24h_mm": chuva_24h,
        "nivel": risco["nivel"],
        "classe": risco["classe"],
        "mensagem": risco["mensagem"],
        "chuva_nivel": chuva["nivel"],
        "chuva_classe": chuva["classe"],
        "chuva_mensagem": chuva["mensagem"],
        "alertas_ativos": alertas_ativos,
        "alerta_geral": classe_alerta_geral(chuva["classe"], risco["classe"]),
        "nivel_rio": {
            "valor": "6,4 m",
            "tendencia": "Queda",
            "variacao": "-15%",
            "mensagem": "Estimativa operacional visual. Integracao com regua fluviometrica real ainda nao configurada.",
            "fonte": "Estimativa local do prototipo",
        },
        "fonte": "Open-Meteo Forecast API",
    }


# Bloco Injecao dos itens de layout em todas as paginas
@app.context_processor
def inject_layout():
    return {"nav_items": NAV_ITEMS}


# Bloco Rota inicial que redireciona conforme login
@app.route("/")
def index():
    if session.get("logado"):
        return redirect(url_for("home"))
    return redirect(url_for("login"))


# Bloco API simples para verificar se o backend esta rodando
@app.route("/api/status")
def api_status():
    return {"msg": "API rodando"}


# Bloco API de risco de seca usado pela Home
@app.route("/api/seca")
def api_seca():
    try:
        return jsonify(consultar_risco_seca(NOSSO_PORTO))
    except (URLError, TimeoutError, ValueError, OSError):
        return jsonify(
            {
                "porto": NOSSO_PORTO["nome"],
                "codigo": NOSSO_PORTO["codigo"],
                "hidrovia": NOSSO_PORTO["hidrovia"],
                "nivel": "Indisponível",
                "classe": "indisponivel",
                "chuva_7d_mm": None,
                "mensagem": "Não foi possível consultar a previsão real de chuva agora.",
                "fonte": "Open-Meteo Forecast API",
            }
        ), 503


# Bloco Login de usuario com validacao de porto e sessao
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    data = get_payload()
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()
    codigo_porto = normalizar_codigo_porto(data.get("codigo_porto"))
    user = User.query.filter_by(username=username).first()

    if not all([username, password, codigo_porto]):
        payload, status = {"error": "Preencha todos os campos"}, 400
    elif not user:
        payload, status = {"error": "Usuário não cadastrado"}, 404
    elif user.codigo_porto != codigo_porto:
        payload, status = {"error": "Código Portuário incorreto"}, 401
    elif user.password != password:
        payload, status = {"error": "Senha incorreta"}, 401
    else:
        session.permanent = data.get("remember") in ["on", "true", True, "1", 1]
        session["logado"] = True
        session["usuario"] = username
        session["porto"] = codigo_porto
        payload, status = {"msg": "Login realizado com sucesso!"}, 200

    if wants_json():
        return jsonify(payload), status
    if status == 200:
        return redirect(url_for("home"))
    flash(payload["error"], "error")
    return render_template("login.html", form=data), status


# Bloco Logout e limpeza da sessao
@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


# Bloco Tela de cadastro de funcionario ou porto
@app.route("/cadastro", methods=["GET"])
def cadastro():
    tipo = request.args.get("tipo", "Funcionario")
    if tipo not in ["Funcionario", "Porto"]:
        tipo = "Funcionario"
    return render_template("cadastro.html", tipo=tipo)


# Bloco Rota de envio do cadastro de funcionario
@app.route("/signup_funcionario", methods=["POST"])
def signup_funcionario():
    data = get_payload()
    payload, status = cadastro_funcionario_payload(data)

    if wants_json():
        return jsonify(payload), status
    if status == 201:
        flash(payload["msg"], "success")
        return redirect(url_for("login"))
    return render_template(
        "cadastro.html",
        tipo="Funcionario",
        form=data,
        senha_avisos=avisos_senha(
            data.get("password"),
            data.get("username"),
            data.get("nome_completo"),
            data.get("data_nascimento"),
        ),
        error=payload["error"],
    ), status


# Bloco Rota de envio do cadastro de porto
@app.route("/signup_porto", methods=["POST"])
def signup_porto():
    data = get_payload()
    payload, status = cadastro_porto_payload(data)

    if wants_json():
        return jsonify(payload), status
    if status == 201:
        flash(payload["msg"], "success")
        return redirect(url_for("login"))
    return render_template(
        "cadastro.html",
        tipo="Porto",
        form=data,
        senha_avisos=avisos_senha(
            data.get("admin_password"),
            data.get("admin_username"),
            data.get("admin_nome_completo"),
            data.get("admin_data_nascimento"),
        ),
        error=payload["error"],
    ), status


# Bloco Home com resumo operacional do porto
@app.route("/home")
def home():
    blocked = login_required()
    if blocked:
        return blocked
    return render_template(
        "home.html",
        nosso_porto=NOSSO_PORTO,
        fluxos=FLUXOS_PORTUARIOS,
        total_saidas=sum(1 for fluxo in FLUXOS_PORTUARIOS if fluxo["tipo"] == "saida"),
        total_entradas=sum(1 for fluxo in FLUXOS_PORTUARIOS if fluxo["tipo"] == "entrada"),
        total_essenciais=sum(1 for fluxo in FLUXOS_PORTUARIOS if fluxo["prioridade"] == "Essencial"),
    )


# Bloco Compatibilidade para redirecionar dashboard para Home
@app.route("/dashboard")
def dashboard_redirect():
    return redirect(url_for("home"))


# Bloco Acesso ao chat em tempo real pelo menu do Flask
@app.route("/chat")
def chat_live():
    blocked = login_required()
    if blocked:
        return blocked
    params = urlencode(
        {
            "user": session.get("usuario") or "Funcionario",
            "porto": session.get("porto") or NOSSO_PORTO["codigo"],
            "room": session.get("porto") or "geral",
        }
    )
    return redirect(f"http://127.0.0.1:8001/chat?{params}")


# Bloco Calendario operacional mensal
@app.route("/calendario")
def calendario():
    blocked = login_required()
    if blocked:
        return blocked
    hoje = date.today()
    ano = request.args.get("ano", default=hoje.year, type=int)
    mes = request.args.get("mes", default=hoje.month, type=int)
    if not 1 <= mes <= 12:
        mes = hoje.month
    primeiro_dia_semana, dias_no_mes = monthrange(ano, mes)
    espacos_inicio = (primeiro_dia_semana + 1) % 7
    mes_anterior = 12 if mes == 1 else mes - 1
    ano_anterior = ano - 1 if mes == 1 else ano
    proximo_mes = 1 if mes == 12 else mes + 1
    proximo_ano = ano + 1 if mes == 12 else ano
    return render_template(
        "calendario.html",
        ano=ano,
        mes=mes,
        mes_nome=list(MESES.keys())[mes - 1],
        dias_no_mes=dias_no_mes,
        espacos_inicio=espacos_inicio,
        hoje=hoje,
        mes_anterior=mes_anterior,
        ano_anterior=ano_anterior,
        proximo_mes=proximo_mes,
        proximo_ano=proximo_ano,
        eventos=carregar_eventos_calendario(ano, mes),
        legenda=CALENDARIO_CORES,
        is_admin=usuario_e_administrador_portuario(),
    )


# Bloco Cadastro de novo agendamento pelo administrador portuario
@app.route("/agendamentos", methods=["POST"])
def novo_agendamento():
    blocked = login_required()
    if blocked:
        return blocked
    if not usuario_e_administrador_portuario():
        abort(403)

    erro = criar_agendamento(request.form)
    if erro:
        flash(erro, "error")
    else:
        flash("Agendamento criado com sucesso.", "success")

    try:
        previsao = datetime.fromisoformat(request.form.get("eta") or "")
        return redirect(url_for("calendario", ano=previsao.year, mes=previsao.month))
    except ValueError:
        return redirect(url_for("calendario"))


# Bloco Execucao local do servidor Flask
if __name__ == "__main__":
    app.run(debug=True)
