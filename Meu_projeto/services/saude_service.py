# ==========================================
# CÁLCULOS DE SAÚDE
# ==========================================

def calcular_imc(peso, altura):
    return round(peso / (altura ** 2), 2)

def classificar_imc(imc):

    if imc < 18.5:
        return "Magreza"
    elif imc < 25:
        return "Normal"
    elif imc < 30:
        return "Sobrepeso"
    else:
        return "Obesidade"

def calcular_peso_referencia(altura):
    return round(22 * (altura ** 2), 2)

def calcular_gordura(imc, idade, sexo):

    sexo_formula = 1 if sexo == "masculino" else 0

    percentual = round(
        1.20 * imc + 0.23 * idade - 10.8 * sexo_formula - 5.4,
        1
    )

    if sexo == "masculino":
        if percentual < 2:
            classificacao = "Essencial"
        elif percentual < 14:
            classificacao = "Atlético"
        elif percentual < 18:
            classificacao = "Fitness"
        elif percentual < 25:
            classificacao = "Aceitável"
        else:
            classificacao = "Obesidade"

    else:
        if percentual < 10:
            classificacao = "Essencial"
        elif percentual < 21:
            classificacao = "Atlético"
        elif percentual < 25:
            classificacao = "Fitness"
        elif percentual < 32:
            classificacao = "Aceitável"
        else:
            classificacao = "Obesidade"

    return percentual, classificacao

def calcular_posicao(imc):

    if imc < 18.5:
        return (imc / 18.5) * 25

    elif imc < 25:
        return 25 + ((imc - 18.5) / 6.5) * 25

    elif imc < 30:
        return 50 + ((imc - 25) / 5) * 25

    else:
        return min(100, 75 + ((imc - 30) / 10) * 25)

def gerar_recomendacoes(classificacao):

    recomendacoes = {
        "Essencial": [
            "Procure orientação de um profissional de saúde.",
            "Mantenha hábitos de cuidado e bem-estar."
        ],

        "Atlético": [
            "Mantenha hábitos alimentares equilibrados.",
            "Cuide do sono e do bem-estar."
        ],

        "Fitness": [
            "Mantenha uma alimentação equilibrada.",
            "Continue cuidando da sua saúde."
        ],

        "Aceitável": [
            "Priorize uma alimentação equilibrada.",
            "Mantenha hábitos saudáveis."
        ],

        "Obesidade": [
            "Converse com um profissional de saúde.",
            "Cuide da alimentação, do sono e do bem-estar."
        ]
    }

    return recomendacoes.get(
    classificacao,
    ["Cuide do seu bem-estar e procure orientação profissional quando necessário."]
)
