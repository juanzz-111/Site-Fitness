
import math

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for
)

from services.saude_service import (
    calcular_imc as calcular_valor_imc,
    classificar_imc,
    calcular_peso_referencia,
    calcular_gordura,
    calcular_posicao,
    gerar_recomendacoes
)


public_bp = Blueprint("public", __name__)


# ==========================================
# PÁGINAS PÚBLICAS
# ==========================================

@public_bp.route("/")
def inicio():
    return render_template("index.html")


@public_bp.route("/about")
def about():
    return render_template("sobre.html")


# ==========================================
# CALCULADORA PÚBLICA DE IMC E GORDURA
# Não salva dados no Firestore.
# ==========================================

@public_bp.route("/calcular-imc", methods=["POST"])
def calcular_imc():

    try:
        peso = float(request.form.get("peso", "").replace(",", "."))
        altura = float(request.form.get("altura", "").replace(",", "."))
        idade = int(request.form.get("idade", ""))
        sexo = request.form.get("sexo", "")

    except (TypeError, ValueError):
        return "Informe valores numéricos válidos.", 400

    if not all(math.isfinite(valor) for valor in [peso, altura]):
        return "Os valores informados são inválidos.", 400

    if peso <= 0 or peso > 500:
        return "Informe um peso válido.", 400

    if altura <= 0 or altura > 3:
        return "Informe uma altura válida.", 400

    if idade < 1 or idade > 120:
        return "Informe uma idade válida.", 400

    if sexo not in ["masculino", "feminino"]:
        return "Selecione uma opção válida para sexo.", 400

    return redirect(
        url_for(
            "public.imc",
            peso=peso,
            altura=altura,
            sexo=sexo,
            idade=idade
        )
    )


# ==========================================
# EXIBIÇÃO DOS RESULTADOS
# ==========================================

@public_bp.route("/imc")
@public_bp.route("/imc/<float:peso>/<float:altura>")
def imc(peso=None, altura=None):

    if peso is None:
        peso = request.args.get("peso", type=float)
        altura = request.args.get("altura", type=float)

    if peso is None or altura is None:
        return render_template("imc.html")

    sexo = request.args.get("sexo", "")
    idade = request.args.get("idade", default=0, type=int)

    if (
        not math.isfinite(peso)
        or not math.isfinite(altura)
        or peso <= 0
        or altura <= 0
        or idade < 1
        or idade > 120
    ):
        return "Dados inválidos para o cálculo.", 400

    if sexo not in ["", "masculino", "feminino"]:
        return "Sexo informado inválido.", 400

    # Cálculos
    valor_imc = calcular_valor_imc(peso, altura)

    classificacao = classificar_imc(valor_imc)

    peso_ideal = calcular_peso_referencia(altura)

    percentual_gordura, classificacao_gordura = calcular_gordura(
        valor_imc,
        idade,
        sexo
    )

    posicao = calcular_posicao(valor_imc)

    recomendacoes = gerar_recomendacoes(classificacao_gordura)

    # Exibe os resultados sem persistir no banco.
    return render_template(
        "imc.html",
        peso=peso,
        altura=altura,
        sexo=sexo,
        idade=idade,
        imc=valor_imc,
        classificacao=classificacao,
        peso_ideal=peso_ideal,
        percentual_gordura=percentual_gordura,
        classificacao_gordura=classificacao_gordura,
        recomendacoes=recomendacoes,
        posicao=posicao
    )
