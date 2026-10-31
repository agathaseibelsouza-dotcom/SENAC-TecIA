import os
import csv
import sqlite3
import uuid
import unicodedata

from pathlib import Path
from functools import wraps

from flask import (
    Flask, request, redirect, url_for,
    session, jsonify, render_template_string, flash
)

from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image
from pyzbar.pyzbar import decode


# =====================================================
# CONFIGURACAO
# =====================================================

app = Flask(__name__)
app.secret_key = "troque-por-uma-chave-secreta"

PASTA = Path(__file__).parent
BANCO = PASTA / "produtos.db"
ARQUIVO_CSV = PASTA / "produtos.csv"
PASTA_UPLOADS = PASTA / "static" / "uploads"

PASTA_UPLOADS.mkdir(parents=True, exist_ok=True)


# =====================================================
# BANCO DE DADOS
# =====================================================

def conectar_banco():
    banco = sqlite3.connect(BANCO)
    banco.row_factory = sqlite3.Row
    return banco


def criar_banco():
    banco = conectar_banco()

    banco.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            senha TEXT NOT NULL
        )
    """)

    banco.execute("""
        CREATE TABLE IF NOT EXISTS produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            nome TEXT NOT NULL,
            codigo_barras TEXT NOT NULL,
            descricao TEXT,
            foto TEXT,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        )
    """)

    banco.commit()
    banco.close()


def usuario_logado():
    return session.get("usuario_id")


def login_obrigatorio(funcao):
    @wraps(funcao)
    def verificar_login(*args, **kwargs):
        if not usuario_logado():
            return redirect(url_for("login"))
        return funcao(*args, **kwargs)

    return verificar_login


# =====================================================
# LEITOR DE CODIGO DE BARRAS E CONSULTA CSV
# =====================================================

def normalizar(texto):
    texto = unicodedata.normalize("NFD", str(texto))
    texto = "".join(
        letra for letra in texto
        if unicodedata.category(letra) != "Mn"
    )
    return texto.strip().lower().replace(" ", "_")


def procurar_produto(codigo):
    if not ARQUIVO_CSV.exists():
        return None

    try:
        with open(
            ARQUIVO_CSV,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as arquivo:

            leitor = csv.DictReader(arquivo)

            if not leitor.fieldnames:
                return None

            colunas = {
                normalizar(nome): nome
                for nome in leitor.fieldnames
                if nome
            }

            coluna_codigo = (
                colunas.get("codigo_barras")
                or colunas.get("codigo")
            )

            coluna_produto = (
                colunas.get("produtos")
                or colunas.get("produto")
                or colunas.get("nome")
            )

            coluna_mercado = (
                colunas.get("empresas")
                or colunas.get("empresa")
                or colunas.get("mercado")
            )

            coluna_preco = (
                colunas.get("preco_normal")
                or colunas.get("preco")
            )

            if not coluna_codigo:
                return None

            for linha in leitor:

                codigo_planilha = (
                    linha.get(coluna_codigo) or ""
                ).strip()

                if codigo_planilha == codigo:

                    return {
                        "nome": linha.get(coluna_produto, "")
                        if coluna_produto else "",

                        "mercado": linha.get(coluna_mercado, "")
                        if coluna_mercado else "",

                        "preco": linha.get(coluna_preco, "")
                        if coluna_preco else "",

                        "codigo": codigo
                    }

    except Exception as erro:
        print("Erro na consulta CSV:", erro)

    return None


def ler_codigo_barras(arquivo):
    try:
        imagem = Image.open(arquivo)
        codigos = decode(imagem)

        if not codigos:
            return None

        codigo = codigos[0].data.decode(
            "utf-8",
            errors="replace"
        )

        return codigo

    except Exception as erro:
        print("Erro na leitura:", erro)
        return None


# =====================================================
# CSS
# =====================================================

CSS = """
<style>
* {
    box-sizing: border-box;
}

body {
    margin: 0;
    font-family: Arial, sans-serif;
    background: #f2f5f4;
    color: #173c43;
}

header {
    background: #173c43;
    color: white;
    padding: 20px 30px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 15px;
}

header h1 {
    margin: 0;
    font-size: 24px;
}

header a {
    color: white;
    text-decoration: none;
    background: #d87658;
    padding: 10px 15px;
    border-radius: 7px;
}

main {
    max-width: 1100px;
    margin: 30px auto;
    padding: 0 18px;
}

.painel {
    background: white;
    padding: 24px;
    border-radius: 14px;
    box-shadow: 0 4px 14px #00000012;
    margin-bottom: 25px;
}

.login {
    max-width: 440px;
    margin: 80px auto;
}

label {
    display: block;
    margin-top: 15px;
    margin-bottom: 6px;
    font-weight: bold;
}

input, textarea {
    width: 100%;
    padding: 13px;
    border: 1px solid #ccd8d6;
    border-radius: 8px;
    font-size: 15px;
}

textarea {
    min-height: 100px;
}

button, .botao {
    border: 0;
    background: #174b50;
    color: white;
    padding: 12px 18px;
    border-radius: 8px;
    cursor: pointer;
    text-decoration: none;
    display: inline-block;
    margin-top: 15px;
    font-size: 15px;
}

.botao-secundario {
    background: #607478;
}

.botao-excluir {
    background: #a83432;
}

.alerta {
    background: #fff2c7;
    padding: 12px;
    border-radius: 8px;
    margin-bottom: 15px;
}

.produtos {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 18px;
}

.produto {
    border: 1px solid #dce6e3;
    border-radius: 12px;
    padding: 16px;
    background: white;
}

.produto img {
    width: 100%;
    height: 180px;
    object-fit: cover;
    border-radius: 8px;
}

.codigo {
    color: #42766c;
    font-weight: bold;
}

.busca, .linha-chat {
    display: flex;
    gap: 10px;
}

.busca input, .linha-chat input {
    flex: 1;
}

#resultado_leitura {
    margin-top: 15px;
    padding: 12px;
    border-radius: 8px;
    background: #eef5f2;
}

#mensagens {
    min-height: 120px;
    background: #f4f8f7;
    border-radius: 10px;
    padding: 15px;
}

.mensagem {
    padding: 8px;
    margin-bottom: 8px;
    border-radius: 7px;
}

.usuario {
    background: #dcefeb;
    text-align: right;
}

.bot {
    background: white;
    border: 1px solid #d5e1df;
}

@media(max-width: 600px) {
    .busca, .linha-chat {
        flex-direction: column;
    }
}
</style>
"""


LAYOUT = """
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Gestão de Produtos</title>
    {{ css|safe }}
</head>
<body>

<header>
    <h1>Gestão de Produtos</h1>

    {% if usuario %}
        <div>
            Olá, {{ usuario }}
            <a href="{{ url_for('logout') }}">Sair</a>
        </div>
    {% endif %}
</header>

<main>
    {{ corpo|safe }}
</main>

</body>
</html>
"""


def pagina(template, **dados):
    corpo = render_template_string(template, **dados)

    return render_template_string(
        LAYOUT,
        corpo=corpo,
        css=CSS,
        usuario=session.get("usuario_nome")
    )


# =====================================================
# PAGINAS HTML
# =====================================================

LOGIN_HTML = """
<div class="painel login">
    <h2>Entrar no sistema</h2>

    {% with mensagens = get_flashed_messages() %}
        {% for mensagem in mensagens %}
            <div class="alerta">{{ mensagem }}</div>
        {% endfor %}
    {% endwith %}

    <form method="POST">
        <label>E-mail</label>
        <input type="email" name="email" required>

        <label>Senha</label>
        <input type="password" name="senha" required>

        <button type="submit">Entrar</button>
    </form>

    <p>
        Ainda não possui conta?
        <a href="{{ url_for('cadastro') }}">Criar cadastro</a>
    </p>
</div>
"""


CADASTRO_HTML = """
<div class="painel login">
    <h2>Criar conta</h2>

    {% with mensagens = get_flashed_messages() %}
        {% for mensagem in mensagens %}
            <div class="alerta">{{ mensagem }}</div>
        {% endfor %}
    {% endwith %}

    <form method="POST">
        <label>Nome</label>
        <input type="text" name="nome" required>

        <label>E-mail</label>
        <input type="email" name="email" required>

        <label>Senha</label>
        <input type="password" name="senha" required>

        <button type="submit">Cadastrar</button>
    </form>

    <p>
        Já possui uma conta?
        <a href="{{ url_for('login') }}">Entrar</a>
    </p>
</div>
"""


INICIO_HTML = """
<div class="painel">
    <h2>Produtos cadastrados</h2>

    <form class="busca" method="GET">
        <input
            type="text"
            name="busca"
            placeholder="Pesquisar produtos"
            value="{{ busca }}"
        >
        <button type="submit">Pesquisar</button>
    </form>

    <a class="botao" href="{{ url_for('novo_produto') }}">
        Adicionar novo produto
    </a>
</div>

<div class="produtos">
    {% for produto in produtos %}
        <div class="produto">

            {% if produto["foto"] %}
                <img src="{{ url_for('static', filename='uploads/' + produto['foto']) }}">
            {% endif %}

            <h3>{{ produto["nome"] }}</h3>

            <p class="codigo">
                Código: {{ produto["codigo_barras"] }}
            </p>

            <p>{{ produto["descricao"] or "Sem descrição." }}</p>

            <a class="botao botao-excluir"
               href="{{ url_for('excluir_produto', produto_id=produto['id']) }}"
               onclick="return confirm('Deseja excluir este produto?')">
                Excluir
            </a>
        </div>
    {% else %}
        <div class="painel">
            Nenhum produto encontrado.
        </div>
    {% endfor %}
</div>

<div class="painel">
    <h2>Chatbot de suporte</h2>

    <div id="mensagens">
        <div class="mensagem bot">
            Olá! Posso ajudar com produtos e códigos de barras.
        </div>
    </div>

    <div class="linha-chat">
        <input id="pergunta" placeholder="Digite sua pergunta">
        <button onclick="enviarPergunta()">Enviar</button>
    </div>
</div>

<script>
async function enviarPergunta() {
    const campo = document.getElementById("pergunta");
    const mensagens = document.getElementById("mensagens");
    const pergunta = campo.value.trim();

    if (!pergunta) return;

    const resposta = await fetch("/chatbot", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({mensagem: pergunta})
    });

    const dados = await resposta.json();

    const usuario = document.createElement("div");
    usuario.className = "mensagem usuario";
    usuario.textContent = pergunta;

    const bot = document.createElement("div");
    bot.className = "mensagem bot";
    bot.textContent = dados.resposta;

    mensagens.appendChild(usuario);
    mensagens.appendChild(bot);

    campo.value = "";
}
</script>
"""


NOVO_PRODUTO_HTML = """
<div class="painel">
    <h2>Cadastrar produto</h2>

    {% with mensagens = get_flashed_messages() %}
        {% for mensagem in mensagens %}
            <div class="alerta">{{ mensagem }}</div>
        {% endfor %}
    {% endwith %}

    <h3>Leitor de código de barras por imagem</h3>

    <p>
        Envie uma foto do código de barras para fazer a leitura.
    </p>

    <input type="file" id="imagem_codigo" accept="image/*">

    <button type="button" onclick="lerImagem()">
        Ler código de barras
    </button>

    <div id="resultado_leitura"></div>

    <hr>

    <form method="POST" enctype="multipart/form-data">

        <label>Nome do produto</label>
        <input type="text" id="nome" name="nome" required>

        <label>Código de barras</label>
        <input type="text" id="codigo_barras"
               name="codigo_barras" required>

        <label>Descrição</label>
        <textarea id="descricao" name="descricao"></textarea>

        <label>Foto do produto</label>
        <input type="file" name="foto" accept="image/*">

        <button type="submit">Salvar produto</button>

        <a class="botao botao-secundario"
           href="{{ url_for('inicio') }}">
            Cancelar
        </a>
    </form>
</div>

<script>
async function lerImagem() {

    const arquivo = document.getElementById("imagem_codigo").files[0];
    const resultado = document.getElementById("resultado_leitura");

    if (!arquivo) {
        resultado.textContent = "Selecione uma imagem primeiro.";
        return;
    }

    resultado.textContent = "Lendo código de barras...";

    const formulario = new FormData();
    formulario.append("imagem", arquivo);

    try {
        const resposta = await fetch("/ler_codigo", {
            method: "POST",
            body: formulario
        });

        const dados = await resposta.json();

        if (!resposta.ok) {
            resultado.textContent = dados.erro;
            return;
        }

        document.getElementById("codigo_barras").value = dados.codigo;

        if (dados.produto && dados.produto.nome) {
            document.getElementById("nome").value = dados.produto.nome;
        }

        if (dados.produto) {
            document.getElementById("descricao").value =
                dados.produto.mercado
                ? "Mercado: " + dados.produto.mercado +
                  " | Preço: " + dados.produto.preco
                : "";
        }

        if (dados.produto) {
            resultado.textContent =
                "Código encontrado: " + dados.codigo +
                " | Produto: " + (dados.produto.nome || "Não informado") +
                " | Mercado: " + (dados.produto.mercado || "Não informado") +
                " | Preço: " + (dados.produto.preco || "Não informado");
        } else {
            resultado.textContent =
                "Código lido: " + dados.codigo +
                ". Produto não encontrado no CSV. Preencha os dados manualmente.";
        }

    } catch (erro) {
        resultado.textContent = "Erro ao comunicar com o servidor.";
    }
}
</script>
"""


# =====================================================
# LOGIN
# =====================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"].strip().lower()
        senha = request.form["senha"]

        banco = conectar_banco()

        usuario = banco.execute(
            "SELECT * FROM usuarios WHERE email = ?",
            (email,)
        ).fetchone()

        banco.close()

        if usuario and check_password_hash(usuario["senha"], senha):

            session["usuario_id"] = usuario["id"]
            session["usuario_nome"] = usuario["nome"]

            return redirect(url_for("inicio"))

        flash("E-mail ou senha incorretos.")

    return pagina(LOGIN_HTML)


@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():

    if request.method == "POST":

        nome = request.form["nome"].strip()
        email = request.form["email"].strip().lower()
        senha = request.form["senha"]

        banco = conectar_banco()

        try:
            banco.execute("""
                INSERT INTO usuarios (nome, email, senha)
                VALUES (?, ?, ?)
            """, (
                nome,
                email,
                generate_password_hash(senha)
            ))

            banco.commit()
            banco.close()

            flash("Cadastro realizado com sucesso!")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            banco.close()
            flash("Este e-mail já está cadastrado.")

    return pagina(CADASTRO_HTML)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# =====================================================
# PAGINA INICIAL
# =====================================================

@app.route("/")
@login_obrigatorio
def inicio():

    busca = request.args.get("busca", "").strip()

    banco = conectar_banco()

    if busca:

        produtos = banco.execute("""
            SELECT * FROM produtos
            WHERE usuario_id = ?
            AND (
                nome LIKE ?
                OR codigo_barras LIKE ?
                OR descricao LIKE ?
            )
            ORDER BY id DESC
        """, (
            usuario_logado(),
            f"%{busca}%",
            f"%{busca}%",
            f"%{busca}%"
        )).fetchall()

    else:

        produtos = banco.execute("""
            SELECT * FROM produtos
            WHERE usuario_id = ?
            ORDER BY id DESC
        """, (usuario_logado(),)).fetchall()

    banco.close()

    return pagina(
        INICIO_HTML,
        produtos=produtos,
        busca=busca
    )


# =====================================================
# LEITURA DA IMAGEM PELO SITE
# =====================================================

@app.route("/ler_codigo", methods=["POST"])
@login_obrigatorio
def rota_leitor():

    arquivo = request.files.get("imagem")

    if not arquivo or not arquivo.filename:
        return jsonify({"erro": "Selecione uma imagem."}), 400

    try:
        codigo = ler_codigo_barras(arquivo.stream)

        if not codigo:
            return jsonify({
                "erro": "Nenhum código de barras encontrado na imagem."
            }), 400

        produto = procurar_produto(codigo)

        return jsonify({
            "codigo": codigo,
            "produto": produto
        })

    except Exception as erro:
        print("Erro:", erro)

        return jsonify({
            "erro": "Não foi possível processar a imagem."
        }), 500


# =====================================================
# CADASTRO DE PRODUTOS
# =====================================================

@app.route("/produto/novo", methods=["GET", "POST"])
@login_obrigatorio
def novo_produto():

    if request.method == "POST":

        nome = request.form["nome"].strip()
        codigo = request.form["codigo_barras"].strip()
        descricao = request.form["descricao"].strip()

        arquivo = request.files.get("foto")
        nome_arquivo = None

        if arquivo and arquivo.filename:

            extensao = Path(arquivo.filename).suffix.lower()

            extensoes = [
                ".jpg", ".jpeg", ".png", ".gif", ".webp"
            ]

            if extensao not in extensoes:
                flash("Formato de imagem não permitido.")
                return pagina(NOVO_PRODUTO_HTML)

            nome_arquivo = uuid.uuid4().hex + extensao

            caminho = PASTA_UPLOADS / nome_arquivo
            arquivo.save(caminho)

        banco = conectar_banco()

        banco.execute("""
            INSERT INTO produtos
            (usuario_id, nome, codigo_barras, descricao, foto)
            VALUES (?, ?, ?, ?, ?)
        """, (
            usuario_logado(),
            nome,
            codigo,
            descricao,
            nome_arquivo
        ))

        banco.commit()
        banco.close()

        flash("Produto cadastrado com sucesso!")

        return redirect(url_for("inicio"))

    return pagina(NOVO_PRODUTO_HTML)


# =====================================================
# EXCLUIR PRODUTO
# =====================================================

@app.route("/produto/excluir/<int:produto_id>")
@login_obrigatorio
def excluir_produto(produto_id):

    banco = conectar_banco()

    produto = banco.execute("""
        SELECT * FROM produtos
        WHERE id = ? AND usuario_id = ?
    """, (
        produto_id,
        usuario_logado()
    )).fetchone()

    if produto:

        if produto["foto"]:

            caminho = PASTA_UPLOADS / produto["foto"]

            if caminho.exists():
                caminho.unlink()

        banco.execute("""
            DELETE FROM produtos
            WHERE id = ? AND usuario_id = ?
        """, (
            produto_id,
            usuario_logado()
        ))

        banco.commit()

    banco.close()

    return redirect(url_for("inicio"))


# =====================================================
# CHATBOT
# =====================================================

@app.route("/chatbot", methods=["POST"])
@login_obrigatorio
def chatbot():

    dados = request.get_json(silent=True) or {}

    mensagem = dados.get("mensagem", "").lower().strip()

    if "codigo" in normalizar(mensagem) or "barras" in mensagem:

        resposta = (
            "Envie uma imagem do código de barras na tela "
            "de cadastro de produtos para fazer a leitura."
        )

    elif "foto" in mensagem or "imagem" in mensagem:

        resposta = (
            "Você pode enviar uma foto na tela de cadastro "
            "de produtos."
        )

    elif "produto" in mensagem:

        resposta = (
            "Clique em Adicionar novo produto para cadastrar "
            "um produto no sistema."
        )

    elif "login" in mensagem or "senha" in mensagem:

        resposta = (
            "Entre usando seu e-mail e sua senha. "
            "Caso não tenha conta, faça seu cadastro."
        )

    else:

        resposta = (
            "Olá! Posso ajudar com produtos, cadastro, "
            "fotos e códigos de barras."
        )

    return jsonify({"resposta": resposta})


# =====================================================
# INICIAR SISTEMA
# =====================================================

if __name__ == "__main__":

    criar_banco()

    app.run(
        debug=True,
        host="127.0.0.1",
        port=5000
    )