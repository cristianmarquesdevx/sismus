#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
SISMUS ENTERPRISE – Versão Aprimorada
Autor: Cristian Marques
Arquitetura: Flask + SQLAlchemy (SQLite/PostgreSQL) + Marshmallow
Frontend: SPA em HTML/CSS/JS com API REST
"""

import os
import json
import uuid
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, request, jsonify, render_template_string, g, abort
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from marshmallow import Schema, fields, validate, ValidationError, post_load
from werkzeug.security import generate_password_hash, check_password_hash
import jwt
import sqlalchemy as sa
from sqlalchemy.sql import func
from sqlalchemy.orm import validates

# ====================================================================
# CONFIGURAÇÃO
# ====================================================================

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///sismus.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
app.config['JWT_SECRET'] = os.getenv('JWT_SECRET', 'jwt-secret-key')
app.config['JWT_EXPIRATION'] = 3600  # 1 hora

CORS(app, origins=os.getenv('CORS_ORIGINS', '*').split(','))

db = SQLAlchemy(app)
migrate = Migrate(app, db)

# ====================================================================
# MODELOS
# ====================================================================

class Paciente(db.Model):
    __tablename__ = 'pacientes'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    nome_completo = db.Column(db.String(200), nullable=False)
    cpf = db.Column(db.String(14), unique=True, nullable=False, index=True)
    rg = db.Column(db.String(20))
    cns = db.Column(db.String(20), unique=True, index=True)
    data_nascimento = db.Column(db.Date, nullable=False)
    sexo = db.Column(db.String(10), nullable=False)
    raca = db.Column(db.String(20))
    estado_civil = db.Column(db.String(20))
    endereco = db.Column(db.String(300))
    cep = db.Column(db.String(10))
    cidade = db.Column(db.String(100))
    uf = db.Column(db.String(2))
    telefone = db.Column(db.String(20))
    whatsapp = db.Column(db.String(20))
    email = db.Column(db.String(100))
    foto_url = db.Column(db.String(255))
    responsavel_legal = db.Column(db.String(200))
    dados_socioeconomicos = db.Column(db.JSON)
    ativo = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, server_default=func.now())
    updated_at = db.Column(db.DateTime, server_default=func.now(), onupdate=func.now())
    deleted_at = db.Column(db.DateTime, nullable=True)

    # Relacionamentos
    consultas = db.relationship('Consulta', backref='paciente', lazy=True)
    prontuarios = db.relationship('Prontuario', backref='paciente', lazy=True)
    logs = db.relationship('Auditoria', backref='paciente', lazy=True)

    def __repr__(self):
        return f'<Paciente {self.nome_completo}>'

class Consulta(db.Model):
    __tablename__ = 'consultas'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    paciente_id = db.Column(db.String(36), db.ForeignKey('pacientes.id'), nullable=False)
    medico = db.Column(db.String(100), nullable=False)
    especialidade = db.Column(db.String(100))
    data_hora = db.Column(db.DateTime, nullable=False, index=True)
    duracao = db.Column(db.Integer, default=30)
    status = db.Column(db.String(20), default='AGENDADA')  # AGENDADA, CONFIRMADA, REALIZADA, CANCELADA
    observacoes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, server_default=func.now())
    updated_at = db.Column(db.DateTime, server_default=func.now(), onupdate=func.now())

class Prontuario(db.Model):
    __tablename__ = 'prontuarios'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    paciente_id = db.Column(db.String(36), db.ForeignKey('pacientes.id'), nullable=False)
    data_hora = db.Column(db.DateTime, server_default=func.now())
    subjetivo = db.Column(db.Text)
    objetivo = db.Column(db.Text)
    avaliacao = db.Column(db.Text)
    plano = db.Column(db.Text)
    cid10 = db.Column(db.String(10))
    cid11 = db.Column(db.String(20))
    anexos = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, server_default=func.now())
    updated_at = db.Column(db.DateTime, server_default=func.now(), onupdate=func.now())

class Medicamento(db.Model):
    __tablename__ = 'medicamentos'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    nome = db.Column(db.String(200), nullable=False)
    principio_ativo = db.Column(db.String(200))
    concentracao = db.Column(db.String(50))
    forma_farmaceutica = db.Column(db.String(50))
    fabricante = db.Column(db.String(100))
    codigo_anvisa = db.Column(db.String(20))
    controlado = db.Column(db.Boolean, default=False)
    estoque = db.Column(db.Float, default=0)
    lote = db.Column(db.String(50))
    validade = db.Column(db.Date)
    fornecedor = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, server_default=func.now())
    updated_at = db.Column(db.DateTime, server_default=func.now(), onupdate=func.now())

class Auditoria(db.Model):
    __tablename__ = 'auditoria'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    paciente_id = db.Column(db.String(36), db.ForeignKey('pacientes.id'), nullable=False)
    usuario = db.Column(db.String(100), nullable=False)
    acao = db.Column(db.String(50), nullable=False)  # CREATE, UPDATE, DELETE, VIEW
    dados_anteriores = db.Column(db.JSON)
    dados_novos = db.Column(db.JSON)
    ip = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    created_at = db.Column(db.DateTime, server_default=func.now())

# ====================================================================
# ESQUEMAS (Marshmallow)
# ====================================================================

class PacienteSchema(Schema):
    id = fields.UUID(dump_only=True)
    nome_completo = fields.Str(required=True, validate=validate.Length(min=1, max=200))
    cpf = fields.Str(required=True, validate=validate.Length(min=11, max=14))
    rg = fields.Str(allow_none=True, max_length=20)
    cns = fields.Str(allow_none=True, max_length=20)
    data_nascimento = fields.Date(required=True)
    sexo = fields.Str(required=True, validate=validate.OneOf(['MASCULINO', 'FEMININO', 'OUTRO']))
    raca = fields.Str(allow_none=True, validate=validate.OneOf(['BRANCA', 'PRETA', 'PARDA', 'AMARELA', 'INDIGENA']))
    estado_civil = fields.Str(allow_none=True, validate=validate.OneOf(['SOLTEIRO', 'CASADO', 'DIVORCIADO', 'VIUVO', 'UNIAO_ESTAVEL']))
    endereco = fields.Str(allow_none=True, max_length=300)
    cep = fields.Str(allow_none=True, max_length=10)
    cidade = fields.Str(allow_none=True, max_length=100)
    uf = fields.Str(allow_none=True, validate=validate.Length(min=2, max=2))
    telefone = fields.Str(allow_none=True, max_length=20)
    whatsapp = fields.Str(allow_none=True, max_length=20)
    email = fields.Email(allow_none=True)
    foto_url = fields.Url(allow_none=True)
    responsavel_legal = fields.Str(allow_none=True, max_length=200)
    dados_socioeconomicos = fields.Dict(allow_none=True)
    ativo = fields.Boolean(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

    @validates('cpf')
    def validate_cpf(self, value):
        # Remove pontos e traços
        cpf = value.replace('.', '').replace('-', '')
        if len(cpf) != 11 or not cpf.isdigit():
            raise ValidationError('CPF deve ter 11 dígitos')
        # Validar dígitos verificadores (simples)
        return cpf

    @post_load
    def make_paciente(self, data, **kwargs):
        return Paciente(**data)

class ConsultaSchema(Schema):
    id = fields.UUID(dump_only=True)
    paciente_id = fields.UUID(required=True)
    medico = fields.Str(required=True, max_length=100)
    especialidade = fields.Str(allow_none=True, max_length=100)
    data_hora = fields.DateTime(required=True)
    duracao = fields.Integer(allow_none=True)
    status = fields.Str(allow_none=True, validate=validate.OneOf(['AGENDADA', 'CONFIRMADA', 'REALIZADA', 'CANCELADA']))
    observacoes = fields.Str(allow_none=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

class ProntuarioSchema(Schema):
    id = fields.UUID(dump_only=True)
    paciente_id = fields.UUID(required=True)
    data_hora = fields.DateTime(dump_only=True)
    subjetivo = fields.Str(allow_none=True)
    objetivo = fields.Str(allow_none=True)
    avaliacao = fields.Str(allow_none=True)
    plano = fields.Str(allow_none=True)
    cid10 = fields.Str(allow_none=True, max_length=10)
    cid11 = fields.Str(allow_none=True, max_length=20)
    anexos = fields.Dict(allow_none=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

class MedicamentoSchema(Schema):
    id = fields.UUID(dump_only=True)
    nome = fields.Str(required=True, max_length=200)
    principio_ativo = fields.Str(allow_none=True, max_length=200)
    concentracao = fields.Str(allow_none=True, max_length=50)
    forma_farmaceutica = fields.Str(allow_none=True, max_length=50)
    fabricante = fields.Str(allow_none=True, max_length=100)
    codigo_anvisa = fields.Str(allow_none=True, max_length=20)
    controlado = fields.Boolean(allow_none=True)
    estoque = fields.Float(allow_none=True)
    lote = fields.Str(allow_none=True, max_length=50)
    validade = fields.Date(allow_none=True)
    fornecedor = fields.Str(allow_none=True, max_length=100)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

# ====================================================================
# REPOSITÓRIOS
# ====================================================================

class PacienteRepository:
    @staticmethod
    def get_all(page=1, per_page=10, search='', sexo=None, ativo=True):
        query = Paciente.query.filter_by(ativo=ativo)
        if search:
            search_term = f'%{search}%'
            query = query.filter(
                db.or_(
                    Paciente.nome_completo.ilike(search_term),
                    Paciente.cpf.ilike(search_term),
                    Paciente.cns.ilike(search_term)
                )
            )
        if sexo:
            query = query.filter_by(sexo=sexo)
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        return {
            'items': pagination.items,
            'total': pagination.total,
            'page': pagination.page,
            'per_page': pagination.per_page
        }

    @staticmethod
    def get_by_id(paciente_id):
        return Paciente.query.get(paciente_id)

    @staticmethod
    def get_by_cpf(cpf):
        return Paciente.query.filter_by(cpf=cpf).first()

    @staticmethod
    def get_by_cns(cns):
        return Paciente.query.filter_by(cns=cns).first()

    @staticmethod
    def create(data):
        paciente = Paciente(**data)
        db.session.add(paciente)
        db.session.commit()
        return paciente

    @staticmethod
    def update(paciente, data):
        for key, value in data.items():
            setattr(paciente, key, value)
        db.session.commit()
        return paciente

    @staticmethod
    def soft_delete(paciente):
        paciente.ativo = False
        paciente.deleted_at = datetime.utcnow()
        db.session.commit()
        return paciente

class ConsultaRepository:
    @staticmethod
    def get_all(paciente_id=None, page=1, per_page=10):
        query = Consulta.query
        if paciente_id:
            query = query.filter_by(paciente_id=paciente_id)
        pagination = query.order_by(Consulta.data_hora.desc()).paginate(page=page, per_page=per_page, error_out=False)
        return {
            'items': pagination.items,
            'total': pagination.total,
            'page': pagination.page,
            'per_page': pagination.per_page
        }

    @staticmethod
    def get_by_id(consulta_id):
        return Consulta.query.get(consulta_id)

    @staticmethod
    def create(data):
        consulta = Consulta(**data)
        db.session.add(consulta)
        db.session.commit()
        return consulta

    @staticmethod
    def update(consulta, data):
        for key, value in data.items():
            setattr(consulta, key, value)
        db.session.commit()
        return consulta

    @staticmethod
    def delete(consulta):
        db.session.delete(consulta)
        db.session.commit()

class ProntuarioRepository:
    @staticmethod
    def get_all(paciente_id=None, page=1, per_page=10):
        query = Prontuario.query
        if paciente_id:
            query = query.filter_by(paciente_id=paciente_id)
        pagination = query.order_by(Prontuario.data_hora.desc()).paginate(page=page, per_page=per_page, error_out=False)
        return {
            'items': pagination.items,
            'total': pagination.total,
            'page': pagination.page,
            'per_page': pagination.per_page
        }

    @staticmethod
    def get_by_id(prontuario_id):
        return Prontuario.query.get(prontuario_id)

    @staticmethod
    def create(data):
        prontuario = Prontuario(**data)
        db.session.add(prontuario)
        db.session.commit()
        return prontuario

    @staticmethod
    def update(prontuario, data):
        for key, value in data.items():
            setattr(prontuario, key, value)
        db.session.commit()
        return prontuario

    @staticmethod
    def delete(prontuario):
        db.session.delete(prontuario)
        db.session.commit()

class MedicamentoRepository:
    @staticmethod
    def get_all(page=1, per_page=10, search=''):
        query = Medicamento.query
        if search:
            search_term = f'%{search}%'
            query = query.filter(
                db.or_(
                    Medicamento.nome.ilike(search_term),
                    Medicamento.principio_ativo.ilike(search_term),
                    Medicamento.fabricante.ilike(search_term)
                )
            )
        pagination = query.order_by(Medicamento.nome).paginate(page=page, per_page=per_page, error_out=False)
        return {
            'items': pagination.items,
            'total': pagination.total,
            'page': pagination.page,
            'per_page': pagination.per_page
        }

    @staticmethod
    def get_by_id(medicamento_id):
        return Medicamento.query.get(medicamento_id)

    @staticmethod
    def create(data):
        medicamento = Medicamento(**data)
        db.session.add(medicamento)
        db.session.commit()
        return medicamento

    @staticmethod
    def update(medicamento, data):
        for key, value in data.items():
            setattr(medicamento, key, value)
        db.session.commit()
        return medicamento

    @staticmethod
    def delete(medicamento):
        db.session.delete(medicamento)
        db.session.commit()

# ====================================================================
# SERVIÇOS
# ====================================================================

class AuditoriaService:
    @staticmethod
    def log(paciente_id, usuario, acao, dados_anteriores=None, dados_novos=None, ip=None, user_agent=None):
        log = Auditoria(
            paciente_id=paciente_id,
            usuario=usuario,
            acao=acao,
            dados_anteriores=dados_anteriores,
            dados_novos=dados_novos,
            ip=ip,
            user_agent=user_agent
        )
        db.session.add(log)
        db.session.commit()

class PacienteService:
    @staticmethod
    def list_pacientes(page, per_page, search, sexo, ativo):
        return PacienteRepository.get_all(page, per_page, search, sexo, ativo)

    @staticmethod
    def get_paciente(paciente_id):
        paciente = PacienteRepository.get_by_id(paciente_id)
        if not paciente:
            raise ValueError('Paciente não encontrado')
        return paciente

    @staticmethod
    def create_paciente(data, usuario='sistema', ip=None, user_agent=None):
        schema = PacienteSchema()
        try:
            validated = schema.load(data)
        except ValidationError as e:
            raise ValueError(f'Dados inválidos: {e.messages}')
        paciente = PacienteRepository.create(validated)
        AuditoriaService.log(
            paciente_id=paciente.id,
            usuario=usuario,
            acao='CREATE',
            dados_novos=schema.dump(paciente),
            ip=ip,
            user_agent=user_agent
        )
        return paciente

    @staticmethod
    def update_paciente(paciente_id, data, usuario='sistema', ip=None, user_agent=None):
        paciente = PacienteRepository.get_by_id(paciente_id)
        if not paciente:
            raise ValueError('Paciente não encontrado')
        schema = PacienteSchema()
        try:
            validated = schema.load(data, partial=True)
        except ValidationError as e:
            raise ValueError(f'Dados inválidos: {e.messages}')
        dados_anteriores = schema.dump(paciente)
        paciente = PacienteRepository.update(paciente, validated)
        AuditoriaService.log(
            paciente_id=paciente.id,
            usuario=usuario,
            acao='UPDATE',
            dados_anteriores=dados_anteriores,
            dados_novos=schema.dump(paciente),
            ip=ip,
            user_agent=user_agent
        )
        return paciente

    @staticmethod
    def delete_paciente(paciente_id, usuario='sistema', ip=None, user_agent=None):
        paciente = PacienteRepository.get_by_id(paciente_id)
        if not paciente:
            raise ValueError('Paciente não encontrado')
        dados_anteriores = PacienteSchema().dump(paciente)
        paciente = PacienteRepository.soft_delete(paciente)
        AuditoriaService.log(
            paciente_id=paciente.id,
            usuario=usuario,
            acao='DELETE',
            dados_anteriores=dados_anteriores,
            ip=ip,
            user_agent=user_agent
        )
        return paciente

class ConsultaService:
    @staticmethod
    def list_consultas(paciente_id, page, per_page):
        return ConsultaRepository.get_all(paciente_id, page, per_page)

    @staticmethod
    def get_consulta(consulta_id):
        consulta = ConsultaRepository.get_by_id(consulta_id)
        if not consulta:
            raise ValueError('Consulta não encontrada')
        return consulta

    @staticmethod
    def create_consulta(data, usuario='sistema', ip=None, user_agent=None):
        schema = ConsultaSchema()
        try:
            validated = schema.load(data)
        except ValidationError as e:
            raise ValueError(f'Dados inválidos: {e.messages}')
        consulta = ConsultaRepository.create(validated)
        # Log (opcional)
        return consulta

    @staticmethod
    def update_consulta(consulta_id, data, usuario='sistema'):
        consulta = ConsultaRepository.get_by_id(consulta_id)
        if not consulta:
            raise ValueError('Consulta não encontrada')
        schema = ConsultaSchema()
        try:
            validated = schema.load(data, partial=True)
        except ValidationError as e:
            raise ValueError(f'Dados inválidos: {e.messages}')
        consulta = ConsultaRepository.update(consulta, validated)
        return consulta

    @staticmethod
    def delete_consulta(consulta_id):
        consulta = ConsultaRepository.get_by_id(consulta_id)
        if not consulta:
            raise ValueError('Consulta não encontrada')
        ConsultaRepository.delete(consulta)

class ProntuarioService:
    @staticmethod
    def list_prontuarios(paciente_id, page, per_page):
        return ProntuarioRepository.get_all(paciente_id, page, per_page)

    @staticmethod
    def get_prontuario(prontuario_id):
        prontuario = ProntuarioRepository.get_by_id(prontuario_id)
        if not prontuario:
            raise ValueError('Registro não encontrado')
        return prontuario

    @staticmethod
    def create_prontuario(data, usuario='sistema'):
        schema = ProntuarioSchema()
        try:
            validated = schema.load(data)
        except ValidationError as e:
            raise ValueError(f'Dados inválidos: {e.messages}')
        prontuario = ProntuarioRepository.create(validated)
        return prontuario

    @staticmethod
    def update_prontuario(prontuario_id, data):
        prontuario = ProntuarioRepository.get_by_id(prontuario_id)
        if not prontuario:
            raise ValueError('Registro não encontrado')
        schema = ProntuarioSchema()
        try:
            validated = schema.load(data, partial=True)
        except ValidationError as e:
            raise ValueError(f'Dados inválidos: {e.messages}')
        prontuario = ProntuarioRepository.update(prontuario, validated)
        return prontuario

    @staticmethod
    def delete_prontuario(prontuario_id):
        prontuario = ProntuarioRepository.get_by_id(prontuario_id)
        if not prontuario:
            raise ValueError('Registro não encontrado')
        ProntuarioRepository.delete(prontuario)

class MedicamentoService:
    @staticmethod
    def list_medicamentos(page, per_page, search):
        return MedicamentoRepository.get_all(page, per_page, search)

    @staticmethod
    def get_medicamento(medicamento_id):
        medicamento = MedicamentoRepository.get_by_id(medicamento_id)
        if not medicamento:
            raise ValueError('Medicamento não encontrado')
        return medicamento

    @staticmethod
    def create_medicamento(data):
        schema = MedicamentoSchema()
        try:
            validated = schema.load(data)
        except ValidationError as e:
            raise ValueError(f'Dados inválidos: {e.messages}')
        medicamento = MedicamentoRepository.create(validated)
        return medicamento

    @staticmethod
    def update_medicamento(medicamento_id, data):
        medicamento = MedicamentoRepository.get_by_id(medicamento_id)
        if not medicamento:
            raise ValueError('Medicamento não encontrado')
        schema = MedicamentoSchema()
        try:
            validated = schema.load(data, partial=True)
        except ValidationError as e:
            raise ValueError(f'Dados inválidos: {e.messages}')
        medicamento = MedicamentoRepository.update(medicamento, validated)
        return medicamento

    @staticmethod
    def delete_medicamento(medicamento_id):
        medicamento = MedicamentoRepository.get_by_id(medicamento_id)
        if not medicamento:
            raise ValueError('Medicamento não encontrado')
        MedicamentoRepository.delete(medicamento)

# ====================================================================
# DECORADORES E UTILITÁRIOS
# ====================================================================

def handle_errors(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
        except Exception as e:
            app.logger.error(f'Erro: {e}')
            return jsonify({'error': 'Erro interno do servidor'}), 500
    return decorated

def get_client_ip():
    return request.headers.get('X-Forwarded-For', request.remote_addr)

# ====================================================================
# BLUEPRINTS – API V1
# ====================================================================

api = Flask(__name__)

# --- Pacientes ---

@app.route('/api/v1/pacientes', methods=['GET'])
@handle_errors
def list_pacientes():
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 10, type=int), 100)
    search = request.args.get('search', '')
    sexo = request.args.get('sexo')
    ativo = request.args.get('ativo', 'true').lower() == 'true'
    result = PacienteService.list_pacientes(page, per_page, search, sexo, ativo)
    schema = PacienteSchema(many=True)
    return jsonify({
        'data': schema.dump(result['items']),
        'pagination': {
            'page': result['page'],
            'per_page': result['per_page'],
            'total': result['total']
        }
    })

@app.route('/api/v1/pacientes', methods=['POST'])
@handle_errors
def create_paciente():
    data = request.get_json()
    paciente = PacienteService.create_paciente(
        data,
        usuario='admin',  # futuro JWT
        ip=get_client_ip(),
        user_agent=request.headers.get('User-Agent')
    )
    schema = PacienteSchema()
    return jsonify(schema.dump(paciente)), 201

@app.route('/api/v1/pacientes/<string:paciente_id>', methods=['GET'])
@handle_errors
def get_paciente(paciente_id):
    paciente = PacienteService.get_paciente(paciente_id)
    schema = PacienteSchema()
    return jsonify(schema.dump(paciente))

@app.route('/api/v1/pacientes/<string:paciente_id>', methods=['PUT'])
@handle_errors
def update_paciente(paciente_id):
    data = request.get_json()
    paciente = PacienteService.update_paciente(
        paciente_id,
        data,
        usuario='admin',
        ip=get_client_ip(),
        user_agent=request.headers.get('User-Agent')
    )
    schema = PacienteSchema()
    return jsonify(schema.dump(paciente))

@app.route('/api/v1/pacientes/<string:paciente_id>', methods=['DELETE'])
@handle_errors
def delete_paciente(paciente_id):
    PacienteService.delete_paciente(
        paciente_id,
        usuario='admin',
        ip=get_client_ip(),
        user_agent=request.headers.get('User-Agent')
    )
    return '', 204

# --- Consultas ---

@app.route('/api/v1/consultas', methods=['GET'])
@handle_errors
def list_consultas():
    paciente_id = request.args.get('paciente_id')
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 10, type=int), 100)
    result = ConsultaService.list_consultas(paciente_id, page, per_page)
    schema = ConsultaSchema(many=True)
    return jsonify({
        'data': schema.dump(result['items']),
        'pagination': {
            'page': result['page'],
            'per_page': result['per_page'],
            'total': result['total']
        }
    })

@app.route('/api/v1/consultas', methods=['POST'])
@handle_errors
def create_consulta():
    data = request.get_json()
    consulta = ConsultaService.create_consulta(data, usuario='admin')
    schema = ConsultaSchema()
    return jsonify(schema.dump(consulta)), 201

@app.route('/api/v1/consultas/<string:consulta_id>', methods=['GET'])
@handle_errors
def get_consulta(consulta_id):
    consulta = ConsultaService.get_consulta(consulta_id)
    schema = ConsultaSchema()
    return jsonify(schema.dump(consulta))

@app.route('/api/v1/consultas/<string:consulta_id>', methods=['PUT'])
@handle_errors
def update_consulta(consulta_id):
    data = request.get_json()
    consulta = ConsultaService.update_consulta(consulta_id, data, usuario='admin')
    schema = ConsultaSchema()
    return jsonify(schema.dump(consulta))

@app.route('/api/v1/consultas/<string:consulta_id>', methods=['DELETE'])
@handle_errors
def delete_consulta(consulta_id):
    ConsultaService.delete_consulta(consulta_id)
    return '', 204

# --- Prontuários ---

@app.route('/api/v1/prontuarios', methods=['GET'])
@handle_errors
def list_prontuarios():
    paciente_id = request.args.get('paciente_id')
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 10, type=int), 100)
    result = ProntuarioService.list_prontuarios(paciente_id, page, per_page)
    schema = ProntuarioSchema(many=True)
    return jsonify({
        'data': schema.dump(result['items']),
        'pagination': {
            'page': result['page'],
            'per_page': result['per_page'],
            'total': result['total']
        }
    })

@app.route('/api/v1/prontuarios', methods=['POST'])
@handle_errors
def create_prontuario():
    data = request.get_json()
    prontuario = ProntuarioService.create_prontuario(data, usuario='admin')
    schema = ProntuarioSchema()
    return jsonify(schema.dump(prontuario)), 201

@app.route('/api/v1/prontuarios/<string:prontuario_id>', methods=['GET'])
@handle_errors
def get_prontuario(prontuario_id):
    prontuario = ProntuarioService.get_prontuario(prontuario_id)
    schema = ProntuarioSchema()
    return jsonify(schema.dump(prontuario))

@app.route('/api/v1/prontuarios/<string:prontuario_id>', methods=['PUT'])
@handle_errors
def update_prontuario(prontuario_id):
    data = request.get_json()
    prontuario = ProntuarioService.update_prontuario(prontuario_id, data)
    schema = ProntuarioSchema()
    return jsonify(schema.dump(prontuario))

@app.route('/api/v1/prontuarios/<string:prontuario_id>', methods=['DELETE'])
@handle_errors
def delete_prontuario(prontuario_id):
    ProntuarioService.delete_prontuario(prontuario_id)
    return '', 204

# --- Medicamentos ---

@app.route('/api/v1/medicamentos', methods=['GET'])
@handle_errors
def list_medicamentos():
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 10, type=int), 100)
    search = request.args.get('search', '')
    result = MedicamentoService.list_medicamentos(page, per_page, search)
    schema = MedicamentoSchema(many=True)
    return jsonify({
        'data': schema.dump(result['items']),
        'pagination': {
            'page': result['page'],
            'per_page': result['per_page'],
            'total': result['total']
        }
    })

@app.route('/api/v1/medicamentos', methods=['POST'])
@handle_errors
def create_medicamento():
    data = request.get_json()
    medicamento = MedicamentoService.create_medicamento(data)
    schema = MedicamentoSchema()
    return jsonify(schema.dump(medicamento)), 201

@app.route('/api/v1/medicamentos/<string:medicamento_id>', methods=['GET'])
@handle_errors
def get_medicamento(medicamento_id):
    medicamento = MedicamentoService.get_medicamento(medicamento_id)
    schema = MedicamentoSchema()
    return jsonify(schema.dump(medicamento))

@app.route('/api/v1/medicamentos/<string:medicamento_id>', methods=['PUT'])
@handle_errors
def update_medicamento(medicamento_id):
    data = request.get_json()
    medicamento = MedicamentoService.update_medicamento(medicamento_id, data)
    schema = MedicamentoSchema()
    return jsonify(schema.dump(medicamento))

@app.route('/api/v1/medicamentos/<string:medicamento_id>', methods=['DELETE'])
@handle_errors
def delete_medicamento(medicamento_id):
    MedicamentoService.delete_medicamento(medicamento_id)
    return '', 204

# ====================================================================
# RELATÓRIOS (PDF)
# ====================================================================

@app.route('/api/v1/relatorios/pacientes', methods=['GET'])
@handle_errors
def relatorio_pacientes():
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import mm
    from io import BytesIO
    import os

    # Buscar dados
    result = PacienteRepository.get_all(page=1, per_page=1000, search='', sexo=None, ativo=True)
    pacientes = result['items']

    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    # Título
    c.setFont("Helvetica-Bold", 16)
    c.drawString(30, height - 30, "Lista de Pacientes - SISMUS")
    c.setFont("Helvetica", 10)
    c.drawString(30, height - 50, f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}")

    y = height - 80
    c.setFont("Helvetica-Bold", 10)
    c.drawString(30, y, "Nome")
    c.drawString(200, y, "CPF")
    c.drawString(300, y, "Telefone")
    c.drawString(400, y, "Status")
    y -= 15
    c.line(30, y + 5, width - 30, y + 5)

    c.setFont("Helvetica", 9)
    for p in pacientes:
        if y < 50:
            c.showPage()
            y = height - 50
            c.setFont("Helvetica", 9)
        c.drawString(30, y, p.nome_completo[:40])
        c.drawString(200, y, p.cpf)
        c.drawString(300, y, p.telefone or '-')
        c.drawString(400, y, 'Ativo' if p.ativo else 'Inativo')
        y -= 15

    c.save()
    buffer.seek(0)
    return buffer.getvalue(), 200, {
        'Content-Type': 'application/pdf',
        'Content-Disposition': 'attachment; filename=pacientes.pdf'
    }

# ====================================================================
# FRONTEND (SPA) – HTML + CSS + JS
# ====================================================================

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SISMUS ENTERPRISE – ERP Municipal de Saúde</title>
    <style>
        /* ============================================================
           CSS – ESTILO APPLE + GLASSMORPHISM (MANTIDO)
           ============================================================ */
        * { margin: 0; padding: 0; box-sizing: border-box; }
        :root {
            --primary: #0a5c8c;
            --primary-dark: #073b5e;
            --primary-light: #e8f0fe;
            --sidebar-bg: #1a2a3a;
            --sidebar-color: #cfddee;
            --header-bg: rgba(255,255,255,0.7);
            --main-bg: #f4f7fc;
            --card-bg: rgba(255,255,255,0.7);
            --text-primary: #1a2a3a;
            --text-secondary: #5a6a7a;
            --border-color: rgba(208,216,224,0.4);
            --radius: 16px;
            --font: -apple-system, 'Segoe UI', Roboto, sans-serif;
            --glass-bg: rgba(255,255,255,0.25);
            --glass-border: rgba(255,255,255,0.3);
        }
        body.dark {
            --primary: #4a90c4;
            --sidebar-bg: #0f1a2a;
            --sidebar-color: #b0c4de;
            --header-bg: rgba(26,42,58,0.7);
            --main-bg: #121e2e;
            --card-bg: rgba(30,42,58,0.7);
            --text-primary: #e0e8f0;
            --text-secondary: #9ab0c8;
            --border-color: rgba(42,58,74,0.4);
            --glass-bg: rgba(26,42,58,0.3);
            --glass-border: rgba(255,255,255,0.1);
        }
        body {
            font-family: var(--font);
            background: var(--main-bg);
            color: var(--text-primary);
            transition: background 0.25s, color 0.25s;
            height: 100vh;
            overflow: hidden;
        }
        ::-webkit-scrollbar { width: 6px; height: 6px; }
        ::-webkit-scrollbar-thumb { background: rgba(0,0,0,0.2); border-radius: 10px; }
        body.dark ::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.2); }
        .glass {
            background: var(--glass-bg);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border: 1px solid var(--glass-border);
            border-radius: var(--radius);
            box-shadow: 0 8px 32px rgba(0,0,0,0.06);
        }
        .app-container { display: flex; height: 100vh; width: 100vw; }
        .sidebar {
            width: 270px;
            background: var(--sidebar-bg);
            color: var(--sidebar-color);
            display: flex;
            flex-direction: column;
            flex-shrink: 0;
            padding: 0 8px;
            overflow-y: auto;
        }
        .sidebar-header {
            padding: 24px 16px 16px;
            font-size: 22px;
            font-weight: 700;
            border-bottom: 1px solid rgba(255,255,255,0.06);
            display: flex;
            align-items: center;
            gap: 12px;
        }
        .sidebar-menu {
            flex: 1;
            padding: 16px 0 20px;
            list-style: none;
        }
        .sidebar-menu li {
            padding: 12px 18px;
            margin: 4px 8px;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 16px;
            font-size: 15px;
            font-weight: 500;
            border-radius: 12px;
            transition: background 0.2s;
            border-left: 3px solid transparent;
            color: var(--sidebar-color);
        }
        .sidebar-menu li:hover { background: rgba(255,255,255,0.08); }
        .sidebar-menu li.active {
            background: rgba(10,92,140,0.35);
            border-left-color: var(--primary);
            color: #fff;
        }
        .sidebar-menu .icon { font-size: 24px; width: 32px; text-align: center; }
        .main-area { flex: 1; display: flex; flex-direction: column; overflow: hidden; }
        .header {
            background: var(--header-bg);
            backdrop-filter: blur(12px);
            padding: 0 24px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            height: 80px;
            border-bottom: 1px solid var(--border-color);
            flex-shrink: 0;
        }
        .header-left { display: flex; align-items: center; gap: 20px; flex: 1; }
        .header-left .logo-img {
            height: 72px;
            width: auto;
            border-radius: 14px;
            background: var(--card-bg);
            padding: 4px 8px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.06);
        }
        .breadcrumb { font-size: 14px; color: var(--text-secondary); }
        .breadcrumb span { color: var(--text-primary); font-weight: 500; }
        .header-right { display: flex; align-items: center; gap: 16px; }
        .header-actions { display: flex; align-items: center; gap: 16px; }
        .search-box {
            background: var(--main-bg);
            border-radius: 24px;
            padding: 6px 16px;
            display: flex;
            align-items: center;
            gap: 8px;
            border: 1px solid var(--border-color);
        }
        .search-box input {
            border: none;
            background: transparent;
            outline: none;
            color: var(--text-primary);
            font-size: 14px;
            width: 160px;
        }
        .theme-toggle, .notif-btn {
            background: none;
            border: none;
            font-size: 22px;
            cursor: pointer;
            color: var(--text-secondary);
            padding: 4px;
            border-radius: 50%;
            width: 40px;
            height: 40px;
        }
        .theme-toggle:hover, .notif-btn:hover {
            color: var(--primary);
            background: rgba(10,92,140,0.06);
        }
        .user-profile { display: flex; align-items: center; gap: 10px; }
        .user-profile .avatar {
            width: 36px; height: 36px;
            border-radius: 50%;
            background: var(--primary);
            color: #fff;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 600;
        }
        .content { flex: 1; padding: 24px 32px; overflow-y: auto; background: var(--main-bg); }
        .page { display: none; animation: fadeIn 0.3s ease; }
        .page.active { display: block; }
        @keyframes fadeIn { from { opacity:0; transform: translateY(8px); } to { opacity:1; transform: translateY(0); } }
        .card {
            background: var(--card-bg);
            backdrop-filter: blur(8px);
            border-radius: var(--radius);
            padding: 20px 24px;
            margin-bottom: 20px;
            border: 1px solid var(--border-color);
        }
        .card-title { font-size: 16px; font-weight: 600; margin-bottom: 16px; display: flex; align-items: center; gap: 8px; }
        .grid-4 { display: grid; grid-template-columns: repeat(4,1fr); gap: 20px; }
        .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
        .kpi {
            text-align: center;
            padding: 20px 16px;
            background: var(--card-bg);
            border-radius: var(--radius);
            border-left: 4px solid var(--primary);
        }
        .kpi .value { font-size: 32px; font-weight: 700; }
        .kpi .label { font-size: 14px; color: var(--text-secondary); margin-top: 6px; }
        .table-responsive { overflow-x: auto; }
        table { width: 100%; border-collapse: collapse; font-size: 14px; }
        th, td { padding: 12px 14px; text-align: left; border-bottom: 1px solid var(--border-color); }
        th { background: var(--primary-light); font-weight: 600; }
        tr:hover { background: rgba(0,0,0,0.02); }
        .btn {
            padding: 8px 18px;
            border: none;
            border-radius: 8px;
            background: var(--primary);
            color: #fff;
            cursor: pointer;
            font-size: 13px;
            font-weight: 500;
            transition: background 0.2s, transform 0.1s;
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }
        .btn:hover { background: var(--primary-dark); transform: translateY(-1px); }
        .btn-outline { background: transparent; border: 1px solid var(--border-color); color: var(--text-primary); }
        .btn-outline:hover { background: var(--primary-light); }
        .btn-danger { background: #d32f2f; }
        .btn-danger:hover { background: #b71c1c; }
        .btn-sm { padding: 4px 12px; font-size: 12px; }
        .flex { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
        .form-group { margin-bottom: 18px; }
        .form-group label { display: block; font-weight: 500; margin-bottom: 6px; font-size: 14px; }
        .form-control {
            width: 100%;
            padding: 10px 14px;
            border: 1px solid var(--border-color);
            border-radius: 8px;
            background: var(--card-bg);
            color: var(--text-primary);
            font-size: 14px;
            transition: border 0.2s;
        }
        .form-control:focus { outline: none; border-color: var(--primary); box-shadow: 0 0 0 3px rgba(10,92,140,0.12); }
        .form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
        .modal-overlay {
            position: fixed; top:0; left:0; right:0; bottom:0;
            background: rgba(0,0,0,0.5);
            backdrop-filter: blur(4px);
            display: none;
            align-items: center;
            justify-content: center;
            z-index: 1000;
        }
        .modal-overlay.active { display: flex; }
        .modal {
            background: var(--card-bg);
            border-radius: var(--radius);
            max-width: 700px;
            width: 90%;
            max-height: 90vh;
            overflow-y: auto;
            padding: 28px;
            border: 1px solid var(--border-color);
        }
        .modal-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
        .modal-header h3 { font-size: 22px; font-weight: 600; }
        .modal-close { background: none; border: none; font-size: 28px; cursor: pointer; color: var(--text-secondary); }
        .modal-footer { display: flex; justify-content: flex-end; gap: 12px; margin-top: 20px; padding-top: 16px; border-top: 1px solid var(--border-color); }
        .pagination { display: flex; justify-content: center; gap: 8px; margin-top: 20px; }
        .pagination button {
            padding: 6px 14px;
            border: 1px solid var(--border-color);
            border-radius: 6px;
            background: white;
            cursor: pointer;
        }
        .pagination button.active { background: var(--primary); color: white; border-color: var(--primary); }
        .pagination button:disabled { opacity: 0.5; cursor: not-allowed; }
        .badge {
            display: inline-block; padding: 2px 10px; border-radius: 20px; font-size: 12px; font-weight: 500;
        }
        .badge-success { background: #e8f5e9; color: #2e7d32; }
        .badge-danger { background: #ffebee; color: #c62828; }
        .badge-warning { background: #fff3e0; color: #e65100; }
        .badge-info { background: #e3f2fd; color: #0d47a1; }
        .notification-container {
            position: fixed; top: 80px; right: 20px; z-index: 2000; max-width: 380px; display: flex; flex-direction: column; gap: 10px;
        }
        .notification {
            background: var(--card-bg);
            border-left: 4px solid var(--primary);
            padding: 16px 20px;
            border-radius: var(--radius);
            border: 1px solid var(--border-color);
            animation: slideIn 0.35s ease;
            font-size: 14px;
        }
        .notification.error { border-left-color: #d32f2f; }
        .notification.success { border-left-color: #2e7d32; }
        @keyframes slideIn { from { opacity:0; transform: translateX(40px); } to { opacity:1; transform: translateX(0); } }
        @media (max-width: 768px) {
            .sidebar { width: 68px; }
            .sidebar-header span { display: none; }
            .sidebar-menu li span { display: none; }
            .sidebar-menu li { justify-content: center; }
            .header-left .logo-img { height: 44px; }
            .grid-4, .grid-2 { grid-template-columns: 1fr; }
            .form-row { grid-template-columns: 1fr; }
            .search-box input { width: 100px; }
        }
        /* Login */
        #loginScreen {
            position: fixed; top:0; left:0; right:0; bottom:0;
            display: flex;
            align-items: center;
            justify-content: center;
            background: var(--main-bg);
            z-index: 9999;
            transition: opacity 0.5s;
        }
        #loginScreen.hidden { opacity: 0; pointer-events: none; }
        .login-card {
            max-width: 420px; width: 90%; padding: 40px 32px;
            text-align: center;
            background: var(--glass-bg);
            backdrop-filter: blur(16px);
            border: 1px solid var(--glass-border);
            border-radius: var(--radius);
        }
        .login-card .logo-login { height: 88px; width: auto; margin-bottom: 24px; border-radius: 16px; background: var(--card-bg); padding: 6px 12px; }
        .login-card h1 { font-size: 24px; font-weight: 700; margin-bottom: 8px; }
        .login-card .subtitle { color: var(--text-secondary); font-size: 14px; margin-bottom: 24px; }
        .login-card .form-group { text-align: left; }
        .login-card .login-btn { width: 100%; padding: 12px; font-size: 16px; margin-top: 8px; }
        .login-card .developer { margin-top: 24px; font-size: 13px; color: var(--text-secondary); border-top: 1px solid var(--border-color); padding-top: 16px; }
    </style>
</head>
<body>
    <!-- LOGIN -->
    <div id="loginScreen">
        <div class="login-card glass">
            <img src="logo.png" alt="SISMUS" class="logo-login" id="loginLogo">
            <h1>SISMUS</h1>
            <p class="subtitle">ERP Municipal de Saúde</p>
            <div class="form-group">
                <label>Perfil de Acesso</label>
                <select class="form-control" id="loginPerfil">
                    <option value="admin">Administrador</option>
                    <option value="medico">Médico</option>
                    <option value="enfermeiro">Enfermeiro</option>
                    <option value="farmaceutico">Farmacêutico</option>
                    <option value="recepcionista">Recepcionista</option>
                    <option value="laboratorio">Laboratório</option>
                    <option value="regulacao">Regulação</option>
                    <option value="auditor">Auditor</option>
                    <option value="bi">BI</option>
                </select>
            </div>
            <div class="form-group">
                <label>Usuário</label>
                <input class="form-control" id="loginUser" value="admin" placeholder="Digite seu usuário">
            </div>
            <div class="form-group">
                <label>Senha</label>
                <input class="form-control" type="password" id="loginPass" value="admin123" placeholder="Digite sua senha">
            </div>
            <button class="btn login-btn" id="loginBtn">Entrar</button>
            <div class="developer">Desenvolvido por <strong>Cristian Marques</strong> &copy; 2026</div>
        </div>
    </div>

    <!-- APP -->
    <div class="app-container" id="appContainer" style="display:none;">
        <nav class="sidebar" id="sidebar">
            <ul class="sidebar-menu" id="menu"></ul>
        </nav>
        <div class="main-area">
            <header class="header">
                <div class="header-left">
                    <div class="logo-container"><img src="logo.png" alt="SISMUS" class="logo-img" id="dashLogo"></div>
                    <div class="breadcrumb" id="breadcrumb">Início / <span>Dashboard</span></div>
                </div>
                <div class="header-right">
                    <div class="header-actions">
                        <div class="search-box"><span class="search-icon">🔍</span><input type="text" id="globalSearch" placeholder="Buscar..."></div>
                        <button class="theme-toggle" id="themeToggle" title="Alternar tema">🌙</button>
                        <button class="notif-btn" id="notifBtn" title="Notificações">🔔</button>
                        <div class="user-profile">
                            <div class="avatar" id="userAvatar">A</div>
                            <span id="userName">Admin</span>
                            <button class="btn btn-sm btn-outline" id="logoutBtn" style="margin-left:8px;">Sair</button>
                        </div>
                    </div>
                </div>
            </header>
            <div class="content" id="content"></div>
        </div>
    </div>

    <!-- MODAL -->
    <div class="modal-overlay" id="modalOverlay">
        <div class="modal" id="modalContent">
            <div class="modal-header"><h3 id="modalTitle">Título</h3><button class="modal-close" id="modalClose">&times;</button></div>
            <div id="modalBody"></div>
            <div class="modal-footer" id="modalFooter"></div>
        </div>
    </div>

    <!-- NOTIFICATIONS -->
    <div class="notification-container" id="notifications"></div>

    <script>
        // ================================================================
        // JAVASCRIPT – SPA COMPLETO
        // ================================================================

        const API_BASE = '/api/v1';

        // Store
        const store = {
            user: null,
            theme: 'light',
            currentModule: 'dashboard'
        };

        // Notificações
        function showToast(msg, type='info') {
            const container = document.getElementById('notifications');
            const el = document.createElement('div');
            el.className = `notification ${type}`;
            el.textContent = msg;
            container.appendChild(el);
            setTimeout(() => { el.style.opacity = '0'; setTimeout(() => el.remove(), 300); }, 4000);
        }

        // Autenticação (IndexedDB)
        function initUsers() {
            return new Promise((resolve) => {
                const req = indexedDB.open('SISMUSDB', 1);
                req.onupgradeneeded = (e) => {
                    const db = e.target.result;
                    if (!db.objectStoreNames.contains('usuarios')) {
                        db.createObjectStore('usuarios', { keyPath: 'id' });
                    }
                };
                req.onsuccess = (e) => {
                    const db = e.target.result;
                    const tx = db.transaction('usuarios', 'readwrite');
                    const store = tx.objectStore('usuarios');
                    const users = [
                        { id:'u1', nome:'Administrador', login:'admin', senha:btoa('admin123'), perfil:'admin' },
                        { id:'u2', nome:'Dr. José', login:'medico', senha:btoa('123'), perfil:'medico' },
                        { id:'u3', nome:'Enf. Ana', login:'enfermeiro', senha:btoa('123'), perfil:'enfermeiro' },
                        { id:'u4', nome:'Farmacêutico Carlos', login:'farmaceutico', senha:btoa('123'), perfil:'farmaceutico' },
                        { id:'u5', nome:'Recepcionista Maria', login:'recepcionista', senha:btoa('123'), perfil:'recepcionista' },
                        { id:'u6', nome:'Lab. João', login:'laboratorio', senha:btoa('123'), perfil:'laboratorio' },
                        { id:'u7', nome:'Regulação Paula', login:'regulacao', senha:btoa('123'), perfil:'regulacao' },
                        { id:'u8', nome:'Auditor Roberto', login:'auditor', senha:btoa('123'), perfil:'auditor' },
                        { id:'u9', nome:'Analista BI', login:'bi', senha:btoa('123'), perfil:'bi' }
                    ];
                    users.forEach(u => {
                        const get = store.get(u.id);
                        get.onsuccess = () => { if (!get.result) store.add(u); };
                    });
                    tx.oncomplete = () => resolve();
                };
            });
        }

        function getUsers() {
            return new Promise((resolve) => {
                const req = indexedDB.open('SISMUSDB', 1);
                req.onsuccess = (e) => {
                    const db = e.target.result;
                    const tx = db.transaction('usuarios', 'readonly');
                    const store = tx.objectStore('usuarios');
                    const getAll = store.getAll();
                    getAll.onsuccess = () => resolve(getAll.result);
                };
            });
        }

        async function login(login, senha, perfil) {
            const users = await getUsers();
            const user = users.find(u => u.login === login);
            if (!user) return null;
            if (user.perfil !== perfil) return { error: 'Perfil não corresponde ao usuário' };
            if (atob(user.senha) === senha) return user;
            return null;
        }

        // Permissões
        const PERFIL_MODULOS = {
            admin: ['dashboard','pacientes','prontuario','agenda','triagem','regulacao','farmacia','laboratorio','vacinacao','internacao','cirurgia','financeiro','compras','almoxarifado','patrimonio','rh','faturamento','auditoria','bi','telemedicina','configuracoes'],
            medico: ['dashboard','pacientes','prontuario','agenda','triagem','regulacao','internacao','cirurgia','telemedicina'],
            enfermeiro: ['dashboard','pacientes','prontuario','agenda','triagem','internacao','vacinacao'],
            farmaceutico: ['dashboard','farmacia','pacientes'],
            recepcionista: ['dashboard','pacientes','agenda'],
            laboratorio: ['dashboard','laboratorio','pacientes'],
            regulacao: ['dashboard','regulacao','pacientes'],
            auditor: ['dashboard','auditoria'],
            bi: ['dashboard','bi']
        };

        // Router
        let router = null;

        // Módulos
        const Modules = {};

        // Dashboard
        Modules.dashboard = async (container) => {
            let total = 0;
            try {
                const res = await fetch(`${API_BASE}/pacientes?per_page=1`);
                if (res.ok) { const data = await res.json(); total = data.pagination.total; }
            } catch(e) {}
            container.innerHTML = `
                <h2 style="margin-bottom:20px;font-weight:600;">📊 Dashboard Executivo</h2>
                <div class="grid-4">
                    <div class="kpi"><div class="value">${total}</div><div class="label">Pacientes</div></div>
                    <div class="kpi"><div class="value">0</div><div class="label">Consultas Hoje</div></div>
                    <div class="kpi"><div class="value">0</div><div class="label">Internações</div></div>
                    <div class="kpi"><div class="value">0</div><div class="label">Fila Regulação</div></div>
                </div>
                <div class="card">
                    <div class="card-title">📈 Produção Ambulatorial</div>
                    <canvas id="chartProducao" height="100"></canvas>
                </div>
                <div class="grid-2">
                    <div class="card"><div class="card-title">🩺 Últimas Consultas</div><p>Nenhuma consulta recente.</p></div>
                    <div class="card"><div class="card-title">💊 Medicamentos em Alerta</div><p>Nenhum alerta.</p></div>
                </div>
            `;
            setTimeout(() => {
                const canvas = document.getElementById('chartProducao');
                if (!canvas) return;
                const ctx = canvas.getContext('2d');
                const width = canvas.parentElement.clientWidth - 40;
                canvas.width = width; canvas.height = 120;
                const data = [12,19,8,15,22,18,25];
                const labels = ['Seg','Ter','Qua','Qui','Sex','Sáb','Dom'];
                const max = Math.max(...data);
                const barWidth = (width - 40) / data.length - 8;
                ctx.clearRect(0,0,canvas.width,canvas.height);
                ctx.fillStyle = '#0a5c8c';
                data.forEach((v,i) => {
                    const x = 20 + i*(barWidth+8);
                    const height = (v/max)*80;
                    ctx.fillRect(x, 100 - height, barWidth, height);
                    ctx.fillStyle = '#0a5c8c';
                    ctx.font = '10px sans-serif';
                    ctx.fillText(labels[i], x+4, 115);
                });
            }, 50);
        };

        // Pacientes
        Modules.pacientes = async (container) => {
            let currentPage = 1;
            let editingId = null;
            const renderTable = (data, pagination) => {
                container.innerHTML = `
                    <div class="flex" style="margin-bottom:16px;">
                        <h2 style="font-weight:600;">👤 Pacientes</h2>
                        <button class="btn" id="btnNovoPaciente">+ Novo</button>
                        <input type="text" id="searchPaciente" class="form-control" style="width:200px;" placeholder="Buscar...">
                        <select id="sexoFilterPacientes" class="form-control" style="width:150px;">
                            <option value="">Todos</option>
                            <option value="MASCULINO">Masculino</option>
                            <option value="FEMININO">Feminino</option>
                            <option value="OUTRO">Outro</option>
                        </select>
                        <a href="/api/v1/relatorios/pacientes" target="_blank" class="btn btn-outline">📄 PDF</a>
                    </div>
                    <div class="card">
                        <div class="table-responsive">
                            <table>
                                <thead><tr><th>Nome</th><th>CPF</th><th>Telefone</th><th>Ações</th></tr></thead>
                                <tbody id="pacienteTableBody">
                                    ${data.map(p => `
                                        <tr>
                                            <td><strong>${p.nome_completo}</strong></td>
                                            <td>${p.cpf}</td>
                                            <td>${p.telefone || '-'}</td>
                                            <td>
                                                <button class="btn btn-sm btn-outline editarPaciente" data-id="${p.id}">✏️</button>
                                                <button class="btn btn-sm btn-danger excluirPaciente" data-id="${p.id}">🗑️</button>
                                            </td>
                                        </tr>
                                    `).join('')}
                                </tbody>
                            </table>
                        </div>
                        <div class="pagination" id="paginationContainer">${renderPagination(pagination)}</div>
                    </div>
                `;
                document.getElementById('btnNovoPaciente').addEventListener('click', () => abrirFormPaciente());
                document.getElementById('searchPaciente').addEventListener('input', () => loadPacientes(1));
                document.getElementById('sexoFilterPacientes').addEventListener('change', () => loadPacientes(1));
                document.querySelectorAll('.editarPaciente').forEach(btn => {
                    btn.addEventListener('click', () => {
                        const id = btn.dataset.id;
                        fetch(`${API_BASE}/pacientes/${id}`)
                            .then(res => res.json())
                            .then(p => abrirFormPaciente(p))
                            .catch(() => showToast('Erro ao carregar paciente','error'));
                    });
                });
                document.querySelectorAll('.excluirPaciente').forEach(btn => {
                    btn.addEventListener('click', async () => {
                        if (!confirm('Excluir este paciente?')) return;
                        try {
                            const res = await fetch(`${API_BASE}/pacientes/${btn.dataset.id}`, { method:'DELETE' });
                            if (res.ok) { showToast('Paciente excluído','success'); loadPacientes(currentPage); }
                            else throw new Error('Erro');
                        } catch(e) { showToast('Erro ao excluir','error'); }
                    });
                });
                document.querySelectorAll('.page-link').forEach(btn => {
                    btn.addEventListener('click', () => {
                        const page = parseInt(btn.dataset.page);
                        if (!isNaN(page)) loadPacientes(page);
                    });
                });
            };
            const renderPagination = (pagination) => {
                if (!pagination || pagination.total === 0) return '';
                const totalPages = Math.ceil(pagination.total / pagination.per_page);
                let html = '';
                if (pagination.page > 1) html += `<button class="page-link" data-page="${pagination.page-1}">←</button>`;
                for (let i=1; i<=totalPages; i++) {
                    html += `<button class="page-link ${i===pagination.page?'active':''}" data-page="${i}">${i}</button>`;
                }
                if (pagination.page < totalPages) html += `<button class="page-link" data-page="${pagination.page+1}">→</button>`;
                return html;
            };
            const loadPacientes = async (page) => {
                currentPage = page || 1;
                const search = document.getElementById('searchPaciente')?.value || '';
                const sexo = document.getElementById('sexoFilterPacientes')?.value || '';
                let url = `${API_BASE}/pacientes?page=${currentPage}&per_page=10&ativo=true`;
                if (search) url += `&search=${encodeURIComponent(search)}`;
                if (sexo) url += `&sexo=${sexo}`;
                try {
                    const res = await fetch(url);
                    if (!res.ok) throw new Error('Erro');
                    const data = await res.json();
                    renderTable(data.data, data.pagination);
                } catch(e) {
                    showToast('Erro ao carregar pacientes','error');
                    container.innerHTML = `<p>Erro ao carregar.</p>`;
                }
            };
            const abrirFormPaciente = (paciente = null) => {
                const isEdit = !!paciente;
                const modal = document.getElementById('modalOverlay');
                const body = document.getElementById('modalBody');
                const footer = document.getElementById('modalFooter');
                document.getElementById('modalTitle').textContent = isEdit ? 'Editar Paciente' : 'Novo Paciente';
                body.innerHTML = `
                    <div class="form-row">
                        <div class="form-group"><label>Nome*</label><input class="form-control" id="fNome" value="${paciente?paciente.nome_completo:''}"></div>
                        <div class="form-group"><label>CPF*</label><input class="form-control" id="fCpf" value="${paciente?paciente.cpf:''}"></div>
                    </div>
                    <div class="form-row">
                        <div class="form-group"><label>RG</label><input class="form-control" id="fRg" value="${paciente?paciente.rg||'':''}"></div>
                        <div class="form-group"><label>CNS</label><input class="form-control" id="fCns" value="${paciente?paciente.cns||'':''}"></div>
                    </div>
                    <div class="form-row">
                        <div class="form-group"><label>Data Nasc.*</label><input class="form-control" type="date" id="fDataNasc" value="${paciente?paciente.data_nascimento:''}"></div>
                        <div class="form-group"><label>Sexo*</label>
                            <select class="form-control" id="fSexo">
                                <option value="MASCULINO" ${paciente&&paciente.sexo==='MASCULINO'?'selected':''}>Masculino</option>
                                <option value="FEMININO" ${paciente&&paciente.sexo==='FEMININO'?'selected':''}>Feminino</option>
                                <option value="OUTRO" ${paciente&&paciente.sexo==='OUTRO'?'selected':''}>Outro</option>
                            </select>
                        </div>
                    </div>
                    <div class="form-row">
                        <div class="form-group"><label>Raça</label>
                            <select class="form-control" id="fRaca">
                                <option value="">Selecione</option>
                                ${['BRANCA','PRETA','PARDA','AMARELA','INDIGENA'].map(r => `<option value="${r}" ${paciente&&paciente.raca===r?'selected':''}>${r}</option>`).join('')}
                            </select>
                        </div>
                        <div class="form-group"><label>Estado Civil</label>
                            <select class="form-control" id="fEstadoCivil">
                                <option value="">Selecione</option>
                                ${['SOLTEIRO','CASADO','DIVORCIADO','VIUVO','UNIAO_ESTAVEL'].map(e => `<option value="${e}" ${paciente&&paciente.estado_civil===e?'selected':''}>${e}</option>`).join('')}
                            </select>
                        </div>
                    </div>
                    <div class="form-group"><label>Endereço</label><input class="form-control" id="fEndereco" value="${paciente?paciente.endereco||'':''}"></div>
                    <div class="form-row">
                        <div class="form-group"><label>CEP</label><input class="form-control" id="fCep" value="${paciente?paciente.cep||'':''}"></div>
                        <div class="form-group"><label>Cidade</label><input class="form-control" id="fCidade" value="${paciente?paciente.cidade||'':''}"></div>
                        <div class="form-group"><label>UF</label><input class="form-control" id="fUf" value="${paciente?paciente.uf||'':''}" maxlength="2"></div>
                    </div>
                    <div class="form-row">
                        <div class="form-group"><label>Telefone</label><input class="form-control" id="fTelefone" value="${paciente?paciente.telefone||'':''}"></div>
                        <div class="form-group"><label>WhatsApp</label><input class="form-control" id="fWhatsapp" value="${paciente?paciente.whatsapp||'':''}"></div>
                    </div>
                    <div class="form-group"><label>E-mail</label><input class="form-control" type="email" id="fEmail" value="${paciente?paciente.email||'':''}"></div>
                    <div class="form-group"><label>Responsável Legal</label><input class="form-control" id="fResponsavel" value="${paciente?paciente.responsavel_legal||'':''}"></div>
                `;
                footer.innerHTML = `
                    <button class="btn btn-outline" id="modalCancel">Cancelar</button>
                    <button class="btn" id="modalSave">Salvar</button>
                `;
                modal.classList.add('active');
                editingId = isEdit ? paciente.id : null;
                document.getElementById('modalClose').onclick = () => modal.classList.remove('active');
                document.getElementById('modalCancel').onclick = () => modal.classList.remove('active');
                document.getElementById('modalSave').onclick = async () => {
                    const data = {
                        nome_completo: document.getElementById('fNome').value.trim(),
                        cpf: document.getElementById('fCpf').value.trim(),
                        rg: document.getElementById('fRg').value.trim() || undefined,
                        cns: document.getElementById('fCns').value.trim() || undefined,
                        data_nascimento: document.getElementById('fDataNasc').value,
                        sexo: document.getElementById('fSexo').value,
                        raca: document.getElementById('fRaca').value || undefined,
                        estado_civil: document.getElementById('fEstadoCivil').value || undefined,
                        endereco: document.getElementById('fEndereco').value.trim() || undefined,
                        cep: document.getElementById('fCep').value.trim() || undefined,
                        cidade: document.getElementById('fCidade').value.trim() || undefined,
                        uf: document.getElementById('fUf').value.trim().toUpperCase() || undefined,
                        telefone: document.getElementById('fTelefone').value.trim() || undefined,
                        whatsapp: document.getElementById('fWhatsapp').value.trim() || undefined,
                        email: document.getElementById('fEmail').value.trim() || undefined,
                        responsavel_legal: document.getElementById('fResponsavel').value.trim() || undefined
                    };
                    if (!data.nome_completo || !data.cpf || !data.data_nascimento) {
                        showToast('Preencha nome, CPF e data de nascimento','error');
                        return;
                    }
                    try {
                        let url = `${API_BASE}/pacientes`;
                        let method = 'POST';
                        if (editingId) { url += `/${editingId}`; method = 'PUT'; }
                        const res = await fetch(url, {
                            method,
                            headers: { 'Content-Type':'application/json' },
                            body: JSON.stringify(data)
                        });
                        if (!res.ok) {
                            const err = await res.json();
                            throw new Error(err.error || 'Erro ao salvar');
                        }
                        modal.classList.remove('active');
                        showToast(editingId ? 'Paciente atualizado' : 'Paciente criado', 'success');
                        loadPacientes(currentPage);
                    } catch(e) { showToast('Erro: '+e.message, 'error'); }
                };
            };
            loadPacientes(1);
        };

        // Placeholders
        const placeholderModule = (titulo) => async (container) => {
            container.innerHTML = `<h2 style="font-weight:600;">${titulo}</h2><div class="card"><p>Módulo em desenvolvimento.</p></div>`;
        };
        Modules.prontuario = placeholderModule('📋 Prontuário');
        Modules.agenda = placeholderModule('📅 Agenda');
        Modules.triagem = placeholderModule('🩺 Triagem');
        Modules.regulacao = placeholderModule('🚑 Regulação');
        Modules.farmacia = placeholderModule('💊 Farmácia');
        Modules.laboratorio = placeholderModule('🔬 Laboratório');
        Modules.vacinacao = placeholderModule('💉 Vacinação');
        Modules.internacao = placeholderModule('🏥 Internação');
        Modules.cirurgia = placeholderModule('⚕️ Centro Cirúrgico');
        Modules.financeiro = placeholderModule('💰 Financeiro');
        Modules.compras = placeholderModule('🛒 Compras');
        Modules.almoxarifado = placeholderModule('📦 Almoxarifado');
        Modules.patrimonio = placeholderModule('🏛️ Patrimônio');
        Modules.rh = placeholderModule('👨‍⚕️ RH');
        Modules.faturamento = placeholderModule('📄 Faturamento');
        Modules.auditoria = placeholderModule('🔍 Auditoria');
        Modules.bi = placeholderModule('📊 BI');
        Modules.telemedicina = placeholderModule('📹 Telemedicina');
        Modules.configuracoes = placeholderModule('⚙️ Configurações');

        // Inicialização
        async function initApp() {
            await initUsers();
            const loginScreen = document.getElementById('loginScreen');
            document.getElementById('loginBtn').addEventListener('click', async () => {
                const user = document.getElementById('loginUser').value.trim();
                const pass = document.getElementById('loginPass').value.trim();
                const perfil = document.getElementById('loginPerfil').value;
                if (!user || !pass) { showToast('Preencha usuário e senha', 'error'); return; }
                const result = await login(user, pass, perfil);
                if (result && result.error) { showToast(result.error, 'error'); return; }
                if (result) {
                    store.user = result;
                    loginScreen.classList.add('hidden');
                    document.getElementById('appContainer').style.display = 'flex';
                    showToast(`Bem-vindo, ${result.nome} (${result.perfil})`, 'success');
                    startApp(result);
                } else {
                    showToast('Credenciais inválidas', 'error');
                }
            });
            document.getElementById('loginPass').addEventListener('keydown', (e) => { if (e.key === 'Enter') document.getElementById('loginBtn').click(); });
            document.getElementById('loginUser').addEventListener('keydown', (e) => { if (e.key === 'Enter') document.getElementById('loginBtn').click(); });

            if (store.user) {
                loginScreen.classList.add('hidden');
                document.getElementById('appContainer').style.display = 'flex';
                startApp(store.user);
            }
        }

        function startApp(user) {
            const perfil = user.perfil;
            const modulos = PERFIL_MODULOS[perfil] || ['dashboard'];
            const allMenuData = [
                { module:'dashboard', label:'Dashboard', icon:'📊' },
                { module:'pacientes', label:'Pacientes', icon:'👤' },
                { module:'prontuario', label:'Prontuário', icon:'📋' },
                { module:'agenda', label:'Agenda', icon:'📅' },
                { module:'triagem', label:'Triagem', icon:'🩺' },
                { module:'regulacao', label:'Regulação', icon:'🚑' },
                { module:'farmacia', label:'Farmácia', icon:'💊' },
                { module:'laboratorio', label:'Laboratório', icon:'🔬' },
                { module:'vacinacao', label:'Vacinação', icon:'💉' },
                { module:'internacao', label:'Internação', icon:'🏥' },
                { module:'cirurgia', label:'Centro Cirúrgico', icon:'⚕️' },
                { module:'financeiro', label:'Financeiro', icon:'💰' },
                { module:'compras', label:'Compras', icon:'🛒' },
                { module:'almoxarifado', label:'Almoxarifado', icon:'📦' },
                { module:'patrimonio', label:'Patrimônio', icon:'🏛️' },
                { module:'rh', label:'RH', icon:'👨‍⚕️' },
                { module:'faturamento', label:'Faturamento', icon:'📄' },
                { module:'auditoria', label:'Auditoria', icon:'🔍' },
                { module:'bi', label:'BI', icon:'📊' },
                { module:'telemedicina', label:'Telemedicina', icon:'📹' },
                { module:'configuracoes', label:'Configurações', icon:'⚙️' }
            ];
            const menuData = allMenuData.filter(item => modulos.includes(item.module));
            const menuEl = document.getElementById('menu');
            menuEl.innerHTML = '';
            menuData.forEach(item => {
                const li = document.createElement('li');
                li.dataset.module = item.module;
                li.innerHTML = `<span class="icon">${item.icon}</span><span>${item.label}</span>`;
                li.addEventListener('click', () => { router.navigate(item.module); });
                menuEl.appendChild(li);
            });

            const content = document.getElementById('content');
            content.innerHTML = '';
            menuData.forEach(item => {
                const page = document.createElement('div');
                page.id = `page-${item.module}`;
                page.className = 'page';
                content.appendChild(page);
            });

            const routes = {};
            menuData.forEach(item => { routes[item.module] = { label: item.label }; });
            router = new class {
                constructor(routes) {
                    this.routes = routes;
                    window.addEventListener('hashchange', () => this.handle());
                    this.handle();
                }
                handle() {
                    const hash = window.location.hash.slice(1) || 'dashboard';
                    const route = this.routes[hash];
                    if (route) {
                        document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
                        const page = document.getElementById(`page-${hash}`);
                        if (page) page.classList.add('active');
                        document.getElementById('breadcrumb').innerHTML = `Início / <span>${route.label}</span>`;
                        document.querySelectorAll('#menu li').forEach(li => li.classList.remove('active'));
                        const menuItem = document.querySelector(`#menu li[data-module="${hash}"]`);
                        if (menuItem) menuItem.classList.add('active');
                        const moduleFn = Modules[hash];
                        if (moduleFn) moduleFn(page);
                    }
                }
                navigate(route) { window.location.hash = route; }
            }(routes);

            const initial = window.location.hash.slice(1) || 'dashboard';
            if (modulos.includes(initial)) {
                const page = document.getElementById(`page-${initial}`);
                if (page && Modules[initial]) Modules[initial](page);
            } else {
                router.navigate('dashboard');
            }

            // Tema
            document.getElementById('themeToggle').addEventListener('click', () => {
                document.body.classList.toggle('dark');
                const isDark = document.body.classList.contains('dark');
                store.theme = isDark ? 'dark' : 'light';
                document.getElementById('themeToggle').textContent = isDark ? '☀️' : '🌙';
            });

            document.getElementById('userAvatar').textContent = user.nome.charAt(0).toUpperCase();
            document.getElementById('userName').textContent = user.nome;

            document.getElementById('logoutBtn').addEventListener('click', () => {
                store.user = null;
                document.getElementById('appContainer').style.display = 'none';
                document.getElementById('loginScreen').classList.remove('hidden');
                showToast('Logout efetuado', 'info');
            });

            document.getElementById('notifBtn').addEventListener('click', () => showToast('Você tem 3 novas notificações', 'info'));

            // Fallback logo
            document.querySelectorAll('.logo-img, .logo-login').forEach(img => {
                img.onerror = function() {
                    this.style.display = 'none';
                    const fallback = document.createElement('span');
                    fallback.textContent = 'SISMUS';
                    fallback.style.fontSize = '28px';
                    fallback.style.fontWeight = '700';
                    fallback.style.color = 'var(--text-primary)';
                    fallback.style.background = 'var(--card-bg)';
                    fallback.style.padding = '8px 20px';
                    fallback.style.borderRadius = '16px';
                    this.parentNode.appendChild(fallback);
                };
            });

            showToast(`Sistema iniciado como ${perfil}`, 'success');
        }

        window.addEventListener('DOMContentLoaded', initApp);
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

# ====================================================================
# INICIALIZAÇÃO
# ====================================================================

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
