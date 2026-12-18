
document.addEventListener("DOMContentLoaded", function () {

    const formulario = document.getElementById("form-medicao");
    const campoFoto = document.getElementById("foto");
    const previewFoto = document.getElementById("preview-foto");
    const erroFoto = document.getElementById("erro-foto");

    if (!formulario || !campoFoto || !previewFoto || !erroFoto) {
        return;
    }

    const tamanhoMaximo = 3 * 1024 * 1024;

    campoFoto.addEventListener("change", function () {

        const arquivo = campoFoto.files[0];

        erroFoto.hidden = true;
        previewFoto.hidden = true;
        previewFoto.removeAttribute("src");

        if (!arquivo) {
            return;
        }

        const tiposPermitidos = [
            "image/jpeg",
            "image/png",
            "image/webp"
        ];

        if (!tiposPermitidos.includes(arquivo.type)) {
            erroFoto.textContent =
                "Formato inválido. Selecione JPG, PNG ou WEBP.";

            erroFoto.hidden = false;
            campoFoto.value = "";
            return;
        }

        if (arquivo.size > tamanhoMaximo) {
            erroFoto.textContent =
                "A imagem deve ter no máximo 3 MB.";

            erroFoto.hidden = false;
            campoFoto.value = "";
            return;
        }

        const leitor = new FileReader();

        leitor.onload = function (evento) {
            previewFoto.src = evento.target.result;
            previewFoto.hidden = false;
        };

        leitor.readAsDataURL(arquivo);
    });

    formulario.addEventListener("submit", function (evento) {

        const arquivo = campoFoto.files[0];

        if (!arquivo) {
            evento.preventDefault();

            erroFoto.textContent =
                "Selecione uma foto para registrar a medição.";

            erroFoto.hidden = false;
        }

    });

});
