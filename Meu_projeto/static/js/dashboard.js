
const formulario = document.getElementById("form-medicao");
const campoFoto = document.getElementById("foto");
const previewFoto = document.getElementById("preview-foto");
const erroFoto = document.getElementById("erro-foto");

if (formulario && campoFoto && previewFoto && erroFoto) {

    // Seleção da imagem
    campoFoto.addEventListener("change", function () {

        const arquivo = this.files[0];

        erroFoto.hidden = true;

        if (!arquivo) {
            previewFoto.src = "";
            previewFoto.hidden = true;
            return;
        }

        const tiposPermitidos = [
            "image/jpeg",
            "image/png",
            "image/webp"
        ];

        if (!tiposPermitidos.includes(arquivo.type)) {
            alert("Selecione uma imagem JPG, PNG ou WEBP.");

            this.value = "";
            previewFoto.src = "";
            previewFoto.hidden = true;

            return;
        }

        const tamanhoMaximo = 5 * 1024 * 1024;

        if (arquivo.size > tamanhoMaximo) {
            alert("A imagem deve ter no máximo 5 MB.");

            this.value = "";
            previewFoto.src = "";
            previewFoto.hidden = true;

            return;
        }

        const leitor = new FileReader();

        leitor.onload = function (evento) {
            previewFoto.src = evento.target.result;
            previewFoto.hidden = false;
        };

        leitor.readAsDataURL(arquivo);
    });

    // Verificação antes do envio
    formulario.addEventListener("submit", function (evento) {

        if (!campoFoto.files.length) {

            evento.preventDefault();

            erroFoto.hidden = false;

            campoFoto.focus();

            return;
        }

        erroFoto.hidden = true;

    });

}
