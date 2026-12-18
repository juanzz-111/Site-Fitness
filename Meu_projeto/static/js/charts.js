
document.addEventListener("DOMContentLoaded", function () {

    const canvas = document.getElementById("grafico-evolucao");
    const filtro = document.getElementById("filtro-periodo");

    if (!canvas || !filtro) {
        return;
    }

    // ==========================================
    // CARREGAR HISTÓRICO E METAS DO FLASK
    // ==========================================

    let historicoOriginal = [];
    let metasOriginal = [];

    try {
        historicoOriginal = JSON.parse(
            canvas.dataset.historico || "[]"
        );

        metasOriginal = JSON.parse(
            canvas.dataset.metas || "[]"
        );

    } catch (erro) {
        console.error("Erro ao carregar os dados:", erro);
    }

    let grafico = null;

    // ==========================================
    // ORGANIZAR HISTÓRICO POR DATA
    // ==========================================

    function organizarHistorico(registros) {

        return registros
            .filter(registro =>
                registro.data_registro &&
                registro.peso !== undefined &&
                registro.percentual_gordura !== undefined
            )
            .map(registro => {

                const dataTexto = String(registro.data_registro)
                    .replace(" ", "T");

                return {
                    ...registro,
                    dataObjeto: new Date(dataTexto)
                };

            })
            .filter(registro =>
                !isNaN(registro.dataObjeto.getTime())
            )
            .sort((a, b) =>
                a.dataObjeto - b.dataObjeto
            );
    }

    // ==========================================
    // FORMATAR DATA
    // ==========================================

    function formatarData(data) {
        return data.toLocaleDateString("pt-BR");
    }

    // ==========================================
    // FILTRAR HISTÓRICO POR PERIODICIDADE
    // ==========================================

    function filtrarHistorico(registros) {

        const periodicidadeSelecionada = filtro.value;

        if (periodicidadeSelecionada === "todos") {
            return registros;
        }

        return registros.filter(registro =>
            registro.periodicidade === periodicidadeSelecionada
        );
    }

    // ==========================================
    // IDENTIFICAR METAS ATIVAS E SEUS VALORES
    // ==========================================

    function obterMetasAtivas() {

        return metasOriginal
            .filter(meta => meta.concluida !== true)
            .map(meta => {

                const titulo = String(meta.titulo || "")
                    .toLowerCase();

                const valorTexto = String(meta.valor_alvo || "")
                    .replace(",", ".");

                const correspondencia = valorTexto.match(
                    /-?\d+(\.\d+)?/
                );

                if (!correspondencia) {
                    return null;
                }

                const valor = Number(correspondencia[0]);

                if (!Number.isFinite(valor)) {
                    return null;
                }

                let eixo = null;

                if (
                    titulo.includes("gordura") ||
                    titulo.includes("percentual") ||
                    valorTexto.includes("%")
                ) {
                    eixo = "y1";
                }

                else if (
                    titulo.includes("peso") ||
                    valorTexto.toLowerCase().includes("kg")
                ) {
                    eixo = "y";
                }

                if (!eixo) {
                    return null;
                }

                return {
                    titulo: meta.titulo,
                    valor: valor,
                    eixo: eixo
                };

            })
            .filter(meta => meta !== null);
    }

    // ==========================================
    // CRIAR OU ATUALIZAR O GRÁFICO
    // ==========================================

    function atualizarGrafico() {

        const historicoOrganizado =
            organizarHistorico(historicoOriginal);

        const historicoFiltrado =
            filtrarHistorico(historicoOrganizado);

        const labels = historicoFiltrado.map(registro =>
            formatarData(registro.dataObjeto)
        );

        const pesos = historicoFiltrado.map(registro =>
            Number(registro.peso)
        );

        const percentuais = historicoFiltrado.map(registro =>
            Number(registro.percentual_gordura)
        );

        const datasets = [

            // Evolução do peso
            {
                label: "Peso (kg)",
                data: pesos,
                borderColor: "#238b45",
                backgroundColor: "rgba(35, 139, 69, 0.15)",
                borderWidth: 3,
                tension: 0.3,
                fill: false,
                yAxisID: "y",
                pointRadius: 5,
                pointHoverRadius: 7
            },

            // Evolução da gordura corporal
            {
                label: "Gordura corporal estimada (%)",
                data: percentuais,
                borderColor: "#e09b35",
                backgroundColor: "rgba(224, 155, 53, 0.15)",
                borderWidth: 3,
                tension: 0.3,
                fill: false,
                yAxisID: "y1",
                pointRadius: 5,
                pointHoverRadius: 7
            }

        ];

        // ==========================================
        // ADICIONAR LINHAS DAS METAS ATIVAS
        // ==========================================

        const metasAtivas = obterMetasAtivas();

        metasAtivas.forEach((meta, indice) => {

            datasets.push({

                label: "Meta: " + meta.titulo,

                data: labels.map(() => meta.valor),

                borderColor: meta.eixo === "y"
                    ? "#238b45"
                    : "#e09b35",

                backgroundColor: "transparent",

                borderWidth: 2,

                borderDash: [8, 5],

                pointRadius: 0,

                pointHoverRadius: 4,

                fill: false,

                tension: 0,

                yAxisID: meta.eixo

            });

        });

        // Destruir gráfico anterior antes de atualizar
        if (grafico) {
            grafico.destroy();
        }

        grafico = new Chart(canvas, {

            type: "line",

            data: {
                labels: labels,
                datasets: datasets
            },

            options: {

                responsive: true,
                maintainAspectRatio: false,

                interaction: {
                    mode: "index",
                    intersect: false
                },

                plugins: {

                    legend: {
                        display: true,
                        position: "top"
                    },

                    tooltip: {
                        enabled: true
                    }

                },

                scales: {

                    x: {
                        title: {
                            display: true,
                            text: "Data das medições"
                        }
                    },

                    y: {

                        type: "linear",
                        position: "left",

                        title: {
                            display: true,
                            text: "Peso (kg)"
                        },

                        beginAtZero: false

                    },

                    y1: {

                        type: "linear",
                        position: "right",

                        title: {
                            display: true,
                            text: "Gordura corporal (%)"
                        },

                        beginAtZero: false,

                        grid: {
                            drawOnChartArea: false
                        }

                    }

                }

            }

        });

        // ==========================================
        // MENSAGEM QUANDO NÃO EXISTEM REGISTROS
        // ==========================================

        const mensagem = document.querySelector(
            ".grafico-card-mensagem"
        );

        if (mensagem) {
            mensagem.hidden = historicoFiltrado.length > 0;
        }

    }

    // ==========================================
    // EVENTOS
    // ==========================================

    filtro.addEventListener("change", atualizarGrafico);

    // Primeira exibição
    atualizarGrafico();

});
