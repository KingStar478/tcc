# Bloco Importacao para gerar identificadores unicos
from uuid import uuid4

# Bloco Importacao do SQLAlchemy usado pelo Flask
from flask_sqlalchemy import SQLAlchemy

# Bloco Instancia principal do banco de dados
db = SQLAlchemy()


# Bloco Geracao de ID unico para registros do sistema
def get_uuid():
    return uuid4().hex


# Bloco Modelo de usuarios e funcionarios do porto
class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.String(32), primary_key=True, default=get_uuid)
    nome_completo = db.Column(db.String(200), nullable=False)
    data_nascimento = db.Column(db.String(20), nullable=False)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.Text, nullable=False)
    codigo_porto = db.Column(db.String(50), nullable=False)


# Bloco Modelo de portos cadastrados no sistema
class Porto(db.Model):
    __tablename__ = "portos"

    id = db.Column(db.String(32), primary_key=True, default=get_uuid)
    nome_porto = db.Column(db.String(200), nullable=False)
    nome_rio = db.Column(db.String(200), nullable=False)
    codigo_portuario = db.Column(db.String(20), unique=True, nullable=False)
    cidade = db.Column(db.String(120), nullable=False)
    estado = db.Column(db.String(120), nullable=False)
    latitude = db.Column(db.String(50), nullable=False)
    longitude = db.Column(db.String(50), nullable=False)
    ponto_quilometrico = db.Column(db.String(50), nullable=False)
    margem = db.Column(db.String(30), nullable=False)
    tipo_porto = db.Column(db.String(50), nullable=False)
    administrador_user_id = db.Column(db.String(32), db.ForeignKey("users.id"), nullable=False)
    administrador_username = db.Column(db.String(100), nullable=False)


# Bloco Modelo de agendamentos operacionais do calendario
class Agendamento(db.Model):
    __tablename__ = "agendamentos"

    id = db.Column(db.String(32), primary_key=True, default=get_uuid)
    codigo_porto = db.Column(db.String(20), nullable=False)
    tipo_agendamento = db.Column(db.String(50), nullable=False)
    tipo_fluxo = db.Column(db.String(20), nullable=False)
    tipo_carga = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(80), nullable=False)
    previsao = db.Column(db.DateTime, nullable=False)
    bandeira = db.Column(db.String(80), nullable=False)
    peso_bruto = db.Column(db.String(80), nullable=False)
    observacao = db.Column(db.Text, nullable=False)
    dimensoes = db.Column(db.String(120), nullable=False)
    tipo_navio = db.Column(db.String(120), nullable=True)
    fcl_lcl = db.Column(db.String(20), nullable=True)
    temperatura = db.Column(db.String(80), nullable=True)
    capacidade_navio = db.Column(db.String(120), nullable=True)
    plano_carga = db.Column(db.Text, nullable=True)
    eta = db.Column(db.DateTime, nullable=True)
    etb = db.Column(db.DateTime, nullable=True)
    ets = db.Column(db.DateTime, nullable=True)
    nome_embarcacao = db.Column(db.String(160), nullable=True)
    numero_viagem = db.Column(db.String(80), nullable=True)
    armador = db.Column(db.String(160), nullable=True)
    calado = db.Column(db.String(80), nullable=True)
    gate_cutoff = db.Column(db.DateTime, nullable=True)
    cargo_doc_cutoff = db.Column(db.DateTime, nullable=True)
    portos_escala = db.Column(db.Text, nullable=True)
    criado_por = db.Column(db.String(100), nullable=False)
